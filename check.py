"""CEnT-S seat alert: one check per run, for GitHub Actions."""
import json
import os
import pathlib
import re

import requests
from bs4 import BeautifulSoup

TOPIC = os.environ["TOPIC"]  # set as a GitHub secret
FORMAT = ""          # "HOME", "UNI" or "" for both
KEYWORD = ""         # e.g. a university or city, "" for all
URL = "https://testcisia.it/calendario.php?tolc=cents&l=gb&lingua=inglese"

OPEN = re.compile(r"available seats|seats available|posti disponibili", re.I)
SHUT = re.compile(r"no longer|not longer|not available|no seats|no available|closed|esauriti|non |chius", re.I)


def notify(title, message):
    requests.post(f"https://ntfy.sh/{TOPIC}", data=message.encode("utf-8"),
                  headers={"Title": title, "Priority": "high", "Click": URL},
                  timeout=30).raise_for_status()


def parse(html):
    """Return (number of session rows, {key: text} for rows with seats)."""
    total, found = 0, {}
    for row in BeautifulSoup(html, "html.parser").find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in row.find_all("td")]
        text = " | ".join(c for c in cells if c)
        if not re.search(r"CEnT|@", text, re.I):
            continue
        total += 1
        if FORMAT and not re.search(rf"@\s*{FORMAT}", text, re.I):
            continue
        if KEYWORD.lower() not in text.lower():
            continue
        if any(c.isdigit() and int(c) > 0 for c in cells) or (OPEN.search(text) and not SHUT.search(text)):
            key = " | ".join(c for c in cells if c and not c.isdigit())
            found[key] = text
    return total, found


def main():
    state = pathlib.Path("seen.json")
    if not state.exists():
        notify("CEnT-S alert started", "Test message: notifications work.")
    seen = set(json.loads(state.read_text())) if state.exists() else set()
    r = requests.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    total, found = parse(r.text)
    print(f"{total} sessions, {len(found)} open")
    if total == 0:
        raise SystemExit("No sessions found, the page may have changed")
    for key in found.keys() - seen:
        notify("CEnT-S seats open!", found[key])
    state.write_text(json.dumps(list(found)))


if __name__ == "__main__":
    main()
