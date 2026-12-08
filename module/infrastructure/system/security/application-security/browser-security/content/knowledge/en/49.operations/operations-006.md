# Service worker update

## Learning objectives

After this lesson, you will be able to:

- Describe the Service Worker update lifecycle and distinguish `installing`, `waiting`, `activating`, `activated`, and `redundant`.
- Explain why a new worker can remain in the `waiting` state while an older version still controls open tabs.
- Proactively check for updates using `ServiceWorkerRegistration.update()` and listen to `updatefound`, `statechange`, and `controllerchange`.
- Evaluate the impact of `skipWaiting()` and `clients.claim()` on open tabs.
- Design caching strategies, versioned cache naming, and safe cleanup of old caches.
- Deploy updates in the right sequence while preserving compatibility across HTML, JavaScript, APIs, and older assets.
- Monitor rollouts, detect post-update errors, and execute rollbacks.
- Test updates online, offline, with multiple open tabs, and when a new installation fails.

## 1. What is a Service Worker update?

A Service Worker is a browser-managed background worker commonly used to intercept requests within a registered scope, manage caches, support offline experiences, and receive events such as `push` or `sync`. It does not run continuously like a server process; the browser may terminate the worker when idle and restart it when events arrive.

A Service Worker update is the process by which the browser detects a new script version, installs the new worker, transitions it to the active state, and lets pages within scope use the new version according to lifecycle rules. This process directly affects cached content and which requests the worker handles.

Three versions that can differ at any point in time should be separated:

- **Open application version:** HTML and JavaScript already loaded into each tab. A tab may continue running older code in memory.
- **Active Service Worker version:** the worker currently controlling clients in scope and handling their `fetch` events.
- **Waiting Service Worker version:** the new worker that installed successfully and is waiting for the old worker to yield control.

Updating `sw.js` on the server does not mean every tab immediately runs the new application. The browser must check the script, install the new worker, and handle waiting/activation states. Afterward, the application may need a page reload to load HTML and assets from the new release.

A well-operated update ensures components remain compatible during the window when older tabs and a newer worker may coexist.

## 2. Service Worker update lifecycle

### 2.1. Key states

| State | Meaning | What to observe |
|---|---|---|
| installing | New worker is running its `install` event | Fetching precached resources and preparing data |
| installed | Worker finished installing; on updates, typically in `waiting` state | Old worker may still be controlling tabs |
| activating | New worker is running its `activate` event | Cleaning old caches, migrating, and preparing to take clients |
| activated | Worker is active | Can handle `fetch` and lifecycle events |
| redundant | Worker is no longer used | Installation failed, replaced, or registration unregistered |

On first installation, no old worker controls the page, so the new worker typically transitions to `activate` immediately after `install` succeeds. When updating an active registration, the new worker typically waits until no clients remain controlled by the old worker.

A new worker cannot transition to `active` if the `install` event fails. For example, `cache.addAll()` can reject when a precached URL returns `404` or an invalid response. In that case, the new worker becomes `redundant` and the old worker keeps running.

### 2.2. Update sequence

~~~mermaid
flowchart TD
    A["Browser checks script"] --> B{"Script or imports changed?"}
    B -- "No" --> C["Keep current registration"]
    B -- "Yes" --> D["Create new worker: installing"]
    D --> E["Run install and precache"]
    E --> F{"Install succeeded?"}
    F -- "No" --> G["New worker redundant; old worker continues"]
    F -- "Yes" --> H["New worker installed / waiting"]
    H --> I{"Old worker still has clients?"}
    I -- "Yes" --> J["Keep waiting or call skipWaiting"]
    I -- "No" --> K["activate event"]
    J --> K
    K --> L["Clean caches and migrate"]
    L --> M["New worker activated"]
    M --> N["Clients use new controller when appropriate"]
~~~

Typical update workflow:

1. The browser checks the registration's script URL.
2. If new script content is detected, the browser creates a new worker and runs the `install` event.
3. The new worker fetches or prepares required resources. If `install` fails, the new worker does not replace the active worker.
4. Once `install` succeeds, the new worker enters the `installed` state. If the old worker still controls clients, the new worker usually waits.
5. When eligible, the `activate` event runs. The new worker can clean up old caches and perform migrations.
6. The new worker becomes `active`. Open pages may need to reload to receive the new HTML and assets.

The browser decides when to check for updates. Checks may happen during navigation or when the browser processes the registration; you should not rely on a fixed interval. The application can call `registration.update()` to request a check, though outcomes still depend on networking, caching policies, and the browser's update algorithm.

### 2.3. When does the browser consider a script changed?

The browser fetches the Service Worker script and compares the contents of the script and its imported scripts according to the update algorithm. If the contents have not changed under browser comparison, no new worker is installed simply because a filename or database version number changed on the server.

Therefore:

- Modifying `sw.js` or an imported script triggers an update.
- Incrementing a server-side version variable without changing the checked script is not enough.
- Avoid appending a random timestamp to the registration URL on every page load; doing so can create multiple registrations or trigger unnecessary updates.
- Use deliberate release IDs or cache versions to make tracking and cache cleanup predictable.

## 3. Checking for updates from the application page

### 3.1. Registering the Service Worker

Register the worker in a secure context. HTTPS is required in real environments; `localhost` and loopback addresses are treated by browsers as trustworthy environments for development.

~~~javascript
async function registerAppWorker() {
  if (!("serviceWorker" in navigator)) {
    console.warn("Browser does not support Service Worker");
    return null;
  }

  const registration = await navigator.serviceWorker.register("/sw.js", {
    scope: "/",
    updateViaCache: "none"
  });

  console.log("Service Worker scope:", registration.scope);
  return registration;
}
~~~

