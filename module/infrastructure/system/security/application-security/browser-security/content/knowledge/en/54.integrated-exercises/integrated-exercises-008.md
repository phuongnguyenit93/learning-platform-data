# Auditing Storage and Service Workers

## Practice Objectives

After this lesson, you will be able to:

- Inventory cookies, `localStorage`, `sessionStorage`, `IndexedDB`, `CacheStorage`, and Service Workers for an origin.
- Distinguish storage scoping by origin, site, cookie domain/path, and Service Worker scope.
- Identify which data same-origin JavaScript can read, which data is sent automatically with requests, and which data is observable only via DevTools or server-side.
- Detect tokens, session details, personal data, or sensitive responses stored in the wrong place.
- Inspect Service Worker registration, scope, controller, state, script URL, cache, and fetch behavior.
- Reproduce scenarios of stale cache, outdated workers, leftover caches, and data persisting after logout.
- Clean up data within the exact scope, handle registrations, and verify post-remediation state.
- Produce an inspection report with evidence, conclusions, and remediation actions.

## 1. Inspection Scope and Principles

Storage and Service Workers are two halves of the same client-side browser data surface. Storage persists data across navigations or sessions; Service Workers can intercept requests within their scope and use CacheStorage to hold responses. If inspected separately, you may miss data stored elsewhere or an active worker still serving stale content.

This exercise uses a local application with mock data. You will populate demo data, inventory storage stores, register a Service Worker, observe requests, and perform scoped cleanup.

Never enter real passwords, access tokens, refresh tokens, production session cookies, customer data, or internal information into the lab. In live environments, inspect data only with authorization and follow your organization's data handling procedures.

### 1.1. Distinguishing Storage Types

| Mechanism | Primary Scope | Same-Origin Page JavaScript | Sent Automatically with HTTP Requests |
|---|---|---|---|
| Cookie | Domain/host, path, and cookie attributes | Yes, except HttpOnly | Yes, per domain/path/Secure/SameSite |
| localStorage | Origin | Yes | No |
| sessionStorage | Origin and top-level browsing context/tab | Yes | No |
| IndexedDB | Origin | Yes | No |
| CacheStorage | Origin | Yes via Cache API | Only when a Service Worker or code explicitly serves requests from cache |
| Service Worker registration | Origin and scope URL | Registration API within permitted scope | Worker can handle requests within scope |

Key points:

- Origin consists of scheme, host, and port. Two different ports are two different origins for Web Storage, IndexedDB, and CacheStorage.
- Cookies are not partitioned by port. Cookies can be sent to different ports on the same host if domain/path/secure and other attributes match.
- Service Worker scope limits which clients and URLs a worker can control; CacheStorage is origin-wide and is not automatically scoped to a single registration.
- `localStorage`, `sessionStorage`, `IndexedDB`, and `CacheStorage` are not automatically attached to requests like cookies.
- CORS controls whether cross-origin JavaScript can read responses; it does not allow one origin to read another origin's storage.
- Browsers may partition certain storage in third-party contexts for privacy. Do not design applications assuming third-party storage is always shared across sites.

### 1.2. Trust Boundaries to Remember

~~~mermaid
flowchart TD
    A["Website origin"] --> B["JavaScript runtime"]
    B --> C["localStorage / sessionStorage"]
    B --> D["IndexedDB"]
    B --> E["CacheStorage"]
    B --> F["Cookie API via document.cookie"]
    G["HTTP response"] --> H["Set-Cookie"]
    H --> I["Browser cookie jar"]
    I --> J["Requests matching domain/path/policy"]
    K["Service Worker registration"] --> L["Worker within scope"]
    L --> E
    L --> M["Fetch event / network"]
    C --> N["Data readable if XSS runs in same origin"]
    D --> N
    E --> N
    F --> N
~~~

If an attacker executes same-origin JavaScript via XSS, data in Web Storage, IndexedDB, and CacheStorage can be read or modified. HttpOnly prevents JavaScript from directly reading cookies, yet XSS can still perform actions under the signed-in session or read data displayed on the page.

## 2. Preparing the Lab Environment

### 2.1. Tools

- A supported version of Node.js.
- Modern Chrome, Edge, or Firefox.
- DevTools with Application/Storage, Network, and Console tabs.
- Terminal to run a loopback server.

Service Workers require a secure context. HTTPS is the choice for production; localhost and loopback are treated by browsers as secure contexts for development. The lab listens only on 127.0.0.1.

### 2.2. Directory Structure

Create a temporary directory with this layout:

~~~text
storage-sw-lab/
  server.js
  public/
    index.html
    app.js
    sw.js
    offline.html
~~~

### 2.3. Minimal Node.js Server

Create server.js:

~~~javascript
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");

const HOST = "127.0.0.1";
const PORT = 8080;
const ROOT = path.join(__dirname, "public");

const FILES = new Map([
  ["/", "index.html"],
  ["/index.html", "index.html"],
  ["/app.js", "app.js"],
  ["/sw.js", "sw.js"],
  ["/offline.html", "offline.html"]
]);

const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8"
};

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://" + HOST + ":" + PORT);

  if (req.method === "GET" && url.pathname === "/set-cookie") {
    res.writeHead(200, {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "Set-Cookie": "lab_http_only=demo-session; HttpOnly; SameSite=Lax; Path=/; Max-Age=600"
    });
    res.end(JSON.stringify({ cookieSet: true }));
    return;
  }

  if (req.method === "GET" && url.pathname === "/clear-cookie") {
    res.writeHead(200, {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "Set-Cookie": "lab_http_only=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"
    });
    res.end(JSON.stringify({ cookieCleared: true }));
    return;
  }

  if (req.method !== "GET") {
    res.writeHead(405, {
      "Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "no-store",
      "Allow": "GET"
    });
    res.end("Method not allowed");
    return;
  }

  const relative = FILES.get(url.pathname);

  if (!relative) {
    res.writeHead(404, { "Cache-Control": "no-store" });
    res.end("Not found");
    return;
  }

  const filePath = path.join(ROOT, relative);

  fs.readFile(filePath, (error, data) => {
    if (error) {
      res.writeHead(404, { "Cache-Control": "no-store" });
      res.end("File not found");
      return;
    }

    const headers = {
      "Content-Type": TYPES[path.extname(filePath)] || "application/octet-stream",
      "Cache-Control": url.pathname === "/sw.js" ? "no-cache" : "no-store",
      "X-Content-Type-Options": "nosniff"
    };

    res.writeHead(200, headers);
    res.end(data);
  });
});

