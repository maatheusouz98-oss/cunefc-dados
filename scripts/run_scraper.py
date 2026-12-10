#!/usr/bin/env python3
"""Bootstrap SofaScore follows, sync current seasons and publish normalized JSON."""
from __future__ import annotations
import json, os, subprocess, sys, time, unicodedata, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path("/workspace")
DATA_DIR=ROOT/".work"/"data"
PUBLIC_DIR=ROOT/"public"
CONFIG=ROOT/"config"/"competitions.json"
BASE_URL="http://127.0.0.1:8765"
ENV=os.environ.copy()
ENV["SOFASCORE_STORAGE__DATA_DIR"]=str(DATA_DIR)
ENV.setdefault("PYTHONUNBUFFERED","1")

def norm(value):
    value=unicodedata.normalize("NFKD",value.casefold())
    return "".join(ch for ch in value if not unicodedata.combining(ch))

def api(path,payload=None):
    body=None if payload is None else json.dumps(payload).encode()
    req=urllib.request.Request(BASE_URL+path,data=body,headers={"Content-Type":"application/json"} if body is not None else {},method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req,timeout=90) as response:
        return json.loads(response.read().decode())

def cli(*args,allow_empty=False):
    command=["ssc",*args]
    print("+"," ".join(command),flush=True)
    result=subprocess.run(command,cwd=ROOT,env=ENV)
    if result.returncode and not allow_empty:
        raise subprocess.CalledProcessError(result.returncode,command)
    return result.returncode

def wait_api(process):
    for _ in range(90):
        if process.poll() is not None:
            raise RuntimeError("O servidor local do scraper encerrou antes de ficar pronto.")
        try:
            api("/health")
            print("API local pronta.",flush=True)
            return
        except Exception:
            time.sleep(2)
    raise TimeoutError("A API local do scraper não ficou pronta a tempo.")

def bootstrap():
    config=json.loads(CONFIG.read_text(encoding="utf-8"))
    existing=api("/api/v1/follows").get("data",[])
    existing_ids={row.get("id") for row in existing}
    selected=[]
    for item in config:
        try:
            hits=api("/api/v1/tournaments/search",{"q":item["query"],"sport":"football","kinds":["tournament"]}).get("data",[])
        except Exception as exc:
            print(f"AVISO: busca falhou para {item['query']!r}: {exc}",flush=True)
            continue
        needle=norm(item["contains"])
        country_name=norm(item.get("country_name",""))
        candidates=[
            hit for hit in hits
            if hit.get("kind")=="tournament"
            and needle in norm(hit.get("name",""))
            and hit.get("sport")=="football"
            and (not country_name or country_name in norm((hit.get("country") or {}).get("name","")))
        ]
        if not candidates:
            print(f"AVISO: competição não identificada com segurança: {item['query']}",flush=True)
            continue
        hit=candidates[0]
        fid=f"tournament:{hit['id']}"
        if fid not in existing_ids:
            try:
                api("/api/v1/follows",{"kind":"tournament","entity_id":hit["id"],"name":hit["name"],"sport":"football","seasons":"current","live":False,"enabled":True})
                existing_ids.add(fid)
                print(f"Seguindo: {hit['name']} ({hit['id']})",flush=True)
            except urllib.error.HTTPError as exc:
                if exc.code!=409:
                    raise
                print(f"Já seguida: {hit['name']}",flush=True)
        selected.append({"id":hit["id"],"name":hit["name"]})
    if not selected:
        raise RuntimeError("Nenhuma competição foi identificada; nada será publicado.")
    print(f"Competições identificadas: {len(selected)}",flush=True)
    return selected

def publish(dataset,competitions):
    jsonl=PUBLIC_DIR/f"{dataset}.jsonl"
    output=PUBLIC_DIR/f"{dataset}.json"
    rc=cli("export","--dataset",dataset,"--out",str(jsonl),"--force",allow_empty=True)
    rows=[]
    if jsonl.exists():
        with jsonl.open(encoding="utf-8") as stream:
            rows=[json.loads(line) for line in stream if line.strip()]
        jsonl.unlink()
    elif rc not in (0,1):
        raise RuntimeError(f"Falha ao exportar {dataset}: código {rc}")
    payload={"source":"sofascore_scraper","dataset":dataset,"schema_version":1,"updated_at_utc":datetime.now(timezone.utc).isoformat(),"count":len(rows),"competitions":competitions,"data":rows}
    output.write_text(json.dumps(payload,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    print(f"Publicado {output.name}: {len(rows)} registros",flush=True)

def main():
    DATA_DIR.mkdir(parents=True,exist_ok=True)
    PUBLIC_DIR.mkdir(parents=True,exist_ok=True)
    server=subprocess.Popen(["ssc","serve","--host","127.0.0.1","--port","8765"],cwd=ROOT,env=ENV)
    try:
        wait_api(server)
        competitions=bootstrap()
    finally:
        server.terminate()
        try: server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
    cli("sync")
    for dataset in ("events","slices","changes","standings"):
        publish(dataset,competitions)

if __name__=="__main__":
    try: main()
    except Exception as exc:
        print(f"ERRO: {exc}",file=sys.stderr,flush=True)
        raise