`scope` determines which URLs the worker can control. By default, scope is limited to the script's directory; if a broader scope than that directory is needed, the server must configure `Service-Worker-Allowed` appropriately. Never widen scope merely for deployment convenience.

The script name and path should remain stable across releases. Only the script content changes to trigger update checks; there is no need to rename the URL on every release.

### 3.2. Listening to updatefound and statechange

`registration.updatefound` fires when the registration starts installing a new worker. `registration.installing` references the installing worker; `statechange` notifies when that worker's state changes.

~~~javascript
function watchWorkerUpdate(registration) {
  const updateButton = document.querySelector("#apply-update");
  const watchedWorkers = new WeakSet();

  function showWaitingWorker() {
    if (!registration.waiting || !navigator.serviceWorker.controller) {
      return;
    }

    updateButton.hidden = false;
    updateButton.textContent = "Update application";
  }

  function watchWorker(worker) {
    if (!worker || watchedWorkers.has(worker)) {
      return;
    }

    watchedWorkers.add(worker);
    worker.addEventListener("statechange", () => {
      console.log("Worker state:", worker.state);

      if (
        worker.state === "installed" &&
        navigator.serviceWorker.controller
      ) {
        showWaitingWorker();
      }

      if (worker.state === "redundant") {
        console.error("New worker failed to install");
      }
    });
  }

  registration.addEventListener("updatefound", () => {
    watchWorker(registration.installing);
  });

  watchWorker(registration.installing);
  if (registration.waiting && navigator.serviceWorker.controller) {
    showWaitingWorker();
  }
}
~~~

Checking `navigator.serviceWorker.controller` distinguishes a first-time install from an update. On first install, the page has no prior controller, so the application usually does not need to display an update button.

Do not assume `installed` state always means an update is waiting. Inspect `registration.waiting` and the current `controller` state.

### 3.3. Manual update checks

An application can provide a button for users to request a version check:

~~~javascript
async function checkForWorkerUpdate(registration) {
  try {
    await registration.update();
    console.log("Requested Service Worker version check");
  } catch (error) {
    console.error("Unable to check for updates:", error);
  }
}

document.querySelector("#check-update").addEventListener("click", () => {
  checkForWorkerUpdate(registration);
});
~~~

`registration.update()` does not guarantee a new worker will be installed. If the script is unchanged, the network fails, or the server returns stale cached content, the registration keeps the current version.

Do not call `update()` repeatedly in tight loops. You can check when the user opens an app version view, after login, or on a reasonable operational schedule; avoid unnecessary traffic and log noise.

## 4. Waiting, skipWaiting, and clients.claim

### 4.1. Why does the new worker wait?

Suppose a user has three tabs open:

- Tab A is running HTML and JavaScript from release 10.
- Tab B is also running release 10.
- Tab C was opened later and is controlled by release 10's active worker.

When release 11 installs, the new worker typically stays in `waiting`. This avoids leaving some open tabs running against the new worker while other tabs still use the old worker.

If the new worker activates automatically while older tabs remain open, the application can enter a mixed-version state:

- Old JavaScript calls a new API expecting a different payload shape.
- The new worker caches only release 11 assets while old tabs still request release 10 assets.
- The new worker alters routing or response rules while older pages expect a different format.
- A forced reload could discard unsaved form data.

The waiting mechanism creates a synchronization point. Engineering teams can wait for old tabs to close or actively trigger an update once compatibility is verified.

### 4.2. skipWaiting()

`self.skipWaiting()` tells a waiting worker to skip the waiting phase and begin activating sooner. It does not automatically reload all pages.

Use `skipWaiting` when:

- The new release is compatible with open older clients.
- APIs and data schemas can serve both versions during the transition window.
- The application has clear user notifications and reload handling.
- Operations accepts that the new worker may begin serving clients while older tabs are still running.

Do not call `skipWaiting()` unconditionally inside every `install` event. For applications with long forms, transactions, or multi-step workflows, let users finish or save state before applying the update.

### 4.3. clients.claim()

Calling `self.clients.claim()` inside the `activate` event requests the active worker to take control of matching clients within its scope that are not yet controlled by it. When the controller changes, pages receive the `controllerchange` event.

`clients.claim()` is commonly used when you want a newly activated worker to immediately control open pages in scope. It should be evaluated alongside `skipWaiting` and the application's reload strategy.

The two APIs serve distinct roles:

| API | Effect |
|---|---|
| `skipWaiting()` | Allows a `waiting` worker to transition to `activate` early |
| `clients.claim()` | Allows an `active` worker to claim matching clients in scope |
| `controllerchange` | Event fired on the page when the page's controller changes |

Calling `clients.claim()` does not reload the page and does not ensure JavaScript in the page is reloaded. The application must decide when to reload, preserve state, and notify the user.

### 4.4. User-confirmed update workflow

A common pattern is:

1. The page detects `registration.waiting`.
2. The UI notifies the user of an update and notes any impact.
3. The user saves work or confirms the update.
4. The page posts a fixed command message to the waiting worker.
5. The worker calls `skipWaiting()`.
6. The worker runs `activate`, cleans caches per policy, and calls `clients.claim()` if designed to do so.
7. The page receives `controllerchange` and reloads once with user permission.

Page-side example:

~~~javascript
let reloadAfterActivation = false;

navigator.serviceWorker.addEventListener("controllerchange", () => {
  if (!reloadAfterActivation) {
    return;
  }

  reloadAfterActivation = false;
  window.location.reload();
});

