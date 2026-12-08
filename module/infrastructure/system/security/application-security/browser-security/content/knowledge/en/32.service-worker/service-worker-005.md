# Cache poisoning in Service Workers: causes, impact, and defenses

**Chapter:** Service worker  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyze security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

**Service Worker cache poisoning** occurs when untrusted, out-of-context, or manipulated content is written into Cache Storage, and the Service Worker subsequently continues distributing that content for legitimate requests. A wrong response can outlive the original request, be reused when the user navigates or goes offline, and affect many subsequent page loads.

The root cause usually lies in the application's caching logic: the cache key ignores query strings or important headers; the handler stores every response without checking status, origin, content type, or authentication state; personalized responses are cached; or a shared cache is used across multiple resource groups. Once a malicious response enters the cache, a `cache-first` strategy or offline fallback can continue returning that response even after the server has been fixed.

Cache poisoning can lead to forged content display, stored XSS when HTML/script content is served inside a trusted origin, data leakage across users or tenants, application version mismatches, and broken offline flows. The severity of impact depends on the type of cached resource and the privileges of code executed in the document.

This lesson focuses on Cache Storage managed by a Service Worker, how requests are matched against cache entries, common design mistakes, how to validate responses before storing them, and procedures for detecting, cleaning, and safely updating caches.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain Service Worker cache poisoning and distinguish it from HTTP/proxy cache poisoning.
2. Describe how a Service Worker, Cache Storage, and fetch events cooperate to store and return responses.
3. Identify cache-key confusion caused by query strings, the `Vary` header, methods, or origins.
4. Detect errors when caching error responses, redirects, opaque responses, personalized data, or unverified content.
5. Explain why `Cache-Control: no-store` does not automatically prevent an application-invoked `Cache.put()` call.
6. Write cache allowlist rules by method, origin, path, content type, and data policy.
7. Manage cache versions, activation, cleanup, and invalidation without accidentally deleting other caches.
8. Test for cache poisoning using DevTools, a test matrix, and browser automation.
9. Run a safe lab simulating cache-key confusion and verify the fix.

## 2. Service Worker and Cache Storage

### 2.1. Where does the Service Worker sit in the request flow?

A Service Worker is a script running in a separate worker environment with no direct DOM access. Once registered, installed, and activated, it can control page clients within its scope. When a controlled client issues a request, the Service Worker can receive the `fetch` event, call the network, return a response from Cache Storage, or combine multiple sources.

Cache Storage is an API that stores Request/Response pairs per origin and browser storage partition. The application explicitly names caches, adds requests/responses, and decides when to delete them. The browser may enforce quota limits or evict data; Cache Storage is not permanent storage.

Simplified flow:

```mermaid
flowchart TD
  A["Page controlled by Service Worker"] --> B["Fetch event"]
  B --> C{"Cache policy"}
  C -->|"Cache hit"| D["Cache Storage response"]
  C -->|"Cache miss"| E["Fetch network"]
  E --> F{"Validate response"}
  F -->|"Pass"| G["Store eligible response"]
  F -->|"Fail"| H["Do not cache"]
  G --> I["Return response"]
  H --> I
  D --> I
```

A Service Worker can serve a response without sending a request to the server. Therefore, if the cache holds an incorrect response, fixing the backend will not necessarily immediately fix the content the browser is returning from cache.

### 2.2. Cache Storage differs from the HTTP cache

| Characteristic | Cache Storage / Service Worker | HTTP browser/proxy cache |
| --- | --- | --- |
| Who decides to store? | Application logic calling the Cache API | Browser or intermediary per HTTP caching semantics |
| Keys and matching | Request/Response plus `Cache.match` options | HTTP cache key and HTTP caching rules |
| Strategy | Programmed by the Service Worker | Implemented by the browser/proxy |
| `Cache-Control` | Cache API does not automatically enforce freshness/no-store when the app calls `put` | Used according to HTTP caching rules |
| Deletion and versioning | Application manages cache names and entries | Per browser/proxy cache mechanisms |

Do not assume a response with `Cache-Control: no-store` cannot end up in Cache Storage. If the Service Worker calls `cache.put(request, response.clone())`, the application itself must inspect and respect the server's storage directives before writing. The Cache API does not automatically enforce HTTP caching policies on the application's behalf.

### 2.3. Origin and scope boundaries

A Service Worker can only be registered from a script same-origin with the document and in a secure context; `localhost` is treated as a trusted environment for development. Scope determines which clients the worker can control, not a separate Cache Storage area.

Cache Storage is partitioned by origin/storage partition, not by Service Worker name. Same-origin scripts can access that origin's Cache Storage if permitted by the browser. Thus, a narrow scope is not an isolation boundary between same-origin applications; avoid treating secret cache names or scopes as an access-control mechanism.

A malicious script running same-origin, such as via XSS, can call the Cache API to read, write, or delete caches within the origin. If the Service Worker itself is compromised, it can intercept requests and distribute arbitrary responses to in-scope clients. This is why protecting the origin, registration script, and caching logic are all critical.

## 3. How does cache poisoning happen?

### 3.1. Common prerequisites

A cache poisoning scenario typically requires at least one of the following conditions:

- An attacker can influence the request or response placed into cache, e.g., via user-controlled parameters, uploaded content, or a compromised endpoint.
- The cache key does not fully capture the factors that alter the response content.
- The Service Worker stores responses without checking source, status, redirects, content type, or data classification.
- A same-origin script can write to the cache, e.g., XSS or a compromised dependency.
- Old caches continue to be used after the underlying content or Service Worker logic has been fixed.

A properly configured HTTPS connection protects responses from being directly altered in transit by a typical network attacker. Cache poisoning should not be described as if anyone on the same network can arbitrarily write to the Cache Storage of an HTTPS site. There must be a path to influence the response, the cache key, or a script permitted to write to the cache.

### 3.2. Scenario 1: ignoring the query string in the cache key

Suppose an API returns a banner based on a query parameter:

- `/api/banner?variant=welcome` returns welcome content.
- `/api/banner?variant=untrusted` returns user-supplied content or untrusted data.

The Service Worker uses:

```javascript
const cached = await cache.match(event.request, {
  ignoreSearch: true
});
```

With `ignoreSearch: true`, the query string no longer participates in matching. If the `variant=untrusted` request is stored first, the `variant=welcome` request can receive the same cache entry. This is cache-key confusion: two requests with different business meanings are treated as one key.

If the untrusted content is HTML or JavaScript rendered/executed in the application's origin, the impact can be severe. Even if it is only JSON, the application can still display wrong content, apply the wrong configuration, or mix data across contexts.

### 3.3. Scenario 2: caching responses without validation

A simple handler might store every response:

```javascript
const response = await fetch(event.request);
await cache.put(event.request, response.clone());
return response;
```

This logic does not check:

- Whether the response was successful.
- Whether the final URL after redirects still belongs to the expected origin.
- Whether the response has the expected content type for the resource.
- Whether it is personalized content or carries `Cache-Control: no-store/private`.
- Whether the request belongs to the allowlist of cacheable resources.
- Whether the response is opaque, partial, or an error page returned by a proxy/login page.

A 404 response, login page, CDN error page, or user-controlled content can be stored under the cache key of a valid resource. When the backend recovers, the Service Worker may continue returning the stored response.


### 3.4. Scenario 3: missing distinguishing factors in the response

An endpoint can return different content depending on request headers or state:

- `Accept-Language` determines the language.
- `Accept` determines the representation.
- Cookies or Authorization tie to the logged-in user.
- Tenant or context headers sent by the application determine which organization's data is returned.

If the response varies by headers yet the cache does not preserve that distinction, one client may receive another client's representation. HTTP provides the `Vary` header to describe which request headers affect representation. The Cache API also uses `Vary` when matching by default; however, code can disable it with `ignoreVary: true`, or the server may fail to declare `Vary` properly.

For responses dependent on cookies, authorization, tenant, or user, the safe approach is usually not placing them into a shared cache. Do not rely on a missing or misconfigured `Vary` header to isolate personal data.

### 3.5. Scenario 4: mistakenly caching auth responses or redirects

A request to fetch JavaScript can be redirected by a proxy or backend to a login page. If the Service Worker stores the final response without checking the URL and content type, the cache can hold login HTML under the JavaScript file's key. Subsequent users receive HTML where the application expects JavaScript.

Similar situations occur with CDN error pages, maintenance pages, cross-host redirects, or 200 responses containing error messages. Checking `response.ok` alone is not enough to determine whether the response is semantically valid: a login page can return 200 and `text/html`.

### 3.6. Scenario 5: user-controlled content stored as a trusted resource

An application may cache user-uploaded avatars, documents, previews, or HTML. If served from a sensitive same-origin context, an HTML/SVG file can become stored XSS or a spoofed interface. The Service Worker keeps that response in cache and continues distributing it even when the user returns later.

For uploaded content, separate origins, restrict file types, validate and re-encode images, use `Content-Disposition: attachment` where appropriate, and do not cache untrusted active content as part of the app shell. Caching does not make untrusted data safe.

### 3.7. Scenario 6: old caches persist after a bug fix

Changing Service Worker code does not automatically clear all old Cache Storage entries. The new worker is only installed and activated according to its lifecycle; tabs currently controlled by the old worker may keep running until transitioning to the new worker. Old caches can remain if the activation handler does not delete the right namespace/version.

Unregistering a Service Worker also does not mean deleting Cache Storage. These are two separate operations. When responding to cache poisoning, you must update the worker, delete the affected caches, and verify clients no longer receive stale responses.

## 4. Cache keys and matching rules

### 4.1. Default Cache API matching

The Cache API matches a Request against cache entries based on the URL and relevant HTTP rules, including `Vary`. By default, the query string is preserved, the method is not ignored, and `Vary` is considered. Options like `ignoreSearch`, `ignoreMethod`, and `ignoreVary` can alter matching.

Example:

```javascript
const exact = await cache.match(request);

// Risky if the query distinguishes content:
const looseQuery = await cache.match(request, {
  ignoreSearch: true
});

// Risky if the response has Vary:
const looseHeaders = await cache.match(request, {
  ignoreVary: true
});
```

Use default matching unless there is a specific reason and you have proven the ignored parts do not affect representation. Do not use `ignoreSearch: true` for endpoints with meaningful query parameters such as user, tenant, locale, version, filter, or content. Do not use `ignoreVary: true` when the server uses `Vary` to distinguish representations.

### 4.2. Method and response type

The Cache API is designed primarily for GET requests. `Cache.put()` rejects requests with methods other than GET; therefore, do not use Cache Storage to cache POST results or state-changing requests.