server.listen(PORT, HOST, () => {
  console.log("Lab: http://" + HOST + ":" + PORT + "/");
});
~~~

The server serves only allowlisted paths and listens only on loopback. The `/set-cookie` endpoint sets a mock cookie with `HttpOnly` to compare against cookies readable by JavaScript. Lab cookies contain no real identities or access privileges.

### 2.4. HTML Page

Create public/index.html:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Storage and Service Worker Lab</title>
</head>
<body>
  <h1>Storage and Service Worker Lab</h1>
  <p>Origin: <strong id="origin"></strong></p>
  <p>Controller: <strong id="controller">none yet</strong></p>

  <button id="populate">Create demo data</button>
  <button id="inspect">Inventory storage</button>
  <button id="register">Register Service Worker</button>
  <button id="unregister">Unregister</button>
  <button id="cleanup">Clean up demo data</button>

  <pre id="output">No audit run yet.</pre>

  <script src="/app.js" defer></script>
</body>
</html>
~~~

### 2.5. Service Worker

Create public/sw.js:

~~~javascript
const CACHE_PREFIX = "storage-sw-lab-worker-";
const CACHE_NAME = CACHE_PREFIX + "v1";
const PRECACHE_URLS = ["/offline.html"];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(PRECACHE_URLS);
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const names = await caches.keys();

    await Promise.all(
      names
        .filter((name) =>
          name.startsWith(CACHE_PREFIX) && name !== CACHE_NAME
        )
        .map((name) => caches.delete(name))
    );

    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (
    request.method !== "GET" ||
    url.origin !== self.location.origin ||
    request.mode !== "navigate"
  ) {
    return;
  }

  event.respondWith((async () => {
    try {
      return await fetch(request);
    } catch (error) {
      const cache = await caches.open(CACHE_NAME);
      return (await cache.match("/offline.html")) || Response.error();
    }
  })());
});
~~~

The worker handles only same-origin GET navigations and returns an offline fallback when the network fails. The worker does not cache APIs or responses containing user data.

### 2.6. JavaScript to Populate and Inventory Data

Create public/app.js:

~~~javascript
const DB_NAME = "storage-sw-lab";
const STORE_NAME = "notes";
const CACHE_NAME = "storage-sw-lab-demo-data";

const output = document.querySelector("#output");
const controllerLabel = document.querySelector("#controller");

document.querySelector("#origin").textContent = location.origin;

function show(value) {
  output.textContent = JSON.stringify(value, null, 2);
}

function openDatabase() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);

    request.onupgradeneeded = () => {
      const db = request.result;

      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "id" });
      }
    };

    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

async function putDemoRecord() {
  const db = await openDatabase();

  try {
    await new Promise((resolve, reject) => {
      const transaction = db.transaction(STORE_NAME, "readwrite");
      transaction.objectStore(STORE_NAME).put({
        id: "demo-note-1",
        title: "Test note",
        text: "Mock data for IndexedDB inspection",
        createdAt: new Date().toISOString()
      });

      transaction.oncomplete = resolve;
      transaction.onerror = () => reject(transaction.error);
      transaction.onabort = () => reject(transaction.error);
    });
  } finally {
    db.close();
  }
}

async function readDemoRecords() {
  const db = await openDatabase();

  try {
    return await new Promise((resolve, reject) => {
      const transaction = db.transaction(STORE_NAME, "readonly");
      const request = transaction.objectStore(STORE_NAME).getAll();

      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
  } finally {
    db.close();
  }
}

async function populateDemoData() {
  localStorage.setItem("lab_theme", "dark");
  localStorage.setItem("lab_profile", JSON.stringify({
    displayName: "Test User",
    role: "demo"
  }));

  sessionStorage.setItem("lab_tab_state", "form-open");

  document.cookie = "lab_preference=compact; Path=/; SameSite=Lax; Max-Age=600";

  const cookieResponse = await fetch("/set-cookie", {
    credentials: "same-origin",
    cache: "no-store"
  });

  if (!cookieResponse.ok) {
    throw new Error("Failed to create HttpOnly cookie");
  }

  await putDemoRecord();

  const cache = await caches.open(CACHE_NAME);
  await cache.put(
    new Request("/lab-cache-entry"),
    new Response("Mock cache data", {
      headers: { "Content-Type": "text/plain; charset=utf-8" }
    })
  );

  show({ result: "Demo data created", origin: location.origin });
}

async function inspectStorage() {
  const local = {};
  const session = {};

  for (let i = 0; i < localStorage.length; i += 1) {
    const key = localStorage.key(i);
    if (key && key.startsWith("lab_")) {
      local[key] = localStorage.getItem(key);
    }
  }

  for (let i = 0; i < sessionStorage.length; i += 1) {
    const key = sessionStorage.key(i);
    if (key && key.startsWith("lab_")) {
      session[key] = sessionStorage.getItem(key);
    }
  }

  const registrations = "serviceWorker" in navigator
    ? await navigator.serviceWorker.getRegistrations()
    : [];

  const registrationInfo = registrations.map((registration) => ({
    scope: registration.scope,
    active: registration.active ? {
      scriptURL: registration.active.scriptURL,
      state: registration.active.state
    } : null,
    waiting: registration.waiting ? {
      scriptURL: registration.waiting.scriptURL,
      state: registration.waiting.state
    } : null,
    installing: registration.installing ? {
      scriptURL: registration.installing.scriptURL,
      state: registration.installing.state
    } : null
  }));

  const cacheNames = await caches.keys();
  const cacheInfo = [];

  for (const name of cacheNames) {
    if (!name.startsWith("storage-sw-lab-")) {
      continue;
    }

    const cache = await caches.open(name);
    cacheInfo.push({
      name,
      requests: (await cache.keys()).map((request) => request.url)
    });
  }

  const storageEstimate = navigator.storage &&
    navigator.storage.estimate
    ? await navigator.storage.estimate()
    : null;

  let databaseRecords;

  if (typeof indexedDB.databases === "function") {
    const databases = await indexedDB.databases();
    const exists = databases.some((database) => database.name === DB_NAME);
    databaseRecords = exists
      ? await readDemoRecords().catch((error) => ({ error: error.message }))
      : "Database does not exist yet";
  } else {
    databaseRecords =
      "Browser does not support indexedDB.databases(); inspect database in DevTools";
  }

  const controller = navigator.serviceWorker &&
    navigator.serviceWorker.controller
    ? {
        scriptURL: navigator.serviceWorker.controller.scriptURL,
        state: navigator.serviceWorker.controller.state
      }
    : null;

  show({
    origin: location.origin,
    documentCookie: document.cookie,
    note: "document.cookie does not show HttpOnly cookies",
    localStorage: local,
    sessionStorage: session,
    indexedDB: databaseRecords,
    cacheStorage: cacheInfo,
    serviceWorker: {
      controller,
      registrations: registrationInfo
    },
    storageEstimate
  });
}

async function registerWorker() {
  if (!("serviceWorker" in navigator)) {
    throw new Error("Browser does not support Service Workers");
  }

  const registration = await navigator.serviceWorker.register("/sw.js", {
    scope: "/",
    updateViaCache: "none"
  });

  show({
    registered: true,
    scope: registration.scope,
    active: registration.active ? registration.active.state : null,
    waiting: registration.waiting ? registration.waiting.state : null
  });
}

async function unregisterLabWorker() {
  const registrations = await navigator.serviceWorker.getRegistrations();
  const expectedScript = new URL("/sw.js", location.origin).href;
  const target = registrations.filter((registration) =>
    new URL(registration.scope).origin === location.origin &&
    new URL(registration.scope).pathname === "/" &&
    [registration.active, registration.waiting, registration.installing]
      .some((worker) => worker && worker.scriptURL === expectedScript)
  );

  const results = [];

  for (const registration of target) {
    results.push({
      scope: registration.scope,
      unregistered: await registration.unregister()
    });
  }

  show({
    unregisterResults: results,
    note: "Current tab may still be controlled by the old controller until navigation or tab close."
  });
}

function deleteDemoDatabase() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.deleteDatabase(DB_NAME);
    request.onsuccess = () => resolve(true);
    request.onerror = () => reject(request.error);
    request.onblocked = () => reject(
      new Error("Database is held open by another tab or connection")
    );
  });
}

