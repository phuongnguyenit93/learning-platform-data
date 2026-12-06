# Browser Caching, Shared Proxies, and CDNs

## 1. Why Does an HTTP Cache Have More Than One Storage Location?

In the **HTTP Caching** chapter of the **DATA_CACHING** module, suppose a Spring Boot API serves product information, a website serves JavaScript/CSS, and users connect from many countries. When an HTTP response is received, **not only the application server** can reuse data. A browser can store the response locally; a shared proxy can serve multiple clients; and a CDN can keep copies at points of presence close to users.

~~~mermaid
flowchart LR
    U["User"] --> B["Browser HTTP cache<br/>private/client"]
    B --> P["Shared proxy / reverse proxy"]
    P --> E["CDN edge PoP"]
    E --> O["Origin web/API"]
    O --> R["Redis / Caffeine / database"]
    E -.->|Edge hit| B
    P -.->|Proxy hit| B
    B -.->|Browser hit| U
~~~

This is a **logical diagram**. The actual path depends on network routing: a browser may connect **directly to the CDN**, the CDN itself acts as a shared reverse proxy, and an enterprise does not necessarily have a separate shared proxy in front of the CDN. The browser cache resides on the user's device; the CDN edge resides at the provider's PoPs; and the origin may use Caffeine/Redis on the application side.

Three core questions:

1. **Who is allowed to reuse the response?** A specific browser or multiple different users?
2. **For how long can it be reused?** Is the response still *fresh*, must it be revalidated, or can it be served *stale* per policy?
3. **When content changes, which copies must be invalidated?** Browsers, individual proxies, multiple CDN PoPs, or caches at the origin?

The goal of **DATA_CACHING** is to reduce latency and source load while controlling **correctness, freshness, and capacity**. HTTP caching solves **response** reuse along the delivery path, complementing—not replacing—Caffeine/Redis data caches inside the service.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish **browser/private cache**, **shared proxy/reverse proxy**, and **CDN edge cache**.
- Design `Cache-Control` with `private`/`public`, `max-age`/`s-maxage`, `no-cache`/`no-store`, `must-revalidate`, and stale directives.
- Explain `Age`, `Date`, `Expires`, freshness, `ETag`/`Last-Modified` validators, and `304 Not Modified` responses.
- Understand URL/query/method cache keys and `Vary`, avoiding mixed representations or leaked personal responses.
- Choose policies for static hashed assets, HTML, public APIs, authenticated APIs, and data requiring strong consistency.
- Design **purge/invalidation** across multiple PoPs, versioned URLs, revalidation, and origin outages.
- Write Spring Boot response headers and test the browser → CDN → origin path with DevTools, `curl`, metrics, and fault injection.

## 2. Browser, Shared Proxy, and CDN: Three Trust Scopes

| Tier | Who manages it? | Who benefits from a hit? | Key characteristics | Risks to control |
| --- | --- | --- | --- | --- |
| **Browser HTTP cache** | User agent/browser on device | Primarily that browser/context | Can serve without hitting the network; depends on browser policy | Personal data retained on device; logout does not automatically guarantee deletion of all responses |
| **Forward shared proxy** | Organization/ISP/corporate network | Multiple permitted clients through the proxy | Shared cache on outbound traffic path | Must not store/expose private/auth responses under wrong policy |
| **Reverse proxy cache** | Site/system owner in front of origin | Multiple website visitors | Configurable routing rules, keys, TTL/eviction | Cache poisoning, wrong keys, stale invalidation |
| **CDN edge cache** | CDN across multiple PoPs | Multiple users passing through edge/PoP | Reduces RTT to origin and origin bandwidth | Copies across many PoPs; purge propagation, cache variation |
| **Origin Caffeine/Redis** | Application team | Requests reaching origin | Caches computation/DB results, independent of HTTP response cache | Business cache keys, transactions, and source staleness |

**Private** and **shared** are critical HTTP caching terms. `Cache-Control: private` does not mean "the response is encrypted"; it only restricts **shared caches** from storing the response. `Cache-Control: public` does not mean the response has been vetted for personal data; developers must still verify the content is genuinely safe to share.

### 2.1. Forward Proxy and Reverse Proxy

- A **forward proxy** accepts requests on behalf of clients and accesses the internet/origin; proxy policies can affect multiple clients.
- A **reverse proxy** is the entry point in front of the application origin, such as Nginx/Varnish or a CDN; it receives requests destined for the website's domain.
- Both **can** act as shared HTTP caches, but only when caching is enabled/permitted. A reverse proxy doing only load balancing does not cache by default.
- A CDN is typically a **distributed network of reverse proxies** across many PoPs, potentially with an added regional cache tier or origin shield; exact topology and behavior depend on the provider.

### 2.2. HTTP L1/L2 Differs from Caffeine/Redis L1/L2

~~~text
HTTP hit at browser:
  The request may NEVER leave the device.

HTTP hit at CDN:
  The request leaves the device, but may NEVER touch the origin.

HTTP miss at CDN, Redis hit at origin:
  The request reaches the backend but may NEVER touch the database.

HTTP miss across all tiers:
  The source may need to load data, return the response, and allow tiers to cache.
~~~

Therefore, a single "95% cache hit rate" figure is insufficient: you must know **which tier is hitting**, whether network/CPU/DB QPS actually dropped, and whether the data still meets its freshness contract.

## 3. HTTP Cache Flow: Fresh Hit, Stale Revalidation, and Miss

A cache inspects the request and response to decide whether it can store and reuse an entry. For a typical cacheable **GET**:

~~~mermaid
flowchart TD
    A["GET /products/P123"] --> B{"Cache has response matching key/Vary?"}
    B -->|No| O["Forward request to origin/next tier"]
    B -->|Yes| C{"Response still fresh?"}
    C -->|Yes| H["Return cached representation"]
    C -->|No| D{"Validator ETag/Last-Modified present?"}
    D -->|Yes| E["Conditional request If-None-Match / If-Modified-Since"]
    D -->|No| O
    E --> F{"Upstream response?"}
    F -->|304 Not Modified| G["Update metadata, reuse stored body"]
    F -->|200 or changed response| N["Update/replace cached response if permitted"]
    G --> H
    N --> H
    O --> N
~~~

### 3.1. Fresh Hit

If the cache holds a valid response and its **current age is less than its freshness lifetime** (after applying request/response constraints), the cache can serve from storage without calling upstream. A browser hit saves network traffic; a CDN hit saves an origin round trip.

### 3.2. Stale with Successful Revalidation

When a response is stale, the cache can send a **conditional GET** using a validator. If the origin confirms nothing changed, the `304 Not Modified` response **has no representation body**; the cache updates the corresponding metadata and serves the **stored body**. The user still receives the content as a normal successful GET, rather than seeing "a 304 page."

### 3.3. Cache Miss or Non-Storable Response

When no usable copy exists, the request continues to the shared cache/CDN/origin. A response with `Cache-Control: no-store` is an example that must not be intentionally stored in an HTTP cache. A response with `private` must not be stored by a shared cache, though a browser cache may store it if other conditions allow.

### 3.4. Not Every Request Is a Simple GET

HTTP caching rules depend on **method, status, response headers, request directives, and shared/private context**. Do not assume POST/PUT/PATCH requests are cached like GET, or that every 200 status automatically gets a long TTL. Some methods/statuses have special rules and can be cached when specific conditions hold, but **GET/HEAD** are the most common starting point.

## 4. `Cache-Control`: Same Header, Different Tier Interpretations

`Cache-Control` is the primary mechanism for responses and requests to express caching policies. Directives are **protocol instructions**, not a cron job demanding object deletion at exact second N. Caches must also satisfy other HTTP conditions such as authorization and representation matching.

### 4.1. Common Response Directives

| Directive | Meaning | Notes |
| --- | --- | --- |
| `public` | Allows storage in a shared cache when applicable HTTP conditions hold | Does not automatically enforce PII/tenant isolation |
| `private` | Shared caches must not store the response (non-field-name form) | Private/browser caches may store unless forbidden by another directive |
| `no-store` | Caches must not intentionally store the corresponding request/response | Does not mean immediate deletion of any previously stored copies |
| `no-cache` | May store, but **must revalidate before every reuse** | Does **not** mean "do not store" |
| `max-age=N` | Freshness lifetime of N seconds for caches in general | Based on response age, not always from when the client just received it |
| `s-maxage=N` | Freshness lifetime for **shared caches**, taking precedence over `max-age`/`Expires` there | Does not set a separate browser TTL |
| `must-revalidate` | Once stale, must not be reused without successful revalidation unless protocol permits otherwise | Important during upstream outages |
| `proxy-revalidate` | Stale revalidation requirement for shared caches | Does not apply identically to browsers |
| `stale-while-revalidate=N` | Allows serving stale for an N-second window **after becoming stale** while revalidating | Support level and revalidation behavior depend on the cache |
| `stale-if-error=N` | Allows serving stale on certain errors within the specified window | Not guaranteed to be enabled on every CDN; do not apply blindly to sensitive data |
| `immutable` | Hints that the representation will not change during its freshness lifetime | Useful for content-hashed URLs; not for HTML whose content changes at the same URL |
| `no-transform` | Restricts proxies from altering the representation per directive semantics | Different from prohibiting caching |

### 4.2. Three Important Examples

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
~~~

A **browser cache** may keep the response for 60 seconds if conditions permit; a **standards-compliant shared proxy/CDN HTTP cache must not store** this response. That does not make the response safe on a shared browser device or when requests lack proper authorization checks.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120
~~~

The browser has a 30-second freshness lifetime; shared caches may treat the response as fresh for 120 seconds when no overriding directives or constraints apply. **This is not a guarantee that the response is at most 120 seconds old since DB commit.** You must distinguish response age, propagation, revalidation, and source data.

~~~http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "product-P123-r21"
~~~

Browsers/proxies may keep a copy, but **must revalidate** before reusing it. If unchanged, upstream returns `304` and the body need not be re-downloaded. This differs from `no-store`: do not intentionally store the response.

### 4.3. Response Directives Do Not Mean "Always Cache"

Even when a response includes `public` or `max-age`, a shared cache still must check **request `Authorization`**, method, status, `Vary`, and other conditions. A CDN may apply custom rules that ignore or alter headers as configured, but those must be documented as **specific CDN behavior**, not an HTTP guarantee.