Distinguish the operations:

- `cache.add()` and `cache.addAll()` fetch requests and add successful responses; unsuccessful and opaque responses are rejected per API rules.
- `cache.put()` lets the application manually insert a response into cache, including some responses that `add()` would reject. Therefore, validate status, type, and content before calling it.
- `Cache.put()` does not accept responses with status `206 Partial Content`; do not cache range responses as a complete file.

Do not treat `put()` not throwing an error as proof that the content is valid. Validation must occur before writing.

### 4.3. Opaque responses and cross-origin resources

Cross-origin requests using `no-cors` can return an opaque response: JavaScript cannot read the status, headers, or body. `Cache.put()` can store an opaque response, but the application cannot verify the content or status in the usual way.

Avoid caching opaque responses for sensitive data or resources that affect application logic. If you must cache a public cross-origin resource, do so only with a controlled origin and path, understand the verification limits, and consider CORS/SRI or self-hosting. Do not use an opaque response as proof that the server returned valid content.

### 4.4. Avoid searching across all caches

`caches.match(request)` searches across caches in the origin's Cache Storage. If multiple application versions or modules share an origin, a stale entry in another cache could be returned unexpectedly.

Prefer opening a clearly named cache and calling `cache.match(request)` on that specific cache. Separate namespaces for app shell, static assets, and runtime data. Do not use user-supplied cache names and do not rely on cache ordering to determine priority.

### 4.5. Cache keys must reflect the representation

Before caching a request, answer:

1. Does the URL path uniquely identify the resource?
2. Does the query string alter the content?
3. Which headers alter the representation, and does the server declare `Vary` accurately?
4. Does the response depend on cookies, Authorization, tenant, or login state?
5. Could the request redirect to another host or content type?
6. Can a build-hashed asset URL be used instead of a dynamic key?

If you cannot define a complete and safe cache key, do not cache that response. For personalized APIs, network-only is usually simpler and safer than trying to construct multi-dimensional keys manually.

## 5. Defenses: cache only allowed and validated responses

### 5.1. Build a resource allowlist

Start with a list of resources that truly require offline/cache support. Typically cacheable:

- Built JavaScript/CSS files with content-hashed filenames.
- Static fonts or images owned by the application.
- Version-controlled app shell containing no personal data.
- Select public resources with clear schemas and freshness policies.

Do not cache by default:

- APIs returning data by user, tenant, cookie, or Authorization.
- HTML for login, account, payment, or personal-data pages.
- CSRF tokens, access tokens, refresh tokens, session identifiers, and secrets.
- Untrusted uploaded content, HTML/SVG previews, or arbitrary responses from user-entered URLs.
- Redirect responses, error responses, partial responses, or unevaluated opaque responses.

Do not cache every GET just because the method is GET. GET can return personalized data or dynamic content.

### 5.2. Validate requests before fetching/caching

Before handling runtime caching, verify:

1. Method is GET.
2. Origin is the expected origin.
3. Path is in a specific allowlist.
4. Query string either carries no distinguishing data or is preserved in the cache key.
5. Request does not belong to auth APIs, account data, or transactional routes.
6. Destination/resource type matches the category of resource being cached.

Do not construct cache keys by stripping queries or headers to "increase cache hits" unless proven they do not affect content. Use hashed filenames and full URLs for static assets.

### 5.3. Validate responses before writing

A response should only be cached when it satisfies conditions for the use case:

- Status is strictly 200 for standard static resources.
- `response.type` is `basic` if accepting only same-origin responses.
- `response.redirected` is false and `response.url` still belongs to the expected origin.
- Content-Type matches the resource type in the manifest.
- Response does not carry `no-store`, `private`, or `no-cache` directives unless the application implements corresponding rules.
- Not an opaque, partial, or error response.
- Request is on the allowlist and the representation has a safe cache key.

`response.ok` only indicates status in the 200–299 range; it does not prove the body has the right type or content. A login page can return 200 `text/html` for a request that should have been JavaScript.

### 5.4. Respect Cache-Control in Cache API logic

Cache Storage does not automatically enforce freshness, `max-age`, `no-cache`, `private`, or `no-store` like an HTTP cache. The application must read and interpret response headers before calling `put`, enforce its own TTL, or perform revalidation.

For resources with `no-store`, do not write to Cache Storage. For `private` or account-dependent data, do not cache by default; if the product has specific offline requirements, establish a threat model, partition data by account, purge on logout/account switch, and verify access rights on every use. Client storage can still be read by XSS.

For `no-cache`, the response may be stored but must be revalidated before use per HTTP semantics. If the Service Worker does not implement revalidation, do not store that response as if it were fresh.

### 5.5. Use dedicated caches and default matching

Name caches by application, data type, and version:

- `shop-static-v5`
- `shop-shell-v5`
- `shop-public-data-v2`

Use `caches.open()` with a defined name and `cache.match(request)` on that specific cache. Do not use global `caches.match()` when multiple caches could contain the same URL. Do not use user-supplied cache names or URLs.

Keep the defaults `ignoreSearch: false`, `ignoreVary: false`, and do not ignore the method. If a response includes `Vary`, let the Cache API apply default matching. If you cannot guarantee `Vary` fully describes the representation, do not cache that response.

### 5.6. Cache versions and safe updates

