// Opens without reception. Links from the first day carried a code after #; it is not used any more, so drop it.
if(/^#k=/.test(location.hash))history.replaceState(null,'',location.pathname);
try{localStorage.removeItem('kup.code')}catch{}
if('serviceWorker'in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});
