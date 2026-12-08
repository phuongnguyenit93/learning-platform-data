# Update lifecycle: safe Service Worker update lifecycle

## 1. What is the update lifecycle?

A Service Worker is a script running in a browser-managed worker environment, often acting as an intermediary between a web page and the network to support offline mode, caching, push notifications, and request handling. A registered Service Worker can persist across multiple page loads. When a website publishes a new worker version, the browser must fetch, verify, install, and transfer control from the old worker to the new worker.

That process is called the **update lifecycle**. It determines when the new worker starts running, when the old worker stops controlling tabs, which caches are kept or deleted, and whether open tabs continue functioning properly during the update.

A Service Worker update can affect multiple same-origin tabs simultaneously. If the new worker deletes old caches too early or introduces an incompatible data protocol with already-open pages, users may experience resource-loading failures, loss of offline data, or a half-old, half-new UI.

This lesson belongs to the **Service worker** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module analyzes security boundaries between the browser, origin, cookies, and web applications; covering Same-Origin Policy, CORS, XSS, CSRF, CSP, Trusted Types, and security headers. This lesson focuses specifically on the **Update lifecycle**: detecting new versions, the installing/waiting/active states, atomic installation, activation, multi-tab coordination, and rolling out updates without breaking the application.

### Learning objectives

After this lesson, learners will be able to:

1. Describe ServiceWorker states and the installation/update lifecycle.
2. Explain how the browser detects script changes and compares worker versions.
3. Distinguish update check, install, waiting, and activate.
4. Understand the role of the HTTP cache and the updateViaCache option.
5. Use the install event and waitUntil() to precache atomically.
6. Explain why the old worker continues running if installation fails.
7. Distinguish skipWaiting() from clients.claim().
8. Handle updatefound, statechange, and controllerchange.
9. Design safe cache versioning and cleanup.
10. Coordinate updates when multiple tabs are open.
11. Build update-notification UX and controlled reloads.
12. Inspect the update lifecycle using DevTools and lab exercises.

## 2. Requirements to register and update a Service Worker

A Service Worker is registered from a web page via navigator.serviceWorker.register(). In production, both the page and the Service Worker script must be served in a secure context, typically HTTPS with a valid certificate. Loopback addresses such as localhost are treated by browsers as trustworthy in development environments according to applicable rules.

Example:

~~~js
if ("serviceWorker" in navigator && window.isSecureContext) {
  const registration = await navigator.serviceWorker.register("/sw.js", {
    scope: "/"
  });

  console.log("Service Worker scope:", registration.scope);
}
~~~

Basic requirements:

- The browser supports Service Workers.
- The document runs in a secure context.
- The worker script is loaded from the same origin as the registering page.
- Scope lies within the range permitted for the script URL or is allowed to expand by the server via Service-Worker-Allowed.
- The script response has a valid MIME type and content for the worker type.
- Loading the script is not blocked by CSP or network errors.

The update lifecycle starts from a registration. Calling register() with the same script URL and scope can return an existing registration, while the browser may perform an update check per the platform's algorithm.

### 2.1. Registration and worker are two different objects

ServiceWorkerRegistration represents the registration for a scope. It can reference:

- installing: the worker currently installing.
- waiting: the worker that finished installing and is waiting for permission to activate.
- active: the worker that is or has become the active worker for the registration.

An individual ServiceWorker object has its own state such as parsed, installing, installed, activating, activated, or redundant. Do not confuse registration.waiting with a state string "waiting"; the worker in registration.waiting typically has state "installed".

### 2.2. Scope determines which pages can be controlled

A worker registered at /app/sw.js with default scope /app/ typically controls URLs within /app/. A worker at /sw.js can have scope / if the server permits it and registration requests that scope.

Scope does not decide whether a worker can read arbitrary data from another origin. It determines which client URLs can fall under the registration's control.

## 3. States in the Service Worker lifecycle

ServiceWorker.state has standard states:

| State | Meaning |
| --- | --- |
| parsed | The script has been parsed and is in the preparation phase. |
| installing | The worker is running the install event. |
| installed | Install completed; the worker may wait to activate if an active worker is controlling clients. |
| activating | The worker is running the activate event. |
| activated | The worker is active and can handle relevant events. |
| redundant | The worker is no longer in use, e.g., install failed or it was replaced. |

Overview flow:

~~~mermaid
stateDiagram-v2
    [*] --> parsed
    parsed --> installing
    installing --> installed: install succeeded
    installing --> redundant: install failed
    installed --> activating: no wait needed or skipWaiting called
    activating --> activated: activate complete
    activating --> redundant: cannot continue
    installed --> redundant: worker replaced or discarded
    activated --> redundant: old worker replaced
~~~

