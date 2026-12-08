# Service worker takeover

**Service worker takeover** is the moment when a waiting or newly activated service worker becomes the worker controlling pages within its registered scope. This is a normal part of the Service Worker lifecycle: the browser fetches the new version, installs it, waits for pages using the old version to finish, and then transfers control to the new version.

Two APIs commonly used to shorten the handoff are **skipWaiting()** and **clients.claim()**. skipWaiting() lets a new worker bypass the waiting state to activate even while old pages remain open. clients.claim() lets an active worker take control of existing in-scope clients and dispatches the controllerchange event on the transferred pages.

Takeover can also become a security incident. A service worker can intermediate requests initiated by the pages it controls, return responses from cache, or alter responses before the page receives them. If an attacker gains control over a same-origin service worker script and registers it with a broad scope, malicious code can continue affecting subsequent visits even after the original XSS payload is no longer present on the page.

This lesson belongs to the **Service worker** chapter in the **Browser Security** module (SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY). The content analyzes boundaries between the browser, origin, cookies, and web applications; focusing on the takeover lifecycle, skipWaiting(), clients.claim(), scope, hijacking risks, and implementing safe updates.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain takeover in the service worker lifecycle and distinguish normal takeover from takeover caused by a compromised script.
2. Describe the installing, installed/waiting, activating, activated, and redundant states.
3. Distinguish the roles of skipWaiting() and clients.claim().
4. Track registration, waiting worker, active worker, controller, and the controllerchange event.
5. Explain scope, same-origin restrictions, and the role of the Service-Worker-Allowed header.
6. Identify how XSS, upload endpoints, deployment pipelines, or publishing accounts can lead to unwanted worker registration.
7. Use CSP worker-src and Trusted Types to restrict registered script URL sources.
8. Design compatible updates across page versions, service workers, caches, and backend APIs.
9. Test takeover using DevTools and a Node.js lab featuring v1, v2 waiting, and v2 fast takeover workers.
10. Establish a procedure to detect, revoke suspicious registrations, and recover the application.

## 2. What is takeover?

A service worker runs in an isolated worker context, has no DOM, and does not stay active continuously like an always-open thread. The browser wakes it when there is an event to handle, such as fetch, message, push, or lifecycle events; when idle, the browser can terminate the execution context to save resources.

A registration persists longer than the lifetime of a single service worker instance. When an in-scope page loads, the browser can bind that page to the active worker. The worker can handle fetch events for controlled pages and decide to use the network, cache, or a worker-constructed response.

**Takeover** describes changing the worker controlling a client:

- First installation: the new worker installs and activates; already-open pages are only controlled immediately if the worker calls clients.claim(), otherwise pages typically need the next navigation/reload.
- Normal update: the new worker installs and sits in the waiting state while the old worker continues controlling open pages.
- Fast update: the new worker calls skipWaiting() to activate early; afterward, clients.claim() can transition open pages to the new worker.

Takeover itself is not malicious behavior. PWA applications routinely use it to ship bug fixes or update offline caches. Risk arises when the new worker is incompatible with older pages, or when the registered script is no longer an artifact approved by the development team.

### 2.1. What can a service worker affect?

A service worker controlling a page can:

- Receive fetch events for requests initiated by the controlled page.
- Return responses from Cache Storage or construct new responses.
- Call the network and process responses before returning them to the page.
- Redirect or alter the content the page receives via responses.
- Send messages to in-scope clients and coordinate with page code.
- Persist data in Cache Storage or IndexedDB across page opens.

A service worker has no direct access to the page's DOM, localStorage, or UI. However, if it returns modified HTML or JavaScript for a same-origin page, code loaded in that page can run with the page's privileges. The worker can also observe and process request/response data it intermediates, so sensitive API responses can be affected.

### 2.2. Normal takeover vs. compromised takeover

| Aspect | Normal takeover | Compromised takeover |
| --- | --- | --- |
| Script source | Reviewed and deployed artifact | Modified same-origin script or attacker-controlled registration URL |
| Goal | Update features, caches, or fix bugs | Maintain ability to intercept requests and content |
| Timing | Follows lifecycle or follows user action | May be accelerated with skipWaiting() and clients.claim() |
| Scope | Designed scope | May be overly broadened |
| Control | Versioning, compatibility, rollback | Hard to detect without inspecting registration and scriptURL |

## 3. Lifecycle and control handoff points

A service worker has these main states:

| State | Meaning |
| --- | --- |
| installing | The browser is installing the worker and handling the install event |
| installed / waiting | Installation succeeded; the worker may wait for the old worker to yield control |
| activating | The browser is running the activate event |
| activated | The worker is active and can control in-scope clients |
| redundant | The worker is no longer used, e.g., installation failed or it was replaced |

### 3.1. First installation

