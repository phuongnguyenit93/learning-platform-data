# Serving Stale Data with stale-while-revalidate and stale-if-error

## 1. Scenario: Cache Expired Yet Users Are Still Waiting

Suppose a public API returns the product catalog on the homepage. The response was previously cached in a CDN, edge proxy, or browser. After 60 seconds, the response is no longer considered *fresh*. If every request past that mark waits for the application to query the database, caching can introduce two issues:

- **Latency spikes:** the first request after TTL waits for origin to reload the content.
- **Cache stampede:** thousands of concurrent requests can reload the same resource simultaneously, overloading origin.

One solution is **conditionally permitting stale cache responses** for a short window while refreshing in the background or when origin fails. HTTP provides two common response directives:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=600
ETag: "catalog-v43"
Vary: Accept-Language
```

Core meaning:

- `max-age=60`: the response is considered fresh for roughly 60 seconds of HTTP age.
- `stale-while-revalidate=30`: the cache may serve the stale copy for the **next 30 seconds** while triggering background revalidation per policy/support.
- `stale-if-error=600`: if an eligible error occurs while revalidating or fetching, the cache may serve the old copy for **up to 600 seconds after freshness ends**.

These windows do not stack sequentially into `60 + 30 + 600`. They are **two stale-use allowances under different conditions**, both measured from when the response becomes stale. This lesson explains the exact timeline later.

This content belongs to the **HTTP Caching** chapter of the **DATA_CACHING** module: designing caches to cut latency and source load while controlling correctness, freshness, and capacity; practicing TTLs, invalidation, stampede prevention, and distributed caching; applying Caffeine, Redis, and Spring Cache; and measuring operational effectiveness. Here the focus is **HTTP caching across browsers/CDNs/reverse proxies** and coordinating the application layer without confusing these two HTTP directives with Redis TTL APIs.

After this lesson, you should be able to:

1. Distinguish **fresh**, **stale**, revalidation, response age, and cache retention.
2. Accurately compute `max-age`, `stale-while-revalidate`, `stale-if-error` windows and stale-serving conditions.
3. Understand `ETag`, `If-None-Match`, `304 Not Modified`, and replacing entries after `200 OK`.
4. Choose policies for public/private resources considering `Vary`, `Authorization`, `no-store`, and data risk levels.
5. Implement HTTP headers in Spring and application models with Caffeine/Redis enforcing stale limits, load concurrency, and source error handling.
6. Test timing, network errors, 5xx, cache stampedes, cache eviction, revision updates, and measure operational effectiveness.

## 2. Different Cache Tiers: Who Serves the Stale Copy?

```mermaid
flowchart LR
    U["Browser"] --> CDN["CDN / reverse proxy"]
    CDN --> API["Spring Boot origin"]
    API --> L1["Caffeine L1"]
    API --> L2["Redis L2"]
    API --> DB["Database / source"]
    L1 -. "miss" .-> L2
    L2 -. "miss" .-> DB
```

Two concepts must be kept distinct:

**HTTP caching:** a browser or shared cache inspects HTTP response headers to decide whether to reuse a response, when to revalidate, and when stale may be served. `stale-while-revalidate` and `stale-if-error` are **HTTP `Cache-Control` response directives**, honored by caches depending on support and policy.

**Application caching:** a Spring service can use Caffeine L1 or Redis L2 to cache DTOs/data snapshots. These caches **do not natively parse** HTTP response `Cache-Control` strings. Applications wanting SWR/SIE behavior at the data layer must explicitly build **soft expiry, hard stale limits, background refreshes, and fallbacks**.

Never see a browser return `Age: 75` and assume Redis has a 75-second key TTL: HTTP age and Redis expiration are different measurements. Nor does adding `@Cacheable` enable SWR across CDNs.

### 2.1. Who Owns the Data?

| Tier | Cached artifact | Freshness control | Notes |
| --- | --- | --- | --- |
| Browser/private cache | HTTP response by URL and matching criteria | `Cache-Control`, `Age`, validators | Depends on browser and request cache mode |
| CDN/shared HTTP cache | Response shared across clients | Headers + CDN policy | Must avoid sharing private responses |
| Reverse proxy HTTP | Response from upstream | HTTP caching semantics + proxy config | SWR/SIE support varies by product/version |
| Caffeine JVM | Java object/snapshot | Expiration/refresh API or service logic | Per-pod isolated copy |
| Redis L2 | Bytes/objects by key | Redis TTL and application policy | Replication/failover can lag |
| Database | Authoritative records | Transactions, revisions, business rules | Not a cache |

**A directive works only if the receiving tier supports it and is configured accordingly.** If a CDN ignores `stale-while-revalidate`, the header remains valid HTTP yet no edge background refresh happens.

## 3. Freshness, Staleness, and Entry Retention Are Three Concepts

A cached response does not stay *fresh* for as long as it remains in RAM/disk. In HTTP:

- **Fresh:** response age has not exceeded its computed freshness lifetime.
- **Stale:** response is no longer fresh; reusable only when cache protocols and directives allow.
- **Evicted/absent:** response is gone from cache. Nothing remains to serve stale, even if `stale-if-error` is theoretically still active.

To serve stale, a cache **must retain the old copy** past freshness expiration. If a backend deletes entries right at soft TTL expiry, SWR/SIE exists on paper only with no value left to serve.

For example, a response with 60-second freshness may be retained longer internally to serve while stale under eligible conditions. However, **not every HTTP cache promises to keep entries through the entire stale window**: capacity eviction or policy may drop them earlier.

### 3.1. HTTP Age Is Not Simply Time Since Writing to Redis

HTTP caches model **`Age`** from when a response was created/received and transit time across hops. Example:

```http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 03:00:00 GMT
Age: 20
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

When a cache receives a response already carrying `Age: 20`, it must not grant a fresh **60 seconds** from arrival. Roughly 40 seconds of freshness remain absent other adjustments. The HTTP protocol defines exact `current_age` math using `Date`, `Age`, and resident time; this example simplifies for clarity.

### 3.2. Mental Formula

Let:

- `F`: valid HTTP response freshness lifetime, e.g., 60 seconds.
- `A`: response's `current_age`, computed per HTTP cache algorithm.
- `SWR`: seconds stale serving is allowed while revalidating.
- `SIE`: seconds stale serving is allowed on eligible errors.

```text
Fresh:                      A < F
Stale:                      A >= F
SWR window:                 F <= A < F + SWR
SIE window on error:        F <= A < F + SIE
Past both windows:          A >= F + max(SWR, SIE)
                            => no stale authority from these two directives.
```

This is a **simplified age model**, not a substitute for full HTTP freshness/revalidation rules, directive precedence, or specific cache policies. Exact boundary comparisons at expiration depend on rounding; in tests, avoid asserting exact milliseconds right on boundaries without matching your cache's algorithm.

## 4. `stale-while-revalidate`: Reducing User Wait Time

A request arriving when the response is stale yet inside the SWR window can:

1. Receive the stale response **immediately** from the HTTP cache.
2. Trigger or join a **background revalidation** to update the cached response.
3. Serve the refreshed response to subsequent requests if revalidation succeeds.

```mermaid
sequenceDiagram
    participant C as Browser/client
    participant E as HTTP cache/CDN
    participant O as Spring origin
    C->>E: GET /catalog (Age > max-age)
    Note over E: Stale yet within SWR window
    E-->>C: 200 with old body, Age shows age
    E->>O: Background conditional GET + If-None-Match
    O-->>E: 304 Not Modified or 200 new content
    Note over E: Update metadata or replace cached response
    C->>E: Subsequent GET /catalog
    E-->>C: Revalidated response if succeeded
```

Main advantage: the first post-expiration request **avoids adding DB/origin latency** to perceived latency when the cache allows stale serving. However, that request's response may be old.

### 4.1. SWR Is Not a Cron Job

A common misconception: `stale-while-revalidate=30` means "auto-reload every 30 seconds." **False.** SWR is **permission to serve stale while revalidation runs**, usually triggered by an incoming request while stale.

If **zero requests arrive** during the SWR window, caches are not required to proactively run a background task ahead of time. The first request arriving after SWR expires generally follows the normal path (waiting for revalidation or another eligible fallback).

### 4.2. Not Every Client Understands SWR Identically

CDNs, reverse proxies, browsers, and Service Workers may:

- Lack support for the directive;
- Use custom caching/revalidation modes;
- Coalesce same-key revalidations, or not;
- Keep stale entries only while capacity permits;
- Apply request cache directives/authorization under their own rules.

**Never promise fixed latency from a response header alone.** Verify through your real cache using origin logs, response `Age`, and `Cache-Status` if emitted.

## 5. `stale-if-error`: Availability When Origin Fails

`stale-if-error` permits caches to serve stale responses **on eligible errors** instead of surfacing errors directly to users, while still within the permitted window.

Typical error cases considered:

- Origin temporarily unreachable;
- DNS/network/connection failures or origin timeouts, per cache policy;
- HTTP 500/502/503/504 or server errors recognized as eligible by the cache.

```mermaid
sequenceDiagram
    participant U as Client
    participant E as CDN/cache
    participant O as Spring origin
    U->>E: GET /catalog
    Note over E: Cached response stale, SIE still valid
    E->>O: Revalidation / fetch
    O-->>E: 503 Service Unavailable
    E-->>U: 200 stale cached body (if permitted)
    Note over E: Record stale-if-error fallback
```

**SIE differs from SWR:** SIE does not guarantee an immediate response upfront. When the cache must attempt origin first to discover an error, users may wait until origin errors/times out before receiving stale data. Thus SIE boosts **availability** during outages yet can still impact p95/p99 if origin timeouts are long.

### 5.1. Never Mask Valid Business Statuses as Server Errors

A fresh `404 Not Found`, `410 Gone`, or authorization `403 Forbidden` may be **valid current business state**, not an origin outage. Never serve a stale `200 OK` over a fresh 4xx unless a carefully vetted contract and standard/cache policy specifically permit it.

Especially when content is deleted or access revoked, serving stale exposes unauthorized content.

### 5.2. Stale Fallbacks Must Not Hide Source Errors in Monitoring

If origin returns `503` while the CDN serves stale `200`s, a dashboard looking only at client status shows 100% success while origin is down.

Measure separately:

```text
edge_client_2xx_rate         // user-facing availability
origin_5xx_rate              // true source errors
stale_if_error_served_total  // old copies served due to errors
stale_age_seconds            // age of stale copies served to users
origin_revalidation_timeout  // timeouts on revalidation path
```

These are **suggested metric names**, not guaranteed built-in exports across all CDNs/HTTP caches.

## 6. Timeline When Both Directives Are Used Together

Suppose a response is cached starting at `current_age = 0` with:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=600
```

```text
Response age A (seconds):

0                    60          90                          660
|--------------------|-----------|----------------------------|
        FRESH          SWR         SIE eligible only on fitting error
                       window      (if response retained and permitted)

0 <= A < 60:       fresh => can return immediately without origin.
60 <= A < 90:      stale => can return immediately and revalidate in background (SWR).
90 <= A < 660:     stale => outside SWR, yet SIE eligible on error.
A >= 660:          both stale windows expired => no stale reuse from these two.
```

**SIE starts when freshness ends, not at the end of SWR.** Thus `stale-if-error=600` permits stale until `60 + 600 = 660` seconds of `current_age`, not `60 + 30 + 600 = 690`.

### 6.1. Decision Table by Age and Origin Health

| Age | State | Typical decision |
| ---: | --- | --- |
| 20 s | Fresh | Serve cached response per policy; no origin call needed |
| 75 s | Stale, inside SWR | May serve stale immediately while revalidating |
| 75 s | Origin error | May serve stale under SWR/SIE when conditions permit |
| 110 s | Stale, outside SWR | Usually waits for revalidation; on origin error, SIE may apply |
| 500 s | Origin 503 | May use `stale-if-error` if entry remains and directive valid |
| 500 s | Origin returns fresh 200 | Never mask fresh response with stale; update cache |
| 700 s | Origin 503 | Cannot serve stale based solely on these two windows |

**This table does not replace cache implementation policies.** A shared cache may evict the entry before 500 seconds or clamp stale limits lower, leaving no copy for fallback.

### 6.2. Measure Age Instead of Subtracting Wall-Clock Times Arbitrarily

HTTP computes `current_age`; a response traversing multiple proxies may already be "aged" upon entering the final cache. When implementing similar behavior in an application's data layer, use normalized `loadedAt` or `validUntil` plus clock-skew/monotonic-time handling; never infer from `Redis TTL` that the body was read from the DB exactly N seconds ago.

## 7. Revalidation with `ETag` and `304 Not Modified`

SWR/SIE works better when origin supports **conditional requests**. A response with an ETag:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=600
ETag: "catalog-v43"
Vary: Accept-Language

{"revision":43,"items":[...]}
```

When stale, the cache can send:

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v43"
Accept-Language: vi-VN
```

If the representation has not changed:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v43"
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=600
Vary: Accept-Language
```

The cache **need not re-download the body**: it updates relevant metadata per HTTP rules and serves the stored body with refreshed freshness. If the representation changed, origin returns `200 OK` with the new body/ETag and the cache replaces the entry.

### 7.1. ETag Is a Validator, Not a TTL

ETag determines whether a representation changed. It **never specifies how long an entry stays fresh**. Freshness remains governed by `Cache-Control`, `Expires`, and corresponding HTTP rules.

A reliable ETag must reflect the actual cached representation. If the body changes by `Accept-Language`, ETag/`Vary` must let caches separate variants. If a service emits different JSON per user permission, never issue a "system-wide" ETag that turns private variants into public cache entries.

### 7.2. `Last-Modified` Is Another Validator

Without ETags, `Last-Modified` and `If-Modified-Since` can work, though time resolution and composite update tracking can lag behind reliable version validators. Never use cache load timestamp `loadedAt` as `Last-Modified` unless it reflects when the resource actually changed.

### 7.3. `304` Is Not an Error Response

`304 Not Modified` means **the conditional request succeeded and the representation is unchanged**. Never count it in origin error rates or trigger `stale-if-error` like a 5xx. When updating cached responses after `304`, caches must follow HTTP metadata/revalidation rules rather than discarding critical headers.

## 8. Conflicting Directives or Cases Requiring Extra Caution

Having `stale-while-revalidate` does not mean caches may serve stale unconditionally. Other directives can impose stricter rules:

| Directive/attribute | Effect | Rule |
| --- | --- | --- |
| `no-store` | Prohibits storing responses per HTTP caching | Never design SWR/SIE on non-storable responses |
| `no-cache` | Stored response requires revalidation before reuse per rules | Avoid assuming stale serving without verification |
| `must-revalidate` | Strict requirement once response is stale | Never mix carelessly with SWR/SIE; verify standard/real cache interaction |
| `proxy-revalidate` | Revalidation constraint for shared caches | Never assume shared CDNs may freely serve stale |
| `private` | Shared caches must not store as public responses | If cached in browsers, still evaluate sensitivity and freshness |
| `s-maxage` | Freshness lifetime for shared caches | May differ from browser `max-age`; compute stale windows per tier |
| `Vary` | Reuse only for requests matching listed fields | Never serve `vi-VN` to `en-US` when representations differ |
| `Authorization`/`Set-Cookie` | Special shared-cache rules and personalization risks | Never mark private data `public` just for CDN hits |

**Avoid combining `must-revalidate` or `no-cache` with expectations of serving stale** without verifying exact semantics and system support. When business forbids ever serving stale, align directives and application policies with that rule instead of enabling both SWR and anti-stale directives.

### 8.1. Do Not Apply SWR/SIE to Every Endpoint

Examples generally **unsuitable for unverified stale serving**:

- Recently revoked access permissions; responses containing another caller's personal data.
- Checkout prices, balances, limits, or payment states requiring live guarantees.
- Security alerts, access-control decisions, or compliance metadata.
- `404`/`410` deletions that must take effect immediately.

Examples often **suitable for consideration** within a business stale budget:

- Public article catalogs, footers, rarely changing UI config.
- Aggregated statistics with an explicit "last updated" timestamp.
- Public product info pages tolerating a few minutes of staleness, provided **cached prices are never used for checkout commits**.

## 9. `max-age` and `s-maxage`: Browser and CDN Can Have Different Windows

`max-age` governs response freshness under general cache policies; `s-maxage` sets a separate freshness lifetime for **shared caches** like CDNs. Example:

```http
Cache-Control: public, max-age=0, s-maxage=120, stale-while-revalidate=30, stale-if-error=300
ETag: "public-home-v17"
```

For a **shared cache honoring `s-maxage`**, freshness lifetime can be 120 seconds, followed by SWR up to 150 seconds and SIE up to 420 seconds of `current_age`. For **private caches/browsers**, `max-age=0` gives zero freshness window; stale usage and revalidation follow directives supported at that tier.

```text
CDN:     fresh 0–120s; SWR 120–150s; SIE up to 420s on error
Browser: fresh lifetime = 0s; obeys request/response rules
```

This is a **per-tier planning model**, not a guarantee of browser/CDN behavior for a specific product. Some CDNs have custom TTL overrides, bypasses, and stale-on-error rules; you can separate `Surrogate-Control` or vendor-specific headers where needed, yet always test the exact product.

### 9.1. Never Use `s-maxage` to "Fix" Personalized APIs

If responses vary by user/tenant/role while the CDN lacks proper partitioning and authorization, `public`/`s-maxage` causes shared caches to expose one user's data to others.

