# Service worker registration

> **Chapter:** Service worker  
> **Topic:** Service worker registration  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyze security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms. Practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning objectives

After this lesson, you will be able to:

1. Explain the security requirements for registering a Service Worker.
2. Use `navigator.serviceWorker.register()` with an appropriate script URL and scope.
3. Analyze the relationship between the worker file location, control scope, and the `Service-Worker-Allowed` header.
4. Read registration status and the `installing`, `waiting`, `active` lifecycle.
5. Track the worker controller, the `updatefound` event, and check for new versions.
6. Choose `type` and `updateViaCache` based on how scripts are bundled.
7. Unregister properly and understand why Cache Storage remains.
8. Protect the worker script endpoint, scope, and the content the worker is permitted to cache.

## 1. What is a Service Worker registration?

A Service Worker is a worker running in the browser, separate from the web page, that can receive events such as install, activate, fetch, message, and push. The browser manages the worker's lifecycle; it can terminate the worker when idle and restart it when there is an event to handle.

A **registration** is the object stored by the browser to associate a Service Worker script with a URL range (scope) on the same origin. Upon successful registration, the browser downloads the script, installs the worker, and activates it according to the lifecycle. An active worker can control clients within its scope, such as open tabs or pages.

Registering does not mean the worker immediately controls the current page. A page loaded for the first time may not yet have a controller; once the worker activates and claims clients, or on the next navigation/reload, the page becomes controlled.

Minimal example:

```js
if ('serviceWorker' in navigator) {
  const registration = await navigator.serviceWorker.register('/sw.js');
  console.log('Scope:', registration.scope);
}
```

Registrations are stored by the browser per origin and scope. When an application calls register again with the same script and scope, the browser typically reuses the existing registration and checks for updates rather than creating a new independent worker on every call.

A Service Worker is not a continuously running process. Do not use global variables in the worker to store long-lived state; the browser can terminate the worker at any time when no event is being processed. Data that needs to persist should be placed in Cache Storage or IndexedDB with an appropriate design.

The worker runs in its own global scope, typically accessed via the `self` object; it has no `window`, `document`, or `localStorage` like a page. Therefore, do not access the DOM directly from the worker. The page and worker communicate via messages, while shared data must go through appropriate APIs such as IndexedDB or Cache Storage.

## 2. Requirements for registration

### 2.1. Secure context

Service Workers only operate in a secure context. Production websites require HTTPS with a valid certificate. Loopback addresses like `http://localhost` are treated as trustworthy by modern browsers for local development.

| URL | Registration capability |
|---|---|
| `https://app.example.test` | Yes, if the certificate is valid and the browser supports it |
| `http://localhost:3000` | Usually allowed in development environments |
| `http://127.0.0.1:3000` | Usually treated as a trustworthy loopback |
| `http://192.168.1.20` | Typically not a secure context |
| `file:///C:/project/index.html` | Not a standard Service Worker deployment environment |

Quick check:

```js
console.log(window.isSecureContext);
console.log('serviceWorker' in navigator);
```

If the API does not exist, check the secure context, browser support, and environment policies before investigating worker code.

### 2.2. Script must be same-origin

The Service Worker script URL must be same-origin with the registering page. Origin consists of scheme, hostname, and port. A page at `https://app.example.test` cannot register a worker from `https://cdn.example.test/sw.js` or a different port.

Examples:

| Registering page | Script | Result |
|---|---|---|
| `https://app.example.test` | `https://app.example.test/sw.js` | Same-origin |
| `https://app.example.test` | `https://app.example.test:8443/sw.js` | Cross-origin due to port |
| `https://app.example.test` | `http://app.example.test/sw.js` | Cross-origin due to scheme |
| `https://app.example.test` | `https://cdn.example.test/sw.js` | Cross-origin due to hostname |

Do not obtain the worker URL from a query string, CMS content, or user-controlled data. Use a fixed path in code and serve the script from a trusted origin. A worker has authority to handle requests for pages in its scope; registering the wrong script can have broad impact on the application.