~~~mermaid
flowchart TD
    A["Page registers service worker"] --> B["Browser fetches script"]
    B --> C["install"]
    C --> D{"Install finished successfully?"}
    D -->|No| E["redundant"]
    D -->|Yes| F["activate"]
    F --> G["Worker active"]
    G --> H{"Did it call clients.claim()?"}
    H -->|Yes| I["Claim open in-scope clients"]
    H -->|No| J["New pages or next reload become controlled"]
~~~

On first installation, there is no old worker to wait for. After activation, the worker controls pages opened afterward within scope. Pages already open before registration finished typically still lack a controller until reload; clients.claim() lets the active worker claim eligible open clients.

### 3.2. Normal update

When the browser detects a new script different from the version in use, it installs the new worker in the background. The old worker stays active and handles pages under its control. The new worker stays in waiting until no clients are controlled by the old worker and in-flight events finish.

~~~mermaid
sequenceDiagram
    participant P as Open page
    participant W1 as Worker v1
    participant W2 as Worker v2
    P->>W1: In-scope request
    W1-->>P: v1 response
    Note over W2: Browser fetches v2 script
    W2->>W2: install succeeds
    Note over W1,W2: v1 active, v2 waiting
    P->>W1: Continued requests
    W1-->>P: v1 response
    P-->>W1: Client closes
    W2->>W2: activate
    Note over W2: v2 becomes active
~~~

The waiting mechanism prevents two service worker versions from controlling running pages at the same time under the same registration. It also prevents an old page from switching to a new worker mid-session before the application explicitly allows it.

### 3.3. Fast update

If the new worker calls skipWaiting() during installation, the browser can activate it even while the old worker still has open clients. Once the new worker is active, clients.claim() can switch the controller of in-scope clients.

~~~mermaid
sequenceDiagram
    participant P as Open page
    participant W1 as Worker v1
    participant W2 as Worker v2
    P->>W1: In-scope request
    W1-->>P: v1 response
    Note over W2: Browser installs v2 script
    W2->>W2: skipWaiting()
    W2->>W2: activate
    W2->>P: clients.claim()
    P-->>P: controllerchange
    P->>W2: Next request
    W2-->>P: v2 response
~~~

Open pages may still retain the JavaScript, DOM, and memory state of the old UI version while subsequent requests are handled by worker v2. This is a common spot for compatibility bugs if the new worker changes cache keys, response structures, APIs, or data schemas.

## 4. How do skipWaiting() and clients.claim() differ?

The two APIs are frequently mentioned together but solve two different steps.

### 4.1. skipWaiting()

skipWaiting() lets a waiting worker transition to active without waiting for clients controlled by the old worker to close.

Example:

~~~js
self.addEventListener('install', (event) => {
  event.waitUntil(self.skipWaiting());
});
~~~

Calling skipWaiting() does not bypass the install step. If install fails, the worker does not become a valid active version. This API also does not automatically guarantee every open page immediately changes its controller.

### 4.2. clients.claim()

clients.claim() is called by an already-active worker. It sets that worker as the controller for existing in-scope clients. Pages whose controller changes receive the controllerchange event on navigator.serviceWorker.

~~~js
self.addEventListener('activate', (event) => {
  event.waitUntil(clients.claim());
});
~~~

clients.claim() does not let a waiting worker skip the queue. If the new worker is not yet active, calling clients.claim() cannot make it active.

### 4.3. Combining both APIs

~~~js
self.addEventListener('install', (event) => {
  event.waitUntil(self.skipWaiting());
});

self.addEventListener('activate', (event) => {
  event.waitUntil(clients.claim());
});
~~~

This combination enables the new version to activate early and claim open in-scope clients. Use it only when the new version is compatible with already-running old pages, or when the app already has a safe mechanism to prompt users to reload/switch versions.

### 4.4. When should a worker wait?

Keeping a worker in waiting is usually appropriate when:

- Pages run long operations such as checkout, uploads, or form editing.
- The new worker alters cache structure or API responses.
- The application requires user confirmation before reloading.
- The backend is in a transition period and must support both client versions.

You can display a "Update available, reload to apply" notice and reload only once the user finishes their current task. If activating by user choice, the page can message the waiting worker so the worker calls skipWaiting().

## 5. Scope decides which pages a worker can control

A service worker can only be registered from a secure context, typically HTTPS; browsers allow localhost as an exception for development. The script URL and scope must be same-origin with the registering page.

Scope is the URL range of documents the worker can control. It is specified when calling navigator.serviceWorker.register().

~~~js
navigator.serviceWorker.register('/sw.js', {
  scope: '/',
});
~~~

In this example, the script is at the root and the scope is root, so the worker can control origin pages under the / path.

### 5.1. Default scope

If scope is omitted, the default scope is the directory containing the service worker script:

| Script URL | Default scope |
| --- | --- |
| /sw.js | / |
| /assets/sw.js | /assets/ |
| /app/sw.js | /app/ |

Placing the script in a subdirectory often helps limit blast radius. If a script inside a subdirectory needs to control a broader scope, the server must explicitly permit it via the Service-Worker-Allowed response header.

