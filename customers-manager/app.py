#!/usr/bin/env python3
import json, math, os, time, uuid, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

DATA = "/data/clients.json"
SETTINGS = "/data/settings.json"
SEED = []
DEFAULT_SETTINGS = {"name": "", "phone": "", "email": "",
                    "home": "", "work": ""}

def load(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default

def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    if path in (DATA, SETTINGS):
        try:
            os.makedirs("/share/customers-manager", exist_ok=True)
            with open("/share/customers-manager/customers.json", "w", encoding="utf-8") as f:
                json.dump({"clients": load(DATA, SEED),
                           "settings": load(SETTINGS, DEFAULT_SETTINGS)},
                          f, ensure_ascii=False, indent=2)
        except Exception:
            pass

GEOCACHE = "/data/geocache.json"
def geocode(address):
    if not address:
        return None
    cache = load(GEOCACHE, {})
    if address in cache:
        v = cache[address]
        return tuple(v) if v else None
    v = None
    try:
        q = urllib.parse.urlencode({"q": address + ", Israel", "limit": 1})
        req = urllib.request.Request("https://photon.komoot.io/api/?" + q,
                                     headers={"User-Agent": "customers-manager-addon/1.6"})
        with urllib.request.urlopen(req, timeout=10) as r:
            res = json.load(r)
        feats = res.get("features") or []
        v = feats[0]["geometry"]["coordinates"] if feats else None
    except Exception:
        v = None
    if not v:
        try:
            q = urllib.parse.urlencode({"q": address + ", ישראל", "format": "json", "limit": 1})
            req = urllib.request.Request("https://nominatim.openstreetmap.org/search?" + q,
                                         headers={"User-Agent": "customers-manager-addon/1.6 (Home Assistant add-on)"})
            time.sleep(1.1)
            with urllib.request.urlopen(req, timeout=15) as r:
                res = json.load(r)
            v = [float(res[0]["lon"]), float(res[0]["lat"])] if res else None
        except Exception:
            v = None
    if v:
        cache[address] = v; save(GEOCACHE, cache)
    return tuple(v) if v else None

def driving_km(a, b):
    pa, pb = geocode(a), geocode(b)
    if not pa or not pb:
        return None
    try:
        url = f"https://router.project-osrm.org/route/v1/driving/{pa[0]},{pa[1]};{pb[0]},{pb[1]}?overview=false"
        req = urllib.request.Request(url, headers={"User-Agent": "customers-manager-addon/1.6"})
        with urllib.request.urlopen(req, timeout=15) as r:
            res = json.load(r)
        routes = res.get("routes") or []
        if routes:
            return round(routes[0]["distance"] / 1000, 1)
    except Exception:
        pass
    # Fallback: straight-line distance with a road factor, so a number still shows.
    lat1, lat2 = math.radians(pa[1]), math.radians(pb[1])
    dlat, dlon = lat2 - lat1, math.radians(pb[0] - pa[0])
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return round(6371 * 2 * math.asin(math.sqrt(h)) * 1.3, 1)

def refresh_distances():
    from concurrent.futures import ThreadPoolExecutor
    settings = load(SETTINGS, DEFAULT_SETTINGS)
    items = load(DATA, SEED)
    # Warm the geocode cache for home/work once, then compute in parallel.
    for key in ("home", "work"):
        try:
            geocode(settings.get(key, ""))
        except Exception:
            pass
    def job(args):
        c, key = args
        for attempt in range(2):
            try:
                km = driving_km(settings.get(key, ""), c.get("address", ""))
            except Exception:
                km = None
            if km is not None:
                return c, key, km
        return c, key, None
    tasks = [(c, key) for c in items for key in ("home", "work")]
    with ThreadPoolExecutor(max_workers=8) as ex:
        for c, key, km in ex.map(job, tasks):
            if km is not None or not c.get(key + "_km"):
                c[key + "_km"] = km
    save(DATA, items)
    return items

HTML = """<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>לקוחות</title>
<style>
:root{--bg:#f4f6f8;--surface:#fff;--text:#17202a;--muted:#5d6d7e;--border:#d5dbdb;--accent:#0288d1;--link:#0277bd}
@media(prefers-color-scheme:dark){:root:not([data-theme]){--bg:#111;--surface:#1c1c1c;--text:#eee;--muted:#aaa;--border:#444;--accent:#03a9f4;--link:#4fc3f7}}
:root[data-theme=light]{--bg:#f4f6f8;--surface:#fff;--text:#17202a;--muted:#5d6d7e;--border:#d5dbdb;--accent:#0288d1;--link:#0277bd}
:root[data-theme=dark]{--bg:#111;--surface:#1c1c1c;--text:#eee;--muted:#aaa;--border:#444;--accent:#03a9f4;--link:#4fc3f7}
:root[data-theme=blue]{--bg:#eaf2fb;--surface:#fff;--text:#102a43;--muted:#486581;--border:#bcccdc;--accent:#1565c0;--link:#0d47a1}
:root[data-theme=green]{--bg:#eaf7ee;--surface:#fff;--text:#123524;--muted:#4c6b58;--border:#b7d8c2;--accent:#2e7d32;--link:#1b5e20}
:root[data-theme=purple]{--bg:#f3eafa;--surface:#fff;--text:#2c1a4d;--muted:#65527f;--border:#d3bdf0;--accent:#7b1fa2;--link:#6a1b9a}
body{font-family:system-ui;background:var(--bg);color:var(--text);margin:0;padding:16px}
input,textarea,button,select{font:inherit;padding:10px;border-radius:10px;border:1px solid var(--border);background:var(--surface);color:var(--text);width:100%;box-sizing:border-box;margin:4px 0}
button{background:var(--accent);color:#fff;border:0;cursor:pointer;width:auto;padding:10px 18px}
.card{background:var(--surface);border:2px solid var(--border);border-radius:14px;padding:16px;margin:16px 0;box-shadow:0 2px 8px rgba(0,0,0,.12)}
.contact{border:1px solid var(--border);border-radius:10px;padding:12px;margin:10px 0;line-height:1.7}
.contact b{color:var(--muted);font-weight:600}
.chead{display:flex;align-items:center;justify-content:space-between;gap:12px;cursor:pointer}
.arrow{font-size:20px;color:var(--muted);flex:none}
dialog{background:var(--surface);color:var(--text);border:1px solid var(--border);border-radius:16px;padding:20px;width:min(480px,92vw);box-sizing:border-box}
dialog::backdrop{background:rgba(0,0,0,.5)}
.secondary{background:transparent;color:var(--text);border:1px solid var(--border)}
a{color:var(--link)}.muted{color:var(--muted)}
.top{display:flex;align-items:center;justify-content:space-between;gap:12px}.top select{width:auto}
</style>
<script>const savedTheme=localStorage.getItem('customers-theme');if(savedTheme&&savedTheme!=='system')document.documentElement.dataset.theme=savedTheme;</script>
</head><body>
<div class="top"><h1 data-i18n="title">לקוחות</h1><div><label><span data-i18n="theme">ערכת נושא</span>
<select id="theme" onchange="setTheme(this.value)">
<option value="system">מערכת</option><option value="light">יום</option><option value="dark">לילה</option>
<option value="blue">כחול</option><option value="green">ירוק</option><option value="purple">סגול</option>
</select></label> <label><span data-i18n="language">שפה</span><select id="lang" onchange="setLang(this.value)"><option value="he">עברית</option><option value="en">English</option></select></label></div></div>
<details><summary data-i18n="myDetails">הפרטים שלי</summary>
<input id="sname" data-ph="name" placeholder="שם"><input id="sphone" data-ph="phone" placeholder="טלפון">
<input id="semail" data-ph="email" placeholder="אימייל"><input id="shome" data-ph="homeAddress" placeholder="כתובת בית">
<input id="swork" data-ph="workAddress" placeholder="כתובת עבודה">
<button onclick="saveSettings()" data-i18n="saveDistances">שמור ועדכן מרחקים</button></details>
<input id="q" data-ph="search" placeholder="חיפוש לקוח" oninput="render()">
<button onclick="document.getElementById('newDlg').showModal()" data-i18n="addClient">הוסף לקוח</button>
<button class="secondary" onclick="document.getElementById('importFile').click()" data-i18n="importData">ייבוא</button>
<button class="secondary" onclick="exportData()" data-i18n="exportData">ייצוא</button>
<input type="file" id="importFile" accept=".json,application/json" style="display:none" onchange="importData(this)">
<div id="list"></div>
<dialog id="newDlg"><h2 data-i18n="newClient">לקוח חדש</h2>
<input id="n" data-ph="company" placeholder="שם החברה"><input id="a" data-ph="address" placeholder="כתובת">
<textarea id="notes" data-ph="notes" placeholder="הערות"></textarea>
<button onclick="add()" data-i18n="addClient">הוסף לקוח</button>
<button class="secondary" onclick="document.getElementById('newDlg').close()" data-i18n="cancel">ביטול</button></dialog>
<dialog id="editDlg"><h2 data-i18n="editClient">ערוך לקוח</h2>
<input id="en" data-ph="company" placeholder="שם החברה"><input id="ea" data-ph="address" placeholder="כתובת">
<textarea id="enotes" data-ph="notes" placeholder="הערות"></textarea>
<button onclick="saveEditClient()" data-i18n="save">שמור</button>
<button class="secondary" onclick="document.getElementById('editDlg').close()" data-i18n="cancel">ביטול</button></dialog>
<dialog id="contactDlg"><h2 id="contactTitle">איש קשר חדש</h2>
<input id="cn" data-ph="name" placeholder="שם"><input id="cr" data-ph="role" placeholder="תפקיד/חברה">
<input id="cp" data-ph="phone" placeholder="טלפון"><input id="ce" data-ph="email" placeholder="אימייל">
<button onclick="saveContact()" data-i18n="save">שמור</button>
<button class="secondary" onclick="document.getElementById('contactDlg').close()" data-i18n="cancel">ביטול</button></dialog>
<script>
let clients=[],settings={};
document.getElementById('theme').value=localStorage.getItem('customers-theme')||'system';
function setTheme(v){localStorage.setItem('customers-theme',v);if(v==='system')delete document.documentElement.dataset.theme;else document.documentElement.dataset.theme=v}
const I18N={he:{title:'לקוחות',theme:'ערכת נושא',language:'שפה',myDetails:'הפרטים שלי',name:'שם',phone:'טלפון',email:'אימייל',homeAddress:'כתובת בית',workAddress:'כתובת עבודה',saveDistances:'שמור ועדכן מרחקים',search:'חיפוש לקוח',newClient:'לקוח חדש',company:'שם החברה',address:'כתובת',notes:'הערות',addClient:'הוסף לקוח',contacts:'אנשי קשר',fromHome:'מהבית',fromWork:'מהעבודה',missingAddress:'חסרה כתובת',noDistance:'מרחק לא חושב, שמור שוב בפרטים שלי',km:'ק"מ',roundTrip:'הלוך ושוב',route:'מסלול',unknownAddress:'כתובת לא ידועה',updateAddress:'עדכון כתובת',saveDistance:'שמור ועדכן מרחק',newContact:'איש קשר חדש',role:'תפקיד/חברה',addContact:'הוסף איש קשר',deleteClient:'מחק לקוח',confirmDelete:'למחוק את הלקוח?',cancel:'ביטול',edit:'ערוך',save:'שמור',editClient:'ערוך לקוח',editContact:'ערוך איש קשר',deleteContact:'מחק איש קשר',confirmDeleteContact:'למחוק את איש הקשר?',importData:'ייבוא',exportData:'ייצוא',importDone:'הייבוא הושלם',importError:'קובץ לא תקין',system:'מערכת',day:'יום',night:'לילה',blue:'כחול',green:'ירוק',purple:'סגול'},
en:{title:'Customers',theme:'Theme',language:'Language',myDetails:'My details',name:'Name',phone:'Phone',email:'Email',homeAddress:'Home address',workAddress:'Work address',saveDistances:'Save and update distances',search:'Search customer',newClient:'New customer',company:'Company name',address:'Address',notes:'Notes',addClient:'Add customer',contacts:'contacts',fromHome:'From home',fromWork:'From work',missingAddress:'missing address',noDistance:'distance not calculated, save My details again',km:'km',roundTrip:'round trip',route:'Route',unknownAddress:'Address unknown',updateAddress:'Update address',saveDistance:'Save and update distance',newContact:'New contact',role:'Role/company',addContact:'Add contact',deleteClient:'Delete customer',confirmDelete:'Delete this customer?',cancel:'Cancel',edit:'Edit',save:'Save',editClient:'Edit customer',editContact:'Edit contact',deleteContact:'Delete contact',confirmDeleteContact:'Delete this contact?',importData:'Import',exportData:'Export',importDone:'Import completed',importError:'Invalid file',system:'System',day:'Day',night:'Night',blue:'Blue',green:'Green',purple:'Purple'}};
let lang=localStorage.getItem('customers-lang')||'he';
function tr(k){return I18N[lang][k]||k}
function applyLang(){document.documentElement.lang=lang;document.documentElement.dir=lang==='he'?'rtl':'ltr';document.title=tr('title');
 document.querySelectorAll('[data-i18n]').forEach(e=>e.textContent=tr(e.dataset.i18n));
 document.querySelectorAll('[data-ph]').forEach(e=>e.placeholder=tr(e.dataset.ph));
 const th=document.getElementById('theme');['system','day','night','blue','green','purple'].forEach((k,i)=>th.options[i].textContent=tr(k));
 document.getElementById('lang').value=lang;render()}
function setLang(v){lang=v;localStorage.setItem('customers-lang',v);applyLang()}
async function load(){const d=await (await fetch('api/clients?t='+Date.now(),{cache:'no-store'})).json();clients=d.clients;settings=d.settings;
 sname.value=settings.name||'';sphone.value=settings.phone||'';semail.value=settings.email||'';
 shome.value=settings.home||'';swork.value=settings.work||'';render()}
function dist(c){const f=(label,km,from)=>km==null?`${label}: ${(!c.address||!from)?tr('missingAddress'):tr('noDistance')}`:
 `${label}: ${km} ${tr('km')} (${(km*2).toFixed(1)} ${tr('roundTrip')}) <a target="_blank" href="https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(from)}&destination=${encodeURIComponent(c.address)}">${tr('route')}</a>`;
 return `<div class="muted">${f(tr('fromHome'),c.home_km,settings.home)}<br>${f(tr('fromWork'),c.work_km,settings.work)}</div>`}
let openId=null;
function toggle(id){openId=openId===id?null:id;render()}
function render(){const q=document.getElementById('q').value;
 document.getElementById('list').innerHTML=clients.filter(c=>c.name.includes(q))
 .map(c=>`<div class="card"><div class="chead" onclick="toggle('${c.id}')"><div><b>${c.name}</b><div class="muted">${c.address||''} · ${(c.contacts||[]).length} ${tr('contacts')}</div>${dist(c)}</div><span class="arrow">${openId===c.id?'▾':'▸'}</span></div>${openId===c.id?detailHtml(c):''}</div>`).join('')}
function detailHtml(c){return `<div>
 <p>${c.address||tr('unknownAddress')}</p><p>${c.notes||''}</p>
 <h3>${tr('contacts')}</h3>
 ${(c.contacts||[]).map((p,i)=>`<div class="contact"><b>${tr('name')}:</b> ${p.name}${p.role?' · '+p.role:''}<br>
 <b>${tr('phone')}:</b> <a href="tel:${p.phone}">${p.phone||''}</a><br>
 <b>${tr('email')}:</b> ${p.email?`<a href="mailto:${p.email}">${p.email}</a>`:''}<br>
 <button class="secondary" onclick="openContact('${c.id}',${i})">${tr('edit')}</button>
 <button class="secondary" onclick="delContact('${c.id}',${i})">${tr('deleteContact')}</button></div>`).join('')}
 <button onclick="openContact('${c.id}',-1)">${tr('addContact')}</button>
 <button class="secondary" onclick="openEditClient('${c.id}')">${tr('editClient')}</button>
 <button onclick="del('${c.id}')" style="background:#c62828">${tr('deleteClient')}</button></div>`}
let editClientId=null,contactClientId=null,contactIndex=-1;
function openEditClient(id){const c=clients.find(x=>x.id===id);editClientId=id;en.value=c.name||'';ea.value=c.address||'';enotes.value=c.notes||'';document.getElementById('editDlg').showModal()}
function saveEditClient(){const body={action:'edit_client',id:editClientId,name:en.value,address:ea.value,notes:enotes.value};document.getElementById('editDlg').close();post(body)}
function openContact(id,i){contactClientId=id;contactIndex=i;const c=clients.find(x=>x.id===id);const p=i>=0?(c.contacts||[])[i]:null;
 document.getElementById('contactTitle').textContent=p?tr('editContact'):tr('newContact');
 cn.value=p?p.name||'':'';cr.value=p?p.role||'':'';cp.value=p?p.phone||'':'';ce.value=p?p.email||'':'';
 document.getElementById('contactDlg').showModal()}
function saveContact(){const contact={name:cn.value,role:cr.value,phone:cp.value,email:ce.value};
 const body=contactIndex>=0?{action:'edit_contact',id:contactClientId,index:contactIndex,contact}:{action:'contact',id:contactClientId,contact};
 document.getElementById('contactDlg').close();post(body)}
function delContact(id,i){if(confirm(tr('confirmDeleteContact')))post({action:'delete_contact',id,index:i})}
async function post(body){await fetch('api/clients',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});await load()}
function saveSettings(){post({action:'settings',settings:{name:sname.value,phone:sphone.value,email:semail.value,home:shome.value,work:swork.value}})}
function add(){const body={action:'add',name:n.value,address:a.value,notes:notes.value};document.getElementById('newDlg').close();n.value='';a.value='';notes.value='';post(body)}
function del(id){if(confirm(tr('confirmDelete')))post({action:'delete',id})}

async function exportData(){const text=JSON.stringify({clients,settings},null,2);
 const isMobile=/Android|iPhone|iPad/i.test(navigator.userAgent);
 if(!isMobile){const blob=new Blob([text],{type:'application/json'});const a=document.createElement('a');
  a.href=URL.createObjectURL(blob);a.download='customers.json';a.click();URL.revokeObjectURL(a.href);return}
 if(navigator.share){try{await navigator.share({title:'customers.json',text});return}catch(e){if(e.name==='AbortError')return}}
 try{await navigator.clipboard.writeText(text);alert('הייצוא הועתק, אפשר להדביק אותו כקובץ JSON');return}catch(e){}
 const w=window.open('','_blank');if(w){w.document.write('<pre>'+text.replace(/</g,'&lt;')+'</pre>');w.document.close()}
 else alert(text)}
async function importData(input){const file=input.files[0];input.value='';if(!file)return;
 try{const data=JSON.parse(await file.text());const list=Array.isArray(data)?data:(data.clients||data.customers);
  if(!Array.isArray(list))throw new Error('bad');
  await post({action:'import',clients:list,settings:data.settings||null});alert(tr('importDone'))}
 catch(e){alert(tr('importError'))}}
applyLang();load();
</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if urlparse(self.path).path.endswith("/api/clients"):
            body = json.dumps({"clients": load(DATA, SEED),
                               "settings": load(SETTINGS, DEFAULT_SETTINGS)},
                              ensure_ascii=False).encode()
            ctype = "application/json; charset=utf-8"
        else:
            body, ctype = HTML.encode(), "text/html; charset=utf-8"
        self.send_response(200); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        items = load(DATA, SEED)
        action = data.get("action")
        if action == "settings":
            save(SETTINGS, data["settings"]); refresh_distances()
        elif action == "add" and data.get("name"):
            items.append({"id": uuid.uuid4().hex[:8], "name": data["name"],
                          "address": data.get("address", ""), "notes": data.get("notes", ""), "contacts": []})
            save(DATA, items); refresh_distances()
        elif action == "address":
            for c in items:
                if c["id"] == data.get("id"):
                    c["address"] = data.get("address", "")
            save(DATA, items); refresh_distances()
        elif action == "contact":
            for c in items:
                if c["id"] == data.get("id"):
                    c.setdefault("contacts", []).append(data["contact"])
            save(DATA, items)
        elif action == "edit_client":
            for c in items:
                if c["id"] == data.get("id"):
                    c["name"] = data.get("name", c["name"])
                    c["address"] = data.get("address", "")
                    c["notes"] = data.get("notes", "")
            save(DATA, items); refresh_distances()
        elif action == "edit_contact":
            for c in items:
                if c["id"] == data.get("id") and 0 <= data.get("index", -1) < len(c.get("contacts", [])):
                    c["contacts"][data["index"]] = data["contact"]
            save(DATA, items)
        elif action == "delete_contact":
            for c in items:
                if c["id"] == data.get("id") and 0 <= data.get("index", -1) < len(c.get("contacts", [])):
                    del c["contacts"][data["index"]]
            save(DATA, items)
        elif action == "import":
            existing = {(c.get("name", ""), c.get("address", "")): c for c in items}
            for nc in data.get("clients", []):
                if not isinstance(nc, dict) or not nc.get("name"):
                    continue
                key = (nc["name"], nc.get("address", ""))
                contacts = [c for c in nc.get("contacts", []) if isinstance(c, dict) and c.get("name")]
                if key in existing:
                    have = {(c.get("name", ""), c.get("phone", "")) for c in existing[key].get("contacts", [])}
                    existing[key].setdefault("contacts", []).extend(
                        c for c in contacts if (c.get("name", ""), c.get("phone", "")) not in have)
                    if nc.get("notes") and not existing[key].get("notes"):
                        existing[key]["notes"] = nc["notes"]
                else:
                    item = {"id": uuid.uuid4().hex[:8], "name": nc["name"],
                            "address": nc.get("address", ""), "notes": nc.get("notes", ""),
                            "contacts": contacts}
                    items.append(item); existing[key] = item
            save(DATA, items)
            if isinstance(data.get("settings"), dict):
                save(SETTINGS, data["settings"])
            refresh_distances()
        elif action == "delete":
            save(DATA, [c for c in items if c["id"] != data.get("id")])
        body = b"{}"; self.send_response(200)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", "2")
        self.end_headers(); self.wfile.write(body)
    def log_message(self, *a):
        pass

if __name__ == "__main__":
    save(DATA, load(DATA, SEED)); save(SETTINGS, load(SETTINGS, DEFAULT_SETTINGS))
    HTTPServer(("0.0.0.0", 8099), H).serve_forever()