document.querySelector("#apply-update").addEventListener("click", () => {
  const waitingWorker = registration.waiting;

  if (!waitingWorker) {
    return;
  }

  reloadAfterActivation = true;
  waitingWorker.postMessage({ type: "SKIP_WAITING" });
});
~~~

Service Worker-side example:

~~~javascript
self.addEventListener("message", (event) => {
  if (!event.data || event.data.type !== "SKIP_WAITING") {
    return;
  }

  event.waitUntil(self.skipWaiting());
});
~~~

In a real application, the update button should appear only when a waiting worker exists. Guard against duplicate clicks, handle cases where the worker has already transitioned, and avoid reloading while the user has unsaved data.

## 5. Versioning Service Worker structure

### 5.1. Namespaced cache naming

Cache Storage is scoped per origin and may be shared by multiple Service Workers or applications on the same origin. Never delete all caches indiscriminately during `activate`.

Use an app-specific prefix and include the release ID in the cache name:

~~~javascript
const CACHE_PREFIX = "portal-shell-";
const CACHE_NAME = CACHE_PREFIX + "release-12";

const PRECACHE_URLS = [
  "/offline.html",
  "/assets/app.4d19a.js",
  "/assets/app.8b2f1.css"
];
~~~

Content-hashed asset filenames or release IDs distinguish immutable files across releases. If the same URL changes content in place, stale caches may continue serving unintended content.

### 5.2. Install: preparing resources before activation

~~~javascript
self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(PRECACHE_URLS);
  })());
});
~~~

`cache.addAll()` succeeds only when every listed request succeeds under Cache API conditions. If any asset has not been deployed yet, returns `404`, or cannot be stored, installation can fail.

Therefore, ensure all assets required by the new worker already exist on the server before releasing the new worker script. For large applications, resources can be fetched and validated in groups, with clear criteria defining what constitutes a successful install.

Never precache personal data, token-bearing responses, or account contents merely for offline support. CacheStorage is not a secret vault; data persists on the device and can be read by scripts on the same origin with appropriate access.

### 5.3. Activate: scoped cleanup of old caches

~~~javascript
self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const cacheNames = await caches.keys();

    await Promise.all(
      cacheNames
        .filter((name) =>
          name.startsWith(CACHE_PREFIX) && name !== CACHE_NAME
        )
        .map((name) => caches.delete(name))
    );

    await self.clients.claim();
  })());
});
~~~

Delete only caches belonging to your application's namespace. One origin may host multiple sub-applications or workers; wiping every cache can break other applications.

Old cache cleanup must also coordinate with client lifecycles. If older tabs still reference older assets, deleting old caches forces those assets to be fetched again from the server. The server must retain old hashed assets long enough for older clients to keep functioning.

In systems where multiple versions coexist, you may defer cache deletion until no clients remain on older releases, or keep a bounded number of prior caches under storage quota policies. Never delete caches solely on the assumption that every tab has reloaded.

### 5.4. Choosing the right fetch strategy

Do not apply a single caching strategy to every request type.

| Resource type | Typically appropriate strategy | Operational notes |
|---|---|---|
| Hashed static assets | Cache-first | URL changes with content; keep older files on server |
| Navigation HTML | Network-first or no-cache | Avoid stale pages referencing deleted assets |
| Account APIs | Network-only | Never store private responses in shared caches |
| POST/PUT/PATCH/DELETE requests | Do not cache | Never replay state-changing operations |
| Offline page | Precache | Static content containing no user information |
| Infrequently changing public data | Stale-while-revalidate if explicitly required | Define TTL and tolerance for stale data |

Example caching only versioned static assets while bypassing APIs and cross-origin requests:

~~~javascript
self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (
    request.method !== "GET" ||
    url.origin !== self.location.origin ||
    !url.pathname.startsWith("/assets/")
  ) {
    return;
  }

  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(request);

    if (cached) {
      return cached;
    }

    const response = await fetch(request);

    if (response.ok && response.type === "basic") {
      await cache.put(request, response.clone());
    }

    return response;
  })());
});
~~~

Example network-first navigation with offline fallback:

~~~javascript
self.addEventListener("fetch", (event) => {
  const request = event.request;

  if (request.method !== "GET" || request.mode !== "navigate") {
    return;
  }

  event.respondWith((async () => {
    try {
      return await fetch(request);
    } catch {
      const cache = await caches.open(CACHE_NAME);
      return (await cache.match("/offline.html")) || Response.error();
    }
  })());
});
~~~

These two examples are branches that can be combined inside one `fetch` listener. When combined, call `event.respondWith()` at most once per request and establish clear route ordering. Never cache API responses or authenticated pages without explicit designs for data partitioning, privacy, and expiration.

## 6. Cache headers and script version checks

### 6.1. Do not let CDNs cache sw.js for too long

If HTTP caches or CDNs serve an old Service Worker script, browsers may miss updates at the right time. Configure the worker script URL for frequent revalidation.

A common response header for `sw.js`:

~~~http
Cache-Control: no-cache
Content-Type: application/javascript; charset=utf-8
~~~

`no-cache` allows storing the response while requiring revalidation before reuse per HTTP caching rules. `updateViaCache` can also tune how the browser uses the HTTP cache for the main script and imported scripts.

### 6.2. updateViaCache

When registering a worker, `updateViaCache` accepts three values:

| Value | HTTP cache behavior during update checks |
|---|---|
| `imports` | Default; main Service Worker script bypasses HTTP cache, while imported scripts may use HTTP cache |
| `all` | Both the main script and imported scripts may use HTTP cache |
| `none` | Bypasses HTTP cache for both the main script and imported scripts |

