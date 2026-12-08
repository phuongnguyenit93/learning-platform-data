# Cached data: protecting user information in browser caches

## Learning objectives

After this lesson, learners can:

1. Distinguish the HTTP cache, Cache API/CacheStorage, application memory caches, and the Back/Forward Cache (BFCache).
2. Explain what data can be stored in caches and the trust boundaries of each type.
3. Choose the right `Cache-Control` directive for public responses, personalized responses, and sensitive data.
4. Understand why `no-store` does not retroactively delete previously cached data and does not automatically prevent a service worker from calling the Cache API to write responses.
5. Design a service worker that caches only identified static resources, avoiding caching API responses containing personal data.
6. Handle logout, account switching, cache versioning, invalidation, and leftover data on shared devices.
7. Identify risks of XSS, cache poisoning, incorrect cache keys, and data leakage across users/tenants.
8. Inspect browser caches using Chrome DevTools, the Network panel, the Application panel, and safe hands-on exercises.

> **Context:** The Browser Security module analyzes boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms, while practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers. This lesson focuses on caches that may hold application or user data, how to classify data, limit caching, and manage lifecycles safely.

## 1. What data can caches contain?

Caching reduces load times and reduces the number of requests sent to the server. In a web application, caches may contain:

- Page HTML.
- JavaScript, CSS, fonts, images, and static files.
- JSON returned by APIs.
- User profiles, order lists, or dashboard data.
- Offline content stored by a service worker.
- Search results, filters, or preloaded data.
- Page state snapshots kept by the browser for fast back/forward navigation.

Caches are not merely places for static files. If an application caches responses containing personal information, the browser or service worker may retain that data after the user leaves the page, logs out, or switches to another account.

### Why classify caches?

Public resources and personal data have different requirements:

| Data type | Example | Typically suitable policy |
| --- | --- | --- |
| Public, versioned resources | JS/CSS with build-hashed filenames | Can be cached long-term, `immutable` |
| Public content that changes frequently | News, product catalogs | Time-limited cache or revalidation |
| Personalized content | Profiles, order history, dashboards | Restrict caching; typically `private` or `no-store` depending on sensitivity |
| Sensitive data | Financial information, private records, credentials, auth responses | Prefer `no-store` and avoid writing to the Cache API |
| Application-managed offline data | Offline maps, documents intentionally downloaded by the user | Cache only on explicit requirement; control permissions, lifecycle, and deletion |

Do not choose cache policies based solely on file type. A JSON response might be public, while a PDF file might contain a private contract. Classify by content, who is authorized to read it, and the impact if the data remains on the device.

## 2. Four common cache types in the browser

The word “cache” is often used for several distinct mechanisms. Distinguish them before designing security controls.

| Type | Managed by | Data | Primary control mechanism |
| --- | --- | --- | --- |
| HTTP cache | Browser and intermediary HTTP caches | HTTP requests/responses | `Cache-Control`, `Expires`, validators, `Vary` |
| Cache API / CacheStorage | JavaScript and service workers | Requests/Responses explicitly written by the app | Cache API, cache names, keys, deletion logic, and versioning |
| Application memory cache | Application code | Objects, state, parsed responses | Component/app lifecycle, logout, and state clearing |
| Back/Forward Cache (BFCache) | Browser | Page snapshots for fast back/forward navigation | `pagehide`/`pageshow` lifecycle and browser behavior |

### HTTP cache

Browsers can store HTTP responses in memory or on disk for reuse. HTTP caches follow HTTP caching rules, including `Cache-Control`, `Expires`, `ETag`, `Last-Modified`, and `Vary`.

Some proxies/CDNs are also shared caches. If misconfigured, personalized responses can be shared across multiple users.

### Cache API and CacheStorage

The Cache API allows applications to explicitly store Request/Response pairs. Service workers commonly use this API for offline support or cache-first handling of static assets.

CacheStorage can persist across reloads and browser restarts depending on the browser, quota, and storage policies. Same-origin JavaScript and service workers with appropriate permissions can read or delete these caches.

### Application memory cache

Applications can hold data in variables, state managers, or query caching libraries. This data generally lives for the page/tab lifecycle, though it may remain in the heap when a page is preserved in BFCache.

### Back/Forward Cache

