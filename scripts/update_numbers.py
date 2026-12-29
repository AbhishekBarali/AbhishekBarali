"""Puts today's numbers on the three project cards.

Runs once a day on GitHub (see .github/workflows/numbers.yml).
Nothing is changed unless all three numbers load and look right.
"""

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIGITS = json.loads((ROOT / "scripts" / "digits.json").read_text(encoding="utf-8"))

# label in the README -> card name
CARDS = {
    "GitHub stars": "card-skills",
    "model downloads": "card-mini",
    "app downloads": "card-speakoflow",
}
INSTALLER = re.compile(r"\.(exe|msi|dmg|deb|rpm|appimage)$", re.IGNORECASE)


def get(url):
    headers = {"User-Agent": "profile-readme"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as reply:
        return json.load(reply)


def stars():
    return get("https://api.github.com/repos/gamedev-skills/awesome-gamedev-agent-skills")["stargazers_count"]


def model_downloads():
    url = "https://huggingface.co/api/models/SpeakoFlow/speakoflow-mini?expand%5B%5D=downloadsAllTime"
    return get(url)["downloadsAllTime"]


def app_downloads():
    """Counts installers only. Update checks are left out."""
    total, page = 0, 1
    while releases := get(f"https://api.github.com/repos/AbhishekBarali/SpeakoFlow/releases?per_page=100&page={page}"):
        total += sum(a["download_count"] for r in releases for a in r["assets"] if INSTALLER.search(a["name"]))
        page += 1
    return total


def draw(number, x, y, size, max_width, align_right):
    """Returns the number as shapes, so it looks the same on every computer."""
    units = sum(DIGITS[c]["width"] for c in number)
    scale = min(size, max_width * 1000 / units) / 1000
    if align_right:
        x -= units * scale
    shapes, left = "", 0
    for c in number:
        shapes += f'<path transform="translate({left})" d="{DIGITS[c]["path"]}"/>'
        left += DIGITS[c]["width"]
    return f'<g id="number" fill="#fff" transform="translate({x:.2f} {y}) scale({scale:.5f} {-scale:.5f})">{shapes}</g>'


def replace_once(pattern, new, text, where):
    text, count = re.subn(pattern, lambda _: new, text, flags=re.DOTALL)
    if count != 1:
        sys.exit(f"Expected one match in {where}, found {count}. Nothing was changed.")
    return text


def main():
    today = {"GitHub stars": stars(), "model downloads": model_downloads(), "app downloads": app_downloads()}
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    changes = {}

    for label, card in CARDS.items():
        old = re.search(rf"([\d,]+) {label}", readme)
        if not old:
            sys.exit(f"'{label}' is missing from the README. Nothing was changed.")
        before, now = int(old[1].replace(",", "")), today[label]
        if now < before * 0.9:
            sys.exit(f"{label} fell from {before:,} to {now:,}, which looks wrong. Nothing was changed.")
        number = f"{now:,}"
        readme = replace_once(rf"[\d,]+ {label}", f"{number} {label}", readme, "README.md")

        phone_x = 132 if card == "card-mini" else 126
        for name, shape in (
            (card, draw(number, 810, 106, 64, 226, align_right=True)),
            (f"{card}-half", draw(number, 390, 58, 38, 240, align_right=True)),
            (f"{card}-phone", draw(number, phone_x, 70, 50, 205, align_right=False)),
        ):
            path = ROOT / "assets" / f"{name}.svg"
            if name.endswith("-half") and not path.exists():
                continue  # the main project only has a full-width card
            changes[path] = replace_once(r'<g id="number".*?</g>', shape, path.read_text(encoding="utf-8"), path.name)

    changes[ROOT / "README.md"] = readme
    for path, text in changes.items():
        path.write_text(text, encoding="utf-8", newline="\n")
    print(", ".join(f"{n:,} {label}" for label, n in today.items()))


if __name__ == "__main__":
    main()