### 2.3. Response must be valid JavaScript

The browser must be able to load the worker script from the registered URL. Check:

- The response succeeds and the content is actually JavaScript.
- `Content-Type` is an appropriate JavaScript MIME type, e.g., `text/javascript` or `application/javascript`.
- The server does not return SPA fallback HTML for the `/sw.js` URL.
- The script does not redirect to another origin.
- The URL is not unexpectedly altered in content by a CDN or reverse proxy.

A common mistake is when the worker route does not exist and the server returns `index.html` with status 200. Network may show the request succeeded, but the browser rejects installation because the MIME type or content is not a script.

## 3. Registering with navigator.serviceWorker.register()

The `register()` method accepts a script URL and an options object:

```js
const registration = await navigator.serviceWorker.register(
  '/sw.js',
  {
    scope: '/',
    type: 'classic',
    updateViaCache: 'imports',
  }
);
```

Important options:

| Option | Value | Meaning |
|---|---|---|
| `scope` | Same-origin URL path | Limits which clients the registration can control |
| `type` | `classic` or `module` | Selects a classic worker or module worker; defaults to `classic` |
| `updateViaCache` | `all`, `imports`, `none` | Controls how the HTTP cache is used when checking the worker script and imported scripts |

`register()` returns a Promise that resolves to a `ServiceWorkerRegistration`. This Promise does not mean all clients are already controlled by the worker. Inspect `registration.installing`, `registration.waiting`, `registration.active`, and `navigator.serviceWorker.controller` to understand the current state.

### 3.1. Relative and absolute script URLs

You can pass a relative URL:

```js
await navigator.serviceWorker.register('/sw.js');
```

Or build a URL from the current origin:

```js
const workerUrl = new URL('/sw.js', window.location.origin);
await navigator.serviceWorker.register(workerUrl);
```

Do not concatenate strings from arbitrary input. URLs should be validated before registration; using fixed paths makes review and deployment easier.

### 3.2. Repeated registration

Place the register call in the application initialization flow, rather than generating random scopes on every component render. Repeated calls with the same scope/script are typically handled by the browser as checking the existing registration and updating if needed, but unnecessary calls make the initialization flow harder to observe.

Example initialization with checks:

```js
async function registerAppWorker() {
  if (!('serviceWorker' in navigator)) {
    return null;
  }

  try {
    const registration = await navigator.serviceWorker.register('/sw.js', {
      scope: '/',
      updateViaCache: 'none',
    });

    console.log('Registered scope:', registration.scope);
    return registration;
  } catch (error) {
    console.error('Service Worker registration failed:', error);
    return null;
  }
}
```

Do not silently swallow errors in production. Log the error type and necessary deployment details, but do not log tokens, cookies, or user data.

## 4. Scope determines which URLs a worker controls

Scope is a URL path on the same origin. The worker can only control clients whose URLs fall within the registration's scope. When multiple scopes match, the registration with the more specific (longer) scope path takes precedence.

Examples:

| Script URL | Default scope | URLs typically within range |
|---|---|---|
| `/sw.js` | `/` | `/`, `/products/1`, `/account/` |
| `/app/sw.js` | `/app/` | `/app/`, `/app/orders/` |
| `/admin/sw.js` | `/admin/` | `/admin/`, `/admin/users/` |

If the script is at `/app/sw.js`, the default scope is `/app/`. It does not automatically control `/` or `/admin/`.

### 4.1. Scope is not the script file's path

You can specify a narrower scope:

```js
await navigator.serviceWorker.register('/sw.js', {
  scope: '/shop/',
});
```

In this example, the script is at the root but only controls URLs under `/shop/`. This is useful when one origin hosts multiple independent applications.

### 4.2. Expanding scope with Service-Worker-Allowed

By default, the maximum scope is bounded by the directory containing the script. The server can permit a broader scope via the `Service-Worker-Allowed` response header on the worker file's response itself.

