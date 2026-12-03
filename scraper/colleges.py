"""Scraper for the colleges' "Where's the Food?" (WTF?) free meal events.

These aren't in the central university events feed, only on the college
events pages, which embed the same `allEvents` JSON. Every college page
lists the same WTF events, so one is enough; the second is a fallback.
"""
import requests

from . import university
from .common import get_session, polite_get

SOURCE = "lancaster.ac.uk/colleges"

_COLLEGE_PAGES = (
    "https://www.lancaster.ac.uk/bowland/events/",
    "https://www.lancaster.ac.uk/county/events/",
)

_WTF_TAG = "wtf-wheres-the-food"


def _is_wtf(event: dict) -> bool:
    # The tag is the reliable marker; the title check covers an untagged one.
    return _WTF_TAG in event["tags"] or "where's the food" in event["title"].lower().replace("\u2019", "'")


def fetch_events() -> list[dict]:
    session = get_session()
    error = None
    for url in _COLLEGE_PAGES:
        try:
            response = polite_get(session, url)
            events = university.parse_events(response.text, url, SOURCE)
        except (requests.RequestException, ValueError) as caught:
            error = caught
            continue
        # The feed sometimes lists one session twice (e.g. after it's been
        # moved), so keep one per time and venue.
        unique = {(e["start_date_iso"], e["location"]): e for e in events if _is_wtf(e)}
        return list(unique.values())
    raise error
