# Cache Storage — caching application assets and understanding privacy boundaries

> **Chapter:** Storage  
> **Objective:** Understand the Cache Storage API and how Request/Response pairs are stored for web applications; distinguish Cache Storage from the HTTP cache; manage caches inside a Service Worker; understand origin scope and storage partitioning by top-level site in third-party contexts; avoid using caches as secret vaults or tracking tools; test quotas, eviction, and real-world browser behavior.

## 1. What is Cache Storage?

The **Cache Storage API** is an API that allows JavaScript to store and look up named caches of Request/Response pairs. Applications can explicitly decide which resources are stored, when to update them, and when to delete them.

Cache Storage is commonly used with a Service Worker to:

- Serve the app shell and static assets offline.
- Reduce repeated downloads of CSS, JavaScript, fonts, or images.
- Build caching strategies such as cache-first or network-first.
- Provide an offline fallback page when the network is unavailable.

Cache Storage is not mandatory to use exclusively with a Service Worker. The API can be accessed from Window and worker contexts in a secure context. However, a Service Worker is the most common place to intercept network requests and decide whether to return a response from cache or network.

Example of opening a cache:

```js
const cache = await caches.open("app-assets-v1");
```

The cache name is an application-managed string. A single origin can have multiple caches with different names.

## 2. How does Cache Storage differ from the HTTP cache?

Both mechanisms store responses, but control differs:

| Characteristic | HTTP cache | Cache Storage API |
| --- | --- | --- |
| Who manages it? | Browser and HTTP caching rules | Application/Service Worker code |
| How items are stored | By request, response, and freshness policy | Explicit calls to `cache.put()`, `add()`, `addAll()` |
| How items are looked up | Browser decides automatically during network requests | Code calls `match()` or `caches.match()` |
| Expiration | Per Cache-Control, Expires, validators, and browser policy | Does not expire by age automatically; app must update/delete |
| Offline strategy | Browser may use cache per HTTP rules | App can proactively return saved responses |
| Deletion | Browser settings or HTTP cache management | `cache.delete()`, `caches.delete()` |

**The Cache Storage API does not automatically obey HTTP caching headers.** If code calls `cache.put()`, a response can be stored even if the server sent `Cache-Control: no-store`. Therefore, a Service Worker must explicitly skip sensitive endpoints and avoid writing those responses into Cache Storage.

The HTTP cache and Cache Storage are also two separate stores. Deleting a Service Worker-managed cache does not clear the browser's entire HTTP cache.

## 3. CacheStorage, Cache, and Request/Response

The API model consists of three components:

- `CacheStorage`: directory of named caches, accessed via the global `caches`.
- `Cache`: a collection of Request/Response pairs.
- `Request` and `Response`: the stored key and value.

Commonly used operations:

| API | Effect |
| --- | --- |
| `caches.open(name)` | Opens or creates a named cache |
| `caches.keys()` | Lists cache names |
| `caches.delete(name)` | Deletes an entire cache by name |
| `caches.match(request)` | Searches for a request across managed caches |
| `cache.match(request)` | Searches for a response in a specific cache |
| `cache.add(url)` | Fetches URL and stores the response |
| `cache.addAll(urls)` | Fetches and stores multiple URLs |
| `cache.put(request, response)` | Stores a Request/Response pair |
| `cache.delete(request)` | Deletes the entry matching the request |
| `cache.keys()` | Lists request keys in the cache |

Example storing and reading a same-origin public resource:

```js
async function cachePublicGuide() {
  const cache = await caches.open("public-guides-v1");
  const request = new Request("/guides/offline-basics.json");
  const response = await fetch(request);

  if (!response.ok || response.type !== "basic") {
    throw new Error("Response is not suitable for caching");
  }

  await cache.put(request, response.clone());
}

async function readPublicGuide() {
  const cache = await caches.open("public-guides-v1");
  return cache.match("/guides/offline-basics.json");
}
```

A response body is a consumable stream. Use `response.clone()` when you need both to return the response to the caller and save a copy in the cache.

## 4. Cache Storage has origin boundaries

The Same-Origin Policy continues to apply to Cache Storage. A document only accesses `CacheStorage` within its own storage context; a cross-origin website cannot open this origin's caches by guessing cache names.