The diagram depicts the common states. The browser can manage when workers run and transition states per its own algorithm; a worker is not an always-running continuous process.

### 3.1. Workers do not run continuously like a page

The browser can terminate a Service Worker when there are no events left to handle and restart it when a new event arrives. Global variables inside a worker are not persistent state storage.

Data that must survive worker termination must be stored in IndexedDB, Cache Storage, or another appropriate store. Do not rely on timers or in-memory variables to be sure the update lifecycle has finished.

## 4. Registration update: how the browser detects a new version

The browser checks the Service Worker script using the update algorithm. A check can be triggered when:

- The page registers the worker again via register().
- The page calls registration.update().
- The browser navigates to an in-scope URL and runs a check per its policy.

The browser may throttle or coalesce update checks to avoid excessive network traffic. Do not assume opening a tab always re-downloads the entire worker script.

Example of an explicit check:

~~~js
const registration = await navigator.serviceWorker.ready;
await registration.update();
~~~

update() asks the browser to check the registered script. It does not force installing a new worker if the script content has not changed or the response is invalid.

### 4.1. register() does not mean always installing a new worker

If an application calls register() multiple times with the same script URL and scope, the browser usually reuses the registration. The browser may check for updates, but if there is no meaningful script change, it does not start a new install cycle.

Do not call register() repeatedly on every component render. Place registration in an appropriate bootstrap path and manage errors centrally.

### 4.2. The updatefound event

When a registration detects a new worker and that worker begins installing, the registration emits updatefound. The application can track the new worker via registration.installing:

~~~js
registration.addEventListener("updatefound", () => {
  const worker = registration.installing;

  if (!worker) return;

  worker.addEventListener("statechange", () => {
    console.log("Worker state:", worker.state);
  });
});
~~~

updatefound signals that a new worker is being installed. It does not mean the update is complete or that the user has switched to the new version.

## 5. How does the browser compare scripts?

The browser re-fetches the worker script and imported scripts according to the update algorithm. If the new script content differs from the installed version under the Service Worker update algorithm's comparison rules, the browser can create a new worker and run install.

In practice, byte-level changes in the main script or related imported scripts can cause the browser to detect an update. Changing only a server timestamp or redeploying identical content does not necessarily create a new version.

Do not rely on a random query parameter on every load to force constant worker updates. That increases requests and can trigger unnecessary updates.

### 5.1. Changing comments can also trigger an update

Because the browser compares script contents, changing comments or whitespace in the script can make the worker count as different. Conversely, modifying resource files that the worker does not import or inspect via related mechanisms may not trigger a worker update.

To release a new application version, maintain a consistent build/deploy pipeline for both the worker script and the assets the worker manages.

### 5.2. Imported scripts

For classic workers, importScripts() loads dependent scripts. For module Service Workers, static imports and the module graph also participate in script loading per browser support.

Changes to imported scripts can cause the browser to detect a worker update. Manage dependencies and cache headers for both the main script and imported files, not just sw.js.

## 6. updateViaCache and the HTTP cache

ServiceWorkerRegistration provides the updateViaCache option to control how the browser uses the HTTP cache when checking the worker script and imported scripts.

Three values:

| Value | Main Service Worker script | Imported scripts |
| --- | --- | --- |
| imports | Does not use HTTP cache for main script during update check; imported scripts may use cache. | May use HTTP cache. |
| all | May use HTTP cache for main script and imported scripts. | May use HTTP cache. |
| none | Bypasses HTTP cache for main script and imported scripts during update check. | Bypasses HTTP cache. |

The default value is imports. This option applies to **update checks**; it does not mean every fetch() performed by the Service Worker at runtime bypasses the HTTP cache.

Example:

~~~js
const registration = await navigator.serviceWorker.register("/sw.js", {
  scope: "/",
  updateViaCache: "none"
});
~~~

### 6.1. Choosing the right updateViaCache

- imports: balanced default; the main script is checked fresh, while imported scripts can use the HTTP cache.
- all: use only when cache headers are understood and a clear invalidation process exists.
- none: useful when you want update checks not to rely on the HTTP cache for dependent scripts as well, though it increases requests to the server.

Do not use none to mask a misconfigured CDN. Configure proper cache headers and verify actual responses.

### 6.2. Cache-Control for the worker script

A common setup is serving the main worker script with Cache-Control: no-cache so the browser can revalidate on update checks. no-cache permits storing the response while requiring validation before reuse; it is not the same as no-store.

Imported scripts need cache policies aligned with updateViaCache. If dependent scripts are cached for too long, the browser may not receive new content as soon as expected.

### 6.3. CDN and deployment order