async function cleanupDemoData() {
  localStorage.removeItem("lab_theme");
  localStorage.removeItem("lab_profile");
  sessionStorage.removeItem("lab_tab_state");

  document.cookie =
    "lab_preference=; Path=/; SameSite=Lax; Max-Age=0";

  const cacheDeleted = await caches.delete(CACHE_NAME);
  const databaseDeleted = await deleteDemoDatabase().catch((error) => ({
    error: error.message
  }));
  const cookieResponse = await fetch("/clear-cookie", {
    credentials: "same-origin",
    cache: "no-store"
  });

  show({
    localAndSessionKeysRemoved: true,
    demoCookieExpired: cookieResponse.ok,
    demoCacheDeleted: cacheDeleted,
    demoDatabaseDeleted: databaseDeleted,
    note: "Service Worker cache has its own name and is cleaned up independently after unregistering."
  });
}

document.querySelector("#populate").addEventListener("click", () => {
  populateDemoData().catch((error) => show({ error: error.message }));
});

document.querySelector("#inspect").addEventListener("click", () => {
  inspectStorage().catch((error) => show({ error: error.message }));
});

document.querySelector("#register").addEventListener("click", () => {
  registerWorker().catch((error) => show({ error: error.message }));
});

document.querySelector("#unregister").addEventListener("click", () => {
  unregisterLabWorker().catch((error) => show({ error: error.message }));
});

document.querySelector("#cleanup").addEventListener("click", () => {
  cleanupDemoData().catch((error) => show({ error: error.message }));
});

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    controllerLabel.textContent = "controller changed";
  });

  controllerLabel.textContent = navigator.serviceWorker.controller
    ? navigator.serviceWorker.controller.scriptURL
    : "no controller yet";
}
~~~

This code creates and deletes only keys prefixed with `lab_` as well as databases/caches named specifically for the lab. It does not wipe all storage for the origin.

### 2.7. Running the Application

Inside the `storage-sw-lab` directory, run:

~~~powershell
node .\server.js
~~~

Open:

~~~text
http://127.0.0.1:8080/
~~~

Open DevTools before starting. Select Application (Chrome/Edge) or Storage (Firefox) depending on the browser.

## 3. Auditing Web Storage

### 3.1. localStorage

`localStorage` stores string key/value pairs scoped per origin. Data typically persists across reloads and subsequent browser sessions unless cleared by the user or browser.

In the lab, click Create demo data and run in the Console:

~~~javascript
Object.keys(localStorage)
  .filter((key) => key.startsWith("lab_"))
  .map((key) => ({
    key,
    value: localStorage.getItem(key)
  }));
~~~

Check:

- Do keys have clear names and an application namespace?
- Do values contain tokens, passwords, identifying data, or sensitive information?
- Is data cleared upon logout or expiration?
- Are stale keys from prior versions still present?
- Does the application parse JSON safely and handle corrupted data?

`localStorage` is a synchronous API. Frequent access or storing large payloads on the main thread can cause UI jank. Never store long-lived access tokens or refresh tokens in `localStorage` when avoidable; same-origin JavaScript, including XSS payloads, can read them.

### 3.2. sessionStorage

`sessionStorage` is partitioned by origin and top-level browsing context. Data generally persists across tab reloads but is cleared when the tab/window closes. A new tab may receive an initial copy from its opener in some tab-opening flows, after which changes do not synchronize between the two tabs.

In the lab, click Create demo data and run:

~~~javascript
Object.keys(sessionStorage)
  .filter((key) => key.startsWith("lab_"))
  .map((key) => ({
    key,
    value: sessionStorage.getItem(key)
  }));
~~~

Try:

1. Reload the current tab and inspect the `lab_tab_state` key.
2. Open the lab URL in a new tab and inspect `sessionStorage`.
3. Open a new tab via an opener action if you want to observe initial copy behavior; results depend on how the tab is opened and the browser.
4. Change the key in one tab and inspect the other tab.

Never use `sessionStorage` to store secrets under the assumption XSS cannot read them. It limits only lifetime and browsing context.

### 3.3. Storage Events

The `storage` event fires on other documents sharing the same storage area when one tab modifies `localStorage`. It does not fire in the tab making the change itself. `sessionStorage` is not shared across normal tabs, so do not use the `storage` event as a cross-tab sync channel for `sessionStorage`.

Example testing the `localStorage` event:

~~~javascript
window.addEventListener("storage", (event) => {
  console.log({
    key: event.key,
    oldValue: event.oldValue,
    newValue: event.newValue,
    url: event.url
  });
});
~~~

Open the lab in two tabs on the same origin. In one tab run:

~~~javascript
localStorage.setItem("lab_sync_probe", "changed");
~~~