BFCache keeps a snapshot of the document so the browser can restore it quickly when the user clicks Back or Forward. It is neither the HTTP cache nor the Cache API. The snapshot can preserve the page's DOM and JavaScript state.

You cannot clear BFCache with `CacheStorage.delete()`. Handle page restoration via the `pageshow` event and re-verify session/access permissions before displaying sensitive data.

## 3. HTTP cache and Cache-Control

Servers use `Cache-Control` to instruct HTTP caches on how to store and reuse responses.

### no-store

For sensitive responses:

    Cache-Control: no-store

This directive instructs private caches and shared caches not to store the response. It is a critical choice for responses containing credentials, financial details, or sensitive personal data.

`no-store` is not a retroactive command to delete previously cached data. If an old response was already stored, appropriate invalidation must be handled; the browser does not automatically locate and purge all old copies simply because a new response carries `no-store`.

`no-store` also does not automatically prevent application code from calling the Cache API and explicitly writing the response into CacheStorage. The Cache API is script-managed; the service worker must decide on its own which responses are cached.

### private

    Cache-Control: private

`private` instructs shared caches not to store the response, yet the user's own private cache—such as the browser's HTTP cache—may still store it.

Therefore, `private` does not mean “do not store on the device.” If a response contains sensitive data and should not reside in the browser cache, use `no-store`.

### no-cache

    Cache-Control: no-cache

`no-cache` does not mean “do not store.” A cache may store the response, but must revalidate with the origin before using the stored copy for a subsequent request.

This is a useful option when you want to retain a response for revalidation via `ETag` or `Last-Modified`, without letting the cache serve a stale copy without asking the server first.

### max-age

    Cache-Control: private, max-age=60

`max-age` specifies how long a response is considered fresh. In this example, the browser's private cache can reuse the response for 60 seconds without revalidation.

Do not use a long `max-age` for data that varies by permission or session without an explicit invalidation strategy.

### must-revalidate

    Cache-Control: private, max-age=0, must-revalidate

Once the response becomes stale, the cache must revalidate before reusing it. If the origin cannot be reached to confirm, the cache must not serve the stale response under standard rules.

### Directive comparison table

| Directive | Can store? | Reuse condition |
| --- | --- | --- |
| `no-store` | No | Response must not be stored in HTTP caches |
| `private` | Private caches may store; shared caches must not store | Per freshness and validators |
| `no-cache` | May store | Must revalidate before reuse |
| `max-age=N` | May store | Can reuse while still fresh |
| `must-revalidate` | May store | Once stale, must revalidate |
| `public` | Allows shared caches to store if other conditions match | Per freshness and HTTP cache rules |

Directives can be combined. Read the entire policy rather than inferring from a single token.

### Set-Cookie does not automatically forbid caching

Do not rely on the presence of `Set-Cookie` to assume a response will not be cached. The `Set-Cookie` header by itself is not a no-cache directive. The server must emit `Cache-Control` appropriate to the response's data and audience.

### Vary is not an authorization mechanism

`Vary` tells caches which request headers affect the representation:

    Vary: Accept-Encoding

`Vary` can help caches distinguish responses by header, but it does not replace authorization. Never use `Vary` as the sole measure to prevent User A's data from being served to User B.

## 4. Choosing policy by data sensitivity

### Public, versioned static resources

For assets that receive a new URL on every build and whose content never changes at an old URL:

    Cache-Control: public, max-age=31536000, immutable

Example:

    /assets/app.8c7f1a2d.js
    /assets/site.4a5d9e10.css

When releasing a new version, change the URL or fingerprint. Never overwrite content at an `immutable` URL.

### Public content needing revalidation

For a public product catalog requiring frequent updates:

    Cache-Control: public, max-age=60, stale-while-revalidate=30

This is a policy example for public content; only use `stale-while-revalidate` when serving a slightly stale version during the allowed window is acceptable.

### Personalized responses

For account-bound responses:

    Cache-Control: private, no-cache

The browser's private cache may retain a copy of the response, but must revalidate before reusing it. Choose this approach only if the data is permitted in a private cache and the server checks authorization on every revalidation.

If the content is sensitive or must not be stored on the device:

    Cache-Control: no-store

### Responses containing credentials or highly sensitive data

For example, authentication responses, payment information, or sensitive records:

    Cache-Control: no-store

At the same time:

