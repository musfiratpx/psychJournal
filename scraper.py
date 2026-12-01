"""

Usage:
    python scraper.py    # collect new articles in the configured date range

Settings (date range, file names):
 config.py; journals in journals.py.

"""

import csv
import os
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

import config
from journals import AUTISM_QUERY, JOURNALS, PSYCH_FILTER_JOURNALS, PSYCH_QUERY

HERE = Path(__file__).parent
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
API_KEY = os.environ.get("NCBI_API_KEY")
EMAIL = os.environ.get("NCBI_EMAIL")
DELAY = 0.11 if API_KEY else 0.35 
ESEARCH_LIMIT = 9999 

FIELDS = ["Journal", "Article Title", "Authors", "Abstract", "Published Date", "Issue Date",
          "PMID", "DOI", "URL", "Date Added"]
LOG_FIELDS = ["Run Time", "Status", "New Articles", "Total Articles", "Duration (s)", "Per Journal", "Error"]

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


class Tee:
    """Send terminal output to the console and a log file at the same time."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, s):
        for st in self.streams:
            st.write(s)
            st.flush()

    def flush(self):
        for st in self.streams:
            st.flush()


# ---------------------------------------------------------------- PubMed API

def _params(**extra):
    p = {"db": "pubmed", "tool": "psychJournal-scraper", **extra}
    if API_KEY:
        p["api_key"] = API_KEY
    if EMAIL:
        p["email"] = EMAIL
    return p


def _get(endpoint, **params):
    for attempt in range(5):
        try:
            r = requests.get(f"{EUTILS}/{endpoint}", params=_params(**params), timeout=60)
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)
            continue
        time.sleep(DELAY)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
        return r
    r.raise_for_status()


def search(journal, issn):
    term = f"{issn}[is] AND {AUTISM_QUERY} AND hasabstract"
    if journal in PSYCH_FILTER_JOURNALS:
        term += f" AND {PSYCH_QUERY}"
    res = _get("esearch.fcgi", term=term, mindate=config.START_DATE, maxdate=config.END_DATE,
               datetype="pdat", retmax=ESEARCH_LIMIT, retmode="json").json()["esearchresult"]
    if int(res["count"]) > ESEARCH_LIMIT:
        print(f"  WARNING: {journal} has {res['count']} matches; only the first {ESEARCH_LIMIT} are fetched")
    return res["idlist"]


def _text(el):
    return el.get_text().strip() if el is not None else ""


def _iso_date(el):
    """Turn a PubMed date element into YYYY-MM-DD (or YYYY-MM / YYYY if parts are missing)."""
    if el is None:
        return ""
    year = _text(el.find("Year"))
    if not year:
        return _text(el.find("MedlineDate"))[:4]  
    month = _text(el.find("Month"))
    month = MONTHS.get(month[:3].lower(), month) if month else ""
    day = _text(el.find("Day"))
    out = year
    if month:
        out += f"-{int(month):02d}"
        if day:
            out += f"-{int(day):02d}"
    return out


def fetch(pmids, today):
    if not pmids:
        return []
    r = _get("efetch.fcgi", id=",".join(pmids), retmode="xml")
    soup = BeautifulSoup(r.content, "xml") 
    rows = []
    for art in soup.find_all("PubmedArticle"):
        pmid = _text(art.find("PMID"))
        a = art.find("Article")

        authors = []
        author_list = a.find("AuthorList")
        for au in author_list.find_all("Author") if author_list else []:
            last, first = _text(au.find("LastName")), _text(au.find("ForeName"))
            name = f"{first} {last}".strip() or _text(au.find("CollectiveName"))
            if name:
                authors.append(name)

        parts = []
        abstract = a.find("Abstract")
        for ab in abstract.find_all("AbstractText") if abstract else []:
            label = ab.get("Label")
            txt = _text(ab)
            parts.append(f"{label}: {txt}" if label else txt)

        journal = a.find("Journal")
        issue_date = _iso_date(journal.find("PubDate"))
        published = _iso_date(a.find("ArticleDate", recursive=False)) or issue_date

        id_list = art.find("PubmedData").find("ArticleIdList", recursive=False)
        doi_tag = id_list.find("ArticleId", IdType="doi") if id_list else None
        doi = _text(doi_tag)

        rows.append({
            "Journal": _text(journal.find("Title")),
            "Article Title": _text(a.find("ArticleTitle")),
            "Authors": "; ".join(authors),
            "Abstract": "\n".join(parts),
            "Published Date": published,
            "Issue Date": issue_date,
            "PMID": pmid,
            "DOI": doi,
            "URL": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            "Date Added": today,
        })
    return rows


# ---------------------------------------------------------------- CSV helpers

def read_csv(path, fields):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != fields:
            sys.exit(f"ERROR: {path.name} has different columns than expected.\n"
                     f"  found:    {reader.fieldnames}\n  expected: {fields}\n"
                     f"Rename or delete the old file and run again.")
        return list(reader)


def append_csv(path, fields, rows):
    new_file = not path.exists()
    with path.open("a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new_file:
            w.writeheader()
        w.writerows(rows)


def keep(row):
    """PubMed's date filter also matches articles that went online years before their print
    issue, so re-check the actual published date against the configured range."""
    start, end = config.START_DATE.replace("/", "-"), config.END_DATE.replace("/", "-")
    pub = row["Published Date"]
    return bool(row["Abstract"]) and bool(pub) and start[:len(pub)] <= pub <= end[:len(pub)]


# ---------------------------------------------------------------- main

def run():
    today = datetime.now().strftime("%Y-%m-%d")
    out = HERE / config.ARTICLES_CSV
    existing = read_csv(out, FIELDS)
    seen = {r["PMID"] for r in existing}
    print(f"Date range: {config.START_DATE} to {config.END_DATE}  |  already have {len(seen)} articles\n")

    per_journal, added = {}, []
    for journal, issn in JOURNALS.items():
        ids = [i for i in search(journal, issn) if i not in seen]
        rows = []
        for i in range(0, len(ids), 100):
            rows.extend(fetch(ids[i:i + 100], today))
        rows = [r for r in rows if keep(r)]
        append_csv(out, FIELDS, rows) 
        seen.update(r["PMID"] for r in rows)
        added.extend(rows)
        per_journal[journal] = len(rows)
        print(f"  {journal:<68} {len(rows):>5} new")

    print(f"\n{len(added)} new articles  |  {len(seen)} total  ->  {out}")
    summary = ", ".join(f"{j}: {n}" for j, n in per_journal.items() if n)
    return len(added), len(seen), summary


def main():
    start = datetime.now()
    log_dir = HERE / config.LOG_DIR
    log_dir.mkdir(exist_ok=True)
    log_file = (log_dir / f"run_{start:%Y-%m-%d_%H%M%S}.log").open("w", encoding="utf-8")
    sys.stdout = Tee(sys.__stdout__, log_file)

    print(f"=== psychJournal scraper  |  {start:%Y-%m-%d %H:%M:%S} ===")
    log = {"Run Time": f"{start:%Y-%m-%d %H:%M:%S}", "Status": "SUCCESS", "New Articles": 0,
           "Total Articles": "", "Duration (s)": "", "Per Journal": "", "Error": ""}
    try:
        new, total, summary = run()
        log.update({"New Articles": new, "Total Articles": total, "Per Journal": summary})
    except BaseException as e:
        if isinstance(e, SystemExit) and not e.code:
            raise
        traceback.print_exc(file=sys.stdout)
        log.update({"Status": "FAILED", "Error": str(e) or type(e).__name__})

    log["Duration (s)"] = round((datetime.now() - start).total_seconds())
    append_csv(HERE / config.RUN_LOG_CSV, LOG_FIELDS, [log])

    print(f"\n=== {log['Status']}  |  {log['New Articles']} new  |  {log['Duration (s)']}s  |  "
          f"log: logs/{Path(log_file.name).name} ===")
    log_file.close()
    sys.stdout = sys.__stdout__
    sys.exit(0 if log["Status"] == "SUCCESS" else 1)


if __name__ == "__main__":
    main()
