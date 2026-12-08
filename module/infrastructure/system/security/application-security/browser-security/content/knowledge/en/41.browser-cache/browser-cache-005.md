# Cache key: how browsers determine whether a response can be reused

A browser cache stores responses to reduce load times and the amount of data that must be retransmitted. When a new request arrives, the cache must determine whether an old response belongs to the right request and the right context. The set of information used to identify a cache entry is called the **cache key**.

If a cache key omits a factor that alters the response, the browser or an intermediary cache may return the wrong content: the wrong language, another user's personal data, an incompatible CORS response, or a resource generated for a different request variant. If the key includes too many unnecessary factors, the cache becomes fragmented and the cache hit rate drops.

In HTTP caching, the basic key is tied to the method and target URI; the response may declare additional request headers that influence content using `Vary`. Browsers may also partition caches by site/top-level context to mitigate cross-site tracking. The Service Worker Cache API uses its own matching mechanism and should not be confused with the browser's built-in HTTP cache.

This lesson belongs to the **Browser cache** chapter, on the topic **Cache key**, within the scope of **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain cache keys and their role in finding reusable responses.
2. Distinguish HTTP cache keys, cache partition keys, and Cache API matching.
3. Identify the roles of request method, scheme, host, port, path, and query.
4. Use `Vary` to differentiate responses by request headers.
5. Explain why `Vary: Origin` matters when a server generates CORS responses per Origin.
6. Evaluate the impact of `Cookie`, `Authorization`, and personal data on cache safety.
7. Distinguish cache keys from freshness, validators, and `Cache-Control`.
8. Use Fetch cache modes for their intended purposes.
9. Design cache keys and cache namespaces for the Service Worker Cache API.
10. Detect cache poisoning, cache confusion, and cross-user response reuse risks.
11. Inspect cache hits/misses and cache variants using DevTools.

## 2. What problem does a cache key solve?

Suppose a browser has stored the response for:

```http
GET https://shop.example.test/products/42
Accept-Language: vi
```

A subsequent request targets the same URL, but sends `Accept-Language: en`. If the server returns localized content, the cache must know these two requests may require two different responses. If the cache examines only the URL and ignores language, the user may receive a Vietnamese page when they requested English.

Another example is CORS. A server may return `Access-Control-Allow-Origin` tailored to the request's `Origin`. If a cache shares a single response containing Website A's allow-origin with a request from Website B, the result may fail or cause data leakage. When a response varies by `Origin`, the server must declare `Vary: Origin` so the cache differentiates variants.

A cache key answers the question: **was this response generated for the current request variant?** Freshness directives answer a different question: **is that response still permitted to be used without revalidating?**

### Cache hit and cache miss

- **Cache hit:** the cache finds a response matching the key and the response is still usable per freshness/validation policy.
- **Cache miss:** no matching response exists, the response has expired its freshness, or it must be fetched from the network.
- **Variant mismatch:** the URI may be identical, yet a request header listed in `Vary` differs, so the stored response does not match.

A cache hit does not prove a user is authorized to access the data. Authorization must be enforced on the server; a cache is only a mechanism for storing and reusing responses.

## 3. Distinguishing cache types in the browser

Browsers contain multiple cache layers. They serve different purposes and follow different keying rules.

| Type | Managed by? | Identification/matching | Freshness and eviction |
| --- | --- | --- | --- |
| HTTP cache | Browser network stack | Method + target URI, Vary, and implementation-specific partitioning | Per HTTP caching headers, validators, and browser policies. |
| Cache API / CacheStorage | Application or Service Worker | Request URL/method and Vary; cache name selects namespace | Application manages versions, expiry, and entry deletion manually. |
| Memory cache | Browser process | Depends on HTTP cache and implementation | Typically short-lived; may be freed when tabs/processes close. |
| Disk cache | Browser profile | HTTP cache key and internal metadata | Persists across browser restarts, subject to quota and eviction. |
| CDN/shared proxy cache | Intermediate infrastructure | URI, method, Vary, and custom cache key configuration | Per CDN/proxy configuration and HTTP directives. |

Never assume a request has only one storage location. A response can be cached in the browser, Service Worker Cache API, reverse proxy, and CDN. Each layer must be configured appropriately for the data it may serve.

### HTTP cache

The HTTP cache is the browser's built-in cache for HTTP requests/responses. The browser automatically applies HTTP semantics, freshness, conditional requests, and response headers such as `Cache-Control`, `ETag`, `Last-Modified`, and `Vary`.

Applications do not directly name entries in the HTTP cache. They control how responses may be stored/reused via URIs, methods, headers, and caching directives.

### Cache API