### 5.2. Service-Worker-Allowed can expand scope

For example, the script resides at /assets/sw.js yet the application wants root scope:

~~~http
Service-Worker-Allowed: /
~~~

It can then register:

~~~js
navigator.serviceWorker.register('/assets/sw.js', {
  scope: '/',
});
~~~

This header must be returned on the response of the service worker file itself. It widens the maximum scope the script is allowed to register. Do not add it merely to make registration "work"; identify which pages the worker needs to control and grant broad scope only with clear justification.

### 5.3. Scope does not cross origins

A worker at https://app.example.com cannot control documents on https://payments.example.net. A different subdomain, scheme, or port means a different origin.

An origin can have multiple registrations with different scopes. When scopes overlap, the browser chooses the registration with the most specific scope for the document. Avoid overlapping scopes unless the architecture genuinely requires them.

### 5.4. Scope is client range, not an API allowlist

Scope determines which documents can be controlled by the worker. Once a document is controlled, fetch events can fire for requests initiated by that document, including requests to external resources. Therefore, do not treat scope merely as a list of resource URLs the worker is permitted to read.

## 6. How can service worker takeover be exploited?

A malicious takeover typically requires an attacker to place a service worker script they control at a same-origin URL and cause the browser to register that URL with a suitable scope.

Several paths can lead to this condition:

- **Deployment compromise:** an attacker compromises deploy accounts, CI/CD, or static-asset write permissions and replaces the worker file.
- **Origin/CDN compromise:** the same-origin endpoint serving the worker script has its contents altered.
- **Insecure same-origin uploads:** the application stores user files under the same origin, allowing JavaScript files to be served as registrable scripts.
- **XSS combined with a controllable script endpoint:** an attacker executes JavaScript on the page and has a same-origin URL returning an attacker-controlled script.
- **Untrusted registration URL:** the application pulls scriptURL from a query, message, API response, or user input without validation.

Merely having the ability to run an inline JavaScript snippet via XSS does not automatically mean an attacker can register a script from another origin or from a blob URL. Service workers enforce same-origin and secure-context requirements; an attacker also needs an eligible script URL on the application's origin or the ability to alter the script content served there.

### 6.1. Why can takeover persist after XSS disappears?

An XSS snippet typically runs only when a page carries the payload or the vulnerability is triggered. Once a malicious service worker registers successfully, the registration persists independently of the initial tab. The browser can restart the worker whenever a matching event arrives.

A malicious worker can:

1. Control documents within scope.
2. Tamper with HTML or JavaScript responses received by documents.
3. Alter offline caches or serve stale/forged responses.
4. Redirect requests or exfiltrate response data to an external endpoint.
5. Continue affecting subsequent visits until the registration and script are remediated.

A service worker does not run continuously in the background and does not automatically gain access to read the DOM, localStorage, or cookies like a page. Nevertheless, its ability to intermediate fetches and return content to same-origin pages creates substantial impact.

### 6.2. Takeover reach depends on scope

A worker with scope / can control more pages than a worker with only scope /app/. If a malicious worker is registered at root, it can impact critical routes such as login, account, billing, or APIs called from in-scope pages.

A broad scope does not grant server-side privileges to an attacker on its own. The backend must still authenticate and authorize requests. Still, the worker can alter what the client sends/receives and craft forged content to deceive users or interfere with application flows.

### 6.3. Risks from versions and caches

Fast takeover can produce combinations such as:

- Page v1 with worker v2.
- Page v2 while cache still holds schema v1.
- New worker deletes caches that old tabs still need.
- API responses changed structure while old JavaScript has not reloaded.
- New service worker serves assets from a different release than the current HTML.

This is both an availability risk and potentially a security risk if authorization checks or protective content drift out of sync between client, worker, and server.

## 7. Protecting the service worker registration point

Registering a worker is a long-lived action. Treat scriptURL as a security input, not an ordinary URL string.

### 7.1. Use fixed application-managed script URLs

~~~js
if ('serviceWorker' in navigator && window.isSecureContext) {
  navigator.serviceWorker.register('/sw.js', {
    scope: '/app/',
  }).catch((error) => {
    console.error('Service worker registration failed:', error);
  });
}
~~~

Do not take script URLs or scopes directly from:

- User-controlled query parameters.
- postMessage from untrusted iframes or windows.
- Unverified API responses.
- Form inputs or user-editable configuration values.

If choosing a worker by product, use a fixed list of URLs in code and validate the selection against an allowlist.

### 7.2. CSP worker-src

The CSP directive worker-src restricts allowed sources for Worker, SharedWorker, and ServiceWorker scripts.

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; worker-src 'self'; object-src 'none'; base-uri 'self'
~~~

If worker-src is absent, browsers may fall back sequentially to child-src, script-src, or default-src. Declare worker-src explicitly so the policy is easy to audit.

