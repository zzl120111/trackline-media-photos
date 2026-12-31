"""Exact reconstruction of independently licensed large media originals from Git source parts.
No network access, no source removal. Called inside isolated media Pages builder.
"""
import hashlib,json,pathlib,re
from PIL import Image
SHA=re.compile(r'^[a-f0-9]{64}$')
PARTROOT=re.compile(r'^(?:gen-[1-9][0-9]*|unclassified|solo)/original-parts/([a-f0-9]{64})/(\d{3})\.bin$')
ORIGROOT=re.compile(r'^(?:gen-[1-9][0-9]*|unclassified|solo)/originals/([a-f0-9]{64})\.(jpg|jpeg|png|webp)$')
CC=re.compile(r'^https://creativecommons\.org/licenses/(?:by|by-sa)/(?:2\.0|2\.5|3\.0|4\.0)/?$')
def sha(b):return hashlib.sha256(b).hexdigest()
def safe_real(root,rel):
 p=root/rel
 if p.resolve()!=p or not p.is_file() or p.is_symlink():raise ValueError('unsafe/missing exact part: '+rel)
 return p
def reconstruct(root,manifest,stage,max_bytes=900_000_000,prior_bytes=0):
 root=root.resolve();stage=stage.resolve()
 assert stage.name=='public' and stage!=root and not stage.is_symlink()
 doc=json.loads(manifest.read_text());assert doc['schema']=='trackline-segmented-native-originals.v1'
 valid=[];seen_paths=set();seen_parts=set();total=0
 for e in doc['originals']:
  assert isinstance(e['bytes'],int) and e['bytes']>0 and SHA.fullmatch(e['sha256'])
  assert CC.fullmatch(e['licenseUrl']) and e['credit'] and e['sourcePage'].startswith('https://') and e['sourceUrl'].startswith('https://')
  m=ORIGROOT.fullmatch(e['path']);assert m and m[1]==e['sha256']==e['sourceSha256'] and e['path'] not in seen_paths
  seen_paths.add(e['path']);expected_part_prefix=e['path'].split('/')[0]+'/original-parts/'+e['sha256']+'/'
  assert isinstance(e['parts'],list) and len(e['parts'])>=2
  buffers=[]
  for i,p in enumerate(e['parts']):
   assert p['sequence']==i and p['path']==expected_part_prefix+str(i).zfill(3)+'.bin' and PARTROOT.fullmatch(p['path'])
   assert p['path'] not in seen_parts and SHA.fullmatch(p['sha256']) and 0<p['bytes']<6_000_000
   seen_parts.add(p['path']);f=safe_real(root,p['path']);b=f.read_bytes()
   assert len(b)==p['bytes'] and sha(b)==p['sha256']
   if 'gitBlobSha1' in p:assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==p['gitBlobSha1']
   buffers.append(b)
  data=b''.join(buffers);assert len(data)==e['bytes'] and sha(data)==e['sha256']
  # All originals fully decode before staging, not merely opening headers.
  import io
  with Image.open(io.BytesIO(data)) as im:im.verify()
  with Image.open(io.BytesIO(data)) as im:
   im.load();assert (im.width,im.height)==(e['width'],e['height']) and im.format==e['format']
   assert {'JPEG':{'jpg','jpeg'},'PNG':{'png'},'WEBP':{'webp'}}[im.format] and m[2] in {'JPEG':{'jpg','jpeg'},'PNG':{'png'},'WEBP':{'webp'}}[im.format]
  valid.append((e,data));total+=len(data)
 assert prior_bytes+total+manifest.stat().st_size<=max_bytes,'Media Pages capacity exceeded, retain prior deployment'
 stage.mkdir(parents=True,exist_ok=True)
 for e,data in valid:
  target=stage/e['path'];target.parent.mkdir(parents=True,exist_ok=True);assert target.parent.resolve()==target.parent and not target.is_symlink()
  if target.exists():assert target.read_bytes()==data,'original existing path differs; preserve bytes'
  else:target.write_bytes(data)
 # Source parts remain untouched in Git/source; public stage has only reconstructed files and attribution.
 (stage/'gallery-segmented-original-index.json').write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':'))+'\n')
 return dict(originals=len(valid),bytes=total,parts=len(seen_parts))
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('root',type=pathlib.Path);p.add_argument('manifest',type=pathlib.Path);p.add_argument('stage',type=pathlib.Path);p.add_argument('--prior-bytes',type=int,default=0);a=p.parse_args();print(json.dumps(reconstruct(a.root,a.manifest,a.stage,prior_bytes=a.prior_bytes),indent=2))