For example, the script is at `/assets/sw.js` but needs scope `/`:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Service-Worker-Allowed: /
```

Then:

```js
await navigator.serviceWorker.register('/assets/sw.js', {
  scope: '/',
});
```

This header only widens the maximum scope allowed by the browser; it does not grant cross-origin permissions and does not bypass the secure-context requirement. Only widen when the application genuinely needs the worker to manage those URLs.

### 4.3. Choose scope according to application boundaries

Do not register scope `/` out of habit if the worker only serves an app under `/app/`. A worker with a broad scope can receive fetch events from more routes, increasing the impact of cache bugs or routing logic flaws.

Determine:

- Which pages need to be controlled?
- Should login, admin, and payment routes go through the same worker?
- Could the worker accidentally serve HTML/cache from another application on the same origin?
- Are there routes requiring separate caching or update policies?

Scope is a routing boundary, not an authorization boundary. The server must still authenticate and authorize every request.

## 5. Registration and worker lifecycle

A registration can hold an installing, waiting, or active worker. An individual worker has states:

| State | Meaning |
|---|---|
| `installing` | The browser is installing the new worker and processing the `install` event |
| `installed` | Installation complete; the new worker may be waiting to activate |
| `activating` | The browser is running the `activate` event |
| `activated` | The worker is active and can handle events for controlled clients |
| `redundant` | The worker is no longer in use, e.g., installation failed or it was replaced |

Commonly inspected registration properties:

- `registration.installing`
- `registration.waiting`
- `registration.active`
- `registration.scope`
- `registration.updateViaCache`

### 5.1. install

When a new script is installed, the browser fires the `install` event. The worker can use `event.waitUntil()` to instruct the browser to wait for essential work to complete, such as creating a minimal shell cache.

```js
self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open('app-shell-v1');
    await cache.addAll(['/', '/offline.html']);
  })());
});
```

If the Promise passed to `waitUntil()` rejects, install may fail and the worker becomes `redundant`. Only pre-cache essential resources; a single wrong file path or error response can break the entire installation step.

### 5.2. waiting and version updates

When an active worker already exists, a new worker may finish installing and enter the waiting state while clients are still controlled by the old worker. The browser waits to avoid swapping workers mid-session and causing open pages to mix incompatible logic or caches.

This is normal behavior. You should not automatically call `skipWaiting()` on every update if the new version is incompatible with running pages.

If the product has an "Update app" button, notify the user and coordinate a reload when the new version is ready. Before activating immediately, ensure APIs, cache schemas, and old HTML/JS can work together.

### 5.3. activate

When the new worker is allowed to become active, the browser fires the `activate` event. This is the right moment to clean up caches from older versions or perform controlled migrations.

```js
self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(
      keys
        .filter((key) => key.startsWith('app-shell-') && key !== 'app-shell-v2')
        .map((key) => caches.delete(key))
    );
    await self.clients.claim();
  })());
});
```

`clients.claim()` asks the active worker to take control of existing clients within scope. The page may receive a `controllerchange` event. Do not use claim to bypass compatibility testing; a page running old code could start sending requests through the new worker.

### 5.4. ready and controller

`navigator.serviceWorker.ready` returns a Promise that waits for an active registration usable by the current page:

```js
const registration = await navigator.serviceWorker.register('/sw.js');
const readyRegistration = await navigator.serviceWorker.ready;

console.log('Active worker:', readyRegistration.active?.state);
console.log('Current controller:', navigator.serviceWorker.controller);
```

`ready` is neither a timeout nor an error state; the Promise can remain pending if no matching active worker exists yet. `navigator.serviceWorker.controller` is the worker currently controlling the document. This value can be `null` on first load before a worker controls the client.

Track controller changes:

```js
navigator.serviceWorker.addEventListener('controllerchange', () => {
  console.log('Document controller changed');
});
```

Do not use `registration.active !== null` to conclude that the current page is controlled. Check `navigator.serviceWorker.controller`.

## 6. Monitoring registrations and updates

### 6.1. updatefound and statechange

The registration's `updatefound` event signals that a new worker has started installing. You can track that worker's state:

```js
function observeRegistration(registration) {
  const logWorker = (worker) => {
    if (!worker) return;
    console.log('Worker state:', worker.state);
    worker.addEventListener('statechange', () => {
      console.log('Worker state changed:', worker.state);
    });
  };

  logWorker(registration.installing);
  logWorker(registration.waiting);
  logWorker(registration.active);

  registration.addEventListener('updatefound', () => {
    logWorker(registration.installing);
  });
}
```

States can change quickly. The UI should display meaningful statuses such as "Installing", "Update waiting", or "Ready", rather than relying on a single point-in-time read.

### 6.2. Proactively checking for updates

The browser checks for updates automatically on a schedule and under certain conditions such as navigating to an in-scope page. The application can also request a check:

```js
const registration = await navigator.serviceWorker.getRegistration('/');