For HTTP(S) URLs, an origin consists of:

- Scheme, e.g., `https`.
- Host, e.g., `app.example.com`.
- Port, e.g., `443` or `8443`.

Examples:

| Document | Relationship | CacheStorage |
| --- | --- | --- |
| `https://app.example.com` | Same origin as itself | Uses the app's storage context |
| `https://app.example.com/settings` | Same origin, different path | Uses the same origin storage context |
| `https://static.example.com` | Different host | Cannot directly read the app's cache |
| `http://app.example.com` | Different scheme | Cannot read the app's HTTPS cache |
| `https://app.example.com:8443` | Different port | Cannot read the cache on the default port |

Cache names do not create a new security boundary. Any script running in the same origin context can access caches permitted to that origin, regardless of which module created the cache name.

## 5. Is Cache Storage only for Service Workers?

No. `caches` can be used from:

- A web page's Window.
- A Service Worker.
- Certain browser-supported worker contexts.

Example from a page:

```js
const names = await caches.keys();
console.log(names);
```

Example from a Service Worker:

```js
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open("app-shell-v1").then((cache) =>
      cache.addAll(["/", "/offline.html", "/assets/app.css"])
    )
  );
});
```

The API is defined in the Service Worker specification, but that does not mean only Service Workers can use it. Whether accessed from Window or worker, data remains subject to origin boundaries and browser storage partitioning.

## 6. What is storage partitioning?

Previously, many forms of client-side state were keyed primarily by the resource's origin. If the same third party was embedded across multiple websites, it could store an identifier in its own storage and read it back when appearing on another website.

**Storage partitioning** adds the top-level site context to the storage key in third-party contexts. Thus, the same origin embedded under two different websites can receive two separate storage areas.

For example:

- The user opens `https://news.example`, which embeds `https://widget.partner.test`.
- The user opens `https://shop.example`, which also embeds `https://widget.partner.test`.
- In a browser with partitioning, the widget's storage in the news context can be separated from the widget's storage in the shop context.

The goal is to restrict third parties from correlating data across websites to track users or infer login state.

## 7. Storage keys in first-party and third-party contexts

Think of a storage key as potentially containing the resource's origin and the top-level site:

```text
First-party:
  top-level site = app.example
  resource origin = app.example

Third-party on site A:
  top-level site = news.example
  resource origin = widget.partner.test

Third-party on site B:
  top-level site = shop.example
  resource origin = widget.partner.test
```

The two third-party contexts share the same resource origin but have different top-level sites. The browser can place them into two separate partitions.

This is a conceptual model, not a guarantee that every browser uses the exact same key structure. Some implementations also factor in ancestor chains or cross-site status of nested frames. Do not write applications assuming an origin always has a single shared `CacheStorage` across all contexts.

## 8. Cache Storage in third-party iframes

Suppose `widget.partner.test` is embedded via an iframe:

```html
<iframe
  src="https://widget.partner.test/embed"
  title="Partner widget"
></iframe>
```

Code inside the iframe runs under the widget's origin. When calling:

```js
const cache = await caches.open("widget-cache-v1");
```

it operates on the widget's `CacheStorage` within the storage context granted to the iframe by the browser. In browsers with third-party storage partitioning, that context can be partitioned by top-level site.

Therefore:

- A widget embedded on site A should not assume it sees caches created when embedded on site B.
- A widget should not rely on Cache Storage to recognize users across websites.
- Cache data in an iframe is not a shared store with the parent page's cache.
- Storage partitioning does not grant the iframe permission to read the parent's DOM, cache, or data.

## 9. Third-party scripts and third-party iframes are different

Two integration methods are often confused:

### Loading a script via a script tag

```html
<script src="https://widget.partner.test/widget.js"></script>
```

This script executes in the embedding document's browsing context. It has JavaScript privileges for the host page's origin, not a separate origin like an iframe. If it calls `caches.open()`, it accesses the host page's `CacheStorage`.

This means a directly embedded third-party script can read or modify same-origin data that the host page can access. Only trust scripts from sources with clear justification and control versions/integrity.

### Embedding via an iframe

```html
<iframe src="https://widget.partner.test/embed"></iframe>
```