- Do not write the response to the Cache API.
- Do not store copies in `localStorage`/`sessionStorage`.
- Do not write sensitive content to logs or analytics.
- Check server authorization on every request.
- Clear application memory state on logout or account switch.

No single directive replaces data classification and access control.

## 5. Cache API: application-managed response storage

The Cache API differs from the HTTP cache. The application opens a cache by name and writes Request/Response pairs:

    const cache = await caches.open("static-shell-v1");
    await cache.put("/offline.html", response.clone());

Reading back:

    const cache = await caches.open("static-shell-v1");
    const response = await cache.match("/offline.html");

Listing caches:

    const names = await caches.keys();
    console.log(names);

Deleting a cache:

    await caches.delete("static-shell-v1");

### Cache API does not automatically manage freshness like HTTP cache

The Cache API does not automatically enforce HTTP caching directives like the browser's HTTP cache. The application must manage on its own:

- Which cache entries are written.
- When entries expire.
- When updates are required.
- When old caches must be deleted.
- Which data is forbidden from being stored.

In particular, never rely on `Cache-Control: no-store` to stop a service worker from calling `cache.put()`. Design service worker code to cache only an allowlist of static resources and skip sensitive API responses.

### Cache API also sits within the origin boundary

CacheStorage belongs to the origin's storage. Same-origin JavaScript can call `caches.keys()`, open caches, and read responses the application has stored.

Therefore, if XSS occurs, an attacker can discover and read data in CacheStorage. Using hard-to-guess cache names is not a security control; same-origin scripts can enumerate cache names.

### Cache partitioning and third-party contexts

Modern browsers may partition certain caches by top-level site or network partition key to reduce tracking and prevent embedded sites from reusing caches across other websites. Partitioning details vary by browser, version, and cache type.

Partitioning is not an in-application data authorization mechanism:

- It does not stop same-origin JavaScript from reading CacheStorage that the origin is permitted to access.
- It does not replace backend authorization.
- It does not guarantee cached personal data disappears automatically on logout.
- It does not let applications assume a third-party iframe always has the same cache state across all top-level sites.

If a third-party iframe needs data, design explicit API and permission flows; do not rely on caches being shared across websites.

### HTTP cache and Cache API are two distinct stores

- Clearing CacheStorage does not automatically clear the browser's HTTP cache.
- A `no-store` header applies to HTTP caching and does not automatically block scripts from writing to the Cache API.
- Clearing the HTTP cache in DevTools does not necessarily clear CacheStorage.
- Clearing CacheStorage does not clear state in JavaScript memory or BFCache.

When handling sensitive data, know which layers the application has written data into.

## 6. Service workers: cache only what is allowed

Service workers can intercept requests and serve responses from CacheStorage. This is a common foundation for offline support.

Safety principles:

1. Cache only GET requests.
2. Cache only URLs in an allowlist of static resources.
3. Do not cache API endpoints containing user data.
4. Do not cache responses containing authentication, payment, or private data.
5. Do not cache a request merely because its response status is 200.
6. Version cache names and delete old caches in a controlled manner.
7. Never use arbitrary user-supplied URLs or queries as cache keys for sensitive data.

### Example service worker caching only static assets

    const STATIC_CACHE = "static-shell-v3";

    self.addEventListener("install", (event) => {
      event.waitUntil((async () => {
        const cache = await caches.open(STATIC_CACHE);
        await cache.addAll([
          "/offline.html",
          "/assets/app.8c7f1a2d.js",
          "/assets/site.4a5d9e10.css"
        ]);
      })());
    });

    self.addEventListener("activate", (event) => {
      event.waitUntil((async () => {
        const names = await caches.keys();
        await Promise.all(
          names
            .filter((name) =>
              name.startsWith("static-shell-") &&
              name !== STATIC_CACHE
            )
            .map((name) => caches.delete(name))
        );
        await self.clients.claim();
      })());
    });

    self.addEventListener("fetch", (event) => {
      const request = event.request;
      const url = new URL(request.url);

      if (request.method !== "GET") return;
      if (url.origin !== self.location.origin) return;
      if (!url.pathname.startsWith("/assets/") &&
          url.pathname !== "/offline.html") {
        return;
      }

      event.respondWith((async () => {
        const cache = await caches.open(STATIC_CACHE);
        const cached = await cache.match(request);
        if (cached) return cached;

        const response = await fetch(request);
        if (response.ok && response.type === "basic") {
          await cache.put(request, response.clone());
        }
        return response;
      })());
    });