if (registration) {
  await registration.update();
}
```

`update()` triggers the check for a new script. It does not guarantee a new version exists and does not mean a new worker is active right when the Promise resolves.

Do not call update repeatedly on a short timer. Checking too frequently increases requests and can create unnecessary server load.

### 6.3. HTTP cache and updateViaCache

`updateViaCache` determines how the browser uses the HTTP cache when checking the worker script and imported scripts:

| Value | Main script | Imported scripts |
|---|---|---|
| `all` | May use HTTP cache | May use HTTP cache |
| `imports` (default) | Does not use HTTP cache | May use HTTP cache |
| `none` | Does not use HTTP cache | Does not use HTTP cache |

Example:

```js
await navigator.serviceWorker.register('/sw.js', {
  updateViaCache: 'none',
});
```

For the main worker script, the server should usually return `Cache-Control: no-cache` so the browser can revalidate when checking for updates. This differs from `no-store`: no-cache allows storing the response while requiring revalidation before reuse; no-store instructs caches not to store the response in the HTTP cache.

Do not confuse the HTTP cache for the script file with Cache Storage managed by worker code. The two mechanisms have different lifecycles and APIs.

## 7. Classic worker, module worker, and imports

By default, `register()` uses `type: 'classic'`. A classic worker can use `importScripts()` to load additional scripts.

```js
await navigator.serviceWorker.register('/sw.js', {
  type: 'classic',
});
```

If the project bundles the worker as an ES module, you can register:

```js
await navigator.serviceWorker.register('/sw.js', {
  type: 'module',
});
```

A module worker uses JavaScript module import syntax. Check browser support, import paths, and build/deploy setups before switching types. Do not mix `importScripts()` with a module worker.

Whether using classic or module, the worker script must still comply with secure context, same-origin, and MIME type requirements. Imported files must also be served with accurate content and updated in sync with the main worker.

## 8. Unregistering and cleaning up data

`registration.unregister()` asks the browser to remove the registration:

```js
const registration = await navigator.serviceWorker.getRegistration('/');

if (registration) {
  const removed = await registration.unregister();
  console.log('Unregistered:', removed);
}
```

The return value indicates whether the registration was removed. Removing a registration does not mean the worker immediately disappears from open tabs. Existing clients may continue being controlled by the active worker until they close or leave scope; the browser will not use the removed registration to control new clients under normal flow.

Unregistering also does not delete Cache Storage. If the application needs to clean caches, do so separately and restrict to the exact prefix owned by the application:

```js
const keys = await caches.keys();