## 5. `Age`, `Date`, `Expires`, and Computing Freshness Across Tiers

A common mistake is **granting a full new TTL whenever a response crosses a tier**—for instance, origin emits a 120-second TTL, CDN holds it for 110 seconds, and then the browser is given a fresh 120 seconds. HTTP caching includes **response age** and freshness calculation mechanisms specifically to avoid assuming a response was just created simply because it was just received.

### 5.1. Freshness Lifetime Differs from Current Age

Concept:

\[
\text{fresh when } \text{currentAge} < \text{freshnessLifetime}
\]

With `Cache-Control: max-age=120`, the freshness lifetime is generally 120 seconds (absent a higher-precedence directive at that cache). Caches use `Date`, `Age`, send/receive timestamps, and resident time to compute age per the HTTP caching algorithm. **Do not naively compute `now - Date`** when network delays, clock skew, and multiple hops exist.

Example:

~~~http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 02:00:00 GMT
Cache-Control: public, max-age=120
Age: 70
ETag: "catalog-v21"
~~~

If `Age: 70` is the response age upon receipt (ignoring a few seconds of network/processing for illustration), the response has about **50 seconds of freshness remaining**, **not a brand-new 120 seconds**. When a CDN receives a response from a preceding shared cache and serves it again, it must calculate cumulative age per HTTP rules.

### 5.2. `Age` Reflects Response Age, Not "Product Price Is Guaranteed Current"

`Age` estimates the response's age since the origin generated or validated it under the protocol, **not the time elapsed since the last PostgreSQL commit**. An API might itself read a 2-minute-old Redis snapshot and emit a fresh HTTP response with `Age: 0`; that response can still contain stale source data.

Therefore, strict freshness contracts require metadata such as `sourceRevision`, `sourceReadAt`, or source validation in addition to HTTP headers.

### 5.3. `Expires` and Precedence

~~~http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 02:00:00 GMT
Expires: Sat, 05 Dec 2026 02:05:00 GMT
~~~

`Expires` specifies the freshness expiration time as an HTTP-date. When a response carries a valid `max-age`, `max-age` takes precedence over `Expires`; at a shared cache, an applicable `s-maxage` takes precedence. `Expires` remains useful for legacy clients/configurations, but avoid emitting conflicting values that are hard to diagnose.

### 5.4. Heuristic Freshness Is Not a Business TTL Contract

If a response lacks explicit freshness directives, a cache may sometimes compute **heuristic freshness** for eligible responses/statuses, potentially based on `Last-Modified` or provider policy. This causes responses seemingly "without cache configuration" to still be retained in some situations.

For data with freshness requirements, **send explicit `Cache-Control`** rather than relying on browser, proxy, or CDN heuristics. Never treat the absence of `max-age` as equivalent to `no-store`.

### 5.5. Request Directives Also Affect Reuse

A client may send:

~~~http
GET /products/P123 HTTP/1.1
Host: shop.example
Cache-Control: no-cache
~~~

Basic meaning: instructs caches **not to use a stored response to satisfy the request without revalidating** upstream. `Cache-Control: max-age=0` is often used by browsers to trigger revalidation, though it is not identical to `no-store`.

Other request directives such as `only-if-cached`, `min-fresh`, and `max-stale` have their own semantics and are not supported uniformly across all browsers/CDNs; nor can `max-stale` override all response restrictions like `must-revalidate`. Do not base correctness solely on assuming an extension directive is understood by every hop.

## 6. ETag, Last-Modified, and Conditional Requests: Saving Bytes When Stale

If a response is stale yet the representation **has not changed**, re-downloading the entire body is wasteful. HTTP provides **validators** to check whether a new body needs to be sent.

### 6.1. ETag/304 Lifecycle

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as CDN / proxy
    participant O as Origin API
    B->>C: GET /products/P123
    C->>O: GET /products/P123
    O-->>C: 200 + body + ETag "P123-v21" + max-age=30
    C-->>B: 200 + body + ETag
    Note over B: After response becomes stale
    B->>C: GET + If-None-Match: "P123-v21"
    C->>O: Conditional GET if upstream validation needed
    O-->>C: 304 Not Modified
    C-->>B: 304 or served response per policy
    Note over B: Reuse stored body, update metadata
~~~

This diagram shows one **possible** path. A CDN may also serve a still-fresh response directly without asking the origin; an intermediate cache can revalidate on the browser's behalf. Not every conditional browser request must reach the origin.

### 6.2. Strong ETag and Weak ETag

~~~http
ETag: "product-P123-body-sha256-abc"
ETag: W/"product-P123-r21"
~~~

- **Strong ETag** indicates byte-for-byte representation equivalence under HTTP validator semantics; emit only when the origin guarantees true strong representation versioning.
- **Weak ETag** (prefixed with `W/`) is suited for semantic equivalence in cache revalidation when bytes may differ while the representation remains equivalent.
- `If-None-Match` with GET/HEAD generally uses **weak comparison** to check whether the representation is unchanged for caching.
- `If-Match` used in optimistic concurrency updates requires **strong comparison**; a weak ETag cannot substitute for a transactional update version guard.

Do not take a DB revision and declare it a strong ETag if actual output varies by locale, compression, field visibility, feature flags, or serialization not captured by that revision.

### 6.3. Conditional GET

~~~http
GET /products/P123 HTTP/1.1
Host: shop.example
If-None-Match: "product-P123-r21"
~~~

If the selected representation still matches the validator per HTTP rules, the origin can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-P123-r21"
Cache-Control: public, max-age=30, s-maxage=90
Date: Sat, 05 Dec 2026 02:01:00 GMT
~~~

No representation body is sent in `304`. The cache updates the stored response's metadata per protocol rules. `304` saves **response body bytes**, though it still incurs a round trip to the validating hop. A browser fresh hit sends no new request and saves even more network overhead.

### 6.4. Last-Modified and If-Modified-Since

~~~http
Last-Modified: Fri, 04 Dec 2026 09:30:00 GMT
~~~

On revalidation:

~~~http
If-Modified-Since: Fri, 04 Dec 2026 09:30:00 GMT
~~~

`Last-Modified` is easy to derive from file or source record timestamps, but time/clock resolution may fail to distinguish two updates close together. For APIs with reliable revisions, an ETag properly built for the selected representation is usually more trustworthy for validation. If a request sends both `If-None-Match` and `If-Modified-Since`, the origin must apply HTTP precondition precedence rules rather than independently requiring both to pass.

### 6.5. Validators Do Not Replace TTL

`ETag` defines **how to ask whether the representation changed**; `max-age` determines **how long the cache can use the response without asking**. You can have:

~~~http
Cache-Control: no-cache
ETag: "price-P123-r21"
~~~

Every reuse requires validation, though the body is only resent when needed. Or:

~~~http
Cache-Control: public, max-age=300
ETag: "asset-sha256-abc"
~~~

Within the freshness window, the cache can serve immediately, even if the origin publishes a new version at the same URL 10 seconds later. For immutable content-hashed URLs, this is intentional; for dynamic data, appropriate policies and invalidation are required.

## 7. HTTP Cache Keys: URL Alone May Not Be Enough

In Caffeine/Redis systems, the cache key is typically tenant + ID + version. In HTTP, the cache usually starts from **request method, target URI**, and request aspects required by `Vary` or cache-key configuration; a CDN may customize further by host, protocol, headers, cookies, query parameters, and device class.

### 7.1. Similar URLs Are Not One Cache Item by Default

~~~text
https://shop.example/products/P123?locale=vi&currency=VND
https://shop.example/products/P123?currency=VND&locale=vi
https://shop.example/products/P123?locale=en&currency=USD
https://shop.example/products/P123?locale=vi&currency=VND&debug=true
~~~

Some query permutations may represent identical semantics yet different URI strings, causing **cache fragmentation**. Conversely, dropping `currency` or `locale` parameters to raise hit rates can return wrong prices or languages. Only canonicalize if the application has a well-defined equivalence spec (param order, duplicate keys, encoding, default values).

### 7.2. `Vary` Selects Representations by Request Headers

~~~http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=120, max-age=30
Vary: Accept-Language
Content-Language: vi
~~~

`Vary: Accept-Language` informs caches that a stored response may only be reused for requests whose corresponding header satisfies matching rules. If the origin returns Vietnamese or English based on `Accept-Language` yet omits `Vary`, a shared cache may mix the two variants.

Example:

~~~http
Vary: Accept-Encoding
~~~

Helps distinguish encoded representations per HTTP semantics. Proxies/CDNs often handle gzip/br compression and `Vary`, though actual behavior depends on compression/normalization settings. Strong ETags must also align with the selected representation.

### 7.3. `Vary` Does Not Automatically Cover Every Dimension

If content depends on `X-Tenant-ID` yet the cache key/CDN does not differentiate tenants—or the origin omits the appropriate header variation—cross-tenant data leaks can occur. For private content, **`Cache-Control: private/no-store` is usually a safer starting point** than trying to create thousands of variants via `Vary: Authorization, Cookie`.

`Vary: *` indicates that the selected representation cannot be matched to subsequent requests using normal header matching; it is not a way to "cache all variations." Avoid varying on headers with huge cardinality such as request IDs or random tokens, which causes **cardinality explosion** and drives hit ratios near zero.

### 7.4. Custom CDN Cache Keys Must Align with Origin

Some CDNs allow **stripping tracking query params** (e.g., `utm_source`) from the cache key to improve hit ratios. Do this only if the origin response genuinely **never changes** based on those params. Stripping `preview=true`, `userSegment`, or `currency` can cause cache poisoning or data leaks.

CDN cache key customizations may differ from the browser's cache key; verify each layer. Do not assume `Vary` and customized CDN keys are automatically reconciled identically when override rules are active.

## 8. Browser HTTP Cache: Fastest for Users, Hard to "Purge" Remotely

Browser caching lets the device reuse responses across page reloads, route transitions, or shared assets across pages. On a fresh browser hit, **no request needs to be sent to the CDN or origin**.

### 8.1. Memory Cache and Disk Cache Are Not an API Contract

DevTools may display labels like `from memory cache`, `from disk cache`, or `304`. These are implementation details varying by browser, session, memory pressure, and policy. Applications **should not depend on a specific response residing in RAM versus disk**, only on HTTP caching semantics.