Example:

~~~javascript
navigator.serviceWorker.register("/sw.js", {
  scope: "/",
  updateViaCache: "none"
});
~~~

`none` is useful to avoid relying on stale imported scripts sitting in HTTP cache, though it does not replace proper CDN configuration, cache headers, and release ordering. Do not set it out of habit if the system has large imported scripts with well-designed cache controls.

### 6.3. Imported scripts

If the Service Worker uses `importScripts()` or module imports, those files must also be released and controlled as part of the release.

- Keep import URLs stable or explicitly versioned.
- Set cache headers aligned with `updateViaCache`.
- Ensure imported files are available before the new worker installs.
- Never load executable code from uncontrolled origins.
- Verify contents and change permissions for imported files in the release pipeline.

A new worker script importing an old helper script can create an unintended logic combination. Test the entire script graph, not only `sw.js`.

## 7. Release workflow for updates

### 7.1. Preparing a release

Before deploying:

1. Generate a release ID and record the corresponding commit or artifact.
2. Build static assets with content-hashed filenames.
3. Inspect the precache manifest and verify every URL exists.
4. Test the `install` event in staging.
5. Verify compatibility across the new worker, HTML, JavaScript, and APIs.
6. Decide whether to use `waiting` for user confirmation or `skipWaiting`.
7. Prepare error monitoring and rollback.

Do not rely on a UI version number as sole proof of running code. Record distinct release IDs for the worker, application, and API so they can be correlated.

### 7.2. Deployment order

A safe deployment order typically includes:

- Upload new hashed assets to the server first.
- Verify new assets return proper status codes, MIME types, and contents.
- Release the new Service Worker script with its matching precache list.
- Serve the new HTML or entrypoint per the release plan.
- Retain older assets during the transition window so open tabs do not hit `404`.
- Monitor install success rates, waiting times, activations, and asset load errors.

During the transition period, old workers and old pages may still be active. APIs and asset servers should remain backward-compatible long enough for both old and new clients to function. For incompatible schema or endpoint changes, deploy in multiple phases instead of forcing every tab to switch at once.

### 7.3. Choosing an activation policy

| Application type | Typical suitable policy |
|---|---|
| Public informational site with no unsaved state | May activate automatically if app is compatible |
| Dashboard with forms or unsaved user data | Display notification, let user save and confirm |
| Transactional or administrative application | Wait for a safe point, optionally require confirmation and check session state |
| Application needing an urgent security update | May use `skipWaiting` after compatibility review, combined with controlled reload |
| Long-lived offline-capable application | Must retain old assets and follow an explicit migration strategy |

No single policy fits every application. Decisions must weigh the impact of swapping workers while tabs remain open.

## 8. Data migration and backward compatibility

Service Worker updates may accompany changes to IndexedDB, CacheStorage, or client-side data structures. Migrations require dedicated planning because multiple tabs and workers may run across different versions simultaneously.

### 8.1. IndexedDB

When modifying an IndexedDB schema, a version upgrade can emit a `blocked` event if another tab holds an older database connection open. Applications should:

- Listen for `versionchange` and close database connections when requested.
- Notify older tabs if a reload is required.
- Keep migrations idempotent/safe to retry on error.
- Never drop stores or user data without retention and recovery policies.
- Test scenarios with two tabs open on different application versions.

A new worker does not automatically guarantee all pages have upgraded schemas. If migrations run in `activate`, evaluate duration, disruption risk, and compatibility with open older tabs.

### 8.2. CacheStorage

CacheStorage provides no multi-cache transaction in the application migration sense. Create the new cache, populate all required resources, and only then switch the worker to use that cache. If `install` fails, the old worker can keep using the old cache.

Never overwrite a cache currently used by an older version with new contents at the same URL if consistency matters. Use hashed filenames or versioned cache names to isolate contents.

### 8.3. API compatibility

During rollout:

- New APIs should accept payloads from older clients where possible.
- New clients should handle responses from older servers during the transition.
- Do not delete older endpoints immediately upon releasing a new worker.
- Collect telemetry showing which client releases remain active.
- Drop legacy compatibility only after support windows and remaining old-client counts meet operational criteria.

## 9. Rollback and handling update incidents

### 9.1. Rolling back a Service Worker

If a new release introduces bugs:

1. Identify the release ID of the failing worker and assets.
2. Prepare a known-good worker using a safe cache namespace and fetch rules.
3. Deploy required assets before deploying the rollback worker.
4. Publish the rollback worker script with content differing from the currently active worker so browsers recognize a new update.
5. Monitor update checks, installations, waiting, and activations.
6. If `skipWaiting` is needed, verify compatibility with open tabs and handle reloads.
7. Keep old assets around long enough to prevent client `404` errors.
8. Verify error rates and controller versions after rollback.

Browsers do not compare semantic version numbers to decide whether a worker is newer or older. They compare script bytes under the update algorithm. Thus, a rollback is simply deploying a worker whose script content differs from the current worker; include release IDs for human tracking.

Never just change a version number in a backend API expecting browsers to revert to an old worker. The script must be served at the registration URL and the update check must observe the rollback content.

### 9.2. Install failures

Indicators:

- New worker transitions to `redundant`.
- `install` event rejects or logs errors in DevTools.
- A precache URL returns `404`, an unexpected redirect, or network errors.
- Cache quota or storage is insufficient.

Remediation:

- Inspect resource requests in Network and the worker console.
- Verify every precache URL is available and returns a valid status.
- Check MIME types, redirects, CSP, and access permissions.
- Keep the old worker and old cache operational while fixing the release.
- Cut a fixed release and re-test.