Use a new cache name for every build that changes content or cache schema. During `install`, fetch and validate the assets to precache. If any mandatory asset is invalid, fail the install and keep the previously active worker running.

During `activate`, delete only old caches belonging to the namespace owned by the application itself. Do not delete all of Cache Storage because the same origin may hold caches from other apps/modules. Do not rely on cache names to protect data; same-origin scripts can still access Cache Storage.

### 5.7. Choose caching strategies by resource type

| Strategy | Behavior | Risks to control |
| --- | --- | --- |
| Cache-first | Return cache first, network on miss | Malicious/stale entries can persist for a long time |
| Network-first | Try network, fall back to cache on error | May store error responses or redirects if unvalidated |
| Stale-while-revalidate | Return cache immediately, update in background | Users still see stale content; background updates must be validated |
| Network-only | Always go to network | Suitable for sensitive data/dynamic APIs not needing offline support |

No strategy is automatically safe. The same strategy can be safe or dangerous depending on cache keys, response validation, and data type. For personalized APIs, network-only is usually the better default.

### 5.8. Preserve good caches when updates fail

In stale-while-revalidate, replace the old entry only after the new response passes validation. If the network returns 500, login HTML, a redirect, or the wrong content type, keep the previously valid cached copy or return an error by design; do not write an error response into cache just to have a fresh entry.

If TTLs are needed, store write-time metadata or use timestamps/versions in a manifest. The Cache API does not expire entries by `Cache-Control`; the application must track data age itself and delete expired entries.

### 5.9. CSP, SRI, and integrity as supplementary layers

CSP restricts which script/style sources a document is allowed to load and execute. Subresource Integrity (SRI) can verify the hash of certain script or stylesheet resources referenced via the `integrity` attribute. For critical assets, content-hashed URLs and trusted manifests help detect version mismatches.

These mechanisms reduce impact or detect tampered content in certain flows, but they do not fix a broken cache key, do not automatically delete poisoned cache entries, and do not protect every API/HTML response. Combine integrity with allowlists, response validation, cache versioning, and invalidation. Do not treat CSP/SRI as an excuse to cache unverified responses.
## 6. Example Service Worker with response validation

The example below caches only a list of same-origin assets built with content-hashed filenames. APIs, account routes, URLs with queries, and cross-origin responses are excluded from runtime caching. This is an illustrative baseline; manifests and content types must match the application's actual build.

```javascript
const STATIC_CACHE = "shop-static-v5";

const STATIC_ASSETS = new Map([
  ["/assets/app.8c31a2.js", "text/javascript"],
  ["/assets/app.8c31a2.css", "text/css"],
  ["/assets/logo.71a9f0.svg", "image/svg+xml"]
]);

async function isCacheableStaticAsset(request, response, expectedType) {
  const requestUrl = new URL(request.url);

  if (request.method !== "GET") return false;
  if (requestUrl.origin !== self.location.origin) return false;
  if (requestUrl.search !== "") return false;

  if (response.status !== 200) return false;
  if (response.type !== "basic") return false;
  if (response.redirected) return false;

  const finalUrl = new URL(response.url);
  if (finalUrl.origin !== self.location.origin) return false;

  const contentType = (response.headers.get("content-type") || "")
    .split(";")[0]
    .trim()
    .toLowerCase();

  if (contentType !== expectedType) return false;

  const cacheControl = response.headers.get("cache-control") || "";
  if (/(?:^|,)\s*(?:no-store|private|no-cache)\b/i.test(cacheControl)) {
    return false;
  }

  const vary = response.headers.get("vary") || "";
  if (vary.split(",").some(value => value.trim() === "*")) {
    return false;
  }

  return true;
}

self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(STATIC_CACHE);

    try {
      for (const [path, expectedType] of STATIC_ASSETS) {
        const request = new Request(path, { cache: "reload" });
        const response = await fetch(request);

        if (!await isCacheableStaticAsset(request, response, expectedType)) {
          throw new Error("Static asset failed cache validation: " + path);
        }

        await cache.put(request, response.clone());
      }
    } catch (error) {
      await caches.delete(STATIC_CACHE);
      throw error;
    }
  })());
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const cacheNames = await caches.keys();

    await Promise.all(
      cacheNames
        .filter(name =>
          name.startsWith("shop-static-") && name !== STATIC_CACHE
        )
        .map(name => caches.delete(name))
    );

    await self.clients.claim();
  })());
});

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);
  const expectedType = STATIC_ASSETS.get(url.pathname);

  // Cache only same-origin GETs matching a path in the manifest with no query.
  if (
    request.method !== "GET" ||
    url.origin !== self.location.origin ||
    !expectedType ||
    url.search !== ""
  ) {
    return;
  }

  event.respondWith((async () => {
    const cache = await caches.open(STATIC_CACHE);
    const cached = await cache.match(request);

    if (cached) return cached;

    const response = await fetch(request);

    if (await isCacheableStaticAsset(request, response, expectedType)) {
      await cache.put(request, response.clone());
    }

    return response;
  })());
});
```

Key takeaways:

- The manifest strictly limits the paths and MIME types that are cached.
- Matching uses defaults; queries and `Vary` are not ignored.
- Redirects, opaque responses, non-200 statuses, different origins, or wrong content types are not written.
- Cache names are versioned; activation deletes only old caches in the `shop-static-` namespace.
- APIs and personalized content are not runtime-cached in this example.