The iframe document runs under the widget's origin. It is constrained by SOP and the browser's own storage policies; storage may be partitioned by top-level site.

| Integration method | Code origin | CacheStorage accessed |
| --- | --- | --- |
| `<script src>` | Origin of the embedding page | Embedding page's CacheStorage |
| `<iframe src>` | Origin of the iframe | Iframe's CacheStorage in the active partition |

This is an important distinction when evaluating privileges of SDKs, analytics, ads, or partner widgets.

## 10. Storage partitioning and privacy boundaries

Partitioning helps reduce the ability to use shared state to link user activity across multiple top-level sites. If a third party cannot read the same cache state on two websites, it becomes harder to use Cache Storage as a cross-site identifier.

Partitioning can also change the behavior of legitimate integrations:

- A widget no longer sees data saved when the user visited it directly in a first-party context.
- Service Workers/caches of third-party embeds may be separated per embedding website.
- Certain legacy federated login or personalization flows may need redesign.
- A cache created in an iframe on site A will not necessarily be reused in an iframe on site B.

Partitioning does not replace SOP. It subdivides the state areas a single origin can use across different contexts; it does not allow one origin to read another origin's storage.

## 11. Browser differences and nested iframes

Browsers implement storage partitioning according to their own policies and versions. For example, Firefox describes partitioning storage APIs by top-level site; Chrome implements partitioning for storage and communication APIs in third-party contexts; WebKit also partitions third-party storage and Service Worker caches.

Some implementations also consider the ancestor chain. For instance, if site A embeds site B and B embeds A again, the browser does not necessarily treat the nested iframe A as first-party just because it is same-site with top-level A. An ancestor bit or similar component can be used to preserve the privacy boundary.

Therefore:

- Do not hardcode assumptions about partition counts or partition keys.
- Do not use results from one browser to conclude all browsers behave identically.
- Test top-level, direct iframes, and nested iframes.
- Track browser policy changes across version updates.

## 12. Storage Access API is not a way to read another origin's cache

A third-party iframe may need access to unpartitioned state for a legitimate use case, such as federated sign-in. The Storage Access API provides:

- `document.hasStorageAccess()`: checks whether the context currently has storage access.
- `document.requestStorageAccess()`: requests the browser to grant unpartitioned state access under supported conditions.

Minimal example:

```js
async function requestEmbeddedStorageAccess() {
  if (!document.hasStorageAccess || !document.requestStorageAccess) {
    return { supported: false, granted: false };
  }

  if (await document.hasStorageAccess()) {
    return { supported: true, granted: true };
  }

  try {
    // Call from an explicit user gesture when required by the browser.
    await document.requestStorageAccess();
    return { supported: true, granted: true };
  } catch {
    return { supported: true, granted: false };
  }
}
```

The Storage Access API has conditions and differs across browsers; some flows require transient user activation or previously granted permissions. Do not call it automatically on page load.

This API does not bypass SOP and does not allow an iframe to read the parent's or another origin's `CacheStorage`. Its purpose is to handle specific cases needing unpartitioned third-party state; do not use it as a cross-site cache synchronization mechanism. If a widget needs data, design a server API or a message protocol with proper origin and permission checks.

## 13. Partitioned cookies and Cache Storage are two different mechanisms

Cookies can be partitioned by top-level site, such as the CHIPS mechanism using the `Partitioned` attribute. That is a policy specifically for cookies.

Cache Storage is the Request/Response store of the Cache API. It is not a cookie jar and does not use the `Partitioned` attribute to control caches.

| Mechanism | Data | Goal |
| --- | --- | --- |
| Partitioned cookie | Cookies sent via HTTP and accessed under cookie rules | Allows an embed's cookies to have separate areas per top-level site |
| Cache Storage partitioning | Request/Response pairs in Cache API | Prevents third-party embed cache state from correlating activity across sites |
| Storage Access API | Permission to access unpartitioned third-party state | Supports certain integrations requiring first-party state inside embeds |

Do not assume enabling CHIPS causes `CacheStorage` to be shared or synchronized. Each API has its own storage rules.

## 14. Cache keys and matching rules

The Cache API finds entries based on a `Request` and matching options. By default, matching considers URL, method, and `Vary` headers per API rules.

Options that can affect results:

- `ignoreSearch`: ignores the query string when matching.
- `ignoreMethod`: ignores method differences.
- `ignoreVary`: ignores `Vary` headers.

Example:

```js
const cache = await caches.open("public-pages-v1");

const exact = await cache.match("/docs/page.html");
const byPathOnly = await cache.match("/docs/page.html?lang=vi", {
  ignoreSearch: true,
});
```

Only use `ignoreSearch: true` when the query string definitely does not alter the content. If the query contains locale, version, tenant, filters, or user identifiers, ignoring the query can return the wrong response.

Do not use `ignoreVary: true` carelessly. Servers may return different content based on `Accept-Language`, `Accept`, or other headers. Ignoring `Vary` can cause the cache to return the wrong representation.

## 15. Do not use cache names as security boundaries

Cache names only help applications organize data:

```js
await caches.open("public-assets-v2");
await caches.open("account-data-v1");
```

Two different names do not create two sandboxes. Same-origin scripts can call `caches.keys()`, open caches by name, and read/delete entries if allowed by the browser in that context.

Do not store secrets in a cache thinking only the module knowing the cache name can read them. Do not use cache names as access control or a substitute for authorization.

If an application needs to isolate data by user, tenant, or workspace, enforce authorization on the server and avoid storing sensitive responses in Cache Storage. Naming caches per user does not create a security boundary by itself.

## 16. XSS risks and cache poisoning

Same-origin JavaScript can access that origin's `CacheStorage`. If an attacker achieves DOM XSS or executes untrusted script in the origin, they can:

- Read cached responses and extract sensitive data.
- Write forged responses into the cache to alter content on subsequent visits.
- Delete caches or break the application's offline functionality.
- Overwrite static assets if a Service Worker accepts unchecked requests.
- Persist malicious content even after the initial attack vector disappears.

Cache Storage does not automatically verify whether content is trustworthy. Applications must control request sources, response types, cacheable routes, and update workflows.

Countermeasures:

- Only cache clearly defined resources.
- Validate origin, method, status, and response type before storing.
- Never cache responses designated arbitrarily by user messages or input.
- Use CSP, output encoding, and Trusted Types to reduce script injection risks.
- Use SRI for static scripts from CDNs when appropriate; Cache API does not replace SRI.
- Treat Service Worker scripts and deployment pipelines as privileged code.

## 17. Do not store sensitive data in Cache Storage

Avoid caching:

- Access tokens, refresh tokens, or session secrets.
- Account pages, invoices, transaction histories, or personalized responses.
- API responses depending on cookies/sessions where the cache key does not distinguish users.
- Medical, financial, or personally identifiable data.
- Tenant- or role-restricted content without a separately evaluated secure cache design.

Common risk: a Service Worker caches user A's response, and later user B shares the browser profile or device and receives the stale response.

For private APIs, have the Service Worker go straight to the network and avoid writing responses into Cache Storage. Servers can configure `Cache-Control: no-store` for sensitive responses, but remember that the Cache API does not obey this header automatically; application code must still explicitly skip caching.

## 18. Logout and cleaning up user data

Logout must address both server sessions and any remaining client-side data:

1. Invalidate or revoke sessions/tokens on the server.
2. Cancel in-flight requests and clear related application state.
3. Delete private caches if the application created them.
4. Delete user-specific data in IndexedDB/`localStorage` if any exists.
5. Ensure the Service Worker does not continue serving private responses from cache.
6. Navigate to the login page or logged-out state.

Example deleting an application-owned cache:

```js
async function clearPrivateCache() {
  await caches.delete("private-api-v1");
}
```

If the application only caches the public app shell, there is no need to wipe all static caches on every logout. Distinguish public caches from per-session data.

Deleting caches does not revoke server sessions and does not guarantee all copies of data have vanished from memory, logs, the HTTP cache, or other storage. Logout must be designed end-to-end.

## 19. Caching opaque and cross-origin responses

Cross-origin no-CORS fetches can produce opaque responses. Scripts cannot normally read the status, headers, or body of such responses.

If an application stores an opaque response in Cache Storage in a browser-permitted flow, the app still cannot inspect its contents to verify the data. Therefore:

- Do not treat opaque responses as verified content.
- Do not use opaque responses for APIs whose data must be read.
- If you need to inspect responses or apply business logic, use proper CORS.
- Only cache cross-origin resources when you understand the request mode, CORS/CORP, and document policies.

CORP and COEP can affect whether cross-origin resources are permitted to load/embed in certain contexts. Cache Storage does not bypass those rules.

## 20. Quotas, eviction, and retention lifetime

Cache Storage is persistent storage within browser capabilities, but **data is not guaranteed to persist forever**.

Browsers may:

- Limit storage per origin or partition.
- Reject operations when exceeding quota.
- Delete data when the device runs low on storage.
- Delete data when the user clears site data.
- Apply different policies in private browsing or embedded contexts.

Applications can estimate storage usage:

```js
async function inspectStorageUsage() {
  if (!navigator.storage?.estimate) return null;

  const { usage, quota } = await navigator.storage.estimate();
  return { usage, quota };
}
```

Persistent storage can be requested if appropriate:

```js
async function requestPersistentStorage() {
  if (!navigator.storage?.persist) return false;
  return navigator.storage.persist();
}
```

Browsers decide whether to grant persistent storage. Do not treat `persist()` as an absolute guarantee and do not store unique data that the product cannot reconstruct.

## 21. Cache entries do not expire automatically

The Cache API does not automatically enforce freshness lifetimes via `Cache-Control` like the HTTP cache. Entries typically persist until deleted by code, evicted by the browser, or cleared by the user.

Applications need to:

- Use versioned cache names.
- Delete old cache versions when a new Service Worker activates.
- Define resource update policies.
- Restrict which URL types are stored.
- Clean up stale or unused entries.
- Handle quota errors and cache misses.

Do not use cache entries as a source of truth for business state. Critical data must be re-verified with the server when needed.

## 22. Service Worker example: cache app shell, do not cache private APIs

The example below caches only same-origin static resources under `/assets/`. Navigations always try the network first and only use the public offline page when the network fails. API requests are never written to the cache.

```js
const CACHE_NAME = "app-shell-v3";
const CACHE_PREFIX = "app-shell-";
const APP_SHELL = [
  "/offline.html",
  "/assets/app.css",
  "/assets/app.js",
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(APP_SHELL);
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(
      names
        .filter((name) => name.startsWith(CACHE_PREFIX) && name !== CACHE_NAME)
        .map((name) => caches.delete(name)),
    );
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== "GET" || url.origin !== self.location.origin) {
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith((async () => {
      try {
        return await fetch(request);
      } catch {
        const cache = await caches.open(CACHE_NAME);
        return (await cache.match("/offline.html")) ??
          new Response("Offline", { status: 503 });
      }
    })());
    return;
  }

  if (!url.pathname.startsWith("/assets/")) return;

  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(request);
    if (cached) return cached;

    const response = await fetch(request);
    if (response.ok && response.type === "basic") {
      try {
        await cache.put(request, response.clone());
      } catch {
        // Cache failure must not break the network response.
      }
    }
    return response;
  })());
});
```

This example avoids caching API routes and only stores same-origin static assets. When deploying, synchronize cache versions with build artifacts; if a new HTML page requests old assets or vice versa, a compatible deployment strategy is needed.

## 23. Cache versioning and cleanup

Cache names should be tied to the version of the app shell or asset group:

```js
const CACHE_NAMES = {
  shell: "app-shell-v3",
  images: "public-images-v2",
};
```

When a new Service Worker activates:

1. List caches via `caches.keys()`.
2. Keep current cache versions.
3. Delete old caches matching the prefix owned by the application.
4. Do not delete caches belonging to libraries or other same-origin apps unless owned by you.

Example:

```js
async function deleteOldAppCaches() {
  const keep = new Set(["app-shell-v3", "public-images-v2"]);
  const names = await caches.keys();

  await Promise.all(
    names
      .filter((name) => name.startsWith("app-") && !keep.has(name))
      .map((name) => caches.delete(name)),
  );
}
```

Do not blindly delete all caches regardless of name if the origin hosts multiple applications or modules sharing the storage scope.

## 24. Cache Storage and other storage APIs

