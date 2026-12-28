#!/usr/bin/env python3
"""Rebuild index.html from README.md. The design stays in index.html; only the content is replaced.

    git checkout main -- README.md
    python3 build.py
"""

import html
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = "https://github.com/a692570/awesome-product-marketing"
SKIP = {"Contents", "Follow", "License"}
# Short names for the tabs. A section that is not listed uses the first word of its title.
SHORT = {
    "Market & Competitive Intelligence": "competitive",
    "Marketing in the AI Era": "ai-era",
    "Product Launches": "launches",
    "Content & Thought Leadership": "content",
    "Demand Generation & Growth": "growth",
    "Customer Evidence & Stories": "evidence",
    "Developer Marketing": "dev-mktg",
    "Tools & Stack": "stack",
    "Market Research & Developer Surveys": "research",
    "Internal Handbooks": "handbooks",
    "Communities & Newsletters": "community",
}
LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def absolute(url):
    return url if re.match(r"https?://", url) else f"{REPO}/blob/main/{url}"


def plain(text):
    return LINK.sub(r"\1", text)


def rich(text):
    out, end = "", 0
    for m in LINK.finditer(text):
        out += html.escape(text[end:m.start()])
        out += f'<a href="{html.escape(absolute(m[2]))}" class="footer-link" target="_blank" rel="noopener">{html.escape(m[1])}</a>'
        end = m.end()
    return out + html.escape(text[end:])


def parse(readme):
    sections, section, group = [], None, None
    for number, line in enumerate(readme.splitlines(), 1):
        if line.startswith("## "):
            title = line[3:].strip()
            section = None if title in SKIP else {"title": title, "intro": [], "groups": [{"title": "", "items": []}]}
            if section:
                sections.append(section)
                group = section["groups"][0]
        elif section is None or not line.strip():
            continue
        elif line.startswith("### "):
            group = {"title": line[4:].strip(), "items": []}
            section["groups"].append(group)
        elif line.startswith("- "):
            # One or more links, then " - " and the author or a short description.
            m = re.fullmatch(r"- (📕 )?(\[.+?\]\([^)\s]+\)(?: / \[.+?\]\([^)\s]+\))*)(?: - (.+))?", line.rstrip())
            if not m:
                raise SystemExit(f"README.md line {number} is not in the expected format: {line}")
            group["items"].append({"links": [(t, absolute(u)) for t, u in LINK.findall(m[2])],
                                   "source": m[3] or "", "text": "", "icon": "bok" if m[1] else "→"})
        elif line.startswith("  ") and group["items"]:
            item = group["items"][-1]
            item["text"] = (item["text"] + " " + line.strip()).strip()
        elif line.startswith("|"):
            cells = [c.strip() for c in line.strip("|\n ").split("|")]
            link = LINK.fullmatch(cells[0])
            if link:
                name = link[1].removesuffix(".md").replace("-", " ").capitalize().replace("Abm", "ABM")
                group["items"].append({"links": [(name, absolute(link[2]))], "source": cells[1], "text": cells[2], "icon": "→"})
        else:
            section["intro"].append(line.strip())
    for s in sections:
        s["slug"], s["short"] = slug(s["title"]), SHORT.get(s["title"], slug(s["title"]).split("-")[0])
        s["groups"] = [g for g in s["groups"] if g["items"]]
    used = {s["slug"] for s in sections}
    for s in sections:
        for g in s["groups"]:
            if g["title"]:
                g["id"] = slug(g["title"])
                if g["id"] in used:
                    g["id"] = f"{s['slug']}-{g['id']}"
                used.add(g["id"])
    return sections


def render_item(item):
    links = " / ".join(
        f'<a href="{html.escape(u)}" class="res-title" target="_blank" rel="noopener">{html.escape(t)}</a>' for t, u in item["links"])
    source = f'\n            <span class="res-source">{rich(item["source"])}</span>' if item["source"] else ""
    text = f'\n          <p class="res-desc">{rich(item["text"])}</p>' if item["text"] else ""
    return f"""        <li class="resource">
          <div class="res-line">
            <span class="res-icon">{item["icon"]}</span>
            {links}{source}
          </div>{text}
        </li>"""


def render_group(group):
    items = "\n".join(map(render_item, group["items"]))
    if not group["title"]:
        return f'      <ul class="resource-list">\n{items}\n      </ul>'
    return f"""      <div class="subsection" id="{group["id"]}">
        <h3 class="subsection-title">{html.escape(group["title"])}</h3>
        <ul class="resource-list">
{items}
        </ul>
      </div>"""


def render_section(s):
    intro = "".join(f'\n      <p class="section-desc">{rich(p)}</p>' for p in s["intro"])
    groups = "\n".join(map(render_group, s["groups"]))
    return f"""  <section class="section" id="{s["slug"]}" data-short="{s["short"]}">
    <div class="section-header">
      <div class="section-prompt"><span class="prompt">~/pmm $</span> <span class="cmd">cd {s["short"]}/</span></div>
      <h2 class="section-title">{html.escape(s["title"])}</h2>{intro}
    </div>
{groups}
  </section>
"""


def data(s):
    def resources(group):
        return [{"title": " / ".join(t for t, _ in i["links"]), "url": i["links"][0][1], "source": plain(i["source"]),
                 "description": plain(i["text"])} for i in group["items"]]
    return {"title": s["title"], "short": s["short"], "slug": s["slug"],
            "resources": [r for g in s["groups"] if not g["title"] for r in resources(g)],
            "subsections": [{"title": g["title"], "resources": resources(g)} for g in s["groups"] if g["title"]]}


def main():
    sections = parse((HERE / "README.md").read_text(encoding="utf-8"))
    total = sum(len(g["items"]) for s in sections for g in s["groups"])
    tabs = "\n".join(f'      <a href="#{s["slug"]}" class="tab" data-target="{s["slug"]}">{s["short"]}/</a>' for s in sections)
    script_data = json.dumps([data(s) for s in sections], ensure_ascii=False).replace("</", "<\\/")

    page = (HERE / "index.html").read_text(encoding="utf-8")
    for pattern, new, times in (
        (r'(<div class="nav-inner">\n).*?(\n    </div>)', tabs, 1),
        (r"(<main>\n).*?(  </main>)", "\n".join(map(render_section, sections)), 1),
        (r"(const sections = )[^\n]*(;\n)", script_data, 1),
        (r"(const totalCount = )\d+(;)", str(total), 1),
        (r"(const numSections = )\d+(;)", str(len(sections)), 1),
        (r'(content="A curated and opinionated list of )\d+( resources)', str(total), 2),
        (r"(→</span> )\d+( resources for PMMs)", str(total), 1),
        (r'(<span class="stats-num">)\d+(</span> resources)', str(total), 1),
        (r'(<span class="stats-num">)\d+(</span> categories)', str(len(sections)), 1),
    ):
        page, found = re.subn(pattern, lambda m: m[1] + new + m[2], page, flags=re.S)
        if found != times:
            raise SystemExit(f"index.html has changed: expected {times} of {pattern}, found {found}")
    (HERE / "index.html").write_text(page, encoding="utf-8")
    print(f"index.html: {total} resources in {len(sections)} categories")


if __name__ == "__main__":
    main()