worker-src 'self' prevents registering worker scripts from origins outside the list. However, it does not distinguish a legitimate same-origin file from a malicious one. If an attacker modifies /sw.js or finds a same-origin endpoint serving a malicious script, the self allowlist still permits that URL. Both the release source and file write permissions must be protected.

### 7.3. Trusted Types for scriptURL

MDN documents the scriptURL parameter of register() as an injection sink. When an application enforces Trusted Types via require-trusted-types-for 'script', pass a TrustedScriptURL created by a policy that validates an allowlist.

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types sw-registration
~~~

~~~js
const swPolicy = trustedTypes.createPolicy('sw-registration', {
  createScriptURL(input) {
    const url = new URL(input, location.origin);

    if (
      url.origin !== location.origin ||
      url.pathname !== '/sw.js' ||
      url.search !== '' ||
      url.hash !== ''
    ) {
      throw new TypeError('Service worker URL is not in the allowlist');
    }

    return url.href;
  },
});

navigator.serviceWorker.register(
  swPolicy.createScriptURL('/sw.js'),
  { scope: '/app/' },
);
~~~

The policy must be controlled by the application and must not become a "trust every string" pass-through. Trusted Types helps govern data entering the sink; it cannot fix cases where an attacker already executes arbitrary code and can invoke the API with an allowed URL.

### 7.4. Protecting artifacts and same-origin endpoints

- Only the release pipeline should be permitted to write service worker files.
- Never serve user-uploaded files as JavaScript on the application's origin.
- Isolate user-uploaded content onto a separate origin that does not share trust with the application.
- Protect CI/CD tokens, bucket/CDN write permissions, and hosting admin accounts.
- Serve the worker with a valid JavaScript MIME type.
- Check redirects and actual responses of the script URL.
- Use HTTPS across the entire application and critical resources.
- Keep scope as narrow as possible and avoid widening with Service-Worker-Allowed unless necessary.

## 8. Designing safe updates

### 8.1. Prepare resources before takeover

In the install event, create a new cache version and fetch core assets. Use event.waitUntil() so the browser marks installation successful only once preparation steps complete.

~~~js
const CACHE_NAME = 'app-v2';
const CORE_ASSETS = [
  '/app/',
  '/app/index.html',
  '/app/app.js',
  '/app/styles.css',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(CORE_ASSETS);
    }),
  );
});
~~~

If addAll() fails, the promise rejects and installation does not complete. The old worker keeps serving the page; this prevents activating a new worker that lacks mandatory assets.

### 8.2. Clean up old caches only after the new worker activates

The new worker should use a distinct versioned cache name. During activate, clean up old application caches after the old worker has yielded control:

~~~js
const CACHE_NAME = 'app-v2';

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      const names = await caches.keys();
      await Promise.all(
        names
          .filter((name) => name.startsWith('app-') && name !== CACHE_NAME)
          .map((name) => caches.delete(name)),
      );
      await clients.claim();
    })(),
  );
});
~~~

Do not delete the v1 cache during v2's install. Worker v1 may still be controlling tabs and need the old cache to handle requests. When using skipWaiting(), carefully check compatibility between old tabs and new caches.

### 8.3. Maintaining compatibility between page and worker

Several strategies:

- Backend APIs support requests from both v1 and v2 clients in parallel during transition.
- The new worker continues handling old cache keys and responses during a transition period.
- Cache assets by version or content hash to avoid overwriting assets currently used by old tabs.
- Delete old caches only once you are certain the new worker and remaining clients do not need them.
- Use backward-compatible schema migrations; avoid altering IndexedDB schemas in ways that break running tabs.
- For critical actions, let users finish or save state before reloading.

### 8.4. Using controlled update notifications

Instead of always calling skipWaiting() as soon as a new version arrives:

1. Leave the new worker in waiting.
2. The page detects registration.waiting.
3. Show an update-available notification.
4. User clicks "Update".
5. The page sends a message to the waiting worker.
6. The worker calls skipWaiting().
7. When controllerchange fires, the page reloads at an appropriate moment.

Example page sending a message:

~~~js
const registration = await navigator.serviceWorker.getRegistration();

if (registration?.waiting) {
  registration.waiting.postMessage({
    type: 'SKIP_WAITING',
  });
}
~~~

Worker handling the message:

~~~js
self.addEventListener('message', (event) => {
  if (event.data?.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
});
~~~

The page can listen for controllerchange and reload only after the user accepts the update:

~~~js
let reloadAfterUpdate = false;

async function applyWaitingUpdate() {
  const registration = await navigator.serviceWorker.getRegistration();

  if (registration?.waiting) {
    reloadAfterUpdate = true;
    registration.waiting.postMessage({
      type: 'SKIP_WAITING',
    });
  }
}

navigator.serviceWorker.addEventListener('controllerchange', () => {
  if (reloadAfterUpdate) {
    reloadAfterUpdate = false;
    window.location.reload();
  }
});
~~~

Call applyWaitingUpdate() after the user confirms the update and the application has saved needed state. The reloadAfterUpdate flag prevents the page from reloading simply because controllerchange fired on first install or outside an intentional update flow.

## 9. Detecting abnormal worker takeover

### 9.1. Inspecting the current controller

~~~js
const controller = navigator.serviceWorker.controller;

console.log({
  controlled: Boolean(controller),
  scriptURL: controller?.scriptURL ?? null,
  state: controller?.state ?? null,
});
~~~

controller is the worker currently controlling the document. If null, the current document is not yet controlled by a service worker.

### 9.2. Listing registrations

~~~js
const registrations = await navigator.serviceWorker.getRegistrations();

for (const registration of registrations) {
  console.log({
    scope: registration.scope,
    installing: registration.installing?.scriptURL ?? null,
    waiting: registration.waiting?.scriptURL ?? null,
    active: registration.active?.scriptURL ?? null,
    updateViaCache: registration.updateViaCache,
  });
}
~~~

Compare scopes and scriptURLs against the application's list of approved workers. An unfamiliar registration at root scope can affect more routes than expected.

### 9.3. Tracking updates and controllerchange

~~~js
const registration = await navigator.serviceWorker.getRegistration();

registration?.addEventListener('updatefound', () => {
  const worker = registration.installing;

  worker?.addEventListener('statechange', () => {
    console.log('Worker state:', worker.state, worker.scriptURL);
  });
});

navigator.serviceWorker.addEventListener('controllerchange', () => {
  console.log(
    'Controller changed:',
    navigator.serviceWorker.controller?.scriptURL,
  );
});
~~~

controllerchange is a useful signal for detecting that a page was just taken over by another worker. In production systems, record worker version, scope, update timestamp, and app release to aid investigation.

### 9.4. DevTools

In Chrome/Edge DevTools:

1. Open Application.
2. Select Service Workers.
3. Inspect the script URL, scope, activated/waiting states, and update options.
4. Open Cache Storage to inspect caches created by the application.
5. Open Network, enable Preserve log, and check whether requests are handled by the service worker.
6. Compare response headers, response bodies, and initiators when content shows signs of tampering.

Menu names and display details vary between browsers. Firefox has a corresponding Storage/Application panel.

## 10. Responding when service worker hijacking is suspected

When there are signs of an unfamiliar worker, address the source script, registration, caches, and open clients together. Calling unregister() alone does not ensure open tabs immediately stop using the current controller.

Recommended procedure:

1. **Isolate the release source:** check worker files on the origin/CDN, deploy history, publish accounts, and static-asset write permissions.
2. **Block the compromised write path:** revoke exposed tokens or accounts, lock down related pipelines/upload endpoints, and deploy verified artifacts.
3. **Inspect registrations:** list scope, active, waiting, installing, and scriptURL in browsers reproducing the incident.
4. **Publish a clean worker:** serve a reviewed script at the same-origin URL with the exact required scope.
5. **Choose appropriate takeover:** use skipWaiting() if rapid revocation is needed and the new worker is compatible; otherwise guide users to close tabs/reload per plan.
6. **Remove suspicious registrations:** call registration.unregister() or use DevTools to unregister; re-check after relevant clients are closed and reloaded.
7. **Clean caches in a controlled way:** delete caches created by the malicious worker after identifying data to keep and ensuring the clean worker is serving.
8. **Re-verify responses:** confirm HTML, scripts, APIs, and assets are no longer altered by the old worker or stale caches.
9. **Assess data exposure:** if the worker could have forwarded sensitive responses externally, run token/session and data incident response per application policy.
10. **Monitor for recurrence:** check registrations and scriptURLs after reloads, new navigations, and subsequent browser launches.

Do not blindly delete all caches or unregister every worker if the application has multiple legitimate registrations. Identify scopes and cache prefixes first to avoid breaking unrelated features.

## 11. Practice: observing takeover with Node.js

This lab uses **Node.js 18 or later**, with no external packages. Browsers permit service workers on localhost as a secure context for development.

The lab runs one origin:

- http://localhost:3000: the application page.
- /sw.js?version=1: worker v1.
- /sw.js?version=2: worker v2 waiting for the old worker to yield control.
- /sw.js?version=2&fast=1: worker v2 calling skipWaiting() and clients.claim() for fast takeover.

The page displays registration state, controller scriptURL, and the response from the /sw-version endpoint. When a worker controls the page, this endpoint is intercepted by the worker to return its version instead of the server's response.

### 11.1. Create file service-worker-takeover-lab.mjs

~~~js
import { createServer } from 'node:http';

const appHtml = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>Service worker takeover lab</title>',
  '<style>',
  'body{font:16px system-ui,sans-serif;max-width:850px;margin:32px auto;padding:0 16px}',
  'button{margin:4px;padding:8px 12px}pre{white-space:pre-wrap;background:#f2f2f2;padding:12px}',
  '</style></head><body>',
  '<h1>Service worker takeover</h1>',
  '<p>Register v1, install v2 in waiting state, then try v2 fast takeover.</p>',
  '<button id="v1">Register worker v1</button>',
  '<button id="v2-wait">Install v2 and wait</button>',
  '<button id="v2-fast">Install v2 fast takeover</button>',
  '<button id="inspect">Inspect status</button>',
  '<button id="fetch-version">Call /sw-version</button>',
  '<h2>Registration</h2><pre id="registration">Not checked yet.</pre>',
  '<h2>Controller</h2><pre id="controller">Not checked yet.</pre>',
  '<h2>Response</h2><pre id="response">Endpoint not called yet.</pre>',
  '<script src="/app.js" defer></script>',
  '</body></html>',
].join('\n');