await Promise.all(
  keys
    .filter((key) => key.startsWith('my-app-cache-'))
    .map((key) => caches.delete(key))
);
```

Do not delete all caches on the origin if multiple applications share the same origin. Namespace cache names to avoid deleting data belonging to other components.

## 9. Security when registering a Service Worker

A Service Worker can become an intermediary for requests from pages within its scope. If the worker script is replaced or misconfigured, it can return forged content, serve stale caches, leak data, or disrupt the application.

### 9.1. Protecting the worker script

- Serve the script from the application's origin and a fixed URL.
- Do not allow users to upload or modify files used as worker scripts.
- Protect the build pipeline, CDN, reverse proxy, and deployment permissions.
- Set the correct JavaScript MIME type.
- Use an appropriate `Cache-Control: no-cache` for the main script to support update checks.
- Control redirects and ensure the endpoint does not return an SPA fallback.
- Review every worker change as code running at the application's network boundary.

An XSS or compromised dependency can allow an attacker to execute same-origin JavaScript. If the application allows registering a worker from a path where an attacker can write content, the risk can persist across navigations. Do not serve untrusted uploaded content under paths that could become a worker script.

### 9.2. Restricting worker sources with CSP

CSP provides the `worker-src` directive to restrict worker script sources:

```http
Content-Security-Policy: worker-src 'self'
```

This directive applies to worker sources such as Worker, SharedWorker, and Service Worker in supporting browsers. The document's CSP must also allow application scripts to call the registration API; the worker's response can carry its own CSP to restrict behavior inside the worker global.

`worker-src 'self'` does not protect against malicious scripts already allowed to run same-origin if the origin hosts an untrusted worker file. Control the content and write permissions of the worker endpoint on the server.

### 9.3. Do not cache sensitive data in a shared way

A worker can write responses to Cache Storage. Do not cache by default:

- Responses containing personal information or account data.
- API responses that depend on session/cookies or authorization.
- Admin content, invoices, or payment details.
- Responses with tokens or credentials in the body/headers.

If caching personal data is unavoidable, design per-user/session partitioning, logout cleanup policies, account switching handling, and pre-replay response checks. Do not use the cache as storage for access tokens or refresh tokens.

### 9.4. The server remains the place that enforces authorization

A Service Worker does not replace authentication or authorization on the server. Users can bypass the worker, remove the registration, call APIs directly, or use another client. Every sensitive endpoint must still verify the session/token and permissions on each request.

Scope only decides which client URLs a worker can control; it does not grant permission to read server data and is not an access-control boundary.

## 10. Diagnosing registration errors

| Symptom | Possible cause | How to check |
|---|---|---|
| `navigator.serviceWorker` does not exist | Page is not in a secure context or browser lacks support | Check `window.isSecureContext`, URL, and browser |
| `register()` rejects | Wrong URL, cross-origin script, blocked by policy, or invalid response | Read exception, Console, and Network |
| MIME type error | Server returns HTML or non-JavaScript content type | Inspect response body and `Content-Type` of `/sw.js` |
| Scope rejected | Scope broader than script directory limit | Check script location and `Service-Worker-Allowed` header |
| Worker does not activate | `install` failed or Promise inside `waitUntil()` rejected | Check `redundant` state, Console, and pre-cache requests |
| Worker is waiting | Old clients are still controlled by the active worker | Check open tabs and the update workflow |
| Page has no controller | Worker is not active/claimed or page is outside scope | Check `navigator.serviceWorker.controller` and `registration.scope` |
| Update does not appear | Script unchanged, HTTP cache/CDN holds old version, or browser hasn't checked | Call `registration.update()`, inspect response and `updateViaCache` |
| Unregistered but worker still runs in current tab | Old client is still controlled by the worker | Close tabs in scope and reopen |
| Offline page does not appear | Navigation is not controlled or fallback was not cached | Reload after activation, inspect Cache Storage and fetch handler |

### 10.1. Inspecting with DevTools

In a Chromium-based browser:

1. Open DevTools → Application → Service Workers.
2. View the script URL, scope, worker state, and controlled clients.
3. Use Update or trigger an update check to verify the new worker.
4. View Cache Storage to inspect caches created by the worker.
5. Open Network, enable Preserve log, and inspect requests to the worker script.
6. Test Offline once the page is controlled by the worker.
7. When debugging, use Unregister or Clear site data deliberately; this action may delete other storage for the origin.

DevTools tab names and locations can vary by browser. Distinguish registration failures from fetch handler bugs: a worker can register successfully while its request-handling logic is still broken.

## 11. Practice: Service Worker registration lab with Node.js

The lab uses built-in Node.js modules with no external packages. The server runs on `http://localhost:3000`, a secure context permitted by modern browsers in development.

The lab lets you observe:

- Registering script `/sw.js` with scope `/`.
- Monitoring registration, states, and controller.
- Checking for updates via `registration.update()`.
- Removing a registration.
- Caching a shell page and returning an offline page when navigation cannot reach the server.

### Step 1 — Create file `service-worker-registration-lab.cjs`

```js
const http = require('node:http');

const page = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>Service Worker registration lab</title></head><body>',
  '<h1>Service Worker registration lab</h1>',
  '<p>Origin: http://localhost:3000</p>',
  '<button id="register" type="button">Register</button>',
  '<button id="inspect" type="button">Inspect registration</button>',
  '<button id="update" type="button">Check update</button>',
  '<button id="unregister" type="button">Unregister</button>',
  '<button id="clear-cache" type="button">Clear lab cache</button>',
  '<p id="controller">Controller: not checked</p>',
  '<pre id="log"></pre>',
  '<script>',
  "const output = document.querySelector('#log');",
  "const controllerText = document.querySelector('#controller');",
  'let currentRegistration = null;',
  'function log(message) { output.textContent += message + "\\n"; }',
  'function workerState(worker) { return worker ? worker.state : "none"; }',
  'function showController() {',
  "  controllerText.textContent = 'Controller: ' +",
  "    (navigator.serviceWorker.controller ? 'active' : 'none');",
  '}',
  "if ('serviceWorker' in navigator) {",
  "  navigator.serviceWorker.addEventListener('controllerchange', () => {",
  "    showController();",
  "    log('controllerchange');",
  '  });',
  '}',
  'async function inspectRegistration(registration) {',
  '  if (!registration) { log("Registration not found."); return; }',
  '  currentRegistration = registration;',
  '  log("scope: " + registration.scope);',
  '  log("installing: " + workerState(registration.installing));',
  '  log("waiting: " + workerState(registration.waiting));',
  '  log("active: " + workerState(registration.active));',
  '  showController();',
  '}',
  "document.querySelector('#register').addEventListener('click', async () => {",
  "  if (!('serviceWorker' in navigator)) {",
  '    log("Browser does not support Service Worker.");',
  '    return;',
  '  }',
  '  try {',
  '    const registration = await navigator.serviceWorker.register("/sw.js", {',
  '      scope: "/",',
  '      type: "classic",',
  '      updateViaCache: "none"',
  '    });',
  '    currentRegistration = registration;',
  '    registration.addEventListener("updatefound", () => {',
  '      const worker = registration.installing;',
  '      if (!worker) return;',
  '      log("updatefound: " + worker.state);',
  '      worker.addEventListener("statechange", () => {',
  '        log("worker state: " + worker.state);',
  '      });',
  '    });',
  '    await inspectRegistration(registration);',
  '    const ready = await navigator.serviceWorker.ready;',
  '    log("ready active: " + workerState(ready.active));',
  '    showController();',
  '  } catch (error) {',
  '    log("register failed: " + error.name + " - " + error.message);',
  '  }',
  '});',
  "document.querySelector('#inspect').addEventListener('click', async () => {",
  '  try {',
  '    const registration = await navigator.serviceWorker.getRegistration("/");',
  '    await inspectRegistration(registration);',
  '  } catch (error) { log("inspect failed: " + error.name); }',
  '});',
  "document.querySelector('#update').addEventListener('click', async () => {",
  '  try {',
  '    const registration = currentRegistration ||',
  '      await navigator.serviceWorker.getRegistration("/");',
  '    if (!registration) { log("No registration yet."); return; }',
  '    await registration.update();',
  '    log("Requested update check.");',
  '    await inspectRegistration(registration);',
  '  } catch (error) { log("update failed: " + error.name); }',
  '});',
  "document.querySelector('#unregister').addEventListener('click', async () => {",
  '  try {',
  '    const registration = currentRegistration ||',
  '      await navigator.serviceWorker.getRegistration("/");',
  '    if (!registration) { log("No registration to unregister."); return; }',
  '    const removed = await registration.unregister();',
  '    log("unregister returned: " + removed);',
  '    log("The current tab may still be controlled by the old worker until it leaves scope.");',
  '  } catch (error) { log("unregister failed: " + error.name); }',
  '});',
  "document.querySelector('#clear-cache').addEventListener('click', async () => {",
  '  const keys = await caches.keys();',
  '  const labKeys = keys.filter((key) => key.startsWith("registration-lab-"));',
  '  await Promise.all(labKeys.map((key) => caches.delete(key)));',
  '  log("Deleted lab caches: " + labKeys.join(", "));',
  '});',
  'showController();',
  '</script>',
  '</body></html>',
].join('\n');

const worker = [
  'const CACHE_NAME = "registration-lab-v1";',
  '',
  'self.addEventListener("install", (event) => {',
  '  event.waitUntil((async () => {',
  '    const cache = await caches.open(CACHE_NAME);',
  '    await cache.addAll(["/", "/offline.html"]);',
  '  })());',
  '});',
  '',
  'self.addEventListener("activate", (event) => {',
  '  event.waitUntil((async () => {',
  '    const keys = await caches.keys();',
  '    await Promise.all(keys',
  '      .filter((key) => key.startsWith("registration-lab-") && key !== CACHE_NAME)',
  '      .map((key) => caches.delete(key)));',
  '    await self.clients.claim();',
  '  })());',
  '});',
  '',
  'self.addEventListener("fetch", (event) => {',
  '  if (event.request.mode !== "navigate") return;',
  '  const requestUrl = new URL(event.request.url);',
  '  if (requestUrl.origin !== self.location.origin) return;',
  '  event.respondWith((async () => {',
  '    try {',
  '      return await fetch(event.request);',
  '    } catch {',
  '      const cached = await caches.match("/offline.html");',
  '      return cached || new Response("Offline", {',
  '        status: 503,',
  '        headers: { "Content-Type": "text/plain; charset=utf-8" }',
  '      });',
  '    }',
  '  })());',
  '});',
].join('\n');

const offlinePage = [
  '<!doctype html>',
  '<html lang="en"><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>Offline</title><body>',
  '<h1>You are offline</h1>',
  '<p>The Service Worker returned the fallback page from Cache Storage.</p>',
  '<a href="/">Try reloading</a>',
  '</body></html>',
].join('\n');

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');

  if (req.method !== 'GET') {
    res.writeHead(405);
    return res.end('Method not allowed');
  }

  if (url.pathname === '/') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    return res.end(page);
  }

  if (url.pathname === '/sw.js') {
    res.writeHead(200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'Cache-Control': 'no-cache',
    });
    return res.end(worker);
  }

  if (url.pathname === '/offline.html') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    return res.end(offlinePage);
  }

  res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
  res.end('Not found');
});

server.listen(3000, 'localhost', () => {
  console.log('Open http://localhost:3000');
});
```

