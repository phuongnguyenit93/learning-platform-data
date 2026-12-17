# Distinguishing HTTP Caches, Application Caches, and Client-Specific Support

## 1. The same request can involve three completely different kinds of "cache"

A Java application calls `GET https://catalog.partner.example.invalid/v1/products/p-42` whenever a user opens a product page. The partner returns JSON and:

```http
HTTP/1.1 200 OK
Date: Fri, 11 Dec 2026 03:00:00 GMT
Cache-Control: public, max-age=60
ETag: "product-p42-v8"
Content-Type: application/json

{"id":"p-42","price":129000}
```

A developer sees `max-age=60` and expects subsequent `RestClient.get()` or `HttpClient.send()` calls to skip the network. In reality, **every request may still hit upstream**, because:

- `Cache-Control` only declares an **HTTP caching policy** that a compliant cache may execute; the header does not create a cache by itself.
- JDK `java.net.http.HttpClient` **has no built-in HTTP response cache** for requests by default.
- Spring `RestClient` and `WebClient` are request-sending/response-receiving APIs, **not automatically providing a full HTTP cache** merely because responses contain `Cache-Control`.
- An intermediary gateway/CDN may cache HTTP responses while the JVM itself stores nothing.
- The application may use `@Cacheable` or Caffeine/Redis to cache `ProductDto`s, yet then it caches by **business key** and **app-defined TTL**, not automatically honoring `Vary`, `ETag`, `Age`, or `Cache-Control`.

An even harder bug: a service caches order data keyed by `orderId` while omitting `tenantId` and permissions. User B can receive a DTO belonging to tenant A, even though the HTTP server returned `Cache-Control: private, no-store`. Why: an **independently written application cache** can bypass HTTP cache directives altogether.

This lesson belongs to the **Cookies and Caching** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module goal is designing reliable HTTP clients for service integration: URIs, headers, methods, responses, authentication, timeouts, retries, pooling, observability, and testing abnormal network scenarios. This lesson focuses strictly on **distinguishing HTTP caches, application caches, and each client's capabilities**.

### Learning outcomes

After this lesson, you will be able to:

1. Distinguish browser/private HTTP caches, shared proxy/CDN caches, application caches, memoization, and connection pools.
2. Read `Cache-Control`, `Expires`, `Date`, `Age`, `ETag`, `Last-Modified`, `Vary`, and `304 Not Modified` per RFC 9111.
3. Explain `fresh`, `stale`, `revalidation`, negative caching, invalidation, and cache keys.
4. Distinguish **cookie expiry** from **HTTP response freshness** and **application cache TTL**.
5. Know the exact default/configurable capabilities of JDK HttpClient, Apache HttpClient 5's caching module, Spring RestClient, Spring WebClient, Reactor `Mono.cache`, and OkHttp.
6. Design application caches with Spring `@Cacheable`/Caffeine/Redis using keys honoring tenant, scope, locale, and version.
7. Prevent data leaks across `Authorization`, `Cookie`, `Set-Cookie`, `Vary`, and shared caches.
8. Test hits/misses/revalidations using HTTP stubs, counting actual requests, and verifying per-identity data correctness.
9. Decide when **not to cache**: personal data, credentials, ultra-sensitive state, or side-effecting operations.

**Example scope:** Java 17; Spring Framework 6.1–6.2, Spring Boot 3.x; Apache HttpClient 5.x with dedicated cache module; OkHttp 4.x/5.x; Project Reactor 3.x; Caffeine/Redis where chosen. APIs and semantics depend on exact versions. `example.invalid` hostnames are illustrative only, not live endpoints.

## 2. Four layers of "caching" in an HTTP path

```mermaid
flowchart LR
    A["Business operation"] --> B["Application cache: DTO / business key"]
    B -->|"Miss"| C["JVM HTTP client cache (if configured)"]
    C -->|"Miss"| D["Shared proxy / CDN cache (if present)"]
    D -->|"Miss"| E["Origin API"]
    C -. "Not equivalent" .-> F["Connection pool / DNS / TLS session"]
    A -. "Different state" .-> G["Cookie jar / session"]
```

### 2.1. HTTP response cache

Stores **HTTP response representations and metadata** per HTTP semantics:

- Target URI, eligible request method, `Vary`.
- HTTP status, headers, body bytes.
- Freshness lifetime and current age.
- Validators for revalidation: `ETag` and/or `Last-Modified`.
- Invalidation on unsafe methods under standard conditions.
- Security directives like `private`, `no-store`, and Authorization sharing restrictions.

For example, repeated `GET /products/p-42` calls are served from disk cache for 60 seconds. Once stale, the HTTP cache sends `If-None-Match`, receives 304, and reuses the old body.

### 2.2. Application cache

Stores **business results/DTOs/derived values** under application-defined keys, TTLs, and invalidation:

```text
cache key: (partner, tenantId, productId, locale, priceListVersion)
cache val: ProductDto(id, price, displayName, ...)
TTL: 30 seconds
Invalidate: after product update, permission change, or event
```

Application caches are unaware of request `Vary`, response `ETag`, or `no-store` unless code explicitly integrates those rules into policy. In exchange, they can cache results aggregated across **multiple API calls**, deserialized objects, or expensive computations.

### 2.3. Shared HTTP cache

CDNs/reverse proxies/forward proxies store responses serving **multiple user agents**. Caching here must respect `private` and special restrictions around `Authorization`. Because the cache is **shared**, faulty cache keys or cacheability policies risk serving user A's content to B.

### 2.4. Cookie jars, connection pools, and request coalescing are not response caches

| Component | What does it store? | Does it avoid making an HTTP request upstream? |
|---|---|---|
| Cookie jar | Session cookies and Domain/Path/Secure/expiry | No; only attaches credentials to requests |
| Connection pool | TCP/TLS connections for reuse | Avoids new handshakes; **does not skip HTTP requests** |
| DNS cache | Hostname -> IP with TTL | Cuts lookups; **does not cache JSON responses** |
| HTTP response cache | Status, representation, validators, freshness | Yes when hit/fresh/permitted |
| Application cache | DTO/aggregated results per business key | Yes when hit |
| Reactor `Mono.cache` | Signals of **one Mono instance** | Can replay one result, yet is not an HTTP RFC cache |
| Request coalescing/single-flight | Concurrent misses for the same key share **one** in-flight load | Reduces concurrency; does not necessarily retain cache afterward |

**Never use a Caffeine cache hit as proof RFC 9111 is enforced**, or pool reuse as proof an HTTP response came from cache.

## 3. HTTP caches per RFC 9111: store, fresh, stale, and revalidate

An HTTP cache makes two distinct sets of decisions:

1. **Storable?** Is the response permitted to be saved?
2. **Reusable?** When a new request arrives, is the cache permitted to serve the stored response?

```mermaid
flowchart TD
    A["GET request arrives at HTTP cache"] --> B{"Entry exists with matching URI/method/Vary?"}
    B -->|"No"| C["Send request to origin"]
    C --> D{"Response permitted to store?"}
    D -->|"Yes"| E["Store status/headers/body/validators"]
    D -->|"No"| F["Return response only, do not store"]
    B -->|"Yes"| G{"Entry fresh per Age / max-age / Expires?"}
    G -->|"Yes"| H["Return cached response"]
    G -->|"No"| I{"Serving stale permitted by policy?"}
    I -->|"Yes"| J["Return stale within allowance"]
    I -->|"No"| K{"Validator present?"}
    K -->|"Yes"| L["Send If-None-Match / If-Modified-Since"]
    L --> M{"304 Not Modified?"}
    M -->|"Yes"| N["Update metadata, reuse stored body"]
    M -->|"No"| C
    K -->|"No"| C
```

High-level overview only; the RFC specifies detailed rules for statuses, request directives, Age, authorization, invalidation, conditional requests, and exceptions. Implementations must also guard against cache corruption/partial writes and business trust boundaries.

### 3.1. Cacheable does not mean the body is guaranteed to be stored

`Cache-Control: public, max-age=60` allows an HTTP cache to store the response, **yet does not force every client to have a cache**. Clients may have caching disabled, full cache capacity, responses exceeding max object sizes, or request conditions preventing storage.

### 3.2. Fresh does not mean "data matches origin right now"

A fresh cached response means **HTTP caching policy allows reusing it** without contacting origin—not that origin never changed. Prices may have changed, while `max-age=60` lets clients serve the older copy for that 60-second window. Pick TTLs based on acceptable staleness and correctness requirements.

### 3.3. Stale does not mean "must discard"

If a stale entry carries an `ETag`, the cache can revalidate: the server returns 304 to skip re-downloading the body. Extensions like `stale-while-revalidate` allow bounded stale serving, whereas `no-cache` or `must-revalidate` impose stricter rules. Never serve stale indefinitely during network outages unless permitted by server directives and explicit out-of-band contracts.

## 4. Cache-Control in responses: reading every directive accurately

| Response directive | HTTP meaning | Common misconception |
|---|---|---|
| `public` | Response marked storable in shared caches when other conditions hold | Assuming every proxy definitely caches it |
| `private` | Shared caches must not store response per directive semantics (including field-name variants); private caches may | Thinking it means "do not cache anywhere" |
| `no-store` | Caches must not store the matching response/request per spec | Thinking `no-cache` alone protects secrets |
| `no-cache` | May store, yet **must not reuse without successful revalidation** | Thinking it means do not store |
| `max-age=60` | Response has a 60-second freshness lifetime by HTTP age | Thinking it restarts on every cache read |
| `s-maxage=30` | Freshness lifetime for **shared caches**; beats max-age/Expires on shared caches | Thinking it applies to all private caches too |
| `must-revalidate` | Once stale, must not serve without successful revalidation | Thinking it forces revalidation even while fresh |
| `proxy-revalidate` | Like `must-revalidate`, scoped to **shared caches** | Thinking every client must enforce it |
| `immutable` | Useful extension for content-hashed/versioned URLs | Thinking files never need URL version changes |
| `stale-while-revalidate=30` | Extension (RFC 5861): serve stale within window while revalidating | Thinking no re-fetch happens |
| `stale-if-error=60` | Extension (RFC 5861): serve bounded stale on errors | Thinking it overrides `no-store` |
| `must-understand` | Requires cache to understand status semantics per RFC 9111 | Thinking it equals `no-store` |

**Never mix response directive meanings with request directives.** Clients send `Cache-Control: no-cache` in **requests** demanding validation/no unverified cached reuse; servers send `Cache-Control: no-cache` in **responses** mandating revalidation before reuse.

### 4.1. Reasonable policies for three resource types

```http
# Public catalog image versioned by hash
Cache-Control: public, max-age=31536000, immutable

# Public catalog JSON that can change
Cache-Control: public, max-age=30, must-revalidate
ETag: "catalog-v24"

# User-specific order detail/session/credential
Cache-Control: private, no-store
```

These are **suggested data policies**, not universal TTLs for every API. `no-store` does not erase copies already saved externally; secrets still require authorization, TLS, redaction, and storage controls.

### 4.2. Response no-store does not automatically govern custom @Cacheable

If an upstream returns `Cache-Control: no-store` while a service annotates `@Cacheable` and saves the DTO, custom application caches **do not automatically obey HTTP headers** once the DTO is deserialized. Persisting it can violate upstream security/contract obligations. For sensitive data, application policies must **honor data-handling mandates** even without an HTTP RFC cache.

## 5. Request Cache-Control and caller directives

Caches can be steered by **request** directives from callers:

| Request directive | Intent |
|---|---|
| `Cache-Control: no-cache` | Do not use a stored response without validation |
| `Cache-Control: no-store` | Caches must not store the request/response as requested |
| `Cache-Control: max-age=0` | Accept entries aged at most 0s, typically triggering revalidation |
| `Cache-Control: max-stale=60` | May accept responses stale up to 60s if server policy permits |
| `Cache-Control: min-fresh=30` | Require at least 30s of remaining freshness |
| `Cache-Control: only-if-cached` | Do not contact origin; if unsatisfied, typically returns 504 |
| `Pragma: no-cache` | HTTP/1.0 request compatibility; never replaces modern Cache-Control |