The Cache API is programmatic storage exposed through `CacheStorage` and `Cache`. Service Workers commonly use this API to precache an app shell, offline pages, or selected assets.

The application actively selects cache names, the `Request` used to store/match, and when to delete entries. The Cache API does not automatically enforce full HTTP cache freshness semantics; applications must manage expiry, versioning, and invalidation themselves.

### Both layers can coexist

A fetch on a page may be intercepted by a Service Worker. The worker can return a response from the Cache API or call `fetch()` so the browser uses its HTTP cache/network. Consequently, DevTools may show a response coming from Service Worker or disk/memory cache depending on the path taken.

Do not use the state of one cache layer to conclude the other layer has been updated.

## 4. Primary HTTP cache key

Under the HTTP caching model, the primary cache key is constructed from:

- Request method.
- Target URI.

The target URI includes scheme, authority, and path/query. The authority specifies host and port per the URL. Fragments are not sent in the HTTP request target and therefore are not part of the HTTP cache key.

### Scheme, host, and port

The following URLs have different origins:

```text
https://app.example.test/data
http://app.example.test/data
https://api.example.test/data
https://app.example.test:8443/data
```

Changes to scheme, host, or port produce distinct target URIs. Do not treat HTTP and HTTPS as the same cache entry, or two subdomains as the same host.

### Path

The path typically identifies the resource:

```text
/users/me
/users/42
/users/43
```

If responses for each path differ, they must be cached as distinct URIs. Do not arbitrarily normalize paths at the CDN or reverse proxy in a way that causes two routes with different access controls to share a cache entry.

### Query string

The query string is part of the target URI:

```text
/search?q=browser
/search?q=cache
/products?category=security
/products?category=network
```

URLs with different queries normally produce different keys. Consequently, cache-busting with a query version like `?v=42` creates a new URL variant. This is useful for asset versioning, though it can fragment caches if queries contain timestamps or unnecessary random values.

Do not assume all caches or CDNs normalize query order, encoding, or duplicate parameters identically. If the application treats two URLs as equivalent, define consistent canonicalization across routing and caching; do not let the proxy and origin interpret URLs differently.

### Fragments do not belong to HTTP requests

The fragment after `#` is not sent to the server:

```text
https://docs.example.test/guide#section-a
https://docs.example.test/guide#section-b
```

The two URLs may display different fragments in the browser, but the HTTP request target remains `/guide`. Therefore, fragments do not create separate HTTP cache variants. Never place secrets in fragments assuming the browser cache will isolate them.

### Method

The method is part of the primary key under the HTTP cache model. `GET` is the most commonly cached method; `HEAD` has rules tied to `GET` metadata. Some responses to other methods may be cached when semantics and freshness permit, though you should not assume `POST` requests are automatically cached.

Unsafe methods such as `POST`, `PUT`, or `DELETE` also trigger invalidation rules for related URIs. Cache keys are not a reason to cache state-mutating responses indiscriminately.

## 5. Secondary key: the Vary header