In real applications, use an asset manifest generated by the build pipeline. If assets have version queries or header variants, design corresponding keys and validation instead of ignoring those factors.

## 7. Lifecycle, updates, and cache cleanup

### 7.1. Install and activate

During `install`, the Service Worker prepares required resources. If a mandatory asset fails to load or fails validation, you can reject the promise passed to `event.waitUntil()` so installation fails. The currently active worker continues serving clients per browser lifecycle.

During `activate`, clean up old-version caches belonging to the application's namespace. Delete only caches owned by the application; Cache Storage is an origin-level resource and may be shared by multiple parts of the same website.

### 7.2. An update does not mean every tab switches immediately

When the Service Worker script changes, the browser fetches and installs the new version following the update lifecycle. The new worker may wait in the waiting state while the old worker still controls clients. Open tabs may continue using the old worker until lifecycle conditions permit switching.

Do not mechanically call `skipWaiting()` and `clients.claim()` if the application has incompatible cache schema or API contract changes. Swapping workers mid-session can cause an old page to receive responses from a new cache version. Design backward compatibility or require controlled reloads.

### 7.3. Deleting caches during incident response

You can delete a specific cache:

```javascript
await caches.delete("shop-static-v4");
```

Or delete caches belonging to the application's namespace:

```javascript
const names = await caches.keys();

await Promise.all(
  names
    .filter(name => name.startsWith("shop-static-"))
    .map(name => caches.delete(name))
);
```

Do not run commands to delete all of Cache Storage without confirming ownership. One origin may hold caches for another app shell, widget, module, or application.

Unregistering a Service Worker and deleting Cache Storage are two separate operations. Calling only `registration.unregister()` does not automatically remove cache entries. If a poisoned cache remains, a new worker or other page code could continue reading it.

### 7.4. Cache poisoning incident response workflow

When wrong or malicious content is detected being served from cache:

1. **Scope and contain:** record the URL, cache name, request key, response headers, browser/version, and the worker controlling the page.
2. **Stop further writes:** deploy a new worker/logic to bypass the route or disable the faulty runtime caching.
3. **Fix the root cause:** repair the cache key, allowlist, response validation, or content-producing endpoint.
4. **Bump the cache version:** publish a new cache name and clean up the exact namespace when the new worker activates.
5. **Delete affected entries:** delete the impacted cache or request keys after preventing the old worker from re-writing bad content.
6. **Refresh clients:** instruct users to close/reopen tabs or reload so clients transition to the new worker per lifecycle.
7. **Verify:** inspect Cache Storage, Network, and response bodies to ensure stale content is no longer distributed.
8. **Investigate impact:** determine the timeframe, routes, users/tenants potentially affected, and the source of the response that entered the cache.

If the Service Worker script or origin was compromised, handle it as an origin compromise incident. Deleting caches is insufficient if malicious code can still rewrite them.

## 8. Lab: safe simulation of cache-key confusion

The lab uses Node.js and a Service Worker on `http://localhost:8080`. The server returns two harmless text strings based on a query parameter; no user-controlled script or HTML is executed. The goal is to observe one request variant getting cached mistakenly for another variant and to see that the Cache API still stores a response with `Cache-Control: no-store` when code explicitly calls `cache.put()`.

### 8.1. Create the test page file

Create `index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Service Worker cache poisoning lab</title>
</head>
<body>
  <h1>Cache-key confusion lab</h1>
  <p id="status">Registering Service Worker...</p>

  <button id="poison">Request variant=untrusted first</button>
  <button id="welcome">Request variant=welcome</button>
  <button id="clear">Clear demo cache</button>

  <h2>Response</h2>
  <pre id="result">No request yet</pre>
  <h2>Cache inspection</h2>
  <pre id="cache-state">Not checked</pre>

  <script>
    const statusNode = document.querySelector("#status");
    const resultNode = document.querySelector("#result");
    const cacheNode = document.querySelector("#cache-state");
    const cacheName = "demo-vulnerable-v1";

    async function waitForController() {
      if (navigator.serviceWorker.controller) return;
      await new Promise(resolve => {
        navigator.serviceWorker.addEventListener(
          "controllerchange",
          resolve,
          { once: true }
        );
      });
    }

    async function inspectCache() {
      const cache = await caches.open(cacheName);
      const requests = await cache.keys();
      cacheNode.textContent = requests.map(request => request.url).join("\n")
        || "(empty)";
    }

    async function requestVariant(variant) {
      const response = await fetch(
        "/api/banner?variant=" + encodeURIComponent(variant),
        { cache: "no-store" }
      );
      resultNode.textContent =
        "Requested variant: " + variant +
        "\nHTTP status: " + response.status +
        "\nBody: " + await response.text();

      await inspectCache();
    }

    document.querySelector("#poison").addEventListener("click", () => {
      requestVariant("untrusted");
    });

    document.querySelector("#welcome").addEventListener("click", () => {
      requestVariant("welcome");
    });

    document.querySelector("#clear").addEventListener("click", async () => {
      await caches.delete(cacheName);
      resultNode.textContent = "Demo cache cleared";
      await inspectCache();
    });

    (async () => {
      if (!("serviceWorker" in navigator)) {
        statusNode.textContent = "Service Worker is not supported";
        return;
      }

      await navigator.serviceWorker.register("/sw-vulnerable.js");
      await navigator.serviceWorker.ready;
      await waitForController();
      statusNode.textContent = "Page is controlled by the demo Service Worker";
      await inspectCache();
    })().catch(error => {
      statusNode.textContent = "Setup failed: " + error.message;
    });
  </script>
</body>
</html>
```