Calling `client.get().header("Cache-Control", "no-cache")` **does not turn the client into a cache**. This header has effect only when a cache exists on the client/gateway and/or origin handles matching semantics.

### 5.1. Force network does not mean "bypass all network caches"

Some libraries expose convenience APIs like `FORCE_NETWORK`/`FORCE_CACHE`, yet behavior depends on the library's HTTP cache. Origin may still sit behind a CDN/proxy with separate rules. For strong consistency, define clear API/ETag contracts rather than appending `?t=timestamp` cache-busters; cache-busting queries explode cardinality and mask key/policy bugs.

## 6. Freshness: Date, Age, max-age, and Expires

Caches distinguish **elapsed time since the original response** from **when this cache stored the entry**. RFC 9111 computes `current_age` using `Date`, `Age`, request/response transit times, and resident storage duration.

Simple mental model:

\[
\operatorname{FreshRemaining} \approx
\operatorname{FreshnessLifetime} - \operatorname{CurrentAge}.
\]

If origin returns `Cache-Control: max-age=120`, a CDN holds it 90 seconds and serves `Age: 90`, then a downstream private cache/client **does not get 120 fresh seconds**. Remaining freshness is roughly 30 seconds, ignoring transit/clock adjustments. Real implementations run the RFC 9111 algorithm, not merely `now - receivedAt`.

### 6.1. Precedence for choosing freshness lifetime

For standard responses:

1. Shared cache with valid `s-maxage` -> use `s-maxage`.
2. Valid `max-age` -> use `max-age`.
3. Valid `Expires` -> evaluate `Expires - Date` per rules.
4. Without explicit freshness, some responses allow heuristic caching per RFC — depending on status and metadata like `Last-Modified`.
5. Without permitting information, never invent "all GET 200s cache for 5 minutes."

### 6.2. HTTP response Expires differs from Cookie Expires

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Expires: Fri, 11 Dec 2026 03:10:00 GMT
Set-Cookie: LANG=vi; Path=/; Max-Age=2592000
```

- `Cache-Control: max-age=60` governs **HTTP response freshness** (taking precedence over response `Expires`).
- `Set-Cookie: ... Max-Age=2592000` governs **cookie lifetime**, not cache lifetime.
- Top-level `Expires` is an HTTP cache date; `Expires` **inside Set-Cookie** is a cookie expiry attribute.
- `Set-Cookie` **does not automatically make responses uncacheable** under RFC 9111.

### 6.3. Clock skew and Age

When system clocks on origin/CDN/clients drift, RFC cache implementations apply `Date`/`Age` adjustments; fixed custom `@Cacheable` TTLs do not. Time-sensitive data needs testing with fake clocks and proxy `Age` headers, not just `Thread.sleep(60000)`.

## 7. ETag and If-None-Match: revalidating without re-downloading bodies

Server emits a validator:

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=20
ETag: "product-p42-v8"
Content-Type: application/json

{"id":"p-42","price":129000}
```

When stale, an HTTP cache/client can send:

```http
GET /v1/products/p-42 HTTP/1.1
If-None-Match: "product-p42-v8"
Accept: application/json
```

If the representation still matches, the server returns:

```http
HTTP/1.1 304 Not Modified
ETag: "product-p42-v8"
Cache-Control: private, max-age=20
Date: Fri, 11 Dec 2026 03:02:00 GMT
```

**304 carries no representation body.** An HTTP cache holding a matching stored representation updates metadata and **returns the cached body** to callers per rules. However, if you **manually send conditional requests via RestClient/JDK** without a response cache, the app gets status `304` **with an empty body** and must retrieve the stored DTO/bytes from an app cache itself. Never call `.body(ProductDto.class)` on 304 assuming the DTO recovered itself.

```mermaid
sequenceDiagram
    participant S as Business service
    participant C as HTTP cache
    participant O as Origin
    S->>C: GET /products/p-42
    C->>O: GET /products/p-42
    O-->>C: 200 + ETag v8 + body + max-age 20
    C-->>S: 200 + body v8
    Note over C: 20s freshness elapses
    S->>C: GET /products/p-42
    C->>O: GET + If-None-Match v8
    O-->>C: 304 Not Modified + metadata
    Note over C: Reuse stored body, update metadata
    C-->>S: 200 + cached body v8
```

### 7.1. Strong and weak ETags

- `ETag: "v8"`: strong validator, useful for byte-for-byte representation comparisons/Range handling.
- `ETag: W/"v8"`: weak validator, indicating representations are semantically equivalent per server.
- `If-None-Match` uses weak comparison for cache validation under HTTP semantics.
- `If-Match` uses strong comparison for optimistic concurrency on write operations.

**Never** confuse `If-None-Match` for conditional GETs with `If-Match` for optimistic locking on PUT/PATCH. Cache revalidation does not prove a write operation is idempotent.

### 7.2. ETag must match the returned representation

If responses vary by `Accept-Language`/`Accept-Encoding`, ETag/`Vary` must align so wrong languages/compressions aren't returned. If an API emits the same ETag for differing DTO shapes without Vary or endpoint versioning, client caches can reuse the wrong representation.

## 8. Last-Modified and If-Modified-Since

Not every origin emits ETags. Responses may include:

```http
HTTP/1.1 200 OK
Last-Modified: Tue, 08 Dec 2026 10:00:00 GMT
Cache-Control: private, max-age=30
```

When stale, the client sends:

```http
GET /v1/products/p-42 HTTP/1.1
If-Modified-Since: Tue, 08 Dec 2026 10:00:00 GMT
```

The server may return 304 if unchanged since that timestamp. `Last-Modified` has second-level precision and **cannot reliably distinguish two updates in the same second**; ETag is generally better when backends track explicit revisions. When both ETag and Last-Modified exist, HTTP caches prioritize `If-None-Match` per standard semantics.

### 8.1. Do not treat 304 as a global data guarantee

Both server and cache must use accurate validators for **each representation/variant**. If the origin fails to update ETag after edits or a proxy mis-keys `Vary`, 304 can keep stale data alive longer than expected. Test update -> new ETag/200 as well as valid 304s.

## 9. Vary: cache keys are more than the URI

A server may emit:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
Content-Encoding: gzip
```

HTTP caches must differentiate representations by the **request headers listed in `Vary`**. A `GET /catalog` with `Accept-Language: vi` must not mistakenly receive the English representation cached for `Accept-Language: en` when `Vary` mandates separation.

| Vary | Variant dimension | Common pitfall |
|---|---|---|
| `Accept-Encoding` | `gzip`/`br`/`identity` | Serving wrong compressed body |
| `Accept-Language` | `vi`/`en`/... | Serving wrong locale |
| `Accept` | `application/json`, vendor media | Wrong content negotiation |
| `Origin` | CORS-related response variants | Reusing wrong `Allow-Origin` |
| `Cookie` | Cookie-dependent representations | Risky/high-cardinality key; needs isolation and `no-store` when private |
| `Authorization` | Auth-dependent variants | Does not replace shared-cache authorization rules |
| `Vary: *` | Cannot match any new request for reuse | Never treat as wildcard "match all" |

### 9.1. Vary alone does not fix multi-tenant cache leaks

Even if a server emits `Vary: Authorization`, shared-cache rules and sensitive-data storage rules still require verification. If application code writes `@Cacheable(key="#productId")`, that annotation **knows nothing about Vary** and can still leak locale/user-specific product variants.

### 9.2. URI normalization and query parameter ordering

HTTP cache keys generally combine target URI, method, and `Vary` per HTTP semantics. Hand-written application caches must explicitly define:

- Host/scheme/port/base path versions; never path-only when serving multiple partners.
- Query parameters affecting representations, e.g., `currency`, `locale`, `includeDeleted`.
- Whether query parameter order matters upstream; **never auto-sort if the API is order-sensitive**.
- Identity/tenant/entitlements for private representations.
- API version, feature flags, or schema versions affecting DTO shapes.

"Same `productId`" is insufficient to prove identical data.

## 10. How do HTTP caches protect Authorization and Cookies?

HTTP caching enforces special restrictions on shared caches when requests contain `Authorization`. Under RFC 9111 §3.5, shared caches **must not reuse a cached response to a request carrying `Authorization`** for later requests unless a response directive explicitly allows shared caching (e.g., `public`, `s-maxage`, or `must-revalidate` under RFC conditions).

That is an **HTTP shared-cache guardrail**; it does not apply automatically to your Caffeine `Cache<String,OrderDto>`.

### 10.1. Cookies and Set-Cookie differ from Authorization in HTTP cache rules

- Request `Cookie` **is not equivalent** to `Authorization` under RFC shared-cache exception rules.
- Response `Set-Cookie` **does not automatically prohibit** caching (RFC 9111 §7.3).
- Depending on config, CDNs/reverse proxies may cache pages sent with `Cookie` or `Set-Cookie` if directives permit.
- Personal/session/credential data should declare `Cache-Control: private, no-store` and clear shared-cache policies.
- Marking personalized HTML or user APIs `public` creates severe cache-leak risks.

### 10.2. Private HTTP caches inside multi-user services

In HTTP terminology, a "private cache" serves **one user agent**. If a shared HTTP client/cache instance inside a multi-tenant Java service handles many users, the HTTP library's "private" mode **does not automatically mean per-business-user private**.

**Never** cache authenticated API responses inside a shared HTTP cache without proof of isolation across user/tenant, authorization context, and storage. Conservative approach: disable HTTP caching for sensitive APIs and use per-identity application caches with explicit keys/permissions, or skip caching.

### 10.3. Cache-Control is not authorization

If user A has permission to view an order at t=0, loses permission at t=10, yet the app caches the DTO for 5 minutes without re-checking permissions, A keeps reading unauthorized data. Cache hits must obey **current authorization policies**, or keys/invalidation must incorporate permission versions and revocation SLAs.

## 11. How are HTTP statuses and methods cached?

| HTTP status/method | Standard caching | Notes |
|---|---|---|
| `GET 200 OK` | Most common case | Requires storage/freshness eligibility |
| `GET 301/308` | Redirects cacheable per rules | Watch destination/trust boundaries |
| `GET 404 Not Found` | Cacheable/heuristically cacheable | Negative-cache TTL must be short if resource may appear soon |
| `GET 410 Gone` | Cacheable | Does not mean every service should retain long-term |
| `GET 206 Partial Content` | Dedicated rules for partial representations | Complex ETag/range combinations |
| `GET 304 Not Modified` | Bodyless revalidation response | Updates stored metadata |
| `HEAD 200` | Semantics tied to stored GET responses | Cannot recover missing body from HEAD |
| `POST 200` | Cacheable under **special conditions** | Do not assume all clients cache POST |
| `PUT/PATCH/DELETE` | Unsafe methods triggering invalidation | Never serve write outcomes from cache like GET |

HTTP caching covers more than "GET 200"; the RFC allows 404s, redirects, certain POST responses, and partial content under constraints. Yet any specific client implementation may **support only a subset**. Never force HTTP caching onto payment/update POSTs simply because `max-age` exists.

### 11.1. Negative caching 404

`GET /products/new-sku` returns 404 and gets cached for 10 minutes. Two minutes later, the partner creates the product, yet clients keep seeing fresh 404s. This is **negative cache staleness**. For rapidly updated product discovery, keep negative TTLs short or emit invalidation events. For security/authorization errors, avoid broad caching of `401/403` because privileges/tokens can change.

### 11.2. Unsafe methods and invalidation

HTTP caches follow RFC invalidation rules when unsafe methods succeed under qualifying conditions. However, application caches do not automatically detect that `POST /products` made cached GET DTOs stale; explicit `@CacheEvict`/events/version bumps are required.

### 11.3. "POST can never be cached" is false at the RFC level

Many HTTP client caches skip caching POST in practice; however, RFC 9110 allows caching POST responses given **explicit freshness and matching conditions**. Distinguish **protocol allowances** from **library limitations**. Never use HTTP response caching as an idempotency mechanism for payments/orders.

## 12. Serving stale: when to use it and what are the risks?

`RFC 5861` introduces two common extensions:

```http
Cache-Control: public, max-age=60,
               stale-while-revalidate=30,
               stale-if-error=120