A **genuinely public** catalog can use shared caching; a cart or order generally needs `private` or `no-store` per contract plus origin auth/authorization. HTTP headers do not replace permission checks.

## 10. `Vary` and Cache Keys: Stale Must Never Pick the Wrong Variant

Suppose the same URL `/catalog` returns two languages:

```http
GET /catalog HTTP/1.1
Accept-Language: vi-VN
```

and:

```http
GET /catalog HTTP/1.1
Accept-Language: en-US
```

If responses vary by that header, origin should declare the selection criterion:

```http
Vary: Accept-Language
```

Shared HTTP caches must evaluate `Vary` per reuse rules rather than carelessly serving Vietnamese bodies to English requests. Conversely, listing too many fields in `Vary` **explodes variants**, lowers hit rates, and increases edge cost.

### 10.1. Vary Differs from Caffeine and Redis Keys

`Vary` operates at the **HTTP representation layer**. Spring `@Cacheable(key="#sku")` in a service **does not automatically include language**, even if the HTTP response emits `Vary: Accept-Language`. If the service DTO also depends on locale, application cache keys must include the **canonicalized locale**:

```java
@Cacheable(
    cacheNames = "catalogTranslationsV2",
    key = "#p0 + ':' + #p1"
)
public CatalogSnapshot getCatalog(
        String tenantId, String canonicalLanguageTag) {
    return repository.loadCatalog(tenantId, canonicalLanguageTag);
}
```

This is only a data-cache illustration; use delimiter-safe key encoding when inputs aren't pre-validated. `Vary` protects HTTP variants, whereas `KeyGenerator`/SpEL protects variants in application caches.

### 10.2. Avoid Cardinality Explosion from `Accept-Language`

Headers can be long and varied:

```text
vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7
vi-VN,vi;q=0.8,en-US;q=0.6
```

If origin supports only two languages, normalize inputs to `vi-VN`/`en-US` and use canonical URL/edge key namespaces. However, **never normalize values only at origin while forgetting HTTP caches key by raw `Vary` request headers**: align routing and cache policies across both and verify on the real CDN.

## 11. Configuring HTTP Headers in Spring Boot

Response `Cache-Control` is HTTP metadata. In Spring MVC, headers can be set explicitly at the controller/service boundary. Public catalog example:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class PublicCatalogController {
    private static final String PUBLIC_CACHE_POLICY =
        "public, max-age=60, stale-while-revalidate=30, " +
        "stale-if-error=600";

    private final CatalogService catalogService;

    public PublicCatalogController(CatalogService catalogService) {
        this.catalogService = catalogService;
    }

    @GetMapping(
        value = "/public/catalog",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<CatalogSnapshot> catalog(
            @RequestHeader(
                value = HttpHeaders.ACCEPT_LANGUAGE,
                defaultValue = "vi-VN") String acceptLanguage) {

        String localeTag =
            catalogService.resolveAllowedLocale(acceptLanguage);
        CatalogSnapshot snapshot =
            catalogService.loadPublishedCatalog(localeTag);

        // ETag identifies the representation, not merely load timestamp.
        String etag = "catalog-" + localeTag + "-" +
            snapshot.dataRevision();

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, PUBLIC_CACHE_POLICY)
            .header(HttpHeaders.VARY, HttpHeaders.ACCEPT_LANGUAGE)
            .eTag(etag)
            .body(snapshot);
    }
}
```

`CatalogService`, `CatalogSnapshot`, and domain methods are not defined in the snippet. `resolveAllowedLocale` must map/validate the header onto supported languages, and `loadPublishedCatalog` must return only **public, shareable data**. The code illustrates emitting headers; it **does not optimize `If-None-Match` into `304`** and does not create a CDN or background refresh job.

### 11.1. Adding Conditional GET to Reduce Body Load

Spring pseudo-flow:

```text
GET /public/catalog + If-None-Match: "catalog-vi-VN-43"
  -> Determine current revision of matching representation.
  -> If request validator matches:
       return 304 Not Modified with appropriate metadata.
     Else:
       load new representation and return 200 + body + ETag.
```

Spring MVC provides helpers like `WebRequest.checkNotModified` to handle conditional requests per framework semantics. When using it, test `If-None-Match`, `Vary` variants, `304` headers, weak validators, and HTTP precondition precedence; **never** just call `String.equals` on the raw header, as `If-None-Match` can hold tag lists and special matching rules.

For ETag validation to genuinely offload the source, origin needs a way to fetch **revision/metadata more cheaply than building the full body**. If generating the ETag requires querying/computing the entire payload before returning `304`, it saves response bandwidth yet does not cut backend work.

### 11.2. Private Endpoints

```http
Cache-Control: private, no-store
```

This intentionally expresses a **non-storage** decision for sensitive resources; combining `private` and `no-store` is slightly redundant yet unmistakable in intent. Never copy the catalog's public `stale-if-error` onto payment profiles or permission data. Less sensitive personal data can use other private caching policies once threat models and permission-change timing are analyzed.

## 12. HTTP Headers Do Not Automatically Enable SWR in Redis or Caffeine

Suppose a service uses:

```java
@Cacheable(cacheNames = "catalog", key = "#localeTag")
public CatalogSnapshot catalog(String localeTag) {
    return repository.load(localeTag);
}
```

With Caffeine configured as `expireAfterWrite(60s)`, entries normally **cannot be read after expiry** via standard lookups. A controller emitting `stale-while-revalidate=30` does not make `@Cacheable` return expired DTOs.

Similarly, Redis `SET key value EX 60` expires the key after 60 seconds; if the application wants 10 minutes of stale retention for **`stale-if-error` in the data cache**, it must maintain a **physical retention policy longer than freshness** and separate serving conditions.

### 12.1. Designing Soft TTL and Hard Retention

```text
CacheEntry {
    payload
    dataRevision
    loadedAt
    freshUntil             = loadedAt + 60s
    swrUntil               = freshUntil + 30s
    staleIfErrorUntil      = freshUntil + 600s
}

Physical retention:
    keep entry at least until staleIfErrorUntil if policy permits;
    may evict earlier for capacity, yet never serve past hard limit.
```

In Redis, physical TTL can be set around `60 + 600` seconds plus a safety margin, yet **remaining in Redis does not mean the entry is fresh**. In Caffeine, entries can be kept with a longer physical expiration while the service explicitly checks `freshUntil`/`swrUntil`/`staleIfErrorUntil`. Update these timestamps only upon valid loads/verifications—never extend them simply because a stale read hit.

### 12.2. Warning: Two Independent TTL Sets Complicate Operations

```text
HTTP CDN freshness 60s
Application data cache freshness 300s
DB data revision changes at t=100s
```

When the CDN revalidates at t=120s, origin can return stale data from Caffeine/Redis still deemed fresh for 300s, and the CDN grants another `max-age=60` cycle. Thus successful HTTP revalidation **does not prove the latest DB data was read**.

Define an **end-to-end staleness budget** rather than adding per-layer TTLs and hoping freshness meets the SLO.

## 13. Caffeine `refreshAfterWrite` vs. HTTP SWR: Similar Goal, Different Guarantees

Caffeine provides `refreshAfterWrite` on `LoadingCache`/`AsyncLoadingCache`, which is a **Java cache refresh mechanism**, not HTTP `Cache-Control` parsing.

Example:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, CatalogSnapshot> catalog = Caffeine.newBuilder()
    .maximumSize(5_000)
    .refreshAfterWrite(Duration.ofSeconds(60))
    .expireAfterWrite(Duration.ofMinutes(12))
    .recordStats()
    .build(localeTag ->
        repository.loadWithTimeout(localeTag));
```

Here an entry reaching 60 seconds can be **refreshed upon access**, returning the old value in some cases while reloading. Yet this **does not automatically enforce a 30-second HTTP SWR or 600-second SIE bound**:

- `refreshAfterWrite` is not a periodic timer refreshing unaccessed keys.
- If refresh fails, Caffeine can retain the old value per policy without automatically enforcing a business `maxStaleAge`.
- `expireAfterWrite` is a separate eviction policy, not a 60-second soft expiry.
- Does not generate HTTP `Age`/`ETag`/`Vary`.
- If sources lag or disconnect, track refresh failures, value age, and stale serve counts.

To enforce "at most 10 minutes stale" as a **hard rule**, the service must inspect true age/version and reject values past budget even while Caffeine still holds the object.

## 14. Redis TTLs and Retaining Stale Copies Across Outages

Redis can act as a shared L2 cache across pods; one design stores:

```json
{
  "schemaVersion": 3,
  "dataRevision": 43,
  "loadedAt": "2026-12-05T03:00:00Z",
  "payload": {
    "locale": "vi-VN",
    "categories": ["Sách", "Điện tử"]
  }
}
```

Keys have longer physical retention than freshness; every reader classifies state by time and version:

