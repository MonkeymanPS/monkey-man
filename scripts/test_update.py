import json
from update import validate,norm,ROOT,DB
sample=dict(t='Algemeen',w='voorbehoud',a='het',d='beperking bij een toezegging',syn='reserve',ant='',plural='voorbehouden',example='Ik ga akkoord onder voorbehoud.')
assert validate(sample)==sample
assert validate(dict(sample,a='een')) is None
assert validate(dict(sample,plural='')) is None
assert validate(dict(sample,w='<script>')) is None
seen={norm(w) for w in json.loads((ROOT/'scripts/base-words.json').read_text())}
for w in json.loads(DB.read_text())['words']:
    assert validate(w)==w, w
    assert norm(w['w']) not in seen,w
    seen.add(norm(w['w']))
print('Databasecontroles geslaagd.')