### 9.3. New worker activates but application breaks

Indicators:

- Tabs reload in loops after `controllerchange`.
- New pages fail to load assets due to missing cache or server files.
- APIs fail due to client/server payload mismatches.
- Offline fallbacks serve the wrong page or stale content.
- Some tabs work while others fail depending on release.

Remediation:

- Record controller script URL, release ID, and client URL.
- Inspect cache names, asset hashes, and response statuses.
- Check `controllerchange` handlers for reload loops.
- Verify the server still retains older assets.
- Inspect IndexedDB migrations and cached payloads.
- Deploy a rollback worker or hotfix per the release process.

### 9.4. Removing a Service Worker

Never simply delete `sw.js` from the server assuming the worker has stopped. An active worker can continue controlling existing clients.

When retiring support:

- Ship a final worker with minimal, explicit behavior.
- Inside `activate`, clean up only caches in your application's namespace.
- Optionally call `registration.unregister()` to cancel the registration.
- Keep necessary pages and assets on the server while existing clients close or navigate away.
- Check open tabs and controller states before completing retirement.

`unregister()` prevents the registration from being used for future controls, but you should not assume it immediately terminates workers serving active clients. Test the retirement procedure on target browsers.

## 10. Post-release monitoring

### 10.1. Metrics to track

| Metric | Signals to watch |
|---|---|
| Update check | Failed checks, scripts failing to update |
| Install success rate | Share of new workers installing cleanly |
| Waiting duration | Workers waiting longer than expected |
| Activation rate | Workers installed but not transitioning to active |
| Precache failures | Missing assets, network errors, quota, or wrong MIME |
| Controller version | Release of the worker controlling pages |
| Asset 404s | Open old tabs requesting deleted assets |
| Reload failures | Pages erroring after `controllerchange` or reload loops |
| Offline fallback | Trigger rate and errors serving offline pages |
| API compatibility | Error spikes segmented by client or worker release |

Never log cookies, tokens, form contents, or URL queries containing personal data in telemetry. Collect only release IDs, statuses, error categories, browser/versions, and minimal technical metadata.

### 10.2. Recording the version inside the worker

You can declare a release ID inside the script for correlation:

~~~javascript
const WORKER_RELEASE = "portal-2026.11.22.3";

self.addEventListener("message", (event) => {
  if (event.data?.type === "GET_WORKER_RELEASE") {
    event.ports[0]?.postMessage({ release: WORKER_RELEASE });
  }
});
~~~

Pages can message the controller to retrieve the active release ID. Validate message types and never include user data in messages purely for telemetry.

A release ID inside the worker helps identify running code; it does not replace checking `registration.active`, `registration.waiting`, and each tab's `controller`.

## 11. Lab: testing Service Worker updates on localhost

This lab builds a static app and Service Worker on loopback. You will install release 1, ship release 2, observe `waiting`, confirm the update, and test rollback. Use only synthetic data.

### 11.1. Directory layout

Create a temporary directory structured as:

~~~text
service-worker-lab/
  server.js
  public/
    index.html
    register.js
    sw.js
    offline.html
    assets/
      app-v1.js
~~~

### 11.2. Minimal static server

Create `server.js`:

~~~javascript
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");

const ROOT = path.join(__dirname, "public");

const files = new Map([
  ["/", "index.html"],
  ["/index.html", "index.html"],
  ["/register.js", "register.js"],
  ["/sw.js", "sw.js"],
  ["/offline.html", "offline.html"],
  ["/assets/app-v1.js", "assets/app-v1.js"],
  ["/assets/app-v2.js", "assets/app-v2.js"]
]);

const contentTypes = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8"
};

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1:8080");
  const relativePath = files.get(url.pathname);

  if (!relativePath || req.method !== "GET") {
    res.writeHead(404, { "Cache-Control": "no-store" });
    res.end("Not found");
    return;
  }

  const filePath = path.join(ROOT, relativePath);

  fs.readFile(filePath, (error, data) => {
    if (error) {
      res.writeHead(404, { "Cache-Control": "no-store" });
      res.end("File not found");
      return;
    }

    const isVersionedAsset = url.pathname.startsWith("/assets/");
    const headers = {
      "Content-Type": contentTypes[path.extname(filePath)] || "application/octet-stream",
      "Cache-Control": isVersionedAsset
        ? "public, max-age=31536000, immutable"
        : "no-cache"
    };

    res.writeHead(200, headers);
    res.end(data);
  });
});

server.listen(8080, "127.0.0.1", () => {
  console.log("Lab: http://127.0.0.1:8080/");
});
~~~

The server listens only on loopback and serves only allowlisted paths. Never expose the lab server to public networks.

### 11.3. Application page

Create `public/index.html`:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Service Worker update lab</title>
</head>
<body>
  <h1>Service Worker update lab</h1>
  <p>Application: <strong id="app-version">loading...</strong></p>
  <p>Worker: <strong id="worker-state">not checked</strong></p>
  <button id="check-update">Check for updates</button>
  <button id="apply-update" hidden>Update application</button>
  <pre id="log"></pre>
  <script src="/assets/app-v1.js" defer></script>
  <script src="/register.js" defer></script>
</body>
</html>
~~~

Create `public/assets/app-v1.js`:

~~~javascript
document.querySelector("#app-version").textContent = "release 1";
~~~

Create `public/offline.html`:

~~~html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Offline</title></head>
<body>
  <h1>You are offline</h1>
  <p>Unable to load the page from the server. Please reconnect and try again.</p>
</body>
</html>
~~~