```text
FRESH             -> use immediately
STALE_IN_SWR      -> may use, trigger async refresh
STALE_IN_SIE      -> use only after confirming eligible origin/source error
TOO_OLD           -> never use even if Redis GET returns payload
WRONG_REVISION    -> never use if minRevision/generation not met
MISSING           -> load source if quota allows
```

When a refresh loader succeeds, overwrite the entry with the new `loadedAt`/revision and physical TTL. **Never update `loadedAt` merely because a request served stale**—that creates "permanent staleness" during extended source outages.

### 14.1. Redis Replication/Failover Can Prolong Staleness

A promoted replica can hold an older version than the failed primary. In Redis data caches, checking `loadedAt` alone cannot detect that the DB committed a new revision if an invalidation event was missed. Where regressive writes must be prevented, use **versioning/fencing** and authoritative source read paths.

### 14.2. Never Mass-Clear Redis L2 Right When Origin Fails

During an outage, stale cache entries may be the **last line of defense** keeping public pages up. If deploy automation runs `FLUSHALL` or wipes a whole region right as origin fails, SIE has no old bodies left to serve. Manage namespaces, per-key invalidation, and controlled rollbacks.

## 15. Choosing Policies by Data Type and Business "Stale Budget"

| Data | Does SWR/SIE fit? | Notes |
| --- | --- | --- |
| Public content catalogs | Often yes | Tens of seconds stale during refresh; minutes on outage if contracted |
| Rapidly updated news/aggregations | Possible, short stale window | Explicit updated timestamp and freshness bounds needed |
| Versioned images/assets | Usually long/immutable caching instead of short SWR | Change URL by hash when content changes |
| Public product recommendations | Possibly | Fallback reducing recommendation-service load |
| Reference prices | Must separate from transactional prices | Checkout step must verify source |
| Stock availability | Business-dependent | Display may lag; reservations must never rely solely on it |
| Private user profiles | Extreme caution | Never shared public caches; check permissions/cookies and TTLs |
| Access permissions / token revocation | Usually inappropriate | Fail closed or check authoritative source |
| Balances / completed payments | Never use stale for transaction decisions | Correctness takes top priority |

A good rule is setting two distinct bounds:

1. **Normal freshness budget:** maximum age while all systems are healthy.
2. **Degraded stale budget:** maximum age **during source errors** accepted by the business.

Never set `stale-if-error=86400` across all APIs just to "always return 200." One day of staleness may be harmless on a footer yet catastrophic on prices, permissions, or incident notices.

## 16. Extended Source Failures: When Must Stale Serving Stop?

A system transitions through phases:

```mermaid
flowchart TD
    A["HTTP/data cache has entry"] --> B{"Fresh?"}
    B -->|Yes| C["Serve fresh"]
    B -->|No| D{"Inside SWR?"}
    D -->|Yes| E["Serve stale; schedule bounded revalidate"]
    D -->|No| F["Await revalidation/load within deadline"]
    F --> G{"Source?"}
    G -->|304/200 success| H["Update cache; return valid response"]
    G -->|Eligible error| I{"Inside SIE & stale valid?"}
    I -->|Yes| J["Serve stale-if-error, emit telemetry"]
    I -->|No| K["Return 503/degraded per contract"]
    F --> L{"Client deadline expired?"}
    L -->|Yes| M["Do not wait indefinitely"]
```

**Serving stale forever is a separate business decision**, never inferred from two time-bounded HTTP directives. Once `SIE` expires or the stale copy becomes invalid (wrong tenant, stale revision, explicit revocation), the service must **return an error/degraded response**—or an approved alternative fallback—rather than resetting `loadedAt` to keep legitimizing old data.

### 16.1. Revalidation Timeouts Must Fit Inside Total Deadlines

If the client deadline is 500 ms yet origin fetch timeout is 2 seconds, waiting the full 2 seconds before SIE returns stale blows client p99. Configure:

- Connect/read/request timeouts on HTTP/JDBC clients;
- Separate budgets for background refresh/revalidation vs. user-facing requests;
- Circuit breakers and concurrent-request limits toward origin;
- Avoid compounding retries across multiple tiers simultaneously;
- Stale fallback only while within hard budgets and business-approved.

For CDNs, those timeouts and fallback behaviors live in CDN/proxy settings, not Java controller code.

## 17. Concurrent Refreshes: Preventing Cache Stampedes When Many Requests Hit One Key

SWR reduces latency **only when revalidations are coalesced**. If a million requests all see a freshly stale response and each spawns a background fetch, "background" refreshes still crush origin.

```text
10,000 req/s to /catalog
Age just passed max-age=60

Bad design:
  10,000 requests receive stale
  10,000 background fetches hit origin
  Origin overloads, refreshes keep failing

Better design:
  Requests receive stale per policy
  Same resource/variant collapses into few revalidation flights
  Loaders have concurrency + rate limits and deadlines
```

### 17.1. Per-Key Single-Flight

A *flight* is an in-progress refresh task for a specific key. When another request for the same key arrives:

- If a flight already exists, do not spawn another loader.
- Inside the SWR window, serve stale per policy without waiting on the flight.
- Outside SWR, wait on the flight if deadline permits, or take the SIE/error branch.
- When the flight finishes, clean up the registry entry for that exact key/future without deleting a newer replacement flight.

```mermaid
flowchart TD
    A["Request for key K, stale in SWR"] --> B{"In-flight refresh(K)?"}
    B -->|Yes| C["Return stale; spawn no extra loader"]
    B -->|No| D{"Source admission granted?"}
    D -->|No| E["Return stale if permitted; record rejected refresh"]
    D -->|Yes| F["Start single flight(K)"]
    F --> G["Refresh with source timeout"]
    G --> H{"Result?"}
    H -->|304 / unchanged| I["Update freshness metadata appropriately"]
    H -->|200 / new data| J["Publish valid version"]
    H -->|Error| K["Keep old copy within stale budget; emit metric"]
    I --> L["Clean up flight"]
    J --> L
    K --> L
    C --> M["Return stale response immediately per SWR"]
    E --> M
```

### 17.2. Per-Key Single-Flight Is Insufficient Across Many Distinct Keys

If a deploy changes the cache namespace, 100,000 distinct keys can miss together. Per-key single-flight cannot reduce the **count of unique keys** being loaded. Add:

1. **Global load concurrency limit** per JVM/process.
2. **Source rate limit** by QPS or token budget; concurrency limits alone fail when loaders are very fast.
3. **Bounded executors/queues**, never queuing background tasks infinitely.
4. **Real deadlines and timeouts** on HTTP/JDBC drivers.
5. **Prioritize live user requests** over background warm-up/refresh when source capacity is scarce.
6. **Distributed coordination** when multiple edges/replicas/pods refresh hot keys together, without promising one cluster-wide loader unless cross-node coordination exists.

**Critical bug:** acquiring a semaphore permit for **every waiter on the same key** before checking whether to join an existing flight. Thousands of waiters exhaust all slots doing no useful work. Coalesce by key before acquiring loader resources.

### 17.3. Waiter Timeout Does Not Cancel the Loader

A user request may give up at 250 ms while the underlying DB/HTTP load takes 2 seconds. Never release the source permit on waiter timeout if actual I/O is still running; otherwise active connections exceed your cap.

If multiple requests await one future, **never attach `orTimeout` directly to the shared future** when Request A's timeout must not fail Request B. Create per-waiter future views with individual timeouts.

## 18. Java: Testable Soft TTL and Stale Budget Decisions

A service data cache can mimic the **idea** of SWR/SIE using soft TTLs and hard stale windows. To avoid confusion, the code below is **application logic**, not a full HTTP RFC cache implementation.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

enum ServeDecision {
    FRESH,
    STALE_WHILE_REVALIDATE,
    STALE_IF_ERROR,
    FETCH_REQUIRED
}

record CacheSnapshot<T>(
    T payload,
    long dataRevision,
    Instant loadedAt
) {}

record StalePolicy(
    Duration freshness,
    Duration swr,
    Duration sie
) {
    StalePolicy {
        Objects.requireNonNull(freshness);
        Objects.requireNonNull(swr);
        Objects.requireNonNull(sie);
        if (freshness.isNegative() ||
            swr.isNegative() || sie.isNegative()) {
            throw new IllegalArgumentException(
                "Durations must not be negative");
        }
    }

    ServeDecision evaluate(
            CacheSnapshot<?> snapshot,
            Instant now,
            boolean qualifyingSourceError) {
        if (snapshot == null) {
            return ServeDecision.FETCH_REQUIRED;
        }
        Duration age = Duration.between(snapshot.loadedAt(), now);
        if (age.isNegative()) {
            // Avoid treating clock skew as proof of freshness.
            return ServeDecision.FETCH_REQUIRED;
        }

        if (age.compareTo(freshness) < 0) {
            return ServeDecision.FRESH;
        }
        if (age.compareTo(freshness.plus(swr)) < 0) {
            return ServeDecision.STALE_WHILE_REVALIDATE;
        }
        if (qualifyingSourceError &&
            age.compareTo(freshness.plus(sie)) < 0) {
            return ServeDecision.STALE_IF_ERROR;
        }
        return ServeDecision.FETCH_REQUIRED;
    }
}
```

Example:

```java
StalePolicy policy = new StalePolicy(
    Duration.ofSeconds(60),
    Duration.ofSeconds(30),
    Duration.ofSeconds(600));

