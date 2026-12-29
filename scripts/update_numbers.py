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

        pictures = sorted((ROOT / "assets").glob(f"{card}-*.svg"))
        if not pictures:
            sys.exit(f"No pictures found for {card}. Nothing was changed.")
        for path in pictures:
            changes[path] = replace_once(
                r'(?<=<tspan id="number">)[\d,]+(?=</tspan>)', number, path.read_text(encoding="utf-8"), path.name
            )

    changes[ROOT / "README.md"] = readme
    for path, text in changes.items():
        path.write_text(text, encoding="utf-8", newline="\n")
    print(", ".join(f"{n:,} {label}" for label, n in today.items()))


if __name__ == "__main__":
    main()
