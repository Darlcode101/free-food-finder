"""Scraper for Fraser House Hub, a Lancaster coworking space that hosts
town-based (non-university) talks and meetups.

It reads the site's sitemap, which links every upcoming event with its name,
date and time in the address:

    .../events/view/<id>/<name>-mon-7th-dec-1800---2100

The site's pages are an empty JavaScript app, and the API that fills them
(fraserhouse.spaces.nexudus.com) disallows all robots, so don't use it.

Only the speaker talks held at Fraser House itself ("Fraser House Talk X
...") have food; the pub meetups run by the same community don't. So only
those talks get an `event_type`, which is what the probable-food heuristic
looks at.
"""
import re
from datetime import date, timedelta

from .common import format_date_range, get_session, polite_get

SITEMAP_URL = "https://fraserhousehub.co.uk/sitemap.xml"

_LOC_RE = re.compile(r"<loc>\s*([^<]+?)\s*</loc>")
_EVENT_RE = re.compile(r"/events/view/\d+/([a-z0-9-]+)/?$")
_SLUG_RE = re.compile(
    r"^(?P<name>.+?)-(?P<weekday>mon|tue|wed|thu|fri|sat|sun)[a-z]*"
    r"-(?P<day>\d{1,2})(?:st|nd|rd|th)-(?P<month>[a-z]{3})[a-z]*"
    r"(?:-+(?P<start>\d{4}))?(?:-+(?P<end>\d{4}))?$"
)
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def _event_date(weekday: str, day: int, month: str, today: date) -> date | None:
    """The address has no year, so pick the one where the weekday fits."""
    for year in (today.year, today.year + 1):
        try:
            candidate = date(year, _MONTHS.index(month) + 1, day)
        except ValueError:
            continue
        if candidate >= today - timedelta(days=30) and candidate.weekday() == _WEEKDAYS.index(weekday):
            return candidate
    return None


def parse_event(url: str, slug: str, today: date) -> dict:
    match = _SLUG_RE.match(slug)
    name = match["name"] if match else slug
    when = match and _event_date(match["weekday"], int(match["day"]), match["month"], today)

    start = end = ""
    if when:
        start, end = (
            f"{when.isoformat()}T{t[:2]}:{t[2:]}:00" if t else ""
            for t in (match["start"], match["end"])
        )
        start = start or when.isoformat()

    on_site_talk = name.startswith("fraser-house-talk")
    return {
        "source": "fraserhousehub.co.uk",
        "title": " ".join(name.replace("-", " ").split()).title(),
        "description": "",
        "location": "Fraser House" if on_site_talk else "",
        # A date with no time would otherwise display as midnight.
        "start_date": format_date_range(start, end) if "T" in start else (
            when.strftime("%A %d %B %Y") if when else ""
        ),
        "start_date_iso": start,
        "event_type": "Talk" if on_site_talk else "",
        "is_paid": None,
        "url": url,
    }


def fetch_events() -> list[dict]:
    session = get_session()
    response = polite_get(session, SITEMAP_URL)

    urls = _LOC_RE.findall(response.text)
    if not any("/fraserhouse" in url for url in urls):
        raise ValueError("sitemap no longer lists Fraser House pages")

    today = date.today()
    events = []
    for url in urls:
        match = _EVENT_RE.search(url)
        if not match:
            continue
        event = parse_event(url, match[1], today)
        if not event["start_date_iso"] or event["start_date_iso"][:10] >= today.isoformat():
            events.append(event)
    return events