A response with `Cache-Control: private, max-age=60` may be stored by the browser, yet browsers are also subject to quotas, privacy settings, user data clearing, browsing modes, network policies, and partitioning. **`max-age` is how long an entry can be considered fresh once stored, not a promise that the browser will keep a copy for the full 60 seconds**.

### 8.2. Cache Partitioning and Modern Security Boundaries

Many browsers implement **network cache partitioning** by top-level site or privacy context to curb cross-site tracking. Consequently, a static asset at the same URL loaded on two different websites **does not necessarily** share a single physical cache entry. Behavior varies across browsers and versions; do not base capacity estimates on the assumption that every site on the internet shares one response cache.

### 8.3. Browser HTTP Cache Differs from Service Worker Cache API

~~~text
Browser HTTP cache:
    Controlled primarily via HTTP headers and browser cache algorithms.

Service Worker Cache API:
    Application scripts can explicitly store/read/delete Response objects.
    Can exist separately from the browser's HTTP cache mechanism.

Back/forward cache (bfcache):
    Browser may snapshot page state for fast back/forward navigation;
    not equivalent to HTTP response cache.
~~~

Adding `Cache-Control: no-store` must not be treated as a "command deleting all copies in the Service Worker Cache API" written by application code; logout flows must manage application-controlled storage, sessions/tokens, service workers, and client data layers per security requirements. Bfcache behavior is also browser-specific and subject to change; do not infer it naively from HTTP response cache headers.

### 8.4. Reload, Hard Reload, and "Disable Cache" Mode

A standard browser reload may issue conditional requests or apply specific policies. Hard reload / DevTools `Disable cache` can bypass HTTP caches to varying degrees depending on the browser, causing observed behavior to differ from real user traffic.

When measuring browser hits:

1. Use both a normal session and a DevTools session to distinguish behaviors.
2. Inspect **request headers and response headers**, not just the `Size` column.
3. Check whether responses carry `Age` or `304` along proxy/CDN paths.
4. Distinguish a browser hit (no network request sent) from a CDN hit (network request still sent).
5. Remember that a Service Worker can intercept requests and alter the flow.

### 8.5. Browsers Do Not Automatically Receive CDN Purges

If a CDN purges key `/assets/app.js`, a browser holding a **fresh copy** of `/assets/app.js` can keep using it without sending any request, so **a CDN purge cannot revoke copies already stored in browsers**. This is why static assets should use **content-hashed URLs** rather than overwriting files at a long-lived URL.

## 9. Shared Proxy Cache: Shared Caching Requires Clear Data Boundaries

A shared cache serves multiple users; therefore, a cache key or header mistake can lead to **cross-account data leakage**. Having tenant-aware keys in the origin's Redis cache is insufficient if the HTTP layer in front shares a URL without separating response variations.

### 9.1. What a Shared Cache Must Consider

A standards-compliant HTTP shared cache may only store/reuse when method/status/headers and **`Authorization` requirements** satisfy caching rules. In particular, a response to a request containing `Authorization` normally **must not be reused from a shared cache** unless the response includes an explicit permitting directive under HTTP caching rules, such as `public` or `s-maxage` in an appropriate context. This is a **protective rule**, not a reason to blindly slap `public` onto authenticated endpoints.

~~~http
GET /api/me HTTP/1.1
Host: shop.example
Authorization: Bearer [redacted]
~~~

A response containing private profile data should not be stored by a shared proxy/CDN:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
~~~

The two directives overlap in intent, with `no-store` being the stronger directive **not to store the response**; writing both makes the protective intent unmistakable. Still, headers do not replace proper authorization/transport security, and previously mis-cached copies may require separate remediation.

### 9.2. Cookie and Set-Cookie Do Not Form a Complete Protection Layer

A `Cookie` request header or `Set-Cookie` response header **does not always automatically prohibit response caching** in all HTTP scenarios. Shared cache/CDN behavior also depends on HTTP constraints and specific bypass/cache rules.

Dangerous example:

~~~http
GET /dashboard HTTP/1.1
Cookie: session=...

HTTP/1.1 200 OK
Cache-Control: public, s-maxage=600
Set-Cookie: session=...
~~~

If the body or headers vary per user and the CDN is configured to cache/share by URL, profiles, carts, or cookies can leak. **Never treat "CDNs bypass when Cookie is present by default" as a security guarantee** without testing the exact product and configuration.

### 9.3. Proxies Cannot Magically Fix Semantically Incomplete Keys

~~~text
GET /api/product/P123      -> payload depends on tenant 42
GET /api/product/P123      -> payload depends on tenant 99
~~~

If two requests use identical URLs yet differ in response by identity, you must **forbid shared caching** or build properly scoped cache keys and a secure authorization contract. Choosing `Vary: Authorization` merely to "enable shared caching for accounts" creates major risks around token cardinality, misconfiguration, and post-logout data persistence; for private data, `private/no-store` is usually simpler and more reliable.

### 9.4. Forward Proxies Are No Longer Mandatory on Every Path

Not every request traverses a caching forward proxy. HTTPS/TLS, HTTP/2/3, network topology, and browser privacy limit where proxies can inspect content. Reverse proxies/CDNs controlled by the site owner typically sit at an **authorized TLS termination point** to cache HTTPS responses. Never assume an arbitrary network proxy can inspect and cache encrypted HTTPS content.

### 9.5. Storing a Response Does Not Mean "Always Served"

Even after storing a response, a cache must still verify:

- Freshness (`Age` vs. `s-maxage`/`max-age`).
- `Vary`/request matching and status/method constraints.
- Request `Cache-Control` and conditional headers.
- Revalidation when `no-cache` or stale per contract.
- Protective rules for authenticated responses and headers.
- Provider override rules, error handling, and cache key policies.

Thus a response can be stored yet **ineligible to serve the current request**.

## 10. CDN Edge Caching: Moving Copies Closer to Users and Reducing Origin Load

CDNs typically deploy multiple **PoPs (points of presence)** across geographic regions. When a user accesses `shop.example` through a CDN, the edge may serve from its local cache or proceed to another cache tier/origin. The same URL can be a hit at PoP A and a miss at PoP B.

~~~mermaid
flowchart TD
    A["User in Region A"] --> EA["CDN edge A"]
    B["User in Region B"] --> EB["CDN edge B"]
    EA --> S["Regional cache / Origin shield (if configured)"]
    EB --> S
    S --> O["Origin Spring Boot"]
    O --> D["Caffeine / Redis / DB"]
~~~

### 10.1. Hit/Miss Is Per-PoP and Per-Cache-Key State

~~~text
PoP A: /assets/app.abc123.js -> HIT, Age 30
PoP B: /assets/app.abc123.js -> MISS, fetch from origin
PoP C: /assets/app.abc123.js -> STALE, revalidate
~~~

An aggregate "90% CDN hit ratio" can hide a low-traffic PoP constantly missing, a rarely used `Accept-Language` variant, or a URL with random query parameters causing key fragmentation.

### 10.2. Origin Shield / Hierarchical Caching

Some CDNs provide an **origin shield**, regional cache, or intermediate tier so multiple edge misses can be served by one shared tier before reaching origin:

~~~text
Edge A MISS ─┐
Edge B MISS ─┼─> Regional cache HIT -> does not call origin.
Edge C MISS ─┘
~~~

This is an architectural/configuration option, **not a mandatory feature of every CDN**. Adding a tier reduces origin requests but can add complexity to revalidation/purge, cache age, and tail latency on certain paths. Measure on real traffic.

### 10.3. CDNs Are More Than Storage

A CDN can provide:

- TLS termination and HTTP/2/3, connection reuse.
- Compression and image optimization/transformation as configured.
- Request routing, edge functions, security controls.
- Custom cache keys, bypass, stale-on-error, purge APIs.

Each capability has **provider-specific semantics and limits**. Do not infer from one CDN that another supports identical `Surrogate-Control`, soft purge, cache tags, or origin shield.

### 10.4. CDNs Only Help Cacheable Content with Proper Keys

An `/api/me` endpoint returning private data may still benefit from CDN TLS/network routing, yet **must not cache shared bodies**. Meanwhile, a content-hashed JS file accessed millions of times suits long edge and browser caching. The value of a CDN does not mean every endpoint should use `public, s-maxage=86400`.

### 10.5. Multi-PoP Complicates Invalidation

When an origin product revision changes:

~~~text
DB commit v22
CDN PoP A still holds v21
CDN PoP B still holds v21
CDN PoP C already fetched v22
Browser X still holds v21 with unexpired max-age
~~~

A CDN purge request may require propagation across many PoPs and cache tiers. **Do not assume purges complete simultaneously at all PoPs**; check provider SLAs, APIs, retry behavior, and real status. Browser caches do not receive a direct purge signal merely because the CDN deleted an entry.

## 11. Choosing Policies by Content Type: Static Assets, HTML, APIs, and Private Data

No single `Cache-Control` fits every URL. Responses differ in **change frequency, risk, key cardinality, and invalidation capability**.

### 11.1. Content-Hashed Static Assets

~~~http
GET /assets/app.9f0c2a4e.js HTTP/1.1
Host: shop.example

HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000, immutable
ETag: "app-9f0c2a4e"
~~~

**Prerequisite:** the content-hashed URL **genuinely changes whenever the asset's bytes change**; deployments must never overwrite different bytes at an old URL. A one-year TTL is a common example for **immutable assets**, not a rule for every JS file.

When deploying a new version:

~~~text
Before: /assets/app.9f0c2a4e.js
After:  /assets/app.a7b3d1c9.js
~~~

New HTML references the new URL; browsers still holding the old version at the old URL suffer no representation mismatch. This is **cache busting via URL versioning**, typically far more effective than trying to purge browsers.

### 11.2. HTML Entry Point / Index Page

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: no-cache
ETag: W/"homepage-deploy-r42"
~~~

An HTML entry point can be stored for conditional revalidation, yet must be checked before use so users pick up new asset URLs promptly. For pages containing personal data, add **private/no-store** restrictions matching sensitivity rather than applying the public landing page policy.

### 11.3. Public Catalog API with Explicit Stale Budget

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=20, s-maxage=60
ETag: W/"product-P123-r21-locale-vi"
Vary: Accept-Language
~~~