The other tab receives the `storage` event. Remove the key after testing:

~~~javascript
localStorage.removeItem("lab_sync_probe");
~~~

Never log sensitive contents in event logs or the console in real environments.

## 4. Auditing Cookies

### 4.1. JavaScript-Readable Cookies

In the lab, the `lab_preference` cookie is created via `document.cookie`. Inspect:

~~~javascript
document.cookie;
~~~

This cookie lacks `HttpOnly`, so JavaScript can see it in `document.cookie` when domain/path match. Open Application/Storage > Cookies to view its attributes.

### 4.2. HttpOnly Cookies

Click Create demo data so the server returns the `lab_http_only` cookie with `HttpOnly`. Then compare:

- `document.cookie` does not show `lab_http_only`.
- DevTools can still display the cookie and its attributes.
- Requests to the same matching host/path automatically send the cookie per browser rules.
- The server can read the cookie on incoming requests.

`HttpOnly` prevents page JavaScript from reading the cookie directly. It does not prevent XSS from sending authenticated requests using that cookie. Therefore, output encoding, CSP, appropriate Trusted Types, CSRF protection, and server-side authorization are still required. The lab omits `Secure` because the server runs over HTTP on loopback; production cookies require `Secure` and HTTPS.

### 4.3. Attributes to Audit

| Attribute | Audit Question |
|---|---|
| Secure | Is the cookie sent only over HTTPS? |
| HttpOnly | Are session cookies protected from direct JavaScript reads? |
| SameSite | In which cross-site contexts is the cookie sent? |
| Domain | Is the cookie expanded to unneeded subdomains? |
| Path | Is the cookie path scope broader than required? |
| Expires/Max-Age | Is the lifetime appropriate and bounded? |
| `__Host-` prefix | Does it have `Secure`, `Path=/`, and no `Domain`? |
| `__Secure-` prefix | Is it set over a secure origin as required by the prefix? |

Cookies are not partitioned by port. If an application runs multiple services on different ports of the same host, understand that matching cookies can be sent across ports. Never use ports to isolate cookies between applications.

`SameSite` and site differ from origin. Two different subdomains can be cross-origin yet still same-site. Inspect schemeful site, domain, and actual navigation contexts.

### 4.4. Cookies and CSRF

Cookies are automatically attached by the browser when a request matches domain/path and cookie policies. Another page can trigger certain cross-site requests even though that page's JavaScript cannot read the response.

For state-changing endpoints:

- Never use GET to perform data-modifying actions.
- Use CSRF tokens or an evaluated defense mechanism.
- Validate `Origin`/`Referer` and Fetch Metadata where appropriate.
- Configure `SameSite` per requirements, without treating it as the sole layer.
- Verify user permissions on the server.

CORS controls response reading by cross-origin JavaScript; it does not stop all cross-origin requests from being sent.

## 5. Auditing IndexedDB

### 5.1. What Does IndexedDB Store?

IndexedDB is an asynchronous origin-scoped database supporting object stores, indexes, and transactions. Applications may use it for offline data, drafts, sync queues, or structured data.

In DevTools, open Application/Storage > IndexedDB > storage-sw-lab > notes. Check:

- Database name and version.
- Object stores and keyPaths.
- Record count and data types.
- Are there sensitive data or tokens?
- Do stale records persist after logout or account switching?
- Are schema migrations controlled?

In the Console, read the demo record:

~~~javascript
const request = indexedDB.open("storage-sw-lab", 1);

request.onsuccess = () => {
  const db = request.result;
  const transaction = db.transaction("notes", "readonly");
  const readRequest = transaction.objectStore("notes").getAll();

  readRequest.onsuccess = () => console.table(readRequest.result);
  transaction.oncomplete = () => db.close();
};
~~~

### 5.2. Controlled Database Deletion

Delete only the database dedicated to the lab:

~~~javascript
const deleteRequest = indexedDB.deleteDatabase("storage-sw-lab");

deleteRequest.onsuccess = () => console.log("Lab database deleted");
deleteRequest.onerror = () => console.error(deleteRequest.error);
deleteRequest.onblocked = () => {
  console.warn("Another tab or connection is holding the database open");
};
~~~

If `onblocked` fires, close other lab tabs or open database connections and retry. In real applications, handle the `versionchange` event so older tabs close connections during migrations.

Never delete a database simply because its name looks unfamiliar. Before deleting, document the name, version, owner, and affected data.

### 5.3. Sensitive Data and XSS

IndexedDB is not a secret vault. Same-origin JavaScript can access databases that the application is allowed to open. XSS can read or alter records, even when stored as structured objects rather than plain strings.

If sensitive data must be stored offline, evaluate the device threat model, encryption keys, key lifecycle, XSS risk, logout, syncing, and data deletion. Encrypting data with a key obtainable by same-origin JavaScript does not automatically protect against XSS.

## 6. Auditing CacheStorage

### 6.1. Listing Caches and Requests

After registering the Service Worker, the worker creates cache `storage-sw-lab-worker-v1` and the app creates cache `storage-sw-lab-demo-data`. Click Inventory storage or run:

~~~javascript
const names = await caches.keys();

const inventory = [];

for (const name of names) {
  if (!name.startsWith("storage-sw-lab-")) continue;

  const cache = await caches.open(name);
  const requests = await cache.keys();

  inventory.push({
    name,
    urls: requests.map((request) => request.url)
  });
}

console.table(inventory);
~~~

Open Application/Storage > Cache Storage and check:

- Do cache names have namespaces and versions?
- Do caches hold public assets or account-specific responses?
- Are there API URLs, URLs with sensitive query strings, or responses containing personal data?
- Are unused legacy caches lingering?
- Could caches be poisoned or overwritten by untrusted requests or content?
- Is there a cache cleanup policy for logout, tenant switches, or updates?

### 6.2. CacheStorage and HTTP Cache Differ

CacheStorage is a storage API managed by the application or Service Worker. HTTP cache is the browser/proxy cache obeying headers like `Cache-Control`, `ETag`, and `Last-Modified`. Clearing one does not mean the other is cleared.

A request may be served from CacheStorage by a Service Worker before the HTTP cache or network is consulted. When investigating stale responses, inspect all of:

- CacheStorage.
- The Network tab and its Size/Transferred column.
- Response headers `Cache-Control`, `ETag`, `Age`, and `Vary`.
- The Service Worker fetch handler.
- Server-side CDNs or reverse proxies.

### 6.3. Do Not Cache Private Responses Arbitrarily