This example caches only assets under the selected path and the offline page. In a real application, ensure no private files or JSON APIs are placed inside that allowlisted directory.

### Do not apply a blanket cache-first rule to all GETs

GET does not mean public data. An endpoint like `/api/account` or `/api/orders` can return personal data. Do not apply cache-first to every GET request simply because the method is GET.

For APIs:

- Default to going over the network and let the server return appropriate `Cache-Control`.
- Use `no-store` for sensitive responses.
- Do not write API responses to CacheStorage without a thoroughly evaluated offline requirement.
- If offline support is mandatory, define separate data, user scoping, encryption, lifecycle, and logout cleanup.

## 7. Cache keys and the risk of cross-user data leakage

The cache key determines which requests can receive a stored response. If the key fails to reflect factors that change the data, the cache can serve the wrong representation.

For example, two users both call:

    GET /api/profile

If the response depends on a session cookie yet a shared cache keys solely by URL, User A's response risks being served to User B if the cache is misconfigured.

### Do not cache personal responses in shared caches

For APIs returning personal data, never configure a CDN/shared cache to store shared responses. Use an appropriate policy such as:

    Cache-Control: private, no-store

If data is permitted in the browser's private cache and requires revalidation, `private, no-cache` may be considered after evaluation.

### Cache API and per-user keys

Because CacheStorage is managed by the application, the application can name caches by account:

    account-cache-user-123

This helps with cleanup and logical separation, but cache names are not a security boundary. Same-origin scripts can still enumerate and read caches. Do not rely on a user ID in a cache name for authorization.

If caching per-user offline data is unavoidable:

- Do not store credentials or tokens in the cache.
- Store only minimal fields.
- Verify the user/session before displaying data upon opening the app.
- Delete user-scoped caches on logout or account switch.
- Never allow the previous user's response to appear before verifying the new session.
- Consider encrypting offline data with a key not obtainable solely from same-origin JavaScript; note that active XSS can still read data after decryption.

### Vary and cache keys do not replace authorization

`Vary` can instruct HTTP caches to differentiate responses by certain request headers. However, shared caches and CDNs have many specific rules; misconfigured cache keys can still leak data.

Do not use `Vary: Cookie` as the sole protection for account data. Better yet, do not cache sensitive responses in shared caches at all.

### Cache poisoning

Cache poisoning occurs when an attacker causes a cache to store an incorrect or malicious response that is then served to other requests. Causes include cache keys omitting headers/queries that affect content, proxies inconsistently handling `Host` or forwarded headers, or applications unsafely reflecting input into cacheable responses.

Risk mitigation measures:

- Identify precisely which factors alter a response and configure cache keys accordingly.
- Do not cache responses whose content depends on cookies, `Authorization`, or tenant data in shared caches without a verified isolation design.
- Never reflect `Host`, `X-Forwarded-Host`, or arbitrary input into cacheable content.
- Restrict which query parameters are allowed to affect representations.
- Test caching behavior through CDNs/proxies across multiple users, tenants, and headers.
- Purge caches upon detecting malicious responses, after fixing the root cause.

## 8. XSS and cached data

XSS allows an attacker to execute JavaScript in the application's origin. Once running, the attacker can access storage APIs that the page is permitted to use:

- Read `localStorage`/`sessionStorage`.
- Read CacheStorage via `caches.open()` and `cache.match()`.
- Call APIs the page can call.
- Read data currently displayed in the DOM.
- Modify or delete caches to corrupt state/offline behavior.

The browser's HTTP cache has no general JavaScript API to enumerate all stored entries, yet XSS can still re-request same-origin URLs and exploit data returned or rendered by the application. With the Cache API, direct reading access by same-origin scripts is even more explicit.

### Do not treat caches as a secret store

Caches exist primarily for performance and offline availability. Do not use them as vaults for credentials or data that must be kept secret from same-origin JavaScript.

Encrypting responses before writing to cache can help in some offline designs, but if same-origin JavaScript can obtain the key and decrypt, active XSS can still read the plaintext. Encryption does not replace XSS prevention and key management.

### Prevent XSS to protect caches

