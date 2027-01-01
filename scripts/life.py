"""Render a GitHub contribution graph as an animated Conway's Game of Life SVG.

Usage:
    GITHUB_TOKEN=... python3 scripts/life.py <username> <output.svg>
    python3 scripts/life.py --sample <output.svg>   # random seed, no network
"""

import json
import os
import random
import sys
import urllib.request

GENERATIONS = 60
FRAME_SECONDS = 0.25
CELL = 10
GAP = 3
PAD = 10

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { contributionCount weekday } }
      }
    }
  }
}
"""


def fetch_grid(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    grid = [[False] * len(weeks) for _ in range(7)]
    for x, week in enumerate(weeks):
        for day in week["contributionDays"]:
            grid[day["weekday"]][x] = day["contributionCount"] > 0
    return grid


def sample_grid(cols=53):
    rng = random.Random(1)
    return [[rng.random() < 0.35 for _ in range(cols)] for _ in range(7)]


def step(grid):
    """One generation on a torus, so the 7-row strip doesn't die at the edges."""
    rows, cols = len(grid), len(grid[0])
    nxt = [[False] * cols for _ in range(rows)]
    for y in range(rows):
        for x in range(cols):
            n = sum(
                grid[(y + dy) % rows][(x + dx) % cols]
                for dy in (-1, 0, 1)
                for dx in (-1, 0, 1)
                if dy or dx
            )
            nxt[y][x] = n == 3 or (grid[y][x] and n == 2)
    return nxt


def render(grid):
    frames = [grid]
    for _ in range(GENERATIONS - 1):
        frames.append(step(frames[-1]))

    rows, cols = len(grid), len(grid[0])
    width = PAD * 2 + cols * (CELL + GAP) - GAP
    height = PAD * 2 + rows * (CELL + GAP) - GAP
    dur = f"{GENERATIONS * FRAME_SECONDS:g}s"

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        "<style>",
        ".e{fill:#ebedf0}.a{fill:#40c463}",
        "@media (prefers-color-scheme: dark){.e{fill:#161b22}.a{fill:#39d353}}",
        "</style>",
    ]
    for y in range(rows):
        for x in range(cols):
            px = PAD + x * (CELL + GAP)
            py = PAD + y * (CELL + GAP)
            out.append(f'<rect class="e" x="{px}" y="{py}" width="{CELL}" height="{CELL}" rx="2"/>')
            states = [f[y][x] for f in frames]
            if not any(states):
                continue
            values = ";".join("1" if s else "0" for s in states)
            out.append(
                f'<rect class="a" x="{px}" y="{py}" width="{CELL}" height="{CELL}" rx="2" opacity="0">'
                f'<animate attributeName="opacity" values="{values}" dur="{dur}" '
                f'calcMode="discrete" repeatCount="indefinite"/></rect>'
            )
    out.append("</svg>")
    return "\n".join(out)


def main(argv):
    if len(argv) != 3:
        raise SystemExit(__doc__)
    target, path = argv[1], argv[2]
    if target == "--sample":
        grid = sample_grid()
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            raise SystemExit("GITHUB_TOKEN is not set")
        grid = fetch_grid(target, token)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        f.write(render(grid))


if __name__ == "__main__":
    main(sys.argv)