### Step 2 — Run the lab

```sh
node service-worker-registration-lab.cjs
```

Open `http://localhost:3000`. If port 3000 is already in use, change the port in the server and the corresponding URLs in the worker/page example.

### Step 3 — Register and observe scope

1. Click **Register**.
2. Observe that the `scope` log should be `http://localhost:3000/`.
3. Observe the installing, waiting, and active states as the browser installs the worker.
4. After activation, `controllerchange` may appear because the worker calls `clients.claim()`.
5. Click **Inspect registration** to re-read the status and controller.

If `controller` is none at first, wait for activation or reload the page. A registration may already exist even if the current document is not yet controlled.

### Step 4 — Test offline fallback

1. Register the worker and wait until it is active.
2. Open DevTools → Network and enable Offline.
3. Reload the page within scope `/`.
4. The browser should receive `/offline.html` from Cache Storage.
5. Disable Offline and reload to return to the lab page.

If the offline fallback does not appear, verify that the page had a controller before switching Offline and that the install step successfully cached both `/` and `/offline.html`.

### Step 5 — Test updates

Change the string `registration-lab-v1` in the worker to `registration-lab-v2`, save the lab file, and restart the Node server so the `/sw.js` endpoint serves the new content. Then click **Check update**. The browser will download and install the new version. Observe `updatefound` and state changes. If old clients remain, the new worker may stay in waiting.

