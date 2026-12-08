# Storage quota: storage limits, eviction, and site data deletion

## 1. What is storage quota?

Browsers allow websites to store data in many places: IndexedDB, Cache API, Origin Private File System (OPFS), Web Storage, and cookies. Data can serve offline functionality, save drafts, cache resources, sync tasks, or retain UI state.

However, device storage is finite. Browsers must decide how much storage each origin may use, when to reject additional writes, and which data can be deleted when the device runs low on space. This limiting mechanism is broadly called **storage quota**.

Quota is not a fixed number applicable to every browser. Limits depend on the browser, operating system, available free disk space, private browsing mode, storage type, app installation status, and browser data management policies. Applications must check approximate capacity, handle quota-exceeded errors, and have a data cleanup strategy.

This lesson belongs to the **Storage** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module analyzes security boundaries between the browser, origins, cookies, and web applications, while practicing Same-Origin Policy, CORS, XSS, CSRF, CSP, Trusted Types, and security headers. This lesson focuses on quotas and eviction, interactions between cookies and storage areas, `Clear-Site-Data`, and deleting site data on logout or for privacy handling.

### Learning objectives

After this lesson, learners will be able to:

1. Explain storage quota, usage, and eviction in the browser.
2. Use `StorageManager.estimate()`, `persist()`, and `persisted()` when supported by the browser.
3. Distinguish best-effort storage from persistent storage.
4. Recognize `QuotaExceededError` and design handling when writes fail.
5. Distinguish cookies from `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, and OPFS.
6. Understand why cookies should not be treated as part of Web Storage quota.
7. Explain data scope by origin, browsing context, and storage partitioning.
8. Use `Clear-Site-Data` to ask the browser to clear cache, cookies, or storage by directive.
9. Distinguish client-side browser data deletion from server-side session/token revocation.
10. Guide users through manual site data deletion and verify via DevTools.
11. Plan safe retention, cleanup, logout, and data recovery.

## 2. Where do browsers store data?

Each storage API has its own model, lifecycle, and limits. You should not lump everything together as a single "website database".

| Mechanism | Commonly stored data | Characteristics |
| --- | --- | --- |
| Cookies | Session identifiers, small preferences, request metadata | Browser may automatically attach cookies to matching requests; has separate size and count limits. |
| localStorage | String key/value pairs | Synchronous, persists across page loads, separate browser-defined limit. |
| sessionStorage | String key/value pairs | Bound to origin and page session/browsing context; typically lost when tab session ends. |
| IndexedDB | Object stores, records, blobs, application data | Asynchronous, suited for structured data and larger capacities than Web Storage. |
| Cache Storage | Request/Response cache | Commonly used with service workers and offline support. |
| OPFS | Origin-private files | Stores large files/byte data in the Origin Private File System. |
| HTTP cache | Resource responses per HTTP caching rules | Managed by the browser according to cache headers and internal policies. |

These stores do not share the same quota or eviction behavior. Browsers may use a common quota manager for several storage types, but exact calculations and limits are implementation-specific.

### 2.1. Cookies are not Web Storage

Cookies are an HTTP state mechanism with their own rules. Browsers may automatically attach cookies to requests based on domain, path, `Secure`, `SameSite`, and other conditions.

Web Storage and IndexedDB are read/written by JavaScript via dedicated APIs. Cookies can be read via `document.cookie` unless marked `HttpOnly`; `HttpOnly` cookies are hidden from JavaScript.

Do not use cookies to store large data or cache application data. Cookies are sent with matching requests, increasing request size and creating data exposure risks if misconfigured.

### 2.2. Storage quota is not a single limit for every API

`localStorage` has its own limit and synchronous operations. Cookies are limited by per-cookie size, count, and browser policies. IndexedDB, Cache Storage, and OPFS are typically governed by the browser's quota manager.

Therefore, `StorageManager.estimate()` is not an exact predictor of how many bytes can be written to every API. Check target browser quotas and handle errors directly at the API performing the write.

## 3. Origin and storage scope

Many web stores are isolated by origin. An origin consists of scheme, host, and port.

Example:

~~~text
https://app.example.test
https://admin.example.test
http://app.example.test
https://app.example.test:8443
~~~

These addresses are different origins. `localStorage` or IndexedDB data from one origin is not automatically shared with another origin.

### 3.1. Same-origin does not mean same-site

Origin and site are two distinct concepts. `SameSite` cookies rely on the concept of site; `localStorage` and IndexedDB are typically bound to origin. Two subdomains can be same-site yet cross-origin.

Do not infer that cookies and IndexedDB share the exact same scope simply because they sit under a common parent domain.

### 3.2. Storage partitioning

Modern browsers can partition certain state by top-level site to reduce cross-site tracking. In that case, the same origin embedded in two different top-level websites may receive different storage partitions.

Exact scope depends on browser and API. Do not assume a third-party iframe always sees the same `localStorage`, cookies, or cache as when opening that origin in a top-level tab.

### 3.3. Origin is not an account boundary

Two users logging into the same origin may share that origin's `localStorage`/IndexedDB within the same browser profile. The application must separate data by user/tenant itself and clear or switch namespaces on logout/account switching.

Do not rely on origin to isolate data between accounts sharing a device.

## 4. StorageManager API

`StorageManager` is accessed via:

~~~js
navigator.storage
~~~

Key methods:

| API | Role |
| --- | --- |
| estimate() | Estimates usage and quota. |
| persist() | Requests the browser to grant persistent storage for the origin. |
| persisted() | Checks whether the origin currently has persistent storage. |

Not all browsers support every method equally. Use feature detection and error handling.

~~~js
if (navigator.storage) {
  console.log("StorageManager is supported");
} else {
  console.log("Browser does not support StorageManager");
}
~~~

`StorageManager` does not grant permission to arbitrarily increase storage capacity. The browser still controls quotas and decides based on device/policy.

## 5. Reading usage and quota with estimate()

API:

~~~js
const estimate = await navigator.storage.estimate();

console.log({
  usage: estimate.usage,
  quota: estimate.quota,
  usageDetails: estimate.usageDetails
});
~~~

Common fields:

- `usage`: estimated number of bytes currently used within the storage scope reported by the browser.
- `quota`: estimated current maximum limit.
- `usageDetails`: breakdown by storage type if provided by the browser.

Values are estimates, not guarantees. Browsers may round or reduce precision to mitigate fingerprinting. `usageDetails` may be absent or structured differently across browsers.

### 5.1. Calculating approximate remaining space

~~~js
async function getStorageCapacity() {
  if (!navigator.storage?.estimate) {
    return null;
  }

  const { usage = 0, quota = 0 } =
    await navigator.storage.estimate();

  return {
    usage,
    quota,
    remaining: Math.max(0, quota - usage),
    usageRatio: quota > 0 ? usage / quota : null
  };
}
~~~

`remaining` is merely a subtraction from the estimate at the moment of the call. While the application runs, other tabs or workers can write data, the browser can adjust quota, and APIs can enforce separate limits. Do not treat this number as a guarantee that the next write will succeed.

### 5.2. Displaying storage capacity to users

If an app allows offline downloads, you can show approximate usage so users can manage data. Avoid displaying quota as a fixed browser limit or promising users an exact number of remaining bytes.

If `estimate` is unavailable, the UI should hide detailed numbers or show only general storage status.

## 6. Quotas differ across browsers and devices

There is no universal quota number for every origin. Browsers may calculate it based on:

- Remaining free space on the device.
- Total disk space the browser is permitted to use.
- Size of the profile or storage partition.
- Storage API type.
- Private/incognito mode.
- User engagement level or app installation status.
- Policies of the browser, operating system, or administrator.

A website may store more data on desktop than on mobile. Even with the same browser, a device nearly out of disk space can have a different quota.

Do not hardcode "every browser gives 5 GB" or similar values. Use `estimate` when available and handle `QuotaExceededError`.

### 6.1. Estimate is not an exact measurement

Browsers may round `usage`/`quota`, omit certain storage types from `usageDetails`, or calculate by partition. Results are only for planning and UX. Do not use them to prove data was fully saved or to make access control decisions.

### 6.2. Private browsing

In private/incognito mode, storage may be capped, kept in temporary areas, or wiped when the private session ends. Persistent storage may be denied or behave differently than in a normal profile.

Do not assume offline data will survive after the user closes a private window. For important data, sync to the server and clearly communicate local storage status.

## 7. Best-effort storage and eviction

By default, most web storage operates under a **best-effort** model. The browser tries to keep data, but may delete it when disk space runs low or per storage management policies.

Eviction is the process by which the browser reclaims stored data to free space. Browsers can delete data for an origin or storage bucket according to internal policies.

Contributing factors can include:

- Storage pressure on the device.
- Origins rarely used recently.
- Private browsing mode or temporary data.
- Browser eviction rules.
- Specific storage partitions or buckets.

Do not rely on a specific eviction algorithm unless the browser guarantees it. Applications must be prepared for caches or local data disappearing.

### 7.1. Caches may be cleared before critical data

Data in Cache Storage can usually be reconstructed from the server. If the cache is evicted, the app should re-fetch resources when online.

IndexedDB may hold user-created offline data. If this data cannot be reconstructed, consider server synchronization, export/backup, and persistent storage.

Classifying data by reconstructibility helps decide what can be cleaned up first.

### 7.2. Eviction is not logout

The browser deleting storage due to quota does not mean the server has revoked the session. Cookies may still exist while IndexedDB is deleted, or vice versa. Applications must handle out-of-sync states between stores.

Do not assume the user is logged out just because cache disappeared or IndexedDB is empty.

## 8. Requesting persistent storage with persist()

An application can ask the browser to mark the origin's storage as persistent:

~~~js
const granted = await navigator.storage.persist();
console.log("Persistent storage:", granted);
~~~

If it returns `true`, the browser indicates storage has been granted persistent mode under supported mechanisms. This helps reduce the risk of automatic browser eviction under storage pressure.

However, persistent does not mean immortal data. Users can still clear site data, uninstall apps/profiles, or reset browsers or devices. Browsers and operating systems still retain authority to manage storage in exceptional cases.

### 8.1. The browser decides whether to grant it

`persist()` is not a mandatory dialog and is not guaranteed to return `true`. Browsers may base decisions on engagement, PWA installation, bookmarks, usage frequency, or other heuristics.

Do not call `persist()` repeatedly to force the browser to grant permission. Request it only when the app has a clear justification, such as user-created offline data that is hard to recover.

### 8.2. Checking persistent status

~~~js
const isPersistent = await navigator.storage.persisted();
console.log(isPersistent);
~~~

`persisted()` answers whether the origin currently has persistent storage. It does not check whether individual records are intact, synced to the server, or readable.

### 8.3. Persistent storage can still be deleted by the user

Users who explicitly select "Clear site data" or delete website data in browser settings can still delete persistent data. This is user control over data; applications must not attempt to resist deletion.

## 9. Writing data and handling QuotaExceededError

Do not merely check `estimate` and assume a write will succeed. Quota can change between measurement and writing, and APIs can enforce separate limits.

IndexedDB write example:

~~~js
function saveRecord(store, record) {
  return new Promise((resolve, reject) => {
    const request = store.put(record);

    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

try {
  await saveRecord(store, largeRecord);
} catch (error) {
  if (error?.name === "QuotaExceededError") {
    // Clean up rebuildable cache, then let the user retry.
  } else {
    throw error;
  }
}
~~~

In IndexedDB, errors can occur at the request or transaction level. Listen to `transaction.onerror`/`abort` and ensure proper rollback/cleanup; the example above only illustrates classifying errors at the request level.

### 9.1. Strategy when quota is exhausted

A practical strategy:

1. Identify which data is rebuildable.
2. Delete old caches or expired offline downloads.
3. Preserve unsynced user data.
4. Retry the write in a new transaction.
5. If it still fails, report insufficient storage.
6. Provide options to delete offline data or free space.
7. Sync critical data before deleting.

Do not automatically wipe all of IndexedDB just to write a single new file. Doing so can destroy drafts or unsynced work.

### 9.2. Do not delete data inside an aborted transaction

When an IndexedDB transaction aborts due to quota, do not continue using that transaction to clean up caches or retry writes. Finish handling the transaction, perform cleanup in a new transaction, and apply bounded retries.

Avoid infinite retry loops; if quota remains insufficient, stop and ask the user how to free space.

## 10. localStorage and sessionStorage have separate limits

Web Storage provides string key/value storage:

~~~js
localStorage.setItem("theme", "dark");
sessionStorage.setItem("draft-step", "2");
~~~

These APIs are synchronous. Writing large amounts of data can block the main thread and slow down the UI.

Web Storage quotas and limits are typically managed separately from IndexedDB/Cache/OPFS. Do not assume `estimate()` accurately reflects `localStorage` write capacity. Always catch errors on `setItem`:

~~~js
try {
  localStorage.setItem("preferences", JSON.stringify(preferences));
} catch (error) {
  if (error?.name === "QuotaExceededError") {
    showStorageLimitMessage();
  } else {
    throw error;
  }
}
~~~

### 10.1. Do not store large data or secrets in localStorage

`localStorage` has no `HttpOnly`; same-origin JavaScript can read the data. If the app has XSS, malicious scripts can steal stored tokens or data.

Do not store long-lived access tokens, refresh tokens, or session secrets in `localStorage` merely for convenience. Prefer `HttpOnly`/`Secure`/`SameSite` cookies for sessions when suited to the architecture, combined with CSRF defenses and XSS controls.

### 10.2. sessionStorage is not secret memory

`sessionStorage` has a lifecycle tied to the page session/browsing context, yet same-origin JavaScript can still read it. Do not use it as a secret vault against XSS. When a tab closes, data is typically discarded, though browser session restore and implementation behaviors can affect lifecycle details.

## 11. IndexedDB, Cache Storage, and OPFS

These APIs are typically used for larger data:

- IndexedDB: records, object stores, indexes, transactions, and structured data.
- Cache Storage: stores Request/Response pairs, typically serving offline/PWA features.
- OPFS: origin-private files and byte data, useful for file processing or large datasets.

These stores are generally subject to browser quota management. Applications should have cache cleanup and user data sync strategies before quota runs out.

### 11.1. Cache Storage is rebuildable

The Cache API typically stores reloadable assets. When cleaning up caches, respect service worker versioning and avoid deleting caches currently in use by the active worker if the app relies on them.

Example listing caches:

~~~js
const cacheNames = await caches.keys();
console.log(cacheNames);
~~~

Deleting a cache by known name:

~~~js
await caches.delete("static-assets-v3");
~~~

Do not blindly delete all caches if multiple same-origin apps or service workers use different caches. Design cache names with namespaces and versions.

### 11.2. OPFS and user files

OPFS is suitable for origin-private file data, yet files remain subject to quota and can be deleted by users or browser policies. If files are user-created content, provide export/sync before cleanup.

Do not confuse OPFS with arbitrary OS file directories; web applications only access a sandboxed area through the API.

## 12. Cookies and quotas: two different management systems

Cookies have separate limits and are managed by the browser in the cookie store. `StorageManager.estimate()` is not a tool to measure cookie capacity or predict how many cookies can still be created.

Key attributes:

- `Domain` and `Path`: define the requests/hosts/paths to which the cookie applies.
- `Secure`: only sent over secure transport per cookie rules.
- `HttpOnly`: prevents JavaScript from reading the cookie via `document.cookie`.
- `SameSite`: controls certain cross-site cookie-sending contexts.
- `Max-Age`/`Expires`: cookie retention lifetime.
- `Partitioned`: partitioned cookies in supporting browsers, often called CHIPS.

### 12.1. Cookies are automatically sent with requests

Unlike `localStorage`, matching cookies can be automatically attached by the browser to HTTP requests. This makes cookies useful for sessions, while also creating CSRF risk if state-changing requests are unprotected.

Do not put large data into cookies. Every matching request can carry the cookie, consuming bandwidth and header limits.

### 12.2. Deleting cookies requires matching scope

To delete a cookie via a `Set-Cookie` response, the server must send the same name and matching `Domain`/`Path` scope, setting `Max-Age=0` or `Expires` in the past.

Host-only cookie example:

~~~http
Set-Cookie: session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

If the original cookie was created with `Domain=.example.test` or a different `Path`, the deletion response must match that scope. Host-only cookies and domain-scoped cookies are not identical.

JavaScript `document.cookie` cannot delete `HttpOnly` cookies. The server must send `Set-Cookie` to expire that cookie.

### 12.3. Deleting cookies does not revoke server-side sessions

Deleting a cookie in the browser only removes the client-side credential. If the server still accepts the old session ID, anyone who copied that session ID can continue using it until it expires or is revoked.

Secure logout requires:
- Revoking the session/token on the server.
- Expiring client-side cookies with matching `Domain`/`Path`.
- Deleting sensitive client-side tokens/caches if stored by the app.
- Deleting sensitive data from IndexedDB/`localStorage` per policy.
- Handling service workers/caches that might hold responses containing personal data.

## 13. Cookies and Web Storage on logout or account switch

Session cookies, `localStorage`, IndexedDB, and Cache Storage can coexist on one origin while having different lifecycles. Clearing only one store can leave previous user data behind.

For example, an app might store:
- An `HttpOnly` session cookie managed by the server.
- UI preferences in `localStorage`.
- Drafts in IndexedDB.
- API responses in Cache Storage.
- Offline files in OPFS.

When the user logs out or switches accounts, classify data:

| Data | Action typically needed |
| --- | --- |
| Server session | Revoke on the server. |
| Session cookie | Expire via `Set-Cookie` with matching scope. |
| Client-side access/refresh tokens | Revoke or delete per authentication design. |
| Cached responses with personal data | Delete corresponding caches. |
| Per-user IndexedDB records | Delete or namespace and lock access permissions. |
| Non-sensitive preferences | May keep if product policy permits. |
| User offline files | Sync/export before deletion if retention is needed. |

Do not wipe all site data by default if the app needs to keep preferences or unsynced offline data. Conversely, do not merely delete cookies and leave private data from the previous account exposed to the next user.

## 14. What is Clear-Site-Data?

**Clear-Site-Data** is an HTTP response header that allows a website to ask the browser to clear specific types of data associated with the origin or site according to supported directives.

Example:

~~~http
Clear-Site-Data: "cache", "cookies", "storage"
~~~

This header is often used during logout flows, incident response, or when stale caches/storage must be cleared after a security change.

`Clear-Site-Data` is a server-sent directive in an HTTP response. It is not a JavaScript API for one page to arbitrarily wipe another origin's data. Browsers only process the header under secure conditions per specification, typically requiring HTTPS responses; do not use plain HTTP to request data deletion.

### 14.1. Common directives

| Directive | High-level meaning |
| --- | --- |
| "cache" | Requests clearing HTTP cache related to the origin/site per browser implementation. |
| "cookies" | Requests clearing cookies and certain related authentication state within defined scope. |
| "storage" | Requests clearing storage such as Web Storage, IndexedDB, Cache Storage, and browser-supported storage data. |
| "executionContexts" | Requests the browser to reload browsing contexts related to the origin where supported. |
| "clientHints" | Requests clearing related Client Hints state if supported by the browser. |
| "*" | Requests clearing all data categories supported by the browser in this mechanism. |

Directive support varies across browsers. Check compatibility for target browsers and do not assume every data type on every device is deleted identically.

### 14.2. "cookies" has a broader scope than a single session cookie

The `"cookies"` directive can affect cookies for the origin and related domain scope, including certain subdomains per `Clear-Site-Data` rules. It can log the user out of other applications sharing the cookie domain.

Do not use `"cookies"` if you only want to delete a single cookie; send an expiring `Set-Cookie` with the exact name/domain/path instead. `Clear-Site-Data` is more appropriate when broad site cleanup is intended.

### 14.3. "storage" does not mean deleting cookies

Cookies and storage are separate directive groups. If a response only has:

~~~http
Clear-Site-Data: "storage"
~~~

do not assume the session cookie is also deleted. If both must be cleared, declare them explicitly:

~~~http
Clear-Site-Data: "cookies", "storage"
~~~

And if HTTP cache needs clearing, add `"cache"`. Verify browser support and actual outcomes.

### 14.4. Be cautious with the wildcard

~~~http
Clear-Site-Data: "*"
~~~

can delete many browser-supported data types, losing caches, logins, and local data. Only use it when the true intent is resetting all site data and impacts on same-domain applications have been evaluated.

Prefer listing specific directives so reviewers clearly see which data is requested to be cleared.

## 15. Clear-Site-Data in the logout flow

A logout response might send:

~~~http
HTTP/1.1 200 OK
Clear-Site-Data: "cache", "cookies", "storage"
Content-Type: application/json
~~~

However, the header is only one part of logout. The server must still revoke the session/token prior to or within the same business transaction. If you only send `Clear-Site-Data` while the server still accepts the old session ID, a copied credential can still be used.

A general logout flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as Server
    U->>B: Choose Logout
    B->>S: POST /logout (cookie + CSRF token)
    S->>S: Revoke server-side session
    S-->>B: Response + expired Set-Cookie + Clear-Site-Data
    B->>B: Clear data per supported directives
    B-->>U: Display logged-out state
~~~

Logout requests change state and therefore require appropriate CSRF defenses. Do not use a GET endpoint for logout just because you want the browser to fetch the URL automatically.

### 15.1. Should "executionContexts" be added?

If a response sends:

~~~http
Clear-Site-Data: "executionContexts"
~~~

supporting browsers may reload related browsing contexts. This can help other tabs pick up the logged-out state or reload the application after data is wiped.

However, reloading can disrupt active forms or ongoing work. Verify support, warn users when appropriate, and coordinate with `BroadcastChannel`/storage events/server session invalidation if cross-tab synchronization is needed. Do not add this directive mechanically.

### 15.2. Not a multi-device logout mechanism

`Clear-Site-Data` only affects browser data within the scope processed by that response and browser. It does not clear cookies on another phone, does not delete storage in another browser profile, and does not revoke sessions on other devices. The backend must manage sessions per user/device and support independent revocation.

## 16. Clear-Site-Data and caches

The `"cache"` directive requests clearing the HTTP cache within the browser-supported scope. It is not a command guaranteed to delete every application-created cache across all storage APIs.

Cache Storage generally belongs to the `"storage"` group. To clean up service worker caches, consider the `"storage"` directive or specific cleanup logic in the service worker.

Do not confuse:
- HTTP cache: browser-managed responses per HTTP caching.
- Cache Storage: JavaScript/service worker storing Request/Response pairs via the Cache API.
- Memory cache: browser-managed runtime cache with a different lifecycle.
- CDN/proxy cache: caches outside the browser that must be purged at the corresponding infrastructure layer.

`Clear-Site-Data` does not automatically purge CDN caches or reverse proxy caches on the server.

## 17. Manual site data deletion in the browser

Users can delete site data in browser settings. Menu names vary by browser/version, typically found under Privacy, Site settings, Cookies and site data, or Clear browsing data.

In Chrome/Chromium, site info can be opened from the address bar or Site settings to delete data for a site. In DevTools, Application -> Storage displays data types used by the origin and a **Clear site data** button.

This operation typically deletes multiple site-related data types such as cookies, local storage, IndexedDB, Cache Storage, and service worker registrations depending on the browser. It can log the user out or lose unsynced offline data.

### 17.1. Clear site data in DevTools

Verification steps in a development environment:

1. Open the page for the origin to inspect.
2. Open DevTools.
3. Select **Application**.
4. Open **Storage** or **Clear storage** depending on version.
5. Review the checked data categories.
6. Execute **Clear site data**.
7. Reload the page and verify storage/service worker states.

Do not perform this on a profile containing important data without understanding the deletion scope. This deletes real origin data in the current browser profile.

### 17.2. Selectively deleting a single category

If the goal is only to delete an app cache, use the Cache API or corresponding browser tool. If you only want to delete a preference, remove the corresponding `localStorage` key. If you want to delete a record, use an IndexedDB transaction.

Do not instruct users to clear all site data to fix a minor cache bug if selective handling is possible.

## 18. Clear-Site-Data is not a server data management API

`Clear-Site-Data` does not:
- Delete records in server databases.
- Revoke access tokens copied elsewhere.
- Delete data from other devices or browsers.
- Purge CDN/reverse proxy caches outside the browser.
- Guarantee deletion of files the user downloaded.
- Replace server-side logout or token revocation.
- Delete data of other origins not controlled by the website.

If an account or server data must be deleted for privacy compliance, execute separate backend workflows and data processes. `Clear-Site-Data` is only one part of client-side state cleanup.

## 19. Storage and Service Workers

A service worker can hold Cache Storage and keep serving assets offline. When site data is cleared, service worker registrations and associated caches may be deleted depending on directives/browser behavior.

Applications should implement cache versioning:

~~~js
const CACHE_NAME = "app-shell-v4";

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      cache.addAll(["/", "/offline.html", "/styles/app.css"])
    )
  );
});
~~~

Old cache cleanup:

~~~js
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((names) =>
      Promise.all(
        names
          .filter((name) => name.startsWith("app-shell-") && name !== CACHE_NAME)
          .map((name) => caches.delete(name))
      )
    )
  );
});
~~~

Only delete caches belonging to the application's namespace. Avoid deleting caches of other same-origin apps if multiple apps share an origin.

### 19.1. Service workers can retain old code after deployment

If the browser continues running an old service worker, the app may keep loading old bundles/configs or displaying stale data. When debugging, check service worker registrations, active/waiting workers, and Cache Storage.

Clearing site data can resolve broken local state, though it also wipes offline data. Prefer proper versioning and migrations before asking users to clear all data.

## 20. Storage quota and privacy protection

Storage can contain sensitive data even though it is not automatically sent on every request. If multiple users share a browser profile, leftover data can be read by the next account if the app does not isolate properly.

Principles:

- Do not store long-lived secrets in `localStorage`/`sessionStorage` when safer alternatives exist.
- Partition data by user/tenant and enforce permissions on the server.
- Delete sensitive data on logout or account switch.
- Retain unsynced data until backup/export options exist.
- Use appropriate `Cache-Control` for personalized responses.
- Avoid caching responses containing sensitive info in Cache Storage unless offline access is required.
- Handle data in service workers and background sync under the same policy.
- Clearly inform users which data is stored offline and how to delete it.

Higher quota does not mean the application should store more personal data. Store only necessary data with explicit retention periods.

## 21. Designing safe cleanup by data type

A cleanup function should target specific items rather than wiping everything:

~~~js
async function clearAppCaches() {
  const names = await caches.keys();

  await Promise.all(
    names
      .filter((name) => name.startsWith("app-cache-"))
      .map((name) => caches.delete(name))
  );
}
~~~

Deleting specific preference keys:

~~~js
localStorage.removeItem("temporary-filter");
localStorage.removeItem("last-opened-panel");
~~~

Deleting IndexedDB requires migration/cleanup APIs aligned with the database schema. Example deleting a database:

~~~js
const request = indexedDB.deleteDatabase("app-offline-data");

request.onsuccess = () => console.log("Database deleted");
request.onerror = () => console.error("Unable to delete database");
request.onblocked = () => {
  console.warn("Another tab is still holding an IndexedDB connection");
};
~~~

Close open IndexedDB connections before deleting the database. `onblocked` can occur if another tab or worker still holds a connection. Do not delete the database if unsynced user data remains.

### 21.1. Deleting by namespace/user

If the app needs to keep general preferences while deleting account data, use explicit namespaces:

~~~text
app:preferences
app:user:123:offline-records
app:user:123:cache-index
~~~

When user 123 logs out, clean up the corresponding namespace and revoke the session. Never trust a client-stored user ID to grant permissions; the backend must re-authenticate every operation.

## 22. Quotas and unsynced user data

Offline-first apps need to distinguish:
- Rebuildable caches.
- Server-synced data.
- Newly created unsynced data.
- Local-only user files.
- Metadata supporting synchronization.

When quota nears capacity, prioritize deleting rebuildable caches first. For unsynced data, provide sync/export or warnings before user deletion. If unexpected browser eviction occurs, the app must detect missing data and recover from the server if available.

Never promise local data will exist forever, even if `persist()` returns `true`.

## 23. Lab A — Measuring usage/quota

On an HTTPS page or localhost you control, open the Console:

~~~js
const estimate = await navigator.storage.estimate();

console.table({
  usage: estimate.usage,
  quota: estimate.quota,
  remaining: estimate.quota - estimate.usage
});

console.log(estimate.usageDetails);
~~~

Record values before and after saving test data to IndexedDB or Cache Storage. Do not infer cookie quota from these results.

If `StorageManager` is unsupported, note unsupported and continue testing individual APIs by attempting small controlled writes.

## 24. Lab B — Checking persistent storage

~~~js
if (navigator.storage?.persisted) {
  console.log("Already persistent:", await navigator.storage.persisted());
}

if (navigator.storage?.persist) {
  const granted = await navigator.storage.persist();
  console.log("Requested persistent:", granted);
}
~~~

Compare before/after states and test across different browser profiles. Results depend on browser policies and do not guarantee every device grants persistent storage.

## 25. Lab C — Testing Clear-Site-Data in staging

On an HTTPS staging origin you manage, configure the logout endpoint response:

~~~http
HTTP/1.1 200 OK
Clear-Site-Data: "cache", "cookies", "storage"
Set-Cookie: session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
~~~

Before calling the endpoint, store test data in `localStorage`, IndexedDB, and Cache Storage. Call logout and verify:

- Has the session cookie expired with the correct scope?
- Were `localStorage`/IndexedDB/Cache Storage cleared per browser support?
- Do service worker registrations still exist?
- Are other tabs affected?
- Was the server session revoked?

Use staging accounts and data. Do not enable this header in production without evaluating cookie/subdomain scope and offline data impacts.

## 26. Lab D — Manual site data deletion

In a test browser profile:

1. Open the staging origin.
2. Create test data in `localStorage`, IndexedDB, and Cache Storage.
3. Register a test service worker.
4. Open DevTools -> Application -> Storage/Clear storage.
5. Select **Clear site data**.
6. Reload the page.
7. Verify which data was removed and which APIs need re-registration.

Note the browser/version because scope and UI may differ. Do not use a work profile containing important data for the lab.

## 27. Checklist for reviewing Storage quota and site data

- [ ] Identified which APIs store data: cookies, Web Storage, IndexedDB, Cache Storage, OPFS.
- [ ] Do not treat cookies as part of `StorageManager` quota.
- [ ] Use `navigator.storage.estimate()` as an estimate, not a guarantee.
- [ ] Check `navigator.storage.persisted()` before displaying persistent status.
- [ ] Only request `persist()` when data is genuinely hard to reconstruct.
- [ ] Handle `QuotaExceededError` per API/transaction.
- [ ] Clean up rebuildable caches before unsynced user data.
- [ ] Do not retry writes infinitely when quota is exhausted.
- [ ] Distinguish best-effort from persistent storage.
- [ ] Test private browsing and storage partitioning behaviors.
- [ ] Do not use `localStorage`/`sessionStorage` as XSS-resistant secret vaults.
- [ ] Delete cookies with matching `Domain`/`Path`; server handles `HttpOnly` cookies.
- [ ] Revoke sessions/tokens on the server upon logout.
- [ ] Classify data to retain versus data to delete on account switch.
- [ ] Use `Clear-Site-Data` over HTTPS with specific directives.
- [ ] Understand `"cookies"` can affect cookies across related domains/subdomains.
- [ ] Do not assume `"storage"` automatically clears cookies.
- [ ] Only use `"*"` when genuinely intending to reset all supported data categories.
- [ ] Evaluate `"executionContexts"` as it can reload active tabs.
- [ ] Do not confuse browser HTTP cache with Cache Storage or CDN cache.
- [ ] Check service worker and cache versions after deployment.
- [ ] Guide users on manual site data deletion and warn about losing offline data.
- [ ] Provide sync/export before deleting unsynced local data.
- [ ] Test on target browsers/versions and devices.

## 28. Common misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "Every browser grants a fixed quota to websites." | **False** | Quota depends on browser, device, storage type, and policies. |
| "estimate() tells you exactly how many bytes remain writable." | **False** | It is an estimate that may be rounded and can change. |
| "persist() guarantees data can never be deleted." | **False** | Users can still clear site data or reset profiles. |
| "Cookies count toward IndexedDB quota." | **False** | Cookies have their own cookie store and limits. |
| "localStorage is suitable for storing large files." | **False** | Web Storage is synchronous and has smaller limits than stores built for large data. |
| "sessionStorage is a safe place for secrets." | **False** | Same-origin JavaScript can still read the data. |
| "Eviction means the user is logged out." | **False** | Cookies/sessions and storage stores have independent lifecycles. |
| "Deleting a cookie revokes the server-side session." | **False** | The server must revoke sessions/tokens separately. |
| "Clear-Site-Data storage always deletes cookies." | **False** | `cookies` and `storage` are separate directives. |
| "Clear-Site-Data only deletes a single cookie." | **False** | The `cookies` directive has broad scope across related site/domains. |
| "Clear-Site-Data deletes databases and CDN caches on the server." | **False** | The header asks the browser to clear client data within supported scope. |
| "Clear-Site-Data '*' is always safe for logout." | **False** | It can wipe caches, offline data, and shared state. |
| "If a browser does not support Clear-Site-Data, logout is impossible." | **False** | Server session revocation and `Set-Cookie` remain the foundation; the client can clean up via appropriate APIs. |
| "DevTools Clear site data only clears cache." | **False** | It can delete cookies, storage, and service workers depending on selections/browser. |
| "Data of two users on the same origin is automatically separated." | **False** | Applications must partition data by user/tenant. |
| "Cache Storage, HTTP cache, and CDN cache are the same thing." | **False** | They belong to different management layers. |

## 29. Summary

Storage quota is the browser mechanism managing capacity and lifecycles of website-stored data. `estimate()` provides approximate metrics; `persist()` can lower automatic eviction risk but does not prevent users from clearing data. Applications must handle quota failures, prioritize cleaning up rebuildable caches, and protect unsynced data.

Cookies have their own cookie store, scope, and limits; they must not be confused with `localStorage`, IndexedDB, or Cache Storage. On logout, revoke sessions server-side, expire cookies with matching scope, and clean up client stores per data policy.

`Clear-Site-Data` lets servers ask browsers to delete data groups like cache, cookies, and storage. It is a client-side cleanup mechanism, not a substitute for session revocation or server data deletion. Choose explicit directives, evaluate subdomain impacts, and test supporting browsers before deploying.

Three principles to remember:

1. **Measure and handle quotas defensively:** `estimate` is only an approximation; catch `QuotaExceededError`, clean up rebuildable caches, and protect unsynced data.
2. **Separate cookies from storage:** cookies are sent with HTTP requests and have distinct scopes; Web Storage/IndexedDB/Cache/OPFS have different quotas and lifecycles. Logout must address both client and server.
3. **Delete data intentionally:** `Clear-Site-Data` and Clear site data actions can wipe multiple data types; select the right scope, warn of side effects, and never mistake browser data deletion for session revocation.

When reviewing an application's storage, ask: **which APIs hold the data, how is quota measured and handled, which data is rebuildable, what scope do cookies have, does logout revoke sessions, what will Clear-Site-Data delete, and can users recover unsynced offline data?** Clearly answering these questions helps manage capacity while respecting user control over their data.
