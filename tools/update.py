"""Daily prices: reads each chain's own price and promotion files, writes prices/<shop>.json for the app.

Shufersal is read from its public price-transparency site. Hazi Hinam's site does not answer servers abroad, so it is
read from the open dataset erlichsefi/israeli-supermarkets-2024 on Kaggle (CC BY-NC-SA 3.0 IGO).
A shop whose files fail or look wrong keeps yesterday's file."""
import csv,datetime as dt,gzip,html,io,json,pathlib,re,sys,urllib.parse,urllib.request,zipfile
from zoneinfo import ZoneInfo
import xml.etree.ElementTree as ET
ROOT=pathlib.Path(__file__).parent.parent
NOW=dt.datetime.now(ZoneInfo('Asia/Jerusalem'));DAY=NOW.date().isoformat()
csv.field_size_limit(10**8)
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'hakupait price reader'}),timeout=180) as r:return r.read()
def num(x):
    try:return float(x)
    except (TypeError,ValueError):return 0.0
def blank(x):return '' if x in(None,'NO_BODY',"''") else str(x).strip()

def shufersal(store):
    def file(cat):
        page=get(f'https://prices.shufersal.co.il/FileObject/UpdateCategory?catID={cat}&storeId={store}').decode()
        link=html.unescape(re.search(r'href="(https://[^"]*blob[^"]+)"',page)[1])
        return ET.fromstring(gzip.decompress(get(link))),re.search(r'-(20\d{6})-',link)[1]
    px,day=file(2);pm,_=file(4)
    items={i.findtext('ItemCode'):dict(name=i.findtext('ItemName'),price=num(i.findtext('ItemPrice')),kg=i.findtext('bIsWeighted')=='1',sold=i.findtext('LastSaleDateTime') or '') for i in px.iter('Item')}
    promos=[]
    for p in pm.iter('Promotion'):
        t=lambda k:blank(p.findtext(k));G=p.findall('.//Group')
        promos.append(dict(id=t('PromotionID'),desc=t('PromotionDescription'),start=t('PromotionStartDateTime'),end=t('PromotionEndDateTime'),hours=t('PromotionStartHour')+t('PromotionDays'),club=t('ClubID'),coupon=t('AdditionalIsCoupon'),note=t('Remarks')+t('AdditionalRestrictions'),limit=num(t('RedemptionLimit')),groups=len(G),min=max([num(g.findtext('MinPurchaseAmount')) for g in G] or [0]),
            items=[(i.findtext('ItemCode'),num(i.findtext('MinQty')),num(i.findtext('DiscountedPrice'))) for g in G for i in g.iter('PromotionItem')]))
    return items,promos,f'{day[:4]}-{day[4:6]}-{day[6:]}'

def hazihinam(stores):
    def rows(f):
        b=get('https://www.kaggle.com/api/v1/datasets/download/erlichsefi/israeli-supermarkets-2024/'+urllib.parse.quote('hazihinam/'+f,safe=''))
        if b[:2]==b'PK':z=zipfile.ZipFile(io.BytesIO(b));b=z.read(z.namelist()[0])
        last={}  # an empty cell means "same as the row above"
        for r in csv.DictReader(io.StringIO(b.decode('utf-8-sig','replace'))):
            last.update({k:v for k,v in r.items() if v!=''});yield {k:blank(v) for k,v in last.items()}
    items={};day=''
    for r in rows('price_full_file_hazi_hinam.csv'):
        if r['storeid'] not in stores:continue
        m=re.search(r'-(20\d{6})-',r['file_name']);d=m[1] if m else ''
        k=(d,-stores.index(r['storeid']));old=items.get(r['itemcode'])
        if old and old['k']>k:continue
        items[r['itemcode']]=dict(k=k,name=r['itemname'],price=num(r['itemprice']),kg=r['bisweighted']=='1',sold=r['lastsaledatetime']);day=max(day,d)
    promos={}
    for r in rows('promo_full_file_hazi_hinam.csv'):
        if r['storeid'] not in stores:continue
        m=re.search(r'-(20\d{6})-',r['file_name'])
        if not m or m[1]!=day:continue
        g=json.loads(r['groups'] or '{}').get('group') or [];g=g if isinstance(g,list) else [g];its=[]
        for x in g:
            y=(x.get('promotionitems') or {});y=y.get('promotionitem') if isinstance(y,dict) else None
            for i in (y if isinstance(y,list) else [y] if y else []):its.append((blank(i.get('itemcode')),num(i.get('minqty')),num(i.get('discountedprice'))))
        promos[r['promotionid']]=dict(id=r['promotionid'],desc=r['promotiondescription'],start=r['promotionstartdatetime'],end=r['promotionenddatetime'],hours=r['promotionstarthour']+r['promotiondays'],club=r['clubid'],coupon=r['additionaliscoupon'],note=r['remarks']+r['additionalrestrictions'],limit=num(r['redemptionlimit']),groups=len(g),min=max([num(x.get('minpurchaseamount')) for x in g] or [0]),items=its)
    return items,list(promos.values()),f'{day[:4]}-{day[4:6]}-{day[6:]}'

