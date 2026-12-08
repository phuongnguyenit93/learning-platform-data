# What is a service worker?

> **Chapter:** Service worker  
> **Objective:** Understand that a service worker is an event-driven worker operating independently of the page's lifecycle and capable of intercepting requests from controlled clients. Learn how registration, scope, the install/activate lifecycle, fetch handling, offline support, updates, and basic security boundaries work.

## 1. What is a service worker?

A **service worker** is a JavaScript script that the browser runs in a separate worker context, isolated from the main thread and the web page's document. It is registered for an origin and a URL range (scope), and can then receive events from the browser such as install, activate, fetch, push, or certain other background events.

Service workers are commonly used to:

- Serve stored pages or resources when the network is unavailable.
- Control how requests are sent to the network or retrieved from Cache Storage.
- Update web applications by version.
- Receive push events and display notifications when supported by the platform.
- Perform certain short event-driven background tasks such as Background Sync on supporting browsers.

A service worker is not an always-running server. The browser can terminate the worker when there is no work left to process and restart it when a matching event occurs. Therefore, a service worker must be designed around an **event-driven** model: each event starts an execution, completes the necessary work, and ends.

Nor does a service worker automatically make a website work offline. The application must actively cache resources and define how to respond when a request cannot reach the network.

## 2. Where does a service worker sit in the web architecture?

Typically, a page registers a service worker via `navigator.serviceWorker.register()`. The browser fetches the script, creates a registration, and manages the worker's lifecycle.

```mermaid
flowchart TD
  U["User opens HTTPS page"] --> P["Document / Main thread"]
  P -->|"register('/sw.js')"| R["ServiceWorkerRegistration"]
  R --> W["Service worker script"]
  P -->|"request from controlled client"| F["fetch event"]
  F --> C["Cache Storage"]
  F --> N["Network"]
  C --> O["Response"]
  N --> O
  O --> P
  B["Browser lifecycle manager"] --> W
  B -->|"install / activate / push"| W
```

A service worker can decide to return a response from the cache, fetch a response from the network, or construct an appropriate response. This capability only applies within the scope and to the clients the browser is controlling; it does not turn the worker into an arbitrary proxy for every application on the device.

## 3. How does a service worker differ from a Web Worker?

Both service workers and dedicated/shared workers run JavaScript off the main thread, but their purpose and lifecycle differ:

| Characteristic | Service worker | Dedicated Web Worker |
| --- | --- | --- |
| Relationship to document | Registered per origin and scope; can serve multiple matching tabs/clients | Typically tied to the document that created the worker |
| Lifecycle | Event-driven; the browser can terminate and restart it | Usually persists while the worker/document remains active |
| Common purposes | Network interception, offline, push, background events | Background computation, data processing |
| DOM access | No | No |
| Communication | Messaging with clients, events from the browser | Messaging with the document/other workers |
| Can intercept client fetches | Yes, for controlled clients and in-scope requests | Cannot control document requests the way a service worker does |

A service worker has no `window`, `document`, or DOM. Its global scope is `ServiceWorkerGlobalScope`; use `self` to access APIs and events inside the worker.

The worker also cannot use the document's `localStorage`. When you need to persist state across multiple worker startups, choose IndexedDB or Cache Storage depending on the data type; do not treat JavaScript variables inside the worker as persistent storage.

## 4. Requirements to register a service worker

A service worker requires a **secure context**. In deployment environments, both the page and the script typically must be served over HTTPS. Browsers make an exception for development addresses such as `localhost` under secure context rules.

Key requirements:

- The page runs in a secure context.
- The browser supports the Service Worker API.
- The service worker script is loaded from the same origin as the registering page.
- The requested scope is within the range the script is permitted to control.
- The server returns valid JavaScript and does not redirect the script to an ineligible origin.

A service worker cannot be registered from a plain HTTP page on a public network. Nor can it use an arbitrary script file from a cross-origin CDN as the page's service worker.

Checking for support:

```js
if ("serviceWorker" in navigator && window.isSecureContext) {
  console.log("Can attempt to register a service worker.");
} else {
  console.log("The current browser or context does not meet the requirements.");
}
```