If a CDN has multiple edges, there can be a window where some users receive the new main worker script while imported scripts or assets are not yet propagated everywhere. Release in a safe order: upload versioned assets first, verify availability, then publish the worker/script referencing the new assets.

Using content-hashed asset filenames keeps content immutable per version and prevents old caches from serving different content under the same filename.

## 7. The install event and precaching

When a new worker is installed, the browser fires the install event. Applications typically use event.waitUntil() to ask the browser to wait for installation work to complete.

Example:

~~~js
const CACHE_NAME = "app-shell-v2";
const APP_SHELL = [
  "/",
  "/offline.html",
  "/styles/app.css",
  "/scripts/app.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(APP_SHELL);
    })
  );
});
~~~

If cache.addAll() fails for a mandatory resource, the Promise rejects and install can fail. The browser will not transition the new worker to active. If an old worker is already active, the old worker keeps serving clients.

### 7.1. waitUntil() is part of the lifecycle

waitUntil() extends event handling until the Promise settles. Without waitUntil() for important asynchronous work, the browser can terminate the worker before the task finishes.

Call waitUntil() synchronously inside the event handler, without waiting for a delay first. For install, resolve only when mandatory resources have been prepared.

### 7.2. Atomic precaching

If a worker needs a minimal set of resources to function, installation should succeed only once that entire set has been cached. This avoids an active new worker missing an essential file.

Do not catch errors and still resolve install if a mandatory asset failed to download. If some resources should be optional, separate them clearly from the mandatory set and handle fallbacks intentionally.

## 8. Install failure and natural rollback

If the install event rejects or a Promise passed to waitUntil() fails, the new worker becomes redundant. The browser keeps the previously active worker if one exists.

This is a key safety property: the version currently serving users is not replaced merely because the new version missed an asset or failed to install.

Flow:

~~~mermaid
flowchart TD
    A["Old worker active"] --> B["Browser finds new script"]
    B --> C["New worker installing"]
    C --> D{"Install and precache succeeded?"}
    D -->| "No" | E["New worker redundant"]
    E --> F["Old worker keeps controlling"]
    D -->| "Yes" | G["New worker installed"]
    G --> H["Wait or transition to activate"]
~~~

### 8.1. Do not delete active caches before install succeeds

Avoid deleting old-version caches inside the install event before the new-version cache is complete. If installation fails after deleting the old cache, the old worker may remain active while missing data it needs to serve offline.

Use a dedicated versioned cache name per release. Create and populate the new cache during install; clean up old caches only during activate when compatibility conditions allow.

### 8.2. Install failures must be observable

Log precache errors and failed resources without logging tokens or sensitive data. Inspect Network for 404s, MIME mismatches, TLS errors, CSP, CORS, or cache errors. A failed worker install may not surface like a normal page error, so monitor registrations and the Console.

## 9. Waiting state: the new worker waits for the old worker

If an active worker exists and still controls clients, a newly installed worker usually transitions to installed and sits waiting in registration.waiting.

The new worker does not yet control clients. The old worker continues handling fetch/message events for pages under its control.

Waiting prevents a tab running old code from suddenly receiving a new worker with incompatible logic or caches.

### 9.1. When does a waiting worker activate?

Typically, the new worker waits until no clients remain controlled by the old worker—for example, when old tabs close or navigate outside scope. Once that condition is met, the browser can activate the new worker.

There is no need to force users to close every tab manually if the application can display an update notice and follow the natural lifecycle. However, a long-lived tab can keep the old worker active for an extended period.

### 9.2. registration.waiting

The page can check:

~~~js
if (registration.waiting) {
  console.log("An update is waiting");
}
~~~

A waiting worker has state "installed". The application can show an "Update now" button if the product wants users to switch versions proactively.

Do not automatically send skipWaiting the moment registration.waiting is seen without evaluating compatibility with current tabs.

## 10. skipWaiting(): bypassing the waiting phase

self.skipWaiting() asks the browser to let a waiting worker skip the waiting period and proceed to activation sooner.

Example:

~~~js
self.addEventListener("install", (event) => {
  event.waitUntil(
    (async () => {
      await precacheRequiredAssets();
      await self.skipWaiting();
    })()
  );
});
~~~

skipWaiting() is not an "update every tab immediately" operation, nor does it automatically reload pages. It affects the worker's lifecycle progression; the new worker still goes through activate.

### 10.1. Risks of automatic skipWaiting

If the new worker activates while old tabs are still running an old JavaScript bundle, those tabs may send requests the new worker does not understand or receive incompatible assets from the new cache.

Example:
- Old tab requests /assets/app-old.js.
- New worker only precached /assets/app-new.js.
- New worker deleted the old cache.
- Old tab keeps running and fails to load old dynamic chunks.

This is a version coordination bug, not just a cache bug.