Instant loadedAt = Instant.parse("2026-12-05T03:00:00Z");
CacheSnapshot<String> snapshot =
    new CacheSnapshot<>("catalog-v43", 43L, loadedAt);

assert policy.evaluate(snapshot, loadedAt.plusSeconds(20), false)
    == ServeDecision.FRESH;
assert policy.evaluate(snapshot, loadedAt.plusSeconds(75), false)
    == ServeDecision.STALE_WHILE_REVALIDATE;
assert policy.evaluate(snapshot, loadedAt.plusSeconds(110), true)
    == ServeDecision.STALE_IF_ERROR;
assert policy.evaluate(snapshot, loadedAt.plusSeconds(700), true)
    == ServeDecision.FETCH_REQUIRED;
```

This is a **service-level example** teaching state classification:

- `qualifyingSourceError` may be `true` only for properly classified errors (timeouts/5xx per policy); never for standard `403`/`404`.
- The code does not itself call origin, enqueue refreshes, or implement Redis/Caffeine, `Vary`, authentication, or the HTTP Age algorithm.
- If a request requires `minRevision` higher than the snapshot, **reject the value before evaluating staleness**; an invalid version must never be "legitimized" by SIE.
- Using `Instant` across pods requires clock synchronization and skew analysis. Within one JVM, a monotonic ticker works for short TTLs; across shared Redis/envelopes, maintain consistent timestamps and versioning rules.
- Strict `<` boundaries reflect application duration modeling; real HTTP caches follow protocol age/freshness calculations.

## 19. End-to-End Pseudocode with Revision Checks and Admission

```text
serve(key, tenant, requestedLocale, minRevision, now):
    assert caller authorized for tenant
    canonical = normalize(key, tenant, requestedLocale)

    snapshot = cache.get(canonical)
    if snapshot exists and violates schema/generation/minRevision:
        snapshot = NOT_USABLE

    state = classifyByFreshness(snapshot, now)
    if state == FRESH:
        return 200(snapshot, freshness="fresh")

    if state == SWR_ELIGIBLE:
        scheduleRefreshSingleFlight(canonical,
            maxConcurrentLoaders, sourceRateLimit, boundedExecutor)
        return 200(snapshot, freshness="stale-swr")

    // Outside SWR or no usable entry:
    try:
        fresh = waitForOrStartOneLoad(canonical,
            requestDeadline, sourceTimeout, admissionBudget)
        if fresh.revision < minRevision or generationInvalid(fresh):
            throw CONSISTENCY_UNAVAILABLE

        publishIfNotOlder(canonical, fresh)
        return 200(fresh, freshness="fresh")

    catch qualifyingSourceError e:
        if snapshot valid for this caller and in staleIfErrorBudget(now):
            recordFallbackCause(e)
            return 200(snapshot, freshness="stale-if-error")
        return 503(or endpoint-specific degraded/error response)

    catch AUTH_OR_VALIDATION_ERROR:
        do not return stale from unrelated user/tenant
        return appropriate 4xx
```

**Important:** this example orchestrates a data cache **inside the application**, not full HTTP cache semantics. If the CDN tier already performs SWR/SIE, the application may only need to emit HTTP headers and accurate `ETag`/`304` handling. Avoid stacking two overlapping refresh systems when ownership is unclear.

### 19.1. What If Background Refresh Is Rejected?

Inside the SWR window, if the data remains valid for permissions/version, you can **return stale** and increment a `refresh_rejected` metric rather than spawning unbounded threads. Once past SWR, however, never treat "could not schedule refresh" as an excuse to extend SWR forever. Fall into SIE if origin actually failed, or report degraded when unable to supply fresh data within budget.

### 19.2. SIE Is Not a Circuit Breaker

SIE is a policy to **use a stored copy during errors**. A circuit breaker limits/alters origin attempts when the source is unstable. They compose well yet are not identical:

```text
Circuit open -> skip calling source per policy
Stale cache exists -> SIE fallback if error/conditions accepted
Stale cache window expired -> still must return degraded/503
```

In standard HTTP caches, exact qualifying errors and whether an open circuit counts as a qualifying error depend on implementation; in application caches, it is an explicit **domain decision**.

## 20. Late Refreshes and Invalidation After Database Commit

This race breaks correctness even when SWR/SIE is tuned well for latency:

```mermaid
sequenceDiagram
    participant A as Old refresh
    participant DB as Database
    participant W as Writer
    participant C as Redis/Caffeine cache
    A->>DB: SELECT K -> revision 41
    Note over A: Refresh stalls before publishing
    W->>DB: UPDATE K -> revision 42, COMMIT
    W->>C: Invalidate K / raise revision floor
    A->>C: Publish K = revision 41 (arrives late)
    Note over C: If PUT does not check, v41 revives!
```

Even an "HTTP-successful" revalidation can resurrect **stale data** if the source load read a lagging DB replica or sat queued too long.

### 20.1. Protecting with Revisions/Generations

- Every snapshot carries an authoritative `dataRevision` and `schemaVersion`.
- Post-commit, writers emit invalidations with the new revision; when events must not be lost, use a **transactional outbox**.
- When publishing to Redis/L1, accept the snapshot only if its revision is at least the known floor and the generation remains valid.
- In Redis, use Lua/CAS to **check and write atomically within matching key/slot scope**.
- In Caffeine L1, use atomic map updates checking versions so late refreshes never overwrite with lower versions.
- When read-your-writes is required, requests pass `minRevision` to reject stale copies even before invalidation events arrive.

**Note:** a Redis failover can lose an unreplicated version floor. Never treat an ephemeral Redis watermark as permanent proof of a DB commit; design lifecycle and recovery according to consistency needs.

### 20.2. Purging CDN Does Not Cancel In-Flight Application Loaders

When the DB changes, you may need to purge/invalidate **edge HTTP responses** alongside **application data caches**. Purging the CDN while an origin loader republishes an older revision makes the next CDN fetch cache bad data under a brand-new freshness window.

An end-to-end invalidation chain involves:

```text
DB commit
  -> event/revision fence
  -> application Caffeine/Redis invalidation
  -> HTTP CDN purge/revalidation/namespace switch
  -> browser cache still obeys prior received policy
```

No HTTP directive turns those four steps into a single atomic transaction. For data requiring instant visibility across all clients, consider very short TTLs, cache-busting URLs, server push/reloads, or disallowing stale serving per contract.

## 21. Negative Caching, 404s, and Status Codes Requiring Classification

An HTTP cache can store certain non-200 responses per policy/standard, yet **never treat `stale-if-error` as an automatic "404 buffer."**

### 21.1. Distinguish Three Cases

```text
GET /public/article/42

Case A: origin 200, article exists.
Case B: origin 404, article was legitimately deleted.
Case C: origin 503, backend temporarily failing.
```

If the cache holds the article from Case A, Case C can use **`stale-if-error`** within the allowed window for public content. Case B, however, can be an intentional change: serving the old article regardless shows users deleted content.

### 21.2. 404s Follow a Separate Negative-Caching Policy

```http
HTTP/1.1 404 Not Found
Cache-Control: public, max-age=15
```

If business allows, a confirmed origin `404` can be cached briefly to shed repeated misses on non-existent resources. **Never conflate `404` with timeouts**: a timeout never proves absence.

When a resource is created or restored, invalidate/cache-bust negative `404`s per policy. For URLs with unallocated IDs, overly long negative caching can hide newly created resources until TTL expires.

### 21.3. HTTP 429 Must Stay Separate from System Failures

`429 Too Many Requests` indicates rate limiting—never treat it identically to 5xx to serve another user's stale copy. Some proxies apply custom rules to `429`/`Retry-After`; inspect endpoint contracts and implementations rather than lumping all non-200s into SIE.

## 22. Security: SWR/SIE Lengthens the Lifetime of Old Information

These directives **trade freshness for latency/availability**. When responses carry private data or mutable access permissions, risk grows with the stale window.

| Risk | Example | Prevention |
| --- | --- | --- |
| Cross-user data leak | CDN caches profile response with cookie | Never `public` on private responses; proper keys/ACLs |
| Revoked access still viewing content | Token/entitlement revoked during SIE | Never serve stale for access decisions |
| Deleted content still visible | Post removed yet CDN serves stale | Purge and avoid stale on critical removals |
| Stale price/cart | Checkout uses cached body price | Verify price/inventory in transaction |
| Wrong language/tenant | Missing `Vary` or app key missing locale | Canonicalized variants, authorization |
| Sensitive metadata in headers/logs | Full URL/key contains tokens, verbose cache status | Never log keys/PII in metric labels |

### 22.1. Do Not Rely Only on `private` to Enforce Permissions

`private` only forbids shared caches from storing responses under standard semantics; it does not replace app auth, nor protect shared browser profiles or browser history. For truly sensitive resources, `no-store` is usually more fitting.

### 22.2. Source Failures Must Not Bypass Access Policies

If the authorization service is unreachable, never serve an old "allowed" via SIE when the contract requires immediate revocation. A **fail-closed** policy trades availability for security correctness. Explicitly document which data types may serve stale and for how long.

## 23. Controlling End-to-End Data Age Across Multiple Cache Layers

A response can flow through:

```text
Database revision 43 (t0)
  ↓
