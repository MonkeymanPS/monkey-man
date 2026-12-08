import json, os, re, urllib.request, urllib.error, datetime, time, unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'words.json'
CATS=['Algemeen','Werkwoorden','Eigenschappen','Uitdrukkingen','Woning','Keuken','Lichaam','Kleding','Verkeer','Werk','Natuur','Gereedschap','Voeding','Sociale communicatie']
def norm(s): return unicodedata.normalize('NFC',s).strip().casefold()
def validate(w):
    if not isinstance(w,dict): return None
    fields=['t','w','a','d','syn','ant','plural','example']
    if any(not isinstance(w.get(k),str) for k in fields): return None
    w={k:unicodedata.normalize('NFC',w[k]).strip() for k in fields}
    if w['t'] not in CATS or w['a'] not in ('','de','het','de/het'): return None
    if not re.fullmatch(r"[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ ’'\-]{1,79}",w['w']): return None
    if not 8<=len(w['d'])<=240 or not 8<=len(w['example'])<=300: return None
    if any(len(w[k])>120 for k in ('syn','ant','plural')): return None
    if w['t'] in ('Werkwoorden','Eigenschappen','Uitdrukkingen') and w['a']: return None
    if w['a'] and not w['plural']: return None
    if any(norm(w[k])==norm(w['w']) for k in ('syn','ant')): return None
    return w

def main():
    db=json.loads(DB.read_text()); base=json.loads((ROOT/'scripts/base-words.json').read_text()); seen={norm(x) for x in base}|{norm(w['w']) for w in db['words']}; token=os.environ['GITHUB_TOKEN']; model=os.getenv('MM_MODEL','openai/gpt-4.1-mini'); added=[]
    # Small requests limit truncation and stay within typical model output limits.
    for batch in range(14):
        cats=[CATS[batch]]
        existing=[w['w'] for w in db['words']+added if w['t'] in cats]
        prompt=f'''Maak 12 nieuwe nuttige Nederlandse woorden voor een volwassen NT2-leerder in België, verdeeld over {cats}. Gebruik gangbare woorden, geen eigennamen, geen dialect. Geef uitsluitend een JSON-object met sleutel words (array). Elk item heeft stringvelden t,w,a,d,syn,ant,plural,example. t is exact een van {cats}. w is het lemma zonder lidwoord (uitdrukkingen volledig). a is de, het, de/het of lege string voor niet-zelfstandige naamwoorden. plural is de correcte meervoudsvorm zonder lidwoord, of 'geen gangbaar meervoud' indien toepasselijk, of leeg voor niet-zelfstandige naamwoorden. d is een korte duidelijke Nederlandse definitie, example een natuurlijke Nederlandse voorbeeldzin. syn en ant alleen als betekenisgetrouw, anders leeg. Vermijd deze bestaande woorden: {json.dumps(base+existing[-350:],ensure_ascii=False)}. Controleer lidwoord en spelling zorgvuldig. Geen verzonnen woorden.'''
        payload={'model':model,'messages':[{'role':'system','content':'Je bent een zorgvuldige Nederlandse taalredacteur. Geef alleen geldige JSON.'},{'role':'user','content':prompt}],'temperature':0.4,'max_tokens':4000,'response_format':{'type':'json_object'}}
        req=urllib.request.Request('https://models.github.ai/inference/chat/completions',data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','Accept':'application/json'},method='POST')
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req,timeout=90) as r:
                    raw=r.read().decode('utf-8')
                    if not raw.strip(): raise ValueError('Leeg HTTP-antwoord van GitHub Models')
                    try: result=json.loads(raw)
                    except json.JSONDecodeError: raise ValueError(f'HTTP {r.status}: geen JSON; content-type {r.headers.get("Content-Type")}; begin antwoord: {raw[:250]}')
                choice=result['choices'][0]
                content=(choice['message'].get('content') or '').strip()
                if not content: raise ValueError(f'Leeg modelantwoord; finish_reason={choice.get("finish_reason")}')
                content=re.sub(r'^```(?:json)?\s*|\s*```$','',content)
                try: rows=json.loads(content)['words']
                except (ValueError, KeyError): raise ValueError(f'Ongeldig modelantwoord; finish_reason={choice.get("finish_reason")}; begin: {content[:250]}')
                if not isinstance(rows,list): raise ValueError('words is geen lijst')
                for row in rows:
                    w=validate(row)
                    if w and norm(w['w']) not in seen: seen.add(norm(w['w'])); added.append(w)
                print(f'Batch {batch+1}: {len(added)} nieuwe woorden tot nu toe',flush=True)
                break
            except urllib.error.HTTPError as e:
                print(f'GitHub Models HTTP {e.code}: {e.read().decode("utf-8",errors="replace")[:500]}',flush=True)
                if e.code in (400,401,403,404,429): raise SystemExit('API-aanvraag geweigerd; controleer bovenstaande melding.')
            except Exception as e:
                print(f'Batch {batch+1}, poging {attempt+1}: {type(e).__name__}: {e}',flush=True)
            time.sleep(5*(attempt+1))
        else:
            break
        time.sleep(3)
    if not added: raise SystemExit('Geen geldige nieuwe woorden; bestaande database blijft behouden.')
    db['words']+=added; db['updated']=datetime.date.today().isoformat(); DB.write_text(json.dumps(db,ensure_ascii=False,indent=2)+'\n'); print(f'{len(added)} nieuwe woorden; totaal uitbreiding {len(db["words"])}')
if __name__=='__main__': main()