Never share cached responses that depend on cookies, `Authorization`, user ID, tenant, or access permissions. If an application needs offline data, design per-user partitioning, expiration, logout cleanup, deletion on account switches, and handling for shared devices.

Do not assume identical URLs imply identical data. Responses may depend on headers, cookies, locale, or identity. Define explicit cache keys and policies.

## 7. Auditing Service Worker Registration and Controller

### 7.1. Registration and Scope

Click Register Service Worker. Open Application > Service Workers or Storage > Service Workers depending on your browser.

Inspect:

- Script URL: `/sw.js`.
- Scope: `/`.
- State: `installing`, `installed`, `activating`, `activated`, or `redundant`.
- Does the registration have an active, waiting, or installing worker?
- Does the current page have a controller?
- Is the worker handling navigations or fetches?

In the Console:

~~~javascript
const registrations = await navigator.serviceWorker.getRegistrations();

console.table(registrations.map((registration) => ({
  scope: registration.scope,
  active: registration.active && registration.active.scriptURL,
  waiting: registration.waiting && registration.waiting.scriptURL,
  installing: registration.installing && registration.installing.scriptURL
})));
~~~

Inspect the page's controller:

~~~javascript
navigator.serviceWorker.controller
  ? {
      scriptURL: navigator.serviceWorker.controller.scriptURL,
      state: navigator.serviceWorker.controller.state
    }
  : "Page currently has no controller";
~~~

Registration and controller are distinct concepts. A registration may have an active worker while the current page is not yet controlled by that worker until the page navigates or the worker claims clients. Verify both.

### 7.2. Scope Is Not a Storage Boundary

Scope defines which URLs/clients a worker can control. It does not create an isolated CacheStorage partition. Workers on the same origin can access the origin's CacheStorage according to API rules and their execution privileges.

For example, a worker scoped to `/app/` controls only clients matching `/app/`, yet worker code can still call `caches.keys()` to list caches across the origin. Thus, cache namespaces and cleanup rules must prevent collisions between applications on the same origin.

### 7.3. Workers and Origin

A Service Worker script must be same-origin with the registering page, barring special rules not meant for standard designs. Service Workers require a secure context; HTTPS is used in production, while localhost/loopback is used for development.

A worker can intercept requests within scope, return cached responses, forward requests to the network, or return fallbacks. Consequently, auditing script contents and fetch handlers is just as critical as inspecting registrations.

### 7.4. Tracking State and Updates

In the Console:

~~~javascript
const registration = await navigator.serviceWorker.getRegistration();

if (registration) {
  console.log({
    scope: registration.scope,
    active: registration.active && registration.active.state,
    waiting: registration.waiting && registration.waiting.state,
    installing: registration.installing && registration.installing.state
  });

  registration.addEventListener("updatefound", () => {
    const worker = registration.installing;

    if (worker) {
      worker.addEventListener("statechange", () => {
        console.log("Worker state:", worker.state);
      });
    }
  });
}
~~~

A new worker may stay in `waiting` while the old worker still controls open tabs. Never invoke `skipWaiting` haphazardly during an investigation; doing so alters system state and can disrupt open tabs.

## 8. Inspecting Fetch Behavior and Network

### 8.1. Observing Requests Handled by a Service Worker

In Network, enable the Service Worker column or filter if supported by the browser. Reload the page after the worker becomes active.

Verify:

- Do navigation requests pass through the Service Worker?
- Do responses come from ServiceWorker or the network?
- Is the offline fallback returned when network connectivity is disabled?
- Does the worker generate requests to unnecessary endpoints?
- Are API responses being cached?
- Are requests redirected or having their URLs altered?

Test offline mode:

1. Open Network and enable Offline in DevTools.
2. Reload the page.
3. The worker returns `/offline.html` if navigation is controlled and the asset was precached.
4. Disable Offline and reload again.

Do not toggle offline mode on a browser profile holding active work sessions.

### 8.2. Examining Requests and Responses from the Worker

In DevTools, inspect request URL, method, initiator, status, response headers, and response body. If a response differs from expectations, trace the fetch handler in order:

1. Method condition.
2. Origin and scope.
3. URL/path matching.
4. Cache name and cache match.
5. Network fallback.
6. Response clone/put.
7. Error handling.

Never log sensitive bodies or cookies while debugging. Record request IDs and error types instead of secret data.

### 8.3. Checking CSP and Security Headers

Service Worker scripts and documents are subject to relevant security policies. For web applications:

- Document CSP should include `worker-src` matching the Service Worker source.
- Worker scripts must be served with a proper JavaScript MIME type.
- `X-Content-Type-Options: nosniff` helps prevent unintended MIME interpretation.
- HTTPS must be used in production.
- Never let workers load arbitrary executable code from untrusted sources.
- Check `Cache-Control` on `sw.js` so browsers check for updates as planned.

CSP does not replace controlling the worker script URL, scope, and content. If a worker is maliciously modified on the server or through the release pipeline, same-origin CSP alone does not prove worker contents are safe.

## 9. Verifying Origin and Site Boundaries

### 9.1. Two Ports Are Two Origins

Run the same server on another port or start a second dev server, e.g.:

- `http://127.0.0.1:8080`
- `http://127.0.0.1:8081`

Data in `localStorage`, `sessionStorage`, `IndexedDB`, and `CacheStorage` on these two origins is not shared under standard origin storage rules. Service Worker registrations are also separated by origin.

Cookies may be sent to both ports because cookies are not partitioned by port. Inspect cookie host/path/secure attributes rather than assuming ports create isolated cookie jars.

### 9.2. Different Paths Remain Same-Origin

Two URLs:

- `http://127.0.0.1:8080/app/`
- `http://127.0.0.1:8080/admin/`

share the same origin. `localStorage` and `IndexedDB` are not isolated by path. A Service Worker scope can restrict controlled clients, but it does not turn Web Storage into per-path isolated stores.

If multiple untrusted applications share a host, consider separating origins via subdomains or distinct hosts and setting tight cookie `Domain` scopes. Never rely on paths to isolate data with different trust levels.

### 9.3. Site and Third-Party Storage

Some cookie and storage policies use the site concept instead of origin. Modern browsers may partition or restrict third-party cookies/storage. Exact behavior depends on browser, privacy configuration, and embedding context.

When testing:

- Distinguish top-level navigation from third-party iframes.
- Record both the top-level site and embedded origin.
- Check cookie `SameSite`, `Secure`, and third-party cookie policies.
- Never conclude two origins share data solely because they share a registrable domain.
- Never assume storage is always available inside cross-site iframes.