### 11.4. Registering and watching updates

Create `public/register.js`:

~~~javascript
(async () => {
  const log = document.querySelector("#log");
  const state = document.querySelector("#worker-state");
  const checkButton = document.querySelector("#check-update");
  const applyButton = document.querySelector("#apply-update");

  let registration;
  let reloadAfterActivation = false;

  function writeLog(message) {
    log.textContent += message + "\n";
  }

  function showWaitingUpdate() {
    if (registration?.waiting && navigator.serviceWorker.controller) {
      applyButton.hidden = false;
      state.textContent = "Update waiting";
    }
  }

  try {
    registration = await navigator.serviceWorker.register("/sw.js", {
      scope: "/",
      updateViaCache: "none"
    });

    writeLog("Scope: " + registration.scope);

    registration.addEventListener("updatefound", () => {
      const worker = registration.installing;
      if (!worker) return;

      worker.addEventListener("statechange", () => {
        state.textContent = worker.state;
        writeLog("Worker state: " + worker.state);

        if (
          worker.state === "installed" &&
          navigator.serviceWorker.controller
        ) {
          showWaitingUpdate();
        }
      });
    });

    if (registration.waiting && navigator.serviceWorker.controller) {
      showWaitingUpdate();
    }

    checkButton.addEventListener("click", async () => {
      try {
        await registration.update();
        writeLog("Requested update check");
        showWaitingUpdate();
      } catch (error) {
        writeLog("Update check error: " + error.message);
      }
    });

    applyButton.addEventListener("click", () => {
      const waiting = registration.waiting;
      if (!waiting) return;

      reloadAfterActivation = true;
      waiting.postMessage({ type: "SKIP_WAITING" });
    });

    navigator.serviceWorker.addEventListener("controllerchange", () => {
      writeLog("Controller changed");

      if (reloadAfterActivation) {
        reloadAfterActivation = false;
        window.location.reload();
      }
    });
  } catch (error) {
    state.textContent = "Registration failed";
    writeLog("Service Worker error: " + error.message);
  }
})();
~~~

### 11.5. Service Worker release 1

Create `public/sw.js`:

~~~javascript
const CACHE_PREFIX = "sw-update-lab-";
const CACHE_NAME = CACHE_PREFIX + "release-1";

const PRECACHE_URLS = [
  "/offline.html",
  "/assets/app-v1.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(PRECACHE_URLS);
  })());
});

self.addEventListener("message", (event) => {
  if (event.data?.type === "SKIP_WAITING") {
    event.waitUntil(self.skipWaiting());
  }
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
    url.origin !== self.location.origin
  ) {
    return;
  }

  if (url.pathname.startsWith("/assets/")) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      const cached = await cache.match(request);

      if (cached) return cached;

      const response = await fetch(request);

      if (response.ok && response.type === "basic") {
        await cache.put(request, response.clone());
      }

      return response;
    })());
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith((async () => {
      try {
        return await fetch(request);
      } catch {
        const cache = await caches.open(CACHE_NAME);
        return (await cache.match("/offline.html")) || Response.error();
      }
    })());
  }
});
~~~

### 11.6. Running release 1

In a terminal inside `service-worker-lab`:

~~~powershell
node .\server.js
~~~

Open `http://127.0.0.1:8080/`. Open DevTools and check Application or Storage > Service Workers depending on your browser.

Verify:

1. The page displays `release 1`.
2. Registration has scope `/`.
3. The worker installs and transitions to `activated`.
4. Cache Storage contains the `sw-update-lab-release-1` cache.
5. `app-v1.js` is cached.
6. Reload the page and inspect the controller.

### 11.7. Releasing release 2

Create `public/assets/app-v2.js`:

~~~javascript
document.querySelector("#app-version").textContent = "release 2";
~~~

Update `public/index.html` so the app script points to:

~~~html
<script src="/assets/app-v2.js" defer></script>
~~~

Edit `public/sw.js`:

- Change `CACHE_NAME` to `sw-update-lab-release-2`.
- Replace `/assets/app-v1.js` in `PRECACHE_URLS` with `/assets/app-v2.js`.
- Keep `/sw.js` URL and scope unchanged.

Lab sequence:

1. Create `app-v2.js` first.
2. Update `index.html` and verify the new file is served.
3. Update `sw.js` last.
4. Return to the release 1 tab and click **Check for updates**.
5. Observe `updatefound` and `installed` state.
6. Verify `registration.waiting` exists.
7. Click **Update application**.
8. Observe `activate` and `controllerchange`.
9. The page reloads and displays `release 2`.
10. Inspect the new cache and worker state.

In this lab, the new worker calls `skipWaiting` upon user action and `clients.claim` in `activate`. This is a deliberate choice to observe state transitions. Real applications must evaluate unsaved data and cross-tab compatibility before using this approach.

### 11.8. Testing rollback

To simulate a rollback:

1. Keep `public/assets/app-v1.js` on the server and restore `public/index.html` to reference `app-v1.js`.
2. Create a rollback worker script whose content differs from the release 2 worker, using cache namespace `release-1-rollback` and precaching `app-v1.js`.
3. Serve the rollback asset and HTML first, then publish the rollback `sw.js`.
4. Return to the release 2 tab and trigger an update check.
5. Observe the rollback worker transition to `installing` then `waiting`.
6. Confirm the update once the tab is ready.
7. Verify the reloaded page displays `release 1`, the old asset loads, and the app works.

Do not merely change a version string if the worker contents do not otherwise change. Ensure the script bytes genuinely differ from the active worker so the update algorithm detects a new release.

### 11.9. Testing install failure