The primary key is insufficient if the server generates multiple responses for the same method and URI based on request headers. A response can declare a `Vary` header so caches compare those request headers when selecting variants.

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Vary: Accept-Language
Cache-Control: public, max-age=300
```

If the response was generated for `Accept-Language: vi`, the cache must not serve it to a request variant with `Accept-Language: en` as if the two requests were identical.

### How does Vary work?

1. The first request sends the URL and request headers.
2. The server returns a response containing `Vary`.
3. The cache stores the response along with metadata for the request headers listed in `Vary`.
4. A subsequent request arrives with the same primary key.
5. The cache compares the headers listed in `Vary`.
6. If they match and the response is fresh, the cache can reuse it; otherwise, it must locate another variant or forward the request to the network.

### Vary: Accept-Language

Suitable when the server returns localized content:

```http
Vary: Accept-Language
```

Vietnamese and English requests can use two separate cache variants. If language is determined from a cookie or profile rather than the `Accept-Language` header, adding `Vary: Accept-Language` alone is insufficient.

### Vary: Accept-Encoding

The server can return differently compressed content:

```http
Vary: Accept-Encoding
```

Caches must distinguish `gzip`, `br`, or other encodings according to the request header. Many servers/CDNs add this header automatically; verify configuration to prevent serving compressed responses to incompatible clients.

### Vary: Origin

When a CORS response depends on `Origin`, the server typically needs:

```http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
```

If the server reflects an allowlisted `Origin`, the response can differ per `Origin`. `Vary: Origin` prevents the cache from reusing a response containing another origin's `Access-Control-Allow-Origin`.

If ACAO is a fixed value for all requests, whether `Vary` is needed depends on how the server constructs the response. Whenever the response changes by `Origin`, declaring `Vary` is mandatory so caches distinguish variants. CORS configuration must still use an allowlist; `Vary: Origin` does not validate `Origin` by itself.

### Multiple fields in Vary

Multiple headers can be listed:

```http
Vary: Accept-Language, Accept-Encoding
```

Caches must evaluate all listed fields. Field names are case-insensitive.

### Vary: *

`Vary: *` indicates the response depends on factors beyond request headers comparable via normal `Vary` mechanics. It does not match subsequent requests for normal cache reuse. Never use `Vary: *` as a substitute for `Cache-Control: no-store` on confidential data; if storage is forbidden, state it explicitly with `no-store`.

## 6. Cache keys and request headers not listed in Vary

Not every request header automatically becomes part of the HTTP cache key. Beyond the primary key, caches use headers declared by the response in `Vary` along with implementation-specific partitioning/policies.

For instance, a server returns content based on `Accept-Language` but forgets `Vary`; or a response depends on `X-Tenant-ID` while the cache ignores that header. In such cases, the response may be served for another request from a different context.

### Cookies and personal data

If a response depends on `Cookie`, caching must be designed with extreme care. A browser's private cache may store responses for that profile; a shared cache like a CDN can mistakenly serve data across users if configured unsafely.

For personal responses or sensitive data:

- Use `Cache-Control: private` if only private caching is allowed and data is cacheable by design.
- Use `Cache-Control: no-store` if the response must not be stored in caches.
- Do not rely on `Vary: Cookie` as the sole layer of protection.
- Do not place cookies/session IDs into URLs or custom cache keys.
- Verify caching at the CDN/reverse proxy, not just the browser.

`Vary: Cookie` can produce excessive variants, reduce cache effectiveness, and still fail to replace authorization. For account data, orders, profiles, or session-bound responses, `no-store` is usually the safer choice unless explicit caching is required.

### The Authorization header

Requests carrying `Authorization` must be handled per HTTP caching rules. A shared cache must not arbitrarily reuse responses to requests with `Authorization`; the response must carry a standard directive permitting shared caching, such as `public`, `s-maxage`, or `must-revalidate` in appropriate cases. Never use these directives for private data merely to increase cache hits.

Browser private caches and shared caches have different semantics. Never assume `Authorization` is automatically added to `Vary` or that every cache handles it identically. If a personal response must not be stored, use `no-store` and verify the entire cache chain.

### Custom headers and tenants

Suppose a server returns content per tenant:

```http
X-Tenant-ID: tenant-a
```

If the cache does not differentiate tenants, Tenant A's response may be served to Tenant B. A better design determines the tenant from an authenticated server context and avoids shared caching for personal responses. If a genuinely public response varies by a header, declare the corresponding `Vary` and test cache keys at every layer.

## 7. Cache partitioning in browsers

Beyond URL and `Vary`, modern browsers can partition caches by site context to reduce the ability of websites to track users via third-party resources.

Example:

1. A user visits `news.example`.
2. The page loads a script from `cdn.vendor.test`.
3. Next, the user visits `shop.example`, which loads the exact same script URL from `cdn.vendor.test`.
4. With cache partitioning, the browser may use separate cache partitions keyed by top-level site instead of sharing one entry solely because the CDN URL matches.

This is often described as a double-keyed or partitioned cache: the cache key incorporates the top-level site/network isolation context alongside the resource URL. Exact names and partition key components depend on the browser and version.

### Partitioning does not replace HTTP Vary

The two mechanisms address two orthogonal dimensions:

- `Vary` distinguishes responses by server-declared request headers.
- Cache partitioning isolates caches across top-level sites/contexts per browser implementation.

A response still needs an accurate `Vary` header even when browsers enforce partitioning. Never rely on browser partitioning to compensate for a flawed cache key on a CDN or reverse proxy.

### Partitioning and other storage

Browsers may partition various forms of state—such as the HTTP cache, Cache API, storage, or service workers—under distinct rules. Never assume cache partitioning shares the exact same key or lifecycle as cookie partitioning, `localStorage`, or `IndexedDB`.

Test target browsers if an application depends on caching behavior across iframes/third-party contexts. Do not design applications assuming third-party caches are guaranteed to be shared across top-level sites.

## 8. Cache keys differ from freshness and validation

The cache key locates the right response variant. Freshness determines whether that response can be used immediately or must be revalidated.

| Mechanism | Question |
| --- | --- |
| Cache key | Is this response for the right method, URI, Vary, and partition context? |
| Freshness | Is the response still within its direct-reuse window? |
| Validator | If stale, does the server confirm the representation has not changed? |
| Cache-Control | Under what policy may the response/request be stored, reused, and validated? |

### Cache-Control: max-age

Example:

```http
Cache-Control: public, max-age=600
```

The response may be cached and considered fresh for 600 seconds per HTTP semantics, if other conditions permit. `max-age` does not alter the cache key.

### no-cache and no-store

```http
Cache-Control: no-cache
```

`no-cache` allows storing the response, but requires the cache to revalidate before reuse according to HTTP rules. The directive name is misleading; it does not mean "do not store."

```http
Cache-Control: no-store
```

`no-store` instructs caches not to store the request/response. Use it for sensitive data that must avoid storage. It does not delete previously written copies and does not replace clearing application-managed caches/storage.

### private and public

- `private`: response intended for one user; shared caches must not store it, while the browser's private cache may store it if other directives permit.
- `public`: allows shared caches to store the response in cases where caching might otherwise be restricted; never use for responses containing private data.

### Validators: ETag and Last-Modified

A response may include:

```http
ETag: "profile-v17"
Last-Modified: Tue, 10 Nov 2026 10:00:00 GMT
Cache-Control: private, no-cache
```

When stale, the browser can send `If-None-Match` or `If-Modified-Since`. The server returns `304 Not Modified` if the representation is unchanged. Validators confirm the contents of a cached variant; they are not substitutes for the cache key.

### Cache-Control does not create separate cache keys

Adding `private`, `max-age`, `no-cache`, or `no-store` does not make caches differentiate tenant, locale, or `Origin`. If a response varies by header, proper `Vary`/keys are required; if storage is prohibited, use `no-store`.

## 9. Fetch cache modes

The Fetch API provides a `cache` option to control interaction with the HTTP cache. It does not configure Cache API `caches.open()` or `cache.match()`.

| Mode | General behavior |
| --- | --- |
| default | Browser applies standard freshness and validation. |
| no-store | Does not read from the HTTP cache and does not write the response to the HTTP cache. |
| reload | Ignores existing cached responses when making the request, though it may update the cache with the new response. |
| no-cache | Forces revalidation of any cached response before reuse, even if still fresh. |
| force-cache | Uses a cached response if present, even if stale; fetches from network only if absent. |
| only-if-cached | Uses cached responses only; if no matching entry exists, fails/returns 504 per semantics. Requires mode `same-origin`. |

Example:

```js
const response = await fetch('/api/public-catalog', {
  cache: 'no-cache'
});
```

This instructs the browser to revalidate the cache entry per HTTP semantics. It does not mean the response is never stored.

### Do not use force-cache for sensitive data

```js
const response = await fetch('/api/account', {
  cache: 'force-cache'
});
```

If a response can change by session or user, `force-cache` can cause the application to display stale data. Align response headers and cache modes with your contract; sensitive data typically requires `no-store`.

### no-store for sensitive requests

```js
const response = await fetch('/api/private-profile', {
  cache: 'no-store',
  credentials: 'same-origin'
});
```

This Fetch cache mode controls the HTTP cache. If a Service Worker manually saves responses into the Cache API, the worker must still actively enforce application policy; never assume cache mode stops a `cache.put()` call.

## 10. Cache keys in the Service Worker Cache API

The Cache API provides named namespaces and entries matched by `Request`/`Response`. Example:

```js
const CACHE_NAME = 'app-shell-v3';

