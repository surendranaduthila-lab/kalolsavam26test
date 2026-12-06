import json
from datetime import datetime
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://ulsavam.kite.kerala.gov.in/2026/subdistrict-kalolsavam-2026/index.php/home/subdistrictHome/134/R0hKV0NVM1BiRGd2OGM5U1Z3YloyZz09"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) KalolsavamDashboard/1.0"}

def fetch_soup(url):
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    return BeautifulSoup(resp.text, "html.parser")

def parse_table(soup):
    table = soup.find("table")
    if not table:
        return []
    rows = []
    headers = [th.get_text(strip=True) for th in table.find_all("th")]
    for tr in table.find_all("tr"):
        cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if not cells:
            continue
        if headers and len(headers) == len(cells):
            rows.append(dict(zip(headers, cells)))
        else:
            rows.append({"cols": cells})
    return rows

def sync():
    home_soup = fetch_soup(BASE_URL)
    
    # Extract category links (LP/UP/HS/HSS General, Sanskrit, Arabic)
    categories = {}
    for a in home_soup.find_all("a", href=True):
        if "View school points" in a.get_text():
            raw_text = a.get_text(" ", strip=True).replace("View school points", "").replace("→", "")
            cat_name = " ".join(raw_text.split())
            cat_url = urljoin(BASE_URL, a["href"])
            try:
                cat_soup = fetch_soup(cat_url)
                categories[cat_name] = {
                    "url": cat_url,
                    "schools": parse_table(cat_soup)
                }
            except Exception as e:
                categories[cat_name] = {"url": cat_url, "schools": [], "error": str(e)}

    # Extract latest results table if published on home page
    latest_results = parse_table(home_soup)

    output = {
        "subdistrict": "Irikur",
        "source_url": BASE_URL,
        "last_updated": datetime.now().strftime("%d-%m-%Y %I:%M:%S %p"),
        "categories": categories,
        "latest_results": latest_results
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"[{output['last_updated']}] Synced {len(categories)} categories successfully.")

if __name__ == "__main__":
    sync()