1. Temporarily change one URL in `PRECACHE_URLS` to a non-existent path.
2. Modify `sw.js` to trigger a new update.
3. Click **Check for updates**.
4. Observe the worker becoming `redundant` after installation fails.
5. Verify the existing active worker still controls the page.
6. Restore the valid URL and publish the fixed worker again.

Expected result: the new worker does not replace the old worker when installation fails. Record the failed request in Network and the install error in the Service Worker console.

## 12. Operational test matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| SWU-01 | Initial install | Worker installs and activates successfully |
| SWU-02 | Unchanged script | No new worker version created |
| SWU-03 | Modified script | `updatefound` fires, new worker enters `installing` |
| SWU-04 | Precache succeeds | Worker enters `installed` and waits if old worker still has clients |
| SWU-05 | Precache hits 404 URL | New worker becomes `redundant`; old worker remains `active` |
| SWU-06 | Close all old tabs | Waiting worker can transition to `activate` |
| SWU-07 | Call `skipWaiting` | Waiting worker moves into `activate` phase |
| SWU-08 | Call `clients.claim` | Active worker claims matching clients in scope |
| SWU-09 | `controllerchange` | Page receives event when controller changes |
| SWU-10 | Multiple tabs with unsaved data | No unexpected reloads; data preserved |
| SWU-11 | New hashed asset | New asset downloaded and cached for the right release |
| SWU-12 | Old asset requested by old client | Server continues serving old asset during transition |
| SWU-13 | API requests | Never cached or replayed unintentionally |
| SWU-14 | Offline navigation | Serves precached offline fallback |
| SWU-15 | HTTP cache holds old imported script | `updateViaCache` and cache headers behave per policy |
| SWU-16 | Worker rollback | Rollback worker is detected and installed |
| SWU-17 | Cache cleanup | Only application-namespaced caches are deleted |
| SWU-18 | Unregister | Registration canceled; existing clients handled per real lifecycle |

## 13. Release checklist

### Before deploy

- [ ] Record release IDs for the application, Service Worker, and assets.
- [ ] Verify the worker script is served over HTTPS in real environments.
- [ ] Verify JavaScript MIME type and cache headers on `sw.js`.
- [ ] Check scope and `Service-Worker-Allowed`.
- [ ] Verify all precache URLs already exist on the server.
- [ ] Verify assets use clear hashed or versioned names.
- [ ] Test `install` and `activate` in staging.
- [ ] Verify old workers remain compatible with new APIs and assets.
- [ ] Decide policies for `waiting`, `skipWaiting`, and `clients.claim`.
- [ ] Prepare rollback and retain older assets.

### During rollout

- [ ] Monitor `updatefound`, `installing`, `waiting`, and `activating`.
- [ ] Track install success rates and precache failures.
- [ ] Check active/controller workers by release ID.
- [ ] Verify reloads and `controllerchange`.
- [ ] Monitor `404` errors on old and new assets.
- [ ] Check for unsaved data before reloading tabs.
- [ ] Monitor API error rates by client version.

### After deploy

- [ ] Confirm users receive the new release.
- [ ] Inspect cache namespaces and storage usage.
- [ ] Clean up old caches within proper scope.
- [ ] Retain old assets for the older-client support window.
- [ ] Verify offline fallbacks.
- [ ] Verify private data is not cached.
- [ ] Record outcomes and rollback/completion decisions.

## 14. Common misconceptions

**"Deploying `sw.js` updates every tab immediately."** The browser must check the script, install the new worker, and handle waiting/activation. Open tabs can continue running older JavaScript.

**"`installed` means the worker is active."** `installed` can represent the `waiting` state while an old worker still controls clients.

**"`skipWaiting` automatically reloads the page."** `skipWaiting` only requests skipping the waiting phase. The application must handle `controllerchange` and reload if needed.

**"`clients.claim` replaces `skipWaiting`."** Both APIs have distinct roles. One advances a waiting worker to activate; the other lets an active worker claim clients in scope.

**"CacheStorage automatically expires old caches."** CacheStorage does not manage application-level versioning. You must name caches, clean old entries, and manage quotas.

**"Just delete old caches during `activate`."** Older tabs may still request older assets. Retain assets on the server and preserve compatibility during transitions.

**"`registration.update()` always installs a new version."** It requests an update check; unchanged scripts, caches, network failures, or install errors can still prevent an update.

**"`unregister()` stops all clients immediately."** Controlled clients may continue running under their current lifecycle. Test the retirement flow.

**"Service Worker caches are safe places to store tokens."** CacheStorage and IndexedDB are not secret vaults. Never store tokens or sensitive authentication data without an appropriate protection design.

## 15. Self-check questions

### Question 1

A new worker installed successfully yet remains in the `installed` state while older tabs stay open. What does this state typically mean?

A. The new worker was deleted.  
B. The new worker is `waiting` for the old worker to release control.  
C. The server lost connectivity.  
D. CacheStorage is corrupted.

**Answer: B.** When a registration has an active worker controlling clients, a new worker usually waits until old clients are no longer controlled.

### Question 2

Which API requests a `waiting` worker to skip the waiting phase?

A. `clients.claim()`.  
B. `registration.unregister()`.  
C. `self.skipWaiting()`.  
D. `caches.delete()`.

**Answer: C.** `skipWaiting` advances a waiting worker toward activation sooner.

### Question 3

What is the role of `clients.claim()`?

A. Delete old caches.  
B. Allow an active worker to take control of matching clients in scope.  
C. Reload every tab.  
D. Check for new scripts.

**Answer: B.** `clients.claim()` does not reload pages; `controllerchange` may fire when the controller changes.