async function cacheAppShell() {
  const cache = await caches.open(CACHE_NAME);
  await cache.addAll([
    '/',
    '/offline.html',
    '/assets/app.8f31c2.js',
    '/assets/app.91a7d0.css'
  ]);
}
```

Cache names partition namespaces. Within a cache, `Request`/URL and matching rules determine eligible entries. Two differently named caches can hold entries for the same URL independently.

### cache.match()

```js
const cache = await caches.open('app-shell-v3');
const response = await cache.match('/offline.html');
```

Cache API matching inspects URL and method per API rules, plus `Vary` by default. By default, query strings are matched; non-GET methods do not match normal entries; `Vary` is honored unless overridden by an option.

### ignoreSearch

```js
const response = await cache.match('/catalog?lang=vi', {
  ignoreSearch: true
});
```

`ignoreSearch: true` ignores query strings during matching. This can help when queries contain only tracking parameters that do not affect the representation, but is dangerous if queries contain `lang`, `tenant`, `user`, `filter`, or `version` affecting content.

Never use `ignoreSearch` on URLs carrying credentials, user context, or parameters determining access rights.

### ignoreVary

```js
const response = await cache.match(request, {
  ignoreVary: true
});
```

`ignoreVary: true` ignores differences in request headers declared in the response's `Vary` header. If the response depends on `Accept-Language`, `Origin`, or another header, this option can return the wrong variant.

Use only when the application has proven that the header never changes the representation within the target cache namespace. Keep `Vary` matching enabled by default.

### ignoreMethod

`ignoreMethod: true` tells the Cache API to ignore the HTTP method when matching. This option is rarely needed; never use it to turn a `GET` response into a response for a write operation or blur request semantics. Keep default method matching in typical applications.

### CacheStorage.match() and cache names

```js
const response = await caches.match('/offline.html');
```

`caches.match()` searches across caches in `CacheStorage`. If multiple caches contain the same URL, the result can come from whichever cache is found first in API order. For application logic, opening a specific named cache and calling `cache.match()` avoids matching entries from another cache by mistake.

## 11. The Cache API does not automatically obey HTTP freshness

The Cache API is application-controlled storage. It does not automatically expire entries per `Cache-Control: max-age`, does not automatically revalidate via `ETag`, and does not automatically purge old caches when assets change.

The application must manage on its own:

- Versioning cache names.
- Determining permitted URLs/Requests to store.
- Deciding which responses may be saved.
- Managing expiry or version metadata if needed.
- Deleting old caches when activating a new worker.
- Avoiding storing responses containing personal data or tokens.
- Updating entries when content changes.

### Bounded cache-first example

```js
const STATIC_CACHE = 'static-v4';
const ALLOWED_PATHS = new Set([
  '/',
  '/offline.html',
  '/assets/app.js',
  '/assets/app.css'
]);