fmt=lambda x:f'{x:.2f}'.rstrip('0').rstrip('.')
def deals(promos,want,items):
    """code -> best promotion everyone gets today. Anything with a condition the app cannot count is left out."""
    out={};now=NOW.strftime('%Y-%m-%dT%H:%M')
    for p in promos:
        d=p['desc']
        if not(p['start'][:16]<=now<=p['end'][:16]) or p['hours'] or p['coupon']=='1' or not p['club'].startswith('0') or p['groups']!=1 or p['note']:continue
        if re.search('תו זהב|אשראי|כרטיס|מועדון|קופון|מתנה|עובדי',d):continue
        m=p['min'];x=re.search(r'(?:מות\S*|מעל|בקני\S*)\D{0,12}?(\d{2,3})(?!\d)',d)
        if x:m=max(m,float(x[1]))
        elif re.search('מות|מעל|בקני',d) and not m:continue
        for code,q,t in p['items']:
            i=items.get(code)
            if code not in want or not i or t<=0 or not i['price']:continue
            per=t if q<=1 else t/q
            if q>1 and per<.3*i['price']<t<i['price']:per,q=t,q  # some files give the price of one, not of the lot
            if not .15*i['price']<per<i['price']-.005:continue
            dl={};kg=i['kg']
            if q<=1:dl['u']=round(per,2);text=fmt(per)+(' לק"ג' if kg else '')
            else:
                dl.update(q=q,t=round(per*q,2));text=f'{fmt(per)} לק"ג, מ־{fmt(q)} ק"ג' if kg else f'{fmt(q)} ב־{fmt(per*q)}'
            if m:dl['m']=m;text+=f' בקנייה מעל {fmt(m)}'
            if p['limit']:dl['lim']=int(p['limit'])
            k=(bool(m),per)
            if code not in out or k<out[code]['k']:out[code]=dict(k=k,id=p['id'],promo=text,until=p['end'][:10],deal=dl,desc=d)
    return out

bad=[]
for s in json.loads((ROOT/'tools/stores.json').read_text()):
    f=ROOT/'prices'/(s['id']+'.json');old=json.loads(f.read_text()) if f.exists() else {'p':{}}
    try:
        items,promos,day=shufersal(s['stores'][0]) if s['source']=='shufersal' else hazihinam(s['stores'])
        unit={p['id']:p['unit'] for p in json.loads((ROOT/'catalog.json').read_text())['products']};m=dict(s['items'])
        for k,w in s.get('find',{}).items():  # produce whose code changes: the cheapest current one that starts with the name
            c=sorted((i['price'],c) for c,i in items.items() if i['name'].startswith(w) and i['kg']==(unit[k]=='kg') and i['sold'][:10]>=(NOW-dt.timedelta(days=5)).date().isoformat())
            if c:m[k]=[c[0][1],''];print('found',s['id'],k,items[c[0][1]]['name'],c[0][0])
        dl=deals(promos,{c for c,_ in m.values()},items);P={};ids={}
        for d in dl.values():ids[d['id']]=ids.get(d['id'],0)+1
        for k,(c,sku) in m.items():
            i=items.get(c)
            if not i or not i['price']:print('missing',s['id'],k,c);continue
            if i['kg']!=(unit[k]=='kg'):print('unit differs',s['id'],k,i);continue
            o=P[k]={'price':i['price']};d=dl.get(c)
            if sku:o['sku']=sku
            if d:
                o.update(promo=d['promo'],until=d['until'],deal=dict(d['deal'],**({'g':d['id']} if ids[d['id']]>1 and 'q' in d['deal'] else {})))
                print('  ',s['id'],k,i['price'],'|',d['promo'],'|',d['until'],d['deal'],'|',d['desc'])
        age=(NOW.date()-dt.date.fromisoformat(day)).days
        if len(P)<.8*len(old['p']) or len(P)<50:raise ValueError(f'only {len(P)} products')
        if age>7:raise ValueError('file is from '+day)
        f.parent.mkdir(exist_ok=True);f.write_text(json.dumps(dict(label=s['label'],date=day,p=P),ensure_ascii=False,indent=0))
        print('OK',s['id'],day,len(P),'products',sum('promo' in x for x in P.values()),'promotions')
    except Exception as e:bad.append(s['id']);print('KEPT OLD',s['id'],type(e).__name__,e)
if __import__('os').environ.get('DEBUG_PRICES'):
    i,pr,_=shufersal('210');c={'7290000066318','7290002766056','7296073484011','7290116536262','7290115208047'}
    for p in pr:
        if re.search('מות|מעל',p['desc']) and any(x[0] in c for x in p['items']):print('DBG',{k:(v if k!='items' else [x for x in v if x[0] in c][:3]) for k,v in p.items()})
    for w in('אבוקדו','זנגביל','ג\'ינג','גינג','תפוח עץ'):
        for c,x in i.items():
            if x['name'].startswith(w) and x['sold']>='2026-12-28':print('DBG uni',c,x['name'],x['price'],x['kg'])
    i,pr,_=hazihinam(['201','205','219','207'])
    for c,x in i.items():
        if re.search('סמיט|גרני סמ|זנגביל|ג.ינג.ר טרי|שורש סלרי|ואלי|ענב|תפוח עץ|תפוחים|קורונה|סטלה|במיונז|פחם|פחמים',x['name']) and x['sold']>='2026-12-27' and x['price']<80:print('DBG hz',c,x['name'],x['price'],x['kg'])
    n=0
    for p in pr:
        if re.search('מעל|בקני|מותנ',p['desc']) and n<25:n+=1;print('DBG hp',p['desc'],p['min'],p['club'],p['groups'],p['end'],p['items'][:2])
sys.exit(bool(bad) and 1)
