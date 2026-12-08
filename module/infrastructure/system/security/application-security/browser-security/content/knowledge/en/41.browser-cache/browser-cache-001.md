# HTTP cache — mechanism for storing and reusing HTTP responses

> **Chapter:** Browser cache
> **Objective:** Understand cache keys, freshness, validation, Cache-Control, validators, and HTTP cache security risks.

## 1. What is an HTTP cache?

An HTTP cache stores responses to reuse for subsequent requests. A browser, proxy, or CDN can retain a response for a period of time and return it without re-downloading the entire body from the origin server.

Caching reduces latency, bandwidth usage, and backend load. Its behavior is governed by HTTP request/response headers, the cache implementation, and the policies of each infrastructure layer.

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=3600
ETag: "styles-v8"
```

## 2. Common cache layers

```mermaid
flowchart LR
  B["Browser"] --> SW["Service worker"]
  SW -->|"Cache API hit"| CS["Cache Storage"]
  SW -->|"fetch() / network"| BC["Browser HTTP cache"]
  B -->|"No controller"| BC
  BC --> CDN["CDN / reverse proxy"]
  CDN --> O["Origin server"]
```

| Layer | Scope |
| --- | --- |
| Browser HTTP cache | Private cache of a browser profile/context |
| Shared proxy cache | Shared across multiple clients |
| CDN edge cache | Cache at an edge location |
| Service Worker Cache Storage | Data managed by the application via the Cache API |

Service Worker Cache Storage differs from the HTTP cache. A service worker actively reads from and writes to Cache Storage; the HTTP cache follows HTTP caching semantics. A response can be held in both places.

## 3. Cache key

A cache needs to determine whether a new request matches a stored response. The basic key is typically based on the method and target URI; request headers declared in `Vary` can add distinguishing factors.

If the content depends on `Accept-Encoding`, the response can declare:

```http
Vary: Accept-Encoding
```

Do not assume a cache automatically includes every request header in the cache key. If the representation depends on a header that the cache does not account for, the response may be mistakenly served for a different request.

## 4. Freshness and validation

- **Freshness:** the response is still fresh, and the cache can reuse it without querying the origin.
- **Validation:** the response is stale or requires confirmation; the cache asks the origin whether the stored copy is still valid.

```mermaid
flowchart TD
  R["Request"] --> C["Look up cache entry"]
  C --> F{"Still fresh?"}
  F -->|"Yes"| H["Return stored response"]
  F -->|"No"| V["Send conditional request"]
  V --> N{"Origin"}
  N -->|"304"| U["Use old body, update metadata"]
  N -->|"200"| S["Use new response"]