```

- First 60s: cached copy serves directly while fresh.
- Within bounded `stale-while-revalidate`: cache may serve stale while revalidating appropriately.
- Within permitted `stale-if-error`: may serve stale when eligible errors occur.

**Never** assume every Apache/OkHttp/CDN library supports these directives completely. Test your exact cache. `must-revalidate`/`no-cache` and stricter policies can forbid serving stale; verify precedence and extension support before enabling.

### 12.1. Stale catalogs differ from stale access permissions

A 20-second stale public catalog description is usually tolerable. Stale `account disabled=false` or `order paid=false` can cause severe damage. Decide based on:

- Maximum tolerated staleness per business field.
- Data sensitivity and authorization impact.
- Whether the partner provides validators/invalidation events.
- Expected origin outage duration.
- Whether fallbacks must flag data as "stale" to consumers.
- Auditing/reconciliation when stale data is used.

Never enable `stale-if-error` globally on every endpoint just to suppress 5xx metrics.

## 13. Cache keys: HTTP keys and business keys are two different problems

HTTP response caches typically use target URI, method, and `Vary`-listed request headers to select representations. Application caches often cache **aggregated objects** from multiple endpoints and require business-context keys.

Example API:

```text
GET /v1/prices/p-42?currency=VND
Authorization: Bearer [tenant A]

GET /v1/prices/p-42?currency=USD
Authorization: Bearer [tenant B]
```

If an application cache keys only on `productId=p-42`, results mix **currency, tenant, price-list, and permissions**, even if the HTTP origin returned `Cache-Control: private, no-store`.

### 13.1. Designing keys around business invariants

| Data | Potentially mandatory key components |
|---|---|
| Public catalog item | `partnerId, productId, apiVersion, locale` |
| Public FX quote | `baseCurrency, quoteCurrency, quoteTimeWindow/source` |
| Tenant-specific price | `partnerId, tenantId, productId, priceListVersion, currency` |
| User-specific order | `tenantId, authorizedUserId, orderId, permissionVersion` — or **do not cache** |
| Feature flags | `tenantId, environment, featureSetVersion` |
| Search results | `normalizedQuery, filters, sort, page, tenantId, entitlement` |
| Localization | `resourceId, language, translationVersion` |

**Never embed raw bearer tokens, SID cookies, private access keys, or PII into cache keys/logs** just to "separate users." Use internal opaque authenticated principal/tenant IDs and policy versions from trusted contexts, applying encryption/access controls if keys remain sensitive.

### 13.2. Stale permissions are both a correctness and security bug

If a user loses `read-orders` permission yet the cache key ignores permission versions, they keep reading cached data. Solutions depend on the system: skip caching sensitive data, verify authorization **before every hit**, invalidate on permission-change events, or include permission versions in keys. Never treat a 60-second TTL as an adequate substitute for immediate permission revocation.

### 13.3. Key collisions from string concatenation

Wrong:

```java
String key = tenantId + productId;  // ("ab","c") == ("a","bc")
```

Prefer typed composite keys:

```java
record ProductCacheKey(
    String partnerId,
    String tenantId,
    String productId,
    String currency,
    long priceListVersion) {
}
```

Records implement field-wise `equals/hashCode`. With Redis, build explicit versioned serialization keys with namespaces and proper escaping/encoding, avoiding collisions and preventing tenant inputs from forming Redis wildcard keys that delete other tenants' data.

## 14. Client capability matrix: is HTTP caching enabled by default?

| Client / layer | Default HTTP response cache? | How to enable caching | What the cache understands |
|---|---|---|---|
| **JDK `java.net.http.HttpClient` (Java 17)** | **No** | Use a proxy cache or build an app/conditional cache | Does not automatically handle full RFC 9111 |
| **Spring `RestClient`** | **No at abstraction level** | Back with a caching HTTP client or Spring Cache | Depends on backend; Spring Cache is a business method cache |
| **Spring `RestTemplate`** | **No at abstraction level** | Caching request factory/backend or Spring Cache | Depends on backend |
| **Spring `WebClient` / Reactor Netty** | **No default general HTTP response cache** | Build application/reactive cache or use proxy/CDN | `Mono.cache` is **not** an RFC HTTP cache |
| **Apache HttpClient 5 classic** | **No in ordinary `HttpClients.createDefault()`** | Add `httpclient5-cache` and `CachingHttpClients`/builder | HTTP headers, validation, and HTTP caching semantics per implementation |
| **OkHttp 4/5** | **No without configuring `Cache`** | `new Cache(directory, maxSize)` + `new OkHttpClient.Builder().cache(...)` | HTTP cache policies/conditional revalidation per implementation |
| **Spring `@Cacheable`** | Not an HTTP cache | `CacheManager`/Caffeine/Redis | Method keys, values, and provider TTLs |
| **Reactor `Mono.cache(ttl)`** | Not an HTTP cache | Caches last signals per publisher instance | Signal TTLs, including errors/empty (depending on overload) |
| **CDN / reverse proxy / gateway** | Infrastructure-dependent | Proxy cache rules | HTTP cache directives/variants per implementation |
| **Browser HTTP cache** | Yes per browser settings/policies | Automatic on web fetches | HTTP semantics + browser privacy/security policies |

**There is no rule saying "adding Cache-Control to GET makes Spring cache automatically."** If RestClient uses an Apache caching transport, caching happens inside the **Apache caching layer**. If a WebClient method is wrapped in `@Cacheable`, that is an **application cache** unaware of HTTP `Vary/304`.

### 14.1. "Cache support" comes in multiple levels

A client may support:

1. **Sending cache-control/conditional headers** — nearly every HTTP client can do this.
2. **Automatically storing/reusing responses per HTTP RFC** — only with an actual caching layer.
3. **Automatically sending `If-None-Match` and merging 304** — specific HTTP cache behavior absent from many clients.
4. **Application object caching** — via library/method wrappers unaware of RFC rules.
5. **Offline/`stale-if-error` caching** — API/policy-dependent; extensions may be unsupported.

When evaluating libraries, verify **which level** and **which version**, not marketing claims that it "supports caching."

## 15. JDK HttpClient 17: no built-in HTTP response cache

`java.net.http.HttpClient` lets you construct requests with `If-None-Match`, `Cache-Control`, and read `ETag`/`Age`. However, Java 17 `HttpClient.Builder` has no `cache(...)` or `cacheDirectory(...)` equivalent to OkHttp.

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create(
        "https://catalog.partner.example.invalid/v1/products/p-42"))
    .header("Accept", "application/json")
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());

String cacheControl = response.headers()
    .firstValue("Cache-Control").orElse("");

String etag = response.headers()
    .firstValue("ETag").orElse("");
```

Reading `Cache-Control` or `ETag` **does not cache the request**. Calling `client.send(request, ...)` again triggers another HTTP exchange even if the server returned `max-age=3600`.

### 15.1. `java.net.ResponseCache` does not wire into `java.net.http`

`java.net.ResponseCache`/`URL.openConnection()` belongs to the legacy `URLConnection` architecture. Never assume `ResponseCache.setDefault(...)` turns Java 17 `java.net.http.HttpClient` into a standard HTTP response cache. They are distinct client families with separate configs and lifecycles.

### 15.2. Appropriate options with JDK

- **No caching:** when data is private, rapidly changing, or lacks an invalidation contract.
- **Manual conditional requests:** store body/ETag/Last-Modified in an application store and handle 304.
- **Application cache:** Spring Cache/Caffeine/Redis wrapping `HttpClient` calls with clear keys/TTLs/invalidation.
- **Network HTTP cache:** controlled proxy/CDN with no bypasses.
- **Switch to a client with a built-in caching layer:** Apache HC5 `httpclient5-cache` or OkHttp `Cache` when automatic HTTP semantics are a primary requirement.

**Never** replace HTTPS URIs with IP literals or drop TLS verification just to chase HTTP cache hits.

## 16. JDK HttpClient: manual conditional GET with ETag

This example demonstrates **one fixed resource** `/products/p-42`. It is not a general-purpose HTTP cache engine, skips full `Cache-Control`/`Vary`/`Age` parsing, and must never be used for multi-tenant data.

```java
record ProductDto(String id, long price) {}

record StoredProduct(ProductDto value, String etag) {}

final class ConditionalCatalogReader {
    private final HttpClient client;
    private final ObjectMapper mapper;
    private StoredProduct stored; // demo single-thread only

    ConditionalCatalogReader(
            HttpClient client, ObjectMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    ProductDto read() throws IOException, InterruptedException {
        URI uri = URI.create(
            "https://catalog.partner.example.invalid"
            + "/v1/products/p-42");

        HttpRequest.Builder request = HttpRequest.newBuilder(uri)
            .header("Accept", "application/json")
            .timeout(Duration.ofSeconds(5))
            .GET();

        if (stored != null &&
                stored.etag() != null &&
                !stored.etag().isBlank()) {
            request.header(
                "If-None-Match", stored.etag());
        }

        HttpResponse<String> response = client.send(
            request.build(),
            HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 304) {
            if (stored == null) {
                throw new IOException(
                    "304 without stored representation");
            }
            return stored.value();
        }

        if (response.statusCode() == 200) {
            ProductDto value = mapper.readValue(
                response.body(), ProductDto.class);
            String etag = response.headers()
                .firstValue("ETag").orElse(null);
            stored = new StoredProduct(value, etag);
            return value;
        }

        throw new IOException(
            "Unexpected HTTP " + response.statusCode());
    }
}
```

This snippet uses Jackson `ObjectMapper` and Java records, and is incomplete for production because:

- `stored` holds only **one** entry; unsafe across multiple resources/tenants.
- Ignores `Cache-Control: no-store`, `private`, `Age`, `Vary`, `Expires`, and content negotiation.
- Does not merge caching metadata from 304 per RFC 9111.
- Unsynchronized against concurrent callers/races; multiple requests can revalidate simultaneously.
- Lacks policies for 404, 401/403, errors, redirects, timeouts, and size caps.
- Lacks durable/secure persistence.
- Requires contract-compliant server ETags matching the exact representation.

**Sole purpose:** clearly illustrating that **304 returns an empty body** and the application itself must retain `stored.value()` to recover the DTO when no HTTP cache layer exists. For production, adopt a proper caching library or implement full HTTP semantics with tests rather than hastily scaling this record into a shared cache.

### 16.1. `If-Modified-Since` is also an option

If upstream emits only `Last-Modified`, store that timestamp and send `If-Modified-Since` later; on 304, retrieve the body from the store. Never substitute local last-request time for origin `Last-Modified`: those timestamps mean different things.

### 16.2. Conditional GET differs from application TTL

The adapter above **always sends a network request** to check the ETag, cutting response bytes rather than request count. If business rules allow a 30-second TTL, combine cache freshness before revalidation: while fresh, return the DTO without hitting the network; afterward run conditional GET. When combining them, define precedence against upstream `Cache-Control` and security policies.

## 17. Apache HttpClient 5: requires a separate caching module

Standard Apache HttpClient classic does not cache responses automatically. Apache ships the **`httpclient5-cache`** module with `CachingHttpClients`/`CachingHttpClientBuilder`:

```xml
<!-- Illustrative dependency; match Apache HttpClient BOM/version -->
<dependency>
  <groupId>org.apache.httpcomponents.client5</groupId>
  <artifactId>httpclient5-cache</artifactId>
</dependency>
```