### Question 4

If `cache.addAll()` fails during the `install` event, what typically happens?

A. The new worker still becomes active.  
B. The new worker fails installation and becomes `redundant`; the old worker continues.  
C. The browser wipes all caches.  
D. Every tab reloads automatically.

**Answer: B.** A rejected `install` event prevents the new worker from replacing the active worker.

### Question 5

Why are namespaced cache names needed?

A. To speed up DNS.  
B. To delete only your own application's caches during `activate`.  
C. To change the origin.  
D. To bypass HTTPS.

**Answer: B.** CacheStorage is shared per origin; deleting caches indiscriminately can break other apps.

### Question 6

An older page still requests `app.abc123.js` after the new worker activates. What is the appropriate operational practice?

A. Delete all older assets immediately.  
B. Keep older hashed assets on the server during the transition window.  
C. Block all GET requests.  
D. Send a POST to swap the file.

**Answer: B.** Open older tabs can continue referencing older assets until they reload.

### Question 7

What does setting `updateViaCache` to `none` mean?

A. Disable CacheStorage completely.  
B. Bypass HTTP cache for both the main Service Worker script and imported scripts during update checks.  
C. Disable all browser caching.  
D. Clear the Cache API.

**Answer: B.** `updateViaCache` controls HTTP cache usage for the worker script and its imported scripts.

### Question 8

What does `registration.update()` guarantee?

A. Always activates a new worker.  
B. Requests the browser to perform an update check.  
C. Automatically clears old caches.  
D. Automatically reloads the page.

**Answer: B.** Outcomes still depend on script contents, network, cache headers, and update conditions.

### Question 9

Why can automatic `skipWaiting` cause errors?

A. It changes the page's scheme.  
B. The new worker can start running while old tabs still run old application code.  
C. It deletes `HttpOnly` cookies.  
D. It disables HTTPS.

**Answer: B.** The new worker and older clients may be incompatible across assets, APIs, or data structures.

### Question 10

What condition is required for a Service Worker rollback so browsers pick up the rollback version?

A. Change only a version number in an API.  
B. Serve script contents differing from the current worker and let the browser run an update check.  
C. Delete all asset files.  
D. Rename the domain.

**Answer: B.** The update algorithm compares script contents, not semantic version strings alone.

### Question 11

Why should you not cache every API response inside a Service Worker?

A. APIs cannot use GET.  
B. Responses may contain private or account-specific data requiring dedicated caching policies.  
C. The Cache API only stores HTML.  
D. CacheStorage does not support JSON.

**Answer: B.** Cache only public data or data with well-designed partitioning, expiration, and privacy controls.

### Question 12

When retiring a Service Worker, what does calling `unregister()` mean?

A. Every current client is closed immediately.  
B. The registration is removed, while currently controlled clients may continue through their current lifecycle.  
C. The server deletes `sw.js` automatically.  
D. The browser wipes all CacheStorage for the origin.

**Answer: B.** Coordinate a final release, scoped cache cleanup, and checks on open clients.

## 16. Glossary

| Term | Meaning |
|---|---|
| Service Worker | Browser-managed worker handling events and requests within a scope |
| Registration | Service Worker registration bound to a script URL and scope |
| Scope | URL path range a worker can control |
| Installing | State of a worker currently running installation |
| Waiting | Installed worker waiting for the old worker to release control |
| Activating | Worker currently executing its `activate` event |
| Activated | Worker that is active |
| Redundant | Worker no longer in use |
| skipWaiting | Requests a waiting worker to bypass the waiting phase |
| clients.claim | Requests an active worker to claim matching clients in scope |
| controllerchange | Event fired when a page's controller changes |
| updatefound | Event fired when a registration begins installing a new worker |
| CacheStorage | Origin-scoped API for storing and retrieving caches |
| Precache | Fetching and caching resources ahead of time during `install` |
| updateViaCache | Configuration governing HTTP cache usage for worker scripts and imports |
| Rollback | Re-releasing a known-good version to restore operation |
| Immutable asset | Resource with a content-addressed URL that never mutates at that URL |

## References

- MDN Web Docs — [Service Worker API](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API): overview of Service Worker architecture and lifecycle.
- MDN Web Docs — [ServiceWorkerRegistration.update()](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerRegistration/update): checking for script updates.
- MDN Web Docs — [ServiceWorkerRegistration.updateViaCache](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerRegistration/updateViaCache): configuring HTTP caching for worker scripts and imports.
- MDN Web Docs — [ServiceWorkerGlobalScope.skipWaiting()](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerGlobalScope/skipWaiting): bypassing the waiting phase.
- MDN Web Docs — [Clients.claim()](https://developer.mozilla.org/en-US/docs/Web/API/Clients/claim): taking control of clients in scope.
- MDN Web Docs — [ServiceWorkerRegistration.updatefound](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerRegistration/updatefound_event): event detecting a new worker.
- MDN Web Docs — [ServiceWorkerContainer.controllerchange](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/controllerchange_event): event on controller change.
- MDN Web Docs — [Cache](https://developer.mozilla.org/en-US/docs/Web/API/Cache): storing and retrieving responses in CacheStorage.
- W3C — [Service Workers specification](https://w3c.github.io/ServiceWorker/): registration, update, and lifecycle algorithms.
- web.dev — [The service worker lifecycle](https://web.dev/articles/service-worker-lifecycle): explanation of lifecycle and update strategies.

Lifecycle details and caching policies may vary across browsers and versions. When releasing, test across target browsers, retain older assets during transition periods, and verify rollbacks through live behavior.