### 10.2. Only skip waiting when a compatibility strategy exists

skipWaiting can be appropriate when:
- The update fixes a security issue that must be applied quickly.
- Old and new workers and applications are backward-compatible.
- Old caches are retained long enough.
- Clear UX exists to notify users to reload.
- Backend APIs support both old and new client versions during the transition window.

Do not use skipWaiting by default simply because you want new releases to appear quickly.

## 11. clients.claim(): taking control of clients

self.clients.claim() is called by an active worker, typically inside the activate event. It asks the new worker to claim eligible in-scope clients, including pages loaded earlier that were not yet controlled by a worker.

Example:

~~~js
self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});
~~~

When a page's controller changes, the page can receive a controllerchange event.

### 11.1. clients.claim() does not skip waiting

clients.claim() and skipWaiting() solve two different problems:

- skipWaiting(): lets a waiting worker proceed to activation without waiting for old clients to finish.
- clients.claim(): an already-active worker takes control of eligible in-scope clients.

clients.claim() does not activate a waiting worker on its own. If a worker is not yet active, calling claim does not replace the activation step.

### 11.2. claim can change the controller of open pages

When a new worker claims clients, pages can receive controllerchange. If the application is incompatible with the new worker, changing the controller mid-session can cause errors.

Use claim when the page and worker share a compatible protocol. On first install, claim helps the current page become controlled right away without waiting for the next navigation.

## 12. Distinguishing skipWaiting and clients.claim

| Mechanism | Phase | Goal | Effect |
| --- | --- | --- | --- |
| skipWaiting() | Waiting/install lifecycle worker | Skip the waiting period to proceed to activate | New worker can activate while old clients are still open. |
| clients.claim() | Active worker | Take control of in-scope clients | Clients can fire controllerchange. |

Both can be used in the same release, provided their combined effect is understood. skipWaiting does not automatically claim every tab; clients.claim does not automatically bypass an old worker still controlling clients.

### 12.1. Example user-triggered update flow

Worker:

~~~js
self.addEventListener("message", (event) => {
  if (event.data?.type === "SKIP_WAITING") {
    event.waitUntil(self.skipWaiting());
  }
});
~~~

Page:

~~~js
if (registration.waiting) {
  showUpdateButton(() => {
    registration.waiting.postMessage({
      type: "SKIP_WAITING"
    });
  });
}
~~~

The new worker can activate after receiving the message. The page should listen for controllerchange and perform a controlled reload if the application needs to sync its bundle with the new worker.

## 13. The activate event and migrations

When the new worker is allowed to become active, the browser fires the activate event. This is typically used to:
- Prepare new storage schemas or metadata.
- Clean up old caches if no clients still depend on them.
- Set up required state for the new worker.
- Claim clients if the strategy calls for it.

Example cache cleanup in a strategy **without forcing skipWaiting**, where the old worker has yielded per the normal lifecycle:

~~~js
const CACHE_NAME = "app-shell-v3";

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      const names = await caches.keys();

      await Promise.all(
        names
          .filter((name) =>
            name.startsWith("app-shell-") && name !== CACHE_NAME
          )
          .map((name) => caches.delete(name))
      );
    })()
  );
});
~~~

This cleanup assumes the cache prefix belongs solely to the application and the new worker activated after waiting normally. If using skipWaiting while old tabs remain open, do not mechanically delete old caches.

### 13.1. activate also needs waitUntil()

If cleanup or migration is a prerequisite for the worker to function properly, pass the Promise to event.waitUntil(). The browser will wait for that task during the lifecycle event.

Do not run asynchronous migrations outside waitUntil() and assume the worker will stay alive until completion. The browser can stop the worker once the event finishes.

### 13.2. Data migrations require compatibility

When changing an IndexedDB schema, use version upgrade transactions and handle old tabs holding open database connections. Multiple tabs can cause an upgrade to become blocked until old connections close.

Do not delete the database just to force a new schema if unsynced user data remains. Design migrations with appropriate backup/rollback and verify compatibility between old code and the new schema.

## 14. Multi-tab: multiple pages may use different workers during an update

An origin can have multiple open tabs. They may all be controlled by the old worker. A new worker may have finished installing and be waiting.

Example:

~~~text
Tab A ─┐
Tab B ─┼── Worker v1 is active
Tab C ─┘

Worker v2 has finished installing
Worker v2 is waiting
~~~

When Tab A closes while Tabs B and C remain open and controlled by v1, worker v2 may continue waiting.

### 14.1. One tab should not assume all tabs have reloaded

If one tab chooses "Update now", other tabs may still be running the old bundle. When the new worker activates/claims, those tabs may switch controllers while their JavaScript state remains the old version.