Redis L2 cached at t0+10s
  ↓
Caffeine L1 cached at t0+12s
  ↓
Spring response emitted at t0+20s
  ↓
CDN caches response at t0+21s, max-age=60
  ↓
Browser reads response at t0+70s
```

If the application computes `ETag` or `Age` purely from when the response left Spring, ignoring snapshot age in Redis, **the HTTP response can look fresh while business data is already stale**.

### 23.1. Two Age Definitions Do Not Replace Each Other

- **HTTP current age:** HTTP response age per standard; determines fresh/stale in HTTP representation caches.
- **Data age/revision:** snapshot age and version relative to the authoritative source; determines content correctness/freshness.

An HTTP `304` refreshes response freshness metadata because the representation **has not changed** per its validator, yet if validator logic relied on a stale L1/replica missing a DB commit, it falsely claims "unchanged" relative to the source.

### 23.2. Budgets Must Not Be Added Naively

```text
Redis data cache TTL       = 300s
Caffeine L1 TTL            = 120s
CDN max-age                = 60s
CDN stale-if-error         = 600s
```

You cannot conclude "maximum staleness is definitely `300 + 120 + 60 + 600`," nor "only `600`." Stale values can be re-published across tiers without source revisions/generations and hard age caps. Trace the read path, refresh rules, and **true freshness commitment**, measured by trusted DB revisions or timestamps.

### 23.3. Expose Two Signals in Important Public Responses

Expose the source **data update timestamp (`updatedAt`)** or a business-meaningful version alongside cache metrics. Never let users assume from fast response times that data is real-time. Avoid exposing sensitive internal revisions if doing so creates information-disclosure risks.

## 24. Time-Based Testing: Never Wait 10 Minutes with `Thread.sleep`

To prove SWR/SIE works, test **both time-window state and side effects on origin**. Separate:

1. **Pure unit tests:** fresh/SWR/SIE decisions using mocked timestamps.
2. **Integration tests with real HTTP cache/proxy:** headers, `Age`, `304`, background revalidation, and 5xx behavior.
3. **Load/concurrency tests:** origin request counts, DB load, queues/backpressure under concurrent traffic.
4. **Fault injection:** timeouts, network partitions, crashes, wrong-version stale entries, and cache eviction.

### 24.1. Unit Tests for Decision Policies

Using `StalePolicy` from Section 18 with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class StalePolicyTest {
    private final StalePolicy policy = new StalePolicy(
        Duration.ofSeconds(60),
        Duration.ofSeconds(30),
        Duration.ofSeconds(600));

    private final Instant start =
        Instant.parse("2026-12-05T03:00:00Z");

    private final CacheSnapshot<String> entry =
        new CacheSnapshot<>("V43", 43L, start);

    @Test
    void coversFreshSWRAndSIEWindows() {
        assertEquals(ServeDecision.FRESH,
            policy.evaluate(entry, start.plusSeconds(20), false));

        assertEquals(ServeDecision.STALE_WHILE_REVALIDATE,
            policy.evaluate(entry, start.plusSeconds(75), false));

        assertEquals(ServeDecision.STALE_IF_ERROR,
            policy.evaluate(entry, start.plusSeconds(110), true));

        assertEquals(ServeDecision.FETCH_REQUIRED,
            policy.evaluate(entry, start.plusSeconds(110), false));

        assertEquals(ServeDecision.FETCH_REQUIRED,
            policy.evaluate(entry, start.plusSeconds(700), true));
    }

    @Test
    void missingEntryCanNeverBeServedStale() {
        assertEquals(ServeDecision.FETCH_REQUIRED,
            policy.evaluate(null, start.plusSeconds(75), true));
    }
}
```

This tests only the **data-layer state machine**, not CDN/browser semantics. For real HTTP caches, test with the cache's own `current_age` calculation and relevant directive/request validators.

### 24.2. Contract Boundary Tests

```text
Policy: F=60, SWR=30, SIE=600

Age=59   -> fresh
Age=61   -> stale, eligible SWR
Age=89   -> stale, eligible SWR
Age=91   -> outside SWR; if origin errors, SIE eligible
Age=659  -> SIE eligible on origin error
Age=661  -> not SIE eligible
```

For HTTP `Age`, never rely on `sleep(59s)` to hit exact boundaries in CI; use a test proxy supporting simulated time/synthetic response ages where available, or test against logs/injected clocks in the application layer.

### 24.3. Inspect HTTP Headers with curl in a Test Environment

```bash
# Point only at a test environment configured with CDN/proxy.
curl -sS -D - -o /dev/null \
  -H 'Accept-Language: vi-VN' \
  'https://staging.example.test/public/catalog'

# Send conditional revalidation.
curl -sS -D - -o /dev/null \
  -H 'Accept-Language: vi-VN' \
  -H 'If-None-Match: "catalog-vi-VN-43"' \
  'https://staging.example.test/public/catalog'
```

Inspect `Cache-Control`, `ETag`, `Vary`, `Age`, and `Cache-Status` or CDN status headers if emitted. Never assume `Age` must appear on every origin response: it is typically added by intermediate caches, and not all caches emit identical debug headers.

### 24.4. Test `304` Revalidation

```text
Setup:
  Origin holds representation revision 43 and matching ETag.
  Edge holds stale response inside SWR window.

Action:
  Send request triggering conditional edge revalidation.
  Origin confirms body unchanged.

Assert:
  Edge sends If-None-Match matching representation/variant.
  Origin returns 304 when validator matches.
  User response keeps cached body.
  Cache metadata/freshness update per standard.
  No unnecessary DB payload rebuild when version lookup is cheap.
```

### 24.5. Test Revalidation Returning Fresh `200`

```text
Setup: edge holds revision 43, origin now holds revision 44.
Action: refresh/revalidation inside SWR window.
Assert:
  Request permitted to receive stale 43 may get 43.
  Once refresh finishes, subsequent requests receive 44.
  New variant ETag reflects revision 44 accurately.
  No stale-loader path writes 43 back afterward.
```

**Event ordering matters.** While refresh is still in flight, users may receive 43 if policy allows. Tests must not demand responses received before refresh completes already show 44.

## 25. Fault Injection: Origin Errors, Eviction, and Permission Updates

### 25.1. Origin Returns 503 Inside SIE Window

```text
Setup:
  Cache holds public catalog V43, Age=180.
  F=60, SWR=30, SIE=600.
  Origin begins returning 503.

Action:
  GET through HTTP cache.

Assert:
  Cache may return stale V43 with policy-valid status.
  stale-if-error telemetry increments.
  Origin 503 is still recorded.
  Age/loadedAt is never blindly reset to "just loaded."
```

### 25.2. Origin 503 Past Stale Budget

```text
Cache Age=700, outside SWR/SIE.
Origin returns 503.

Assert:
  Never serve stale based solely on those two directives.
  Users receive error/degraded response per contract.
  System never overwrites timestamps to "extend" Age.
```

### 25.3. No Stale Entry Exists

```text
Cache entry evicted due to capacity or fresh namespace.
Origin times out.

Assert:
  No stale body available for fallback despite SIE window config.
  Retry/load budgets do not overload DB/origin API.
  Endpoint returns clear degraded/error response.
```

### 25.4. 404s and Permission Changes

```text
Case A:
  Public article previously returned 200, then removed (404).
  Assert cache does not mask new 404 with stale 200 indefinitely.

Case B:
  User permission revoked during origin outage.
  Assert security policy forbids SIE from serving forbidden data.

Case C:
  Tenant-B request never gets Tenant-A's response
  even when sharing URL path/ID and proxy holds a stale entry.
```

### 25.5. Origin Returns 304 Even Though Source Data Changed

This is a **multi-tier integration bug test**, not valid `304`: simulate origin Caffeine/Redis holding revision 43 while DB committed 44, and see whether the ETag path returns a false `304`. If it does, fix the **validator/freshness contract between origin and DB**, rather than lengthening SWR.

## 26. Load Testing: Prioritize Actual Refreshes Over Client Latency Alone