- Use context-appropriate output encoding for HTML/attribute/URL/JavaScript contexts.
- Avoid `innerHTML` with untrusted data; prefer `textContent`.
- Use CSP nonces/hashes and eliminate `unsafe-inline` where possible.
- Use Trusted Types to control relevant DOM sinks.
- Reduce third-party scripts and pin dependencies.
- Validate data before rendering.
- Never place tokens or secrets into CacheStorage, `localStorage`, or `sessionStorage`.

## 9. Logout, account switching, and invalidation

Logout is a critical moment because data may remain across multiple cache layers.

### Steps on logout

1. Terminate/revoke the session on the backend.
2. Clear user state in memory and the application's query cache.
3. Instruct the service worker to delete caches holding user data if the application stores such data.
4. Clear user-scoped keys in `localStorage`/`sessionStorage` if present.
5. Notify other tabs so they update their UI and session state.
6. Navigate to a public/login page and do not show old data before verifying the new session.

Deleting CacheStorage:

    async function deleteUserCaches() {
      const names = await caches.keys();
      const userCaches = names.filter((name) =>
        name.startsWith("user-data-")
      );

      await Promise.all(
        userCaches.map((name) => caches.delete(name))
      );
    }

Delete only caches owned by the application. Do not wipe all of CacheStorage if the application maintains a static shell cache that should be kept.

### CacheStorage and service workers controlling multiple tabs

If a page needs to ask the service worker to run cleanup, `postMessage` can be used:

    navigator.serviceWorker.controller?.postMessage({
      type: "CLEAR_USER_CACHE"
    });

The service worker must validate the message type and delete only defined cache namespaces. Never let a message arbitrarily specify a cache name or path to delete/read.

### Logout in one tab—what about other tabs?

`BroadcastChannel` or the `storage` event can be used to notify other tabs:

    const channel = new BroadcastChannel("auth-state");

    channel.postMessage({ type: "logout" });

Receiving tabs should:

1. Clear user state in memory.
2. Delete user-scoped caches per convention.
3. Navigate to login or a public state.
4. Verify the session with the backend before displaying data.

Cross-tab notifications do not replace backend session revocation. Another tab might be offline or miss the event.

### HTTP cache invalidation

JavaScript has no standard API to arbitrarily delete individual entries from the browser's HTTP cache. Therefore, the primary defense is setting the right `Cache-Control` immediately when the server emits the response.

When content needs updating, use versioned URLs, validators, or revalidation. Never rely on logout to wipe the HTTP cache.

## 10. BFCache: sensitive pages can be restored

BFCache keeps a snapshot of the page so Back/Forward navigation is fast. A user can navigate back to an account page and see the previous DOM/state restored.

This is a different mechanism from the HTTP cache:

- HTTP cache stores responses.
- CacheStorage stores Request/Response pairs written by the app.
- BFCache keeps a snapshot of the document and page state.

Listening to `pageshow`:

    const sensitiveArea = document.querySelector("#sensitive-content");

    window.addEventListener("pagehide", () => {
      sensitiveArea?.setAttribute("hidden", "");
    });

    window.addEventListener("pageshow", async (event) => {
      if (!event.persisted) return;

      try {
        const session = await fetch("/api/session", {
          credentials: "same-origin",
          cache: "no-store"
        });

        if (!session.ok) {
          clearSensitiveUiState();
          location.replace("/login");
          return;
        }

        await refreshSensitiveData();
        sensitiveArea?.removeAttribute("hidden");
      } catch {
        clearSensitiveUiState();
        location.replace("/login");
      }
    });

This example illustrates revalidating the session when a page is restored from BFCache. The session endpoint should return a `no-store` response and check the session on the server. In real applications, sensitive regions can be temporarily hidden until verification completes.

Do not use the `unload` event to try to defeat BFCache; `unload` can degrade BFCache eligibility and is not a guaranteed mechanism to erase data.

BFCache behavior varies across browsers and can change. Never assume `Cache-Control: no-store` always disables BFCache across all versions. Test target browsers and revalidate state when a page is restored.

## 11. Inspecting caches with Chrome DevTools

Perform testing on local/staging using dummy accounts and data. Never use real user profiles or responses.

### Step 1 — Inspect HTTP cache

1. Open DevTools → Network.
2. Load a versioned public asset.
3. Select the request and inspect Response Headers.
4. Check `Cache-Control`, `ETag`, `Last-Modified`, `Age`, and `Vary` if present.
5. Reload to observe memory/disk cache or revalidation.