Registering a service worker does not mean the user has granted camera, location, or notification permissions. Notifications/Push have their own permission flow.

## 5. Origin and scope determine the control boundary

A service worker is bound to the script's origin and a **scope**. The scope is the URL range that the registration can control.

Example:

- Page: `https://app.example.com/shop/products`
- Script: `https://app.example.com/sw.js`
- Scope: `/`

A worker with scope `/` can control page clients under paths of that origin, including `/shop/`, if they are properly registered/controlled.

If the script is located at `/shop/sw.js`, the default scope is typically `/shop/`. Pages outside `/shop/` do not fall within that default range.

### Scope does not cross origins

A service worker cannot control pages on a different origin. For example, a worker on `https://app.example.com` cannot control `https://payments.example.net`, even if both pages belong to the same product.

Origin remains the security boundary. Scope only narrows the path range within an origin.

### Service-Worker-Allowed

By default, the scope cannot be expanded beyond the directory containing the script. The server can allow a broader maximum scope by returning the `Service-Worker-Allowed` response header on the worker script.

For example, the script is at `/assets/sw.js`, but the response allows a maximum scope at the root:

```http
Service-Worker-Allowed: /
```

The page can then register with scope `/` if other conditions are met. Only widen the scope when truly necessary; the broader the worker's control, the greater the impact of a bug or compromised script.

## 6. Registering a service worker from a page

Example of a page registering a worker at the root:

```js
if ("serviceWorker" in navigator && window.isSecureContext) {
  window.addEventListener("load", async () => {
    try {
      const registration = await navigator.serviceWorker.register(
        "/sw.js",
        { scope: "/" },
      );

      console.log("Service worker scope:", registration.scope);
    } catch (error) {
      console.error("Could not register service worker:", error);
    }
  });
}
```

Key points to understand:

- `register()` returns a Promise resolving to a `ServiceWorkerRegistration`.
- The script URL and the registering page must be same-origin.
- `scope` can be specified; if omitted, the browser uses the default scope based on the script's directory.
- Registration errors should be caught and logged so the application can continue operating without a service worker.
- The browser can update the registered script according to its update mechanism.

Registration is usually called after the page has loaded to avoid competing with critical resources during the initial render. There is no need to call `register()` again on every user action.

## 7. Service worker lifecycle

A service worker has the following main states:

| State | Meaning |
| --- | --- |
| `installing` | The new worker is running the installation process |
| `installed` | Installed; may be waiting for the old worker to yield control |
| `activating` | Running the activation process |
| `activated` | Active and able to handle events for matching clients |
| `redundant` | The worker is no longer in use, e.g., installation failed or it was replaced |

Overview of the lifecycle:

```mermaid
stateDiagram-v2
  [*] --> installing
  installing --> installed: install complete
  installing --> redundant: install failed
  installed --> activating: no old clients left / skipWaiting
  activating --> activated: activate complete
  activating --> redundant: error
  activated --> redundant: worker replaced
```

The browser manages these states. The page should not assume the worker is always running or immediately active right after calling `register()`.

## 8. The install event: preparing initial resources

The `install` event typically runs when a new worker is installed or the script version changes. Applications commonly use this event to cache resources needed for the app shell or an offline page.

```js
const CACHE_NAME = "shop-shell-v1";
const APP_SHELL = [
  "/offline.html",
  "/assets/app.css",
  "/assets/app.js",
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(APP_SHELL);
  })());
});
```

`event.waitUntil()` tells the browser that this asynchronous work belongs to the event's lifecycle and must be waited on before installation finishes. If `cache.addAll()` fails, the Promise rejects and installation may fail; the new worker is not activated as a successful installation.

Only include necessary and verified resources in the app shell. If one URL is wrong or the server returns an error, the entire precache step can fail.

## 9. Waiting and the activate event

If an old worker is active and still controlling clients, the new worker after a successful install may enter the **waiting** state. The browser delays activation to avoid swapping the worker while old tabs are still using the previous version.

The `activate` event is typically used to:

- Clean up caches from older versions.
- Migrate stored data if needed.
- Initialize state for the new version.
- Call `clients.claim()` if you want the active worker to take control of eligible open clients.

