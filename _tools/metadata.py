"""Run python _tools/metadata.py after editing the pages (Python 3.10+, pip install lxml).
Add each new writing.html article's stable id, publication date, version and
summary below. Bump its version on substantive revisions. Commit the generated
files with the source. Use --check to detect stale outputs without writing.
"""
import json
import re
import sys
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.etree import ElementTree as ET

from lxml import html

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://jc-leon.com/"
NAME = "Juan Carlos León Villarreal"
CONTEXT = "https://schema.org"
WRITING = BASE + "writing.html"
FEED = BASE + "feed.xml"
DEMO = BASE + "demo.html"
NOTES = {
    "refusal": ("2026-12-23", "2", "Testing whether a model recognizes revocation, whether a booking service enforces it and how a traveler can correct a mistaken denial."),
    "effect": ("2026-12-23", "1", "A bank account freeze illustrates the gap between a court order taking effect and a customer regaining access."),
    "act": ("2026-12-23", "2", "How a licensing decision can serve as a unit of automation and what a payment service must still establish."),
    "law": ("2026-12-23", "1", "The corporation and the Mexican amparo illustrate how legal inventions change what people can do."),
    "personhood": ("2026-12-23", "1", "A disputed purchase raises questions of delegation, attribution and recovery that legal personality alone cannot settle."),
}
person = {
    "@type": "Person", "@id": BASE + "#person", "name": NAME, "url": BASE,
    "alternateName": ["Juan Carlos Leon Villarreal", "Juan Carlos León"],
    "givenName": "Juan Carlos", "familyName": "León Villarreal",
    "jobTitle": "Chief Legal Technologist",
    "worksFor": {"@type": "Organization", "name": "Bluprynt", "url": "https://bluprynt.com/"},
    "affiliation": {"@type": "Organization", "name": "Checklist", "url": "https://checklist-mx.com/"},
    "sameAs": ["https://www.linkedin.com/in/jcleonvil", "https://github.com/jcleonv"],
}
author = {key: person[key] for key in ("@type", "@id", "name", "url")}
experiment = {
    "@type": "WebApplication", "@id": DEMO + "#app", "url": DEMO,
    "name": "A Power of Attorney for Machines", "author": author,
    "inLanguage": "en", "applicationCategory": "EducationalApplication",
    "browserRequirements": "JavaScript", "operatingSystem": "Any",
    "description": "A browser simulation of a revocable travel mandate. It creates no bookings, payments or legal instruments.",
    "featureList": [
        "Only airfare to the selected destination qualifies.",
        "The USD ceiling applies per purchase. The ceiling and last valid UTC day are inclusive.",
        "Revocation denies the proposal. An unavailable record produces an indeterminate result and pauses the purchase.",
        "Checks run locally against simulated inputs. No external authority is verified.",
    ],
    "isBasedOn": {"@id": WRITING + "#refusal"},
}
pages = {file: (ROOT / file).read_text(encoding="utf8") for file in
         ("index.html", "es.html", "cv.html", "writing.html", "demo.html")}
articles = html.fromstring(pages["writing.html"]).xpath("//article")
ids = [a.get("id") for a in articles]
if len(ids) != len(set(ids)) or set(ids) != set(NOTES):
    sys.exit("Each article must have a unique id and matching NOTES entry.")

rss = ET.Element("rss", version="2.0")
channel = ET.SubElement(rss, "channel")
ET.SubElement(channel, "title").text = NAME + " — Writing"
ET.SubElement(channel, "link").text = WRITING
ET.SubElement(channel, "description").text = "Short notes on law, software and delegated authority."
ET.SubElement(channel, "language").text = "en"
ET.register_namespace("atom", "http://www.w3.org/2005/Atom")
ET.SubElement(channel, "{http://www.w3.org/2005/Atom}link",
              href=FEED, rel="self", type="application/rss+xml")
