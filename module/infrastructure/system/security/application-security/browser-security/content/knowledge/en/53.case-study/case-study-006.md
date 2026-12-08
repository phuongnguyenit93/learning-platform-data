# Malicious Service Worker: Incident Analysis and Safe Recovery

A service worker is a script running in the browser background that can intercept requests from pages within its scope, serve content from cache, and handle events such as push or background sync. This mechanism enables offline web applications and improves performance. If a service worker is replaced with malicious code, browsers can continue executing the malicious logic even after the server has been fixed.

This case study simulates an incident where a service worker on a customer portal is modified following a frontend deployment. The new worker controls pages within the app's scope, returns altered content from Cache Storage, and observes certain user requests. The response team must identify which worker controls the browser, preserve evidence, stop further distribution of malicious code, revoke potentially exposed credentials, clean browser state, and verify that the clean worker is active.

The lesson situates the incident within browser security concepts: origins, cookies, Same-Origin Policy, CSP, caching, XSS, release pipelines, and service worker capabilities. Hands-on steps must be performed strictly in lab environments or authorized test systems.

## Learning objectives

After this lesson, you will be able to:

- Explain service workers, registrations, scope, lifecycle, and client control.
- Identify how a malicious worker can impact pages and requests.
- Distinguish a malicious service worker from browser extensions, XSS, and stale cached content.
- Inspect registrations, script URLs, scopes, states, and controlled clients.
- Preserve evidence prior to unregistering or clearing caches.
- Execute containment across servers, CDNs, deployment pipelines, and browsers.
- Assess tokens, sessions, and data that may have been accessed.
- Clean Cache Storage, IndexedDB, push subscriptions, and background sync state.
- Restore a clean worker without leaving browsers loading malicious versions.
- Design deployment controls, CSP, cache headers, and monitoring to prevent recurrence.

## 1. Case study context

An organization operates a customer portal at `https://portal.example.test`. The app uses a service worker at `/app/sw.js` with scope `/app/` to cache the app shell, images, stylesheets, and certain offline responses.

After a frontend release, the support team receives multiple reports:

- Some users see a login form with unusual text and styling.
- Certain pages keep loading old JavaScript even though the CDN was updated.
- DevTools shows requests to `/app/` are fulfilled by a service worker.
- A few users report unauthorized account activity.
- Browsers closed and reopened on devices still load abnormal content.

Initial investigation shows an active registration at scope `/app/`, but the script URL and contents do not match the approved release artifact. Cache Storage contains entries outside the application's expected cache list. The response team suspects the worker was replaced via a compromised frontend pipeline or a same-origin script authorized to register a worker.

### 1.1 Pre-incident architecture

~~~text
Browser
  |
  | HTTPS
  v