Suppose 5,000 req/s hit 100 hot URLs while SWR permits serving stale. If refreshes are uncoalesced and spawned per request, the source still takes 5,000 revalidations/s even though clients see fast `200`s.

### 26.1. Minimum Scenarios

| Scenario | Traffic | What to measure |
| --- | --- | --- |
| All entries fresh | Many requests, same key | Cache hits, low origin QPS |
| Just entered SWR | Concurrent requests, same URL/variant | Background flights/key, origin QPS |
| Outside SWR, inside SIE | Origin fast/healthy | Requests have fresh fetch/revalidation path |
| Outside SWR, origin timing out | Origin failing | Fallback rate, p99, and deadlines |
| CDN cache lost | Many distinct URLs | Origin concurrency, queuing, DB pool |
| L1/L2 both cold | Multiple app pods | Distributed load bounds, rate limits |
| Rolling deploy changing key schema | Mixed-version traffic | Warm-up, source load, invalidation |
| Origin recovers | Ongoing traffic | Transition from stale back to fresh without retry storm |

### 26.2. Hypothetical Cost Model

```text
Peak traffic:
  10,000 req/s hitting CDN
  90% servable from cache
  10% must contact origin over interval
  -> ~1,000 origin req/s (simplified assumption)

During SWR window on 1 hot URL:
  if 5,000 reqs on same URL each spawn a refresh
  -> up to thousands of origin requests

  if edge keeps one running refresh flight for that variant
  -> drops to ~1 source load/cycle at that edge instance
```

Never claim "one cluster-wide refresh" because multiple PoPs/CDN instances, multiple pods, and multiple `Vary` variants exist. Each tier has its own single-flight scope; always measure actual total origin QPS.

### 26.3. High Stale-Served Rate Is Not Necessarily Success

If SWR hits rise while **fresh content rate falls**, origin refreshes are failing silently and users keep seeing old data—a latency-only dashboard falsely shows green. Measure:

- Stale response count and p95/p99 stale age;
- Refresh success/`304`/`200`/error ratios;
- Last successful data revision update;
- Source/DB error rate and circuit state;
- API p95/p99 and waiting requests;
- Values rejected for exceeding freshness bounds.

## 27. Dashboards and Alerts for SWR/SIE

| Group | Suggested metric/observation | Signal to investigate |
| --- | --- | --- |
| Client | p95/p99, error rate, cache-served latency | SIE fallback can still wait on origin timeouts |
| Freshness | `fresh_served_total`, `stale_swr_total`, `stale_sie_total` | Unusual surge in stale responses |
| Age | `stale_age_seconds` histogram or samples | Old copies nearing hard stale limit |
| Revalidation | `revalidate_attempts_total`, `revalidate_304_total`, `revalidate_200_total` | Many retries, few successes |
| Error | `origin_5xx_total`, `revalidate_timeout_total` | Weak origin or network errors |
| Admission | `refresh_inflight`, `refresh_queue_depth`, `refresh_rejected_total` | Executor/DB quota nearing exhaustion |
| Cache capacity | `evictions_total`, bytes/items | Stale entries evicted, SIE loses fallback |
| Variants | Distinct URL/variant count, cache hit/miss by region | `Vary` or keys creating variant explosion |
| Correctness | `revision_mismatch_total`, `invalid_stale_rejected_total` | Serving/attempting to serve invalid data |
| Business | Requests using reference price, checkout error rate | Display staleness leaking into transactions |

Metric names are **design suggestions**; CDNs/Spring/Redis do not all export these automatically. For CDN analysis, inspect `Age` and cache diagnostics (`Cache-Status` where supported) without turning raw URLs, tokens, or user IDs into high-cardinality labels.

### 27.1. Alerts Must Combine Cause and Impact

Example:

```text
WARNING:
  stale-if-error served rises > threshold
  yet client p99/errors remain stable:
  -> check origin health and revision age; no need to halt cache yet.

CRITICAL:
  stale-if-error served rises,
  origin 5xx/timeouts rise,
  stale age nears hard limit,
  API errors start rising:
  -> trigger incident and degraded runbook.

CORRECTNESS:
  revision mismatch or cross-tenant response:
  -> top priority regardless of hit rate/p99.
```

Exact thresholds must come from real SLOs, traffic profiles, and stale budgets; never treat "high stale rate = bug" during normal post-TTL SWR windows.

## 28. Runbook When Origin Fails While Caches Hold Data

### Phase A — Verify Stale Copy Validity

1. Classify endpoint: public vs. private, revocation requirements.
2. Inspect `Cache-Control`, `Vary`, `ETag`, `Age`, and CDN/proxy policies.
3. Confirm stale response matches the **right representation, tenant, locale, and schema**.
4. Confirm origin errors are eligible 5xx/network/timeouts, not valid 4xx or auth failures.
5. Check whether `F+SIE` or hard business stale age has been exceeded.

### Phase B — Shield Origin and Data Sources

1. Keep stale serving active on approved endpoints while **never extending age arbitrarily**.
2. Enforce circuit breakers, bounded retries, and exponential backoff/jitter.
3. Throttle/pause warm-ups or background refreshes if origin is overloaded.
4. Cap source loaders per key, per pod, and per cluster QPS.
5. Monitor DB connection pool, p99, 5xx, and source request counts.

### Phase C — Recover Fresh Versions

1. Once origin recovers, allow revalidation via `ETag`/`Last-Modified` or fresh representation loads.
2. Control publish ordering: never let old refreshes overwrite newer revisions.
3. Verify CDNs/caches transition from stale to fresh within refresh budgets.
4. For changed data, run controlled invalidations/purges per policy.
5. Verify Caffeine L1 and Redis L2 retain no entries violating revisions/generations.

### Phase D — Confirm Recovery

```text
Recovery is not just:
  origin PING 200

Recovery requires:
  origin timeouts/5xx within threshold
  revalidations succeeding
  stale age dropping, fresh rate recovering
  user p95/p99/errors meeting SLO
  DB/origin API QPS within quota
  data revision/schema/tenant scope valid
```

If stale data has crossed hard business limits, continuing to return `200` to hide an outage **is not recovery**.

## 29. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`max-age=60` deletes cache entries at exact second 60." | It is freshness lifetime, not a physical eviction guarantee. |
| "SWR 30s refreshes automatically every 30s." | SWR permits stale use within a window when revalidation triggers; not a cron job. |
| "SIE 600 starts after SWR 30 ends." | SIE window starts when freshness ends: `F+SIE`, not `F+SWR+SIE`. |
| "With SIE, every error returns stale." | Only eligible errors, when a valid stale entry exists inside the window. |
| "Origin returns 404 so cache should return stale 200." | 404/410 can be valid business changes; never treat as 5xx. |
| "Response `304` is an error." | `304` confirms an unchanged representation on conditional requests. |
| "`ETag` replaces `Cache-Control`." | Validator and freshness lifetime are separate functions. |
| "Setting `Cache-Control` in Spring gives Redis SWR." | Caffeine/Redis do not natively parse HTTP directives. |
| "`@Cacheable` runs background SWR refreshes." | Annotation does not implement HTTP stale protocols. |
| "Caffeine `refreshAfterWrite` equals standard SWR/SIE." | It has its own refresh mechanics and needs hard stale limits/domain logic. |
| "Response arriving at CDN with `Age: 20` gets 60s fresh." | Freshness must subtract existing response age. |
| "Stale always returns immediately on origin error." | SIE may wait on origin attempt/timeout to detect errors. |
| "Serving stale 200 proves origin is healthy." | Edge may be masking 503s; measure origin errors separately. |
| "Redis key with 60s TTL serves stale at 600s." | Entry already expired in Redis; requires longer retention than soft TTL. |
| "Multiple cache managers auto-create multi-level SWR." | Coordination between HTTP/CDN and app data caches must be built explicitly. |
| "Enabling SWR eliminates all stampedes." | Without coalescing, per-request refreshes still overload origin; need coalescing/quotas. |
| "One pod's single-flight covers the whole cluster." | Multiple edge PoPs/pods/variants can run separate flights. |
| "Waiter timeout stops loader I/O immediately." | Underlying load may keep running; enforce real timeouts at the source. |
| "Reload succeeded means data is guaranteed latest." | Read replicas can lag; late refreshes can write backward. |
| "Purging CDN clears origin Caffeine/Redis." | Each tier has its own invalidation. |
| "`Vary` fixes a Redis key missing locale in Spring." | `Vary` is HTTP-layer; app cache keys still need full dimensions. |
| "`public` on all GETs raises hit rates safely." | GETs can carry private data; classify and authorize. |
| "SWR adds zero stale risk because origin runs in background." | During the window, users receive old copies; defined risk exists. |
| "Infinite SIE guarantees 100% availability." | Missing entries or expired hard limits leave no safe fallback; correctness breaks. |

## 30. Self-Check Questions