This example allows browsers to hold for 20 seconds and shared caches for 60 seconds. Use only when responses are **truly identical across all viewers in the same variant**, containing no session/cart/personal discounts. If display prices must update within 5 seconds, `s-maxage=60` is the wrong policy even though it is valid HTTP.

### 11.4. Authenticated Account APIs

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
~~~

Routes like `/api/me`, payment status, permissions, and personal financial data generally require no shared caching, and often need `no-store` in the browser as well due to sensitivity. Never treat `private` as encryption or token revocation.

### 11.5. 404s, Redirects, and Error Responses Also Need Policies

It is not only `200 OK` that can be cached under HTTP. Some statuses (e.g., `301`, `404`, or other statuses with applicable cacheability rules) can be cached under certain conditions, including heuristically.

If entity `P404` does not yet exist but is about to be created, a long-cached `404` at the CDN can cause **stale negative caching**: users keep seeing "not found" even after the DB has the record. Set explicit policies, short TTLs, or `no-store` for transient errors, and purge on entity creation if shared caches stored 404.

Do not send `public, s-maxage=600` on `500` responses containing internal errors, request IDs, or sensitive details. A CDN may have dedicated **error caching**: verify configuration rather than assuming all `5xx` responses are uncacheable.

### 11.6. Suggested Policy Table for Discussion

| Resource | Browser | Shared proxy/CDN | Invalidation |
| --- | --- | --- | --- |
| Content-hashed JS/CSS/image URLs | Long fresh, `immutable` | Long fresh | New URL when bytes change |
| Public HTML entry page | `no-cache` + validator | Revalidate or short TTL if appropriate | HTML/deploy change, optionally purge CDN |
| Public product details | Short `max-age` per budget | Separate `s-maxage` if permitted | ETag/revision, purge by product/event |
| Search result queries | Short TTL or `no-cache` | Only when query/user scope is properly defined | Query key, index change, tag/dependency |
| Profile/cart/payment | `private, no-store` per sensitivity | No shared-store | Authorization + session management |
| Temporary 404/5xx | Explicit policy, usually very short/no-store | Extreme caution with negative/error caching | Entity creation or service recovery |

Exact second counts should only be finalized **after locking down freshness/consistency contracts and taking measurements**. For endpoints with carts, customer-specific pricing, or permissions, "higher CDN hit ratio" never takes priority over correctness.

## 12. Invalidation and Purge: Multi-PoP Caches Do Not Self-Update After DB Commit

### 12.1. TTL Is Natural Expiry, Purge Is Active Request

When the source changes:

~~~text
Database product P123: revision 21 -> 22
Origin Caffeine/Redis: may still hold revision 21
CDN PoPs: may be holding HTTP response revision 21
Browser: may be holding a fresh copy of revision 21
~~~

**TTL expiration** causes each tier to stop treating a stored copy as fresh once expired. **Purge/invalidation** requests removal or marking stale of stored copies ahead of schedule. Neither proves that all requests after DB commit already see revision 22.

### 12.2. Purge by URL, by Tag, and Purge All

Common CDN operations (provider-dependent):

| Purge method | Advantage | Risk |
| --- | --- | --- |
| **URL** `/products/P123` | Targets a specific item | May miss query/locale/currency/header variants |
| **Cache tag / surrogate key** | Invalidates groups of URLs sharing a product/category dependency | Provider-specific; tags must be attached accurately across all variants |
| **Prefix/path** | Convenient for specific deploys/namespaces | Not supported by all CDNs; blast radius can be broad |
| **Purge all** | Conceptually simple | Simultaneous cold misses, surging origin QPS, long recovery |
| **Soft purge / mark stale** | Can allow revalidation/fallback from stale copy | Provider-dependent; stale bounds and origin error behavior must be clear |

`Surrogate-Key`, `Cache-Tag`, `CDN-Cache-Control`, or `Surrogate-Control` are mechanisms/headers whose support **varies by CDN/application**; not all providers parse, prioritize, or guarantee propagation identically. Rely on actual provider documentation and versions during implementation.

### 12.3. Source Events Should Start After Commit

An architectural flow:

~~~mermaid
sequenceDiagram
    participant W as Writer service
    participant D as PostgreSQL
    participant O as Outbox relay
    participant C as Cache invalidator
    participant E as CDN provider
    W->>D: UPDATE product revision 22 + INSERT outbox
    D-->>W: COMMIT
    O->>D: Fetch committed event
    D-->>O: ProductChanged(P123, revision 22)
    O->>C: Publish event (at least once)
    C->>C: Invalidate Caffeine/Redis with version guard
    C->>E: Purge related URLs/tags
    E-->>C: Accepted / operation status
~~~

**Writing the update and outbox event in the same transaction** prevents the DB from committing while the process dies before emitting the event. However, relays/consumers/CDN APIs can retry, duplicate, reorder, or lag; idempotency keys, retry/backoff, dead-letter handling, event lag tracking, and reconciliation are still needed.

### 12.4. "Purge Accepted" Does Not Necessarily Mean "Every PoP Updated"

A purge API may acknowledge receipt of the request without guaranteeing all PoPs have evicted yet. Never build a zero-staleness SLO solely on HTTP 202/200 from a purge endpoint. Use provider status APIs if available, synthetic probes across regions, and realistic propagation latency terms.

### 12.5. Why Do Browsers Stay Stale After a CDN Purge?

~~~text
T0 Browser GET /products/P123: 200, Cache-Control max-age=120.
T+20s DB commits new revision, CDN URL purge succeeds.
T+30s Browser GETs the same URL again: browser response is still fresh.
       No request goes to CDN; stale copy can still be shown.
~~~

If browsers must not hold copies past 20 seconds, **do not emit `max-age=120`** to browsers in the first place, or design appropriate URLs/versioning/revalidation. An edge purge **cannot revoke bytes already inside a browser**. For mutations initiated by the user themselves, the client can proactively drop local state, use version tokens, or re-fetch with cache bypass/revalidation per contract.

### 12.6. Purge-All Easily Triggers a Stampede

After `purge all`:

~~~text
20 PoPs × 1,000 hot URLs simultaneously miss = many origin fetches.
Origin Redis misses -> database source loads spike abruptly.
~~~

A CDN may offer collapsed forwarding/request coalescing or an origin shield, yet **do not assume these are enabled and protect every key by default**. Combine per-key load coalescing, source bulkheads, TTL jitter, rate-limited prewarming, and targeted cache-tag/prefix invalidation.

### 12.7. Distinguish Static Asset Deploys from Product Updates

- **Hashed-URL static assets:** no purge needed on every deploy; change filenames and update HTML refs. Old files may need to be retained while older HTML/browsers still run.
- **Dynamic product endpoints:** URL does not change when price/description changes; requires TTL/ETag/revalidation, CDN purge, or version-aware client flows.
- **Private APIs:** avoid shared caching; focus invalidation on application state, auth/sessions, and properly scoped caches.

Do not force all three into a single purge mechanism.

## 13. HTTP Cache Security: Data Leaks, Cache Poisoning, and Cache Deception

An HTTP cache sits in front of origin authentication logic in many architectures. If a shared cache serves a stored response **without asking the backend**, it must have sufficient information to determine that the response is **safe and valid** for the current requester.

### 13.1. Leaking Personal Data When Responses Are Shared-Cached

~~~text
Request A: GET /api/account/profile, Cookie=sessionA
Origin response: {"name":"User A","balanceMinor":...}
CDN: mistakenly caches response keyed only by URL

Request B: GET /api/account/profile, Cookie=sessionB
CDN: HITs User A's body -> data leak
~~~

This bug typically happens when a rule forces caching on `/api/*` or overrides origin `private/no-store` without accounting for identity. Never treat `Authorization` or `Cookie` alone as a safety guarantee if a CDN rule ignores, strips, or mis-normalizes them.

**Prevention:** private responses should return `private, no-store` when sensitive, configure CDN bypass for authenticated routes explicitly, and verify with two distinct accounts. Tokens/sessions must be verified at the data access point; caching must never substitute for authorization.

### 13.2. Cache Poisoning: Attacker Controls a Variant Unseen by the Cache Key

Suppose the origin alters its HTML response based on an `X-Preview-Mode` header, while the CDN keys only on `path`:

~~~text
Attacker: GET /home, X-Preview-Mode: debug
Origin: returns debug HTML embedding unexpected content
CDN: caches under key /home
Visitor: GET /home, CDN HITs debug HTML
~~~

This is a form of **key normalization mismatch**: an input affecting the representation is absent from the cache key/`Vary`. Therefore:

- Define an allowlist of inputs permitted to affect responses.
- Canonicalize queries/hosts/headers consistently across origin and CDN.
- Never use untrusted forwarding headers to construct absolute URLs or HTML without validation.
- For debug/preview modes, **disable shared caching** or isolate onto controlled routes/hosts.
- Write integration tests sending "added/altered headers/queries where the CDN still resolves the same key."

### 13.3. Cache Deception: URL Looks Like a Static Asset Yet Serves Private Content

A CDN may aggressively cache paths ending in `.css`, `.js`, or `.jpg`. If the origin router serves **account content** for an attacker-crafted "static-looking" path, the CDN can mistakenly cache private data.

**Prevention:** cache only allowlisted static directories/routes rather than relying solely on user-controlled extensions; verify origin `Content-Type`, headers, and route semantics. Private endpoints must always emit appropriate `no-store` directives, and CDN rules must never arbitrarily override that protection.

### 13.4. Signed URLs, Query Tokens, and Access Control

A URL with a signature, expiry, or token in the query string does not automatically make the response safe to shared-cache. Depending on the design, the edge must **verify the signature before serving a cached body**, even on HITs; never strip the token parameter from the key while also skipping authorization.

Conversely, including random signed tokens in the cache key creates huge cardinality and drives hit ratios near zero. Any optimization should only be applied after proving both **edge authorization and cache isolation** are sound. Do not log raw signed URLs or tokens into public metrics/traces.

### 13.5. Response Headers and Data Must Be Evaluated Together

Even if a body is public, a user-specific `Set-Cookie` header can still cause problems under shared caching. Some CDNs strip `Set-Cookie` on cached objects via rules; this is provider configuration that must be tested, not a default HTTP feature. Similarly, overly broad `Vary` causes unwanted bypasses, whereas missing `Vary` causes leaks.

### 13.6. CORS Is Not a Cache Confidentiality Boundary