async function cacheFirst(request) {
  if (request.method !== 'GET') {
    return fetch(request);
  }

  const url = new URL(request.url);
  if (url.origin !== self.location.origin ||
      !ALLOWED_PATHS.has(url.pathname)) {
    return fetch(request);
  }

  const cache = await caches.open(STATIC_CACHE);
  const cached = await cache.match(request);
  if (cached) return cached;

  const response = await fetch(request);
  const cacheControl = response.headers.get('Cache-Control') || '';
  const noStore = cacheControl.toLowerCase().includes('no-store');
  if (response.status === 200 &&
      response.type === 'basic' &&
      !noStore) {
    await cache.put(request, response.clone());
  }
  return response;
}
```

This example caches only an allowlist of same-origin static resources. In production applications, consider query strings/versions, response headers, content types, update strategies, and storage quotas. Never share a single cache between the app shell and private APIs.

### Do not cache every request inside a fetch handler

A common anti-pattern:

```js
self.addEventListener('fetch', (event) => {
  event.respondWith((async () => {
    const cache = await caches.open('everything');
    const cached = await cache.match(event.request);
    if (cached) return cached;

    const response = await fetch(event.request);
    await cache.put(event.request, response.clone());
    return response;
  })());
});
```

This illustrative snippet is dangerous if applied to every request: it can store personal responses, session-scoped APIs, server errors, redirects, or unsuitable responses, while bypassing freshness and invalidation strategies.

Classify requests before caching: versioned static assets, public APIs, navigations, or private APIs. Store only permitted categories and check status/type/headers before calling `put()`.

## 12. Cache keys, CORS, and Origin-dependent responses

An API may permit multiple frontend origins:

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);

function corsHeaders(request) {
  const origin = request.headers.get('Origin');
  const headers = new Headers({
    'Vary': 'Origin'
  });

  if (allowedOrigins.has(origin)) {
    headers.set('Access-Control-Allow-Origin', origin);
  }

  return headers;
}
```

If responses vary by `Origin`, `Vary: Origin` must be preserved on relevant responses so caches distinguish variants. Ensure both allowed and rejected responses exhibit caching behavior consistent with how the server selects ACAO.

### Vary is not a CORS allowlist

`Vary: Origin` only affects cache matching. It does not check whether `Origin` is trustworthy, does not grant access permissions, and does not replace authorization.

The server must still:

- Compare `Origin` against an exact allowlist.
- Never reflect arbitrary Origins.
- Enable credentialed CORS only for specific trusted origins.
- Use `Access-Control-Allow-Credentials: true` only when required.
- Never combine `Access-Control-Allow-Origin: *` with credentialed responses.
- Enforce user permissions in the API.

### CDNs and CORS

If a CDN caches CORS responses without including `Origin` in its cache key/variant logic, a response for one origin may be served to another origin. Verify CDN configuration to ensure it respects `Vary: Origin` or implements an equivalent cache key. Do not inspect headers solely at the origin server.

## 13. Cache poisoning and cache confusion

Cache poisoning occurs when an attacker tricks a cache into storing a response influenced by an input omitted from the cache key, after which that response is served to other requests.

### Unkeyed inputs

Suppose the origin builds a response using `X-Forwarded-Host`, while the CDN keys solely on URL and ignores that header. An attacker can send a malicious header so the response containing an unwanted host gets cached; subsequent requests receive that response.