const appJs = [
  "const registrationOutput = document.querySelector('#registration');",
  "const controllerOutput = document.querySelector('#controller');",
  "const responseOutput = document.querySelector('#response');",
  'let currentRegistration = null;',
  '',
  'function workerInfo(worker) {',
  "  if (!worker) return '—';",
  "  return worker.state + ' | ' + worker.scriptURL;",
  '}',
  '',
  'function render() {',
  "  const controller = navigator.serviceWorker.controller;",
  '  controllerOutput.textContent = controller',
  "    ? workerInfo(controller)",
  "    : 'Page currently has no controller';",
  '  if (!currentRegistration) {',
  "    registrationOutput.textContent = 'No registration found in current scope';",
  '    return;',
  '  }',
  '  registrationOutput.textContent = [',
  "    'scope: ' + currentRegistration.scope,",
  "    'installing: ' + workerInfo(currentRegistration.installing),",
  "    'waiting: ' + workerInfo(currentRegistration.waiting),",
  "    'active: ' + workerInfo(currentRegistration.active),",
  '  ].join("\\n");',
  '}',
  '',
  'function watchRegistration(registration) {',
  '  currentRegistration = registration;',
  "  registration.addEventListener('updatefound', () => {",
  '    const installing = registration.installing;',
  "    installing?.addEventListener('statechange', render);",
  '    render();',
  '  });',
  '  registration.installing?.addEventListener("statechange", render);',
  '  registration.waiting?.addEventListener("statechange", render);',
  '  registration.active?.addEventListener("statechange", render);',
  '  render();',
  '}',
  '',
  'async function registerVersion(version, fast) {',
  '  const scriptURL = "/sw.js?version=" + version + (fast ? "&fast=1" : "");',
  '  const registration = await navigator.serviceWorker.register(scriptURL, {',
  "    scope: '/',",
  '  });',
  '  watchRegistration(registration);',
  '  await inspect();',
  '}',
  '',
  'async function inspect() {',
  "  currentRegistration = await navigator.serviceWorker.getRegistration('/');",
  '  render();',
  '}',
  '',
  'async function fetchVersion() {',
  "  const response = await fetch('/sw-version', { cache: 'no-store' });",
  '  responseOutput.textContent = await response.text();',
  '}',
  '',
  "document.querySelector('#v1').addEventListener('click', () => registerVersion('1', false).catch(showError));",
  "document.querySelector('#v2-wait').addEventListener('click', () => registerVersion('2', false).catch(showError));",
  "document.querySelector('#v2-fast').addEventListener('click', () => registerVersion('2', true).catch(showError));",
  "document.querySelector('#inspect').addEventListener('click', () => inspect().catch(showError));",
  "document.querySelector('#fetch-version').addEventListener('click', () => fetchVersion().catch(showError));",
  '',
  'function showError(error) {',
  "  responseOutput.textContent = 'Error: ' + error.message;",
  '}',
  '',
  "navigator.serviceWorker.addEventListener('controllerchange', () => {",
  '  render();',
  '  fetchVersion().catch(showError);',
  '});',
  '',
  "navigator.serviceWorker.getRegistration('/').then((registration) => {",
  '  if (registration) watchRegistration(registration);',
  '  else render();',
  '});',
].join('\n');

function serviceWorkerSource(version, fast) {
  return [
    'const VERSION = ' + JSON.stringify(version) + ';',
    'const FAST_TAKEOVER = ' + String(fast) + ';',
    '',
    'self.addEventListener("install", (event) => {',
    '  if (FAST_TAKEOVER) {',
    '    event.waitUntil(self.skipWaiting());',
    '  }',
    '});',
    '',
    'self.addEventListener("activate", (event) => {',
    '  event.waitUntil(self.clients.claim());',
    '});',
    '',
    'self.addEventListener("fetch", (event) => {',
    '  const url = new URL(event.request.url);',
    '  if (url.origin === self.location.origin && url.pathname === "/sw-version") {',
    '    event.respondWith(new Response("Response from service worker " + VERSION, {',
    '      headers: {',
    '        "Content-Type": "text/plain; charset=utf-8",',
    '        "Cache-Control": "no-store",',
    '      },',
    '    }));',
    '  }',
    '});',
  ].join('\n');
}

createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');

  if (url.pathname === '/') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'Content-Security-Policy':
        "default-src 'self'; script-src 'self'; style-src 'unsafe-inline'; worker-src 'self'; object-src 'none'; base-uri 'self'",
    });
    res.end(appHtml);
    return;
  }

  if (url.pathname === '/app.js') {
    res.writeHead(200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    res.end(appJs);
    return;
  }

  if (url.pathname === '/sw.js') {
    const version = url.searchParams.get('version') || '1';
    const fast = url.searchParams.get('fast') === '1';
    res.writeHead(200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'Cache-Control': 'no-cache',
    });
    res.end(serviceWorkerSource(version, fast));
    return;
  }

  if (url.pathname === '/sw-version') {
    res.writeHead(200, {
      'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    res.end('Direct response from Node.js server; page is not yet controlled by a service worker.');
    return;
  }

  res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
  res.end('Not found');
}).listen(3000, () => {
  console.log('Open http://localhost:3000');
});
~~~

### 11.2. Run the lab

~~~bash
node service-worker-takeover-lab.mjs
~~~

Open http://localhost:3000 in a browser tab. If you previously ran a lab on the same origin, check and unregister old registrations in DevTools before starting.

### 11.3. Register v1

1. Click **Register worker v1**.
2. The browser fetches /sw.js?version=1, runs install and activate.
3. The worker calls clients.claim(), so the current page can be controlled immediately.
4. Click **Call /sw-version**; the response will show worker version v1.
5. Open a second same-origin tab to observe another client also controlled by the worker.

### 11.4. Install v2 in waiting state

1. Keep the tabs controlled by v1 open.
2. Click **Install v2 and wait**.
3. The browser registers the v2 script for the same / scope.
4. v2 installs without calling skipWaiting(), so it remains in the waiting state while v1 still controls clients.
5. The Registration section displays active v1 and waiting v2.

Close all tabs controlled by v1. Once old clients are closed and pending events finish, v2 can activate. Reopen the page and click **Call /sw-version** to observe the response from v2.

### 11.5. Test fast takeover

1. Re-register v1 if you need an active worker as a baseline.
2. Keep the page controlled by v1 open.
3. Click **Install v2 fast takeover**.
4. The v2 script has fast=1, so it calls skipWaiting() during install.
5. After activate, v2 calls clients.claim().
6. The page receives controllerchange; the Controller section changes to the v2 script URL.
7. Click **Call /sw-version** to confirm the response is now handled by v2.

### 11.6. Inspect in DevTools

- Application → Service Workers: view script URL, scope, active/waiting states.
- Network: view the /sw-version request and determine whether the response went through the service worker.
- Console: observe registration errors or lifecycle errors.
- Application → Cache Storage: this lab does not create caches, but this section is useful when inspecting real applications.
- Open another same-origin tab to observe the new worker claiming multiple in-scope clients.

### 11.7. Lab limitations

- The lab uses localhost and a single origin; it does not simulate an attacker compromising hosting or a CDN.
- The worker only replaces the response of the /sw-version endpoint; it does not modify HTML or collect data.
- The browser may retain registrations from previous runs; inspect scope and unregister old workers before repeating.
- The waiting state depends on whether any clients remain controlled by the old worker.
- The lab does not replace compatibility testing for caches, IndexedDB, backend APIs, or production release workflows.

## 12. Common mistakes during takeover

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Always calling skipWaiting() during install | Old pages can be taken over mid-session by the new worker | Enable fast takeover only when compatible or with a clear reload flow |
| Thinking skipWaiting() switches every tab's controller | Some pages retain the old controller without clients.claim() or reload | Understand the activate and claim steps separately |
| Thinking clients.claim() activates a waiting worker | A worker that is not active cannot claim clients | Wait for activation or use skipWaiting() intentionally |
| Deleting old caches during install | The old worker may still need those caches | Create a new cache version and clean up caches in activate |
| Setting root scope unnecessarily | The worker can affect many routes | Restrict scope to the application's area |
| Widening scope with Service-Worker-Allowed casually | Increases blast radius if the script is compromised | Expand only when there is a reviewed architectural requirement |
| Taking scriptURL from user input | Can create an unintended worker registration path | Use fixed URLs, allowlists, and Trusted Types |
| Relying solely on worker-src 'self' against all takeovers | Malicious same-origin scripts still match self | Protect endpoints, artifacts, uploads, and deploy permissions |
| Unregistering without checking clients/caches | Open tabs or old caches can continue causing confusion | Close/reload clients, verify controller, and clean caches safely |
| Not listening for controllerchange | The page does not know a new worker took over control | Track controller and version in telemetry |

## 13. Service worker takeover security checklist