## 10. Safely Cleaning Up Storage and Service Workers

### 10.1. Cleaning Each Data Type

Use DevTools to delete by key or store whenever possible. In real applications, identify the owner and data purpose before deleting.

| Type | Targeted Cleanup | Post-Cleanup Verification |
|---|---|---|
| localStorage | `removeItem` for keys owned by the app | Keys no longer appear in list |
| sessionStorage | `removeItem` for tab keys | Current tab no longer holds keys |
| Cookie | Expire exact cookie with matching Domain/Path | Cookie disappears from cookie jar |
| IndexedDB | Delete specific database/store after closing connections | Database/store is gone |
| CacheStorage | Delete app-namespaced caches | Caches and request entries are gone |
| Service Worker | Unregister exact registration/scope | Registration is gone after verification |
| HTTP cache | Clear cache via DevTools or browser policy | Network fetches fresh responses as expected |

Never wipe all caches or all databases on an origin without knowing which applications own them.

### 10.2. Logout and Account Switching

Logout must handle every location storing authentication state:

- Server revokes or terminates the session.
- Expire cookies with matching Domain and Path.
- Remove tokens or temporary state if stored by the app.
- Clear cached personal data per user.
- Clear drafts or queues containing account data if required by policy.
- Prevent stale tabs from continuing to display the previous account's data.
- Verify the Service Worker does not serve personal responses from cache.

If users switch accounts in the same browser profile, partition caches/data by identity or wipe the old account's data before displaying new data. Deleting cookies alone does not clear `localStorage`, `IndexedDB`, or `CacheStorage`.

### 10.3. Unregistering Does Not Delete Caches

`ServiceWorkerRegistration.unregister()` removes the registration, yet does not automatically delete `CacheStorage`. Conversely, deleting caches does not unregister the worker. A worker currently controlling a tab may remain its controller until the client navigates, closes, or finishes its lifecycle.

In the lab, click Unregister. Then click Inventory storage and check:

- Did the registration disappear?
- Is the current controller still active?
- Does cache `storage-sw-lab-worker-v1` still exist?
- Is the offline fallback still stored?

Next, reload or close the tab and re-check the controller. Delete caches explicitly via DevTools or namespaced commands; never assume unregistering cleaned up all data.

To delete only the worker's cache after its registration is removed, run:

~~~javascript
await caches.delete("storage-sw-lab-worker-v1");
~~~

This command deletes only the exact named lab cache. In real applications, verify cache owner and version before deleting.

### 10.4. Clear-Site-Data

Servers can return the `Clear-Site-Data` response header to instruct browsers to clear certain data categories for the origin, such as `cache`, `cookies`, or `storage`. This is a broad operation that can impact multiple applications sharing the origin and active user sessions.

Use only when:

- The origin is dedicated to the application or the impact has been evaluated.
- The data categories to clear are precisely scoped.
- Users are handled gracefully if logout occurs.
- Tested across target browsers.
- There is a plan for Service Worker registrations and data that should remain.

Never emit `Clear-Site-Data: "*"` casually on a shared origin. This header does not replace targeted data deletion runbooks.

## 11. Investigating Anomalous Indicators

### 11.1. Storage Indicators

- `localStorage` or `IndexedDB` contains long-lived access/refresh tokens without clear justification.
- Keys outside the application's namespace or appearing unexpectedly after an update.
- Previous user's data remains after logout.
- Multiple copies of sensitive data duplicated across Web Storage and CacheStorage.
- Caches contain private API responses or URLs with tokens/query secrets.
- Data synchronized across storage without documented purpose or retention limits.
- A database or cache growing unusually large.
- The application writes DOM or URL contents into storage without validation.

An unfamiliar key is not automatically malicious. Determine when it was created, the code path writing it, the application version, and the associated feature.

### 11.2. Service Worker Indicators

- Registration has a script URL or scope not belonging to the application.
- A worker appears after installing an extension or visiting an unrelated site.
- Script URL changes unexpectedly.
- A new worker controls a broader path than required by features.
- Fetch handler sends requests to undisclosed domains.
- Worker caches login pages, private API responses, or form contents.
- Worker alters navigations, injects content, or serves stale assets inexplicably.
- Worker updates continuously or enters `redundant` state abnormally.
- Registration persists after the application removed PWA features.

Service Workers are origin-scoped resources. A site can register a worker to control URLs within scope; therefore, checking registrations is essential when investigating anomalous behavior on an origin.

### 11.3. Network Indicators

- Requests to endpoints absent from application documentation.
- Worker issues background requests when the user performs no corresponding action.
- Responses are served from cache when the application expects network responses.
- Cookies or identifying data appear on requests to unexpected hosts.
- Unexpected redirects, scripts, or assets loaded from unfamiliar domains.
- Cache response headers permit storing personal data in shared caches.
- Unusual repeated requests after closing/opening tabs or worker updates.

Record URLs with sensitive queries redacted, initiator, timestamp, status, response headers, and release ID. Never include tokens or cookies in incident reports.

## 12. Integrated Inspection Workflow

Follow this sequence so observations align to a consistent application state.

### Step 1: Record Origin and Initial State

- Record scheme, host, port, and URL.
- Record browser and version.
- Record open tabs, demo login state, and Service Worker controller.
- Capture initial storage inventory.

### Step 2: Populate Demo Data

- Click Create demo data.
- Verify `localStorage` and `sessionStorage`.
- Verify JavaScript-readable cookie.
- Verify `HttpOnly` cookie via DevTools.
- Verify record in IndexedDB.
- Verify cache entry in CacheStorage.

### Step 3: Register Service Worker

- Click Register Service Worker.
- Verify script URL and scope.
- Observe state transitions.
- Verify active worker and controller.
- Verify offline cache creation.

### Step 4: Test Fetch and Offline

- Reload while online and observe requests.
- Enable Offline in DevTools.
- Reload and verify offline fallback.
- Disable Offline and verify network resumes.
- Confirm the worker does not cache sensitive data.

### Step 5: Assess Risks

- Identify whether sensitive data resides in any storage store.
- Cross-check cookie flags.
- Inspect cache namespaces, scope, and script URL.
- Evaluate whether responses could become stale or be served to the wrong user.
- Assess XSS, CSRF, logout, and multi-account behavior.

### Step 6: Controlled Cleanup

- Delete demo keys.
- Delete demo database after closing connections.
- Delete demo cache by name.
- Expire demo cookies.
- Unregister the worker once the lab concludes.
- After unregistering, delete `storage-sw-lab-worker-v1` if full cleanup is needed.
- Reload and inspect final state.

