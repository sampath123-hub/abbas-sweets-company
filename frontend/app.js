const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let S={},P=[],cat='All',cart=JSON.parse(localStorage.cart||'{}');
async function api(u,body){const r=await fetch(u,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.error||'Something went wrong. Please try again.');return d}
function toast(m,bad){const t=document.createElement('div');t.className='toast'+(bad?' bad':'');t.textContent=m;$('#toasts').append(t);setTimeout(()=>t.remove(),3500)}
const money=p=>p==null?'Price not configured':'₹'+p;
async function load(){
  try{[S,P]=await Promise.all([api('/api/settings'),api('/api/products')])}catch(e){$('#products').innerHTML='<p>Could not load the menu. Please refresh.</p>';return}
  document.title=S.business_name;$('#aboutText').textContent=S.about;
  $('#timings').textContent=S.timings||'Timings will be announced soon. Please call us.';
  $('#location').textContent=S.location||'Shop address will be added soon. Please call us.';
  $('#map').innerHTML=S.location?`<iframe title="Map" width="100%" height="300" style="border:0;border-radius:14px" loading="lazy" src="https://maps.google.com/maps?q=${encodeURIComponent(S.location)}&output=embed"></iframe>`:'';
  $('#contactInfo').innerHTML=`<h3>${esc(S.owner_name)} (Owner)</h3><p>📞 <a href="tel:${esc(S.phone)}">${esc(S.phone)}</a></p><p>✉️ <a href="mailto:${esc(S.owner_email)}">${esc(S.owner_email)}</a></p>`;
  $('#foot').textContent=`© ${new Date().getFullYear()} ${S.business_name} · Owner: ${S.owner_name} · ${S.phone}`;
  $('#social').innerHTML=[['Facebook',S.facebook],['Instagram',S.instagram]].filter(x=>x[1]).map(x=>`<a href="${esc(x[1])}" target="_blank" rel="noopener">${x[0]}</a>`).join('');
  $('#wa').href='https://wa.me/'+S.whatsapp;
  for(const id in cart)if(!P.find(p=>p.id==id))delete cart[id];
  renderProducts();renderCart();
}
function renderProducts(){
  const cats=['All',...new Set(P.map(p=>p.category))];
  $('#chips').innerHTML=cats.map(c=>`<button class="chip ${c==cat?'on':''}" data-c="${esc(c)}">${esc(c)}</button>`).join(' ');
  const s=$('#search').value.toLowerCase(),list=P.filter(p=>(cat=='All'||p.category==cat)&&(p.name+p.description).toLowerCase().includes(s));
  $('#products').innerHTML=list.length?list.map(p=>{const ok=p.available&&p.price!=null;return `<div class="card"><div class="pic">${p.image?`<img src="${esc(p.image)}" alt="${esc(p.name)}">`:'🍯'}</div><div class="in"><h3>${esc(p.name)}</h3><p>${esc(p.description)}</p>
  <div class="price">${money(p.price)}</div><div>${p.unit?'Quantity: '+esc(p.unit):''}</div><span class="tag ${p.available?'':'no'}">${p.available?'Available':'Out of stock'}</span>
  <div class="row"><button class="btn" data-add="${p.id}" ${ok?'':'disabled'}>Add to Cart</button><button class="btn alt" data-now="${p.id}" ${ok?'':'disabled'}>Order Now</button></div></div></div>`}).join(''):'<p>No products match your search.</p>';
}
function save(){localStorage.cart=JSON.stringify(cart);renderCart()}
function add(id,n=1){cart[id]=Math.min(100,(cart[id]||0)+n);if(cart[id]<=0)delete cart[id];save()}
function renderCart(){
  const ids=Object.keys(cart),total=ids.reduce((t,i)=>t+cart[i]*P.find(p=>p.id==i).price,0);
  $('#count').textContent=ids.reduce((t,i)=>t+cart[i],0);
  if(!ids.length){$('#cartBody').innerHTML='<p>Your cart is empty. Add something sweet from the menu.</p>';return}
  $('#cartBody').innerHTML=ids.map(i=>{const p=P.find(p=>p.id==i);return `<div class="line"><div><b>${esc(p.name)}</b><br>₹${p.price} each</div><div class="qty"><button data-q="${i}" data-d="-1">−</button> ${cart[i]} <button data-q="${i}" data-d="1">+</button></div><b>₹${p.price*cart[i]}</b><button class="x" data-rm="${i}" aria-label="Remove">🗑</button></div>`}).join('')+
  `<h3>Total: ₹${total}</h3><form class="stack" id="oform"><input name="name" placeholder="Your name" required><input name="phone" placeholder="Mobile number (10 digits)" inputmode="numeric" required><textarea name="address" rows="2" placeholder="Delivery address" required></textarea><textarea name="notes" rows="2" placeholder="Order instructions (optional)"></textarea>
  <select name="payment">${S.payment_options.split(',').map(o=>`<option>${esc(o)}</option>`).join('')}</select><button class="btn">Confirm order</button></form>`;
}
const openCart=o=>$('#drawer').classList.toggle('open',o);
document.addEventListener('click',e=>{const t=e.target,d=t.dataset;
  if(d.c){cat=d.c;renderProducts()}
  if(d.add){add(+d.add);toast('Added to cart')}
  if(d.now){add(+d.now);openCart(true)}
  if(d.q)add(+d.q,+d.d);if(d.rm){delete cart[d.rm];save()}
  if(t.id=='closeCart')openCart(false);if(t.id=='modal')t.classList.remove('on');
  if(t.closest('nav a'))$('#nav').classList.remove('open')});