The lab does not automatically call `skipWaiting()`: learners can observe the update waiting behavior and understand why the browser does not swap the worker controlling open tabs immediately.

### Step 6 — Unregister and clear cache

1. Click **Unregister** to remove the registration.
2. The current tab may still be controlled by the old worker; close the tab or reload after the worker has no remaining clients.
3. Click **Clear lab cache** to delete caches with the lab's dedicated prefix.
4. Check Application → Service Workers and Cache Storage to confirm the state.

Unregistering and clearing caches are two separate operations. Do not delete all origin caches in an environment where other applications are running.

## 12. Registration deployment checklist

- [ ] The page is served in a secure context.
- [ ] The worker script uses a fixed URL and is same-origin with the registering page.
- [ ] The server returns JavaScript with the correct MIME type, not an SPA fallback.
- [ ] Redirects and CDNs do not unexpectedly modify the worker content.
- [ ] The scope covers only the routes that need to be controlled.
- [ ] If expanding scope beyond the script directory, `Service-Worker-Allowed` is intentionally configured.
- [ ] Registration is called during an appropriate initialization flow, without generating random scopes.
- [ ] The UI distinguishes an active registration from the current document's controller.
- [ ] Install uses `waitUntil()` and pre-caches only mandatory resources.
- [ ] Updates are tested with old tabs, waiting workers, and version compatibility.
- [ ] `updateViaCache` and HTTP cache headers are chosen intentionally.
- [ ] Unregistering is not confused with deleting Cache Storage.
- [ ] CSP `worker-src` restricts worker sources appropriately.
- [ ] The worker endpoint cannot be controlled by users or uploaded content.
- [ ] Caches do not store tokens or shared personal responses outside the design.
- [ ] The server still authenticates and authorizes independently of the Service Worker.

## 13. Self-check questions

**1.** What components does a Service Worker registration associate?  
**Answer:** A Service Worker script with a scope URL on the same origin, so the browser can manage the worker's lifecycle and eligible clients that can be controlled.

**2.** Why does a Service Worker require a secure context?  
**Answer:** Because the worker can intercept requests from pages in scope, the browser requires a trusted channel and environment; HTTPS and localhost are the common cases.

**3.** Can a cross-origin script URL be registered?  
**Answer:** No. The worker script must be same-origin with the registering document.

**4.** What is the default scope of `/assets/sw.js`?  
**Answer:** `/assets/`; obtaining a broader scope requires configuring an appropriate `Service-Worker-Allowed` header.

**5.** What does `Service-Worker-Allowed` do?  
**Answer:** It sets the maximum scope limit that the script is allowed to register; it does not grant cross-origin permissions.

**6.** How does `registration.active` differ from `navigator.serviceWorker.controller`?  
**Answer:** active is the registration's active worker; controller is the worker currently controlling a specific document.

**7.** Why might a new worker stay in the waiting state?  
**Answer:** The old worker is still controlling open clients; the browser waits for old clients to leave so it does not swap workers mid-session.

**8.** What does `updateViaCache` control?  
**Answer:** How the HTTP cache is used when checking the main Service Worker script and imported scripts.

**9.** Does unregistering delete Cache Storage?  
**Answer:** No. Removing a registration and deleting caches are two independent operations.

**10.** Does Service Worker scope replace server-side authorization?  
**Answer:** No. Scope only determines which client URLs a worker can control; the server must still authenticate and authorize every request.

## Summary

Service Worker registration is the step where the browser binds a same-origin script to a scope URL to manage the worker's lifecycle and controlled clients. Registration requires a secure context, a valid JavaScript script, and a scope within permitted bounds. Track installing/waiting/active, distinguish the registration from the controller, manage updates and caches, and understand that unregistering does not automatically clear Cache Storage. Because a worker can intercept requests within its range, the script, scope, and cache must be protected as a critical security component; authorization must still be enforced on the server.