### Step 7: Document Results

- Record test ID, browser/version, origin, and timestamp.
- Record inspected storage keys/caches/databases.
- Record worker script URL, scope, state, and controller.
- Record relevant requests/responses with sensitive data redacted.
- Document conclusion, impact severity, and remediation actions.

## 13. Test Matrix

| ID | Component | Scenario | Expected Result |
|---|---|---|---|
| ST-01 | Origin | Two different ports | Web Storage, IndexedDB, and CacheStorage are separated by origin |
| ST-02 | localStorage | Reload page | Demo keys persist |
| ST-03 | sessionStorage | Reload tab | Demo keys persist in tab |
| ST-04 | sessionStorage | Open independent tab | Changes are not shared across tabs by default |
| ST-05 | Cookie | Read `document.cookie` | HttpOnly cookie does not appear |
| ST-06 | Cookie | Request to matching host/path | Matching cookies are sent per policy |
| ST-07 | Cookie | Compare ports | Cookies are not isolated by port |
| ST-08 | IndexedDB | Read record | Demo record is returned |
| ST-09 | IndexedDB | Delete database while connection is open | May be blocked until connection closes |
| ST-10 | CacheStorage | List caches | Namespaced caches are visible |
| ST-11 | CacheStorage | Delete one cache | Other caches on the origin remain intact |
| ST-12 | Service Worker | Initial registration | Worker installs and activates |
| ST-13 | Service Worker | Inspect controller | Script URL and state are accurate |
| ST-14 | Service Worker | Offline navigation | Offline fallback is returned |
| ST-15 | Service Worker | Unregister | Registration is removed; cache is not auto-deleted |
| ST-16 | Service Worker | Reload after unregister | Page no longer has a controller once client transitions properly |
| ST-17 | Logout | Clear cookies while keeping storage | Web Storage/IDB/cache data still requires separate cleanup |
| ST-18 | Cache | Personal response | Not stored in shared caches |
| ST-19 | Network | Worker fetch event | Requests are handled only per defined routes/methods |
| ST-20 | Cleanup | Clean up demo data | Only lab keys/databases/caches are deleted |

### 13.1. PASS Criteria

A test passes only when:

- Origin and storage scopes are accurately identified.
- No secrets or unnecessary personal data reside in storage.
- Cookies have appropriate attributes and are sent strictly per policy.
- IndexedDB and CacheStorage have clear owners, namespaces, and cleanup.
- Service Worker has expected script URL, scope, and fetch behavior.
- Unregister, cache deletion, and data cleanup are verified separately.
- Network shows no anomalous requests or responses.
- Results have evidence without exposing sensitive data.

Never mark PASS merely because the page loaded successfully. Verify leftover data after logout, offline behavior, and behavior when the Service Worker is no longer registered.

## 14. Inspection Report Template

| Field | Information to Record |
|---|---|
| Test ID | ST-xx |
| Date/Time | Timestamp and timezone |
| Browser | Name, version, profile |
| Origin | Scheme, host, port |
| Application release | Release ID or commit |
| Storage inspected | Cookies, localStorage, sessionStorage, IndexedDB, CacheStorage |
| Sensitive data | Data type, location, present/absent |
| Service Worker | Script URL, scope, state, controller |
| Cache | Cache name and URL entries |
| Network evidence | Request, initiator, status, response source |
| Cleanup | Keys/databases/caches/registrations handled |
| Result | PASS/FAIL and justification |
| Remediation | Owner, action, and due date |

Evidence must redact tokens, cookie values, emails, user IDs, sensitive queries, and document contents. Retain only the minimum data needed to reproduce the issue.

## 15. Common Mistakes

**Assuming HttpOnly makes cookies disappear from DevTools.** HttpOnly prevents JavaScript from reading cookies via `document.cookie`; DevTools and the server can still inspect cookies with appropriate access.

**Assuming localStorage is safe because it is not auto-sent to the server.** Same-origin XSS can read and exfiltrate `localStorage` data. Not being attached automatically to requests does not make data secret.

**Assuming sessionStorage is safer against XSS.** `sessionStorage` limits browsing context and lifetime, yet same-origin JavaScript can still read it.

**Assuming IndexedDB encrypts data.** IndexedDB stores objects per origin; the API does not encrypt data to defend against XSS.

**Assuming clearing cookies clears the entire client-side session.** `localStorage`, `IndexedDB`, `CacheStorage`, and Service Worker registrations have independent lifecycles.

**Assuming unregistering a Service Worker clears caches.** Registration and CacheStorage are two separate mechanisms. Clean up both if required by policy.

**Assuming scope restricts CacheStorage.** Scope restricts which clients a worker controls; CacheStorage is an origin-wide store.

**Assuming two different ports have separate cookie jars.** Cookies are not partitioned by port, even though Web Storage and IndexedDB are partitioned by origin.

**Assuming offline caches are always safe.** Caches can hold personal responses or stale content. Namespaces, policies, expiration, and cleanup are necessary.

**Wiping all site data immediately upon seeing an unfamiliar key.** Identify the owner and impact before deleting so you do not destroy investigative evidence or break another app on the same origin.

## 16. Final Assessment Checklist

### Storage

- [ ] Identified the origin and profile being audited.
- [ ] Inventoried `localStorage` and `sessionStorage`.
- [ ] Checked cookie flags and cookie domain/path.
- [ ] Verified `HttpOnly` cookies via DevTools or server.
- [ ] Checked IndexedDB databases, versions, stores, and records.
- [ ] Checked CacheStorage names and request entries.
- [ ] Searched for tokens, personal data, and leftover data.
- [ ] Verified cleanup on logout and account switching.

### Service Worker

- [ ] Verified script URL and scope.
- [ ] Checked `installing`, `waiting`, `active`, and `redundant` states.
- [ ] Verified the tab's controller.
- [ ] Audited fetch handlers and network initiators.
- [ ] Tested offline fallback.
- [ ] Checked updates and stale assets.
- [ ] Audited cache namespaces and stored data.
- [ ] Verified unregistration and cache cleanup independently.

### Remediation and Evidence

- [ ] Deleted only data belonging to the identified application or lab.
- [ ] Avoided printing secrets in console, logs, or screenshots.
- [ ] Preserved pre-cleanup evidence during incidents.
- [ ] Re-verified after cleanup.
- [ ] Recorded owner, impact severity, and remediation.
- [ ] Verified on target browsers/versions.

## 17. Self-Check Questions