Consider notifying tabs via BroadcastChannel or an equivalent mechanism, without treating messages as security proof. Each tab must handle controllerchange and reload or transition state according to design.

### 14.2. Notifying all tabs of an update

You can use BroadcastChannel to broadcast update status:

~~~js
const channel = new BroadcastChannel("app-update");

channel.postMessage({
  type: "UPDATE_AVAILABLE",
  version: "v3"
});
~~~

Other tabs listen:

~~~js
channel.addEventListener("message", (event) => {
  if (event.data?.type === "UPDATE_AVAILABLE") {
    showUpdateNotice();
  }
});
~~~

The version information here serves UX. Do not use messages from other tabs to grant permissions or authenticate users.

## 15. Cache versioning and compatibility

Cache Storage does not inherently know which cache is newest in business terms. The application needs versioned cache names:

~~~js
const STATIC_CACHE = "static-v7";
const RUNTIME_CACHE = "runtime-v7";
~~~

The new worker can precache resources into the new cache version. The old worker continues using the old cache version until it is no longer active or has no clients under the normal lifecycle.

### 15.1. Do not use one cache name across every release

If a new worker overwrites resources in a cache still used by the old worker, old tabs may receive assets mismatched with the bundle they loaded. Use separate cache versions to avoid uncontrolled overwrites.

### 15.2. Retain old caches while old clients exist

If using skipWaiting, old clients may still exist after the new worker activates. Retain old caches until no clients need them, or ensure the new worker can serve both old and new asset versions.

A simpler approach is not forcing skipWaiting, letting the new worker wait for old clients to finish before activating and cleaning up old caches in activate.

### 15.3. Runtime caches need their own policy

Do not delete runtime caches containing user data or important offline responses merely because the static asset version changed. Distinguish:
- App shell that can be re-downloaded.
- Runtime resource caches that can be regenerated.
- User data caches requiring retention/authorization.
- Unsynced offline changes that must be preserved or backed up.

## 16. Compatibility across HTML, JavaScript, worker, and API

A Service Worker update does not happen in isolation. A release can change:
- HTML shell.
- JavaScript bundles and dynamic chunks.
- CSS/fonts/images.
- Cache keys and routing.
- IndexedDB schema.
- API contracts.
- Background sync or push message formats.

If the new worker activates before the CDN has all assets, or if the backend API dropped a field an old client needs, the application can break.

Safe strategy:
1. Publish hashed assets first.
2. Ensure old assets continue serving during the transition window.
3. Deploy backend changes compatible with both old and new clients.
4. Publish the worker referencing the new assets.
5. Monitor install/activate and fetch errors.
6. Clean up old assets only when no clients need them.

### 16.1. API backward compatibility

The backend often needs to support multiple concurrent frontend versions for a period. A Service Worker may wait a long time if old tabs stay open all day; do not assume all clients upgrade simultaneously.

Version APIs or payloads when making breaking changes and plan deprecation. Do not use a worker update to force an old client to send data in a new schema without migration.

## 17. controllerchange and controlled reloads

The page can listen for controllerchange when the worker controlling the page changes:

~~~js
let refreshing = false;

navigator.serviceWorker.addEventListener("controllerchange", () => {
  if (refreshing) return;
  refreshing = true;
  window.location.reload();
});
~~~

This is a common pattern when an application wants to reload bundles to sync with the new worker. However, automatic reloads can discard unsaved forms or interrupt ongoing operations.

### 17.1. Reload only when appropriate

- If there is unsaved form data, save a draft or ask the user first.
- If the update was user-accepted, display status and reload at the right time.
- Prevent reload loops with a flag.
- Distinguish first install from updates replacing an old controller.
- Verify the page is not already on a compatible bundle version.

Do not unconditionally reload on every controllerchange if the application has multiple routes or long-running workflows.

### 17.2. controllerchange is not updatefound

- updatefound: registration starts installing a new worker.
- statechange: the state of a ServiceWorker object changes.
- controllerchange: the controller of the current page changes.

These three events have different timings and meanings. Use the right event for the corresponding UI.

## 18. Update notification UX

An update UI can reflect the following states:

| State | UI action |
| --- | --- |
| Checking | No need to interrupt the user. |
| Downloading/installing new worker | Continue using the current version. |
| New worker waiting | Display an "Update available" notice. |
| User chooses to update | Send a message to the waiting worker to request skipWaiting if policy permits. |
| Controller changed | Save necessary state and reload or transition. |
| Install failed | Keep current version, log the error, and retry on the next update check. |

Do not show an update prompt on every page load when no worker is waiting. Avoid forcing reloads mid-checkout, mid-input, or mid-upload.

### 18.1. Notification content