https://portal.example.test
  |
  +-- /app/index.html
  |
  +-- /app/assets/*
  |
  +-- /app/sw.js
        |
        +-- scope: /app/
        +-- Cache Storage: app-shell-v12
        +-- fetch handler
        +-- offline fallback
~~~

Pages inside the scope come under the service worker's control once the registration activates and clients are claimed or navigated. Once controlled, the worker receives fetch events from those clients and decides whether to return responses from network, cache, or fallback logic.

### 1.2 Incident hypotheses

The team formulates hypotheses to verify:

1. Deployment pipeline or deploy credentials were compromised, altering the worker file.
2. An XSS vulnerability or third-party same-origin script registered an unexpected worker.
3. The legitimate worker file was replaced on the CDN, static hosting, or object storage.
4. An older worker remained active and continued serving stale caches after a server release.
5. An endpoint browser extension or software injected into pages, mimicking a malicious service worker.

Never conclude root cause solely from seeing stale content or requests marked "from ServiceWorker." Cross-check registrations, live script content, release artifacts, and distribution logs.

## 2. How service workers operate

A service worker is a type of Web Worker bound to an origin and a scope. It runs in an isolated global context without direct access to page DOM, yet communicates with clients via messages and handles browser-dispatched events.

Service workers are commonly used to:

- Intercept requests from controlled clients.
- Cache assets and responses.
- Serve offline content.
- Receive push events.
- Process background sync where supported.
- Manage web app installation experiences.

Service workers require a secure context, typically HTTPS (`localhost` is treated as a secure context for development). The registered script must be same-origin with the registering document.

### 2.1 Registration and scope

Page registering the worker:

~~~javascript
navigator.serviceWorker.register("/app/sw.js", {
  scope: "/app/"
});
~~~

A registration associates a script URL with a scope. Scope defines which document URLs the worker can control. By default, scope is bounded by the script's directory; the `scope` option can narrow that scope.

The script response can include the `Service-Worker-Allowed` header to allow a broader scope than the default directory. Inspect the script URL, requested scope, and server-returned headers together.

Example:

~~~http
Service-Worker-Allowed: /
~~~

This header allows a script at `/app/sw.js` to register a broader scope than `/app/` when intentionally designed. If added unexpectedly, control can extend farther than intended.

### 2.2 Lifecycle

Basic lifecycle states:

| State | Meaning |
|---|---|
| **installing** | Browser is installing the new worker |
| **installed / waiting** | Worker is installed but may wait for the old worker and clients |
| **activating** | Worker is transitioning to active |
| **activated** | Worker is active and can handle events |
| **redundant** | Worker is no longer used, e.g., install failed or replaced |

New workers typically wait until old workers finish and existing clients close or navigate away. Code can call `skipWaiting()` to instruct the new worker to bypass waiting. Upon activation, `clients.claim()` lets the worker immediately take control of eligible open clients.

Both APIs are useful during normal deployments but shift handover timing. If malicious code invokes them, a new worker can rapidly take over open tabs.

### 2.3 Worker and client control

A document can inspect its controlling worker:

~~~javascript
const controller = navigator.serviceWorker.controller;

console.log(controller ? controller.scriptURL : "No controller");
~~~

`navigator.serviceWorker.controller` reveals which worker currently controls the document; it is `null` if the page is uncontrolled.

A registration may simultaneously hold `installing`, `waiting`, and `active` workers. Check all three, as a suspicious worker may be waiting to activate while an older worker remains active.

### 2.4 No direct DOM access, yet substantial power

Service workers cannot directly call `document.querySelector()` or read page DOM like page scripts. However, workers can:

- Observe requests issued by controlled clients.
- Alter responses delivered to clients.
- Return modified HTML, JavaScript, or JSON.
- Serve content from caches they manage.
- Issue network requests within browser and policy constraints.
- Exchange messages with clients.
- Handle push or background sync events if configured.

A malicious worker can cause pages to load altered scripts or modify UI content. If the page executes that content, impact extends into the page's JavaScript context.

### 2.5 Limits of service workers

Do not overstate worker capabilities:

- Workers cannot directly read page DOM.
- Workers cannot read `HttpOnly` cookies via `document.cookie`.
- Workers only control clients matching their registration and scope.
- Workers do not automatically bypass Same-Origin Policy or CORS.
- CORS and request modes still govern reading cross-origin responses.
- Workers cannot arbitrarily read all browser data or other origins.

Still, workers can influence requests initiated by controlled clients. When a client sends session cookies to same-origin APIs, a malicious worker can observe or modify request/response flows within browser rules. Thus, `HttpOnly` cookies do not eliminate the risk of a malicious worker.

## 3. What can a malicious service worker do?

Impact depends on scope, controlled clients, request types, response contents, and permissions granted to the worker.

### 3.1 Serving altered content

A worker can serve cached responses instead of going to the network or modify responses before returning them. Consequences can include:

- Phishing or fake login forms rendered under the legitimate origin.
- Application JavaScript swapped for malicious versions.
- Notifications or transaction details altered.
- Stale or inaccurate data displayed to users.
- Fabricated responses returned to mask unauthorized activity.

Because content is served under the same origin, browsers treat it as part of the legitimate application. This makes malicious workers dangerous even when HTTPS certificates are valid.

### 3.2 Observing requests and responses

Fetch handlers receive events for requests made by controlled clients. Workers can inspect request metadata and, depending on response type, process response payloads before handing them back to the client.

Actual visibility depends on request mode, credentials, CORS, response type, and browser policy. Never assume a worker can read every cross-origin response or bypass CORS.

### 3.3 Impact on sessions and tokens

Workers cannot directly read `HttpOnly` cookies, but they can affect authenticated requests originating from controlled pages—for instance, altering served forms or scripts to trigger unwanted actions.

If access tokens reside in Web Storage or JavaScript variables, malicious scripts delivered by the worker can read those tokens in the page context. Always evaluate XSS and token storage alongside worker investigations.

### 3.4 Persistence via cache

Cache Storage persists independently of closed tabs. A worker can store tampered shells or assets to serve on future visits, even after the server deploys clean files.

Unregistering a worker does not guarantee all caches, IndexedDB, or stored data are wiped. Inventory and clean related storage areas explicitly.

### 3.5 Push notifications and background sync

If the app uses push subscriptions or background sync, the worker receives those events. A malicious worker can display spoofed notifications or run unexpected background tasks.

Audit push subscriptions, endpoints, sync queue items, and notification permissions. Revoke subscriptions server-side and in the browser when needed; removing the worker does not remove backend subscription records.

## 4. Vectors for installing a malicious worker

A service worker script must be same-origin with the registering page, yet an attacker can compromise content delivery for that origin through multiple vectors.

### 4.1 Same-origin XSS

If an attacker executes JavaScript on a same-origin page, the script can call `navigator.serviceWorker.register()` pointing to a same-origin script file the attacker can make the server serve.

Critically, the attacker must make the browser load a valid same-origin worker script. XSS alone does not grant server write access, though it can exploit upload endpoints, existing script files, misconfigurations, or leaked deploy credentials.

### 4.2 Compromised CI/CD pipeline or deploy account

Attackers with write access to static assets or pipelines can overwrite `/app/sw.js`, inject code into bundles, or alter `Service-Worker-Allowed` headers.

Indicators to check:

- Unapproved commits or releases.
- Artifact hashes differing from signed builds.
- Anomalous logins to deploy accounts.
- Modified CI/CD workflows or secrets.
- Unscheduled uploads to object storage or CDNs.
- Worker file modified without matching source changes.

### 4.3 Misconfigured CDN, static hosting, or object storage

If worker files are served from storage buckets or CDNs, unauthorized write access lets attackers swap worker contents. Check ACLs, upload tokens, deployment roles, cache purges, and object version history.

HTTPS protects transport to a trusted endpoint; it does not guarantee the file served by that endpoint matches the intended artifact.

### 4.4 Compromised dependency or build plugin

A compromised dependency, build plugin, or `postinstall` script can inject code into bundles or worker scripts. Inspect lockfiles, dependency diffs, provenance, build logs, and build outputs.

If the worker is generated from source or templates during build, inspect both source and output artifacts. Clean source code does not guarantee a clean artifact if the build environment was compromised.

### 4.5 Overly broad scope

A worker registered at scope `/` controls far more pages than one scoped to `/app/`. `Service-Worker-Allowed` can expand the maximum allowed scope a script can request.

If a minor app shares an origin and registers a broad-scope worker, compromise can spill over into other apps on that origin. Limit scopes strictly to the minimum needed and avoid sharing origins across apps with different trust levels.

### 4.6 Browser extensions or endpoint software

Extensions can inject scripts into pages or alter browser behavior. Some symptoms resemble a malicious worker without any unexpected registration.

Test in a clean browser profile, check allowed extension lists, and inspect other devices. If an issue appears on a single endpoint only, do not immediately conclude server or worker compromise.

## 5. Building an incident timeline

This case study uses a simulated timeline:

| Time | Event | Significance |
|---|---|---|
| 09:00 | Approved frontend release | Baseline clean artifact |
| 09:18 | `/app/sw.js` changed on CDN | Compare against release |
| 09:22 | Browsers begin fetching new worker | Registration/update activity |
| 09:24 | Worker transitions to active | New clients become controlled |
| 09:40 | Users report abnormal UI | Impact indicator |
| 10:05 | Operations discovers unfamiliar caches | Expands investigation scope |
| 10:12 | Incident declared | Containment begins |
| 10:20 | Anomalous CDN/static write permissions locked | Stops redistribution |
| 10:28 | Clean worker published at script URL | Enables browser updates |
| 10:45 | Potentially exposed sessions/tokens revoked | Reduces account takeover risk |
| 11:10 | Test client confirms clean worker | Recovery verification |
| Afterwards | Monitor clients still on old worker | Tracks remaining exposure |

Timestamps above are for exercise purposes. Real incidents require log-sourced timestamps noting timezones, clock skew, and source reliability.

### 5.1 Investigation questions

- When was the worker first modified?
- Which server, CDN, or bucket served the worker file?
- What scope does the registration hold?
- How many browser clients are controlled?
- Did the worker invoke `skipWaiting()` or `clients.claim()`?
- Which caches were created or modified?
- Which requests/APIs could have been observed or altered?
- Were tokens, sessions, or sensitive data present in affected flows?
- Did the worker handle push or background sync events?
- Were other apps sharing the same origin affected?

## 6. Detecting suspicious workers in the browser

Before unregistering or clearing caches, gather enough evidence to identify the worker and scope. Where possible, use a dedicated investigation profile or profile copy to preserve evidence.

### 6.1 Checking the controlling worker

In DevTools Console:

~~~javascript
const controller = navigator.serviceWorker.controller;

({
  controlled: Boolean(controller),
  scriptURL: controller?.scriptURL ?? null
});
~~~

Compare the script URL against architecture docs and approved releases. An unfamiliar script URL is a strong signal, though a familiar URL does not prove the script contents are clean.

### 6.2 Listing registrations

~~~javascript
const registrations = await navigator.serviceWorker.getRegistrations();

registrations.map((registration) => ({
  scope: registration.scope,
  active: registration.active?.scriptURL ?? null,
  activeState: registration.active?.state ?? null,
  waiting: registration.waiting?.scriptURL ?? null,
  installing: registration.installing?.scriptURL ?? null
}));
~~~

This lists registrations for the current origin only. Do not infer registrations on other origins; each origin maintains isolated storage and registrations.

### 6.3 Inspecting in DevTools

In Chrome/Chromium DevTools, open the Application panel and check Service Workers:

- Registration scope.
- Script URL.
- Worker lifecycle states.
- Controlled clients.
- Worker console.
- Update or unregister buttons in test environments.

In Cache Storage, inspect cache names and entries. Record URLs, timestamps, response headers, and sample payloads per evidence procedures. Never open or share raw token-containing files without redaction.

Unfamiliar cache names are a helpful clue, though apps can create dynamic caches. Compare against expected cache names from release manifests.

### 6.4 Inspecting Network

Filter requests for the worker script and worker-served resources:

- Requests to the script URL.
- Response headers, `ETag`, `Last-Modified`, and `Cache-Control`.
- Initiator and "from ServiceWorker" markers.
- Requests served from cache.
- Unexpected outbound requests from clients.
- Responses with hashes or content differing from the release.

"From ServiceWorker" merely indicates the worker handled the request; it does not by itself prove the worker is malicious.

### 6.5 Distinguishing stale workers from malicious workers

An older legitimate worker can stay active due to normal lifecycle rules. Compare:

- Script URL and scope.
- Script content hash.
- Cache versions.
- Release IDs in assets.
- `install`/`activate`/`fetch` logic.
- Diffs against approved artifacts.
- When browsers check for worker updates.

If script content matches an old approved artifact while caches hold stale assets, the issue is likely caching/versioning rather than compromise.

## 7. Preserving evidence

Never begin by unregistering or clearing storage on the sole profile containing evidence. Those actions can destroy critical investigative data.

### 7.1 Evidence to collect

- Origin and open page URL.
- Script URL and scope.
- `installing`, `waiting`, and `active` states.
- Script hash and script copy retrieved from browser/server.
- Registration metadata.
- Cache list and suspicious entries.
- Page and worker console logs.
- Network logs for script fetches and affected requests.
- Worker script response headers.
- Approved release ID, commit, and artifact hash.
- CDN, object storage, and CI/CD logs.
- Deploy account audit logs.
- Push subscription and background sync data if applicable.

### 7.2 Protecting sensitive data

HARs, console logs, and cache entries may contain cookies, `Authorization` headers, token-bearing URLs, or personal data.

- Store originals in an access-restricted evidence store.
- Create redacted copies for analysis.
- Never attach raw tokens to tickets or chats.
- Record who collected evidence, when, and with which tools.
- Retain artifact hashes for integrity verification.
- Apply retention policies per incident procedures.

### 7.3 Do not rely solely on DevTools screenshots

Screenshots help illustrate symptoms but cannot prove exact script contents, registration scope, or modification timestamps. Preserve verifiable metadata and artifacts.

## 8. Assessing blast radius

Scope goes beyond counting registrations. Identify affected clients, routes, data, and credentials.

### 8.1 Scope and clients

A registration with scope `/app/` controls matching documents under `/app/`. A `/` scope can affect many more routes on the same origin.

Check:

- Routes falling within scope.
- Other applications sharing the origin.
- Subpaths reverse-proxied to separate services.
- Open clients currently controlled.
- Affected browser profiles, devices, and browser versions.

Do not count every visitor who loaded the site as compromised. Determine which pages were actually controlled by the worker and during which timeframe.

### 8.2 Requests and data

Review request types the worker can receive from clients:

- Navigation requests.
- Scripts, stylesheets, images, and fonts.
- Same-origin API requests.
- App-initiated calls to external services.
- Cached responses.
- Requests queued offline or on reconnect.

Identify what data may appear in URLs, headers, bodies, or responses. Never assume workers can read all cross-origin responses; check request mode, CORS, opaque responses, and browser policies.

### 8.3 Credentials and sessions

Evaluate whether these flows were exposed:

- Session cookies and authenticated requests.
- Access tokens in memory or Web Storage.
- Refresh tokens.
- OAuth callbacks and authorization codes.
- CSRF tokens.
- Frontend-embedded API keys or credentials.
- Tokens passed via `postMessage`.
- Password change or MFA change forms.

If token exposure is plausible, revoke credentials according to credential type and audit activity occurring after the malicious worker could have taken control.

### 8.4 Locally stored data

Inspect Cache Storage, IndexedDB, and related local storage. Service workers can create or modify caches, and cached data can outlive worker unregistration.

Do not wipe all origin storage immediately before checking whether users rely on offline data or unsaved drafts. Weigh risk against data preservation.

## 9. Containment: stopping ongoing distribution of malicious code

Containment must address both the distribution source and browser state. Fixing only the server leaves existing controlled clients running malicious workers; unregistering on one device while the server still serves the malicious script allows re-registration.

### 9.1 Lock down distribution sources

- Temporarily lock write permissions on suspect static hosting or buckets.
- Revoke implicated CI/CD credentials or deploy tokens.
- Pause compromised release workflows.
- Restore the worker file from a verified artifact.
- Purge CDN caches once the origin is confirmed clean.
- Check all replicas, regions, and mirrors.
- Preserve the suspect worker file as evidence in a secure store.

Never purge the CDN before confirming the origin is clean; otherwise the CDN may re-fetch and cache the malicious version.

### 9.2 Publish a clean worker at the same script URL

If the malicious worker was registered at `/app/sw.js`, one recovery approach is deploying a clean script at that exact URL once distribution is secured.

Browsers check for service worker updates via dedicated rules. Upon detecting a modified script, the browser installs the new worker and transitions it per lifecycle rules. Confirm browsers actually fetch the clean file and activate it.

Verify:

- New contents match the verified artifact.
- CDN no longer serves the old script.
- Script response headers permit proper browser revalidation.
- The clean worker does not recreate malicious caches.
- Worker imports and dependencies are also clean.

### 9.3 Unregistering in the browser

In affected browser profiles, locate the specific registration and unregister it:

~~~javascript
const expectedScope = new URL("/app/", location.origin).href;
const registrations = await navigator.serviceWorker.getRegistrations();

const target = registrations.find(
  (registration) => registration.scope === expectedScope
);

if (target) {
  const removed = await target.unregister();
  console.log({ scope: target.scope, removed });
}
~~~

This operates on the current origin. Target only the identified scope; do not delete registrations belonging to unrelated same-origin apps without assessing impact.

Unregistering does not immediately strip control from already open tabs. Existing clients can remain controlled until closed or navigated; verify and instruct users to reload or restart tabs per recovery procedures.

### 9.4 Navigating and reloading clients

Once the clean worker is deployed or the registration is removed:

- Close open app tabs per operational guidance.
- Reopen the page from network after verifying server and CDN state.
- Check `navigator.serviceWorker.controller`.
- Verify registrations and active script URLs.
- Confirm page contents and requests are no longer handled by the old worker.
- Track clients that have not yet updated.

Never ask users to reload before the script source is clean; premature reloads can keep browsers downloading malicious content.

### 9.5 Clear-Site-Data and origin data

The `Clear-Site-Data` response header can instruct supporting browsers to clear origin-scoped data, including storage or caches per supported directives.

Example:

~~~http
Clear-Site-Data: "storage"
~~~

This is a broad action: it can wipe offline data, login state, and local app data. Support and behavior must be tested on target browsers. Never use this header as the sole measure, and deploy it only after weighing user impact and preserving evidence.

### 9.6 Revoking credentials

If the worker could have observed or tampered with authentication flows:

- Revoke affected sessions.
- Revoke refresh tokens and token families.
- Revoke access tokens if supported by the issuer.
- Rotate exposed frontend API keys or secrets.
- Require users to sign in again.
- Audit account activity after the potential compromise time.
- Check whether MFA, email, or recovery settings were modified.

Unregistering a service worker does not revoke exfiltrated tokens.

## 10. Cleaning Cache Storage and related data

Cache Storage is managed per origin and may be shared across parts of an application. Do not blindly delete all caches based on unfamiliar names; identify caches created by the compromised worker and check which same-origin apps depend on them.

### 10.1 Listing caches

~~~javascript
const cacheNames = await caches.keys();
console.log(cacheNames);
~~~

Record the list before deleting. Compare against approved cache names/versions from releases.

### 10.2 Inspecting entries

~~~javascript
for (const cacheName of await caches.keys()) {
  const cache = await caches.open(cacheName);
  const requests = await cache.keys();

  console.log({
    cacheName,
    urls: requests.map((request) => request.url)
  });
}
~~~

Cached URLs may include query parameters or sensitive data. Redact before sharing outputs.

### 10.3 Deleting identified caches

~~~javascript
const suspiciousCacheNames = [
  "portal-shell-compromised",
  "portal-runtime-compromised"
];

for (const cacheName of suspiciousCacheNames) {
  await caches.delete(cacheName);
}
~~~

Delete only cache names confirmed during the incident. The Cache API does not enforce exclusive ownership per registration; deleting the wrong cache can break offline mode for another same-origin app.

### 10.4 IndexedDB and other storage

Inspect IndexedDB, `localStorage`, `sessionStorage`, and offline data. Service workers can coordinate with page scripts to persist data in these stores.

Identify schemas and owners before deleting. If user data must be wiped, communicate impact and preserve essential data per policy.

### 10.5 Push subscriptions and background sync

Check push subscriptions on affected registrations. If invalid or at risk of abuse:

- Unsubscribe in the browser via the appropriate API.
- Remove or mark subscriptions invalid on the backend.
- Revoke related endpoints/keys if needed.
- Audit previously dispatched notifications.
- Inspect pending background sync tasks.

Do not assume unregistering automatically deletes state on push services or backends.

## 11. Recovering the worker and application

Recovery must start from a clean, verified artifact before returning browsers to normal state.

### 11.1 Artifact verification

- Compare the worker script against reviewed source code.
- Verify commit and build provenance.
- Compute artifact hashes.
- Audit dependencies and imports.
- Check scope headers.
- Verify the worker file distributed across all CDN regions.
- Check cache names and versions.
- Confirm no secrets are embedded in scripts or bundles.

### 11.2 Safe caching strategy

Use versioned cache names and clean up old caches cleanly during lifecycle events. For example:

~~~javascript
const CACHE_NAME = "portal-shell-v13";

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      cache.addAll([
        "/app/",
        "/app/assets/main.abc123.js",
        "/app/assets/main.def456.css"
      ])
    )
  );
});
~~~

During `activate`, delete only caches belonging to the app's namespace and prior versions:

~~~javascript
const CURRENT_CACHE = "portal-shell-v13";
const OWNED_CACHE_PREFIX = "portal-";

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((names) =>
      Promise.all(
        names
          .filter((name) =>
            name.startsWith(OWNED_CACHE_PREFIX) &&
            name !== CURRENT_CACHE
          )
          .map((name) => caches.delete(name))
      )
    )
  );
});
~~~

This example assumes the app owns all caches prefixed with `portal-`. In production systems, use a unique agreed-upon namespace prefix so caches of other apps are never deleted.

### 11.3 Avoid caching sensitive responses

Avoid caching responses containing:

- Sessions or tokens.
- Personal account data.
- Privileged API results.
- User- or tenant-specific content.
- Responses containing CSRF tokens with incompatible lifetimes.

If offline data is required, explicitly define permitted fields, retention limits, encryption where needed, and cleanup on logout or session revocation.

### 11.4 Updating the worker script

Service worker scripts must allow browsers to check for updates properly. Typically use `Cache-Control: no-cache` on the worker script so browsers revalidate; hashed assets can use long-lived immutable caching.

Example:

~~~http
Cache-Control: no-cache
Content-Type: text/javascript; charset=utf-8
~~~

Also inspect `updateViaCache` if the app uses `importScripts`. Never rely on random query strings or a single CDN purge to prove every browser updated.

### 11.5 Verifying scope

Request only the minimum required scope. If the script resides under `/app/`, do not widen scope to `/` without clear architectural justification.

Audit `Service-Worker-Allowed` and response headers on the script. Ensure shared proxy configurations or CDN rules do not inject the header unexpectedly.

## 12. CSP and related controls

CSP can restrict permitted worker script sources via the `worker-src` directive. For example:

~~~http
Content-Security-Policy: default-src 'self'; worker-src 'self'; object-src 'none'; base-uri 'self'
~~~

`worker-src 'self'` restricts worker scripts to the current origin. However, if that origin is compromised and a same-origin worker file is altered, this directive still permits the malicious script. CSP restricts allowed origins; it does not verify artifact integrity against releases.

Additional controls:

- Restrict write permissions on worker scripts.
- Use signed build artifacts or verifiable provenance.
- Require review on every change to worker scripts.
- Protect CI/CD secrets and deploy roles.
- Monitor changes to script URLs, scopes, and headers.
- Restrict third-party scripts and remediate XSS.
- Isolate applications with different trust levels onto separate origins where appropriate.

### 12.1 Trusted Types and XSS

Trusted Types helps govern dangerous DOM sinks in supporting browsers. It does not block all worker registration vectors and does not replace deployment controls.

If XSS was the entry vector for worker installation, fix sources/sinks, output encoding, sanitizers, and CSP. Even after patching XSS, revoke any tokens or sessions potentially accessed.

### 12.2 CORS and Same-Origin Policy

Service workers do not disable SOP or CORS. While a worker handles requests from controlled clients, cross-origin response readability still depends on request mode, CORS, and response type.

Do not use CORS to guard against malicious same-origin workers. Focus on script integrity, registrations, scopes, storage, and release permissions.

## 13. Post-recovery testing

Test on both clean browser profiles and previously affected profiles to verify all states.

### 13.1 Inspecting registrations and controller

~~~javascript
const registrations = await navigator.serviceWorker.getRegistrations();

console.table(
  registrations.map((registration) => ({
    scope: registration.scope,
    activeScript: registration.active?.scriptURL ?? "",
    activeState: registration.active?.state ?? ""
  }))
);

console.log({
  controller: navigator.serviceWorker.controller?.scriptURL ?? null
});
~~~

Outputs must match approved registrations and script URLs. If the app intentionally disables service workers, confirm no registration remains for that scope.

### 13.2 Checking network responses

In the Network panel:

- Confirm the worker script loads from the right origin and URL.
- Compare script contents or hash against the approved artifact.
- Confirm app requests no longer receive stale responses from suspicious workers.
- Verify cache versions.
- Confirm both CDN and origin serve clean content.
- Inspect response headers and scope.

### 13.3 Verifying application behavior

Re-run core workflows:

- Login and logout.
- Loading dashboards and account data.
- Form submissions and API calls.
- Session refresh.
- Offline functionality if supported.
- Push notifications if used.
- Background sync if used.
- Navigating across routes inside the scope.

Confirm no altered responses, unfamiliar outbound requests, or stale data are served.

### 13.4 Checking legacy clients

Browsers left open since before the incident may continue under the old worker. Establish user guidance for reloading/closing tabs, track client update adoption rates, and account for long-offline devices returning online.

Do not test only on freshly installed browsers. Test with profiles that previously registered the old worker and hold stale caches.

## 14. Preventing recurrence

### 14.1 Protect worker scripts as production executable code

Worker scripts control content delivered to clients within scope. Therefore:

- Enforce code owner and pull request reviews.
- Protect branches and release approvals.
- Apply least-privilege deploy permissions.
- Separate static-asset write permissions from general app operations.
- Use immutable or versioned artifacts.
- Verify hashes/provenance prior to release.
- Audit all modifications to worker scripts.

### 14.2 Restrict scope

Choose the smallest scope fulfilling requirements. Never register scope `/` purely for convenience. Review `Service-Worker-Allowed` headers and proxy/CDN rules.

### 14.3 Reduce XSS surface

- Use context-appropriate output encoding.
- Avoid unnecessary DOM sinks.
- Use sanitizers for rich HTML.
- Deploy CSP with nonces/hashes.
- Use Trusted Types where appropriate.
- Audit third-party scripts and dependencies.
- Never allow user-uploaded script files to be served same-origin.

### 14.4 Protect uploads and static hosting

Never allow user-uploaded content to be served as same-origin JavaScript. Host untrusted content on an isolated domain with separate cookies and policies.

Restrict bucket/CDN write access, use origin access controls, and enable audit logging. Separate deployment credentials per environment and service.

### 14.5 Namespace and version caches

Use unique prefixed cache names, clear versioning, and cleanup logic deleting only app-owned namespaces. Never cache tokens or personal responses without an explicit security design.

### 14.6 Monitor registrations and artifacts

Monitor:

- Worker script hash changes.
- Scope and `Service-Worker-Allowed` header changes.
- New registrations on key routes via appropriate telemetry.
- Cache names outside expected namespaces.
- Worker script requests outside release windows.
- Deploy and bucket permission changes.
- Worker update failure rates or clients stuck on old versions.

Browser telemetry itself is untrusted; correlate it against server logs and release pipelines.

## 15. Distinguishing malicious service workers from other causes

| Symptom | Distinguishing indicator | How to verify |
|---|---|---|
| Malicious service worker | Registration/script or worker content differs from artifact; responses altered by worker | Check Application panel, script hash, scope, and Cache Storage |
| Stale CDN cache | Stale responses yet registration/worker is valid or absent | Check CDN age, ETag, origin response, and purge status |
| Browser extension | Occurs only in profiles with extensions; registration unchanged | Test in clean profile; check extension policy |
| XSS | Unfamiliar script runs in page context; may register worker if same-origin script path exists | Inspect DOM, CSP reports, source/sink, and script initiator |
| Build/dependency compromise | Output artifact differs from reviewed source or dependency is suspicious | Compare lockfiles, build logs, provenance, and artifact hashes |
| Legitimate stale worker | Script hash matches old release; old cache version; no unauthorized edits | Check lifecycle and update policy |

Multiple causes may occur together. For example, XSS may be the initial entry point while a malicious service worker maintains persistence across reloads.

## 16. Common remediation mistakes

### 16.1 Unregistering without fixing the distribution source

If the server still serves the malicious worker, browsers can re-register it. Lock down distribution and deploy clean code before or alongside client cleanup.

### 16.2 Clearing Cache Storage only

The worker may remain active and repopulate caches. Address registrations, scripts, and distribution sources together.

### 16.3 Purging CDN only

Browsers already hold active workers and local caches. CDN purges do not revoke local registrations or clear profile caches.

### 16.4 Updating the server only

Malicious workers can continue controlling older clients. Verify browser updates, unregistrations, and controller status.

### 16.5 Wiping all origin storage blindly

Blindly clearing everything can destroy offline data, drafts, or unrelated app state. Preserve evidence and identify cache namespaces prior to deletion.

### 16.6 Assuming workers can read HttpOnly cookies

Workers cannot read `HttpOnly` cookies via `document.cookie`. The risk lies in authenticated requests made by controlled clients and app data the worker processes.

### 16.7 Assuming workers bypass CORS

Service workers do not disable CORS. Assess request mode, credentials, and response type before concluding cross-origin data was read.

### 16.8 Ignoring scope and headers

A worker with an unexpectedly broad scope impacts more routes. Inspect `Service-Worker-Allowed` and actual registration scopes.

### 16.9 Overlooking waiting workers

A malicious worker may sit in the `waiting` state rather than `active`. Inspecting only the active controller can miss pending scripts.

### 16.10 Neglecting credentials

Removing a worker does not revoke exfiltrated tokens. Revoke exposed sessions and tokens, then confirm old credentials are rejected.

## 17. Malicious service worker response checklist

### Detection and preservation

- [ ] Recorded origin, route, timestamp, and browser profile.
- [ ] Collected script URL and registration scope.
- [ ] Recorded `installing`, `waiting`, and `active` states.
- [ ] Recorded the worker currently controlling documents.
- [ ] Preserved script contents, hashes, response headers, and release artifacts.
- [ ] Recorded Cache Storage names and relevant entries.
- [ ] Collected Network/Console evidence with sensitive data protected.
- [ ] Inspected CDN, storage, and CI/CD logs.
- [ ] Avoided unregistering or clearing storage before preserving necessary evidence.

### Containment

- [ ] Locked write permissions and suspected compromised pipelines.
- [ ] Verified origin hosting is clean.
- [ ] Restored worker script at the registered URL.
- [ ] Purged CDN after confirming clean origin.
- [ ] Identified affected clients and scopes.
- [ ] Updated or unregistered targeted registrations.
- [ ] Issued reload/tab-restart guidance for legacy clients.
- [ ] Revoked potentially exposed tokens and sessions.
- [ ] Audited push subscriptions and background sync.

### Recovery

- [ ] Verified clean worker artifact and hash.
- [ ] Verified all CDN regions serve the right script.
- [ ] Verified registrations and controllers in browsers.
- [ ] Deleted suspicious caches by verified namespace.
- [ ] Audited IndexedDB and related storage.
- [ ] Tested login, API, offline, and push workflows.
- [ ] Confirmed legacy tokens are rejected.
- [ ] Monitored legacy clients yet to update.

### Prevention

- [ ] Enforced least-privilege scope.
- [ ] Reviewed `Service-Worker-Allowed` headers.
- [ ] Hardened CI/CD, buckets, and static hosting.
- [ ] Enforced artifact provenance/hash checks.
- [ ] Enforced clear cache namespaces and versioning.
- [ ] Prohibited caching tokens or sensitive responses.
- [ ] Reduced XSS and third-party script exposure.
- [ ] Deployed appropriate CSP including `worker-src`.
- [ ] Monitored worker script changes and deploy permissions.
- [ ] Regularly drilled unregistration, update, and revocation procedures.

## 18. Hands-on exercises

Perform in a local lab using two simulated worker versions; never deploy malicious workers to public websites.

### Exercise 1: Observe registration

Build a lab app registering a worker with scope `/app/`. Use DevTools and `getRegistrations()` to record script URL, scope, active state, and controller.

### Exercise 2: Inspect lifecycle

Publish a new worker version and observe `installing`, `waiting`, `activating`, and `activated`. Compare behavior with and without `skipWaiting()`/`clients.claim()`.

### Exercise 3: Test scope

Register a worker with scope `/app/`, then navigate to `/admin/`. Confirm documents outside scope are uncontrolled by that worker. Test `Service-Worker-Allowed` in the lab.

### Exercise 4: Inspect Cache Storage

Create a versioned cache, store a lab asset, and list entries. Publish a new version and confirm `activate` cleanup deletes only the app's cache namespace.

### Exercise 5: Drill artifact mismatch

Modify the lab worker content, record its hash, and compare against the baseline artifact. Observe the browser detecting an update. Do not write code to collect credentials or exfiltrate data.

### Exercise 6: Containment drill

In a test profile, record registrations and caches first. Publish a clean worker at the same script URL, verify update, then unregister the lab registration if the drill calls for it. Reload clients and inspect controller.

### Exercise 7: Sensitive data check

Place dummy data in a lab API response. Verify the app does not cache responses holding tokens or personal data. Confirm logs exclude cookies and `Authorization` headers.

### Exercise 8: Test Clear-Site-Data

In the lab origin, send `Clear-Site-Data: "storage"` and observe registration/storage effects in the target browser. Document cleared data and offline-state impact.

### Exercise 9: Test CSP worker-src

Attempt registering workers from allowlisted and non-allowlisted sources in the lab. Confirm CSP reports or blocks disallowed sources. Then test a same-origin worker with modified contents to understand the limits of source allowlisting.

### Exercise 10: Incident drill

Use a test worker whose script hash mismatches the artifact. Build a timeline, preserve evidence, lock distribution, deploy a clean worker, revoke dummy tokens, and complete the checklist.

## 19. Self-check questions

**1. Which pages does a service worker control?**

Document URLs matching the registration's scope that are controlled by that worker in the browser.

**2. Can a worker read the DOM directly?**

No. Workers execute in a separate global context. They can communicate with clients and intercept fetch events, but lack DOM APIs like `document`.

**3. Why is unregistering insufficient?**

The server may still serve the malicious script causing re-registration; open tabs may stay controlled; and exposed caches and credentials still persist.

**4. Is Cache Storage automatically wiped upon unregistration?**

Do not assume so. Cache Storage is origin-scoped and requires inspecting and deleting app entries by namespace.

**5. Does HttpOnly completely protect against malicious workers?**

No. Workers cannot read cookies via JavaScript, yet can manipulate requests sent from authenticated clients and responses processed by the app.

**6. Can a worker bypass CORS?**

No. SOP and CORS still apply. Response readability depends on request mode, CORS, and response type.

**7. What is Service-Worker-Allowed used for?**

This header permits registrations to request a scope broader than the script's default directory. Restrict it per architecture.

**8. What do skipWaiting and clients.claim do?**

`skipWaiting` tells a new worker to skip the waiting phase; `clients.claim` requests an active worker to take control of eligible open clients. They shift worker transition timing.

**9. Why preserve evidence before clearing storage?**

Unregistering and deleting caches can destroy scripts, cache entries, and state needed to establish root cause and blast radius.

**10. When can recovery be declared complete?**

When distribution sources are clean, browsers run the exact approved worker artifact (or hold no unexpected registrations), caches are cleaned, exposed credentials are revoked, and application workflows have been tested.

## Key takeaways

Service workers mediate requests and content for pages within scope, meaning a tampered worker can sustain impact even after servers are patched. Investigations must start by identifying origin, scope, script URL, lifecycle state, controlled clients, and caches—preserving evidence before unregistering or wiping storage. Containment requires locking distribution sources, deploying clean scripts, addressing browser registrations and caches, and revoking potentially exposed sessions and tokens. Unregistering, purging CDNs, or clearing caches individually does not prove the incident is over. Recovery is achieved only once artifacts, browser clients, credentials, and application workflows are all verified.

## References

- [MDN: Service Worker API](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API)
- [MDN: ServiceWorkerContainer.register()](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/register)
- [MDN: ServiceWorkerRegistration](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerRegistration)
- [MDN: ServiceWorkerGlobalScope](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerGlobalScope)
- [MDN: Cache](https://developer.mozilla.org/en-US/docs/Web/API/Cache)
- [MDN: CacheStorage](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage)
- [MDN: Clear-Site-Data header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data)
- [MDN: Content-Security-Policy worker-src directive](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/worker-src)
- [web.dev: Service worker lifecycle](https://web.dev/articles/service-worker-lifecycle)
- [OWASP: HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html)