1. **Inventory registrations:** record scriptURL, scope, version, and owner of each worker.
2. **Restrict scope:** choose the smallest range; audit every Service-Worker-Allowed header.
3. **Keep scriptURL fixed:** never source it from untrusted inputs, queries, or messages.
4. **Enforce worker-src:** declare CSP worker-src explicitly.
5. **Use Trusted Types:** govern TrustedScriptURL when the application enables enforcement.
6. **Protect the origin:** never serve user-uploaded JavaScript on the application's origin.
7. **Protect pipelines:** restrict write access to artifacts, CDNs, deploy tokens, and maintainer accounts.
8. **Manage updates:** monitor updatefound, installing, waiting, and active.
9. **Use skipWaiting conditionally:** verify compatibility before transferring control while old tabs remain open.
10. **Use clients.claim intentionally:** be aware of which in-scope clients will switch controllers.
11. **Version caches:** do not overwrite old caches before the old worker stops using them.
12. **Backend compatibility:** support requests from old clients during the transition window.
13. **Notify users:** allow finishing operations before reloading when needed.
14. **Monitor runtime:** log controller scriptURL, scope, updates, and fetch errors.
15. **Prepare incident response:** know how to inspect registrations, deploy a clean worker, unregister, and clean caches.

## 14. Misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "Takeover is always an attack." | It is a normal lifecycle step; risk depends on script source and how control transfers. |
| "skipWaiting() and clients.claim() do the same thing." | skipWaiting() advances activation; clients.claim() claims client control after activation. |
| "An active worker means every current tab switched controllers." | Open tabs may require clients.claim() or a navigation/reload. |
| "A service worker runs continuously after registration." | The browser can terminate the worker when idle and restart it on events; the registration persists. |
| "A service worker can read the DOM and localStorage." | Workers lack DOM and Web Storage; they can intermediate fetches and use dedicated storage APIs such as Cache Storage/IndexedDB. |
| "XSS always allows registering an arbitrary worker script." | Script URLs must be same-origin and in a secure context; an attacker needs a suitable same-origin endpoint serving a script they control. |
| "worker-src 'self' blocks all malicious scripts." | It restricts sources by origin; a malicious same-origin file can still match self. |
| "Scope only limits fetch target URLs." | Scope defines controlled documents/clients; requests made by those clients can be handled by the worker. |
| "Once unregistered, all tabs immediately have no controller." | Inspect open tabs, reload/close tabs, and re-verify after revoking the registration. |
| "Fast updates are always better than waiting." | Fast takeover can make old pages and the new worker incompatible. |

## 15. Self-assessment questions

**Question 1.** What is service worker takeover?

**Suggested answer:** It is when a new worker becomes active and/or takes control of in-scope clients in place of the previous worker.

**Question 2.** Which state is the new worker usually in when the old worker still controls tabs?

**Suggested answer:** The new worker is in the installed/waiting state after installation succeeds.

**Question 3.** What does skipWaiting() do?

**Suggested answer:** Allows a waiting worker to proceed to active even while clients of the old worker remain open.

**Question 4.** What does clients.claim() do?

**Suggested answer:** An active worker sets itself as the controller for in-scope clients, and transferred pages receive controllerchange.

**Question 5.** Why can fast takeover cause bugs?

**Suggested answer:** Old pages may continue running v1 JavaScript while requests are handled by worker v2, creating mismatches in APIs, caches, or data schemas.

**Question 6.** How is the default scope determined?

**Suggested answer:** It is the directory containing the service worker script; expanding beyond that directory requires an appropriate Service-Worker-Allowed header.

**Question 7.** Why does XSS not automatically allow registering a worker from any URL?

**Suggested answer:** The script URL and scope must be same-origin with the registering page and service workers require a secure context; an attacker needs an eligible same-origin script endpoint.

**Question 8.** What does worker-src 'self' protect against and what are its limits?

**Suggested answer:** It restricts worker script sources to the current origin, yet cannot distinguish legitimate files from malicious files served from the same origin.

**Question 9.** When a malicious worker is suspected, why is calling unregister alone insufficient?

**Suggested answer:** You must inspect open clients, controllers, the source script, caches, and potentially affected data; existing tabs may need to be closed or reloaded.

## References

- W3C — [Service Workers](https://www.w3.org/TR/service-workers/), lifecycle, skipWaiting(), and clients.claim().
- MDN — [Using Service Workers](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers).
- MDN — [ServiceWorkerGlobalScope.skipWaiting()](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerGlobalScope/skipWaiting).
- MDN — [Clients.claim()](https://developer.mozilla.org/en-US/docs/Web/API/Clients/claim).
- MDN — [ServiceWorkerContainer.register()](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/register).
- MDN — [Service-Worker-Allowed header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Service-Worker-Allowed).
- MDN — [CSP worker-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/worker-src).
- MDN — [ServiceWorkerRegistration.unregister()](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerRegistration/unregister).