Example:

```js
const CURRENT_CACHES = new Set([
  "shop-shell-v2",
  "shop-pages-v2",
]);

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const names = await caches.keys();

    await Promise.all(
      names
        .filter((name) =>
          name.startsWith("shop-") && !CURRENT_CACHES.has(name)
        )
        .map((name) => caches.delete(name)),
    );

    await self.clients.claim();
  })());
});
```

Only delete caches belonging to the application's namespace. Do not delete every cache on the origin because another application or module on the same origin might be using them.

## 10. skipWaiting and clients.claim

These two APIs are often mentioned when trying to roll out a new worker faster:

- `self.skipWaiting()` asks a waiting worker to skip the waiting period and proceed to activation.
- `self.clients.claim()` allows an active worker to take control of eligible clients within its scope without waiting for them to reload.

They do not have the same effect:

| API | Timing | Effect |
| --- | --- | --- |
| `skipWaiting()` | Typically called during install or from a waiting worker | Prompts the new worker to transition to activate |
| `clients.claim()` | Typically called during activate | Takes control of existing eligible clients |

Do not call `skipWaiting()` out of habit if the application has multiple tabs running an older version. The new worker might control a page running old code, creating an incompatible state between client and worker. Design versioning and test updates before forcing activation.

## 11. The fetch event: service worker interception of client requests

When a page controlled by a service worker issues a request within its handling scope, the browser can dispatch a `fetch` event to the worker. The worker can:

- Call `fetch(event.request)` to go to the network.
- Look up a response in Cache Storage.
- Return a stored response.
- Construct its own response, such as an offline page.
- Choose different strategies based on request type.

Minimal example:

```js
self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;

  event.respondWith((async () => {
    try {
      return await fetch(event.request);
    } catch {
      const offlinePage = await caches.match("/offline.html");
      return offlinePage || new Response("You are offline.", {
        status: 503,
        headers: { "Content-Type": "text/plain; charset=utf-8" },
      });
    }
  })());
});
```

In practice, you need to inspect the request URL, method, destination, and cache policy. You should not arbitrarily cache or return an offline page for every API request.

### Only controlled clients have a controller

A page registering a worker for the first time may not yet be controlled by the worker during that initial load. Check:

```js
console.log(navigator.serviceWorker.controller);
```

If the value is `null`, the current page does not yet have a controller. The page may become controlled on the next navigation or after the worker calls `clients.claim()` during activation.

## 12. Fetch example: network-first for navigation, cache-first for assets

A common strategy is:

- Navigation: try the network first to prioritize fresh content; if offline, return the offline page.
- Assets with immutable names/versions: check the cache first; if not present, fetch from the network and store in cache.

```js
const STATIC_CACHE = "shop-static-v1";

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  // This example only handles same-origin GET requests.
  if (request.method !== "GET" || url.origin !== self.location.origin) {
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith((async () => {
      try {
        return await fetch(request);
      } catch {
        const offlinePage = await caches.match("/offline.html");
        return offlinePage || new Response("You are offline.", {
          status: 503,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }
    })());
    return;
  }

  if (url.pathname.startsWith("/assets/")) {
    event.respondWith((async () => {
      const cached = await caches.match(request);
      if (cached) return cached;

      const response = await fetch(request);
      if (response.ok && response.type === "basic") {
        const cache = await caches.open(STATIC_CACHE);
        await cache.put(request, response.clone());
      }
      return response;
    })());
  }
});
```

This example assumes resources under `/assets/` have versioned URLs or are managed so they do not become unexpectedly stale. Cache-first is not appropriate for all data. Account pages, personalized APIs, and frequently changing data require separate strategies.

## 13. Cache Storage and the HTTP cache are different

Service workers typically use Cache Storage via `caches.open()`, `cache.match()`, `cache.put()`, and `cache.addAll()`.

Cache Storage differs from the HTTP cache:

| Cache Storage | HTTP cache |
| --- | --- |
| Managed by application code via the Cache API | Managed by the browser according to HTTP caching semantics |
| The app chooses keys and when to update/delete | Relies on response headers such as Cache-Control, ETag, Last-Modified |
| Suited for app shells, offline, and custom cache strategies | Suited for standard HTTP caching |
| Can persist across page loads until deleted/evicted | Follows freshness and browser cache policy |

Do not assume the Cache API automatically applies all freshness logic like the HTTP cache. The application needs to design explicit versioning, invalidation, and cleanup.

The browser has quotas and may delete stored data when running low on space or according to user policies. Cache Storage is not the sole durable storage for critical data.

## 14. Service workers do not automatically make every page offline

To support offline mode, the application must decide:

1. Which resources need to be precached.
2. Which requests may use the cache.
3. Which requests must always go to the network.
4. What content to display when the network fails.
5. How to update the cache when a new version is released.

Example of precaching an offline page:

```js
self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open("shop-shell-v1");
    await cache.addAll(["/offline.html", "/assets/offline.css"]);
  })());
});
```

Without a fetch handler or appropriate cached resources, a service worker will not automatically generate offline content. Nor can it guarantee every business operation works when connectivity is lost; for example, payments or inventory updates typically require server confirmation.

## 15. Event-driven: the worker can be terminated at any time

A service worker is not designed to keep an infinite background loop running. The browser can terminate the worker after an event finishes to save resources.

Therefore:

- Do not use global variables as long-lived memory across events.
- Do not rely on continuous timers to keep the worker awake.
- Do not assume the worker stays alive when there are no events.
- Use `event.waitUntil()` for asynchronous work tied to an event.
- Use `event.respondWith()` for the response to a fetch event.
- Store state that must persist in IndexedDB or appropriate storage.

Global variable example:

```js
let requestCount = 0;

self.addEventListener("fetch", () => {
  requestCount += 1;
  console.log(requestCount);
});
```

The `requestCount` variable can reset to its initial value after the browser terminates and restarts the worker. Do not use it as an accurate counter or business state.

## 16. Push events and Background Sync

A service worker can receive certain background events when supported by the browser/platform.

### Push

The Push API lets applications receive push messages through a service worker when the page is not open. The flow typically includes:

1. The application explains the purpose and requests Notification permission when appropriate.
2. Subscribing to push via the Push API.
3. Sending the subscription to the server after authentication and storing it per user.
4. The server sends a push message via a push service.
5. The browser wakes the service worker and dispatches `push`.
6. The worker can display a notification.

Example:

```js
self.addEventListener("push", (event) => {
  event.waitUntil((async () => {
    let data = { title: "Update available", body: "Open the app to view." };

    if (event.data) {
      try {
        data = event.data.json();
      } catch {
        // Keep fallback content if the payload is not JSON.
      }
    }

    await self.registration.showNotification(data.title, {
      body: data.body,
    });
  })());
});
```

Push payloads must be treated as untrusted input. Limit the displayed content, do not put sensitive data in notifications, and do not treat a push message as proof of authorization.

### Background Sync

Background Sync allows some applications to defer network work until the browser determines suitable connectivity is available. Support varies across browsers and platforms; do not rely on it for critical tasks that must run at an exact time.

Background Sync is not a general-purpose scheduler and does not guarantee the browser will run the task immediately. For critical transactions, the server must have idempotency, retry handling, and clear transaction states.

## 17. Communication between page and service worker

A page can send a message to its controller:

```js
if (navigator.serviceWorker.controller) {
  navigator.serviceWorker.controller.postMessage({
    type: "CLEAR_TEMP_STATE",
    version: 1,
  });
}
```

The worker receives the message:

```js
self.addEventListener("message", (event) => {
  const data = event.data;
  if (!data || data.type !== "CLEAR_TEMP_STATE" || data.version !== 1) {
    return;
  }

  event.waitUntil((async () => {
    await caches.delete("shop-temp-v1");
  })());
});
```

In real implementations, validate the schema, source client, and authorization of the action. Do not let arbitrary messages delete all caches or modify sensitive state.

The worker can find clients via `clients.matchAll()` and open pages via `clients.openWindow()` under browser-permitted conditions. These APIs serve communication with browsing contexts and do not grant permission to read a client's DOM.

