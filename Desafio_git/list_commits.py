#!/usr/bin/env python3
import os
import sys
import requests
from urllib.parse import urlparse, unquote, quote
from datetime import datetime, timezone

# Intentamos usar zoneinfo (Py3.9+); si falla, nos quedamos en UTC
try:
    from zoneinfo import ZoneInfo
    LOCAL_TZ = ZoneInfo("America/Argentina/Mendoza")
except Exception:
    LOCAL_TZ = timezone.utc

GITHUB_API = "https://api.github.com"
API_VERSION = "2022-11-28"  # GitHub REST API version

def parse_owner_repo(repo_url_or_slug: str):
    """
    Acepta:
      - URL: https://github.com/owner/repo
      - 'owner/repo'
    Devuelve (owner, repo) correctamente decodificados.
    """
    if repo_url_or_slug.startswith("http://") or repo_url_or_slug.startswith("https://"):
        p = urlparse(repo_url_or_slug)
        parts = [x for x in p.path.split("/") if x]
        if len(parts) < 2:
            raise ValueError("No pude extraer owner/repo de la URL proporcionada.")
        owner, repo = parts[0], parts[1]
    else:
        if "/" not in repo_url_or_slug:
            raise ValueError("Formato inválido. Usa 'owner/repo' o URL de GitHub.")
        owner, repo = repo_url_or_slug.split("/", 1)

    # GitHub API requiere path-url-encoding para nombres con espacios o símbolos
    return unquote(owner), unquote(repo)

def iso_to_local(iso_str: str) -> str:
    # GitHub entrega ISO8601 con 'Z' -> UTC
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    return dt.astimezone(LOCAL_TZ).strftime("%Y-%m-%d %H:%M:%S %Z")

def get_last_commits(owner: str, repo: str, per_page: int = 5):
    token = os.getenv("GITHUB_TOKEN", "").strip()
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    # Ojo con repos con puntos/espacios/acentos: hacer quote en el path
    owner_q = quote(owner, safe="")
    repo_q  = quote(repo,  safe="")
    url = f"{GITHUB_API}/repos/{owner_q}/{repo_q}/commits"
    params = {"per_page": per_page}

    resp = requests.get(url, headers=headers, params=params, timeout=30)
    if resp.status_code != 200:
        raise SystemExit(
            f"Error {resp.status_code} al consultar commits: {resp.text}"
        )
    return resp.json()

def main():
    # Permite pasar el repo por argumento; si no, usa el del enunciado
    default_repo_url = "https://github.com/pablonadal/Distancia-real-vs.-distancia-ptima-seg-n-maps"
    repo_input = sys.argv[1] if len(sys.argv) > 1 else default_repo_url
    owner, repo = parse_owner_repo(repo_input)

    commits = get_last_commits(owner, repo, per_page=5)

    rows = []
    for c in commits:
        sha_full = c.get("sha", "")
        sha_short = sha_full[:7] if sha_full else ""
        commit_obj = c.get("commit", {}) or {}
        author_obj = commit_obj.get("author", {}) or {}
        author_name = author_obj.get("name") or (c.get("author") or {}).get("login") or "Desconocido"
        message = (commit_obj.get("message") or "").strip()
        # Si querés solo el título del commit, descomenta la siguiente línea:
        # message = message.splitlines()[0]
        date_iso = author_obj.get("date") or ""
        when_local = iso_to_local(date_iso) if date_iso else "—"

        rows.append({
            "autor": author_name,
            "hash": sha_short,
            "mensaje": message,
            "fecha_hora": when_local,
        })

    # Salida bonita en texto y también JSON para integraciones
    print("\nÚltimos 5 commits de {}/{}:\n".format(owner, repo))
    for r in rows:
        print(f"- [{r['hash']}] {r['mensaje']}")
        print(f"  Autor: {r['autor']}")
        print(f"  Fecha: {r['fecha_hora']}\n")

    # Descomenta si querés obtener la salida estructurada en JSON:
    # print(json.dumps(rows, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
