"""Media repo build-only stage: approved derivative index, never original archive files."""
import argparse,hashlib,json,pathlib,re,shutil
from PIL import Image
RX=re.compile(r'^(?:gen-[1-9][0-9]*|unclassified|solo)/display/([0-9a-f]{64})/([0-9a-f]{64})\.webp$')
CC=re.compile(r'^https://creativecommons\.org/licenses/(?:by|by-sa)/(?:2\.0|2\.5|3\.0|4\.0)/?$')
def permitted(v):
 u=v['licenseUrl'];label=v['license']
 return bool(not re.search(r'\bND\b|NoDerivatives|禁止改作|禁止修改',label,re.I) and (CC.fullmatch(u) or (u.startswith('https://www.kogl.or.kr/') and re.search(r'KOGL\s*(?:Type\s*)?1\b|공공누리\s*제?1유형',label,re.I))))
def prepare(root,stage,manifest):
 root=root.resolve();stage=stage.resolve()
 if stage.name!='public' or stage==root or stage.exists():raise ValueError('Require fresh isolated public directory')
 doc=json.loads(manifest.read_text());assert doc['schema']=='trackline-gallery-display-index.v1'
 files={};total=0
 for sha,row in doc['sources'].items():
  assert sha==row['sourceSha256'] and row['sourceOriginal'].startswith('https://raw.githubusercontent.com/zzl120111/trackline-media-photos/')
  for v in row['variants']:
   rel=v['path'];m=RX.fullmatch(rel)
   assert m and m[1]==sha and m[2]==v['sha256'] and v['sourceSha256']==sha
   assert v['strictHd'] is False and v['derivedDisplay'] is True and v['mime']=='image/webp'
   assert v['licenseUrl']==row['licenseUrl'] and permitted(v) and v['credit']==row['credit'] and v['sourcePage']==row['sourcePage']
   assert v['previewProof']==[sha,v['sha256'],rel,v['width'],v['height'],v['bytes'],row['sourcePage'],row['credit'],row['license'],row['licenseUrl'],row['sourceOriginal']]
   f=root/rel;assert f.resolve()==f and f.is_file() and not f.is_symlink()
   b=f.read_bytes();assert len(b)==v['bytes'] and hashlib.sha256(b).hexdigest()==v['sha256']
   with Image.open(f) as im:im.verify()
   with Image.open(f) as im:im.load();assert im.format=='WEBP' and list(im.size)==[v['width'],v['height']]
   assert 1200<=max(v['width'],v['height'])<=3000 and min(v['width'],v['height'])>=720
   if rel not in files:files[rel]=f;total+=len(b)
 assert total+manifest.stat().st_size<=900_000_000,'Pages derivative stage exceeds 900MB; preserve current deployment'
 stage.mkdir()
 for rel,f in files.items():
  out=stage/rel;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,out)
 (stage/'.nojekyll').write_bytes(b'')
 shutil.copyfile(manifest,stage/'gallery-display-index.json')
 print(json.dumps(dict(files=len(files),mediaBytes=total,sourceRows=len(doc['sources'])),indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=pathlib.Path);p.add_argument('stage',type=pathlib.Path);p.add_argument('manifest',type=pathlib.Path);a=p.parse_args();prepare(a.root,a.stage,a.manifest)
