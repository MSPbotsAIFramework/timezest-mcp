"""A change is sent once, never followed through a redirect, and an unclear outcome is never marked retryable."""
import json

import httpx
import pytest

from timezest_mcp.api_client import TimeZestClient, TimeZestCredentials, TimeZestError
from timezest_mcp.tools import generated as G
from timezest_mcp.tools import scheduling  # noqa: F401
from timezest_mcp.tools._common import run_tool

BODY = {"appointment_type_id": "apty_1", "resource_ids": ["agent_1"], "trigger_mode": "pod"}


def _client(handler):
    return TimeZestClient(TimeZestCredentials("tok"), http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    import asyncio

    async def fast(*a, **k):
        return None

    monkeypatch.setattr(asyncio, "sleep", fast)


def _outcomes():
    def timeout(request):
        raise httpx.ReadTimeout("t", request=request)

    def broken(request):
        raise httpx.RemoteProtocolError("closed", request=request)

    return {
        "500": lambda r: httpx.Response(500, json={"error": "x"}),
        "503": lambda r: httpx.Response(503, text="down"),
        "timeout": timeout,
        "disconnect": broken,
        "redirect": lambda r: httpx.Response(302, headers={"Location": "http://elsewhere.invalid/"}),
        "empty": lambda r: httpx.Response(200, content=b""),
        "not_json": lambda r: httpx.Response(200, text="<html>ok</html>"),
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", list(_outcomes()))
async def test_unclear_outcome_is_not_retryable_and_sent_once(kind):
    calls = []
    handler = _outcomes()[kind]

    def h(request):
        calls.append(request)
        return handler(request)

    client = _client(h)
    with pytest.raises(TimeZestError) as e:
        await client.post("scheduling_requests", BODY)
    err = json.loads(e.value.to_envelope())["error"]
    assert err["retryable"] is False and "may already have been carried out" in err["message"]
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_429_says_not_run_and_may_be_sent_again():
    client = _client(lambda r: httpx.Response(429, json={"error": "slow"}))
    with pytest.raises(TimeZestError) as e:
        await client.post("scheduling_requests", BODY)
    err = json.loads(e.value.to_envelope())["error"]
    assert err["retryable"] is True and "Not carried out" in err["message"]


@pytest.mark.asyncio
async def test_4xx_gives_the_vendor_reason():
    client = _client(lambda r: httpx.Response(422, json={"errors": {"trigger_mode": "is invalid"}}))
    with pytest.raises(TimeZestError) as e:
        await client.post("scheduling_requests", BODY)
    err = json.loads(e.value.to_envelope())["error"]
    assert "trigger_mode: is invalid" in err["message"] and err["retryable"] is False


@pytest.mark.asyncio
async def test_reads_still_retry_and_empty_read_is_fine():
    n = []

    def h(request):
        n.append(1)
        return httpx.Response(500) if len(n) == 1 else httpx.Response(200, content=b"")

    assert await _client(h).get("agents") is None
    assert len(n) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["500", "timeout", "redirect", "empty", "not_json"])
async def test_old_create_tool_reports_unknown_not_success(kind):
    calls = []
    handler = _outcomes()[kind]

    def h(request):
        calls.append(request)
        return handler(request)

    client = _client(h)
    out = await run_tool("t", lambda: client, lambda c: c.post("scheduling_requests", BODY))
    err = json.loads(out)["error"]
    assert err["retryable"] is False and "may already have been carried out" in err["message"]
    assert len(calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["500", "timeout", "disconnect", "redirect", "empty", "not_json"])
async def test_generated_create_reports_unknown(kind):
    from mcp.server.fastmcp import FastMCP

    handler = _outcomes()[kind]
    calls = []

    def h(request):
        calls.append(request)
        return handler(request)

    client = _client(h)
    mcp = FastMCP("t")
    G.register(mcp, lambda: client, check_grant=lambda n: True)
    res = await mcp._tool_manager.get_tool("timezest_gen_create_a_scheduling_request").fn(body=BODY)
    err = json.loads(res)["error"]
    assert err["retryable"] is False and "may already have been carried out" in err["message"]
    assert len(calls) == 1


def test_create_tool_description_and_annotations():
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("t")
    G.register(mcp, lambda: None, check_grant=lambda n: True)
    t = mcp._tool_manager.get_tool("timezest_gen_create_a_scheduling_request")
    assert "emails the end user" in t.description and "cannot be undone" in t.description
    assert "[not yet tested with a live account]" in t.description
    assert t.annotations.readOnlyHint is False and t.annotations.destructiveHint is False
    assert "confirm" not in t.parameters["properties"]


def test_the_token_is_not_logged(caplog):
    import logging

    caplog.set_level(logging.INFO)
    import asyncio

    asyncio.run(_client(lambda r: httpx.Response(200, json={})).get("agents"))
    assert "tok" not in caplog.text.replace("timezest", "").replace("token", "")