When **Disable cache** is enabled in DevTools, the browser may bypass the HTTP cache while DevTools is open. Turn this option off to test normal behavior.

### Step 2 — Inspect sensitive responses

1. Call a test profile endpoint.
2. Verify the response header includes `Cache-Control: no-store`.
3. Reload and see whether the request goes to the server.
4. Check whether any CDN/proxy caches it if the architecture uses a shared cache.

Do not rely merely on the Network panel showing a request; verify both response headers and proxy/CDN configuration.

### Step 3 — Inspect CacheStorage

1. DevTools → Application → Cache Storage.
2. Open each cache name.
3. Inspect stored request URLs and responses.
4. Determine whether any API paths or personal data were stored by mistake.
5. Delete test caches and reload to check whether the service worker recreates only the allowlisted assets.

### Step 4 — Inspect service worker

1. Application → Service Workers.
2. Identify the worker controlling the page.
3. Check worker version and cache names.
4. Update the worker in staging.
5. Confirm `activate` cleanup deletes only old cache versions within the application's namespace.

### Step 5 — Test logout

1. Log in as test user A.
2. Open the account page and inspect caches.
3. Log out.
4. Verify CacheStorage and memory state are cleaned up per design.
5. Log in as test user B in the same browser profile.
6. Confirm A's data does not appear before the server returns B's data.

### Step 6 — Test BFCache

1. Open the account page in staging.
2. Navigate to another page.
3. Click Back.
4. Observe `pageshow` and `event.persisted`.
5. Confirm the session is re-checked before sensitive content is displayed.

### Test matrix

| Test case | Setup | Expected result |
| --- | --- | --- |
| Versioned public asset | `public`, long `max-age`, `immutable` | Browser caches asset |
| Sensitive response | `no-store` | HTTP cache does not store response per policy |
| Private response | `private` | Shared cache does not store; browser private cache may store |
| `no-cache` response | `no-cache` + validator | Cache revalidates before reuse |
| Cache API writes asset | Service worker static allowlist | Only permitted assets appear in CacheStorage |
| Cache API receives API path | API not in allowlist | Not written to CacheStorage |
| `no-store` with `cache.put` | Code attempts explicit write | Cache API can still store if called; must be blocked by app logic |
| Logout | User-scoped cache exists | User cache deleted and server session terminated |
| User switch | User A logs out, B logs in | A's data never shown to B |
| XSS lab | Same-origin script | Can read CacheStorage; proves caches are not secrets |
| BFCache restore | Page restored via Back | Session/permissions revalidated |
| Cache version update | Worker v3 replaces v2 | Only old caches in managed namespace are deleted |

## 12. Responding to incidents of wrong or sensitive cached data

When a cache is found to contain data that should not be stored:

1. Identify the cache type: HTTP cache, shared CDN/proxy, CacheStorage, memory cache, or BFCache.
2. Identify affected URLs, responses, users/tenants, timeframe, and browsers.
3. Halt the logic writing new entries to the cache for that endpoint/data.
4. Emit appropriate `Cache-Control` from the server; for sensitive data, typically `no-store`.
5. If data resides in CacheStorage, deploy a service worker update to delete the targeted cache namespace and affected entries.
6. Purge shared CDN/proxy caches per provider procedures if responses were stored there.
7. Terminate/revoke sessions or credentials if exposed data could be used for authentication.
8. Audit logout, account switching, cache keys, and service worker fetch handlers.
9. Check logs, telemetry, and the scope of users/tenants who might have received wrong responses.
10. Add regression tests so sensitive endpoints are not cached in the future.