notes, citations = [], []
for article in sorted(articles, key=lambda a: NOTES[a.get("id")][0], reverse=True):
    slug = article.get("id")
    date, version, summary = NOTES[slug]
    url = WRITING + "#" + slug
    title = article.find("h2").text_content().strip()
    note = {
        "@type": "Article", "@id": url, "url": url, "headline": title,
        "author": author, "inLanguage": "en", "genre": "Short note",
        "creativeWorkStatus": "Published", "datePublished": date,
        "version": version, "abstract": summary, "isAccessibleForFree": True,
    }
    if slug == "refusal":
        note["mentions"] = {"@id": experiment["@id"], "url": DEMO}
    notes.append(note)
    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = title
    ET.SubElement(item, "link").text = url
    ET.SubElement(item, "guid", isPermaLink="true").text = url
    ET.SubElement(item, "description").text = summary
    published = datetime.fromisoformat(date).replace(tzinfo=timezone.utc)
    ET.SubElement(item, "pubDate").text = format_datetime(published, usegmt=True)
    citations.append(f"""@misc{{LeonVillarreal{date[:4]}{slug.title()},
  author = {{León Villarreal, Juan Carlos}},
  title = {{{{{title}}}}},
  year = {{{date[:4]}}},
  url = {{{url}}},
  note = {{Online note, version {version}}}
}}""")
ET.indent(rss)
outputs = {"feed.xml": ET.tostring(rss, encoding="utf-8", xml_declaration=True).decode() + "\n",
           "citations.bib": "\n\n".join(citations) + "\n"}


def encode(data):
    return json.dumps({"@context": CONTEXT, **data}, ensure_ascii=False, indent=2) + "\n"


for file, data in [("person.json", person), ("research.json", {"@graph": notes}),
                   ("experiments.json", {"@graph": [experiment]})]:
    outputs[file] = encode(data)

site = {"@type": "WebSite", "@id": BASE + "#website", "url": BASE,
        "name": NAME, "publisher": author}
languages = {"en": BASE, "es": BASE + "es.html", "x-default": BASE}
sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
for file, source in pages.items():
    doc = html.fromstring(source)
    url = doc.xpath('//link[@rel="canonical"]/@href')[0]
    expected = BASE if file == "index.html" else BASE + file
    if url != expected:
        sys.exit(f"Incorrect canonical URL for {file}")
    ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = url
    alternates = ""
    if file in ("index.html", "es.html"):
        alternates = "".join(
            f'<link rel="alternate" hreflang="{lang}" href="{href}">\n'
            for lang, href in languages.items()
        )
    page = {"@type": "ProfilePage", "@id": url + "#page", "url": url,
            "name": doc.findtext("head/title"), "inLanguage": doc.get("lang"),
            "mainEntity": person}
    dataset = "person.json"
    if file == "writing.html":
        page.update({"@type": "CollectionPage", "mainEntity": notes, "author": author})
        dataset = "research.json"
    elif file == "demo.html":
        page.update({"@type": "WebPage", "mainEntity": experiment})
        dataset = "experiments.json"
    page["isPartOf"] = site if file == "index.html" else {"@id": site["@id"]}
    page["description"] = doc.xpath('//meta[@name="description"]/@content')[0]
    payload = encode(page).replace("<", r"\u003c")
    block = f"""<!-- metadata:start -->
<meta name="author" content="{NAME}">
<meta property="og:site_name" content="{NAME}">
{alternates}<link rel="alternate" type="application/rss+xml" title="{NAME} — Writing" href="/feed.xml">
<link rel="describedby" type="application/json" href="/{dataset}">
<script type="application/ld+json">
{payload}</script>
<!-- metadata:end -->"""
    source = re.sub(r"<!-- metadata:start -->.*?<!-- metadata:end -->\n", "", source, flags=re.S)
    outputs[file] = source.replace("</head>", block + "\n</head>")

ET.indent(sitemap)
outputs["sitemap.xml"] = ET.tostring(sitemap, encoding="utf-8", xml_declaration=True).decode() + "\n"
outputs["robots.txt"] = f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n"

stale = []
for file, content in outputs.items():
    path = ROOT / file
    if "--check" in sys.argv:
        if not path.exists() or path.read_text(encoding="utf8") != content:
            stale.append(file)
    else:
        path.write_text(content, encoding="utf8")
if stale:
    sys.exit("Regenerate metadata for " + ", ".join(stale))