`Access-Control-Allow-Origin` and CORS headers control **whether browser JS can read a cross-origin response**, not how a CDN stores the body. For CORS responses varying by `Origin`, `Vary: Origin` may be required so caches do not serve the wrong CORS policy, yet it **does not make sensitive data safe for shared caching**.

### 13.7. Invalidation of Permissions and Sensitive Data

When a user's permissions are revoked, a stale HTTP cached body containing an old authorization decision may remain fresh until expiration if the application is poorly designed. For sensitive actions, **the decision point must check current authorization per policy**; never rely on edge/browser TTLs to "auto-expire access" after N seconds. Short lifetimes reduce the risk window but do not replace security invariants.

## 14. Stale-while-revalidate and Stale-if-error: Balancing Latency and Freshness

When a cached response expires, waiting for origin revalidation can raise p99; if the origin is slow or failing, users may receive errors. Some caches support serving **stale** copies within a permitted window using standardized extension directives with system-dependent support.

### 14.1. An Illustrative Policy

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=60, stale-while-revalidate=20, stale-if-error=120
ETag: W/"product-P123-r21"
~~~

At a fully supporting shared cache:

- Within the **60-second freshness window** per `s-maxage`, responses can be served immediately.
- Once stale, within the applicable `stale-while-revalidate=20` window, the cache may return the old copy **while revalidating** in the background instead of blocking the request.
- On eligible upstream errors, `stale-if-error=120` may permit serving the stale copy within that window if other conditions allow.
- If `must-revalidate` or other restrictions are added, their interaction must be evaluated under the protocol and provider; do not assume stale serving remains enabled despite a mandatory revalidation directive.

**Do not add `60 + 20 + 120` into "always serves for 200 seconds."** Both stale windows apply under different conditions, have varying support, and can be overridden.

### 14.2. Stale-while-revalidate Is Not a "Periodic Background Refresh"

~~~text
T0: Cache stores product v21, fresh for 60 seconds.
T+61: A GET reaches the edge when the response is stale.
T+61: Edge can return stale v21 and trigger revalidation.
T+62: Origin returns 200 v22 or 304; edge updates cache.
~~~

If **no request arrives after T+60**, the cache does not necessarily proactively refresh right at T+60. This shares the conceptual idea of access-triggered refresh in Caffeine, yet **implementations and guarantees differ**; do not conflate HTTP cache extensions with Caffeine `refreshAfterWrite`.

### 14.3. Stale-if-error Helps Availability, Within Limits

A public news site can tolerate an old cover image for a few minutes during an origin outage. Checkout prices, access rights, or financial data **must not** be served stale even when the backend fails. Endpoints must be classified by acceptable staleness tolerances.

### 14.4. Applications Must Distinguish Source Errors from Cache Misses

~~~text
CDN MISS:
  No matching stored response; must fetch upstream.

CDN STALE:
  Old stored response exists; use only if policy allows.

ORIGIN ERROR:
  Upstream timeout/5xx/connection failure;
  not proof that the data does not exist.

ORIGIN 404:
  May be a genuinely non-existent entity
  or a negative-cache/error path; requires an explicit contract.
~~~

Do not turn an origin `500` or Redis timeout into JSON `{"notFound":true}` to make it "easy to cache," as the system will preserve a false business conclusion even after the source recovers.

### 14.5. "Serve Stale" Does Not Mean the Cache Verifies Transactions

If the DB commits v22 at T+5 yet the CDN keeps v21 until T+60, v21 is **fresh under HTTP** yet stale to the domain. `stale-while-revalidate` only governs after HTTP freshness expires; it knows nothing about DB commits. To meet a freshness SLO measured from DB updates, combine purges/events, version validation, or bounded TTLs and measure propagation time.

### 14.6. Intermediary Constraints

Some CDNs offer "serve stale on origin error" as a **separate rule** even when the origin omits `stale-if-error`, or may ignore the directive if CDN configuration lacks support. Document actual edge behavior; test 5xx, timeouts, 429, authorization, and conditional requests **per provider**. Never claim a header alone forces every edge to cache or serve stale.

## 15. Spring Boot: Emitting HTTP Cache Headers per Endpoint

In a Java service, Caffeine/Redis caches a `ProductSnapshot` **inside the application**, whereas HTTP cache headers instruct browsers and shared proxies/CDNs what to do with the **HTTP response**. Both policies must be designed together, yet they are **two distinct layers**.

### 15.1. Public API: Response Metadata and Validators

Example endpoint returning only **public product details**, non-personalized:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

record PublicProductDto(
    String productId,
    String locale,
    long sourceRevision,
    long displayPriceMinor,
    String currency
) {}

interface PublicProductQuery {
    PublicProductDto find(String productId, String locale);
}

@RestController
@RequestMapping("/public/products")
final class PublicProductController {
    private final PublicProductQuery query;

    PublicProductController(PublicProductQuery query) {
        this.query = query;
    }

    @GetMapping("/{id}")
    ResponseEntity<PublicProductDto> find(
        @PathVariable String id,
        @RequestParam(defaultValue = "vi") String locale
    ) {
        PublicProductDto dto = query.find(id, locale);

        // Weak validator: revision must cover EVERY semantic change
        // to the representation (price, name, flags, locale, etc.).
        String etag = "W/\"product-" + dto.productId()
            + "-loc-" + dto.locale()
            + "-rev-" + dto.sourceRevision() + "\"";

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL,
                "public, max-age=20, s-maxage=60")
            .eTag(etag)
            .body(dto);
    }
}
~~~

**Explanation:**

- `locale` is in the URL query, creating distinct resource targets; **if the representation instead varied by the `Accept-Language` request header rather than query**, the origin would need to emit `Vary: Accept-Language`.
- A **weak ETag** illustrates revision-level semantic equivalence without guaranteeing identical bytes if JSON serialization/compression changes.
- `sourceRevision` is useful only if it increments whenever **every field affecting the representation** changes. If locale, price tier, feature flag, or schema alters the body without updating it, the validator can be wrong. Another approach is hashing a canonical representation.
- `max-age=20` and `s-maxage=60` are **examples**; use `public` only after proving the response holds no personalization and stale budgets allow it.
- Spring MVC can handle conditional requests around `ResponseEntity`/ETag depending on pipeline/framework version; test an actual `If-None-Match` request receiving `304` under the right conditions. Do not assume this code alone solves source staleness or per-variant ETags.

### 15.2. Personal Profile: HTTP no-store

~~~java
@GetMapping("/me")
ResponseEntity<AccountProfileDto> myProfile(
    Authentication authentication
) {
    AccountProfileDto profile =
        accountService.loadAuthorizedProfile(authentication);

    return ResponseEntity.ok()
        .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
        .body(profile);
}
~~~

This is an **illustrative method snippet** inside a Spring REST controller, with application-defined `AccountProfileDto`/`accountService`. It does not itself supply authentication; `loadAuthorizedProfile` must enforce proper scope. Never treat `private, no-store` as a substitute for authorization, CSRF protection, or token security.

### 15.3. Content-Hashed Static Asset Resources

~~~java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class StaticAssetCacheConfiguration implements WebMvcConfigurer {
    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofDays(365))
                    .cachePublic()
                    .immutable()
            );
    }
}
~~~

This code illustrates policy for a **path containing only hashed-URL assets**. If `/assets/**` also contains files updated at the same URL, separate paths/rules or use a shorter TTL. Check that your Spring Framework version supports the methods used, and verify resource chains, compression, ETags, and static resource mappings in the real project.

### 15.4. HTML Entry Pages Must Allow Receiving New Deploys

~~~java
@GetMapping(value = "/", produces = "text/html")
ResponseEntity<String> homepage() {
    String html = renderer.renderPublicIndex();
    return ResponseEntity.ok()
        .header(HttpHeaders.CACHE_CONTROL, "no-cache")
        .body(html);
}
~~~

This example requires an application `renderer`. For bandwidth-saving revalidation, provide an appropriate `ETag` or `Last-Modified`; never emit a fixed ETag when the HTML changes. If the page contains account-specific data, apply a dedicated private/no-store policy.

### 15.5. Distinguishing HTTP Headers from `@Cacheable`

~~~java
@Cacheable(
    cacheNames = "productSnapshots",
    key = "#tenantId + ':' + #productId"
)
public ProductSnapshot findCached(String tenantId, String productId) {
    return repository.load(tenantId, productId);
}
~~~

Here `@Cacheable` can store values in **Caffeine or Redis** per the application's `CacheManager`; TTLs come from provider config. It **does not set** `Cache-Control` on the HTTP response. Conversely, a controller emitting `s-maxage` for the CDN **does not configure Caffeine's `expireAfterWrite` or Redis TTLs**.

### 15.6. Response Filters/Gateways Can Alter Headers

A Spring controller returning `Cache-Control: private, no-store` while an API gateway or reverse proxy rewrites it to `public, s-maxage=300` is a critical bug. Inspect **final headers reaching the browser and responses at CDN/origin**, not just controller unit tests. Security headers/cookies may also be injected by filter chains after the controller constructs the response.

### 15.7. ETag Does Not Replace Transaction Consistency

If a query reads a Redis snapshot at revision 21 even though the DB committed 22, the controller emits `ETag: W/"...r21"` and HTTP caches may revalidate 21 as "unchanged" **against the stale origin cache**. Meeting source freshness SLOs requires application-level invalidation/DB revision guards, not just ETags at the HTTP layer.

## 16. Proxy/CDN Cache Policy as a Configuration Contract

In production, a `Cache-Control` emitted by the origin may be honored, clamped, or overridden by the CDN. Rather than assuming "every edge obeys the header," the team should maintain a testable **cache policy contract**.

### 16.1. Endpoint and Expected Behavior Matrix

| Path | Origin header | CDN policy | Browser policy |
| --- | --- | --- | --- |
| `/assets/hash.js` | `public, max-age=31536000, immutable` | Long cache under immutable key | Long cache |
| `/` public HTML | `no-cache` + ETag | Revalidate per policy or deliberate short rule | Revalidate |
| `/public/products/P123` | `public, max-age=20, s-maxage=60` | Shared freshness max 60s when all conditions hold | 20 seconds |
| `/public/search?q=ssd` | `public` with very short TTL/conditions | Query key includes content-affecting params | Per `max-age` |
| `/api/me` | `private, no-store` | Bypass shared-store | Do not intentionally store |
| `/api/checkout` | `no-store` | Bypass shared-store | Do not intentionally store |