The notice should state:
- A new version is available.
- The benefit or reason for updating.
- Whether updating will reload the page.
- Whether the user can continue later or needs to update now.

Do not use misleading UI or spoof operating system prompts. Update UI belongs to the application and must be accessible by keyboard/screen reader.

## 19. Integration example: registering and tracking updates

Page-side example:

~~~js
async function registerAppWorker() {
  if (!("serviceWorker" in navigator) || !window.isSecureContext) {
    return null;
  }

  const registration = await navigator.serviceWorker.register("/sw.js", {
    scope: "/",
    updateViaCache: "imports"
  });

  registration.addEventListener("updatefound", () => {
    const installing = registration.installing;
    if (!installing) return;

    installing.addEventListener("statechange", () => {
      if (
        installing.state === "installed" &&
        navigator.serviceWorker.controller
      ) {
        showUpdateAvailable();
      }
    });
  });

  if (registration.waiting && navigator.serviceWorker.controller) {
    showUpdateAvailable();
  }

  return registration;
}
~~~

In this example, showUpdateAvailable() is an application UI function. Only show the update notice when a new worker is waiting and the page already had a previous controller. First install may not need a prompt.

### 19.1. Handling the update button

~~~js
function activateWaitingWorker(registration) {
  const waiting = registration.waiting;
  if (!waiting) return;

  waiting.postMessage({
    type: "SKIP_WAITING"
  });
}
~~~

The worker needs a listener for that message type and should call skipWaiting only per release policy:

~~~js
self.addEventListener("message", (event) => {
  if (event.data?.type === "SKIP_WAITING") {
    event.waitUntil(self.skipWaiting());
  }
});
~~~

Do not accept arbitrary messages and call skipWaiting. Validate the schema and message type, and keep in mind that a message from a same-origin page is still a lifecycle request rather than a security decision.

### 19.2. Listening for controllerchange once

~~~js
let reloadPending = false;

navigator.serviceWorker.addEventListener("controllerchange", () => {
  if (reloadPending) return;
  reloadPending = true;

  if (hasUnsavedWork()) {
    showReloadWhenReadyNotice();
    return;
  }

  window.location.reload();
});
~~~

This example illustrates the concept. hasUnsavedWork() and showReloadWhenReadyNotice() represent product logic; ensure that when the user chooses to reload, the application does so exactly once and does not discard unsaved data.

## 20. Rollback and handling faulty workers

There are two distinct scenarios:

**New worker fails to install:** the browser does not activate that worker; the old worker stays active. This is the natural rollback of the installation phase.

**New worker activated with a bug:** the browser does not automatically revert to the old worker merely because the app detects a runtime bug. You must release a new fixed worker version or execute a server/CDN rollback procedure so the browser receives a different script.

### 20.1. Rollback after activation

Handling procedure:
1. Halt the rollout of faulty assets/backend if possible.
2. Restore a known-good worker script or publish a hotfix release.
3. Ensure the new script content differs from the installed version so the update algorithm recognizes it.
4. Verify asset, cache, and API compatibility.
5. Monitor registration updates and install/activate rates.
6. Preserve user data caches needed for recovery.

Do not assume simply replacing the file on the server immediately swaps the worker in every browser; update checks and cache policies still govern when the new version is received.

### 20.2. unregister is not an instant rollback

registration.unregister() requests unregistration. It does not mean every open tab immediately loses its controller or that all Cache Storage is deleted. Controlled clients can remain affected until tab lifecycles change.

Unregistering also does not automatically clear caches. If caches need cleanup, perform it explicitly within a defined namespace and do not delete unsynced user data.

## 21. Update checks and release strategy

A safe release workflow can include:

1. Build the worker and versioned/hashed assets.
2. Upload new assets first.
3. Verify the CDN has propagated the assets.
4. Update the worker script to reference the new assets.
5. Keep old assets during the compatibility window.
6. Monitor updatefound, install failures, and activation.
7. Clean up old caches only when old clients no longer need them.
8. Observe fetch, offline, and API errors during rollout.

Do not cache the worker script indefinitely. Set Cache-Control and updateViaCache purposefully. Nor should you force continuous browser updates with random query strings.

### 21.1. Canary and staged rollouts

For large applications, you can roll out workers/assets by user cohort or region if infrastructure supports it. Monitor:
- Install success rate.
- Long-lived waiting worker rate.
- Activate and controllerchange rates.
- Post-update asset load errors.
- IndexedDB migration errors.
- API errors caused by client/server version mismatches.
- Reload rates and interrupted sessions.

Do not include tokens or unnecessary personal information in telemetry data.

### 21.2. Protecting the worker release path

A new worker can handle requests, read/write caches, and receive messages within its scope. Therefore, write access to the worker script or assets the worker trusts is a critical part of the software supply chain.