Mitigations:

- Do not use untrusted headers to construct cacheable content.
- Normalize and validate forwarded headers at a trusted proxy.
- If a response genuinely varies by a request header, declare `Vary` or configure an equivalent cache key.
- Never reflect arbitrary `Host`, `Origin`, or inputs into HTML/scripts/redirects.
- Purge caches upon detecting poisoned responses.

### Overly broad cache keys

If a cache omits queries, `Cookie`, `Origin`, or tenant headers while the response depends on them, there is a risk of serving the wrong variant.

| Response depends on | If key omits | Risk |
| --- | --- | --- |
| Accept-Language | Request language | Serves wrong language. |
| Origin | Frontend Origin | Wrong ACAO, CORS errors, or misused response. |
| Cookie/session | User | Data leakage across users. |
| Tenant header | Tenant | Data leakage across tenants. |
| Query filter | Filter/search parameter | Wrong results or personalized page served. |

### Overly narrow cache keys

If the key differentiates parameters that do not affect content, the cache fragments:

- Random timestamps in queries.
- Unnecessary tracking parameters.
- Equivalent parameters ordered differently.
- Unnecessary headers added to `Vary`.

Never strip a parameter merely to improve hit ratios if it affects the representation or access control. Cache key optimization must preserve exact semantics and security boundaries.

### Cache deception

Some applications and CDNs classify cacheability based on path extensions or static rules. If a personal route can be misinterpreted as a static asset, an attacker can trick the cache into storing a private response. Ensure API/account routes carry explicit cache policies and the CDN never caches sensitive responses merely because the URL looks like an image/CSS file.

## 14. Designing safe cache keys by data type

| Resource type | Key/variant considerations | Typically appropriate policy |
| --- | --- | --- |
| Content-hashed JS/CSS | Scheme/host/path containing hash; query if impactful | Long-term public cache, `immutable` when URL changes with content. |
| HTML app shell | URL and deployment version | Revalidate or app-shell update strategy; manage cache versions. |
| Multilingual content | `Accept-Language` or locale in URL | Accurate `Vary` header or explicit locale URLs. |
| Query-driven public API | Query parameters affecting representation | Keep queries in key; cache with suitable freshness. |
| Session-bound API | `Cookie`/`Authorization` and user context | Usually `no-store`; no shared caching. |
| Origin-scoped CORS API | `Origin` if response headers vary by `Origin` | `Vary: Origin` and allowlist. |
| Tenant-specific data | Tenant identity from authenticated context | `private`/`no-store`; avoid shared caching without explicit isolation design. |
| Password reset/OAuth callback | Query containing code/token | `no-store`, `no-referrer`, and sanitize/strip sensitive URLs. |

### Static asset versioning

Content-hashed filenames:

```text
/assets/app.8f31c2.js
/assets/app.91a7d0.css
```

When content changes, the hash changes and the new URL yields a new cache key. You can use:

```http
Cache-Control: public, max-age=31536000, immutable
```

Use `immutable` only when the URL truly changes whenever content changes. HTML entry points typically need shorter freshness/revalidation so browsers pick up new asset versions.

### Public API

If a response depends solely on URL/query and is public data, it can be cached per HTTP semantics with accurate `Vary` and suitable freshness. Avoid attaching `Cookie`/`Authorization` to public responses unnecessarily.

### Private API

For profiles, billing, orders, health records, or session-bound data:

```http
Cache-Control: no-store
```

Ensure CDNs, reverse proxies, and Service Workers also avoid storing the response. `no-store` on an HTTP response does not stop application code from calling Cache API `put()`; Service Worker code must enforce an allowlist.

## 15. Inspecting cache keys with DevTools

DevTools helps inspect request URLs, request headers, response headers, and response sources. Cache behavior can differ by browser, profile, partition context, and DevTools settings.

### Network panel

Open DevTools → **Network**:

- Enable Preserve log when tracking redirects/navigations.
- Inspect Request URL and Request Method.
- Check request headers for fields declared in `Vary`.
- Inspect response headers: `Cache-Control`, `Vary`, `ETag`, `Last-Modified`, `Age`.
- Check status/indicators for memory cache, disk cache, or Service Worker.
- Reload the same URL and compare cache hits/misses.

Depending on the browser, the Network panel may display `(memory cache)`, `(disk cache)`, `from ServiceWorker`, or equivalent indicators. Do not rely on a single label to infer the cache key; cross-check request/response headers and server logs.

### Application panel

Open **Application → Cache Storage**:

- Inspect cache namespace names.
- Open each cache and check Request URLs.
- Compare query strings.
- Inspect response headers and `Vary`.
- Clear lab caches and re-run the Service Worker.

