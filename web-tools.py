import json
import os
import re
import urllib.parse
import urllib.request
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("web-tools")

SEARXNG_URL = os.getenv("SEARXNG_URL", "http://<IP-VM-GENERAL>:8888").rstrip("/")
JINA_BASE_URL = os.getenv("JINA_BASE_URL", "https://r.jina.ai").rstrip("/")
JINA_API_KEY = os.getenv("JINA_API_KEY", "")
MAX_CHARS = int(os.getenv("MAX_EXTRACT_CHARS", "5000"))


def clean_markdown(text: str, max_chars: int = MAX_CHARS) -> str:
  text = re.sub(r"!\[[^\]]*\]\([^\)]+\)", "", text)
  text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
  text = re.sub(r"\n{3,}", "\n\n", text).strip()

  if len(text) > max_chars:
    cut = text.rfind("\n", 0, max_chars)
    if cut == -1:
      cut = max_chars
    text = (
        text[:cut].rstrip()
        + "\n\n[CONTENT TRUNCATED — stop and answer based on the text above.]"
    )

  return text


@mcp.tool()
def search(query: str, limit: int = 5) -> str:
  """Search the web using SearXNG and return concise title, URL, and snippet."""
  q = urllib.parse.quote(query.strip())
  url = f"{SEARXNG_URL}/search?q={q}&format=json"
  req = urllib.request.Request(url, headers={"User-Agent": "hermes-web-mcp/1.0"})

  try:
    with urllib.request.urlopen(req, timeout=10) as resp:
      data = json.loads(resp.read().decode("utf-8"))
  except Exception as e:
    return f"Search error: {e}"

  results = data.get("results", [])[: max(1, min(limit, 5))]
  if not results:
    return "No results found."

  lines = []
  for r in results:
    title = r.get("title", "").strip()
    link = r.get("url", "").strip()
    snippet = r.get("content", "").strip()[:220]
    lines.append(f"- {title}\n  {link}\n  {snippet}")
  return "\n".join(lines)


@mcp.tool()
def fetch(url: str) -> str:
  """Fetch a web page as clean Markdown via Jina Reader."""
  target = url.strip()
  if not (target.startswith("http://") or target.startswith("https://")):
    return "Error: URL must start with http:// or https://"

  jina_url = f"{JINA_BASE_URL}/{target}"
  headers = {
      "Accept": "text/markdown",
      "X-Return-Format": "markdown",
      "User-Agent": "hermes-web-mcp/1.0",
  }
  if JINA_API_KEY:
    headers["Authorization"] = f"Bearer {JINA_API_KEY}"

  req = urllib.request.Request(jina_url, headers=headers)
  try:
    with urllib.request.urlopen(req, timeout=15) as resp:
      text = resp.read().decode("utf-8", errors="replace")
      return clean_markdown(text, MAX_CHARS)
  except Exception as e:
    return f"Fetch error: {e}"


if __name__ == "__main__":
  mcp.run(transport="stdio")