- Deploy the worker only from controlled pipelines and release accounts.
- Protect CDNs, object storage, and write permissions on the worker script path.
- Serve the script over HTTPS and check endpoint certificates/redirects.
- Avoid importing runtime scripts from unnecessary third-party hosts.
- Audit dependencies and build artifacts before release.
- Use an appropriate CSP worker-src on documents to restrict worker creation sources; understand CSP does not replace script deployment access control.
- Do not embed tokens, private keys, or secret configurations inside the worker bundle.

If the worker script is replaced with malicious content, the browser can install and run it as a legitimate origin update. Protect write access and release workflows just like critical backend code.

## 22. DevTools: observing the update lifecycle

In Chrome/Chromium DevTools, the Application panel usually has a Service Workers section. There you can observe:
- Script URL and scope.
- Worker state.
- Registration's active/waiting/installing workers.
- Page controller.
- Update, Skip waiting, Stop, or Unregister buttons depending on DevTools version.

The Network panel helps inspect worker script fetches, response statuses, cache behavior, and precached assets. Console can display install, activate, waitUntil, or fetch handler errors.

Tab and button names vary by browser/version. Do not rely on a DevTools button as a substitute for understanding the real lifecycle.

### 22.1. Enabling Update on reload

DevTools may provide an Update on reload option. When enabled, the browser can check and activate a new worker in a debugging-friendly way, typically altering normal waiting behavior.

Use it for quick lab testing. Do not infer that production automatically skips waiting just because this option is enabled in DevTools.

### 22.2. Checking which worker controls the page

In the Console:

~~~js
console.log({
  controller: navigator.serviceWorker.controller?.scriptURL,
  ready: (await navigator.serviceWorker.ready).active?.scriptURL
});
~~~

controller reflects the worker currently controlling the page. registration.active/ready.active shows the registration's active worker. They can differ at certain moments, especially right after page load or when a registration has just changed.

## 23. Practice A — Observing first install and update

Create an HTTPS lab app with a simple worker:

~~~js
self.addEventListener("install", (event) => {
  console.log("install v1");
});

self.addEventListener("activate", (event) => {
  console.log("activate v1");
});
~~~

Register the worker, reload the page, and observe Application → Service Workers. Then change the log message to v2, save the script, and call registration.update().

Record:
- Does updatefound fire?
- Does the new worker go from installing to installed?
- Is there an active old worker?
- Does registration.waiting hold the new worker?
- If you close the old tab or navigate outside scope, does the new worker activate?

Use a test origin and do not perform tests on production applications.

## 24. Practice B — Failed install and the old worker

Create an active v1 worker. Then publish v2 precaching a file guaranteed to return 404:

~~~js
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open("lab-v2").then((cache) => {
      return cache.addAll([
        "/index.html",
        "/missing-required-asset.js"
      ]);
    })
  );
});
~~~

Run an update check and observe v2's state. Verify:
- v2 does not become active.
- Worker v1 continues controlling clients.
- Precache errors appear in Console/Network.
- After fixing the asset and publishing a new script, the browser can retry the update.

Do not delete the v1 cache while testing the failed install.

## 25. Practice C — Waiting, skipWaiting, and clients.claim

Open two same-origin tabs controlled by worker v1. Publish worker v2 without calling skipWaiting.

Observe v2 in waiting. Then add a message handler for SKIP_WAITING and call self.skipWaiting() when the user clicks an update button.

Try adding clients.claim() in activate. Observe controllerchange in both tabs.

Note the differences:
- skipWaiting allows v2 to activate even while old tabs remain open.
- clients.claim lets v2 take over in-scope clients once active.
- controllerchange notifies each tab that its controller changed.
- Automatic reloads can discard unsaved forms if appropriate UX is missing.

## 26. Practice D — Cache versioning and multi-tab compatibility

Create two app shell versions:
- v1 uses cache app-shell-v1 and bundle app-v1.js.
- v2 uses cache app-shell-v2 and bundle app-v2.js.

Open a tab running v1, then release v2. Test two strategies:
1. Leave v2 waiting until the v1 tab closes.
2. Use skipWaiting and clients.claim while the v1 tab stays open.

Observe asset requests, which caches get deleted, and whether the v1 tab can still load dynamic chunks. Fix the strategy by retaining old caches or ensuring backward compatibility. Use test data, not a production profile.

## 27. Update lifecycle review checklist