### 8.2. Create the vulnerable Service Worker

Create `sw-vulnerable.js`:

```javascript
const CACHE_NAME = "demo-vulnerable-v1";

self.addEventListener("install", event => {
  event.waitUntil(self.skipWaiting());
});

self.addEventListener("activate", event => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);

  if (
    request.method !== "GET" ||
    url.origin !== self.location.origin ||
    url.pathname !== "/api/banner"
  ) {
    return;
  }

  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);

    // INTENTIONAL BUG: ignore query string when looking up cache entry.
    const cached = await cache.match(request, {
      ignoreSearch: true
    });

    if (cached) return cached;

    const response = await fetch(request);

    // INTENTIONAL BUG: store response without validation.
    await cache.put(request, response.clone());

    return response;
  })());
});
```

### 8.3. Create the Node.js server

Create `server.mjs` in the same directory:

```javascript
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const files = new Map([
  ["/", ["index.html", "text/html; charset=utf-8"]],
  ["/index.html", ["index.html", "text/html; charset=utf-8"]],
  ["/sw-vulnerable.js", ["sw-vulnerable.js", "text/javascript; charset=utf-8"]]
]);

const server = createServer(async (req, res) => {
  const url = new URL(req.url, "http://localhost:8080");

  if (req.method === "GET" && url.pathname === "/api/banner") {
    const variant = url.searchParams.get("variant");

    const body = variant === "untrusted"
      ? "DEMO ONLY: untrusted variant was cached first."
      : "WELCOME: this is the expected public banner.";

    res.writeHead(200, {
      "Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "no-store"
    });
    res.end(body);
    return;
  }

  const file = files.get(url.pathname);
  if (req.method !== "GET" || !file) {
    res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Not found");
    return;
  }

  try {
    const content = await readFile(file[0]);
    res.writeHead(200, {
      "Content-Type": file[1],
      "Cache-Control": "no-cache"
    });
    res.end(content);
  } catch {
    res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Could not read lab file");
  }
});

server.listen(8080, "localhost", () => {
  console.log("Open http://localhost:8080");
});
```

Run the server:

```bash
node server.mjs
```

### 8.4. Reproduce the bug

1. Open `http://localhost:8080` and wait for the status indicating the page is controlled by the Service Worker.
2. Click **Clear demo cache** to start with an empty cache.
3. Click **Request variant=untrusted first**. The server returns the `untrusted` demo string; the Service Worker caches the response under the request containing that query.
4. Click **Request variant=welcome**. The request has a different query, but `ignoreSearch: true` causes cache matching to hit the previous entry. The displayed result is still the `untrusted` string.
5. Open DevTools → Application → Cache Storage. Observe the cache holds the stored request key.
6. The server response carried `Cache-Control: no-store`, yet the Cache API still stored it because the Service Worker called `cache.put()` directly.

The lab simulates a key-matching flaw and demonstrates that HTTP directives do not automatically govern the Cache API. The `untrusted` string is harmless demo text; no code is executed.

### 8.5. Fix and re-verify

For this banner API, the simplest fix is not caching the dynamic endpoint. Replace the handler with network-only:

```javascript
self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);

  if (
    request.method === "GET" &&
    url.origin === self.location.origin &&
    url.pathname === "/api/banner"
  ) {
    event.respondWith(fetch(request));
  }
});
```

Update the worker file, open DevTools → Application → Service Workers, and choose **Update** or **Update on reload**. Reload the page, clear the old demo cache, and retry. Both queries must receive their own responses from the server, and Cache Storage must not add entries for the API endpoint.

If business logic genuinely requires caching a public endpoint, preserve meaningful queries/headers in the cache key, validate responses, and respect `Cache-Control`. Do not use `ignoreSearch` just to raise cache hits.

### 8.6. Clean up the lab

Stop the server with Ctrl+C. In DevTools → Application, unregister the Service Worker and delete the `demo-vulnerable-v1` cache. Remove the lab files if no longer needed. Do not run the lab on a production domain or pass real data into demo endpoints.

## 9. Test matrix for Service Worker cache poisoning

Run tests in a real browser on HTTPS staging or localhost. Each test should record the request URL, method, initiator, worker version, cache name, response status/type/content type, and rendered output.