## 18. Service workers and security boundaries

A service worker holds significant power because it can intercept requests from controlled clients within its scope. If the script is compromised, an attacker can:

- Return forged content from the cache.
- Alter page or resource responses.
- Record request metadata within the worker's handling scope.
- Keep serving stale content after the application has fixed a bug on the server.
- Cause errors or disrupt requests.

Protective measures:

- Serve the worker only over HTTPS.
- Place the script at an application-controlled path and restrict the scope to the minimum needed.
- Do not allow users to upload or modify the contents of the worker script.
- Protect the build/deploy pipeline and write permissions on the directory containing the worker.
- Maintain an appropriate CSP, including restricting worker sources according to the application's policy.
- Review caching strategies and perform controlled cleanup of old version caches.
- Do not cache private APIs or personalized responses by default.
- Authenticate and authorize every business operation on the server; the service worker is not an authorization boundary.

A same-origin XSS can produce a longer-lasting impact if an attacker registers a worker within an eligible scope. Therefore, XSS prevention, script control, and scope limitation are essential parts of service worker security.

## 19. Do not cache sensitive data indiscriminately

Cache Storage can retain responses across page loads and can persist after the browser is closed and reopened, until the data is deleted or evicted by the browser. If caching responses containing account information or personal data, evaluate:

- Does the response contain session-specific or user-specific data?
- Does the cache key properly distinguish users/tenants and response variants?
- Upon logout, which cached data needs to be deleted?
- When switching accounts on the same browser profile, could old cached data be displayed?
- Can caching private data be avoided by using network-only?
- Is encryption or minimization of locally stored data needed?

In particular, do not share a cache across multiple users based solely on the URL if the actual response varies by cookie or authorization header. Cache Storage is application-managed; design keys and cleanup according to your threat model.

For sensitive data, consider not storing it in Cache Storage. On logout, you can message the worker to delete explicitly identified application caches, but the server must still revoke the session/token independently.

## 20. Updating service workers and managing versions

When the worker script content changes, the browser can download the new version and run install. If the old worker still controls clients, the new worker may remain in waiting.

Cache version management:

- Name caches with versions such as `shop-static-v3`.
- Only delete old caches belonging to the application's namespace.
- Ensure HTML, worker, and assets remain compatible during the transition period.
- Do not force skipWaiting if old clients are incompatible.
- Test updates when multiple tabs are open.
- Have a rollback plan if the new worker has bugs.

For example, if the new worker deletes old caches while an old page is still running and needs old assets, the application may break. Coordinate worker lifecycle and asset versioning.

## 21. Limitations and what service workers do not do

Service workers are useful but have limits:

- Cannot directly access the page's DOM or `window`.
- Do not run continuously like a daemon.
- Do not guarantee background events execute at an exact time across all browsers.
- Do not automatically make a website work offline without a cache/fallback strategy.
- Do not bypass SOP, CORS, CSP, CORP, or server permissions.
- Do not replace authentication, authorization, or CSRF protection.
- Do not guarantee Cache Storage data persists forever.
- Cannot control documents outside their origin/scope.
- Do not replace server-side processing for critical transactions.

API support and background policies can vary by browser, operating system, and battery-saver modes. Use feature detection and provide fallbacks.

## 22. Testing service workers with DevTools

Practice in a lab application running over HTTPS or localhost.

### Step 1 — Verify registration

Open DevTools → Application → Service Workers. Verify:

- Script URL.
- Scope.
- State: installing/waiting/activated.
- Which worker is controlling the page.

In the Console:

```js
console.log("supported:", "serviceWorker" in navigator);
console.log("controller:", navigator.serviceWorker.controller);
```

### Step 2 — Test the lifecycle

Modify the worker's contents, reload the page, and observe the new worker installing. Open multiple tabs within the same scope to see that the new worker can remain in waiting until old clients release control.

### Step 3 — Test fetch handling

In the Network panel, select page and asset requests. Observe whether requests are served from the ServiceWorker, Cache Storage, or the network. Enable the offline option in DevTools to test the navigation fallback.

### Step 4 — Inspect the cache