Never claim data has been securely erased from a device simply because `CacheStorage.delete()` returned `true`. Browsers, operating systems, backups, disk snapshots, and shared caches have separate lifecycles; web applications have no general secure erasure guarantee.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking all caches hold only static files | API responses and personal data can be stored | Inventory every cache layer and endpoint |
| Using `private` instead of `no-store` for sensitive data | Browser private cache can still store | Use `no-store` when data must not be stored |
| Thinking `no-cache` means do not store | Responses can still reside in cache | Understand `no-cache` means must revalidate |
| Thinking `Set-Cookie` forbids caching automatically | Responses can still be cached under other policies | Emit explicit `Cache-Control` |
| Thinking `no-store` stops the Cache API | Service worker can still call `cache.put` | Block via allowlist logic inside the worker |
| Caching every GET response | Personal APIs can be stored offline | Cache only explicitly defined static asset paths |
| Using URL alone as cache key for user data | Two users can receive the wrong response | Do not cache personal data, or design user scoping and cleanup |
| Using `Vary: Cookie` as authorization | Shared caches can still be misconfigured | Do not cache sensitive responses in shared caches |
| Only clearing CacheStorage on logout | HTTP cache, memory, or BFCache still retain state | Design cleanup per cache type and revalidate |
| Thinking `max-age=0` clears all old caches | Does not clear CacheStorage or all stored copies | Use invalidation suited to each mechanism |
| Thinking BFCache is the HTTP cache | Restored pages go unhandled | Use `pageshow` and verify session |
| Overwriting `immutable` URLs | Browsers may keep using old bytes | Emit new fingerprinted URLs |
| Thinking cache deletion is secure erase | Does not guarantee physical removal of all copies | Minimize data stored upfront and revoke privileges |

## 14. Review questions

**Question 1.** How do the HTTP cache and the Cache API differ?

**Answer:** The HTTP cache is managed by the browser/intermediary caches according to HTTP caching directives. The Cache API is explicitly written, read, and deleted by JavaScript/service workers for Request/Response pairs.

**Question 2.** Does `Cache-Control: private` mean the browser does not store the data?

**Answer:** No. `private` prevents shared caches from storing the response, but the browser's private cache may still store it.

**Question 3.** Is `no-cache` the same as `no-store`?

**Answer:** No. `no-cache` permits storing but requires revalidation before reuse; `no-store` instructs HTTP caches not to store the response.

**Question 4.** Can a response with `no-store` still be written to CacheStorage by a service worker?

**Answer:** Yes, if application code explicitly calls the Cache API. The Cache API does not enforce HTTP caching directives automatically; the service worker must exclude sensitive responses itself.

**Question 5.** Why shouldn't every GET request be cached?

**Answer:** GET requests can return personal data such as profiles or orders. The GET method does not prove a response is public.

**Question 6.** Can logout delete all browser caches using JavaScript?

**Answer:** No. Applications can clear CacheStorage and state they manage, but there is no standard API to arbitrarily delete the entire HTTP cache or BFCache. Set proper policies upfront and terminate sessions on the server.

**Question 7.** Is BFCache the same as CacheStorage?

**Answer:** No. BFCache holds a document snapshot for back/forward navigation; CacheStorage holds Request/Response pairs written by the application.

**Question 8.** Why can XSS read CacheStorage?

**Answer:** CacheStorage belongs to the origin's storage. Same-origin scripts can use the Cache API to enumerate and read caches the application is permitted to access.

## 15. Summary

Caches can hold HTML, public assets, API responses, personal data, or page state snapshots. Distinguish the HTTP cache, Cache API/CacheStorage, application memory cache, and BFCache because each has a different manager, lifecycle, and deletion mechanism.

For sensitive HTTP responses, use `Cache-Control: no-store` and check shared caches as well. `private` still allows browser private caches to store; `no-cache` allows storing while forcing revalidation. The Cache API does not automatically follow HTTP caching directives, so service workers must use a static resource allowlist and never cache sensitive API responses under a blanket rule.

When logging out or switching accounts, terminate the session on the server, clear application state and app-owned CacheStorage, synchronize across tabs, and verify the session before displaying data. Same-origin XSS can read CacheStorage, so caches are not secret vaults. Minimize stored data, constrain cache keys, protect service workers, and test each cache layer with DevTools.

## References

1. [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): HTTP cache rules, freshness, validation, and `Cache-Control`.
2. [MDN — HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching): browser caches, `Cache-Control`, revalidation, and best practices.
3. [MDN — Cache API](https://developer.mozilla.org/en-US/docs/Web/API/Cache): Cache API and Request/Response operations.
4. [MDN — CacheStorage](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage): managing named caches.
5. [MDN — Service Worker API](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API): service worker lifecycle and offline caching.
6. [MDN — Back/forward cache](https://developer.mozilla.org/en-US/docs/Glossary/bfcache): page snapshots and navigation behavior.
7. [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): client-side storage and sensitive data risks.