```

## 5. Cache-Control

`Cache-Control` is a response header that describes how caches are permitted to store and reuse a response.

| Directive | Meaning |
| --- | --- |
| `max-age=N` | Freshness lifetime in seconds |
| `s-maxage=N` | Freshness for shared caches; takes precedence over max-age/Expires in shared caches |
| `public` | Allows shared caches to store the response in cases permitted by HTTP rules |
| `private` | Only private caches may store; shared caches must not store |
| `no-cache` | May be stored, but must be validated before reuse |
| `no-store` | HTTP caches must not store the response |
| `must-revalidate` | Once stale, must be validated before reuse |
| `proxy-revalidate` | Similar rule for shared caches |
| `immutable` | Indicates the response will not change during its freshness lifetime |
| `stale-while-revalidate` | May serve stale while revalidating in the background if supported |
| `stale-if-error` | May serve stale when the origin errors if supported |

Extensions such as `immutable` and `stale-while-revalidate` need to be verified against the target browsers/CDNs.

## 6. no-cache and no-store

| Directive | May be stored? | May be used without asking origin? |
| --- | --- | --- |
| `no-cache` | May be stored | No; requires validation |
| `no-store` | Must not be stored | Not applicable |

`no-cache` does not mean do not cache. It allows keeping the body, but requires confirmation before reuse. `no-store` instructs caches not to store the new response; it does not delete old entries or data in Cache Storage.

## 7. max-age and s-maxage

```http
Cache-Control: public, max-age=60, s-maxage=600
```

In this example, a private browser cache uses a max-age of 60 seconds; a shared cache uses an s-maxage of 600 seconds. Shared caches apply s-maxage instead of max-age/Expires when calculating freshness.

`s-maxage` also implies `proxy-revalidate`: a shared cache must not use a stale response after expiration without successful validation.

CDNs may have their own rules that override origin cache headers; actual edge behavior must be verified.

## 8. private and public

`private` is appropriate for responses specific to a single user:

```http
Cache-Control: private, max-age=60
```

A private browser cache may store it; shared caches must not store it.

Do not set `public` on personalized responses. A response containing session-, account-, or tenant-specific data may be served to the wrong user if the shared cache key/policy does not distinguish them properly.

Requests with `Authorization` have specific restrictions regarding shared caches. Only allow shared caching when the data is genuinely shareable and the policy satisfies HTTP caching rules.

## 9. no-store does not erase every trace

`Cache-Control: no-store` instructs HTTP caches not to store the response. It does not erase:

- Previously existing cached copies.
- IndexedDB or localStorage.
- Cache Storage managed by a service worker.
- Content already saved by the user through other means.

For sensitive pages, combine `no-store` with session lifecycle management, logout/revocation, and verification that the service worker does not proactively cache the response.

## 10. Expires, Date, and Age

```http
Date: Sun, 22 Nov 2026 08:00:00 GMT
Expires: Sun, 22 Nov 2026 09:00:00 GMT
Age: 120
```

`Date` is the time the response was generated as an HTTP date. `Expires` is the time the response loses freshness; max-age/s-maxage typically takes precedence over Expires. `Age` is the estimated time the response has existed in a cache, not the remaining time.

If there is no explicit freshness lifetime, some caches may use heuristics based on Last-Modified. Always set an explicit Cache-Control for important or personalized content.

## 11. What is an ETag?

`ETag` is a validator that identifies a specific version of a representation. When a cache needs to check a stored response, it can send `If-None-Match` with the received ETag:

```http
ETag: "article-v12"
```

Validation request:

```http
GET /article HTTP/1.1
If-None-Match: "article-v12"
```

If the representation has not changed, the server returns 304. The browser uses the stored body and updates freshness metadata according to the response. If the content has changed, the server returns a new response, usually 200 with the new body and a new ETag.

## 12. Strong ETag and weak ETag

```http
ETag: "asset-v8"
ETag: W/"page-v8"
```

- A strong ETag has no `W/` prefix and represents the representation under strong validator semantics.
- A weak ETag has the `W/` prefix; it indicates semantically equivalent content as defined by the server, not necessarily byte-for-byte identical.

A weak validator can be suitable for revalidating HTML when representational differences do not affect meaning. A strong validator is required for certain operations requiring exact byte comparison, such as certain range request / If-Range scenarios.

ETag values are server-defined and are not required to be a cryptographic hash. The value must change whenever the representation needs to be treated as a new version.

## 13. Last-Modified and If-Modified-Since

The server can provide the last modification time:

```http
Last-Modified: Sat, 21 Nov 2026 15:30:00 GMT
```

The cache can send:

```http
If-Modified-Since: Sat, 21 Nov 2026 15:30:00 GMT
```

If the resource has not changed since that time, the server returns 304. If it has changed, the server returns a new response.

Last-Modified is simple to implement, but HTTP date resolution is one second; two updates within the same second can be hard to distinguish. File timestamps may also fail to reflect changes in dynamically generated representations. A server can send both ETag and Last-Modified.

## 14. If-None-Match and If-Modified-Since

If a request includes both `If-None-Match` and `If-Modified-Since`, `If-None-Match` takes precedence according to HTTP conditional request processing order. Last-Modified does not override the ETag check result when the If-None-Match condition has already decided the outcome.

Example:

```http
GET /app.js HTTP/1.1
If-None-Match: "app-v10"
If-Modified-Since: Sat, 21 Nov 2026 15:30:00 GMT
```

Server nodes must use consistent validator logic. If the same version returns different ETags across nodes, caches may revalidate inconsistently.

## 15. 304 Not Modified

`304 Not Modified` indicates that the stored representation may be reused. A 304 response carries no body; the cache uses the stored body and updates the appropriate metadata.

Headers such as `ETag`, `Cache-Control`, `Date`, or `Vary` may be sent to update entry metadata according to HTTP rules.

A server should not return 304 if there is no matching representation or based solely on an untrusted header. A client without a stored body will not be able to construct the content from a 304 response.

## 16. Vary: selecting variants by request header

`Vary` indicates which request headers influence the representation. Caches use the values of those headers when matching entries.

Example:

```http
Vary: Accept-Encoding
```

If content is compressed differently according to `Accept-Encoding`, the cache will not serve a br response to a client that only accepts gzip.

| Vary | When to use |
| --- | --- |
| `Accept-Encoding` | Compressing responses by encoding |
| `Accept-Language` | Content genuinely changes according to request language |
| `Origin` | CORS responses returning different ACAO values by Origin |
| `User-Agent` | Only when the representation truly differs by UA and cache fragmentation has been evaluated |

Do not add Vary indiscriminately. Too many variants reduce cache hit rates and increase storage usage. `Vary: *` prevents a stored response from matching subsequent requests for normal reuse.

## 17. Vary: Origin in CORS

If a server selects ACAO from an allowlist, the response needs to be differentiated by the request Origin:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

If a cache shares a response containing the ACAO of the first origin with another origin, the browser may reject the response; misconfigured caching can also cause data leaks.

`Vary: Origin` helps HTTP caches distinguish variants by Origin. CDNs may have custom cache keys; verify that the CDN actually honors Vary or adds Origin to the cache key.

Vary does not replace the CORS allowlist. The server must still validate that the origin is allowed before returning ACAO.

## 18. Request Cache-Control

Clients can send request directives:

```http
Cache-Control: no-cache
```

A request `no-cache` instructs caches not to use a stored response without validation. A request `no-store` instructs caches not to store the request/response under the applicable HTTP caching rules.

Request directives cannot guarantee that every proxy/CDN layer will bypass its cache if that layer enforces its own policy. When debugging, inspect both request headers and response headers.

## 19. Fetch Request.cache mode

The Fetch API has a `cache` property to control interaction with the browser HTTP cache:

```js
const response = await fetch("/api/catalog", {
  cache: "no-cache",
});
```

| Mode | General behavior |
| --- | --- |
| `default` | Uses fresh entries; stale entries may be revalidated; if no entry exists, fetches from the network |
| `no-store` | Bypasses the HTTP cache and does not update the HTTP cache from the response |
| `reload` | Ignores existing entries to fetch from the network, then may update the HTTP cache |
| `no-cache` | Revalidates the entry before use; if no entry exists, fetches from the network |
| `force-cache` | Uses a matching entry even if stale, if available; otherwise fetches from the network |
| `only-if-cached` | Uses only cached entries; if no matching entry exists, returns the corresponding gateway error |

`only-if-cached` can only be used with request mode `same-origin` per the Fetch API. Specific details remain subject to HTTP cache semantics and browser implementation.

Example:

```js
fetch("/assets/app.js", { cache: "no-cache" });
fetch("/api/private", { cache: "no-store" });
fetch("/offline-catalog", { cache: "force-cache" });
```

The Fetch cache mode controls the browser HTTP cache. It does not automatically delete Cache Storage, force a CDN purge, or alter backend cache policy.

## 20. XMLHttpRequest and the HTTP cache

XMLHttpRequest does not have a direct equivalent to Fetch's `Request.cache` property. XHR is still subject to HTTP caching semantics and request/response headers.

Example:

```js
const xhr = new XMLHttpRequest();
xhr.open("GET", "/api/catalog");
xhr.onload = () => console.log(xhr.status, xhr.responseText);
xhr.send();
```

Applications should define primary semantics using server-side response cache policies. Do not rely on adding custom request headers to guarantee every proxy/CDN bypasses its cache.

## 21. Cache strategy for static assets

For assets whose filenames include a content hash/version, the content at the URL does not change after release:

```http
Cache-Control: public, max-age=31536000, immutable
```

Examples:

- `app.4f8c2d.js`
- `styles.a18b9e.css`
- `logo.91cd10.svg`

When content changes, the build generates a new URL. Only use long-lived immutable caching when the URL is truly versioned/content-addressed. If you overwrite a file at the same URL, users may continue using the old version until the cache expires or is invalidated.

## 22. Cache strategy for HTML

HTML is typically the entry point referencing versioned assets. If HTML is cached for too long, browsers may continue referencing old bundles.

A common policy:

```http
Cache-Control: no-cache
ETag: "index-v42"
```

The browser may store the HTML, but must revalidate before reusing it. When the HTML has not changed, the server returns 304; when a new build is deployed, the server returns the new HTML containing the new asset hashes.

If the HTML contains personal data, consider `Cache-Control: no-store`.

## 23. Cache strategy for APIs and personal data

Public, non-personalized APIs can be cached if semantics allow:

```http
Cache-Control: public, max-age=60, s-maxage=300
```

APIs returning user/session-specific data should use a private policy, for example:

```http
Cache-Control: private, no-store
```

Or `private, no-cache` if storing in a private cache is desired while always validating before use. Evaluate security and UX requirements before choosing.

Do not assume a cookie automatically makes a response uncacheable. HTTP caches have their own rules; responses containing personal data must be explicitly marked so shared caches do not serve them to the wrong user.

`Vary: Cookie` is not a default solution for personal data. It can create a huge number of cache variants, is error-prone to configure, and still does not replace authorization. For sensitive data, use `private` or `no-store` as appropriate.

## 24. Shared cache, CDN, and cache keys

CDNs can cache responses at the edge to reduce round trips to the origin. You must determine:

- Which URL/query parameters participate in the cache key.
- Which headers are included in the cache key.
- Which cookies are ignored or used for differentiation.
- Whether requests with Authorization are cached.
- Whether cache rules override origin Cache-Control headers.
- How 304 responses and purges are handled.
- How Host/proxy headers are normalized and validated.

Do not enable "cache everything" for an entire website without excluding account routes, private APIs, POST/action endpoints, and personalized responses.

| Route | Recommended cache policy |
| --- | --- |
| `/assets/*` with content hash | Public, long max-age, immutable |
| `/` or HTML app shell | No-cache or short freshness + validator |
| `/api/public/*` | Public, short max-age if data is suitable |
| `/api/me`, `/account/*` | Private/no-store depending on sensitivity |
| `/login`, `/logout`, `/session/*` | Typically no-store |

These are design suggestions; inspect actual response contents and CDN behavior.

## 25. Cache partitioning in browsers

Some browsers partition network state/cache by top-level site to reduce the ability of third parties to use the cache as a cross-site tracking channel.

For example, the same CDN resource embedded from two top-level sites may not share the same cache partition depending on the browser:

```mermaid
flowchart TD
  R["Resource: cdn.vendor.test/lib.js"] --> P1["Top-level site: shop.example"]
  R --> P2["Top-level site: news.example"]
  P1 --> C1["Cache partition A"]
  P2 --> C2["Cache partition B"]
```

Partitioning behavior depends on the browser, version, and type of network state. Do not assume a cache hit from one site will be reused on another site.

Cache partitioning is a browser privacy measure; it does not replace Cache-Control, does not alter CDN cache keys, and does not protect the origin against cache poisoning.

## 26. HTTP cache and Service Worker Cache Storage

The two mechanisms have different APIs and lifecycles:

| HTTP cache | Cache Storage |
| --- | --- |
| Managed by the browser/network stack per HTTP semantics | Manipulated by the application via the Cache API |
| Relies on Cache-Control, validators, Vary, and freshness | Code chooses when to put/delete/match |
| Fetch cache mode can control certain behaviors | Not cleared simply because Fetch cache mode is no-store |
| Browser may automatically revalidate | Application must design versioning/invalidation |

Cache Storage example:

```js
const cache = await caches.open("app-shell-v3");
await cache.addAll(["/offline.html", "/assets/app.css"]);
const cachedResponse = await cache.match("/offline.html");
```

Responses with `Cache-Control: no-store` should not be proactively stored in Cache Storage by the application if the data is marked sensitive. The Cache API is code-managed; do not use it to bypass the server's security intent.

When debugging, check both DevTools → Network and Application → Cache Storage. A response showing "from ServiceWorker" does not mean it came from the HTTP cache.

## 27. Cache poisoning

Cache poisoning occurs when an attacker causes a cache to store a manipulated response, which is then served to other requests.

One scenario:

1. The origin reflects an untrusted header such as `X-Forwarded-Host` into content or a redirect.
2. The CDN does not include that header in its cache key.
3. The attacker sends a request with a malicious header value.
4. The CDN stores the affected response under the shared key.
5. Other users receive the poisoned response.

Defenses:

- Only trust proxy headers from controlled reverse proxies.
- Normalize and validate Host/forwarded headers.
- Include every input affecting the representation in the cache key or prevent them from affecting cacheable responses.
- Use Vary properly when the representation depends on request headers.
- Never reflect untrusted input into HTML, redirects, or headers.
- Separate cache keys by host/tenant/locale when content depends on those factors.
- Test cache behavior with varied header/query values.

Do not inspect only the origin response; inspect responses behind the CDN because cache keys and cache rules may differ.

## 28. Cache deception

Cache deception occurs when an attacker tricks a shared cache into misinterpreting a sensitive response as a cacheable static asset.

For example, an application serves account content for:

```text
/account/profile
/account/profile/style.css
```

If the router ignores the suffix and still returns the profile, while the CDN caches every URL ending in .css, the personalized response may be stored under a cache key that looks like a static asset.

Defenses:

- Set `Cache-Control: private, no-store` on sensitive routes.
- Configure CDN caching based on route/response semantics, not solely file extensions.
- Normalize paths and handle path suffixes consistently across proxies and the origin.
- Do not allow dynamic routes to return private content under URLs that cache rules might treat as assets.
- Test unusual routes, suffixes, queries, and path encodings.

## 29. Differences between cache poisoning and cache deception

| Attack | Mechanism | Goal |
| --- | --- | --- |
| Cache poisoning | Manipulates the cached response using improperly keyed inputs/headers | Serve a malicious response to subsequent requests |
| Cache deception | Causes the cache to store a sensitive response under a URL misidentified as static/cacheable | Expose user data |

Both can arise when CDN cache policies diverge from how the origin routes requests or generates content. Verify cache keys, route normalization, response headers, and edge rules.

## 30. Invalidation and deployment

Cache invalidation is the process of ensuring old stored copies are no longer reused. Several methods:

- Use new URLs when assets change (content hashing).
- Purge/invalidate the CDN by URL or tag.
- Revalidate using ETag/Last-Modified.
- Shorten freshness lifetimes for HTML entry points.
- Delete Cache Storage by version in the service worker.

You cannot rely on deploying new files at the origin to guarantee all caches immediately discard old versions. Browsers and CDNs may still retain fresh responses.

`Clear-Site-Data: "cache"` can instruct supported browsers to clear the origin's cache, but it does not replace CDN purging or Service Worker Cache Storage invalidation. Verify browser support and impact before using.

## 31. Policy examples by content type

### Content-hashed static assets

```http
Cache-Control: public, max-age=31536000, immutable
```

### HTML needing to pick up new deployments

```http
Cache-Control: no-cache
ETag: "index-v42"
```

### Frequently changing public API

```http
Cache-Control: public, max-age=30, s-maxage=120, stale-while-revalidate=30
```

### Personalized response

```http
Cache-Control: private, no-store
```

### Response that may be stored privately but always requires revalidation

```http
Cache-Control: private, no-cache
ETag: W/"account-view-v7"
```

Time values are examples only. Choose freshness based on update frequency, sensitivity, staleness tolerance, and product requirements.

## 32. Testing HTTP cache with DevTools

Practice in a lab/staging environment with synthetic data.

### Step 1 — Observe response headers

Open DevTools → Network, load an asset, and inspect:

- `Cache-Control`
- `ETag`
- `Last-Modified`
- `Date`
- `Expires`
- `Age`
- `Vary`

Record the status, size, and cache information displayed by the browser.

### Step 2 — Check freshness

Reload the resource within max-age. Observe whether the browser uses the cache or sends a network request. Wait past the freshness lifetime and reload to observe revalidation.

### Step 3 — Check ETag and 304

Capture the ETag on the first load. Send a subsequent request with the validator via browser or test tool. Verify that the 304 response has no body and the browser uses the stored body.

### Step 4 — Compare no-cache and no-store

Set each response policy in turn:

- `Cache-Control: no-cache`
- `Cache-Control: no-store`

Observe whether the browser stores an entry and revalidates. Check actual responses rather than relying solely on memory/disk cache labels.

### Step 5 — Check Vary

Have a lab endpoint return variants by `Accept-Language` or `Origin`, declaring the corresponding Vary header. Send requests with two different values and verify the cache does not serve the wrong variant.

### Step 6 — Check Fetch cache modes

Test `default`, `no-cache`, `no-store`, `reload`, `force-cache`, and `only-if-cached` within the same origin. Observe requests and responses; remember `only-if-cached` requires request mode `same-origin`.

### Step 7 — Distinguish HTTP cache and Cache Storage

Open Application → Cache Storage and Network. Clear the cache entry in the lab, reload the page, and observe whether the response comes from the service worker or the HTTP cache.

### Step 8 — Check the CDN

In staging, request the same URL with appropriate Host/Origin/Accept-Encoding/query variations. Inspect `Age`, `Vary`, and CDN cache status headers, and verify the cache key does not mix personalized responses.

Do not send poisoning payloads to a production CDN or test cache deception against real user data.

## 33. Troubleshooting common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Browser does not cache response | no-store, method/status, or policy disallows caching | Inspect request/response headers and cacheability |
| Browser serves stale content | max-age still valid or asset URL unchanged | Version URLs or revalidate HTML |
| Always seeing 304 requests | no-cache response or entry requires revalidation | Check validator and freshness policy; 304 may be expected behavior |
| 304 but client displays no content | Client lacks corresponding body entry or cache metadata is wrong | Check cache entry, validator, and proxy |
| CDN caches responses across users | Personalized response publicly/shared cached or cache key lacks differentiation | Use private/no-store and fix CDN key/rules |
| CORS fails on only one origin | ACAO changes but cache does not vary on Origin | Add Vary: Origin and inspect CDN |
| gzip/br served to wrong client | Missing Vary: Accept-Encoding or misconfigured CDN key | Configure Vary/cache key properly |
| New asset still stale after deploy | Unversioned URL and cache still fresh | Content hashing, purge, or shorten freshness |
| API cached unexpectedly | CDN "cache everything" rule or response headers lack policy | Exclude private routes from shared cache |
| Account data appears at static-suffix URL | Cache deception due to router/CDN mismatch | Private/no-store and normalize routes/cache rules |
| Malicious response served to multiple users | Cache poisoning via unkeyed input | Validate inputs, Vary/key properly, and purge affected entries |
| Cleared HTTP cache but content remains | Service Worker Cache Storage or CDN still holds the response | Inspect each cache layer and invalidate accordingly |

## 34. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "no-cache means do not store." | The response may be stored, but must be revalidated before reuse. |
| "no-store clears all caches." | It prevents HTTP caches from storing the new response; it does not delete old entries, CDN copies, or Cache Storage. |
| "Cookies automatically make responses uncacheable." | Explicit policies are needed; personalized responses should use private/no-store as appropriate. |
| "ETag is always a hash of the file." | ETag is a server-defined validator, not necessarily a cryptographic hash. |
| "304 returns new content." | 304 has no body; the cache uses the stored body and updates metadata. |
| "Vary automatically adds every header to the cache key." | Only headers declared in Vary create HTTP variants under those semantics. |
| "Fetch cache: no-store clears Cache Storage." | Fetch cache mode controls the HTTP cache, not Cache API entries. |
| "CDNs always obey origin Cache-Control." | CDNs may have their own rules; edge configuration must be verified. |
| "Browser cache is always shared across all websites." | Browsers may partition cache/network state by top-level site. |
| "Cache poisoning and cache deception are the same." | One manipulates the response; the other tricks the cache into storing sensitive data. |

## 35. Secure HTTP cache design checklist

- Identify which cache layer handles the response: browser, proxy, CDN, or Cache Storage.
- Choose an explicit Cache-Control policy for each route group.
- Use content-hashed URLs and `immutable` for unchanging static assets.
- Use no-cache/validators for HTML that must update on deploy.
- Use private/no-store for personal or sensitive data per the threat model.
- Distinguish `no-cache` from `no-store`.
- Use consistent ETag/Last-Modified generation across nodes.
- Use Vary when representations depend on request headers; verify the CDN actually honors it.
- Do not use `Vary: Cookie` as a default solution for personal data.
- Verify Authorization, Cookie, tenant, and Host cannot leak private responses into shared caches.
- Inspect cache keys, query normalization, and forwarded headers.
- Prevent cache poisoning by validating inputs and keying every factor affecting the response.
- Prevent cache deception with consistent route normalization and semantic cache rules.
- Plan purges/invalidations for deployments.
- Distinguish the HTTP cache from Service Worker Cache Storage.
- Test browser cache partitioning and target browser behavior.
- Inspect Network headers, Age, 304s, and CDN cache status in staging.

## 36. Self-check questions

1. How does the HTTP cache improve performance and reduce load?
2. How does the browser HTTP cache differ from Service Worker Cache Storage?
3. What factors is a basic cache key built from?
4. How does freshness differ from validation?
5. How do Cache-Control `no-cache` and `no-store` differ?
6. Which types of caches do `max-age` and `s-maxage` apply to?
7. How do `private` and `public` affect shared caches?
8. What do `Date`, `Expires`, and `Age` describe?
9. How are `ETag` and `Last-Modified` used for revalidation?
10. How does a strong ETag differ from a weak ETag?
11. Does `304 Not Modified` carry a body?
12. What error does `Vary: Origin` help prevent for CORS responses?
13. What modes does Fetch `Request.cache` have, and what constraint applies to `only-if-cached`?
14. Why do personalized responses require a private/no-store policy?
15. How does cache poisoning differ from cache deception?
16. What should be checked when a CDN serves the wrong response?

**Key takeaway:** The HTTP cache stores and reuses responses based on cache keys, freshness, validators, and per-layer policies. Cache-Control defines how responses may be stored and reused; ETag/Last-Modified support revalidation; Vary differentiates variants by request headers. Use long-lived caching for content-hashed assets, revalidate HTML that needs updates, and protect personal data with appropriate private/no-store directives. Verify CDN cache keys, cache partitioning, and boundaries with Service Worker Cache Storage to prevent cache poisoning, cache deception, and data leaks.