In Maven projects, let dependency management/BOM align versions; otherwise use the **exact matching major/minor version as `httpclient5`**. Never mix `org.apache.httpcomponents:httpclient` 4.5 with `httpclient5-cache` 5.x.

### 17.1. `CachingHttpClients` builds a cache-capable HTTP client

```java
CloseableHttpClient cachingHttp =
    CachingHttpClients.createMemoryBound();

HttpGet get = new HttpGet(
    "https://catalog.partner.example.invalid"
    + "/v1/products/p-42");

String json = cachingHttp.execute(get, response -> {
    if (response.getCode() != 200) {
        throw new IOException(
            "Unexpected status " + response.getCode());
    }
    return EntityUtils.toString(
        response.getEntity(),
        StandardCharsets.UTF_8);
});
```

`CachingHttpClients.createMemoryBound()` is a shortcut for an **in-memory HTTP response cache**. `CachingHttpClients.createFileBound(File)` provides a filesystem-bound variant. Even with a caching builder, **only eligible responses** are stored, and having a cache object does not guarantee every second request hits.

`CloseableHttpClient` must close per application lifecycle (Spring Bean `destroyMethod="close"` or try-with-resources in jobs). `EntityUtils` must match the Apache HttpCore5 package; response handlers manage resource closure. Add timeouts/proxy/TLS/pool settings per SLOs.

### 17.2. Customizing builder and cache directory

```java
File cacheDir =
    new File("/var/cache/partner-public-http");

CloseableHttpClient cachingHttp =
    CachingHttpClients.custom()
        .setCacheDir(cacheDir)
        .disableRedirectHandling()
        .build();
```