| API | Data | Primary role |
| --- | --- | --- |
| Cache Storage | Request/Response | Cache resources and responses for offline use |
| localStorage | String key/value | Small configurations, synchronous |
| sessionStorage | Per-tab/origin string key/value | Short-lived per-tab state |
| IndexedDB | Structured object stores | Large data, queries, and transactions |
| Cookies | Key/value sent per HTTP rules | Sessions and server/client state |
| Storage Access API | Permission for unpartitioned state in embeds | Supports certain third-party integrations |

Do not use Cache Storage instead of IndexedDB for data needing structured queries or transactions. Do not use Cache Storage instead of cookies/sessions for authentication. Choose APIs based on purpose and threat model.

## 25. Testing Cache Storage and storage partitioning

Practice in a local/staging environment with origins you control. Do not use real tokens or user data.

### Step 1 — Verify secure context

Open the Console:

```js
console.log(window.isSecureContext);
console.log("caches" in window);
```

`CacheStorage` typically requires a secure context. Localhost is treated by browsers as a trustworthy development environment under secure context rules.

### Step 2 — Create a cache in a first-party context

Visit the widget origin directly at top-level, then:

```js
const cache = await caches.open("partition-lab-v1");
await cache.put(
  "/marker",
  new Response("created in first-party context"),
);
console.log(await cache.keys());
```

### Step 3 — Embed the same origin on site A

Create a top-level page on origin A and embed the widget via an iframe. Inside the iframe, open the same cache name and check for the marker. Record whether the browser uses separate storage for the third-party context.

### Step 4 — Embed on site B

Repeat with top-level site B. Compare results with site A and the first-party context. In browsers with storage partitioning, third-party contexts may not see the same cache state.

### Step 5 — Compare script tags and iframes

Try loading a script from the widget origin via a `<script>` tag and an iframe from the same origin. Check:

- The script tag runs in the parent page's origin.
- The iframe runs in the widget's origin.
- `CacheStorage` accessed corresponds to the code's browsing context.

### Step 6 — Test Service Workers and nested iframes

Try registering a Service Worker in a browser-supported context. Then create a nested iframe A -> B -> A and observe partitioning/policy behavior. Some browsers may restrict registration or partition Service Workers in third-party contexts.

### Step 7 — Inspect DevTools

Open DevTools -> Application/Storage:

- Cache Storage: view cache names and request entries.
- Service Workers: view registrations, scopes, and worker states.
- Storage: view quota/usage if provided by the browser.
- Network: determine whether responses came from a Service Worker, Cache Storage, or network.

Tab names and visibility differ across browsers. Test additionally in a separate profile or appropriate privacy mode; do not alter security settings on your daily-use profile just to force results.

## 26. Troubleshooting common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `caches.open()` throws SecurityError | Not in a secure context or browser restricts storage | Use HTTPS/localhost and check browser support |
| Cache exists at top-level but missing in iframe | Third-party storage partitioning or browser policy | Check top-level site, iframe context, and browser privacy policy |
| Widget sees cache on site A but not on site B | Cache is partitioned by top-level site | Do not rely on cross-site shared cache; design appropriate sync APIs |
| CDN script sees parent page's cache | Script executes in the embedder's origin | Evaluate third-party script privileges; consider iframe isolation |
| Stale response is still returned | Cache API does not auto-expire by Cache-Control | Version caches, update entries, and delete old versions |
| Private API returns stale data after logout | Service Worker cached personalized responses | Bypass API/private routes and clear session-scoped data |
| `Cache.put()` fails | Quota, invalid request, or unacceptable response | Catch errors, validate Request/Response, and check quota |
| Asset updated but browser still uses old copy | Cache name/version unchanged or entry not deleted | Version caches and synchronize deployments |
| Two caches for same URL return different results | Searching unspecified cache or differing Vary headers | Open the specific cache and inspect Request/Vary |
| Offline page not displayed | Offline asset not precached or install failed | Inspect install event and `addAll` responses |
| Storage Access API denies permission | Browser policy, missing user activation, or unmet requirements | Handle rejection and design fallback |

