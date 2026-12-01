# psychJournal
# psych journals:
# Autism (SAGE), JADD, Autism Research, Molecular Autism, Developmental Science, Developmental Cognitive Neuroscience, Biological Psychiatry, JCPP, JAACAP, JAMA Psychiatry, Molecular Psychiatry, PNAS #

## Scraper

Collects autism-related articles (with abstracts) published **2021-01-01 to 2026-12-31**
from the journals above, using the official PubMed API & appends to `articles.csv`.
Re-running only adds articles that aren't listed.

One-time setup (creates a project virtual environment, which VS Code uses automatically):

```
py -3.14 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

Run:

```
.venv\Scripts\python scraper.py
```

Results come from the PubMed API (publisher sites such as SAGE and Wiley block scrapers with
403 errors); the XML responses are parsed with BeautifulSoup.

**Output**
- `articles.csv` - Journal, Article Title, Authors, Abstract, Published Date (first online
  publication, YYYY-MM-DD), Issue Date, PMID, DOI, URL, Date Added
- `run_log.csv` - one row per run: time, status, new articles, total, per-journal counts
- `logs/` - terminal output of every run

**Settings** - date range and file names: `config.py`. Journals and keywords: `journals.py`.