Cache Storage shows entries managed by the application. It is not a list of the browser's entire HTTP cache.

### Disable cache

The **Disable cache** option in the Network panel normally applies only while DevTools is open and can alter test behavior. Turn this option off when observing normal cache behavior; use Clear site data or manually delete Cache Storage when resetting labs.

## 16. Lab: observing cache keys and variants

Practice on localhost or an HTTPS staging environment you control. Use synthetic data and public responses; never use real profiles, tokens, or user data.

### 16.1. Checking URL-based primary keys

Create an endpoint `/lab/item` returning JSON:

```json
{
  "item": "demo",
  "version": 1
}
```

Call sequentially:

```js
await fetch('/lab/item');
await fetch('/lab/item?lang=vi');
await fetch('/lab/item?lang=en');
```

Observe Network and server logs. Different query strings produce different target URIs; do not expect the cache entry for the first URL to automatically serve the latter two URLs.

### 16.2. Checking Vary: Accept-Language

Create an endpoint returning content by `Accept-Language` with response headers:

```http
Cache-Control: public, max-age=300
Vary: Accept-Language
```

Send two requests with headers:

```js
await fetch('/lab/language', {
  headers: { 'Accept-Language': 'vi' }
});

await fetch('/lab/language', {
  headers: { 'Accept-Language': 'en' }
});
```

Expected: the cache distinguishes both variants. Next, remove `Vary` on the lab server, clear the cache, and observe how a response can be served incorrectly when the representation actually depends on that header.

### 16.3. Checking Vary: Origin

Create a lab CORS API allowlisting two origins and reflecting permitted origins into `Access-Control-Allow-Origin`. Add:

```http
Vary: Origin
```

Call from two different frontend origins and inspect response headers/Network. Confirm any CDN or reverse proxy in the lab also honors `Vary`.

### 16.4. Checking Fetch cache modes

Call the same endpoint with modes:

```js
await fetch('/lab/item', { cache: 'default' });
await fetch('/lab/item', { cache: 'no-cache' });
await fetch('/lab/item', { cache: 'reload' });
await fetch('/lab/item', { cache: 'no-store' });
```

Observe conditional request headers and server logs. Outcomes depend on freshness, validators, and browser cache state; record response headers rather than merely counting requests.

### 16.5. Checking Cache API ignoreSearch

In a Service Worker or same-origin page:

```js
const cache = await caches.open('cache-key-lab');
const requestVi = new Request('/lab/catalog?lang=vi');
const responseVi = new Response('catalog: vi');

await cache.put(requestVi, responseVi);

const exact = await cache.match(
  '/lab/catalog?lang=vi'
);
const other = await cache.match(
  '/lab/catalog?lang=en'
);
const ignored = await cache.match(
  '/lab/catalog?lang=en',
  { ignoreSearch: true }
);

console.log({
  exact: await exact?.text(),
  other: other ? await other.text() : null,
  ignored: await ignored?.text()
});
```

Expected: exact match returns the `vi` content; `lang=en` does not match exactly; `ignoreSearch` mistakenly returns the `vi` content. Delete the lab cache after testing.

### 16.6. Checking Cache API and Vary

Create two responses for the same URL with different content per `Accept-Language`, each carrying `Vary: Accept-Language`. Store each request/response and call `cache.match()` with each header. Confirm `Vary` is honored by default.

Then test `ignoreVary: true` to see how the application can retrieve the wrong variant. Never use this option in production if the header alters the representation.

### 16.7. Checking private responses

Create a lab endpoint returning synthetic session-scoped data with `Cache-Control: private, no-store`. Confirm the Service Worker does not call `cache.put()` on that route and the CDN does not cache it. Use two separate lab accounts to confirm no cross-user responses occur.

### 16.8. Checking cache partitioning

In a browser supporting partitioning, create two lab top-level sites both loading a resource from a lab CDN host. Observe Network and server request counts. Results depend on browser, privacy mode, and version; document exact observed behavior rather than assuming all browsers behave identically.

### 16.9. Evidence to retain

| Evidence | What to verify |
| --- | --- |
| URL variants | Different queries generate different request/cache variants. |
| Vary language | Accept-Language produces appropriate variants. |
| Vary Origin | CORS responses are not mistakenly reused across origins. |
| Fetch modes | no-cache/reload/no-store affect the HTTP cache as expected. |
| Cache API query | ignoreSearch can collapse URLs with differing queries. |
| Cache API Vary | ignoreVary can bypass variants. |
| Private response | Session responses do not enter shared/app caches. |
| Partitioning | Record cache behavior across top-level sites on target browsers. |