**Q1.** A response has `max-age=60`, `stale-while-revalidate=30`, and `stale-if-error=600`. At `current_age` 75s, what may the cache do on an incoming request?

**Q2.** Same config, at `current_age` 110s, origin returns `503`. Can the old copy be served? Is the response guaranteed to be immediate?

**Q3.** At `current_age` 700s, origin returns `503`. Based solely on SWR/SIE, may the stale copy be served?

**Q4.** Why does `stale-if-error=600` not permit serving stale up to 690s in the example?

**Q5.** A response arrives at the edge with `Age: 20` and `max-age=60`. Does it have a full 60 seconds of freshness?

**Q6.** Does SWR guarantee an HTTP cache refreshes every 30s when nobody visits?

**Q7.** What does `ETag` do? When origin returns `304`, must the cached body be re-downloaded?

**Q8.** If a catalog varies by `Accept-Language`, why is `Vary` needed? Does Spring's internal cache key automatically adjust for `Vary`?

**Q9.** Should a `Cache-Control: no-store` response be retained for SIE during origin outages?

**Q10.** A CDN receives `s-maxage=120`, `max-age=0`, SWR 30. Do shared caches and browsers share the same freshness lifetime?

**Q11.** Why doesn't `@Cacheable` with Redis `TTL=60s` supply stale bodies up to 660s?

**Q12.** Does `Caffeine.refreshAfterWrite(60s)` re-run loaders for every key at second 60 even with zero reads?

**Q13.** Origin returns `404` because an article was deleted. Should `stale-if-error` serve the old `200` just like on `503`?

**Q14.** Many concurrent requests hit SWR stale on the same URL. Why are per-key single-flight and global loader limits still needed?

**Q15.** HTTP client A times out at 250 ms while client B waits 800 ms on the same refresh flight. Which future should A's timeout attach to?

**Q16.** A refresh reads DB revision 41, writer commits revision 42, and the refresh arrives late at Redis. Why aren't accurate TTLs/ETags enough?

**Q17.** The CDN keeps returning `200` via `stale-if-error` while origin returns 100% `503`. Which metrics catch this?

**Q18.** A catalog response was CDN-cached yet evicted under memory pressure. Can SIE still serve the body during an origin outage?

**Q19.** When is `Cache-Control: private` insufficient for access security? Which scenarios call for `no-store`?

**Q20.** Why measure source `dataRevision`/`updatedAt` instead of only HTTP `Age` to prove end-to-end freshness?

### Suggested Answers

1. Stale yet inside SWR; a supporting cache can return the old copy immediately and trigger background revalidation.
2. SIE applies if the error qualifies, the entry still exists, and policy allows it. Yet the request may have waited on origin timeout/revalidation.
3. **No.** `F+SIE=660` seconds; past that stale budget, return an error/degraded response or follow another policy, not SWR/SIE.
4. SWR and SIE both start when freshness expires; never stack 30 then 600 sequentially.
5. **No.** The response is already 20s old; age keeps growing, leaving roughly 40s fresh in the simplified model.
6. **No.** It is not a scheduler/cron; it triggers on incoming requests when stale.
7. ETag validates representations. `304` lets caches update metadata and reuse the stored body per HTTP rules without downloading a new body.
8. `Vary` separates HTTP variants; `@Cacheable` keys are a separate mechanism and must include locale when data depends on it.
9. **No.** `no-store` forbids storing responses per HTTP caching; cannot rely on stored copies for stale serving.
10. **No.** `s-maxage` governs shared caches, whereas private caches obey `max-age=0` and other request/cache rules.
11. The Redis key expired/deleted at 60s. Data-layer stale serving requires longer physical retention than soft TTL, plus metadata and fallback rules.
12. **No.** Caffeine refreshes trigger on access to aged entries, not on a background schedule for unread keys.
13. **Not automatically.** `404` can be a valid business state change, not a `5xx` outage.
14. SWR cuts latency yet does not guarantee one cluster-wide refresh; uncoalesced loaders cause background stampedes, and many keys spawn too many tasks.
15. A's timeout belongs on **A's own waiter/future view**, never failing the shared future needed by B.
16. Late refreshes can write regressive data; use versioning/fencing and post-commit invalidation—HTTP metadata cannot solve this race.
17. Origin `5xx`/timeouts, `stale-if-error` served counts, age histograms, revalidation success/error rates, source QPS, and circuit states.
18. **No.** Once evicted, no body remains to serve stale.
19. `private` performs no authorization; for sensitive payments/profiles/token revocations, `no-store` is usually more fitting.
20. `Age` measures only **HTTP response** age from the cache's perspective; the payload may already have been stale in Redis/Caffeine/DB replicas before response creation.

## 31. Production Rollout Checklist

- [ ] Classify every endpoint as public, private, or non-storable; never default to `public`.
- [ ] Approve **normal freshness budgets** and **degraded stale budgets** with business owners.
- [ ] Set `max-age`, `s-maxage`, `stale-while-revalidate`, and `stale-if-error` per cache tier.
- [ ] Never stack SWR and SIE sequentially; measure both from freshness expiration.
- [ ] Apply `no-store`, `no-cache`, `must-revalidate`, `private`, and auth semantically without conflicting directives.
- [ ] `Vary` separates representations by locale/encoding; application keys include tenant/locale/currency where needed.
- [ ] `ETag`/`Last-Modified` reflect exact representations; `304` and `200` revalidation tested.
- [ ] Verify real clients/caches support SWR/SIE per policy, rather than checking origin headers alone.
- [ ] Retain stale entries long enough when fallback requires it, within explicit size/eviction budgets.
- [ ] Never let application `expireAfterWrite` drop bodies needed for SIE without separate retention.
- [ ] Evaluate soft freshness and hard stale limits at the **data layer** if custom-built; never reset `loadedAt` on stale hits.
- [ ] Background revalidation uses per-key single-flight plus **bounded concurrency/rate/queues** to stop background stampedes.
- [ ] Real timeouts on origin HTTP/DB; waiter timeouts never abort shared loaders.
- [ ] Separate `5xx`/network/timeouts from `4xx` and confirmed `404`s; never mask permission denials with stale data.
- [ ] Multi-tier Redis/Caffeine enforces version/generation guards preventing late stale publishes.
- [ ] Writers trigger post-commit invalidation/purges; use outbox/replay when events cannot be lost.
- [ ] Keys/URLs/variants leak zero tokens/secrets into logs/metrics; shared caches never mix personal responses.
- [ ] Tests cover fake clocks/controlled `Age`, SWR/SIE boundaries, `304`, `200`, `503`, `404`, and eviction.
- [ ] Fault/load tests cover origin outages, CDN cold starts, multi-variant traffic, and concurrent multi-pod refreshes.
- [ ] Dashboards separate client success, origin errors, SWR/SIE served, stale age, source QPS, p95/p99, and correctness.
- [ ] Runbook handles stale-budget exhaustion with clear `503`/degraded responses instead of extending stale data forever.

## 32. Mechanism Selection Summary

| Goal | Primary mechanism | What never to forget |
| --- | --- | --- |
| Cut post-TTL latency | `stale-while-revalidate` | Background fetches need quotas; users may receive old copies |
| Keep public APIs up during origin failure | `stale-if-error` | Requires cached body, eligible errors, hard stale limit |
| Cut revalidation bandwidth | `ETag` + `If-None-Match` + `304` | Representation-accurate validators; `304` cannot verify DB freshness if source cache is stale |
| Separate browser/CDN policies | `max-age`, `s-maxage` | Track age per tier; verify real support |
| Separate languages/variants | `Vary` + canonical keys | App cache keys also need all dimensions |
| Prevent infinite data-layer staleness | Soft TTL + hard max age | Retention differs from freshness; never reset timestamps on fallback |
| Prevent thundering herds | Per-key single-flight + global load limits | Multiple keys/pods/PoPs still spawn multiple loaders |
| Prevent post-write regressions | Data revisions/generations + fencing | DB commits and cache invalidations are not atomic |
| Protect sensitive data | Authorization, `private`/`no-store`, fail-closed | Availability never overrides authorization and correctness |

**Conclusion:** In **DATA_CACHING**, `stale-while-revalidate` and `stale-if-error` are essential tools to **trade bounded staleness for lower latency and higher availability**. SWR lets HTTP caches serve old copies briefly while revalidating in the background; SIE allows falling back to old copies during origin failures within a defined window. They do not turn Redis/Caffeine TTLs into HTTP mechanisms, solve distributed cache stampedes by themselves, replace permission or revision checks, or guarantee post-invalidation correctness. Sound designs calculate **HTTP age and both stale windows accurately**, support validators/`304`, separate retention from freshness, bound loaders, fence late results, and monitor **user latency alongside origin health, stale age, and data correctness**. Refusing to serve invalid data once stale budgets expire is equally vital to a trustworthy caching system.
