#!/usr/bin/env python3
"""Regenera la tabla de proyectos del README de perfil."""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GH_USERNAME", "elias12vr")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
README = Path(__file__).resolve().parent.parent / "README.md"
START = "<!-- PROJECTS:START -->"
END = "<!-- PROJECTS:END -->"

API = f"https://api.github.com/users/{USERNAME}/repos"


def fetch_repos() -> list[dict]:
    repos: list[dict] = []
    page = 1
    while True:
        url = f"{API}?per_page=100&page={page}&sort=pushed&direction=desc"
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": f"{USERNAME}-profile-readme",
            },
        )
        if TOKEN:
            request.add_header("Authorization", f"Bearer {TOKEN}")
        with urllib.request.urlopen(request, timeout=30) as response:
            batch = json.load(response)
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def clean_description(text: str | None, limit: int = 110) -> str:
    text = " ".join((text or "").split())
    text = text.replace("|", "\\|")
    if not text:
        return "Sin descripción."
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def build_table(repos: list[dict]) -> str:
    rows = [
        "| Proyecto | Descripción | Stack |",
        "| :-- | :-- | :-- |",
    ]
    for repo in repos:
        name = repo["name"]
        url = repo["html_url"]
        description = clean_description(repo.get("description"))
        language = repo.get("language") or "—"
        stars = repo.get("stargazers_count") or 0
        meta = f"`{language}`"
        if stars:
            meta += f" · ⭐ {stars}"
        rows.append(f"| **[{name}]({url})** | {description} | {meta} |")
    if len(rows) == 2:
        rows.append("| — | Todavía no hay proyectos públicos. | — |")
    return "\n".join(rows)


def main() -> int:
    if not README.exists():
        print(f"No existe {README}", file=sys.stderr)
        return 1

    try:
        repos = fetch_repos()
    except (urllib.error.URLError, urllib.error.HTTPError) as exc:
        print(f"No se pudo consultar la API de GitHub: {exc}", file=sys.stderr)
        return 1

    repos = [
        repo
        for repo in repos
        if not repo.get("fork")
        and not repo.get("archived")
        and repo.get("name") != USERNAME
        and repo.get("visibility", "public") == "public"
    ]
    repos.sort(key=lambda repo: repo.get("pushed_at") or "", reverse=True)

    table = build_table(repos)
    content = README.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START) + r".*?" + re.escape(END), flags=re.DOTALL
    )
    if not pattern.search(content):
        print(f"Faltan los marcadores {START} / {END}", file=sys.stderr)
        return 1

    replacement = f"{START}\n{table}\n{END}"
    new_content = pattern.sub(replacement, content, count=1)
    if new_content == content:
        print(f"README sin cambios ({len(repos)} proyectos).")
        return 0

    README.write_text(new_content, encoding="utf-8")
    print(f"README actualizado con {len(repos)} proyectos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
