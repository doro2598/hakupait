// Shared storage for the site: Firebase Realtime Database over plain REST, no library.
// Everything lives under lists/<family code>; the code is in the link after # and never in this repository.
{
const ROOT=(window.KUPA_DB||'').replace(/\/+$/,''),KEY='kup.code',get=()=>{try{return localStorage.getItem(KEY)}catch{return null}},save=c=>{try{localStorage.setItem(KEY,c)}catch{}};
const ok=c=>/^[a-z0-9]{24,64}$/.test(c||''),fromText=t=>(String(t).match(/(?:#k=|^)([a-z0-9]{24,64})\s*$/)||[])[1];
let code=fromText(location.hash)||get();
if(!ok(code))code=[...crypto.getRandomValues(new Uint8Array(16))].map(b=>b.toString(16).padStart(2,'0')).join('');
save(code);history.replaceState(null,'','#k='+code);
addEventListener('hashchange',()=>{const c=fromText(location.hash);if(c&&c!==code)join(c)});
function join(c){save(c);try{localStorage.removeItem('kup.docs');localStorage.removeItem('kup.pend')}catch{}history.replaceState(null,'','#k='+c);location.reload()}
const link=()=>location.href.split('#')[0]+'#k='+code;

const subs=[],tree={};let es,live=false,retry;
const base=ROOT+'/lists/'+code;
const fix=(c,v)=>c==='lists'?{...v,items:Object.values(v.items||{})}:v&&v.trips!=null?{...v,list:Object.values(v.list||{})}:v.items?{...v,items:Object.values(v.items)}:v;
const fire=c=>{for(const s of subs)if(!c||s.c===c)s.f({metadata:{fromCache:false},docs:Object.entries(tree[s.c]||{}).map(([id,v])=>({id,exists:true,data:()=>fix(s.c,v)}))})};
function put(path,v){const p=path.split('/').filter(Boolean);if(!p.length){for(const k in tree)delete tree[k];Object.assign(tree,v||{});return}
 let o=tree;for(const k of p.slice(0,-1))o=o[k]??={};if(v===null)delete o[p.at(-1)];else o[p.at(-1)]=v}
function open(){if(!ROOT)return;clearTimeout(retry);es?.close();es=new EventSource(base+'.json');
 es.addEventListener('put',e=>{const{path,data}=JSON.parse(e.data);put(path,data);live=true;fire(path.split('/')[1])});
 es.addEventListener('patch',e=>{const{path,data}=JSON.parse(e.data);for(const k in data)put(path+'/'+k,data[k]);fire()});
 const bad=()=>{if(live)return;for(const s of subs)s.e?.()};
 es.addEventListener('cancel',()=>{live=false;es.close();bad();retry=setTimeout(open,15000)});
 es.onerror=()=>{live=false;bad();if(es.readyState===2)retry=setTimeout(open,10000)}}
const send=async(p,o)=>{const r=await fetch(base+'/'+p+'.json',o);if(!r.ok)throw Error(r.status)};
const db={doc:p=>({set:async v=>{await send(p,{method:'PUT',body:JSON.stringify(v)});put('/'+p,v)},delete:async()=>{await send(p,{method:'DELETE'});put('/'+p,null)}}),collection:c=>({onSnapshot:(f,e)=>{subs.push({c,f,e})}})};
window.claude={use:async n=>{if(n!=='db'||!ROOT)return null;setTimeout(open,0);return db}};
// a phone that slept drops the connection quietly: open it again when the app comes back
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&ROOT)open()});addEventListener('online',()=>ROOT&&open());

addEventListener('DOMContentLoaded',()=>{
 const b=document.createElement('button');b.textContent='שיתוף';b.id='share';document.querySelector('header .top').append(b);
 const d=document.createElement('dialog');document.body.append(d);
 b.onclick=()=>{d.innerHTML=`<h2>אותה רשימה בשני הטלפונים</h2><p>${ROOT?'מי שפותח את הקישור הזה רואה ועורך את הרשימה שלכם. לשלוח רק למי שצריך.':'הסנכרון עוד לא מחובר. בינתיים כל טלפון שומר רשימה משלו.'}</p><div class="col">${ROOT?'<button class="big" data-s="send">שליחת הקישור</button><input id="lk" readonly aria-label="הקישור שלכם">':''}<label>יש לכם קישור מהטלפון השני? הדביקו אותו כאן<input id="cd" dir="ltr" autocomplete="off"></label><button class="sec" data-s="join">חיבור</button><button class="sec" data-s="x">סגירה</button></div><p class="mut" style="margin-top:14px">סמל במסך הבית: בספארי לוחצים על כפתור השיתוף ואז "הוספה למסך הבית".</p>`;
  if(ROOT)d.querySelector('#lk').value=link();d.showModal()};
 d.onclick=async e=>{const s=e.target.closest('[data-s]')?.dataset.s;if(e.target===d||s==='x')d.close();
  if(s==='send'){const t={title:'הקופאית',url:link()};try{if(navigator.share)await navigator.share(t);else{await navigator.clipboard.writeText(t.url);e.target.textContent='הקישור הועתק'}}catch{d.querySelector('#lk').select()}}
  if(s==='join'){const c=fromText(d.querySelector('#cd').value.trim());if(c&&c!==code)join(c);else d.querySelector('#cd').focus()}};
});
if('serviceWorker'in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});
}