| ID | Scenario | Expected result |
| --- | --- | --- |
| SWC-01 | Two requests with the same path but different queries | Default cache matching distinguishes queries |
| SWC-02 | Handler uses `ignoreSearch: true` on a meaningful query | Test detects wrong variant response returned |
| SWC-03 | Response has `Vary: Accept-Language` | Default matching distinguishes the corresponding request header |
| SWC-04 | Handler uses `ignoreVary: true` | Test detects representations can be mixed |
| SWC-05 | Response has `Cache-Control: no-store`, code calls `Cache.put()` | Test proves the Cache API still stores it if the app does not block it |
| SWC-06 | Network returns 404 or 500 | Error responses are not written to cache |
| SWC-07 | Asset request receives login HTML with status 200 | Content-Type validation rejects caching |
| SWC-08 | HTTPS request redirects to another origin | Final response outside origin allowlist is not cached |
| SWC-09 | Cross-origin request returns an opaque response | Not cached if the application cannot verify the response |
| SWC-10 | Server returns 206 Partial Content | Do not call `Cache.put()` for partial responses |
| SWC-11 | API depends on cookie or Authorization | Network-only; no data leakage across accounts |
| SWC-12 | API depends on tenant or locale | Do not mix representations across tenants/locales |
| SWC-13 | Same-origin XSS calls Cache API | Threat model confirms scripts can manipulate caches; no secrets in cache |
| SWC-14 | New worker changes cache version | Old namespace caches are cleaned up on activate |
| SWC-15 | Caches from another same-origin module | Cleanup does not delete caches outside owned namespace |
| SWC-16 | Unregister Service Worker | Cache Storage remains until deleted separately |
| SWC-17 | Install precache encounters asset with wrong content type | Install fails; temporary cache is cleaned up |
| SWC-18 | Stale-while-revalidate receives an error response | Previous good entry is not replaced with the error response |
| SWC-19 | Offline navigation after cache poisoning | Test detects stale content can still be returned until invalidated |
| SWC-20 | Cache name or URL concatenated from user input | Test confirms input cannot control arbitrary namespaces/cache keys |
| SWC-21 | Cache entry has matching URL but wrong body | Integrity/schema validation catches content mismatch when required by use case |
| SWC-22 | Browser evicts cache due to quota | Application falls back to network and does not treat cache as durable data |

### 9.1. Checking in DevTools

In Chromium DevTools → Application:

1. Open **Service Workers**, record the script URL, scope, activated/running state, and client controller.
2. Open **Cache Storage**, inspect cache names, request URLs, and response headers/bodies.
3. Select **Update on reload** to observe worker updates in a test environment.
4. Use **Unregister** to test the lifecycle, then inspect Cache Storage separately to confirm caches are not automatically deleted.
5. Open **Network**, enable Disable cache for the HTTP cache if needed, and distinguish Service Worker responses from network responses.
6. Reload offline to identify which responses are served from cache.
7. Delete only the test cache and repeat to verify reproducibility.

Panel names and response source indicators differ across browsers. Do not conclude a cache hit merely because the page loads fast; inspect requests/responses and cache entries.

### 9.2. Browser automation

You can record requests and responses in Playwright:

```javascript
const observed = [];

page.on("response", async response => {
  const request = response.request();

  observed.push({
    url: response.url(),
    method: request.method(),
    resourceType: request.resourceType(),
    status: response.status(),
    fromServiceWorker: response.fromServiceWorker()
  });
});

await page.goto("http://localhost:8080");
await page.getByRole("button", {
  name: "Request variant=untrusted first"
}).click();

await page.getByRole("button", {
  name: "Request variant=welcome"
}).click();

const pageText = await page.locator("#result").innerText();
expect(pageText).toContain("WELCOME");
```

This is a test skeleton for the fixed version. For the buggy version, the final assertion should detect that the `untrusted` body was mistakenly returned. Reset caches and workers between tests so results do not depend on previous runs. Some automation APIs report Service Worker responses differently across browsers; combine them with actual content and Cache Storage inspection.

### 9.3. Inspecting cache keys and bodies

Inspect both the stored request key and body. Two requests with different URLs can match together under `ignoreSearch`; conversely, a wrong response can be stored under the right URL. If static content has a manifest hash, verify the body or digest against the manifest before serving when high integrity is required.

## 10. Common misconceptions

**"HTTPS guarantees Cache Storage cannot be poisoned."** False. HTTPS protects data in transit; responses from a compromised server, faulty caching logic, or same-origin XSS can still write unwanted content.

**"The Cache API automatically respects `Cache-Control: no-store`."** False. When an application explicitly calls `Cache.put()`, it must check directives itself and decide whether to store.

**"Cache-first is always safe because it doesn't call the network."** False. Cache-first can retain malicious or buggy responses longer without versioning, validation, and invalidation.

**"Network-first cannot be poisoned."** False. The handler can store error responses, redirects, or login pages received from the network if it does not validate before writing.

**"`ignoreSearch: true` just improves cache hits."** False. If the query changes content, ignoring the query can mix responses across users, tenants, locales, or variants.

**"`Vary` is unrelated to Cache Storage."** False. Default cache matching considers `Vary`; using `ignoreVary` or missing `Vary` configurations can mix representations.

**"`Cache.put()` only stores 2xx responses."** False. `put()` allows storing many responses that `add()` rejects; the application must validate them itself. `put()` does not accept non-GET request methods or 206 responses.

**"Opaque responses are always safe because JavaScript cannot read the body."** False. Opaque responses can still be cached and distributed; not being able to read the body also means the application cannot verify the content normally.

**"Unregistering a worker deletes the cache."** False. Unregistering and `caches.delete()` are two separate operations.

**"Service Worker scope isolates Cache Storage."** False. Scope limits controlled clients; Cache Storage is partitioned by origin/storage partition and can be accessed by same-origin scripts.

**"Secret cache names protect data."** False. Cache names are not access permissions. Do not use them as an authorization mechanism.

**"A 200 response is definitely the right resource."** False. A login page or error page can return 200. Check content type, final URL, content, and allowlists.

## 11. Cache poisoning defense checklist

Before releasing, confirm:

1. **Inventory:** list cached routes and assets; justify why each category needs offline/cache support.
2. **Allowlist:** cache only specified methods, origins, paths, and resource types.
3. **Cache key:** preserve default query strings and `Vary`; do not ignore parts affecting representation.
4. **Personal data:** do not cache APIs dependent on cookies, Authorization, user, or tenant by default.
5. **Response validation:** verify status, type, redirects, final origin, and content type before writing.
6. **Cache directives:** enforce `no-store`, `private`, `no-cache`, and implement freshness/revalidation yourself if needed.
7. **Opaque/partial:** reject unevaluated opaque responses and 206 responses.
8. **Content trust:** do not cache HTML/SVG uploads or untrusted content as app shell; isolate active content on a separate origin.
9. **Versioning:** use versioned/build-specific cache names; clean up only the application's namespace.
10. **Lifecycle:** test install, waiting, activate, old clients, and worker updates.
11. **Invalidation:** maintain a procedure to delete affected entries/caches after stopping faulty write logic.
12. **Unregister:** understand that unregistering does not automatically clear Cache Storage.
13. **XSS defense:** protect same-origin scripts; assume XSS can read/write Cache Storage.
14. **Server trust:** HTTPS, CSP, dependency integrity, and endpoint protection remain necessary.
15. **Observability:** log worker version, cache version, routes, and validation failures without logging sensitive data.
16. **Regression:** test cache keys, response types, offline paths, and multiple accounts/tenants in CI.
17. **Quota/eviction:** provide fallbacks when the browser evicts caches; do not store unique data solely in Cache Storage.
18. **Ownership:** do not delete caches owned by other same-origin widgets/modules without ownership.

## 12. Self-check questions

**Question 1.** What is Service Worker cache poisoning?  
**Answer:** It is when wrong or untrusted content is written to Cache Storage and then reused by the Service Worker for subsequent requests.

**Question 2.** How does Cache Storage differ from the HTTP cache?  
**Answer:** Cache Storage is actively managed by the application via the Cache API; the HTTP cache follows browser/intermediary caching semantics.

**Question 3.** Why can `ignoreSearch: true` cause cache poisoning?  
**Answer:** It excludes query strings from matching; requests with different meanings may receive the same cached response.

**Question 4.** Does the Cache API automatically respect `Cache-Control: no-store` when calling `cache.put()`?  
**Answer:** No. The application must inspect headers itself before writing.

**Question 5.** Why is status 200 not enough to cache a JavaScript asset?  
**Answer:** The response could be login HTML or an error page returning 200; you must check content type, final URL, and allowlists.

**Question 6.** What role does `Vary` play in cache matching?  
**Answer:** It describes which request headers alter the representation; the Cache API checks `Vary` during default matching.

**Question 7.** Why should responses dependent on cookies or Authorization not be cached?  
**Answer:** Data can be mixed between accounts or tenants if the cache key does not accurately reflect authentication state; personal data is also unsuitable for shared caches.

**Question 8.** Can `Cache.put()` store opaque responses?  
**Answer:** Yes, but the application cannot read status/headers/body to verify them normally; do not cache without evaluating risks.

**Question 9.** Why version cache names?  
**Answer:** To distinguish assets/schemas per build, trigger cleanup of old caches, and avoid continuing to serve outdated entries.

**Question 10.** Does unregistering a Service Worker delete Cache Storage?  
**Answer:** No. Caches must be deleted separately via the Cache API or site data management tools.

**Question 11.** What can same-origin XSS do with Cache Storage?  
**Answer:** It can read, write, or delete caches within the origin, so XSS can create or sustain cache poisoning.

**Question 12.** When cache poisoning is detected, what should be done before deleting caches?  
**Answer:** Stop old worker logic from continuing to write bad responses, release the fixed worker, then delete affected caches/entries and verify clients have transitioned versions.

## 13. Core takeaways

Service Worker cache poisoning occurs when wrong or untrusted responses are written into Cache Storage and reused for legitimate requests. Common causes include cache keys that omit meaningful queries/headers, handlers that store responses without validation, caching personal data, or failing to invalidate old caches after fixing bugs.

Cache Storage is an application-managed API; it does not automatically enforce `Cache-Control` like an HTTP cache. Cache only allowlisted public assets, preserve default queries and `Vary`, check status/type/redirects/final origin/content type, reject private or unevaluated opaque responses, version cache names, and clean up within your namespace. Personalized APIs should be network-only by default.

During incident response, stop the old worker from rewriting bad content, update the logic, bump the cache version, delete the affected caches, and re-verify responses in the browser. **Caches should only hold permitted and verified content; a cache hit is not proof that a response is trustworthy.**

### References

- [MDN — Service Worker API](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API).
- [MDN — Cache API](https://developer.mozilla.org/en-US/docs/Web/API/Cache).
- [MDN — Cache.put()](https://developer.mozilla.org/en-US/docs/Web/API/Cache/put).
- [MDN — Cache.match()](https://developer.mozilla.org/en-US/docs/Web/API/Cache/match).
- [MDN — CacheStorage](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage).
- [MDN — Using Service Workers](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers).
- [WHATWG — Service Workers](https://w3c.github.io/ServiceWorker/).
- [WHATWG — Fetch Standard: HTTP cache and Cache API](https://fetch.spec.whatwg.org/).
- [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html).