## 27. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Cache Storage is the HTTP cache." | Cache Storage is code-managed storage; the HTTP cache is browser-managed under HTTP rules. |
| "Cache-Control: no-store prevents Cache.put()." | Cache API does not automatically obey HTTP caching headers; code must explicitly skip storing. |
| "Cache names are sandboxes." | Same-origin scripts can access multiple caches within their storage context. |
| "CacheStorage only works in Service Workers." | Window and workers can also access the API in supported environments. |
| "An origin has only one shared cache across all websites." | Third-party storage partitioning can isolate storage by top-level site and context. |
| "Same origin always means same partition." | In third-party contexts, browsers may include top-level site or ancestor state in the storage key. |
| "CDN scripts have their own origin." | Script tags run in the embedding page's browsing context/origin; iframes have their own document origin. |
| "Storage Access API lets an iframe read the parent's cache." | The API does not break SOP and does not grant access to another origin's storage. |
| "Cache API automatically deletes old entries." | Apps must version, update, and clean up; browsers may also evict entries. |
| "Cache is a safe place to store tokens." | Same-origin XSS can read caches; do not use Cache Storage as a secret vault. |
| "Offline caches always persist." | Quotas, eviction, private mode, and user settings can cause caches to disappear. |

## 28. Cache Storage implementation checklist

- Only cache public resources or data whose access permissions have been explicitly evaluated.
- Distinguish Cache Storage from the HTTP cache; do not rely on `Cache-Control` to control Cache API.
- Cache only necessary requests, preferring GET and URL allowlists.
- Validate origin, status, response type, and content before storing.
- Do not use cache names as security boundaries or authorization.
- Do not cache tokens, personalized responses, or session-sensitive data.
- Bypass API/private routes in Service Worker `fetch` handlers.
- Use versioned cache names and clean up only prefixes owned by the application.
- Use `clone()` when a response must be both returned and cached.
- Keep default matching on query strings and `Vary`; only ignore them when proven safe.
- Handle quota errors, eviction, cache misses, and offline fallbacks.
- Understand that script tags run under the embedder's origin; use iframes when origin isolation is needed.
- Test first-party, third-party iframes, different top-level sites, and nested frames.
- Do not rely on the Storage Access API to share `CacheStorage` across origins.
- Use CSP, SRI, and Service Worker script controls to reduce cache poisoning risks.
- Inspect Network/Application panels on target browsers and after privacy policy changes.

## 29. Self-check questions

1. How does Cache Storage differ from the HTTP cache in control and expiration?
2. What roles do `CacheStorage`, `Cache`, and `Request`/`Response` play?
3. Why does the Cache API not automatically obey `Cache-Control: no-store`?
4. How does the Same-Origin Policy restrict access to `CacheStorage`?
5. What problem does adding top-level site to the storage boundary via storage partitioning solve?
6. Why might the same third-party iframe see different caches on site A and site B?
7. How do script tags and iframes differ regarding code origin?
8. Why is a cache name not a security boundary?
9. How can XSS read or write same-origin `CacheStorage`?
10. Why should personalized API responses not be cached?
11. What cases can the Storage Access API solve, and what does it not do?
12. How is Cache API matching affected by query strings and `Vary`?
13. Why must caches be versioned and old entries cleaned up?
14. How does browser eviction affect offline features?
15. Which contexts should be tested to verify storage partitioning?

## References

- [MDN — Cache](https://developer.mozilla.org/en-US/docs/Web/API/Cache)
- [MDN — CacheStorage](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage)
- [MDN — State Partitioning](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/State_Partitioning)
- [MDN — Storage quotas and eviction criteria](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria)
- [MDN — Storage Access API](https://developer.mozilla.org/en-US/docs/Web/API/Storage_Access_API)
- [Chrome Privacy Sandbox — Storage Partitioning](https://privacysandbox.google.com/cookies/storage-partitioning)
- [W3C — Service Workers](https://www.w3.org/TR/service-workers/)

**Remember:** Cache Storage is a code-managed Request/Response store inside the browser's storage context. SOP restricts access by origin; storage partitioning can subdivide further by top-level site in third-party contexts to curb tracking and side-channel leaks. Script tags run under the embedding page's origin, whereas iframes have their own origin. Caches are not secret vaults: same-origin XSS can read/write caches, Cache API does not automatically obey `Cache-Control`, and entries do not expire on their own. Cache only necessary data, version and clean up explicitly, avoid sensitive responses, and test both first-party and third-party contexts on target browsers.