### Question 1

By what factor is `localStorage` partitioned?

A. By path only.  
B. By origin consisting of scheme, host, and port.  
C. By client IP.  
D. By tab name.

**Answer: B.** `localStorage` is origin-scoped storage; paths do not create separate partitions.

### Question 2

Do two applications on the same host but different ports share `localStorage`?

A. Yes, because the host is the same.  
B. No, because port is part of the origin.  
C. Only when using HttpOnly cookies.  
D. Only when sharing the same path.

**Answer: B.** Different ports create different origins for Web Storage.

### Question 3

Are cookies isolated by port?

A. Yes, just like `localStorage`.  
B. No; cookies are scoped by domain/host, path, and other attributes, not by port.  
C. Only Secure cookies are scoped by port.  
D. Only HttpOnly cookies are scoped by port.

**Answer: B.** Never use ports to isolate cookies between applications on the same host.

### Question 4

What does `HttpOnly` protect against?

A. Prevents all requests from sending cookies.  
B. Prevents page JavaScript from reading cookies via `document.cookie`.  
C. Encrypts cookies in DevTools.  
D. Prevents XSS from making authenticated requests.

**Answer: B.** `HttpOnly` reduces direct cookie value theft, yet XSS can still perform actions within the session.

### Question 5

Does IndexedDB automatically encrypt data to protect against XSS?

A. Yes, by default.  
B. No; same-origin JavaScript can access databases the application is allowed to open.  
C. Only when the database exceeds 1 MB.  
D. Only in private browsing mode.

**Answer: B.** IndexedDB is a storage API, not a confidentiality boundary against same-origin code.

### Question 6

Does unregistering a Service Worker automatically delete `CacheStorage`?

A. Yes, it deletes all caches on the origin.  
B. No; registration and CacheStorage must be handled separately.  
C. Deletes only HTTP cache.  
D. Deletes only `localStorage`.

**Answer: B.** Removing a registration does not automatically remove application-managed caches.

### Question 7

What does Service Worker scope restrict?

A. All databases on the origin.  
B. Which clients/URLs the worker can control.  
C. Cookie domain.  
D. `localStorage` path.

**Answer: B.** Scope controls client coverage, not separate storage namespaces.

### Question 8

After logout, the cookie has expired yet profile data remains in IndexedDB. What should be done?

A. Nothing needed since the cookie is gone.  
B. Apply per-user data cleanup in IndexedDB and other storage stores per policy.  
C. Just reload the page.  
D. Change the API port.

**Answer: B.** Each storage type has its own lifecycle; logout must clean up leftover data.

### Question 9

Are two URLs with different paths but the same scheme, host, and port same-origin?

A. No, path is part of the origin.  
B. Yes, path does not participate in determining origin.  
C. Only over HTTPS.  
D. Only with the same cookie.

**Answer: B.** Origin consists of scheme, host, and port.

### Question 10

A Service Worker caches API responses containing account details. What is the primary risk?

A. CacheStorage automatically deletes the responses.  
B. Private data may persist on the device or be served to the wrong user if the cache is not partitioned and cleaned properly.  
C. The browser automatically turns responses public.  
D. CORS automatically encrypts the cache.

**Answer: B.** Caching must be designed around identity, expiration, logout, and privacy.

### Question 11

When deleting an IndexedDB database, what does the `onblocked` event typically indicate?

A. The browser successfully deleted the database.  
B. Another connection is holding the database open and blocking deletion/version upgrade.  
C. An HttpOnly cookie errored.  
D. The Service Worker unregistered.

**Answer: B.** Close connections in related tabs and retry per procedure.

### Question 12

When investigating an unfamiliar worker, which evidence is most useful?

A. Only the website's display name.  
B. Script URL, scope, state, controller, fetch behavior, cache entries, and time of appearance.  
C. Favicon color.  
D. Number of open tabs.

**Answer: B.** This data helps identify which application owns the worker and which requests it can control.

## 18. Key Terms to Remember

| Term | Meaning |
|---|---|
| Origin | Tuple of scheme, host, and port |
| Site | Concept used in certain cookie and privacy policies, distinct from origin |
| Cookie jar | Cookie store managed by the browser |
| HttpOnly | Attribute preventing JavaScript from reading cookies directly |
| SameSite | Attribute controlling cookie transmission in same-site/cross-site contexts |
| localStorage | Synchronous origin-scoped key/value store |
| sessionStorage | Origin- and browsing-context-scoped key/value store |
| IndexedDB | Asynchronous origin-scoped database |
| CacheStorage | API storing Cache objects per origin |
| Service Worker | Browser-managed worker handling events and requests within scope |
| Registration | Service Worker registration bound to a script URL and scope |
| Scope | Range of URLs/clients a worker can control |
| Controller | Service Worker currently controlling a document |
| Precache | Resources fetched and stored in advance, typically during the install event |
| Storage estimate | Usage and quota estimate provided by the browser |
| Cleanup | Deleting data per defined scope and policy |
| Stale cache | Outdated cached content no longer matching current version or state |

## References

- MDN Web Docs — [Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API): overview of browser storage and quotas.
- MDN Web Docs — [Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API): localStorage, sessionStorage, and storage events.
- MDN Web Docs — [IndexedDB API](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API): client-side databases and transactions.
- MDN Web Docs — [Cache](https://developer.mozilla.org/en-US/docs/Web/API/Cache): storing and retrieving responses using the Cache API.
- MDN Web Docs — [CacheStorage](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage): managing origin-scoped cache sets.
- MDN Web Docs — [Service Worker API](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API): registration, scope, lifecycle, and fetch events.
- MDN Web Docs — [Using Service Workers](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers): how to register and inspect Service Workers.
- MDN Web Docs — [HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Cookies): cookie attributes, HttpOnly, Secure, and SameSite.
- MDN Web Docs — [StorageManager.estimate()](https://developer.mozilla.org/en-US/docs/Web/API/StorageManager/estimate): estimating storage usage.
- WHATWG — [HTML Standard: Web Storage](https://html.spec.whatwg.org/multipage/webstorage.html): localStorage and sessionStorage rules.
- WHATWG — [Fetch Standard](https://fetch.spec.whatwg.org/): requests, credentials, cache, and fetch rules.
- W3C — [Service Workers specification](https://w3c.github.io/ServiceWorker/): registration, scope, updates, and lifecycle.

Quota limits, partitioning, DevTools UI, and cookie policies can differ across browsers. Record the browser/version in your report and verify against actual behavior rather than inferring solely from storage names.