$('#cartBtn').onclick=()=>openCart(true);$('#menuBtn').onclick=()=>$('#nav').classList.toggle('open');
$('#search').oninput=renderProducts;
document.addEventListener('submit',async e=>{
  const f=e.target;if(!f.id)return;e.preventDefault();const b=Object.fromEntries(new FormData(f)),btn=f.querySelector('button');
  try{
    if(f.id=='oform'){btn.disabled=true;const r=await api('/api/orders',{...b,items:Object.keys(cart).map(id=>({id:+id,qty:cart[id]}))});
      cart={};save();openCart(false);$('#mbox').innerHTML=`<h2>🎉 Order confirmed</h2><p>Your order ID is <b>#${r.order_id}</b><br>Total: ₹${r.total}</p><p>We'll contact you on your mobile number.</p><button class="btn" onclick="$('#modal').classList.remove('on')">Close</button>`;$('#modal').classList.add('on')}
    if(f.id=='cform'||f.id=='eform'){btn.disabled=true;await api('/api/enquiries',{...b,category:b.category||'Contact form'});toast('Message sent. The owner will get back to you.');f.reset()}
    if(f.id=='chatForm'&&$('#chatIn').value.trim()){ask($('#chatIn').value);$('#chatIn').value=''}
  }catch(x){toast(x.message,true)}finally{if(btn)btn.disabled=false}
});
/* chatbot */
function say(t,who){const m=document.createElement('div');m.className='m '+who;m.innerHTML=t;$('#msgs').append(m);$('#msgs').scrollTop=1e9}
function quick(q,a=[]){$('#qr').innerHTML=q.map(x=>`<button class="chip" data-qr="${esc(x)}">${esc(x)}</button>`).join('')+(a.includes('order')?'<button class="chip on" data-act="order">Order Now</button>':'')+'<button class="chip" data-act="contact">Contact Owner</button><button class="chip" data-act="enquiry">Leave an enquiry</button>'}
async function ask(t){say(esc(t),'me');try{const r=await api('/api/chat',{message:t});say(esc(r.reply),'bot');quick(r.quick,r.actions);if(r.actions.includes('enquiry'))enq()}catch(x){say('Sorry, I could not reach the server.','bot')}}
function enq(){say(`<form id="eform" class="stack"><b>Leave an enquiry</b><input name="name" placeholder="Your name" required><input name="phone" placeholder="Mobile number" required><select name="category"><option>Product question</option><option>Price</option><option>Bulk order</option><option>Other</option></select><textarea name="message" rows="2" placeholder="Your question" required></textarea><button class="btn">Send to owner</button></form>`,'bot')}
document.addEventListener('click',e=>{const d=e.target.dataset;
  if(d.qr)ask(d.qr);
  if(d.act=='order'){$('#chat').classList.remove('on');location.hash='menu'}
  if(d.act=='contact')say(`Call ${esc(S.owner_name)} at <a href="tel:${esc(S.phone)}">${esc(S.phone)}</a> or <a href="https://wa.me/${esc(S.whatsapp)}" target="_blank">WhatsApp</a>.`,'bot');
  if(d.act=='enquiry')enq()});
$('#chatBtn').onclick=()=>{$('#chat').classList.toggle('on');if(!$('#msgs').children.length){say(`Hello! Welcome to ${esc(S.business_name||'Abbas Sweets Company')}. How can I help?`,'bot');quick(['Available sweets','Prices','Timings','Location','How to order'])}};
$('#chatX').onclick=()=>$('#chat').classList.remove('on');
$('#top').onclick=()=>scrollTo({top:0});addEventListener('scroll',()=>$('#top').style.display=scrollY>400?'grid':'none');
load();