Open Application → Cache Storage. Verify the cache name, stored URLs, and response contents. Try changing the cache version and check cleanup.

### Step 5 — Check the controller

After initial registration, check `navigator.serviceWorker.controller`. Reload or use `clients.claim()` in the lab to observe when the page becomes controlled.

### Step 6 — Test updates and unregistering

Use the Update/Unregister controls in DevTools to test the lifecycle. When unregistering in the lab, check related caches separately because unregistering does not automatically delete every Cache Storage entry.

Do not run cache clearing or unregister actions in production without understanding the impact on users.

## 23. Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `register()` is rejected | Not a secure context, browser unsupported, or script URL has wrong origin | Check HTTPS, feature detection, and URL |
| Worker registers successfully but does not control the page | Page is outside scope or not yet claimed/reloaded | Check scope and controller |
| Worker stays in waiting state | Old clients are still controlled by the previous worker | Close/reload clients per update design or handle skipWaiting in a controlled way |
| Install fails | A URL in cache.addAll errors or the install Promise rejects | Check Network and the precache list |
| Page still cannot open offline | Missing appropriate cache/fallback or broken fetch handler | Check Cache Storage and the fetch event |
| Stale assets still appear | Cache-first keeps old responses or cache version was not updated | Version assets/caches and clean up |
| API receives the offline page | Fetch handler intercepts too broadly | Apply fallback only to navigation or selected requests |
| Worker does not receive events while page is open | Client is not controlled or event handler is wrong | Check controller, scope, and worker Console |
| Old data remains after unregister | Unregister does not automatically delete Cache Storage | Delete caches intentionally in a cleanup workflow |
| Worker was modified but does not update immediately | Browser update lifecycle/cache policy | Use an appropriate update check and inspect the script response |

## 24. Service worker design checklist

- Register in a secure context and use a same-origin script.
- Choose the smallest scope sufficient for the application; only widen it with Service-Worker-Allowed when justified.
- Understand installing, waiting, activating, activated, and redundant.
- Use waitUntil/respondWith appropriately per event and do not keep the worker running indefinitely.
- Check navigator.serviceWorker.controller before assuming the page is controlled.
- Choose fetch strategies by request type; do not cache every response.
- Precache required resources and handle installation failures.
- Version caches and delete only caches belonging to the application namespace.
- Design explicit offline fallbacks; do not assume a service worker creates offline mode automatically.
- Manage skipWaiting/clients.claim to avoid mixing client-worker versions.
- Do not cache personal data or session-scoped APIs without a key/cleanup strategy.
- Protect the worker script from XSS, uploads, and unauthorized modification.
- Enforce authentication/authorization on the server; do not treat the service worker as a permission boundary.
- Feature-detect Push/Background Sync and provide fallbacks.
- Test multiple tabs, offline mode, updates, logout, cache eviction, and target browsers.

## 25. Self-check questions

1. What is a service worker and why is it called an event-driven worker?
2. How does a service worker differ from a Dedicated Web Worker in lifecycle and purpose?
3. Why does a service worker require a secure context and a same-origin script?
4. How does scope determine which clients can be controlled?
5. In what cases is Service-Worker-Allowed used?
6. What are the main states in the service worker lifecycle?
7. What are install and activate typically used for?
8. How does skipWaiting differ from clients.claim?
9. Why might a page that just registered a worker not yet have a controller?
10. Which requests can a worker intercept in the fetch event?
11. How does Cache Storage differ from the HTTP cache?
12. Why does a service worker not automatically make a website work offline?
13. Why should you not rely on global variables to store long-lived state?
14. What risks arise if a service worker script is compromised?
15. Why should personal data not be cached in a shared manner?

**Remember:** A service worker is an event-driven JavaScript worker bound to an origin and scope that can control requests from eligible clients and support caching/offline functionality. The browser manages its lifecycle and can terminate the worker when idle; the application must use install, activate, fetch, and Cache Storage intentionally. A service worker has no DOM, does not run continuously, does not automatically make every page work offline, and does not replace authentication/authorization. Limiting scope, protecting the script, managing caches, and testing updates are essential parts of a secure deployment.