- [ ] Register workers only in a secure context and supporting browser.
- [ ] Worker script is same-origin and scope matches requirements.
- [ ] Default scope and Service-Worker-Allowed are understood if scope is widened.
- [ ] Distinguish registration.installing, waiting, active from ServiceWorker.state.
- [ ] Listen to updatefound and statechange for the right purpose.
- [ ] Use registration.update() intentionally; do not poll too frequently.
- [ ] Set appropriate Cache-Control for the main worker script and imported scripts.
- [ ] Choose updateViaCache (imports/all/none) based on caching strategy.
- [ ] Do not rely on random query strings to force updates.
- [ ] Use the install event and waitUntil() for mandatory precaching.
- [ ] Keep the old worker and old cache operational if install fails.
- [ ] Do not delete old caches during install before the new worker is ready.
- [ ] Understand the new worker may wait while the old worker still has clients.
- [ ] Do not call skipWaiting automatically without a compatibility strategy.
- [ ] Distinguish skipWaiting() and clients.claim().
- [ ] Handle controllerchange and controlled reloads.
- [ ] Protect unsaved forms/drafts before reloading.
- [ ] Version caches and asset filenames.
- [ ] Retain old assets while old clients might still need them.
- [ ] Do not delete runtime caches or user data merely because the static cache version changed.
- [ ] IndexedDB migrations handle old connections and unsynced data.
- [ ] Backend API is compatible with multiple client versions during rollout.
- [ ] Have a rollback plan after a worker activates.
- [ ] Understand unregister does not automatically delete caches or immediately alter all tabs.
- [ ] Test multiple tabs, browsers/versions, and offline mode in DevTools.
- [ ] Update telemetry does not contain tokens or unnecessary PII.

## 28. Common misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "Editing sw.js updates every tab immediately." | **False** | The browser requires update check, install, and activate per lifecycle. |
| "Calling register() always creates a new worker." | **False** | The browser can reuse the registration and installs only when the script changes. |
| "update() forces the browser to install any content." | **False** | It requests a check; the script must be different and valid. |
| "An installed worker means it controls the page." | **False** | Installed may be waiting; controller is a separate client state. |
| "A new worker always activates right after install." | **False** | It may wait until the old worker no longer controls clients. |
| "skipWaiting() reloads all tabs automatically." | **False** | It skips the waiting phase; it does not reload pages itself. |
| "clients.claim() skips waiting." | **False** | claim applies only once the worker is already active. |
| "skipWaiting and clients.claim are the same API." | **False** | One changes activation progression; the other claims client control. |
| "If install fails, the old worker gets replaced." | **False** | The failed new worker becomes redundant; the old worker stays active. |
| "Old caches can be deleted during install." | **False** | The new install may fail, leaving the old worker missing required caches. |
| "activate is always safe for deleting all caches." | **False** | With skipWaiting, old tabs may still be open and need old caches. |
| "updateViaCache controls all runtime fetches." | **False** | It controls HTTP caching when checking worker/imported scripts. |
| "no-cache means do not store in cache." | **False** | no-cache permits storing but requires revalidation; no-store forbids storing in HTTP caching. |
| "unregister deletes Cache Storage." | **False** | Unregistering and deleting caches are separate actions. |
| "The worker stays running in memory forever." | **False** | The browser can stop and restart workers per event. |
| "controllerchange means updatefound." | **False** | One reports a new worker was detected; the other reports the page's controller changed. |
| "Every tab always runs the same JS and worker version." | **False** | Old tabs may run old bundles while registration has a waiting/active new worker. |
| "Rollback after activate happens automatically." | **False** | A different script or controlled rollback process must be deployed. |

## 29. Summary

The update lifecycle coordinates how the browser detects, installs, and activates a new Service Worker version. The browser does not swap an active worker simply because a new file exists on the server: it must check the script, create a new worker, complete install successfully, and only then transition to waiting or activate. If install fails, the old worker continues serving.

skipWaiting() and clients.claim() are two distinct tools. skipWaiting lets a waiting worker proceed to activate early; clients.claim lets an active worker take over in-scope clients. Combining them enables fast updates, yet can also switch the controller mid-session for tabs running old bundles. Cache versioning, asset/API compatibility, and controlled reload UX are essential prerequisites.

Three principles to remember:

1. **Atomic installation:** precache mandatory resources during install with waitUntil(); let the new worker advance only when installation succeeds and preserve the old worker on errors.
2. **Intentional version transitions:** understand waiting, skipWaiting, clients.claim, and controllerchange; do not force updates without evaluating open tabs.
3. **Preserve rollout compatibility:** version caches/assets, retain old resources while old clients use them, migrate data safely, and support multi-version APIs.

When reviewing a Service Worker release, ask: **has the browser detected the new script, what state is the new worker in, did install finish all precaching, does the old worker still have clients, are skipWaiting/clients.claim used, can old tabs still load required assets/caches, and how will rollback after activation work?** Clearly answering these questions lets you update applications without disrupting user data or sessions.
