"""TimeZest wording and flags for the common generated-tool registrar."""
UNTESTED = True
EMPTY_WRITE_UNKNOWN = True
ADDITIVE = ("timezest_gen_create_a_scheduling_request",)

_PAGE = (
    " Paging: 20 records per page; to read the next page pass starting_after=<id of the last record> "
    "(or ending_before=<id of the first record> to go back); the answer carries next_page, null on the last page. Do not send both cursors."
)

EFFECTS = {
    "timezest_gen_retrieve_all_agents": "Returns agent names, emails and roles." + _PAGE,
    "timezest_gen_retrieve_all_appointment_types": _PAGE.strip(),
    "timezest_gen_retrieve_all_resources": _PAGE.strip(),
    "timezest_gen_retrieve_all_teams": _PAGE.strip(),
    "timezest_gen_retrieve_all_scheduling_requests": "Returns end user names, emails and the scheduling URL." + _PAGE,
    "timezest_gen_retrieve_a_scheduling_request": "Returns the end user's name, email and the scheduling URL.",
    "timezest_gen_create_a_scheduling_request": (
        "Creates a new scheduling request and, in pod mode, emails the end user. It cannot be undone through the API "
        "(there is no cancel or delete operation). Sent once, never retried: if the result is unknown, list scheduling "
        "requests to check before sending again."
    ),
}