## 17. Common troubleshooting issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| User sees another user's language | Response varies by Accept-Language without Vary | Add `Vary: Accept-Language` or put locale in the URL. |
| CORS response has wrong ACAO | Response varies by Origin without differentiating Origin | Add `Vary: Origin` and inspect CDN key. |
| User A's data shown to User B | Session-dependent response cached in shared/app cache | Use `private`/`no-store` and do not cache personal routes. |
| Different queries return identical content | Cache API uses ignoreSearch or CDN strips queries | Retain content-affecting queries in the key. |
| Old response persists in Cache API | Expected Cache API to obey max-age automatically | Manage expiry/versioning/invalidation manually. |
| Constant HTTP cache misses | Overly broad Vary or fragmenting tracking queries | Reduce variants only when content/permissions are unaffected. |
| CDN caches poisoned response | Content depends on unkeyed header | Validate forwarded headers and configure cache keys/Vary properly. |
| no-store set yet Service Worker serves stale data | Worker caches manually without checking policy | Use explicit allowlists; never cache sensitive responses. |
| Used force-cache for profile | Cache mode forces serving stale responses | Use `no-store` or an appropriate policy for personal data. |
| Cleared HTTP cache but app still works offline | Cache Storage still retains entries | Clear Cache Storage and inspect the Service Worker. |
| Cache key includes timestamps | URL is always unique | Use stable content hashes/versions that change only when content changes. |
| Relied on partitioning to protect CDN | Partitioning exists only in the browser | Configure keys/Vary and access policies at every cache layer. |

## 18. Production checklist

| Item | Review question | Expected outcome |
| --- | --- | --- |
| Primary key | Do method and target URI accurately distinguish representations? | Scheme/host/port/path/query preserve semantics. |
| Query | Which queries actually affect content/permissions? | Essential queries are not stripped from keys. |
| Vary | Which request headers does the response depend on? | Vary lists all fields affecting representation. |
| CORS | Does ACAO vary by Origin? | `Vary: Origin` and exact allowlist enforced. |
| Cookie | Does the response depend on session/user? | `private`/`no-store` per requirement; no shared caching of personal data. |
| Authorization | Can shared caches store auth responses? | Permitted only per explicit HTTP directives and threat model; `no-store` for sensitive data. |
| Partitioning | Does the design assume shared caches across top-level sites? | Tested on target browsers; partitioning never replaces server policies. |
| Freshness | Is cache key confused with max-age/ETag? | Keys, freshness, and validation are configured independently. |
| Fetch | Do cache modes fit data sensitivity? | Never `force-cache` private data. |
| Cache API | Are cache names and URL allowlists explicit? | Cache namespaces/versions actively managed. |
| Matching options | Are ignoreSearch/ignoreVary/ignoreMethod used? | Used only where proven safe for the representation. |
| Service Worker | Does the worker cache personal or error responses? | Caches only classified/allowlisted resources. |
| CDN/proxy | Do cache keys align with origin semantics? | Vary and custom keys verified across all layers. |
| Cache poisoning | Do responses depend on unkeyed headers/inputs? | Forwarded headers validated; untrusted inputs never produce cacheable responses. |
| Invalidation | Do asset/API updates delete or bump entry versions? | Versioning and purging procedures exist. |
| Observability | Can cache hits/misses/variants be identified without logging secrets? | Normalized key metadata logged; credentials omitted. |
| Testing | Have multiple users, locales, Origins, queries, and cache modes been tested? | DevTools and staging evidence recorded. |

## 19. Self-check questions

1. What is the role of a cache key, and how does it differ from freshness?
2. What components make up the primary HTTP cache key?
3. Why are fragments not part of the HTTP request cache key?
4. How do query strings affect cache keys and cache-busting?
5. What information does `Vary` add when selecting response variants?
6. Why do CORS APIs reflecting `Origin` typically need `Vary: Origin`?
7. Why is `Vary: Cookie` not a general-purpose solution for personal data?
8. How does cache partitioning differ from `Vary`?
9. How does `Cache-Control: no-cache` differ from `no-store`?
10. Does the Fetch cache mode `no-store` automatically prevent a Service Worker from calling Cache API `put()`?
11. What security flaws can Cache API `ignoreSearch` and `ignoreVary` cause?
12. Why can a CDN suffer cache poisoning when responses depend on an unkeyed header?
13. When should content-hashed URLs and `immutable` be used?
14. How can you inspect the HTTP cache and Cache Storage using DevTools?

**Completion criteria:** learners can identify primary/secondary cache keys, explain `Vary` and cache partitioning, distinguish the HTTP cache from the Cache API, choose appropriate `Cache-Control`/Fetch modes, design caching for static/public/private/CORS responses, and detect cache confusion or poisoning through DevTools labs.