This uses `org.apache.hc.client5.http.impl.cache.CachingHttpClients` (Apache's caching module). `setCacheDir` must point to a directory with proper ownership, permissions, quotas, cleanup, and isolation. Never share one directory across multiple processes unless the implementation guarantees multi-process locking.

For explicit object size/storage/validation rules, Apache provides `CacheConfig` and `CachingHttpClientBuilder.setCacheConfig`/`setHttpCacheStorage`; check the API for **your exact version**. Never assume a project has disk caching merely because `httpclient5-cache` is on the classpath; the instance itself must be built from the caching builder/shortcut.

**Scope warning:** Apache HttpClient 5 `CacheConfig` defaults to treating the caching module as a **shared cache** (`sharedCache=true`), so it normally declines to store `Cache-Control: private` responses or `Authorization` requests lacking permitting conditions. Switch to private-cache mode only when the client/cache genuinely serves **one logical user**; in a multi-tenant gateway, flipping that flag on a singleton cache leaks private data across tenants. Verify `CacheConfig.isSharedCache()`/builder behavior for your exact Apache version.

### 17.3. A connection pool is not an HTTP cache

`HttpClients.createDefault()` holds/reuses connections without storing HTTP responses. `CachingHttpClients...` layers caching execution above HTTP network exchanges. Connection pool controls remain necessary for misses and revalidations; cache hits still need dedicated counters/metrics.

## 18. Apache caching inside Spring RestClient

`RestClient` can wrap an Apache caching client via `HttpComponentsClientHttpRequestFactory`:

```java
@Configuration(proxyBeanMethods = false)
class CatalogHttpConfig {

    @Bean(destroyMethod = "close")
    CloseableHttpClient publicCatalogCachingClient() {
        return CachingHttpClients.createMemoryBound();
    }

    @Bean
    RestClient catalogRestClient(
            @Qualifier("publicCatalogCachingClient")
                CloseableHttpClient apache) {

        return RestClient.builder()
            .baseUrl(
                "https://catalog.partner.example.invalid")
            .requestFactory(
                new HttpComponentsClientHttpRequestFactory(
                    apache))
            .build();
    }
}
```

`RestClient` still returns `ProductDto` via message converters, while HTTP response caching runs **inside the Apache transport**. When entries are fresh and permitted, requests are answered from cache; when stale with validators, Apache's caching layer revalidates. Spring `RestClient` **is unaware** a call hit cache if you only measure REST method invocations.

**Use this setup strictly for public catalogs or policy-reviewed data.** A singleton Apache cache in a multi-tenant integration gateway acts as a JVM-wide "private cache," **not per-user**. Never enable it globally for authenticated personalized APIs without thorough isolation/behavior tests.

### 18.1. Interaction with Spring Boot auto-configuration

Spring Boot provides a `RestClient.Builder` pre-wired with customizers/observability/proxies/timeouts. Calling `RestClient.builder()` directly bypasses Boot's customizations. Furthermore, applying `RestClientSsl.fromBundle(...)` after setting a custom request factory can **replace your configured request factory**, silently wiping out the caching layer.

A production setup must verify simultaneously that:

- RestClient uses the **exact Apache caching instance**.
- TLS/mTLS/hostname verification remain intact.
- HTTP proxy/egress policies and DNS resolvers remain intact.
- Connection pools, timeouts, and retry/redirect settings remain intact.
- Observation/tracing and error handling continue working.
- Cache store isolation and capacity/expiry policies are accurate.

Tests must count **HTTP calls arriving at the server stub**, not just `RestClient.get()` invocations.

### 18.2. Never attach a caching transport to the entire service

Bad design: one `@Bean RestClient` backed by Apache's cache serving **all partner endpoints**, including `/session/login`, `/orders/me`, and `/admin`. Better to separate clients and cache policies:

```text
PublicCatalogRestClient  -> Apache caching transport, public-only
OrdersRestClient         -> No HTTP response cache, per-user auth
PaymentRestClient        -> No cache, strict idempotency/timeouts
MetadataRestClient       -> Explicit business cache with validation
```

A `no-store` response is honored by compliant HTTP caches, yet never hinge your entire security model on partner headers always being set properly.

## 19. OkHttp: disk HTTP caching enabled explicitly

OkHttp provides `okhttp3.Cache` and `OkHttpClient.Builder.cache(Cache)`. Without passing a `Cache`, the client has no automatic HTTP response caching, even if origin emits `max-age`.

Java OkHttp 4.x example:

```java
File cacheDir = new File(
    "/var/cache/okhttp-public-catalog");

long cacheBytes = 64L * 1024 * 1024;

Cache cache = new Cache(
    cacheDir, cacheBytes);

OkHttpClient client = new OkHttpClient.Builder()
    .cache(cache)
    .followRedirects(false)
    .connectTimeout(Duration.ofSeconds(2))
    .readTimeout(Duration.ofSeconds(5))
    .build();

Request request = new Request.Builder()
    .url("https://catalog.partner.example.invalid/v1/products/p-42")
    .get()
    .build();

try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException(
            "HTTP " + response.code());
    }

    String json = Objects.requireNonNull(
        response.body()).string();

    // Decode json via Jackson/Gson/Kotlin serialization.
}
```

`Cache` writes eligible responses to disk with a size limit. Production setups must manage `cache.close()` on shutdown, directory permissions, capacity, journaling, and never let two cache instances share one directory concurrently unless supported by the library. `OkHttpClient` is reusable across requests; never instantiate a fresh client/cache/directory per call.

### 19.1. Inspecting hit behavior from response metadata

OkHttp exposes:

```java
try (Response response =
         client.newCall(request).execute()) {

    Response fromCache = response.cacheResponse();
    Response fromNetwork = response.networkResponse();

    boolean cacheWasInvolved = fromCache != null;
    boolean networkWasUsed = fromNetwork != null;

    // fromCache != null, fromNetwork == null: cache-only hit.
    // Both != null: conditional validation/combined response.
    // network != null, cache == null: network response.
}
```

These signals are great for tests/observability; never log raw cache contents or serialized `Response` objects. Built-in metrics also include `cache.hitCount()`, `networkCount()`, and `requestCount()` depending on API version.

### 19.2. Request Cache-Control for offline/force-refresh

OkHttp provides `CacheControl.FORCE_CACHE` and `CacheControl.FORCE_NETWORK` (depending on Java-facing API/version) to steer behavior:

```java
Request cacheOnly = request.newBuilder()
    .cacheControl(CacheControl.FORCE_CACHE)
    .build();
```

When no matching entry exists and the request allows only cached responses, the cache may return `504 Unsatisfiable Request (only-if-cached)` per implementation. That is not an upstream 504; distinguish them in metrics.

**Never** use `FORCE_CACHE` to bypass `no-store` or auth isolation. HTTP caching rules still apply per implementation; stale responses are not guaranteed to be served if prohibited by the server.

### 19.3. OkHttp caching differs from app DTO caches

OkHttp caches **response bytes and HTTP metadata**. If you wrap the call in a 10-minute Caffeine `ProductDto` cache, DTO hits **bypass the entire HTTP caching layer**, ignoring stale HTTP ETags. Two stacked caches can diverge in freshness and invalidation; pick one clear **consistency owner**.

### 19.4. User-specific data and cache directories

A disk HTTP cache is a storage boundary. If multiple user accounts share one client/cache directory, **never** let A's private responses be reused by B, even on the same URI. For authenticated calls, the easiest verifiable choice is leaving HTTP caching off on clients carrying user-bound credentials, or isolating per-identity caches with explicit policy tests.

## 20. Spring WebClient: no default general RFC HTTP cache

Spring `WebClient` combines exchange filters, codecs, and a `ClientHttpConnector` such as Reactor Netty. `WebClient.get().retrieve()` does not automatically save `200 max-age=60` bodies or merge `304` through a standard response cache.

```java
WebClient catalog = WebClient.builder()
    .baseUrl(
        "https://catalog.partner.example.invalid")
    .build();

Mono<ProductDto> first = catalog.get()
    .uri("/v1/products/{id}", "p-42")
    .retrieve()
    .bodyToMono(ProductDto.class);
```

This is normally a **cold publisher**: each subscription executes a fresh HTTP exchange unless another proxy/cache sits below or the publisher itself is cached. Identical URI configs do not make `first` replay across two subscriptions.

### 20.1. Reactor `Mono.cache(Duration)` is signal memoization

```java
Mono<ProductDto> memoized = catalog.get()
    .uri("/v1/products/{id}", "p-42")
    .retrieve()
    .bodyToMono(ProductDto.class)
    .cache(Duration.ofSeconds(30));
```

If multiple subscribers subscribe to the **exact same `memoized` instance** within 30 seconds, one signal is cached/replayed; if the source errors, `Mono.cache(Duration)` can also cache/replay the **error** until TTL expires; empty completions can also be cached.

Crucial caveats:

- `memoized` is **one publisher instance**, not a global URL map.
- If `getProduct(String id)` creates a `new Mono.cache(...)` **per call**, nothing gets reused across method calls.
- `Mono.cache` ignores `Cache-Control`, `ETag`, `Age`, and `Vary`; TTL is purely code-driven.
- `Mono.cache` creates a hot/replaying source on subscription; an in-flight load may **not cancel** merely because the first subscriber cancels (per Reactor semantics).
- Never cache a `Mono` returning **user-specific DTOs** and share it across users.
- Never cache raw `ClientResponse` or pooled `DataBuffer` objects; cache **immutable decoded DTOs** with explicit lifetimes/ownership.

### 20.2. Using `Mono.defer` does not create automatic caching

`Mono.defer(() -> catalog.get()...bodyToMono(...))` rebuilds the pipeline per subscription; it **does not** cache HTTP responses. For longer-lived per-ID caching, pair Caffeine async caches/Redis with reactive flows while explicitly handling concurrency, invalidation, TTL, and error caching.

### 20.3. `Flux.cache` and streaming data

`Flux.cache()` can retain **many signals** per history/time bounds, risking OOM on large streams. Never use `Flux<DataBuffer>.cache()` when downloading hundreds of MiB: pooled buffer ownership, heap/direct memory, and cancellation break easily. For large downloads, stream to disk/object storage and cache **file references/checksums** at the application layer if needed.

## 21. WebClient conditional GET: designate one storage owner

Use `exchangeToMono` to inspect status and ETag:

```java
Mono<ProductDto> readConditionally(
        WebClient client,
        String id,
        String previousEtag,
        ProductDto previousValue) {

    return client.get()
        .uri("/v1/products/{id}", id)
        .headers(headers -> {
            if (previousEtag != null) {
                headers.setIfNoneMatch(previousEtag);
            }
        })
        .exchangeToMono(response -> {

            if (response.statusCode().value() == 304) {
                if (previousValue == null) {
                    return response.releaseBody()
                        .then(Mono.error(
                            new IllegalStateException(
                                "304 without prior body")));
                }
                return response.releaseBody()
                    .thenReturn(previousValue);
            }

            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(ProductDto.class);
            }

            return response.createException()
                .flatMap(Mono::error);
        });
}
```

**Note:** this snippet only illustrates **handling 304 with a stored body** and releasing the response body. It does not update ETag, Date, Age, freshness metadata, or guard keys/users/tenants; `previousEtag`/`previousValue` must come from a cache entry **for that exact resource/identity**. For production:

1. Store holds `(key, value, etag, lastModified, freshness, receivedAt, version)`.
2. Before HTTP calls, verify freshness and authorization/invalidation policies.
3. When stale, issue conditional GET with matching validator.
4. On 304, merge metadata and extend freshness per **contract/RFC**.
5. On 200, decode new body, verify cacheability, and atomically replace entry.
6. On 401/403/404/5xx, follow error/negative-cache/stale policies without leaking other users' data.
7. Bound concurrent refreshes, cancellation, body sizes, and retries.

If you prefer avoiding complex HTTP semantics yourself, adopt an **application cache with simple TTLs and business invalidation** for a known set of public DTOs, or use an HTTP caching layer at the gateway.

## 22. Spring Cache: `@Cacheable` caches method results

Spring's `@EnableCaching` + `@Cacheable` operate via **method interception** and do not understand HTTP caching headers. A public catalog method:

```java
@Configuration(proxyBeanMethods = false)
@EnableCaching
class CatalogCacheConfiguration {}

@Service
class CatalogService {
    private final RestClient restClient;

    CatalogService(
            @Qualifier("catalogRestClient")
            RestClient restClient) {
        this.restClient = restClient;
    }

    @Cacheable(
        cacheNames = "publicCatalogProducts",
        key = "#productId",
        sync = true)
    public ProductDto product(String productId) {
        return restClient.get()
            .uri("/v1/products/{id}", productId)
            .retrieve()
            .body(ProductDto.class);
    }
}
```

**Assumptions:** the method serves a **public product representation identical for all callers**, and `CacheManager` is configured with proper TTL/size bounds. `sync=true` requires a cache provider supporting coordinated per-key loading; it does **not** guarantee single-flight **across multiple JVM pods**.

If products have tenant-specific pricing/locales/entitlements, **this key is wrong**. Use a typed business key or pass all varying parameters into the method.

### 22.1. Caffeine/Redis determine actual TTL

`@Cacheable` has no generic `max-age`/`expiresAfter` attribute mirroring HTTP `Cache-Control`. TTL/eviction reside in the provider/cache configuration or custom application logic. Adding the annotation alone **does not expire entries according to upstream max-age**.

### 22.2. Self-invocation is an AOP trap

If `CatalogService.product()` is invoked from another method **on the same object** via `this.product(id)`, Spring's proxy-based cache advice will not run—zero cache hits occur. Invoke through a managed bean/proxy or split a facade/loader service. Tests must count actual HTTP calls, not just method call counts.

### 22.3. Caching nulls, exceptions, and negative outcomes have separate policies

Spring Cache behavior for null/empty values is provider-specific; exceptions are normally not cached on standard synchronous `@Cacheable` paths, though reactive/provider modes carry caveats. Never cache user-bound `401/403`, transient 503s, or invalid business states as successes. If caching 404s, assign short negative TTLs and clear invalidation.

## 23. Spring Boot + Caffeine: configuring a bounded application cache

Add BOM-compatible `spring-boot-starter-cache` and `com.github.ben-manes.caffeine:caffeine`. Spring Boot 3.x auto-configures `CaffeineCacheManager` when dependencies and `@EnableCaching` are present:

```yaml
spring:
  cache:
    type: caffeine
    cache-names:
      - publicCatalogProducts
    caffeine:
      spec: maximumSize=2000,expireAfterWrite=30s
```

**These are application cache TTL and size limits**: max ~2,000 entries in-process (per Caffeine eviction policy), expiring 30s after write. It never reads upstream `Cache-Control`. Across distributed pods, each pod holds independent entries; evicting one pod does not evict peers.

### 23.1. Choosing `expireAfterWrite` vs. `expireAfterAccess`

- `expireAfterWrite=30s`: value lives at most ~30s from write/update; hits do not extend TTL.
- `expireAfterAccess=30s`: every read resets expiry; a popular product can retain old data indefinitely without explicit invalidation.
- `maximumSize`/`maximumWeight`: caps entry counts/total weight to prevent unbounded heap growth.
- `refreshAfterWrite`: refreshes asynchronously via Caffeine loaders; differs from expiration and requires handling background refresh failures/staleness carefully.

Where freshness correctness matters, `expireAfterWrite` is usually easier to reason about than `expireAfterAccess`. Never set a TTL once and forget monitoring/invalidation.

### 23.2. At which layer do you measure hit/miss?

Micrometer can bind Caffeine stats when enabled, yet `CacheManager` method metrics differ from HTTP network hits/misses. Track **both** cache hit ratios and actual outbound requests, response statuses, and upstream latency to gauge effectiveness.

## 24. Spring Cache + Redis: sharing an application cache across pods

Running 10 service instances with per-instance Caffeine yields 10 copies of each product, 10 TTL clocks, and 10 refresh cycles. Redis or another distributed cache shares entries across pods, yet does not automatically solve permissions, consistency, or eviction.

Spring Boot 3.x config example:

```yaml
spring:
  cache:
    type: redis
    cache-names:
      - publicCatalogProducts
      - publicExchangeRates
    redis:
      time-to-live: 30s
      use-key-prefix: true
```

This is Spring Boot 3.x syntax; the provider requires `spring-boot-starter-data-redis` and `@EnableCaching` (or a configured cache manager). Redis auth, TLS, cluster topology, TTL, and serialization must be managed separately.

With `.properties` config, equivalents are `spring.cache.redis.time-to-live=30s` and `spring.cache.redis.use-key-prefix=true`. This remains an **application cache TTL**, not HTTP `Cache-Control: max-age`.

### 24.1. Key prefixes are not tenant isolation

Spring Boot recommends keeping key prefixes for Redis caches. However, the prefix `publicCatalogProducts::` only avoids collisions across **cache names**—it does not isolate tenants. For personalized data, keys must still incorporate verified tenant/user scopes. Redis ACLs, network segmentation, and encryption at rest are independent security layers.

### 24.2. Redis serialization is a security decision

Caching DTOs using native Java serialization risks class-version breakage, untrusted deserialization vulnerabilities, and schema incompatibility. Prefer explicit schemas (JSON/CBOR/Protobuf) with type allowlists, never letting untrusted bytes instantiate arbitrary Java classes. Version payloads/schemas, and never stash unapproved bearer tokens/PII in Redis.

### 24.3. Distributed caches do not guarantee strong consistency

Suppose a service updates a price in the database/partner:

```mermaid
sequenceDiagram
    participant W as Write API
    participant O as Origin / DB
    participant R as Redis Cache
    participant A as Reader A
    participant B as Reader B
    W->>O: Update price to 130000
    O-->>W: Commit success
    Note over W,R: Race window until invalidation
    A->>R: GET price key
    R-->>A: Old value 129000
    W->>R: Invalidate / update key
    B->>R: GET price key
    R-->>B: Miss then fetch 130000
```

Even with shared Redis, a **race window** exists between DB commit and cache invalidation. Under a 30s TTL, that represents accepted eventual consistency; if strong consistency is required, pick another design (read-through with version checks, transactional outbox/invalidation, authoritative reads, fencing/version keys).

### 24.4. When the cache backend goes down

Applications need clear policies: fail open by calling origin, fail closed if permissions cannot be verified, circuit-break Redis, enforce timeouts, and rate-limit. Never let a Redis outage unleash **all requests simultaneously** onto origin without a bulkhead. Stale fallback applies strictly to data approved for staleness—never sessions, authorization, or transactional correctness.

## 25. Caching on Spring reactive methods: distinct from Mono.cache

Since Spring Framework 6.1, cache annotations support `CompletableFuture`, `Mono`, and `Flux` with compatible CacheManagers. Yet `@Cacheable` on reactive methods:

- Stores **emitted values** from a `Mono` (or aggregated `Flux` per implementation)—not full HTTP response headers/ETags per RFC.
- Requires a cache provider supporting async retrieval; Spring `CaffeineCacheManager` offers an async cache mode.
- Must receive reactive context/identity via **method arguments or trusted keys**, never ambiguous `ThreadLocal`s.
- With `sync=true`, subscription/context propagation behaves differently; verify your exact version/`CacheManager` and test user isolation.
- On long/infinite `Flux`es, cache annotations can collect or buffer excessive data; never use on file streaming or event streams.
- Proxy self-invocation caveats still apply.

### 25.1. Caffeine async cache mode

Spring Framework 6.2 configuration example:

```java
@Bean
CaffeineCacheManager cacheManager() {
    CaffeineCacheManager manager =
        new CaffeineCacheManager("publicCatalogProducts");

    manager.setCaffeine(
        Caffeine.newBuilder()
            .maximumSize(2_000)
            .expireAfterWrite(Duration.ofSeconds(30)));

    manager.setAsyncCacheMode(true);
    return manager;
}
```

`setAsyncCacheMode(true)` requires compatible Framework/provider versions. Never auto-configure Boot's Caffeine manager while also defining a competing manager bean without confirming which bean is active. Size/TTL behavior can differ from `spring.cache.caffeine.spec` depending on how `CacheManager` is built.

### 25.2. Keys and context in reactive flows

Wrong:

```java
@Cacheable("orders")
public Mono<OrderDto> getOrder(String orderId) {
    // Security identity sits only in Reactor Context.
    // Default cache key uses only orderId: cross-user risk.
    return webClient.get()
        .uri("/orders/{id}", orderId)
        .retrieve()
        .bodyToMono(OrderDto.class);
}
```

Better: pass **verified identity** and entitlement version as method parameters, or skip caching:

```java
@Cacheable(
    cacheNames = "tenantOrderSummaries",
    key = "T(java.util.List).of(#tenantId, #userId, #orderId, #policyVersion)")
public Mono<OrderSummary> getSummary(
        String tenantId,
        String userId,
        String orderId,
        long policyVersion) {

    return orderWebClient.get()
        .uri("/orders/{id}/summary", orderId)
        .retrieve()
        .bodyToMono(OrderSummary.class);
}
```

This snippet illustrates keying; **`tenantId`/`userId` must be verified from the authenticated caller** at the application boundary, never supplied freely by users. If permissions change mid-TTL for the same order summary, enforce revocation/invalidation or do not cache. `List.of` builds a composite SpEL key; confirm your provider/serializer handles that key type.

## 26. Direct Caffeine: typed keys, loaders, and single-flight

When needing tighter control over typed keys/values than annotations provide, use Caffeine directly:

```java
record PublicProductKey(
    String partnerId, String productId, String locale) {}

LoadingCache<PublicProductKey, ProductDto> cache =
    Caffeine.newBuilder()
        .maximumSize(5_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats()
        .build(key -> loadProductFromApprovedPartner(key));

ProductDto product = cache.get(
    new PublicProductKey("catalog", "p-42", "vi"));
```

`loadProductFromApprovedPartner` is an application function calling an HTTP client bound to an approved partner. Caffeine's `LoadingCache.get(key)` coordinates concurrent loads per key within one process, cutting duplicate loads—though not providing cross-pod single-flight.

### 26.1. Blocking loaders must not run on the event loop

If the loader calls blocking `RestClient`, never invoke `cache.get` directly on a Netty/Reactor event loop. In reactive apps, use async caches/`AsyncLoadingCache` bridged via `Mono.fromFuture(...)` or offload blocking work to a bounded scheduler with capacity caps. Never "fix" it with `Mono.just(cache.get(key))` on the event loop, because `cache.get` executes eagerly before the Mono is even subscribed.

### 26.2. Cache admission and max-weight

When item sizes vary widely, `maximumSize` cannot bound memory bytes. Use `maximumWeight` + a weigher or an object-size cap. Caching 20 responses of 500 MiB each can still OOM the heap.

### 26.3. Sensible negative caching

If a product does not exist, model a typed result:

```java
sealed interface LookupResult
        permits Found, Missing {}

record Found(ProductDto product) implements LookupResult {}
record Missing() implements LookupResult {}
```

Store `Missing` with a short TTL when permitted. Avoid caching 500/timeout exceptions as `Missing`, or the cache keeps serving 404 after the upstream recovers. When authorization varies per user, never store a global `Missing` that hides resources or bypasses checks.

## 27. Combining HTTP ETag with application caches: avoid dual conflicting TTLs

Many services desire:
- Within 30s: fast return from app cache, zero network calls.
- After 30s: conditional GET with ETag.
- On 304: keep old body and refresh freshness.
- On 200: replace DTO/ETag.
- On 503: bounded stale fallback if permitted by business rules.

A sound entry shape:

```java
record CacheEntry<T>(
    T value,
    String etag,
    Instant receivedAt,
    Duration freshness,
    String representationKey,
    long dataVersion) {
}
```

`representationKey` can be a typed key combining partner/URI/locale/tenant (when cacheable). `receivedAt` needs clear semantics: local receipt time might miss HTTP `Age` accumulated through CDNs; full RFC compliance requires tracking corrected initial age, Date, and response delay.

### 27.1. Intentional application algorithm

```text
read(key):
  assert caller authorized for key
  entry = cache.get(key)

  if entry exists and fresh_by_business_policy:
      return entry.value

  request = GET approved URL for key
  if entry and etag:
      add If-None-Match: entry.etag

  response = send request once within remaining deadline

  if status == 304 and entry exists:
      validate metadata and scope
      update freshness/etag metadata
      return entry.value

  if status == 200:
      decode typed value and validate
      if cacheable by security/business policy:
          atomically replace entry
      else:
          invalidate entry
      return value

  if status == 404 and negative caching allowed:
      store Missing with short TTL
      return NotFound

  if status == 401 or 403:
      do not serve cached private value as fallback
      invalidate/recheck credentials and authorization
      raise authorization failure

  if status == 5xx:
      use stale only under explicitly approved staleness policy
      otherwise propagate failure
```

This is **application-cache pseudocode**, not a complete RFC 9111 algorithm. Matching an HTTP cache requires `Vary`/header/Date/Age handling plus timeouts and multi-caller coordination.

### 27.2. When origin returns no-store

When backends know data is sensitive and upstream returns `Cache-Control: no-store`, never save the body/DTO in an application cache unless a **separate contract and security review** explicitly permits it. A `@Cacheable` helper sitting outside the HTTP adapter can accidentally ignore response headers; embed `canStore` decisions directly into the design.

### 27.3. Establish one primary owner for TTL

Never stack:

```text
CDN max-age = 120s
Apache HTTP cache = derived max-age 120s
Caffeine TTL = 10min
Client-side result memoize = 1h
```

and expect data to refresh after 120 seconds. **The outermost layer with the longest TTL** can completely mask inner layers. Designate a single freshness owner, trace effective TTLs from request to business outcome, and test end-to-end.

## 28. Cache invalidation when origin updates

Invalidation is harder than cache hits:

- Origin updates succeed while client caches remain unaware.
- Invalidation events get dropped.
- Events arrive out of order under concurrent writes.
- One pod invalidates while peer pods retain stale entries.
- Cached DTOs aggregate projections/queries so one mutation invalidates many keys.
- OAuth/tenant permissions change while caches hold old data.
- Redis goes down during an update, losing invalidation messages.

### 28.1. Three common models

| Model | How it works | Trade-off |
|---|---|---|
| TTL-only | Allows staleness until expiry | Simple, yet correctness is bounded by TTL |
| Explicit eviction | Deletes affected keys after writes/events | Fresher, yet exposed to dropped events/races |
| Versioned keys | Embeds `dataVersion`/ETag into key | Avoids reading stale entries once new version is known; needs source-of-truth version |
| Write-through | Writes source and updates cache in one workflow | Races/failures unless transactional |
| Read-through | Loader fetches on miss/stale | Stampede and backend outage concerns |
| Stale-while-revalidate | Serves old value within permitted window while refreshing async | Demands policies and coordination |

### 28.2. Spring `@CacheEvict` and `@CachePut`

```java
@CacheEvict(
    cacheNames = "publicCatalogProducts",
    key = "#productId")
public void productChanged(String productId) {
    // Invoked after source-of-truth commit succeeds.
}
```

Across `@Cacheable` and `@CacheEvict`, cache names and keys must match identically. `@CacheEvict` is skipped on same-bean `this.method(...)` calls (proxy self-invocation). When updates happen outside the JVM/at partners, local invalidation events must broadcast across pods or use distributed caches/key versions.

### 28.3. Transaction ordering

Wrong: invalidating before the DB transaction commits, allowing a concurrent cache miss to read the **old value** from DB and cache it even longer. Better: use after-commit notifications or transactional outboxes to emit invalidations after commit; distributed flows need reconciliation/version ordering. Never misuse `@CacheEvict(beforeInvocation=true)` when post-commit consistency is required.

### 28.4. Invalidation and URL versioning

Static assets like `/images/logo.abc123.png` with content-hashed URLs can use long TTLs and swap URLs whenever content changes. Fixed paths like `/products/p-42` lack URL versions and therefore need TTL/ETag/invalidation.

## 29. Stampedes, hot keys, TTL jitter, and bounded refreshes

When `max-age=60` or a 60s Caffeine TTL expires simultaneously across 100 instances:

```text
t=60s:
  Pod-1 ... Pod-100 all miss same key
  -> 100 simultaneous origin requests
  -> origin overload
  -> 503/retry storms
```

Mitigations:

1. **Single-flight/collapsed forwarding** per key inside each process.
2. Distributed locks/leases/collapsed refreshes across pods if genuinely needed; leases must carry deadlines/fencing.
3. **TTL jitter** on application caches to desynchronize expiries (without arbitrarily altering HTTP `Cache-Control` in compliant HTTP caches).
4. Per-origin concurrency bulkheads/RateLimiters.
5. Bounded backoff/retry budgets and overall refresh deadlines.
6. Stale fallback only where business/data classification permits.
7. Short negative caching for repeated not-founds; never cache auth errors/503s as successes.
8. Max cache size/weight caps and hot-key telemetry.

### 29.1. Never share a cached Error for long

`Mono.cache(Duration)` caches `onError` too in certain overloads. If the first subscription hits 503, every caller within the TTL receives 503 **without retrying origin**, even after upstream recovers. Use the signal-specific TTL overload or a cache abstraction classifying errors; never blanket-cache transient failures.

### 29.2. Hot-key caching can mask authorization bugs

A cached public key read by many users is fine. A cached `"orders/current"` key lacking identity will leak across users; single-flight will even hand **all concurrent users the first user's result**. Cache keys and authorization are prerequisites, never optimizations to tack on later.

## 30. Caching with HTTP connection pools, DNS, proxies, and retries

| Mechanism | What does it do? | How does it interact with caching? |
|---|---|---|
| Connection pool | Reuses HTTP/1.1 or HTTP/2 TLS connections | Cache misses/revalidations use the pool; hits skip network requests |
| DNS cache | Reuses hostname resolution | Does not guarantee cached response freshness |
| TLS session resumption | Speeds up handshakes | Does not cache HTTP bodies |
| Proxy/CDN | Can serve cached responses | Client still opens requests to proxy while origin sees nothing |
| HTTP retries | Re-sends eligible network attempts | Cache hits need no retries; revalidation errors require policies |
| Circuit breaker | Short-circuits dependency calls on failures | May serve non-network cache hits if permitted, never breaching `no-store`/auth |
| Timeouts | Caps network phases/business deadlines | Cache hits are fast; stale refreshes still obey timeouts |
| RateLimiter | Caps attempt rates | Must clarify whether limits count logical calls or network calls |
| HTTP cache | Reuses representations | Never replaces auth, idempotency, or resource validation |

### 30.1. Cache hits can happen before HTTP interceptors

Inside an HTTP caching transport, requests can be satisfied by the cache execution layer without opening sockets; network-level metrics/interceptors may never see an origin call. Instrumenting at the `RestClient` method still sees logical API calls. Separate **logical calls**, **cache lookups**, and **upstream network exchanges**.

### 30.2. Retrying 304 and revalidation errors

If a cached entry is stale and conditional GET times out, the app must not blindly fall back to stale on every resource. Respect `must-revalidate`, `no-cache`, and business staleness policies. Retrying safe conditional GETs within budget is fine; avoid retry storms when CDN/origin are overloaded.

### 30.3. Proxies can cache even when the JVM does not

Even when JDK HttpClient sends every request onto the socket, corporate HTTP proxies/CDNs can return cached responses. Seeing "server stub received one request" may stem from a **client-side cache** or a **proxy cache**. Test directly against a local server to isolate client caching; test proxies separately when validating gateway caching.

## 31. Streaming responses and caches: when to avoid caching

A WebClient may download multi-GiB files as `Flux<DataBuffer>`. Trying to cache with `Mono<byte[]>` or `Flux.cache()`:

- Traps entire bodies inside heap/direct memory.
- Breaks pooled `DataBuffer` ownership/ref-counting.
- Leaves corrupt cache entries on cancellation/partial downloads.
- Requires complex strong ETag/Range 206 rules.
- Leaves disk quotas, encryption at rest, and file lifetimes unmanaged.

### 31.1. Caching file references instead of raw bytes

Safer pattern for large files:

```text
GET file by approved ID
  -> check per-tenant authorization
  -> lookup manifest (fileId, sha256, storagePath, size, etag)
  -> validate manifest freshness
  -> stream existing local/object-storage file
     or download to staging file with temp name
  -> verify length/checksum
  -> atomically publish immutable file + manifest
  -> expire/invalidate per policy
```

Never expose arbitrary local filesystem paths to callers; never write PII-bearing files into shared disk directories lacking encryption/tenant isolation.

### 31.2. 206 Partial Content and Range

HTTP caches enforce dedicated rules for `206`, `Content-Range`, and strong validators when stitching partial representations. Never concatenate two byte ranges and claim you hold a full file without verifying matching representation/ETag and contiguous valid ranges.

With presigned URLs/object storage, query strings often carry credentials; keep raw queries/capability tokens out of shared cache keys, logs, and metrics, and verify expirations/permissions on reuse.

## 32. Security: cache poisoning, key confusion, and private data

Caches trade **speed** for serving stored data; consequently, any bug in keying/admission/lookup gets amplified across callers.

### 32.1. Cross-tenant data leak

```java
// Anti-pattern: tenant/user missing from key.
@Cacheable(cacheNames = "orders", key = "#orderId")
public OrderDto getOrder(
        String tenantId, String orderId) {
    return origin.getOrder(tenantId, orderId);
}
```

Two tenants sharing `orderId=42` will collide on the same entry. If callers hold varying permissions, also verify authorization on cache hits and invalidate upon revocation.

### 32.2. Cache poisoning via Host/URI/request headers

CDNs/proxies can be tricked via untrusted `Host`, `X-Forwarded-Host`, query normalization, content negotiation, `Vary`, or error statuses. If a cached response embeds attacker-controlled URLs/redirects or payloads, subsequent users receive the poisoned content. Defenses:

- Trusted host/origin allowlists; sanitize forwarded headers at ingress.
- Canonical request URIs and explicit cache keys.
- Never cache responses carrying unreviewed user-controllable security-sensitive headers.
- Declare accurate `Vary` headers whenever representations genuinely differ.
- Disable shared caching for user-bound HTML/APIs.
- Audit `Cache-Control` across 3xx, 404, 206, and error responses.

### 32.3. Avoid caching secrets and tokens

- Never store `Authorization`, API keys, session IDs, OTPs, password-reset tokens, or signed URLs in shared caches.
- Never cache `Set-Cookie`/PII responses assuming "cookies are just text headers"; choose `private`/`no-store`.
- Encrypt cache persistence if required by policy; lock down filesystem permissions.
- Never log cache keys/values holding tenant names or secrets.
- Be cautious with `@Cacheable` on login/token acquisition: token lifetimes, revocation, audiences, and identities need specialized logic, not public catalog cache settings.

### 32.4. SSRF and caching

Caching reduces outbound attempts yet **never replaces** URL allowlists, DNS rebinding guards, IP restrictions, or egress firewalls. If a user-controlled URL first fetches internal metadata and caches it, the flaw escalates into **repeated exfiltration via cache**. Enforce destination policies before any cache lookup when key/scope aren't guaranteed, and never expose privileged shared caches to arbitrary untrusted URLs.

### 32.5. Is `Cache-Control` from an untrusted origin binding policy?

HTTP caches follow headers per HTTP semantics, yet an application cache must never blindly trust `Cache-Control: public` from an unverified endpoint to share PII. **Business data classification and authorization** act as independent gates. For sensitive payloads, `private`/`no-store` is the safer baseline.

## 33. Observability: measuring both cache and network

A dashboard needs three telemetry layers:

1. **Logical business calls** to adapters.
2. **Cache lookups** (hit, miss, stale, revalidation, evict).
3. **Actual outbound network requests** to partners/proxies/origins.

| Suggested metric | Purpose |
|---|---|
| `app.cache.lookups.total{outcome}` | Hits/misses/stales by cache name |
| `app.cache.load.duration` | DTO load latency on miss |
| `app.cache.entry.count` | Occupancy and retention |
| `app.cache.evictions.total{cause}` | TTL, size, manual invalidation |
| `http.cache.hit.total` | Reused HTTP responses |
| `http.cache.revalidate.total{status}` | 304, 200, errors after conditional GET |
| `http.cache.age.seconds` | Response age when served |
| `http.cache.vary.mismatch.total` | Misses from variant differences |
| `http.cache.negative.hit.total` | 404/410 cache hits |
| `outbound.http.network.requests.total` | Real calls reaching upstream |
| `outbound.http.response.duration` | p95/p99 network latency |
| `cache.refresh.concurrent` | Detects stampedes/hot keys |
| `cache.stale.served.total{reason}` | Policy-permitted stale fallbacks |
| `cache.security.blocked.total{reason}` | Blocked cross-tenant/invalid keys |
| `cache.storage.bytes` | Bounded disk/heap usage |
| `cache.invalidation.lag` | Source commit -> eviction lag |

These are **metric suggestions**, not automatic metrics emitted by every library. Never put raw URI queries, Cookies, Authorization, user IDs, or arbitrary cache keys in labels. Use upstream enums, allowlisted cache names, status classes, result categories, and bounded reasons.

### 33.1. A high hit rate can be a failure signal

A 99% hit rate looks tempting, yet if prices changed while the cache served stale prices for 2 hours, high hit rate is **a consistency failure**. Track alongside:

- Staleness SLO breaches.
- Blocked/audited cross-tenant reads.
- Validation 304/200 ratios.
- Origin read QPS and data freshness.
- Manual invalidation success/lag.
- Failed refresh durations.
- Error amplification during cache outages.

### 33.2. Cache stampedes and traffic spikes

A hot-key miss can unleash hundreds of concurrent outbound requests. Track outstanding loads per cache key class (never raw sensitive keys as labels), per-origin requests, and retry rates. Circuit breakers curb storms, yet if misconfigured to serve stale permission data, they cause security bugs.

## 34. HTTP caching and application caching test matrix

| Scenario | Expectation |
|---|---|
| No HTTP cache on JDK | Two calls -> two stub requests, even when `max-age > 0` |
| OkHttp without `Cache` | No automatic cache hits |
| OkHttp with `Cache` + `max-age=60` | Second fresh request -> zero stub calls |
| Apache caching module + fresh response | Second request hits per policy |
| `no-store` response | Never stored/reused in compliant HTTP caches |
| `no-cache` + ETag response | Every reuse revalidates |
| Stale response + unchanged ETag | Conditional request, server 304, client cache returns stored body |
| Stale response + changed ETag | Server returns 200 new body; entry replaced |
| `Vary: Accept-Language` | `vi`/`en` kept as separate variants |
| `Vary: *` | Never reused for new requests via matching |
| Response with `Set-Cookie` | Not treated as automatic `no-store`; verify explicit policy |
| Auth request + shared cache | Never reused against RFC auth restrictions |
| User A/B same URI | Zero cross-user data leaks |
| `private, no-store` user order | Never stored in shared/HTTP/app caches against policy |
| Negative-cache 404 | Revalidates/expires per TTL once object appears |
| Unsafe write invalidates GET | Origin/app invalidates per contract |
| Multi-pod cache | Never assume local invalidation propagates automatically across pods |
| Two simultaneous misses | Verifies single-flight/bounded duplicate loads |
| 30s TTL vs. 10s origin max-age | Measures effective freshness, detects staleness mismatch |
| Cache backend outage | Fallback/failure policy with zero origin stampede |
| Huge response | Bounded object size; no OOM |
| Cross-origin redirect | Zero credential leaks/cache poisoning |
| Request cancelled mid-body | Partial corrupt response never committed |
| Conditional GET receives 304 without stored body | Fails/re-fetches per policy; never returns null as success |

### 34.1. Tests must inspect server request counts

Mocking a DTO-returning method does not prove HTTP caching works. To verify HTTP caching, use a **real HTTP test server** and count stub/origin calls; the same logical client call may:

- Hit a local cache with zero network requests.
- Send a conditional request and get 304.
- Pass through a proxy cache (client opens a socket to the proxy) while origin sees zero requests.

Distinguish **client cache tests** (no proxy), **proxy cache tests**, and **application cache tests**.

## 35. MockWebServer: proving one cache miss, one cache hit

Example with OkHttp 4.x/MockWebServer in a test environment. Cache directory sits inside a test-controlled temporary folder; code requires matching imports and JUnit `@TempDir`.

```java
@Test
void okhttpCacheAvoidsSecondNetworkCall(
        @TempDir Path tempDir) throws Exception {

    try (MockWebServer origin = new MockWebServer()) {
        origin.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Cache-Control", "public, max-age=120")
            .setHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"p-42\"}"));

        origin.start();

        Cache cache = new Cache(
            tempDir.resolve("okhttp-cache").toFile(),
            10L * 1024 * 1024);

        OkHttpClient http = new OkHttpClient.Builder()
            .cache(cache)
            .build();

        Request request = new Request.Builder()
            .url(origin.url("/products/p-42"))
            .get()
            .build();

        try (Response first =
                 http.newCall(request).execute()) {
            assertEquals(200, first.code());
            assertNotNull(first.body());
            first.body().string(); // Consume body so cache can store.
        }

        try (Response second =
                 http.newCall(request).execute()) {
            assertEquals(200, second.code());
            assertNotNull(second.body());
            assertEquals(
                "{\"id\":\"p-42\"}",
                second.body().string());
        }

        assertEquals(1, origin.getRequestCount());
        cache.close();
    }
}
```

This is an **illustrative integration test** depending on compatible MockWebServer 4.x, OkHttp 4.x, and JUnit versions; MockWebServer 5 changes artifact/package names. When using OkHttp `Cache`, **you must read/close the response body** so the entry commits properly; tests must never check status alone and skip consuming the body. In production, manage `Cache`/client lifecycles as beans rather than closing caches between requests.

### 35.1. Testing ETag/304 when stale

Stub returns:

1. `200 + Cache-Control: max-age=0 + ETag: "v1" + JSON body`.
2. `304 + ETag: "v1" + Cache-Control: max-age=60`.

The client caching layer sends conditional GET `If-None-Match: "v1"` when revalidating and returns the original cached body to the caller. Assert:

- Origin receives two HTTP requests.
- Second request carries matching `If-None-Match`.
- Caller response after revalidation has a valid JSON body, **not empty**.
- Third call (now fresh per response metadata) fires zero network requests.
- When server swaps ETag to v2 and returns 200, the cache replaces the body.

With raw JDK HttpClient **lacking an HTTP cache**, the second 304 request returns an `HttpResponse` with status 304 and no JSON body; the app handles it as shown in section 16.

### 35.2. Testing Vary and Authorization

Create a stub returning `Vary: Accept-Language`, and GET with `vi` and `en`. Assert cached `vi` is never served to `en`; subsequently `vi` can hit if policy allows. For user-bound content, test A/B hitting the same URI with different Authorization/Cookie; assert **zero response body leaks**, even when cache code shares an instance.

### 35.3. Testing no-store and Set-Cookie

- Response `Cache-Control: no-store`: two GETs must trigger two requests.
- Response with `Set-Cookie` and explicit `public, max-age=60`: a compliant HTTP cache **can cache it**; test to confirm **Set-Cookie does not block caching automatically**.
- If a response holds session credentials/PII, **never** make it shared-cacheable just to raise hit rates.
- Testing application `@Cacheable` over an upstream `no-store` must verify enforcement via **business policy** or explicit no-cache decisions—never expecting annotations to read HTTP headers automatically.

## 36. Typical production scenarios

### 36.1. "Why does the Java client keep calling the API even though max-age=3600?"

**Cause:** JDK HttpClient/RestClient/WebClient lack a default HTTP response cache, or RestClient uses an ordinary HttpClient backend without a caching layer.

**Fix:** adopt Apache `httpclient5-cache`/OkHttp `Cache` as appropriate or application `@Cacheable` with an explicit contract; verify via actual request counts at origin.

### 36.2. "Why is RestClient still slow even though the CDN is caching?"

**Cause:** response caching happens at the CDN; every client call still pays TCP/TLS/network round trips to the CDN, or JVM-side Caffeine/HTTP client caching isn't enabled. Measure per-hop latency, origin hit ratio, and client-side transport.

**Fix:** when business permits, cache immutable DTOs closer to the caller; never blindly raise TTLs on sensitive permission/state data.

### 36.3. "Why does a 304 response break the JSON decoder?"

**Cause:** the app sent `If-None-Match` manually via JDK/WebClient without saving the earlier body; 304 carries no representation body.

**Fix:** retain stored bodies alongside validator/identity keys and merge metadata, or use an HTTP caching client handling 304 automatically.

### 36.4. "Why aren't product prices updating even though upstream provides an ETag?"

**Cause:** a 10-minute Caffeine TTL sits outside a 30-second Apache HTTP cache TTL. For 10 minutes, the service answers from Caffeine and never touches the Apache cache/ETag.

**Fix:** designate one freshness owner or integrate app cache invalidation with HTTP validators; test end-to-end from business method to origin.

### 36.5. "Why did user B see user A's order?"

**Cause:** `@Cacheable(key="#orderId")` omitted tenant/user/authorization scope, or a shared HTTP cache wrongly reused a personalized response.

**Fix:** disable caching on sensitive resources, fix keys/authorization, purge leaked entries, inspect CDNs/proxies, audit every cache layer, and run data-leak incident response.

### 36.6. "Does Cache-Control: no-cache make every request download full JSON?"

**Misconception:** `no-cache` allows storage while mandating revalidation; if an ETag exists, the server can return **304** without a JSON body. Without validators or when representations constantly change, full downloads occur.

**Fix:** test conditional requests and 304 ratios; never replace `no-cache` with long `public max-age` if data needs per-request verification.

### 36.7. "Why does a newly created product keep returning 404?"

**Cause:** negative caching of 404 with an overly long TTL in CDN/OkHttp/application cache.

**Fix:** shrink negative TTLs, invalidate 404s on create events, and separate temporary not-found from permanent gone.

### 36.8. "Why do 500 concurrent requests hit the same key when TTL expires?"

**Cause:** cache stampede, synchronized expiry, and missing single-flight.

**Fix:** Caffeine loader coordination, proxy cache collapsing, bounded per-key refreshes, app cache TTL jitter, rate limiters/bulkheads. Never block a global lock on the Netty event loop.

### 36.9. "Mono.cache keeps repeating 503 errors for 60 seconds"

**Cause:** Reactor `Mono.cache(Duration)` caches error signals too for the TTL.

**Fix:** avoid caching transient errors; use per-signal TTL overloads or cache providers classifying errors. Never share a single `Mono` instance across users.

### 36.10. "Logout cleared SID, yet dashboard data still appears"

**Cause:** cookie jar/session state was cleared, yet cached DTOs remained in application/HTTP/proxy caches. Cookie expiry does not automatically invalidate representation caches.

**Fix:** session/authorization invalidation must purge/enforce short TTLs/`no-store` on personal data alongside server-side auth checks. Never just clear CookieStore and assume all state is gone.

## 37. Production readiness checklist

- [ ] Distinguished HTTP response caches, CDN/proxy caches, application caches, `Mono.cache`, and connection pools.
- [ ] Mapped all cache locations across the request path and each cache's owner.
- [ ] Explicitly classified which resources are cacheable and which must never be cached.
- [ ] For sensitive/user-specific content: `Cache-Control: private, no-store` and matching app storage policies.
- [ ] Never confused `no-cache` with `no-store`.
- [ ] Understood precedence across `max-age`, `s-maxage`, `Age`, `Date`, and `Expires`.
- [ ] Understood `ETag`/`Last-Modified`, `If-None-Match`/`If-Modified-Since`, and bodyless 304.
- [ ] Applied `Vary` for Accept/Language/Encoding and any required dimensions.
- [ ] Never relied on `Vary: Cookie` as the sole protection for shared user data.
- [ ] Never assumed `Set-Cookie` disables HTTP caching automatically.
- [ ] Enforced RFC 9111 `Authorization` shared-cache policies.
- [ ] App cache keys include verified tenant/user/scope/locale/version where needed.
- [ ] Never placed raw bearer tokens/SID cookies/PII in cache keys or labels.
- [ ] Selected version-accurate HTTP client caching: JDK has none by default; Apache uses dedicated module; OkHttp uses explicit `Cache`.
- [ ] Never assumed RestClient/WebClient cache responses by default.
- [ ] Attached Apache caching transport to the right RestClient request factory without SSL bundles/customizers overwriting it.
- [ ] OkHttp cache directory permissions, max size, lifecycle, and single owner properly managed.
- [ ] Private HTTP client caches never shared across multiple users for authenticated representations.
- [ ] Spring Cache/Caffeine/Redis TTLs/sizes/serialization/invalidation configured.
- [ ] Reactive `Mono.cache` tightly scoped per instance, never caching errors or pooled DataBuffers unboundedly.
- [ ] Spring reactive `@Cacheable` configured with appropriate providers/contexts/keys and tested.
- [ ] Post-write cache invalidation paired with transaction/version/outbox policies.
- [ ] Multi-pod caches have explicit consistency requirements and propagation.
- [ ] Implemented anti-stampede, bounded refreshes, app TTL jitter, and origin bulkheads.
- [ ] Never serve stale user permissions/financial state violating SLOs.
- [ ] Configured appropriate TTLs/invalidation for 404/410 negative caching.
- [ ] Safely handled 206/Range, large file streaming, and response size caps.
- [ ] Audited proxy/CDN/egress caches separately rather than equating network requests with origin requests.
- [ ] Added metrics for hits/misses/304/stales/evictions/network QPS, freshness, and invalidation lag.
- [ ] Scrubbed cache bodies, Authorization, Cookies, tokens, and arbitrary queries from logs.
- [ ] HTTP stub tests verify hit counts, 304, Vary, `no-store`, and authenticated isolation.
- [ ] Tested failovers, timeouts, refresh storms, and cache backend outages.
- [ ] Prior to deploy, verified startup/dependency profiles activate the right providers and policies.

## 38. Self-check questions and hands-on exercises

1. How do HTTP caches and application caches differ in stored content, cache keys, and TTLs?
2. Why does `Cache-Control: max-age=60` not cause Java 17 JDK HttpClient to cache automatically?
3. Does `java.net.ResponseCache` automatically apply to `java.net.http.HttpClient`?
4. Does a `Set-Cookie` response cause shared caches to skip caching automatically under the RFC?
5. Distinguish `private`, `no-cache`, and `no-store` with examples.
6. Which audience/cache type distinguishes `s-maxage` from `max-age`?
7. If a CDN returns `Age: 90` on `max-age=120`, roughly how much freshness remains?
8. Why do `ETag` and `If-None-Match` reduce bytes without necessarily reducing request counts?
9. When receiving `304` with a raw JDK client, where does the application retrieve the JSON body?
10. How do strong ETags and weak ETags differ when used with `If-Match` vs. `If-None-Match`?
11. What does `Vary: Accept-Language` instruct a cache to do?
12. Does `Vary: *` mean "match every request"?
13. When a request contains `Authorization`, what restriction does RFC 9111 place on **shared caches**?
14. Is a single shared HTTP private cache inside a Java multi-tenant service genuinely private per user?
15. Why is Cookie/Set-Cookie expiry not equivalent to HTTP cache freshness?
16. Can a 404 be cached? What happens when the product is created moments later?
17. Under what conditions can a POST response be cached per the HTTP spec? Do implementations always support it?
18. Which dependency/module does Apache HC5 require to cache HTTP responses automatically?
19. In Spring RestClient, why is ordinary `HttpClients.createDefault()` different from `CachingHttpClients`?
20. How can applying an SSL bundle/custom request factory affect a caching transport?
21. What is needed to enable OkHttp's disk cache, and why must response bodies be consumed/closed?
22. How do OkHttp's `response.cacheResponse()` and `networkResponse()` help during testing?
23. How does WebClient `Mono.cache(Duration)` differ from an HTTP RFC cache regarding TTL, errors, and instance scope?
24. Why does `Mono.defer` not create a cache automatically?
25. Does `@Cacheable` automatically obey upstream `no-store` or `ETag`?
26. Why is `@Cacheable(key="#productId")` dangerous for tenant-specific pricing?
27. How do Caffeine `expireAfterWrite` and `expireAfterAccess` differ?
28. Does a shared Redis cache automatically deliver strong consistency between DB commits and cache invalidation?
29. Why might `@CacheEvict` fail to run on self-invocation?
30. When a partner updates a product and the invalidation event arrives late, what version/TTL policies help?
31. Why can 100 pods sharing a TTL cause a refresh stampede?
32. Why might a 99% cache hit rate indicate stale data?
33. With upload/download streaming, why shouldn't raw pooled `DataBuffer`s be cached?
34. Propose how to test `304`, `Vary`, and `no-store` with MockWebServer.
35. Design a catalog client with a 30s public product cache and `no-store` on personalized pricing APIs.
36. Outline cache policies for a Redis outage: where is fail-open valid vs. requiring fail-closed?
37. Trace every cache layer from user -> API gateway -> integration worker -> partner, stating effective TTLs.
38. Propose a cache key and invalidation plan for a search endpoint varying by tenant, currency, locale, sort, and page.

## 39. References

- **RFC 9111 — HTTP Caching:** requirements for storage/reuse, freshness, validation, Vary, Authorization, Age, and Cache-Control directives. https://www.rfc-editor.org/rfc/rfc9111
- **RFC 9110 — HTTP Semantics:** ETag, Last-Modified, conditional requests, 304/206, POST caching, and unsafe methods. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 5861 — HTTP Cache-Control Extensions for Stale Content:** `stale-while-revalidate` and `stale-if-error`. https://www.rfc-editor.org/rfc/rfc5861
- **RFC 6265 — HTTP State Management:** Cookie/Set-Cookie and how cookie expiry differs from HTTP caching. https://www.rfc-editor.org/rfc/rfc6265
- **MDN — HTTP caching:** private/shared caching, revalidation, and examples. https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching
- **Java SE 17 — HttpClient.Builder Javadoc:** API lacking a built-in HTTP cache builder. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html
- **Java SE 17 — HttpRequest.Builder:** request headers/`If-None-Match`. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Java SE 17 — ResponseCache:** URLConnection response caching API, not a default `java.net.http` client cache. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/ResponseCache.html
- **Apache HttpClient 5.6 — CachingHttpClients:** in-memory/file-bound HTTP response caches and builders. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5-cache/apidocs/org/apache/hc/client5/http/impl/cache/CachingHttpClients.html
- **Apache HttpClient 5.6 — CachingHttpClientBuilder:** `CacheConfig`, storage, cache directory. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5-cache/apidocs/org/apache/hc/client5/http/impl/cache/CachingHttpClientBuilder.html
- **Apache HttpClient 5.6 — CacheConfig:** HTTP cache options and limits. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5-cache/apidocs/org/apache/hc/client5/http/impl/cache/CacheConfig.html
- **Spring Framework — Rest Clients:** request factories and HTTP client integrations. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** reactive HTTP exchanges and response handling. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Spring Framework — Cache Abstraction:** `@Cacheable`, `@CacheEvict`, `@CachePut`, keys, sync, and reactive caveats. https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html
- **Spring Boot 3.5 — Caching:** provider selection, Caffeine, Redis, and cache configuration. https://docs.spring.io/spring-boot/3.5/reference/io/caching.html
- **Project Reactor — Mono Javadoc:** `cache(Duration)`, error/empty caching, hot signals, cancellation semantics. https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html
- **Caffeine — User Guide:** loading, expiration, eviction, refresh, statistics. https://github.com/ben-manes/caffeine/wiki
- **OkHttp — Caching:** disk `Cache`, `Cache-Control`, revalidation, `cacheResponse`/`networkResponse`. https://square.github.io/okhttp/features/caching/
- **OkHttp — Cache Javadoc:** size/hits and disk journal lifecycle. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-cache/
- **OWASP — Session Management Cheat Sheet:** cookie/session protections and privacy. https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- **OWASP — Web Cache Deception / Cache Poisoning (research context):** combining cache key normalization, authentication, and `no-store` policies. https://owasp.org/www-community/attacks/Cache_Poisoning

**Remember:** An **HTTP cache** reuses *HTTP response representations* per `Cache-Control`, `Age`, `Vary`, `ETag`/`Last-Modified`, and HTTP status/method semantics. An **application cache** stores *DTOs/business results* governed by code/provider keys, TTLs, authorization, and invalidation; it **does not automatically obey RFC 9111**. JDK HttpClient, Spring RestClient, and WebClient **have no default general HTTP response caching**; Apache requires `httpclient5-cache`, OkHttp requires explicit `Cache`, and Reactor `Mono.cache` only memoizes signals. Before enabling any cache, define **which data may be stored, exact identity/tenant scopes, freshness bounds, cache keys, invalidation, and which layers actually cache** — otherwise a fast cache can serve wrong data or leak sensitive information.