Include **two-user test results**, **cache key canonicalization**, **Vary variants**, **status/error policies**, **purge strategy**, **TTL/age limits**, and **origin-error fallbacks** in the contract.

### 16.2. Installing Nginx Does Not Automatically Create a Reverse Proxy Cache

Nginx/Varnish or a gateway only serves as an HTTP cache when cache storage, cache zones, keys, TTL/revalidation, and bypass rules are explicitly configured. Having a reverse proxy in front of Spring Boot does not automatically cache responses by `s-maxage`.

For explicitly configured proxies, verify:

1. Does the **key** include scheme/host/URI/query and request headers affecting the response?
2. Do **authorized requests** and private responses bypass properly?
3. How are **`Set-Cookie`, `Cookie`, and `Vary`** handled?
4. Is **freshness** taken from origin `Cache-Control` or overridden by policy?
5. Can **eviction capacity/disk** drop entries before TTL?
6. Does **purging** clear all relevant key variants and cache tiers?
7. Does **request collapsing** help when a hot key expires?
8. Does the **error policy** serve stale only within allowed budgets/permissions?

### 16.3. Configure CDNs by Route Name, Not "Cache Everything"

A safe policy typically classifies routes explicitly:

~~~text
Route: /assets/*  (content-hashed files only)
  Edge cache: enabled, obey long immutable freshness
  Browser: honor origin max-age
  Purge: URL versioning on deploy

Route: /public/products/*
  Edge cache: enabled with bounded TTL
  Key: host + path + query + allowed language/currency variants
  Authorization/cookies: reject or bypass personalized requests
  Purge: affected product URLs/tags after commit

Route: /api/me, /api/cart, /api/checkout
  Edge shared storage: bypass
  Browser: private/no-store by sensitivity
  Security: authentication/authorization always enforced
~~~

This is **pseudoconfiguration**, not a config file for a specific CDN. Each product has its own syntax and precedence rules; never paste this verbatim into Terraform or provider APIs without verification.

### 16.4. ETag/304 Across Intermediaries Must Preserve Variants

If a CDN recompresses responses or serves variants, validators must correspond to the **selected representation** per HTTP. Weak validators may suit revalidation when bytes differ while semantics match; strong validators must respect byte identity. If a proxy strips `Vary` or returns a variant-mismatched `304`, browsers may retain old bodies for the wrong representation.

### 16.5. URL Cache Key Configuration Impacts Security More Than Performance

Ignoring `utm_*` in the cache key can be reasonable if origin output never changes for tracking params. Ignoring `preview`, `locale`, `currency`, `authorization`, or session scope can cause leaks or correctness defects. Use an **allowlist of parameters that do not affect representations** and test variants, rather than dropping the entire query string just to boost hit rates.

## 17. Testing with curl, DevTools, and Clients with Real Caches

### 17.1. Verify Response Headers of a GET

In an authorized test environment against real test URLs, use:

~~~bash
curl -i 'https://shop.example/public/products/P123?locale=vi'
~~~

Observe:

~~~http
HTTP/2 200
cache-control: public, max-age=20, s-maxage=60
etag: W/"product-P123-loc-vi-rev-21"
content-type: application/json
date: Sat, 05 Dec 2026 02:00:00 GMT
~~~

This is an **illustrative response**, not live command output. `curl -I` sends a HEAD request, which can differ from GET in routing/configuration; to inspect headers of an actual GET without printing the body, run:

~~~bash
curl -sS -D - -o /dev/null 'https://shop.example/public/products/P123?locale=vi'
~~~

Plain `curl` does not maintain a persistent HTTP response cache across separate invocations like a browser; **running GET twice with `curl` does not prove a browser cache hit**. It can observe CDN/proxy hits along the path, provided you also verify provider headers and metrics.

### 17.2. Send Conditional Requests with ETag

Take the ETag from the initial response and send:

~~~bash
curl -i \
  -H 'If-None-Match: W/"product-P123-loc-vi-rev-21"' \
  'https://shop.example/public/products/P123?locale=vi'
~~~

If the selected representation matches and upstream implements conditional validation properly, the response can be `304 Not Modified` with matching headers and no body. If the source changed or the validator differs, it can return `200 OK` with a new body and new ETag.

**Testing note:** if the CDN holds a fresh copy and handles the conditional request itself, the `304` did not necessarily originate from the origin. Correlate CDN and origin logs/tracing/headers to tell which hop validated.

### 17.3. Inspect Age to Measure Shared-Cache Behavior

~~~http
HTTP/2 200
age: 45
cache-control: public, max-age=20, s-maxage=60
~~~

At a shared cache, `Age: 45` and `s-maxage=60` (assuming no other restrictions) suggest about **15 seconds of freshness remaining** at that instant. A browser evaluates freshness using `max-age=20` and received age, so it may consider the response **already stale on arrival**. The two tiers have distinct freshness policies; this is behavior to evaluate intentionally, not an Age display bug.

CDN-provided headers like `X-Cache: HIT`, `CF-Cache-Status`, or vendor-specific headers **are not part of a universal standard contract**; names, values, multi-tier hits, and metric accounting vary. Do not write tests that pass only when a single fixed header name appears across every CDN.

### 17.4. DevTools: Verify Whether the Browser Uses Local Cache

1. Open a page in a normal browser with the Network panel recording resource URLs and headers.
2. Load the page once and verify `Cache-Control`, `ETag`, and status.
3. Reload while fresh with **Disable cache unchecked**; observe whether resources are served from memory/disk cache or network requests are skipped.
4. Let time pass beyond freshness and check for conditional requests (`If-None-Match` / `If-Modified-Since`) and `304` responses if supported.
5. Compare against hard reload / Disable cache so you do not mistake a bypass test for real user behavior.
6. If the site uses a Service Worker, check whether the worker intercepts requests and caches responses via the Cache API.

### 17.5. Test Private APIs with Two Independent Sessions

In a test environment with **two test accounts**:

~~~text
Session A -> GET /api/me -> profile A
Session B -> GET /api/me -> profile B
Session A -> GET /api/me again -> profile A
~~~

Assert:

- Responses carry `Cache-Control: private, no-store` or the corresponding protective policy.
- The CDN never serves a HIT of A's response to B's request.
- After session logout/revocation, the app never serves stale profiles or permissions from local storage.
- Logs/metrics never contain raw access tokens, cookies, or PII.

Tests **must compare more than status 200**; compare payload content, identity scope, response headers, and cache provider behavior.

### 17.6. Test Vary by Language

~~~bash
curl -i -H 'Accept-Language: vi' \
  'https://shop.example/public/catalog'

curl -i -H 'Accept-Language: en' \
  'https://shop.example/public/catalog'
~~~

If the origin varies output by `Accept-Language`, responses need `Vary: Accept-Language` and the edge must match the correct variant. If the CDN normalizes language cache keys, explicitly test language groups/fallbacks; never cache Vietnamese and serve it to English requests simply because the URL matches.

### 17.7. Test TTL and Purge Across Multiple PoPs

~~~text
1. GET public URL from one or more test regions.
2. Record response revision and Age/hit status.
3. Update source and commit a new revision.
4. Send purge for the exact URL/tag via provider test API.
5. Track accepted -> propagation (if status is exposed).
6. GET from regions: returns new revision within freshness SLA.
7. Check whether older browsers within max-age still use the old copy.
~~~

Testing **multiple regions** requires authorized probing/routing infrastructure; never conclude from one request through a local PoP that every PoP globally is updated.

### 17.8. Test Origin Failures and Stale Directives

~~~text
Given: CDN cached a public response with stale-if-error
       within provider-supported scope.
When: origin returns 5xx or times out.
Then: CDN may serve stale if permitted by directive/provider policy.
      Once past stale allowance, must obey error/revalidation contract.
And: Private/auth endpoints must never unexpectedly serve another user's stale copy.
~~~

Measure **served response age** and **origin error rate** rather than seeing CDN HTTP 200 and assuming clean recovery.

## 18. Measuring Effectiveness: Browser Hits Do Not Appear in CDN Logs

A dashboard fed only by origin logs will show lower traffic, yet cannot tell how many requests stopped at browsers, how many stopped at the CDN, and how many hit Redis/Caffeine. You need **per-tier metrics**.

### 18.1. Traffic Funnel Across Tiers

~~~text
User navigations/resource requests
       |
       | Browser fresh hits (no network sent)
       v
Network requests to CDN/Proxy
       |
       | CDN/proxy hits, conditional 304
       v
Requests to Spring Boot origin
       |
       | Caffeine/Redis hits
       v
Database/source loads
~~~

You cannot compute `edgeRequests - originRequests` and call that **browser hit count**; browser hits never reach the edge. Browser telemetry / real-user monitoring must be designed with privacy and sampling in mind and usually does not expose every internal browser cache detail.

### 18.2. Per-Tier Metrics

| Tier | Useful metrics | Analytical caveats |
| --- | --- | --- |
| Browser | Transfer size, resource timing, real-user p75/p95, navigation latency | RUM sampling, Service Workers, and cache partitioning skew numbers |
| CDN edge | Provider HIT/MISS/REVALIDATED/STALE, origin fetches, bandwidth, p95/p99 | A request can traverse multiple cache tiers; HIT definitions vary |
| Shared proxy | Cache lookup result, Age, key cardinality, disk/memory usage | Not all proxies emit identical metrics |
| Origin | HTTP request rate, latency, status, conditional request/304 rate | Origin cannot observe browser/CDN hits |
| Caffeine L1 | Hit/miss, eviction, heap, GC | L1 hit does not mean HTTP responses are at the edge |
| Redis L2 | GET/s, keyspace hits/misses, evictions, expired keys, network | Redis hit is not a CDN hit |
| Source DB | QPS, p95/p99, connection pressure, retries | Miss bursts can spike QPS unexpectedly |
| Correctness | Source revision mismatch, stale age, purge propagation, cache key violations | HTTP Age differs from business data age |

### 18.3. Preliminary Origin Offload Formula

Suppose during a measurement window there are `R_e` requests arriving at the CDN edge and `R_o` requests actually forwarded to the origin by those edge requests:

\[
\text{Origin offload ratio} \approx 1 - \frac{R_o}{R_e}
\]

For example, `R_e=100,000` and `R_o=15,000` means roughly **85% of edge requests** avoided an origin fetch under this classification, **provided counts and measurement windows align**. Clearly exclude or define prefetches, revalidations, background refreshes, origin shields, multiple origins, and retries; this formula does not capture browser hits.

### 18.4. End-to-End Benefit Calculation

A 300 KiB resource downloaded 50,000 times/day:

- Browser fresh hits avoid both the network request and transfer.
- CDN hits still transfer bytes to the browser, yet avoid transferring from origin to edge.
- Conditional `304` still incurs request/RTT and some headers, yet avoids re-sending the body.
- Origin Redis/Caffeine hits can reduce DB QPS, yet users still pay the HTTP round trip to origin.

Never naively sum "80% browser hit + 80% CDN hit + 80% Redis hit = 240%." Hit ratios generally **have different denominators**. In a conditional chain assuming one lookup per request, you can model:

\[
R_{\mathrm{DB}} \approx
R_{\mathrm{user}}
(1-H_{\mathrm{browser}})
(1-H_{\mathrm{CDN}})
(1-H_{\mathrm{originCache}})
\]

Here `H_browser` is the hit ratio across user resource requests, `H_CDN` is the hit ratio among requests actually **reaching the CDN**, and `H_originCache` is the source-data cache hit ratio on requests reaching origin. This approximation holds only when each request maps to one potential source load; it omits refreshes, retries, conditional revalidation, request coalescing, and uncacheable routes. When multi-key operations or background refreshes exist, track **actual DB attempts** instead of applying the formula mechanically.

### 18.5. Real Freshness Must Be Measured from Source Events

If the DB commits at `t_c` and a user still receives the old revision at `t_s`, the observed lag is:

\[
\text{Observed stale propagation lag} = t_s - t_c
\]

Measure this with synthetic probes reading revisions across multiple PoPs/browser contexts post-commit. For responses without exposed revisions, use safe correlation without leaking sensitive data. **Cache Age=0 does not prove stale lag=0**.

### 18.6. Optimizing Hit Ratio Can Hurt Correctness

Common changes:

| Change | Potential benefit | Risk |
| --- | --- | --- |
| Increase browser `max-age` | Less network traffic, faster page loads | CDN purges do not force browser re-fetch before expiry |
| Increase CDN `s-maxage` | Lower origin bandwidth/QPS | Larger stale response window without purge |
| Drop query params from cache key | Higher hit ratio | Mixes currency/locale/preview variants |
| Enable stale-if-error | Better availability on origin errors | May serve responses past business age limits |
| Frequent purge-all | Attempts to cut staleness | Simultaneous edge misses, origin stampede |
| Cache private responses under public key | Artificially high hit ratio | Severe user data leak |

**Never optimize solely by hit rate.** The real goals are low latency, true origin/source offload, stable memory/network budgets, and verified correctness/freshness.

## 19. Lab: Designing HTTP Caching for an E-Commerce Website

### 19.1. Context

System setup:

- SPA website with an HTML entry page, plus JavaScript/CSS/image assets using content hashes.
- 8 Spring Boot pods serving `/public/products/{id}`, `/public/search`, `/api/me`, and `/api/checkout`.
- PostgreSQL as the source of truth; origin uses Caffeine L1 + Redis L2.
- Multi-PoP CDN (optionally with an origin shield); user browsers store HTTP responses.
- 50,000 products, with 1,000 hot products accounting for 70% of traffic.
- Product descriptions allow up to 60s staleness from source read per contract, display price allows 10s; **checkout price/inventory/permissions** must never rely solely on cache.
- Whenever a writer updates a product, the DB increments `sourceRevision` and writes an outbox event in the same transaction; an event consumer invalidates origin caches/CDN.

You are designing HTTP caching. Explain the policy at **each tier** and prove end-to-end freshness—do not just state a `max-age` number.

### Task A — Classify Response Types

For each resource, fill in:

| Resource | Browser cache | Shared proxy/CDN | Key/validator/invalidation |
| --- | --- | --- | --- |
| `/assets/app.hash.js` | Long + immutable | Long + immutable | Content-hashed URL; new file gets new URL |
| `/` HTML entry | Revalidate with `no-cache` | Revalidate/short TTL if appropriate | Deploy-based ETag; points to new asset hashes |
| `/public/products/P123?locale=vi` | Small TTL per contract | Shared TTL per stale budget | ETag/revision+variant, purge by product |
| `/public/search?q=ssd&page=1` | Small TTL/validator | Only when query key is canonical and content public | Search revision/dependency invalidation |
| `/api/me`, `/api/checkout` | `private, no-store` per sensitivity | Bypass shared-store | Authentication and source validation |

Because display price only allows 10 seconds of staleness, do **not** default to `s-maxage=60` just because the public product example table earlier used that number. If an endpoint mixes description and price, the freshness budget must obey the **strictest field**, or the representations/endpoints must be split properly.

### Task B — Write Headers and Explain 304

Pick a public product:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=5, s-maxage=10
ETag: W/"product-P123-rev22-loc-vi"
Vary: Accept-Language
~~~

Assume the variant is actually selected by `Accept-Language`; if locale is in the URL and the response does not depend on the header, adjust `Vary` accurately rather than copying blindly. Answer:

1. How long can the browser consider it fresh relative to the appropriate response age?
2. How long can the CDN consider it fresh if `s-maxage` is honored?
3. When stale, how does the browser or CDN send `If-None-Match`?
4. If upstream returns `304`, which body is used?
5. If the DB has committed revision 23 yet origin Redis still returns v22, what does ETag v22 help with and **fail** to help with?
6. If a user has segment-specific pricing, why can `public` on a shared URL be wrong?

### Task C — Experiment with Browser and curl

In a test environment (do not touch production):

~~~text
T1: GET hashed asset twice in browser.
    Check whether the second load is a browser fresh hit.

T2: GET public product through CDN; record Cache-Control, ETag, Age.
    Send If-None-Match; check 304 or 200 per revision.

T3: Send Accept-Language=vi and en on a header-dependent endpoint.
    Verify two language variants are never mixed.

T4: Use two test accounts calling /api/me.
    Verify CDN never serves A's data to B.

T5: Add analytics tracking query params.
    Verify canonicalization does not drop currency/locale.

T6: Reload browser with Disable cache OFF vs. ON.
    Compare browser hits against CDN cache status.
~~~

Running `curl` through a CDN only proves what happens along the CDN/proxy path; it **does not prove browser memory/disk caching**. You need a real browser and corresponding request/response indicators.

### Task D — Test Updates and Purges

~~~text
1. CDN PoP A and PoP B both cached product v22.
2. Browser X holds a fresh v22 copy with max-age=5.
3. Writer commits DB v23 + outbox event.
4. Consumer invalidates Redis/Caffeine and purges CDN URL/tag.
5. Check purge accepted vs. propagation across PoPs.
6. Verify Browser X may still display v22 before max-age expires.
7. Confirm Browser X, PoP A, and PoP B all eventually see v23
   within the chosen freshness budget.
~~~

Also test:

- 10-second relay delay, retries, and duplicate events.
- CDN purge API temporarily returning errors, then recovering.
- One PoP updating before another PoP.
- Browser offline or not issuing a new request.
- Caffeine L1 still holding v22 even though Redis L2 deleted v22.
- Redis failover causing origin to return snapshot v22 after DB v23.

Results must record **source commit time, revision in response, HTTP Age, CDN purge status, and observed stale lag**, not merely "purge endpoint returned 200."

### Task E — Origin Outage and Stale Policy

Design a policy for a catalog page **permitted to serve briefly stale** when the origin fails. Then inject:

~~~text
CDN holds public response v23 that just became stale.
Origin times out / returns 503.
CDN has a supported and configured stale-if-error budget.
~~~

Measure client response body, status, Age, and true staleness duration. Past the allowance, the CDN must follow the error contract. Repeat the test on `/api/checkout`: never copy a stale catalog policy onto a transaction requiring authoritative consistency.

### Task F — Measure Baseline and Results

| Measurement | Before HTTP caching | After browser/proxy/CDN caching |
| --- | --- | --- |
| Browser transfer bytes/resource timing | Baseline | Did bytes and RTT drop? |
| CDN edge requests/HITs | Baseline | Hits by PoP/key variants |
| Origin requests/s | Baseline | True origin offload |
| Redis GET/s | Baseline | Origin can still use data caching |
| Database queries/s | Baseline | No spikes after purge/expiry |
| End-to-end API/page p75/p95/p99 | Baseline | Is it faster for users? |
| Served sourceRevision/stale age | Baseline | Never breaches contract |
| 304 rate/bandwidth | Baseline | How many body bytes saved? |
| Purge propagation duration | N/A / prior | How fast do PoPs receive new revisions? |
| Private response cache safety | Two-account test | Zero cross-user data leaks |

Pick explicit workload assumptions (request rate, browser hit ratio, CDN hit rate on remaining requests, query variants, writes/s, bytes per response). Compute predicted origin offload and **compare against measurements**. Do not add hit ratios across tiers.

### Task G — Write an HTTP Caching ADR

A short Architectural Decision Record:

~~~text
Context:
  Content types, public/private, source of truth, latency,
  read/write distribution, freshness/SLO, PoPs.

Decision:
  Browser max-age, shared s-maxage, validators,
  Vary/cache key, private bypass, CDN purge policy.

Consistency:
  Business sourceRevision/sourceReadAt, outbox events,
  purge propagation, stale fallback, browser residual window.

Risks:
  Cross-user cache leak, poisoning/deception, stale prices,
  multi-PoP lag, cold miss storm, and provider overrides.

Validation:
  Two-account tests, conditional GET/304, Age,
  browser vs. CDN hit measurements, fault injection.

Rollback:
  Disable risky edge rule, shorten shared TTL,
  purge targeted cache, restore safe private/no-store policy.
~~~

**Expected outcome:** not just a table of "which URL caches for 60 seconds," but a policy **verifiable through HTTP requests, source revisions, and user-facing metrics**.

## 20. Runbook: When Users See Stale Data or CDN Misses

### 20.1. Distinguish "Stale Browser" from "Stale CDN"

Investigation sequence:

~~~text
1. Reproduce with browser cache ON; record response revision/headers.
2. Run curl GET for the same URL via CDN, bypassing browser cache.
3. Inspect Cache-Control, Age, ETag, and provider cache status.
4. If curl sees v23 while browser sees v22:
      check browser max-age, service worker, local app state.
5. If curl via CDN sees v22 while direct origin sees v23:
      check CDN TTL, PoP, purge propagation, key variants.
6. If direct origin still sees v22:
      check Redis/Caffeine/source revision, transactions/outbox.
~~~

**Note:** "direct origin" refers only to an **authorized testing path**. Never bypass CDN/security layers haphazardly in production; use permitted internal synthetic endpoints, test environments, or observability.

### 20.2. Low Hit Ratio Despite Very Long `max-age`?

Possible causes:

- Query params contain nonces/timestamps → every URL is a new key.
- `Vary` on a high-cardinality header, cookie, or token.
- CDN rule bypasses caching when Cookie/Authorization is present.
- Each PoP has independent traffic; hot set is insufficient to stay warm everywhere.
- Keys evicted by capacity/disk pressure before TTL.
- Origin response contains `private/no-store/no-cache` or an ineligible status.
- Cache key varies due to redirects, hosts, schemes, or path normalization.
- Reload/debug tools send `no-cache` or bypass directives.
- `Set-Cookie` / response cookies cause CDN rules to skip caching.

Do not "fix" this by forcing `public` on every response or dropping `Vary`; diagnose the **true key and security conditions**.

### 20.3. CDN Hits Yet Source QPS Remains High?

Sounds contradictory, yet can happen when:

- `CDN HIT` applies only to static resources; public APIs still miss.
- Background edge refreshes/revalidations still call origin/Redis.
- Certain variants/query URLs continue missing heavily.
- Non-HTTP-path source loaders remain active (prefetch, batch jobs).
- Internal services bypass the CDN and call the origin directly.
- Origin cache keys are over-fragmented; Redis/Caffeine fail to coalesce loads.
- Cache stampede when many keys expire close together.

Correlate **origin fetches per route**, Spring API traffic, Redis GETs, and DB queries rather than relying on an aggregate hit ratio on a CDN dashboard.

### 20.4. A PoP Still Returns Stale Data After Purge

Check:

1. Which **physical URL key** did the purge target; are there query/case/encoding variants?
2. Is there a separate regional cache/origin shield that was not purged?
3. Did the provider return **accepted** or **completed**; what is the real propagation delay?
4. Is the origin still holding a stale snapshot and **refilling the CDN with old data** post-purge?
5. Did a loader/read-revalidate race reinsert old data into edge or origin L2?
6. Is a `stale-if-error` response being served legitimately within allowance, or is an edge rule exceeding the contract?
7. Is the browser serving locally **without sending any request to the PoP**?

Never start with purge-all. Target specific URLs/tags and monitor affected regions to avoid triggering an origin miss storm.

### 20.5. Wrong User's Response Returned

This is a **security incident**, not a cache tuning issue. As soon as a shared cache is confirmed serving one user's body to another:

- Block/bypass caching on the affected route per incident response procedure.
- Restore origin `private/no-store`, and inspect CDN override/key policies.
- Purge affected cached objects as provider capabilities allow.
- Review tokens/sessions, scope of exposed data, and handle the incident per policy.
- Add regression tests covering two accounts and header/query variations.

Do not re-enable hit-rate optimizations in production until proper identity/authorization isolation is proven.

### 20.6. Origin Times Out and Cache Serves Stale Too Long

Inspect `stale-if-error`, `stale-while-revalidate`, `must-revalidate`, CDN stale rules, `Age`, retry attempts, and error response handling. **HTTP response age differs from DB data age**; if the source cache was already stale before building the HTTP response, measure `revision`/`sourceReadAt`. For data that must not be served stale, failing safely is preferable to displaying old data.

## 21. Operational Checklist and Self-Check Questions

### 21.1. Pre-Release Checklist for HTTP Caching Policies

| Item | What to verify |
| --- | --- |
| Resource classification | Which URLs are public/static vs. personalized or sensitive? |
| Browser policy | Do `max-age`/`no-cache`/`no-store` match freshness and privacy needs? |
| Shared policy | Are `public`/`private`/`s-maxage` used safely at proxy/CDN? |
| Status/method | Do GET/HEAD, 301/404/5xx, and request directives have explicit policies? |
| Validators | Do `ETag`/`Last-Modified` truly change when the selected representation changes? |
| Conditional GET | Do `If-None-Match`/`304` work with proper response body/metadata? |
| Freshness | Are `Age`, `Date`, and `Expires` understood properly without resetting source age? |
| Cache key | Are host/path/query/method and tenant/locale/currency/variants kept distinct? |
| Vary | Are request headers affecting representation declared/matched properly? |
| CDN overrides | Is any gateway/proxy rewriting `Cache-Control` or stripping `Vary`? |
| Static URL versioning | Do hashed asset URLs change when bytes change; does HTML point to the new URLs? |
| Personalization | Are Cookie/Authorization/Set-Cookie, CORS, and cross-user tests safe? |
| Origin consistency | Are Caffeine/Redis, `sourceRevision`/`freshUntil`, and transactions/outbox sound? |
| Invalidation | Are cache tags/URL variants, purge retries/status, and PoP propagation observed? |
| Browser residual state | Remember CDN purge does not clear browsers; is Service Worker Cache API accounted for? |
| Stale fallback | Are SWR/SIE used only when business budgets permit and providers support them? |
| Capacity | Browser quotas, proxy disk/memory, CDN PoP cache eviction, and origin budgets? |
| Stampede | Do cold misses, purge-all, and origin outages have request coalescing/bulkheads/rate limits? |
| Observability | Are browser/CDN/origin/Redis/DB metrics separated; p95/p99, bytes, stale age? |
| Security incident | Is there a process to bypass/purge/test immediately on detecting cross-user leaks? |

### 21.2. False Claims to Avoid

1. **"Cache-Control: no-cache means do not store."** False; it may be stored but must revalidate before reuse.
2. **"Cache-Control: private encrypts the data."** False; it only restricts shared caching, not encryption.
3. **"Cache-Control: public proves the body contains no PII."** False; the application must prove the response is safe to share.
4. **"max-age resets from zero when the CDN passes a response to the browser."** False; current age and HTTP caching rules apply.
5. **"s-maxage controls the browser just like max-age."** False; it targets shared caches.
6. **"ETag alone guarantees DB data is always fresh."** False; validators are only useful if origin representations/metadata are accurate.
7. **"304 is a response carrying the full JSON body."** False; `304` sends no representation body—caches use the stored body.
8. **"Vary is unnecessary if the URL is the same."** False whenever responses change based on headers.
9. **"CDN purge automatically clears the browser HTTP cache."** False; fresh browser hits may send no requests.
10. **"CDN caches work just like origin Redis caches."** False; they differ in keys, scope, TTL, eviction, and failure modes.
11. **"Every CDN automatically bypasses whenever Cookie is present."** Never assume; depends on provider rules/overrides.
12. **"Signed URLs allow skipping authorization on CDN hits."** False; proper authorization gating must hold for every request.
13. **"Content-hashed URLs can still have their bytes overwritten freely."** False; that violates the immutable URL contract.
14. **"Stale-if-error always allows serving old data indefinitely."** False; bounded by windows, conditions, and provider support.
15. **"A 99% hit ratio means there are no data leaks or staleness."** False; security and source freshness must be measured independently.
16. **"@Cacheable in Spring sets the same TTL for browsers and CDN."** False; Spring data cache and HTTP cache are separate layers.

### 21.3. Self-Check Questions

1. What network segment does a browser fresh hit save compared to a CDN edge hit?
2. How does a shared forward proxy differ from a reverse proxy/CDN in request flow and ownership?
3. Why are `private` and `public` decisions about **sharing scope**, not encryption state?
4. How do `no-cache` and `no-store` differ regarding storing bodies and revalidation?
5. Given `public, max-age=20, s-maxage=60`, which freshness lifetimes may browsers vs. shared caches select?
6. If a shared cache receives a response with `Age: 45` and `s-maxage=60`, roughly how much freshness remains?
7. Why does HTTP `Age=0` not prove the product revision is the latest?
8. How does a strong ETag differ from a weak ETag, and why must `If-Match` not rely on a weak ETag?
9. When does `304 Not Modified` occur, and where does the browser/cache get its body from?
10. When is `Vary: Accept-Language` required, and why doesn't `Vary: *` make caching stronger?
11. Under what scenario can a CDN custom key dropping query params cause cache poisoning?
12. Why should an HTML entry have a different policy from a hashed JS bundle?
13. Why can a CDN purge succeed while a browser still displays a stale snapshot?
14. How does cache-tag purge differ from URL purge in dependencies and risks?
15. Why is `Set-Cookie` not a guarantee that a response will not be shared-cached?
16. Which cost tier does an origin Redis/Caffeine hit reduce, versus a CDN hit?
17. Is `stale-while-revalidate` a cron job that refreshes URLs automatically when nobody visits?
18. Why should authorization/checkout endpoints not adopt the catalog's `stale-if-error` policy?
19. How do you test a CDN across multiple PoPs to observe purge propagation rather than inferring from one node?
20. If edge hit ratio rises while `sourceRevision` is stale and DB QPS spikes after purges, is the policy successful?

### 21.4. Conclusion

**Browser caching** reduces network requests; **shared proxies** reuse responses across clients under strict security boundaries; **CDN edges** distribute copies across many PoPs to reduce RTT and origin load. HTTP headers such as `Cache-Control`, `Age`, `ETag`, `Last-Modified`, and `Vary` govern freshness, validation, and representation matching, yet **do not automatically handle** DB commits, private data isolation, multi-tier invalidation, or stale origins.

When implementing in **DATA_CACHING**, classify public vs. private data first, use immutable content-hashed URLs for static assets, choose browser `max-age` and CDN `s-maxage` from budgets, emit accurate validators, verify cache keys/`Vary`, design URL/tag purges alongside domain events/outbox, and shield the origin from stampedes. Most importantly, measure **browser hits, CDN/proxy hits, origin requests, Redis/Caffeine hits, DB QPS, p95/p99, and source revision/stale age** separately. A design succeeds only when it **reduces latency and source load while keeping correctness, freshness, and capacity under control**.
