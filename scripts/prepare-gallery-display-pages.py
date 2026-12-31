"""Media repo build-only stage: approved derivative index, only explicitly allowlisted native mirror copies, never the full original archive."""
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
  assert sha==row['sourceSha256']
  if row.get('sourceSegmentedPath'):
   sf=root/'gallery-segmented-original-index.json';data=sf.read_bytes()
   assert hashlib.sha256(data).hexdigest()==row['sourceSegmentedManifestSha256']
   sd=json.loads(data);assert sd['schema']=='trackline-segmented-native-originals.v1'
   matches=[x for x in sd['originals'] if x['sourceSha256']==sha]
   assert len(matches)==1
   x=matches[0];assert x['path']==row['sourceSegmentedPath'] and row['sourceOriginal']=='https://zzl120111.github.io/trackline-media-photos/'+x['path']
   assert [x['width'],x['height'],x['bytes'],x['sourcePage'],x['sourceUrl'],x['credit'],x['license'],x['licenseUrl']]==[row['sourceOriginalWidth'],row['sourceOriginalHeight'],row['sourceOriginalBytes'],row['sourcePage'],row['sourceUrl'],row['credit'],row['license'],row['licenseUrl']]
   assert CC.fullmatch(x['licenseUrl'])
  elif not row['sourceOriginal'].startswith('https://raw.githubusercontent.com/zzl120111/trackline-media-photos/'):
   local=row.get('sourceLocalPath','');proof=row.get('sourceLocalProof',{})
   assert re.fullmatch(r'assets/artist-photos/(?:artist|member)-[a-z0-9-]+\.(?:jpg|png|webp)',local)
   assert row['sourceLocalSha256']==sha and row['sourceOriginal']=='https://zzl120111.github.io/trackline/'+local
   assert proof.get('url')==row['sourceOriginal'] and proof.get('publicVerified') is True and proof.get('httpStatus')==200 and proof.get('verifiedSha256')==sha
   assert proof.get('verifiedWidth')==row['sourceOriginalWidth'] and proof.get('verifiedHeight')==row['sourceOriginalHeight'] and proof.get('verifiedBytes')==row['sourceOriginalBytes']
   assert proof.get('verifiedContentType') in ('image/jpeg','image/png','image/webp') and proof.get('verifiedAt')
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
 mirror_index=root/'gallery-native-mirror-index.json';mirrors=[]
 if mirror_index.exists():
  assert mirror_index.resolve()==mirror_index and mirror_index.is_file() and not mirror_index.is_symlink()
  mirror_doc=json.loads(mirror_index.read_text());assert mirror_doc['schema']=='trackline-gallery-native-mirror.v1'
  mirrors=mirror_doc['entries'];seen=set()
  for v in mirrors:
   rel=v['path'];sha=v['sha256']
   match=re.fullmatch(r'(?:gen-[1-9][0-9]*|unclassified|solo)/display-original/([a-f0-9]{64})\.(jpg|png|webp)',rel)
   assert match and match[1]==sha==v['sourceSha256'] and rel not in files and sha not in seen
   assert CC.fullmatch(v['licenseUrl']) and permitted(v) and v['credit'] and v['sourcePage'].startswith('https://') and v['sourceUrl'].startswith('https://')
   assert re.fullmatch(r'assets/artist-photos/(?:artist|member)-[a-z0-9-]+\.(?:jpg|png|webp)',v['localPath']) and v['profiles']
   f=root/rel;assert f.resolve()==f and f.is_file() and not f.is_symlink()
   b=f.read_bytes();assert len(b)==v['bytes'] and hashlib.sha256(b).hexdigest()==sha
   assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==v['gitBlobSha1']
   with Image.open(f) as im:im.verify()
   with Image.open(f) as im:
    im.load();assert im.format==v['format'] and list(im.size)==[v['width'],v['height']]
    assert {'JPEG':'jpg','PNG':'png','WEBP':'webp'}[im.format]==match[2]
   files[rel]=f;total+=len(b);seen.add(sha)
 assert total+manifest.stat().st_size+(mirror_index.stat().st_size if mirror_index.exists() else 0)<=900_000_000,'Pages media stage exceeds 900MB; preserve current deployment'
 stage.mkdir()
 for rel,f in files.items():
  out=stage/rel;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,out)
 (stage/'.nojekyll').write_bytes(b'')
 shutil.copyfile(manifest,stage/'gallery-display-index.json')
 if mirror_index.exists():shutil.copyfile(mirror_index,stage/'gallery-native-mirror-index.json')
 print(json.dumps(dict(files=len(files),mediaBytes=total,sourceRows=len(doc['sources']),nativeMirrors=len(mirrors)),indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=pathlib.Path);p.add_argument('stage',type=pathlib.Path);p.add_argument('manifest',type=pathlib.Path);a=p.parse_args();prepare(a.root,a.stage,a.manifest)
