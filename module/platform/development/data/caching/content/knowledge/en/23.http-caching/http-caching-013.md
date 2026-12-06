# Avoiding Conflicts Between HTTP TTLs and Application Cache TTLs

> **Chapter:** HTTP Caching  
> **Module:** DATA_CACHING

A Spring Boot API uses **Caffeine L1** in each JVM and shared **Redis L2** to cache product details. When the database updates, the application deletes the Redis key and broadcasts an invalidation event to Caffeine. Checking with `curl` shows the API already returns the new price. Yet some users keep seeing the old price for minutes because **browsers or CDNs retain the prior HTTP response** under `Cache-Control: max-age=600`. Deleting Redis succeeds, yet never sends a delete command to thousands of browser caches holding that response.

A symmetric bug also happens: Caffeine fetches an entry from Redis that is already 4 minutes 50 seconds old, then sets a new 5-minute Caffeine TTL; the controller returns that response with `max-age=300`. Every tier **restarted its own clock**, letting a snapshot be served far longer than the intended data age limit. Hit rates look great, TTLs sit everywhere, yet **there is no unified freshness constraint**.

This lesson belongs to **DATA_CACHING**, the module covering cache design to cut latency and data source load while controlling correctness, freshness, and capacity; practicing cache keys, TTLs, eviction, invalidation, stampede prevention, and distributed caching; applying **Caffeine, Redis, and Spring Cache**; and measuring operational effectiveness. In the **HTTP Caching** chapter, the focus is **avoiding conflicts between HTTP response lifetimes at browsers/CDNs/reverse proxies and application cache TTLs**. The goal is not setting all TTLs mechanically equal, but choosing a **freshness contract** and ensuring no tier breaks it.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Trace a response's path through **browser caches, CDNs/reverse proxies, the Spring web layer, Caffeine L1, Redis L2, and the database**.
2. Distinguish `Cache-Control: max-age`, `s-maxage`, `no-cache`, `no-store`, `private`, `public`, `must-revalidate`, and stale extensions.
3. Explain `Age`, `Date`, `ETag`/`Last-Modified` validators, `If-None-Match`/`If-Modified-Since` requests, and `304 Not Modified` responses.
4. Show why **HTTP `max-age` does not set Redis TTLs**, and why Redis/Caffeine eviction does not automatically invalidate already-sent HTTP copies.
5. Design **hard freshness deadlines** or source versions preventing snapshot age resets across tiers.
6. Calculate **remaining HTTP freshness** from source data age while separating browser and shared-cache policies.
7. Choose headers for **public product catalogs, user/tenant-dependent responses, sensitive permission data, and immutable versioned URLs**.
8. Test post-commit invalidation, Pub/Sub gaps, loader races, conditional requests, and CDN stale behavior.
9. Measure per-tier cache hits, snapshot age, stale responses, origin load, and p95/p99.

## 2. Cache Layer Diagram: Many Different Clocks

~~~mermaid
flowchart LR
    U[User] --> B[Browser HTTP cache]
    B --> C[CDN / reverse proxy HTTP cache]
    C --> W[Spring MVC / WebFlux]
    W --> L1[Caffeine L1 / JVM]
    L1 --> L2[(Redis L2)]
    L2 --> DB[(Database / origin API)]
    DB --> L2
    L2 --> L1
    L1 --> W
    W --> C
    C --> B
~~~

Each tier maintains its own retention policy:

| Tier | Cached unit | Common freshness control | Owner |
| --- | --- | --- | --- |
| Browser | HTTP response for URL + representation key | HTTP `Cache-Control`, validators, revalidation | User agent |
| CDN/shared reverse proxy | HTTP response for matching cache key | `s-maxage`/`max-age`, CDN rules, purges | CDN/proxy operator |
| Spring web/controller | Can emit response headers/ETags | Business freshness policy, response metadata | Application |
| Caffeine L1 | Java key/value per JVM | `expireAfterWrite`, `expireAfterAccess`, `Expiry`, capacity | JVM/application |
| Redis L2 | Shared Redis key/value | `EX`/`PX`, TTL, eviction, invalidation | Redis/application |
| Source | Authoritative data | Commit/version, replica position, business rules | DB/source owner |

A browser cache hit may **send zero HTTP requests to Spring**. A CDN hit may **never call origin**. An L1 hit may **skip Redis**. Thus measuring Redis hit rates or Java repository calls alone cannot capture the age of data users actually see.

### Key Terms to Distinguish

- **Retention:** how long an entry remains physically stored in a tier.
- **Freshness:** whether an entry may be returned without revalidating.
- **Business validity:** whether a value complies with commits, permissions, versions, and read contracts.
- **Availability:** whether responses can still be served when sources/caches fail.

An entry still residing in storage is not necessarily fresh. An HTTP-fresh entry does not prove the database hasn't changed.

## 3. Two Symmetric TTL Conflict Scenarios

### Scenario A — Redis Evicted, Yet Browser Still Serves Stale

~~~text
10:00:00  Browser receives product v18.
          Cache-Control: public, max-age=600
10:01:00  DB commits product v19.
10:01:01  Spring deletes Redis L2, invalidates Caffeine L1.
10:02:00  Browser reads the same URL again.
          Browser returns cache HIT v18, sending no request.
10:10:00  HTTP freshness window of v18 finally expires.
~~~

The invalidation path **touched only server-side caches**, never the browser's copy. If the API contract requires "every user sees new prices within 30 seconds," `max-age=600` for browsers is a **direct conflict**, even when Redis's TTL is 30 seconds.

### Scenario B — Application Cache Resets Old Snapshot's Clock

~~~text
10:00:00  Source snapshot version 18 is validated.
          Hard freshness deadline is 10:05:00.
10:04:50  App B fetches snapshot v18 from Redis, 10s left.
10:04:50  App B sets Caffeine expireAfterWrite(300 seconds).
10:04:50  Spring returns Cache-Control: max-age=300.
10:09:50  Some clients can still serve snapshot v18.
~~~

Without shared age tracking, 10 remaining seconds of source validity got **inflated into 5 extra minutes in upstream tiers**.

### Lesson Before Choosing TTL Numbers

Never start by asking "how many minutes for Redis TTL and how many for browser `max-age`?" Start with **how old may this data be at most, measured from what point, for which requests?** Only then assign per-tier TTLs, direct-serve limits, and revalidation paths.

## 4. Two Cache TTL Layers with Different Semantics

HTTP response freshness and application cache expiration are independent mechanisms:

| Mechanism | What happens on expiration? | Deletes copies in other tiers? |
| --- | --- | --- |
| Browser `max-age` | Browser can no longer treat response as fresh under directive; typically revalidates/fetches | Does not clear Redis/Caffeine |
| Shared cache `s-maxage` | Proxy/CDN must revalidate or fetch per related directives | Does not clear Redis/Caffeine |
| Caffeine `expireAfterWrite` | Entry expires in L1; read misses | Does not clear browser/CDN/Redis |
| Redis `EX`/`PX` | Key expires and lookup misses | Does not clear browser/CDN/Caffeine |
| Redis eviction | Keys can be dropped **before TTL** under memory pressure | Does not clear browser/CDN/Caffeine |
| Post-commit app invalidation | Deletes/switches namespaces in subscribed caches | Does not clear all HTTP cached copies |

**Do not confuse storage duration with guaranteed retention:** Redis/Caffeine can evict early. Conversely, HTTP caches can keep **stale** responses to revalidate or serve under stale directives; retaining an object does not mean it may be served unconditionally.

## 5. Cache-Control: max-age and s-maxage

Example response:

~~~http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 03:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Content-Type: application/json
ETag: "product-42-v19-repr-a"

{"id":42,"price":149000,"version":19}
~~~

- `max-age=60`: freshness limit by response age for caches honoring this directive, e.g., browsers.
- `s-maxage=300`: in an HTTP-compliant **shared cache**, overrides `max-age` for shared caching.
- `public`: signals the response may be stored by shared caches if other HTTP caching rules allow; **not data access authorization**.

Hence this response can stay fresh for **60 seconds in browsers** yet **300 seconds in CDNs/shared proxies**, subject to other directives, request headers, and cache config. Never look solely at `max-age=60` and declare the whole edge refreshes within 60 seconds.

### `s-maxage` Does Not Set Redis TTL

Redis never reads HTTP headers to set `EX` on business entries unless the **application explicitly builds an adapter** to do so. Nor does Spring Data Redis's `RedisCacheManager.entryTtl(Duration)` sync with the controller's `Cache-Control`.

### A Note on Standards vs. Implementations

HTTP directives have standardized semantics, yet CDNs/reverse proxies may enforce **custom cache rules, status-code policies, authenticated-request rules, and vendor purge APIs**. When testing, verify the **live proxy configuration**, not just what Spring intends to send.

## 6. `no-cache` Differs from `no-store` and `private`

| Directive | Practical meaning | Common misconception |
| --- | --- | --- |
| `no-store` | Compliant caches must not store the request/response per directive rules | "Erased all old copies everywhere" — **false** |
| `no-cache` | Storable, yet must not be reused without successful origin revalidation | "Strictly never caches" — **false** |
| `private` | Response for private caches; compliant shared caches must not store | "Browsers cannot cache either" — **false** |
| `public` | Permits shared caching under matching HTTP conditions | "Data is authorized for everyone" — **false** |
| `max-age=0` | Response immediately becomes stale by age | Not fully equivalent to `no-store` |
| `must-revalidate` | Once stale, must not reuse without successful revalidation, absent specific standard exceptions | Does not force DB refreshes while HTTP-fresh |

### When Data Depends on Accounts

~~~http
Cache-Control: private, no-store
~~~

This is typically a conservative baseline for personal data, permissions, sessions, payment details, or responses holding secrets. Never mistake headers for complete security: enforce authorization per request and control logging, CDN rules, cookies, and cache keys.

### When Wanting ETag Benefits Yet Always Revalidating

~~~http
Cache-Control: private, no-cache
ETag: "profile-user42-v7"
~~~

Private caches retain the representation and send conditional requests before reuse. However, `304 Not Modified` may be returned only after **origin confirms the current representation genuinely matches the validator**, never merely matching against a stale Redis entry.

## 7. `stale-while-revalidate` and `stale-if-error` Directives

Example:

~~~http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=120
~~~

In caches supporting these extensions, stale responses may be served under **specified conditions**, such as background revalidation during `stale-while-revalidate` or fallback during errors under `stale-if-error`.

### Why Can They Break Freshness Contracts?

If business states **hard maximum age = 60 seconds**, yet the edge can serve stale for an extra 30 or 120 seconds, the contract has been stretched. Distinguish:

- **Soft TTL:** encourages revalidating past this age.
- **Stale grace:** bounded stale serving during refreshes/errors.
- **Hard deadline:** must never be served as valid past this limit.

For example, `max-age=60, stale-while-revalidate=30` fits a product **tolerating up to 90 seconds total age** during refresh windows; it **conflicts** with data where >60 seconds violates business rules. Evaluate `stale-if-error` separately: total age can grow even longer when origins fail and caches honor the extension.

### Do Not Infer Support from Headers Alone

Browsers, CDNs, and reverse proxies vary by version/config in handling these extensions. Test through the **actual proxy**, inspecting `Age`, response versions, and debug headers (if emitted), rather than asserting header strings in controller tests alone.

## 8. `Age` and `Date`: How Old Is the Response?

~~~http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 03:00:00 GMT
Cache-Control: public, max-age=300
Age: 240
ETag: "catalog-v19"
~~~

`Age: 240` estimates the response's age in HTTP caching, typically added/updated by shared caches. With `max-age=300`, this response **does not get another 300 seconds of freshness upon browser receipt**: it has roughly **60 seconds left** in the simplified freshness calculation.

### A Common Counter-Example

A gateway receives a response from the CDN with `Age: 240`, strips `Age`, stamps a fresh `Date`, and re-emits `max-age=300`. The gateway risked **resetting the response clock** without acting as an authoritative validator. Standards-compliant HTTP caches calculate `current_age` via `Date`/`Age`/response delay/resident time per protocol rules rather than blindly subtracting two numbers in every situation.

### HTTP Age Differs from Source Data Age

A response with `Age: 0` may have just been emitted by the controller yet contain a **Redis snapshot loaded 4 minutes earlier**. Thus:

~~~text
HTTP response age = time since HTTP response generation/validation.
Source snapshot age = time since source data verification.
~~~

They can diverge widely. When enforcing business `hardDeadline`s, propagate **source metadata** across tiers rather than relying on a fresh `Date`.

## 9. Expires Is an HTTP Deadline, Not Redis Expiry

~~~http
Expires: Sat, 05 Dec 2026 03:05:00 GMT
Date: Sat, 05 Dec 2026 03:00:00 GMT
~~~

HTTP `Expires` expresses an HTTP freshness timestamp; `Cache-Control: max-age` normally overrides it when both appear. Clocks/proxies and age semantics follow HTTP caching rules. It has **no automatic relationship** with Redis `PEXPIRE`/`EXPIRE` timestamps or Caffeine `expireAfterWrite`.

A Spring controller emitting a future `Expires` does not keep the Redis entry alive until that timestamp. With a shorter Redis TTL, the backend can miss/reload while clients still serve stale cached browser hits.

## 10. Validators: ETag and Last-Modified

Two validator headers used in HTTP conditional requests:

~~~http
ETag: "product-42-v19-json-en"
Last-Modified: Sat, 05 Dec 2026 02:59:12 GMT
~~~

Clients can send:

~~~http
GET /public/products/42 HTTP/1.1
If-None-Match: "product-42-v19-json-en"
~~~

If the resource's **current** representation matches the validator per HTTP rules, origin can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-42-v19-json-en"
Cache-Control: public, max-age=60
Date: Sat, 05 Dec 2026 03:01:00 GMT
~~~

`304` carries no resource representation body and lets caches reuse stored bodies with updated metadata per rules. A `304` can extend how long a response is considered fresh **after valid revalidation**, not let origin arbitrarily extend unchecked stale snapshots.

### ETag Is Not a Clock

ETag identifies a representation/version under validator semantics; it **carries no inherent time info** unless designed that way. An ETag from `sourceVersion` is valid only if the version increments whenever **observable representations** change—including locale, view, schema/serialization, or content-affecting permissions.

### Weak vs. Strong Validators

- Strong ETags assert stricter representation equivalence, normally requiring matching representation bytes per HTTP rules.
- Weak ETags carry the `W/` prefix for semantic equivalence where suitable, and do not qualify for strong comparisons like `If-Match`.
- `If-None-Match` uses weak comparison for cache validation, whereas conditional mutations follow stricter semantics.

**Never write `ifNoneMatch.equals(currentEtag)` for general cases**: headers can contain tag lists, `*` wildcards, and weak validators. Use standard HTTP framework helpers or tested parsers.

## 11. Why Can `304` Still Make Users See Stale Data?

~~~text
10:00  DB version 18, Redis cache v18, origin returns ETag "v18".
10:01  DB commits version 19; Redis invalidation fails.
10:02  Browser sends If-None-Match: "v18".
10:02  Controller reads Redis v18 (stale), matches ETag, returns 304.
10:02  Browser extends reuse of body v18 per HTTP metadata.
~~~

Instead of refreshing, the conditional request **falsely confirmed** the stale snapshot's validity. The root bug was checking the validator against an insufficiently fresh cache, not `304` itself.

### Conditions to Return `304` Safely

1. The **current** resource/representation must be determined under the freshness/consistency contract.
2. If read from L1/L2, the entry must have valid **`sourceVersion`/`hardDeadline`** and not belong to an invalidated generation.
3. If the contract requires knowing the latest commit, revalidate against the source or a **trusted version/watermark**; an L1 hit alone is insufficient.
4. Only then evaluate `If-None-Match`/`If-Modified-Since` and pick `304` or `200`.
5. Headers on `304` must reflect valid caching metadata; never set `max-age` longer than remaining freshness when enforcing source `hardDeadline`s.

A valid `304` is a **grounded revalidation**, not a shortcut skipping source checks.

## 12. Pick One Source of Truth for Freshness: Source Version and hardDeadline

Instead of letting every tier treat its receipt time as "when data was created," attach a **`CacheEnvelope`** to copies:

~~~java
record CacheEnvelope<T>(
    T payload,
    long sourceVersion,
    Instant sourceValidatedAt,
    Instant hardDeadline,
    String representationVersion
) {}
~~~

Fields:

- `payload`: returned data, e.g., `ProductDto`.
- `sourceVersion`: trusted resource version at source, not a cache hit counter.
- `sourceValidatedAt`: when the info was verified per source contract.
- `hardDeadline`: timestamp after which **the snapshot must never be advertised as fresh**.
- `representationVersion`: separates HTTP representation schema/locale/format; combinable into ETag.

A copy loaded into Redis at 10:00 with `hardDeadline` 10:05 and promoted to Caffeine at 10:04:50 **must keep `hardDeadline` 10:05**, never resetting to 10:09:50. An HTTP response built at 10:04:50 can only be advertised fresh **until 10:05**, unless revalidated against the source for new metadata.

### No Single hardDeadline Fits Every Product

Examples:

| Data | Assumed contract | Design approach |
| --- | --- | --- |
| Public product description | May lag up to 5 minutes | Hard age 300s, HTTP TTL ≤ remaining |
| Display price before ordering | May lag 30s | Hard age 30s, or `no-cache`/revalidate |
| Checkout price | Must verify at order commit | Never rely on public HTTP cache for final price |
| Access permissions/revocation | Cannot tolerate staleness on certain ops | `private, no-store` + auth/source checks |
| Fingerprinted JS/CSS | URL changes on content change | Long HTTP freshness + `immutable` with versioned URLs |

`hardDeadline` is a **data-age policy from verification time**, not an absolute proof no newer commit happened meanwhile. If business requires "never serve old versions right after any commit," add **guaranteed invalidation, version barriers, or fresh source revalidation** beyond TTLs.

## 13. Freshness Budget Allocation Formula

Suppose the contract allows snapshots **at most `F=300` seconds from source verification**.

Let:

- `t_v` = time snapshot was validly verified.
- `D=t_v+F` = `hardDeadline`.
- `t_r` = time the app prepares the HTTP response.
- `ε` = safety margin for clock skew, transport delay, and processing time.

Remaining freshness budget:

\[
B_{\mathrm{remaining}} =
\max(0,\ D-t_r-\varepsilon)
\]

If you want at most `B_b=60` seconds in browsers and `B_s=120` seconds in shared caches:

\[
T_{\mathrm{browser}} =
\min(B_b,\ B_{\mathrm{remaining}})
\]

\[
T_{\mathrm{shared}} =
\min(B_s,\ B_{\mathrm{remaining}})
\]

**Numeric example:** snapshot verified at 10:00:00, `D=10:05:00`. App builds response at 10:04:30, leaving 30s; before subtracting safety margin, browser must get `max-age≤30` and shared cache `s-maxage≤30`, despite 60s/120s defaults. With 25s left after margin, emit at most 25s.

### TTLs Must Never Exceed hardDeadline

For data stored across Redis/Caffeine:

\[
T_{\mathrm{L1,effective}} =
\max(0,\min(T_{\mathrm{L1,configured}},D-t_{\mathrm{put}}))
\]

\[
T_{\mathrm{L2,effective}} =
\max(0,\min(T_{\mathrm{L2,configured}},D-t_{\mathrm{put}}))
\]

This bounds entry lifetime **when inserting into the cache tier**; on reads, still verify version and `hardDeadline` when correctness matters. Provider TTLs alone do not ensure awareness of commits/transactions.

### Do Not Add TTLs as Independent Sequential Windows

Suppose browser `max-age=30` and CDN `s-maxage=120`. Under standard HTTP caching, response `Age` grows in the shared cache, so browsers receiving from the CDN **do not start a brand-new response age**. You cannot blindly sum `120+30` for a properly forwarded response. Problems occur when **an origin/gateway builds a fresh response from a stale snapshot with a new `Date`/TTL**, or an intermediary mishandles `Age`/metadata and "rejuvenates" old data.

## 14. Java Example: Safely Calculating Remaining TTL

A Spring-independent helper:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

final class FreshnessBudget {
    static long remainingSeconds(
            Instant hardDeadline,
            Clock clock,
            Duration safetyMargin) {
        Instant nowWithMargin = clock.instant().plus(safetyMargin);
        Duration remaining = Duration.between(
            nowWithMargin, hardDeadline);
        // Never round a fractional second up into an extra fresh second.
        return Math.max(0, remaining.getSeconds());
    }

    static long cappedSeconds(long remaining, long configuredMax) {
        return Math.min(Math.max(0, remaining),
                        Math.max(0, configuredMax));
    }
}
~~~

Illustrative code assumes valid `hardDeadline`, non-negative `safetyMargin`, and no time overflow; production must validate parameters. `Duration.getSeconds()` truncates whole seconds downward for positive durations without rounding up; negative durations clamp to 0.

### Calculation Table for hardDeadline 10:05

| Response prep time | Snapshot age | Remaining budget (pre-margin) | Valid HTTP max-age if default=60 |
| --- | --- | --- | --- |
| 10:00:00 | 0s | 300s | 60s |
| 10:02:00 | 120s | 180s | 60s |
| 10:04:30 | 270s | 30s | 30s |
| 10:04:55 | 295s | 5s | 5s |
| 10:05:00 | 300s | 0s | Must not serve as fresh |

Crucial final row: when budget reaches 0, **never just emit `max-age=0` and return a stale copy as valid**. Revalidate/reload the source, serve stale only within an approved stale-grace policy, or return a contract-defined error.

## 15. Spring MVC: Building HTTP Responses Based on Data Age

Example controller for a **public catalog** contracted for caching:

~~~java
import java.time.Clock;
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/public/products")
class PublicProductController {
    private final ProductReadService products;
    private final Clock clock;

    PublicProductController(ProductReadService products, Clock clock) {
        this.products = products;
        this.clock = clock;
    }

    @GetMapping("/{id}")
    ResponseEntity<ProductDto> get(@PathVariable long id) {
        // readValidated() must reject expired/stale metadata.
        CacheEnvelope<ProductDto> entry = products.readValidated(id);

        long remaining = FreshnessBudget.remainingSeconds(
            entry.hardDeadline(), clock, Duration.ofSeconds(2));
        if (remaining <= 0) {
            // Never emit a stale 200 merely because a DTO exists in cache.
            throw new FreshnessUnavailableException();
        }

        long browserTtl = FreshnessBudget.cappedSeconds(remaining, 30);
        CacheControl cc = CacheControl
            .maxAge(Duration.ofSeconds(browserTtl))
            .cachePublic();

        return ResponseEntity.ok()
            .cacheControl(cc)
            .eTag(products.etagFor(entry))
            .body(entry.payload());
    }
}
~~~

`ProductReadService`, `FreshnessUnavailableException`, and `etagFor` are illustrative abstractions; implement source version verification, serializer/representations, and exception mapping. Exact `CacheControl`/`ResponseEntity` APIs depend on Spring version—compile and integration-test against real dependencies.

### Shared Cache TTL

On public endpoints behind a CDN needing separate `s-maxage`, use Spring APIs or set the `Cache-Control` header per your Spring version; avoid emitting **two conflicting headers** with different values without knowing how proxies parse them. Desired format:

~~~http
Cache-Control: public, max-age=30, s-maxage=90
~~~

Yet both 30 and 90 must be **capped by actual remaining freshness** of the snapshot. Keep policy decisions in one place per route/representation so controllers and gateways do not emit conflicting TTLs.

### Never Inject Cache Headers Globally via Arbitrary Default Filters

A global filter injecting `Cache-Control: public, max-age=600` onto all responses can turn profile, session, or checkout pricing pages into shared-cacheable content. Decide public/private and TTLs per **endpoint contract**, then verify final headers past all filters, interceptors, API gateways, and CDNs.

## 16. Spring Cache: Backend TTLs Remain Configured Independently

Using Caffeine L1:

~~~java
Cache<ProductKey, CacheEnvelope<ProductDto>> l1 =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .build();
~~~

Redis L2 via Spring Data Redis:

~~~java
RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(2))
        .computePrefixWith(name -> "app:v2:" + name + "::")
        .disableCachingNullValues();

RedisCacheManager manager = RedisCacheManager
    .builder(connectionFactory)
    .cacheDefaults(config)
    .build();
~~~

**Neither configuration creates a multi-level read-through cache automatically.** `CompositeCacheManager` primarily picks one manager by cache name rather than performing L1 → L2 → source population. Two-tier behavior requires an explicit cache adapter/service.

### Common Conflict Points

- `Caffeine expireAfterWrite(30s)` can expire earlier than HTTP `max-age(300s)`; clients keep old copies even after the server loaded new data.
- `Redis entryTtl(2m)` can outlive a 20-second `hardDeadline` if the app promotes stale metadata unchecked.
- `CacheManager` applies one TTL across entries; **per-entry remaining TTL** may need `Expiry`/custom adapters or read-time `hardDeadline` checks.
- Post-commit backend invalidation **never sends purges** to CDNs/browsers.
- Backend cache hits can mask missed DB updates if the app relies on TTL without version barriers.

Therefore, never compare just `max-age ≤ Redis TTL` or `Caffeine TTL ≤ Redis TTL`. Those inequalities can help optimize paths, yet **do not guarantee freshness** unless source validation timestamps are preserved.

## 17. Choosing TTLs per Endpoint Type

| Endpoint / resource | Reasonable starting HTTP policy | Backend cache | Primary risk |
| --- | --- | --- | --- |
| `GET /public/catalog` changing per minute | `public`, short `max-age`, `s-maxage` within hard budget, ETag | Caffeine/Redis with versions + TTLs | CDN/browser stale post-update |
| `GET /public/products/{id}` | Public-cacheable per contract, ETag revalidation | Product versions/`hardDeadline` | `304` falsely confirming stale Redis |
| `GET /me/profile` | `private, no-store` if sensitive | If backend-cached, separate key/permission scope and invalidation | Data leak / revoked access |
| `GET /account/balance` | Usually `no-store` + business source consistency | Never rely on cache for final balance decisions | Stale financial data |
| `GET /search?q=...` | Short/conditional, or non-public if personalized | Admission, canonical query keys, dependencies | High cardinality, query membership |
| `GET /assets/app.3f7a.js` | `public`, long `max-age`, `immutable` with URL fingerprint | CDN/static storage; no Redis DTO needed | Deploy reusing URL for new content |
| `GET /permissions` | Usually `private, no-store`/revalidate per contract | Versions/authorization checks | Revocation failing to take effect |

These are **design suggestions**, not mandatory rules. Product contracts, personal data rules, and org policies may be stricter. Top rule: **endpoints varying by permissions/users must never share public HTTP cache keys by default**.

## 18. Vary: One URL Does Not Mean One Representation

A response can vary by `Accept-Language`:

~~~http
Vary: Accept-Language
Cache-Control: public, max-age=60
ETag: "product-42-en-v19"
~~~

On a Vietnamese request:

~~~http
Accept-Language: vi
~~~

the response carries its own ETag `"product-42-vi-v19"`. Shared/browser caches inspect `Vary` to know which request headers affect selecting cached representations.

### Fields Affecting Cache Keys

- `Accept-Language` or language in URL.
- `Accept` (JSON/HTML or alternative formats).
- Tenant/market/currency/region when altering content.
- Authorization/permission scope if personalized.
- Query parameters, path versions, and canonical URLs.

`Vary` **does not replace authorization** and does not guarantee CDNs key accurately in every deployment. For user/secret-dependent responses, `private, no-store` is far safer than trying to put raw bearer tokens or cookies into shared cache keys.

### Cookies and Authorization Do Not Automatically Shield Against Bad Caching

Never assume "having `Set-Cookie` or `Authorization` means CDNs surely won't store it." HTTP caching defines directive exceptions for authenticated requests, and CDN configurations can override defaults. Test **User A → shared proxy → User B**, not just controller headers.

## 19. Immutable + Versioned URLs: When Long TTLs Make Sense

When static files are served under content-fingerprinted URLs:

~~~text
/assets/main.82f3c5.js
/assets/main.91a7d2.js
~~~

deploying new files produces **different URLs**. These resources can safely use long HTTP policies:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

**Critical condition:** never reuse an old URL for different bytes. If the path stays `/assets/main.js` and gets overwritten each deploy, a one-year TTL traps users on broken code for months. This pattern is completely different from `/products/42` changing at the same URL.

Never copy hashed-asset `immutable` policies onto dynamic endpoints just to raise hit rates.

## 20. Public Caching vs. Conditional Revalidation on User Data

A tiered policy approach:

~~~text
Public, versioned, low-risk:
  Browser/CDN may cache; HTTP validators reduce payload transfers.

Personalized yet privately cacheable:
  Browser private cache per contract; always revalidate when needed.

Security/financial sensitive:
  no-store in HTTP caches per conservative policy;
  any backend cache must enforce consistent auth/versions.
~~~

Even `private, no-cache` lets browsers store content and revalidate, unlike `private, no-store`. On revoked permissions, bodies might already sit in private caches; choose based on privacy/threat models, not latency alone.

**An endpoint serving personal documents does not become public just because two users happen to get the same ETag.** Maintain isolated cache keys/auth and risk-appropriate headers.

## 21. HTTP Conditional GET: Correct Processing Order

~~~mermaid
flowchart TD
    R[GET /products/42 with If-None-Match] --> A[Authorize / select representation]
    A --> B[Read cache envelope / revalidate source if needed]
    B --> C{Version/hardDeadline valid?}
    C -->|No| D[Revalidate or load from fresh-enough source]
    D --> E{Source valid?}
    E -->|No| X[Error/fallback per contract]
    E -->|Yes| F[Current representation + ETag]
    C -->|Yes| F
    F --> G{HTTP condition matches?}
    G -->|Yes| H[304 with accurate cache metadata]
    G -->|No| I[200 with body and accurate metadata]
~~~

Always determine the **current representation and access permissions** before deciding `304`. Otherwise, unauthorized callers can probe resource existence/versions via validators, or browsers get re-confirmation of no-longer-valid bodies.

### Precedence of If-None-Match and If-Modified-Since

Under conditional HTTP semantics, `If-None-Match` takes precedence over `If-Modified-Since` when both appear on GET/HEAD. Never evaluate only second-truncated timestamps when sub-second updates occur; explicit version-based ETags are easier to reason about.

### Never Treat ETags as Source Versions If They Do Not Actually Represent Versions

An ETag computed by hashing JSON output helps compare serialized bytes, yet **knowing current output changed** still requires checking sources/versions per freshness contracts. Spring's `ShallowEtagHeaderFilter` generates ETags from post-handler response bodies, yet **does not ensure Redis data was fresh** and never replaces version-based invalidation.

## 22. Post-Commit Invalidation: Deleting Redis Alone Is Not Enough

Product write flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Spring App A
    participant DB as Database
    participant R as Redis L2
    participant B as App B / Caffeine L1
    participant C as CDN / Browser
    U->>A: PUT price 149000
    A->>DB: UPDATE product v19
    DB-->>A: COMMIT OK
    A->>R: DEL product key
    A-->>B: publish invalidation v19
    A-->>C: CDN purge/tag invalidation if any
    A-->>U: committedVersion=19
    Note over C: Browser copy may remain fresh until max-age
~~~

Clearing each tier is not atomic with the database. Writing DB v19 then running Redis `DEL` / Pub/Sub / CDN purge can fail at any step. If an event drops, L1 or edge goes stale. Browser caches outside direct server control **are not** a key-value store you can wipe globally with Redis `DEL`.

### Three Invalidation Layers to Separate

1. **Business/source commit:** v19 actually committed with a source version.
2. **Server cache invalidation:** Redis and all JVM Caffeine holders notified or version-checked.
3. **HTTP edge/client:** CDN purge, shortened `max-age`, revalidation, URL versioning, and browser behavior.

If contracts require **all clients** to see v19 right after commit, a previously issued `max-age=600` violates that contract. Design **before issuing responses**: avoid long public caching on mutable/sensitive data, or version URLs and validate against trusted sources.

### After-Commit Listeners Do Not Guarantee Durable Delivery

Spring's `@TransactionalEventListener(phase = AFTER_COMMIT)` prevents firing for rolled-back transactions, yet crashing post-commit before purging still loses the operation. When events must not be lost, use **transactional outbox/CDC + reliable delivery + reconciliation**. Events must carry tenant, aggregate/version, affected groups, and defend against late-finishing old loaders.

## 23. CDN Purges and Hard Deadlines Are Different Tools

CDNs can purge by URL, tag, or pattern depending on provider. Purges **shrink stale windows**, yet cannot guarantee all browsers dropped their copies.

| Tool | Effect | Limitation |
| --- | --- | --- |
| Short `Cache-Control: max-age` | Bounds browser freshness | Increases revalidations/fetches |
| Short `s-maxage` | Bounds shared-cache freshness | Increases origin traffic |
| CDN URL purge | Deletes responses at managed edges | Propagation lag, API errors, never clears browsers |
| CDN surrogate-key/tag purge | Clears derived result groups if supported | Requires accurate tagging; provider-dependent |
| ETag/conditional GET | Saves payload when confirming unchanged | Does not force validation while fresh |
| Content-versioned URLs | New resource gets a new URL | Does not apply directly to unversioned dynamic URLs |
| Redis/Caffeine invalidation | Server reloads new version | Does not govern already-sent HTTP copies |
| Read-your-writes version barrier | Blocks origin from returning < committed version | Never runs if browser serves a fresh cache hit |

With `max-age=0` and revalidation reaching a version-accurate origin, browsers pick up changes on the next call—provided the CDN also never returns stale `304`s. For sensitive data, **`private, no-store`** is far simpler than elaborate purge pipelines.

## 24. Dual-Write Failure: Redis Cleared Yet CDN Purge Fails

~~~text
T1 DB commits product v19.
T2 DEL Redis L2 succeeds.
T3 App B Caffeine L1 invalidated.
T4 CDN purge times out or one edge lags.
T5 User GET served v18 by CDN.
~~~

T5 **does not contradict** tests showing Redis missed. The request never even reached Redis.

### Contract-Driven Design

- For public data tolerating bounded staleness: set `s-maxage` within the allowed window and treat purges as a **fast path**, not the sole correctness guarantee.
- For data needed immediately post-commit: forbid unvalidated shared/browser reuse; consider `no-store` or source-version validation.
- For outbox/purge retries: assign event IDs/idempotency and measure outcomes; retry purges appropriately while **never assuming browsers see purges**.
- Across CDNs/regions: test propagation separately; querying origin directly never proves edges cleared stale copies.

### The Post-Purge `304` Trap

Even after the CDN purges a URL, a subsequent request with `If-None-Match: "v18"` can still get a false `304` if Spring reads stale Redis v18 to check the tag. Both purges and conditional validation must rest on **trusted current version/generation sources**.

## 25. Stale Repopulation Propagates into Fresh HTTP Cache Entries

~~~text
10:00  Loader A starts reading DB product v18.
10:01  Writer B commits v19, invalidates Redis/Caffeine/CDN.
10:01  Loader A finishes late, writes v18 into Redis.
10:01  Spring App C reads v18, builds a new HTTP 200.
10:01  Spring stamps a new Date and max-age=300.
10:06  Browsers/CDN may still treat response v18 as fresh.
~~~

A stale entry was **amplified under a brand-new HTTP `Date`/TTL**. Blocking stale repopulation must happen **before emitting HTTP caching metadata**.

### Protect Both Cache Publishing and HTTP Responses

- Loaders from older generations **must not publish** post-invalidation, or must revalidate.
- Cache writes need **atomic `sourceVersion` comparisons** under concurrent writers.
- L1 rejects versions below the node's known watermark.
- Controllers emit only the remaining `max-age` if the payload is still valid.
- Conditional `304`s must never confirm v18 when v19 is mandatory.

**Per-key single-flight** cuts duplicate source loads yet **does not guarantee** the loader computed the newest version. Distributed locks/leases still require fencing.

## 26. HTTP Revalidation Does Not Mean Source Revalidation

A browser revalidates when its HTTP response goes stale:

~~~text
Browser holds response v18.
Browser -> GET If-None-Match: "v18".
Spring -> Redis L2 HITs v18, 10 seconds TTL left.
~~~

If business still permits v18 until `hardDeadline`, returning `304` is valid. Yet if the DB committed v19 and the request requires `minVersion=19`/strong freshness, **a Redis hit on v18 is insufficient** and `304` is wrong.

### Two Meanings of "Revalidation"

1. **HTTP revalidation:** origin verifies the representation still matches the client's validator.
2. **Source revalidation:** application verifies the cache entry meets source version/freshness contracts.

HTTP revalidation need not always query the DB if another trusted version/generation store exists, yet origin must have valid grounds. A cache hit lacking trustworthy metadata **never proves** the DB is unchanged.

### `If-Match` for Conditional Writes

PUT/PATCH can use `If-Match` with strong ETags to avoid lost updates. On precondition failure, return the standard HTTP error (e.g., `412 Precondition Failed`). This guards **source mutations**, never replacing GET TTLs. Never treat weak validators as strong inside `If-Match`.

## 27. HEAD and 304: Bodyless Responses Still Need Accurate Metadata

### HEAD

`HEAD` returns GET metadata per HTTP rules without sending a body. It checks resource metadata and updates cache metadata. Never implement `HEAD` with a shortcut emitting an old ETag unchecked just because "no body is sent."

### 304 Not Modified

`304` has no representation body, yet must carry metadata updating cached entries (`Date`, `ETag`, `Cache-Control`). **Confirming the representation still matches the client's validator must be proven first** before choosing `304`.

### 200 with New Body

When `sourceVersion` changes, return `200` with the new body and ETag. Whenever locale/currency/content negotiation changes representations, `ETag` and `Vary` must prevent mixing variants.

## 28. 404 and Negative Caching: An Easily Missed Tier

`404`s can be cached by HTTP caches per semantics or proxy rules:

~~~text
T1 GET /public/products/999 -> 404 stored by browser/CDN.
T2 A INSERTs product 999, DB commits.
T3 Redis negative cache invalidated.
T4 Browser/CDN still returns stale 404 without calling Spring.
~~~

- For resources likely to appear quickly after INSERT, control **HTTP caching policies for `404`s** explicitly, not just Redis negative TTLs.
- Distinguish source-confirmed `NOT_FOUND` from `503`/timeouts/Redis errors; never cache load errors as "absent."
- `404`, `410`, redirects, and other statuses have distinct caching rules; never assume all errors skip caching—or all cache.
- For permission-dependent data, error responses can leak existence; use `private, no-store` if policy requires.
- If proxies retain `404` within freshness windows, `INSERT` alone won't clear them; use purges/revalidation/short TTLs.

### Never Turn 503 into Negative Data

~~~text
Redis timeout -> loader fails -> controller returns 503.
A CDN caching generic error statuses can retain error responses
unless caching policies are properly constrained.
~~~

Infrastructure failures must stay classified clearly, never becoming `ABSENT`/`EMPTY`. When testing INSERT/DELETE, verify both backend negative caches and HTTP-cached `404`s.

## 29. `stale-if-error` Must Have Business Boundaries

Shared caches can serve stale on certain errors if `stale-if-error` and configs allow. This **boosts availability** for low-risk catalogs, yet is dangerous for checkout prices/stock needing transactional accuracy.

~~~text
Public catalog:
  Fresh up to 60 seconds old.
  Allows bounded stale-if-error window.
  Hard business deadline must cover total served age.

Checkout:
  Price and inventory must be verified at transaction creation.
  Never use stale CDN responses for final checkout pricing.
~~~

If source validation's `hardDeadline` is 90 seconds yet config uses `max-age=60, stale-if-error=120` allowing stale up to 180 seconds, the policies **conflict**. Shorten grace, lower fresh age, or disable stale serving.

Network timeouts, unreachable origins, 5xx, `must-revalidate`, and CDN configs alter stale serving differently. **Test the real proxy/CDN**, rather than inferring behavior from Spring header strings alone.

## 30. Cache Stampedes at the HTTP–Application Boundary

When many browser responses expire together, CDNs generate many revalidations; if L1/L2 miss simultaneously, DB load spikes:

~~~mermaid
flowchart LR
    U[10,000 browser reads] --> C[CDN revalidation]
    C --> A[Spring 20 JVMs]
    A --> L1[Caffeine MISS]
    L1 --> L2[Redis MISS]
    L2 --> D[(Database)]
~~~

| Measure | Protection scope |
| --- | --- |
| Staggered refreshes / TTL jitter where valid | Many keys expiring together |
| CDN request collapsing | Concurrent HTTP revalidations on same edge cache key |
| `stale-while-revalidate` if contract permits | Cuts latency during stale grace |
| Caffeine single-flight | Duplicate backend loads on same key in one JVM |
| Redis shared L2 | Multiple JVMs reuse loaded values |
| Distributed coordination | Reduces duplicate source loads across JVMs via leases/fencing |
| Source semaphores / rate budgets | Many distinct keys missing |
| Retry budgets / circuit breakers | Prevents retries from amplifying Redis/DB outages |

Never let `stale-while-revalidate` legitimize responses past `hardDeadline`. Edge coalescing on one URL also does not bound thousands of distinct URL/tenant/query keys.

### TTL Jitter and Hard Freshness

With a 300s business cap, subtractive jitter (`240..300`) spreads expirations without exceeding the limit. Additive jitter (`300..360`) can push entries past deadlines unless allowed. In HTTP, also account for `Age` and revalidation rules so old snapshots never "look younger."

## 31. HTTP Revalidation: Cuts Bytes, Not Always Source Work

A browser sends a conditional request:

~~~http
GET /public/products/42 HTTP/1.1
If-None-Match: "product-42-v19-json-vi"
~~~

If origin has a cheap authoritative version source, `304` **cuts payloads and serialization** sharply. Yet if checking whether DB is v19 or v20 still requires querying the DB, source check counts **may not fall** in step with the `304` rate.

| Metric | Meaning |
| --- | --- |
| HTTP `200`/`304` rate | Share of conditional revalidations avoiding body sends |
| Response bytes/network egress | Transmission cost |
| Source version checks/s | How many origin/DB verifications run |
| Caffeine L1/Redis L2 hit rates | Whether backend caches truly cut source load |
| HTTP p95/p99 | Whether revalidation slows clients down |
| Stale validator rejections | Whether `304` on invalidated versions is blocked |

A cheap `304` falsely confirming stale Redis **fails correctness**. A `200` from the fresh source uses more bytes yet is right.

## 32. Gateway/Filter Headers Can Override Policy

Suppose a controller emits:

~~~http
Cache-Control: private, no-store
~~~

yet the gateway applies a rule:

~~~text
All GET /api/* -> force public max-age=300 at CDN.
~~~

The final response violates service intent, risking cross-user leaks if cache keys lack auth scopes. Conversely, a filter slapping `no-store` onto all routes kills public CDN hits and dumps load onto Redis/DB.

### Verify Final Responses at Every Hop

1. **Spring controller/filters:** what are the final post-filter headers?
2. **Ingress/reverse proxy:** does it override/strip/append `Cache-Control`, `Age`, `ETag`, `Vary`?
3. **CDN:** cache keys, TTL overrides, authenticated paths, status policies, purge semantics?
4. **Browser:** does it serve from memory/disk HTTP cache without sending network requests?

A unit test asserting `ResponseEntity.getHeaders()` **does not prove** edge policies are right. Run HTTP integration tests along the real path.

## 33. DevTools and curl: Each Tool Observes a Different Tier

Inspecting origin HTTP headers:

~~~bash
curl -i http://localhost:8080/public/products/42
curl -i -H 'If-None-Match: "product-42-v19-json-vi"' \
  http://localhost:8080/public/products/42
~~~

Plain `curl` **keeps no browser HTTP cache between invocations**. Running it twice never proves browsers will revalidate as in production. Testing browser caching requires a real browser or cache-capable HTTP client.

### Observing the CDN Path

Through a CDN URL, record:

~~~text
HTTP status: 200 / 304 / error.
Cache-Control, Age, Date, ETag, Vary.
Version inside response body if present.
Provider-supplied CDN cache status if emitted.
Origin request count during the same window.
~~~

CDN-specific status is debug metadata, **not sole proof**. A CDN can HIT so Spring sees nothing; that is normal HTTP caching, yet complicates checking source freshness.

### Client Request Cache-Control: no-cache

A client can request revalidation per request directive semantics:

~~~http
Cache-Control: no-cache
~~~

This does not guarantee a misconfigured proxy obeys, nor does it ask controllers to clear Redis. It separates **HTTP-cached paths** from **HTTP-revalidated paths**, while backend source-version checks still follow contract.

### Disable Cache in DevTools

DevTools "Disable cache" mode helps test network paths yet **does not represent typical users**. Test once with normal production-like caching and once bypassing/revalidating to isolate whether staleness lives in the browser, CDN, or app.

## 34. Cache Keys, Vary, and Different Response Versions

An API serves multiple representations at one URL:

~~~text
GET /products/42 Accept-Language: vi
  -> Vietnamese product name, ETag "p42-v19-vi".

GET /products/42 Accept-Language: en
  -> English product name, ETag "p42-v19-en".
~~~

If the server emits `Vary: Accept-Language` yet Redis L2 keys only by `product:42` storing localized DTOs/JSON, representations still mix **inside** the app. Conversely, if Redis separates locales yet the CDN ignores `Vary`, representations mix **outside** the app.

### Two Parallel Key Scopes

- **Application cache key:** tenant, ID, locale/market, schema, permission scope, and any result-affecting inputs.
- **HTTP cache key:** URL, eligible method, request headers listed in `Vary`, and CDN config; never mix private users.

If Redis caches only a **locale-neutral domain product** and localization runs post-hit, Redis keys need not include locale. Still, **ETags** must match the final output representation, not merely the domain product version.

### Never Turn Tokens into Cache Keys

Avoid embedding raw `Authorization`/cookies/tokens/PII in Redis keys, CDN debug logs, or metric labels. For user-specific responses, `private`/`no-store` with clean auth boundaries beats error-prone complex shared keys.

## 35. Measurement: Never Look Only at Redis Hit Rate

A service can boast 99% Redis hits while users still see stale data from **browser HTTP hits**; or 98% CDN hits yet crush the DB during synchronized expiry revalidation waves.

| Metric | Source | Question answered |
| --- | --- | --- |
| Browser memory/disk cache hits | Browser/RUM/DevTools tests | Are requests skipping the network entirely? |
| CDN shared cache hit/miss/expired | CDN/proxy | Is the edge serving stale copies? |
| CDN `Age` p50/p95/p99 | Response samples | How old are edge-served HTTP responses? |
| HTTP `200`/`304` responses | Ingress/app/CDN | How many body bytes did conditional validation save? |
| Route `Cache-Control` policies | HTTP integration tests | Are `public`/`private`/`no-store` ever mixed up? |
| Caffeine L1 hit/miss/eviction | JVM metrics | How many calls still fall through to L2? |
| Redis L2 hit/miss/expiration/eviction | Redis/client metrics | Do L1 misses reuse Redis effectively? |
| `origin_loads_total` | Repository adapter/DB | How many DB calls did caches actually eliminate? |
| `source_version_check_total` | Version service | Do `304`s still trigger many DB checks? |
| `cache_envelope_age_seconds` | L1/L2 read adapter | How long since source snapshot verification? |
| `freshness_remaining_seconds` | Controller/policy | Are responses granted too much `max-age`? |
| `stale_version_reject_total` | RYW/validator path | Are stale hits caught and rejected? |
| `invalidation_applied_total` | Redis/Caffeine/CDN pipeline | Does every tier receive post-commit invalidation? |
| `cdn_purge_failures_total` | Publisher/purge relay | Are purges hitting dual-write gaps? |
| HTTP p95/p99, 5xx, bytes | Gateway/application | Does revalidation degrade SLOs? |
| JVM CPU/GC, Redis RSS/CPU | Runtime metrics | Does added caching stay within resource budgets? |

### Never Confuse Hit Rate Denominators

Let:

- `Q` be total user reads.
- `h_B` be the fraction served by browsers with no network request.
- `h_C` be the CDN HIT ratio on requests hitting the network.
- `h_1` be the L1 HIT ratio on requests reaching Spring.
- `h_2` be the L2 HIT ratio on L1 misses.

In a simplified model (every miss triggers one source call; no retries, coalescing, or conditional checks):

\[
Q_{\mathrm{DB}} =
Q(1-h_B)(1-h_C)(1-h_1)(1-h_2)
\]

This is an **estimation model**, not an exact formula when `304`s, background refreshes, TTL jitter, multiple representations, retries, or uncached paths exist. Still, it clarifies why an isolated Redis hit rate never tells the full story of source cost and freshness.

### Freshness Must Be Measured Separately from Performance

An HTTP response with `Age=20` can wrap a source snapshot already 240 seconds old. Tracking `Age` alone misleads. Measure versions/`hardDeadline`s at origin and optionally use **test-only debug headers** (no PII) to compare:

~~~http
X-Test-Source-Version: 19
X-Test-Snapshot-Age-Seconds: 240
X-Test-Cache-Tier: redis
~~~

`X-Test-*` headers are strictly for test environments; never expose sensitive internal identifiers/metadata in public production responses. APM or test-harness freshness metrics must also account for clock skew and snapshot validation semantics.

## 36. Integration Testing: Must Traverse Real HTTP Caches

A trustworthy test topology:

~~~mermaid
flowchart LR
    T[Browser test / HTTP cache-capable client] --> P[CDN emulator / reverse proxy]
    P --> A[Spring Boot A]
    P --> B[Spring Boot B]
    A --> L1A[(Caffeine L1 A)]
    B --> L1B[(Caffeine L1 B)]
    A --> R[(Redis L2)]
    B --> R
    A --> DB[(PostgreSQL DB)]
    B --> DB
~~~

### Principles

- Run two **JVMs/containers** when testing multi-instance local cache invalidation; never substitute two threads in one Spring context.
- Use a **real HTTP caching proxy** or test environment faithfully modeling HTTP semantics, not fake response headers alone.
- Clients/browsers must actually cache; default `curl` keeps no browser cache.
- Give each test run isolated namespaces/fixtures; never touch production Redis or CDNs.
- Record response status, body/version, `Age`, `Cache-Control`, `Date`, `ETag`, `Vary`, and origin request counts.
- Test both **through the CDN** and **direct to origin** to isolate which tier is stale.

### Do Not Equate Header Assertion Tests with Enforcement Tests

A `@WebMvcTest` asserting `Cache-Control: max-age=60` proves only that the Spring controller set the header. It cannot tell whether the CDN overrides it to 600, whether browsers hold fresh copies, or whether Redis contains a snapshot past `hardDeadline`.

### Use Controllable Clocks

In service code, inject `Clock`/tickers so remaining-TTL math is deterministic without waiting in real time. Proxy `Age`/`Date` behavior, however, must be tested through an HTTP cache implementation or proxy test clock if supported. Avoid `Thread.sleep(60_000)` in CI for every TTL.

## 37. Test 1 — Caffeine/Redis Fresh Yet Browser Still Serves v18

~~~text
Given:
  Browser fetches GET /public/products/42 at 10:00.
  Response v18, Cache-Control: public, max-age=600.
  Source DB v18; L1/L2 may hold v18.
When:
  10:01 DB commits v19.
  10:01 Redis L2 and Caffeine L1 invalidated.
  Browser reads old URL at 10:02, still within freshness.
Then:
  Browser can return v18 without requesting origin.
  Test must flag HTTP policy as non-compliant
  if requirement is seeing v19 before 10:01:30.
~~~

**Fix:** align HTTP freshness windows with business contracts, using revalidation/`no-store` if needed. Re-test in normal browser caching mode with Disable cache OFF.

### Avoid False Assertions

A direct `GET` to origin after `PUT` returning v19 **does not prove** browsers holding v18 were fixed. Observe the full **browser cache → CDN → origin** path with identical URLs/headers/identity.

## 38. Test 2 — Never Extend Snapshots Across Tiers

Setup:

~~~text
Source validation at T0 = 10:00:00.
HardDeadline = 10:05:00.
Redis L2 holds envelope v18 and hardDeadline.
L1 A is empty.
T=10:04:50: A receives GET, fetches envelope from Redis.
~~~

Expectations:

1. L1 A stays valid only until 10:05:00, **not** 10:09:50.
2. Controller never emits `max-age=300`; only at most remaining budget minus margin.
3. If routed via CDN, `Age` and remaining freshness apply properly upon browser receipt.
4. At 10:05:00, the snapshot must revalidate/refresh or be rejected per contract.
5. With RYW/`minVersion`, all responses must also satisfy matching `sourceVersion`.

### Unit Testing the Helper Alongside End-to-End Integration Tests

~~~java
Clock clock = Clock.fixed(
    Instant.parse("2026-12-05T10:04:50Z"), ZoneOffset.UTC);
Instant deadline = Instant.parse("2026-12-05T10:05:00Z");

long remaining = FreshnessBudget.remainingSeconds(
    deadline, clock, Duration.ofSeconds(1));
assertEquals(9L, remaining);
assertEquals(9L, FreshnessBudget.cappedSeconds(remaining, 300));
~~~

This is a helper unit test assuming proper imports. Integration tests must verify **actual HTTP headers**, cache adapter behavior, and source values; helper unit tests alone never confirm CDN/proxy handling.

## 39. Test 3 — HTTP 304 Must Know the Source Version

~~~text
Given:
  Browser holds response v18 and ETag "v18".
  Redis may still hold v18 due to missed invalidation.
  DB commits version 19.
When:
  Browser sends If-None-Match: "v18".
Then:
  Origin must not return 304 if requirements mandate
  representation version 19.
  Must return 200 v19 or a valid source-contract error.
~~~

Variants:

- **Source unchanged:** origin verified version is still v18, so `304` is valid and saves bytes.
- **Lost Redis invalidation:** origin must never decide `304` solely from stale Redis v18 if contract requires seeing commit v19.
- **Different locale:** `vi` and `en` ETags cannot substitute for each other when representations differ.
- **`If-None-Match` tag lists/weak tags:** parser must obey HTTP conditional semantics rather than naive string checks.
- **HEAD:** metadata must also come from valid resources/versions.

**A test asserting HTTP 304 only on cache HIT is insufficient**; verify `304` when source is unchanged and **no** `304` when source changed.

## 40. Test 4 — HTTP 404 and Negative Caching After INSERT

~~~text
T0  GET /public/products/999 -> 404.
    Browser/CDN retains response per test policy.
    Redis L2 caches ABSENT with negative TTL.
T1  App A INSERTs product 999 and commits v1.
    Redis negative entry invalidated.
T2  Browser/CDN may still return cached HTTP 404.
~~~

Test **both lifecycles**:

1. Application negative cache: `ABSENT` evicted post-INSERT; new Redis/Caffeine lookup finds `FOUND(v1)`.
2. HTTP response cache: did the cached `404` retain freshness or get revalidated/purged?

If the test fails, inspect **HTTP status caching policies**, not just lowering negative Redis TTLs. Under RYW, clients must never keep seeing `404` from unverified browser-cached errors.

Also test Redis/DB timeouts: backends must return infrastructure errors, **never caching them as `404`/`ABSENT`** at any tier. For permission-scoped data, confirm `private, no-store` applies to both success and error responses.

## 41. Test 5 — CDN Purge Does Not Clear Browser Caches

~~~text
1. Browser A/B received response v18, still inside freshness window.
2. CDN edge and Redis/Caffeine are also warm.
3. Writer commits v19, invalidates Redis/Caffeine.
4. CDN URL purge succeeds.
5. Browser A reads the same URL before HTTP max-age expires.
~~~

Browser A may still see **v18** without contacting the CDN. Thus:

- Successful purges do not mean every browser immediately sees v19.
- Browser `max-age` must be short/conditional/`no-store` per contract **before emitting responses**.
- Switching to a new version via versioned URLs requires clients to learn the new URL.
- Derived cached URLs must be handled via dependencies/tags or revalidation, not just detail URLs.
- If the CDN purge API fails, idempotent retries help recovery yet still cannot delete private browser copies outside CDN control.

## 42. Test 6 — Public Caching Can Leak Data Between Two Users

~~~text
User A GET /api/me -> returns personal profile.
Gateway mistakenly sets public max-age=300.
Shared CDN caches response under key lacking auth scope.
User B GET /api/me with different identity.
~~~

Tests through a real proxy must confirm:

1. B **never** receives A's sensitive body, ETag, or metadata.
2. Policies match sensitivity, typically `private, no-store` for profiles.
3. `Vary`, cookies, `Authorization`, and CDN cache rules never create bad shared entries.
4. Redis/Caffeine keys also isolate tenants/permissions.
5. Cache hits never bypass authorization mistakenly placed inside method bodies.

Never put real raw tokens, cookies, emails, or user IDs into debug headers or metric labels.

## 43. Test 7 — Read-Your-Writes Across Browser, CDN, and Spring

~~~text
PUT App A /products/42 -> committedVersion=19.
GET App B /products/42?minVersion=19.
~~~

Pass criteria:

- No HTTP 200 response with version 18.
- Browsers cannot return a cached v18 copy for a request needing newer consistency; URLs/headers/policies must route the request through validation.
- L1/L2 version 18 must never be returned for `minVersion=19`.
- If a DB replica lags at v18, wait/route boundedly to a watermark-ready source or return a valid error.
- `If-None-Match: "v18"` must never become `304` when the contract requires v19.

Changing the query parameter to `minVersion=19` creates a distinct URL, yet **does not enforce a source version barrier on its own**. The server must verify the authoritative watermark.

## 44. Runbook When Users See Stale Data

### Step 1 — Gather Evidence

Record endpoint/representation, timestamp, response version/test ID, `ETag`/`Date`/`Age`/`Cache-Control`/`Vary`, proxy cache status if emitted, and region—**never capture raw tokens/cookies**.

### Step 2 — Verify Source and Contract

- Which version committed in the database?
- Is this request eventual-read or RYW/immediate?
- Is there read-replica lag?
- Did query membership or permissions just change?

### Step 3 — Walk Backward from Browser to DB

~~~text
Browser HIT?         -> max-age, private/public, Vary.
CDN HIT?             -> Age, s-maxage, purge, edge rules.
Spring origin HIT?   -> ETag, 200/304, auth, response headers.
Caffeine L1 HIT?     -> sourceVersion, hardDeadline, invalidation.
Redis L2 HIT?        -> TTL, key, value version, loader races.
DB read?             -> committed version, replica watermark.
~~~

### Step 4 — Inspect Invalidation and Races

- Was `@CacheEvict` bypassed by self-invocation?
- Did events fire post-commit or race pre-commit?
- Did App B miss a Pub/Sub message or reconnect gap?
- Did CDN purge fail or suffer propagation delay?
- Did a v18 loader finish after v19 and re-publish?
- Did the controller grant a fresh full `max-age` on a v18 snapshot?

### Step 5 — Fix the Right Tier

Depending on the contract, adjust browser/CDN TTLs, revalidation, versioned invalidation, or adapters preserving `hardDeadline`. If purging is needed, purge **selectively** rather than wiping all of Redis/edge and triggering a stampede. For cross-user leaks, immediately halt shared caching on the route per security procedures.

### Step 6 — Verify Recovery

Test through real browsers and CDNs like real users, **not just `curl` against origin**. Measure stale age, source query counts, p95/p99, cache hits, and `304` errors; never "cure" staleness by slamming all traffic into the DB beyond capacity.

## 45. Numeric Design Exercise: Splitting TTLs While Preserving One Deadline

**Problem assumptions:** a public product catalog tolerates snapshots up to **300 seconds from source verification**, not requiring linearizable reads; recently repriced products may lag within that window on browse screens, while checkout verifies fresh source prices.

Pick *ceiling* configured TTLs:

| Component | Max configured TTL | Rationale |
| --- | ---: | --- |
| Caffeine L1 | 30 seconds | Fast local hits without retaining copies too long |
| Redis L2 | 120 seconds | Shares copies across JVMs, sheds DB load |
| Browser `max-age` | 15 seconds | Browsers check back relatively often |
| CDN `s-maxage` | 60 seconds | Shared edge absorbs heavy traffic |
| Business hard age | 300 seconds | Snapshot age ceiling from source validation |

**These figures are strictly illustrative.** Measure real workloads, source costs, update rates, derived-cache TTLs, and security requirements. No universal TTL ratio suits every architecture.

### At T0, Just Verified

~~~text
T0 = 10:00:00, source version 18.
hardDeadline = 10:05:00.

L1 put  -> up to 30s.
L2 put  -> up to 120s.
HTTP    -> max-age=15, s-maxage=60.
~~~

If a browser receives the response from the CDN 40 seconds later, `Age` reflects resident/response age per HTTP semantics; the browser does not receive a fresh 15 seconds ignoring `Age`.

### When the Source Snapshot Is 290 Seconds Old

Suppose a cache adapter reads an **envelope still permitted for use** with `hardDeadline=10:05:00` at 10:04:50 (e.g., an entry verified per policy at T0 and retained near its deadline). TTLs must be clamped:

~~~text
Remaining source freshness = 10s (before safety margin).

Caffeine effective TTL <= 10s, never full 30s.
Redis effective TTL    <= 10s, never full 120s.
Browser max-age        <= 10s, never full 15s.
CDN s-maxage           <= 10s, never full 60s.
~~~

**If an adapter resets `sourceValidatedAt` to 10:04:50 merely because it hit cache, the design breaks right at metadata level.** Even perfectly clamped provider TTLs cannot protect against code "rejuvenating" timestamps.

### What If v19 Updates Before the Hard Deadline?

`hardDeadline` from T0 enforces only an age ceiling—it **never learns v19 committed automatically**. If the eventual contract allows staleness for the remaining time, v18 may remain temporarily valid until expiry. If a writer's request asks for `minVersion=19`, v18 must be blocked **immediately** without waiting 10 seconds. That belongs to `sourceVersion`/RYW and HTTP request validation, not the TTL table alone.

### Testable Constraint Inequalities

\[
\begin{aligned}
T_{\mathrm{L1}}&\leq D-t_{\mathrm{put,L1}}\\
T_{\mathrm{L2}}&\leq D-t_{\mathrm{put,L2}}\\
T_{\mathrm{HTTP,browser}}&\leq D-t_{\mathrm{response}}-\varepsilon\\
T_{\mathrm{HTTP,shared}}&\leq D-t_{\mathrm{response}}-\varepsilon
\end{aligned}
\]

These inequalities hold whenever entries must obey **hard freshness deadline D** with zero stale serving permitted past D. Compliant HTTP proxies must also account for `Age`/resident time; if stale grace is permitted, budget it explicitly within the overall business deadline.

## 46. Case Study: Backend Updated Yet Edge Still Sells Old Price on Screen

**Hypothetical setup:**

~~~text
8 Spring Boot pods.
Caffeine L1 expireAfterWrite 60s.
Redis L2 TTL 300s.
Browser Cache-Control max-age=600.
CDN s-maxage=900.
Spring @CacheEvict on price updates.
Database increments product version per commit.
~~~

### Incident

~~~text
09:00 Client X receives product v18, price 159000.
09:01 DB commits product v19, price 149000.
09:01 Redis DEL runs; Caffeine receives invalidation event.
09:02 Direct backend returns v19; integration tests pass.
09:04 Client X hits the same public URL and still sees v18.
09:05 Operator increases Redis TTL hoping to boost hit rate.
~~~

**Root cause:** `max-age=600` allowed the browser to retain v18, while `s-maxage=900` allowed the edge to hold it even longer where caching applies. Deleting Redis does not touch HTTP caches already holding responses. Raising Redis TTL solves nothing and lengthens stale retention when invalidations fail.

### Per-Tier Responsibility Analysis

| Tier | State | Conclusion |
| --- | --- | --- |
| DB | v19 committed | Source accurate |
| Caffeine | Invalidated | L1 was not serving Client X during browser HITs |
| Redis | DEL'd | L2 was not serving when browsers sent no requests |
| Spring origin | Returns v19 when called | Origin-only testing is insufficient |
| CDN | May hold v18 per `s-maxage` | Check `Age`/purges/rules |
| Browser | v18 still fresh per `max-age` | Sent no network request to learn v19 |

### Redesign

1. Separate **reference display prices** from **checkout prices**. Checkout must verify source/version.
2. Pick HTTP `max-age`/`s-maxage` short enough for the allowed eventual window; never emit 600/900 just because Redis TTL is 300.
3. Spring uses envelopes with `sourceVersion`/`hardDeadline` and emits remaining freshness on responses.
4. Emit representation-accurate ETags, returning `304` only when validators satisfy freshness/version contracts.
5. Clear Redis/Caffeine post-commit and **selectively** purge CDN where supported, never treating browser purges as a thing.
6. For actors who just updated, use version barriers or non-cached HTTP routes per consistency contract.
7. Test through browsers/CDNs, not just `curl` against origin.

### Success Criteria

- Browsers/CDN never serve stale beyond policy once responses are issued or deadlines pass.
- GET requiring `minVersion=19` never returns v18 or falsely confirms `304` for v18.
- Late loaders never republish old cached entries into fresh HTTP responses.
- Origin QPS, bandwidth, and p95/p99 stay in budget after shortening HTTP TTLs.
- Personalized responses never enter shared caches.

### What to Avoid

Never force `no-store` system-wide at the first bug, sacrificing HTTP caching benefits and slamming Redis/DB. Equally, never "raise TTLs everywhere" to hit a hit-rate target if data breaks freshness contracts. Base choices on **each route's sensitivity**, then benchmark the real cost.

## 47. Verification Matrix for HTTP and Application TTLs

| Scenario | Pass condition | Bug caught |
| --- | --- | --- |
| Browser hit inside freshness window | Stays within endpoint HTTP policy | Browser retains stale copy too long |
| CDN hit after browser request | `Age`/`s-maxage` reflect age, never reset | Edge resets metadata wrongly |
| CDN purge after DB commit | Edge updates/purges within policy; client cache follows own contract | Assuming CDN purge clears browsers |
| Redis/Caffeine invalidated | Origin loads new version on arrival | Missed L1/L2 evictions or stale loaders |
| Redis hit with near-deadline snapshot | HTTP `max-age` ≤ remaining budget | Origin gives full fresh TTL to old snapshot |
| L2→L1 promotion | Preserves `sourceValidatedAt`/`hardDeadline` | TTL reset on cache promotion |
| HTTP 304 when source unchanged | `304` carries accurate metadata, zero body download | Unnecessary body retransmission |
| HTTP conditional when DB version changed | Never `304` from stale validator | Extending stale responses wrongly |
| GET with `minVersion` after PUT | Never `200` with lower version or false `304` | Missing read-your-writes barrier |
| `If-None-Match` weak/list/wildcard | Honors conditional semantics | Broken raw string matching |
| `Vary: Accept-Language` | Never mixes `vi`/`en` representations | Missing variant in HTTP/cache keys |
| User A/B on `/me` URL | Zero shared cross-user bodies/metadata | Data leak via public caching |
| 404 → INSERT | Clients stop seeing `404` per contract | Negative caching at HTTP tier |
| Redis/DB timeouts | Never cached as absent/`404` | Load failures disguised as missing data |
| CDN `stale-while-revalidate` | Stale grace stays inside business hard deadline | Serving stale past allowed age |
| CDN `stale-if-error` | Grace limited to eligible data/risk policies | Checkout pricing using stale copies |
| Redis eviction prior to TTL | App has clean miss/reload path | Assuming keys always survive full TTL |
| Two JVMs + one CDN edge | No stale cache hits breaching contract | Treating Spring L1 as shared cache |
| Mixed old/new app serializers | Accurate ETags/keys/versions per representation | False-positive `304` or broken JSON |
| Query membership changes | Search results invalidated/revalidated properly | Deleting only product detail key |
| Permission changes | Never serves cached copy post-revocation | Authorization at wrong boundary |
| Synchronized TTL expiration | Origin QPS stays within budget | Stampede from CDN down to DB |
| CDN/ingress header override | Final wire response matches route policy | Passing controller unit tests while edge fails |

### Two Result Categories to Record

**Correctness pass:** valid data/versions/tenants and ages, accurate conditionals, zero data leaks. **Performance pass:** bandwidth/source load saved within CPU/GC, memory, latency, and retry budgets. Never call a route "well-cached" for high hit rates if correctness fails; never call turning off all caches a successful fix when source QPS fails capacity.

## 48. Guided Scenario Exercises

### Exercise A — Redis TTL Shorter Than Browser TTL

Redis retains product for 30s yet Spring returns `Cache-Control: max-age=600`. After 1 minute DB updates and Redis is invalidated; can browsers still see old data?

**Hint:** Yes. Browsers hold fresh HTTP responses and need not ask origin. Redis TTLs cannot alter responses already sent to browsers.

### Exercise B — `s-maxage` Longer Than `max-age`

Response carries `max-age=30, s-maxage=300`. For the same response, how do browsers and CDNs apply freshness differently?

**Hint:** Browsers use `max-age=30`; shared caches use `s-maxage=300` under HTTP semantics. Browsers receiving from CDNs must account for `Age` rather than resetting 30 seconds regardless of response age.

### Exercise C — 10 Seconds Remaining in Budget

Snapshot verified at 10:00, `hardDeadline` 10:05. At 10:04:50, Caffeine is configured for 60s, Redis 120s, and HTTP 300s. What effective TTLs may be granted?

**Hint:** At most 10 seconds each pre-margin, typically lower after safety margins; never emit fresh responses when remaining equals 0.

### Exercise D — `no-cache` vs. `no-store`

To let clients keep bodies yet verify before every reuse, pick which directive? To instruct compliant caches not to store responses, pick which?

**Hint:** `no-cache` allows storage yet mandates revalidation before reuse; `no-store` forbids storage per semantics. `private` forbids only shared storage, not browser retention.

### Exercise E — ETag from Stale Redis v18

DB commits v19; Redis still holds v18 due to lost invalidation. Browser sends `If-None-Match: "v18"`; controller reads Redis and returns `304`. Where is the bug?

**Hint:** Origin validated against an insufficiently fresh snapshot. Enforce reliable `sourceVersion`/generation/validation; never treat ETags as magic freshness.

### Exercise F — ETag by Locale

Product ID 42 and `sourceVersion` 19 are unchanged, yet Vietnamese and English JSON bytes differ. Can both share strong ETag `"p42-v19"`?

**Hint:** Must not when representations differ; strong validators must match representation bytes/semantics. Emit representation-specific ETags plus appropriate `Vary`/language URLs.

### Exercise G — `Age=240`

CDN returns `max-age=300, Age=240`. May browsers assume a full 300 seconds fresh from receipt?

**Hint:** No. In the simplified model ~60 seconds remain; real HTTP uses `current_age` math with `Date`/delays/resident time.

### Exercise H — CDN Purge Already Ran

Redis and CDN purged post-commit, yet Browser A still holds a fresh response under `max-age=600`. Does the purge force Browser A to drop it?

**Hint:** No. Browser caches are a separate tier not directly controlled by Redis/CDN purges.

### Exercise I — 404 After INSERT

Product 999 previously didn't exist; CDN cached `404`. A INSERTs 999 and deletes the negative Redis key. Why does B still see `404`?

**Hint:** HTTP `404` cache hasn't expired or been purged; govern negative HTTP response caching policies separately.

### Exercise J — stale-if-error

Business hard age is 90s; response uses `max-age=60, stale-if-error=120`. Does this config guarantee obeying the 90s hard age?

**Hint:** No. `stale-if-error` can stretch served age past 90s depending on config/implementation. Trim or disable grace when contracts forbid it.

### Exercise K — Caffeine Promotion from Redis

Redis returns an envelope 4m50s old; Caffeine uses `expireAfterWrite(300s)`. Is putting into L1 with fixed TTL safe for a 5-minute hard age?

**Hint:** No, without checking `hardDeadline` and clamping TTL/read paths. It risks serving snapshots past 5 minutes.

### Exercise L — HTTP Cache-Control and RedisCacheManager

Controller emits `s-maxage=300`. Does `RedisCacheManager` `entryTtl(Duration.ofMinutes(2))` auto-update to 5 minutes?

**Hint:** No. Both tiers configure independently unless the app builds explicit coordination.

### Exercise M — Public Caching on `/me`

Gateway puts `Cache-Control: public, max-age=300` on `/api/me`. User A and B call via CDN. What is the risk?

**Hint:** A's cached response can be served to B if shared keys/policies fail. Use `private`/`no-store` and test authorization/cache keys end-to-end.

### Exercise N — Source Version and HTTP 304

Spring uses `ShallowEtagHeaderFilter` and Redis-cached DTOs. Does the ETag filter guarantee bodies reflect the latest DB version?

**Hint:** No. The filter hashes whatever the app outputs; stale output still gets a stable ETag. Source validity is still required.

### Exercise O — `curl` Sees Fresh Yet Browser Sees Stale

`curl` directly against origin always shows v19, yet user browsers still show v18. Where should you inspect?

**Hint:** Browser memory/disk cache and CDN, `Age`/`Date`/`Cache-Control`/`ETag` headers, and the full edge path—not just origin.

### Exercise P — High Hit Rate Yet DB QPS Rises

CDN hit rate drops from 95% to 50% after lowering `s-maxage`. Redis L2 stays at 95% hits; does DB QPS definitely rise or fall?

**Hint:** Cannot infer from just two ratios. Account for browser hits, L1 hits, revalidation version checks, coalescing, retries, QPS, and key distributions; check live source counters.

### Exercise Q — Returning False `304` on an RYW Request

User PUTs v19 then GETs with `minVersion=19` and `If-None-Match: "v18"`. Backend L1 has v18 and returns `304`. Why is this broken?

**Hint:** `304` confirms the client may keep using body v18, older than the committed version. Validate versions before HTTP preconditions, returning `200` v19 or a bounded error.

### Exercise R — TTL Jitter

Base backend TTL is 300s and `hardDeadline` is exactly 300s. Is uniform jitter `[-60,+60]` valid?

**Hint:** Not without capping at `hardDeadline`; some entries reach 360s. Use subtractive jitter or cap remaining freshness.

### Exercise S — Derived Data

Search page contains `[42,51,63]`; INSERTing product 77 alters sort/page. CDN keeps the old search result despite `DEL product:77` in Redis. What must happen?

**Hint:** Invalidate queries/derived groups, version/snapshot memberships, CDN URLs/tags, and honor business freshness; deleting one product detail key is insufficient.

## 49. Production Rollout Checklist

### Contracts and Cache Policies

- [ ] Every route defines sensitivity, access permissions, freshness bounds, and eventual/RYW requirements.
- [ ] Separate **source snapshot age** from **HTTP response age** and physical retention time.
- [ ] Attach `sourceVersion` and `hardDeadline` (or equivalent verification) where strict freshness applies.
- [ ] Never reset `sourceValidatedAt` on Redis L2 HITs, Caffeine L1 HITs, or cross-tier promotions.
- [ ] Browser `max-age` never exceeds remaining snapshot freshness per business contract.
- [ ] Shared `s-maxage` never exceeds remaining freshness; never inspect browser `max-age` alone.
- [ ] Subtract safety margins for network latency/clock skew; never round remaining time up.
- [ ] Never serve entries as fresh past `hardDeadline`; define stale grace explicitly if permitted.
- [ ] Include `stale-while-revalidate`/`stale-if-error` inside maximum business age analysis where used.
- [ ] For immutable content-hashed URLs, guarantee old URLs are never overwritten with new bytes.

### Spring, Caffeine, and Redis

- [ ] `RedisCacheManager.entryTtl`, Caffeine `expireAfterWrite`, and HTTP `Cache-Control` treated as **distinct configurations**.
- [ ] `CompositeCacheManager` not mistaken for an automatic two-tier L1→L2 cache.
- [ ] Spring `@Cacheable` confirmed to run through proxies without self-invocation bypasses.
- [ ] `@CacheEvict`/`@CachePut` post-write use exact keys, cache names, and `CacheManager`s.
- [ ] JVM Caffeine L1s use proper invalidation/reconciliation rather than expecting Redis `DEL` to clear local RAM.
- [ ] Redis TTLs and evictions handled as normal cache misses, not conflated with business invalidation.
- [ ] Old loaders finishing post-commit guarded by fencing/version-aware publication.
- [ ] Never overwrite newer versions with older ones from read replicas or async refreshes.
- [ ] Never cache timeouts/exceptions as `ABSENT`/`EMPTY` or valid `404`s.
- [ ] Negative/derived caches maintain proper TTLs and invalidation on INSERT/UPDATE/DELETE.

### HTTP Semantics and Security

- [ ] Choose `public`, `private`, `no-cache`, `no-store` accurately per route and audience.
- [ ] Never set `public` merely because a route is GET, especially on profiles, sessions, or permissions.
- [ ] `Vary`/cache keys capture all headers and representation variants altering bodies.
- [ ] ETags match representations, locales/schemas/content negotiation, and source versions.
- [ ] `If-None-Match` parsed per HTTP semantics, not simple raw string equality.
- [ ] `304` returned only once current representation freshness is verified.
- [ ] `304` responses carry proper cache metadata and emit no representation body.
- [ ] HTTP caching policies for `404`/`503`/redirects and related statuses explicitly controlled.
- [ ] Requests with `minVersion` or RYW contracts never receive older versions from browsers/CDNs before reaching origin.
- [ ] Authorization executed on every request at the right boundary, never inside cache-skipped methods.
- [ ] Never log tokens, cookies, PII, raw keys, or high-cardinality user IDs in shared metrics/debug headers.

### Gateway/CDN and Operations

- [ ] Inspect headers **after** Spring filters, ingress, and CDN rules—not just `ResponseEntity`.
- [ ] Confirm CDN `Age`/`Date`/`Cache-Control` are not stripped/reset to create false freshness.
- [ ] CDN purges/tag invalidations have exact scopes, retries/idempotency, and metrics; never assume purges clear browsers.
- [ ] Pub/Sub gaps/reconnects have reconciliation or TTL/version fallbacks matching contracts.
- [ ] Outbox/CDC used when DB commits and invalidation events cannot decouple durably.
- [ ] Load shedding, single-flight/coalescing, and source load budgets guard simultaneous HTTP/CDN/backend expirations.
- [ ] Retry budgets/backpressure prevent dumping Redis outages straight onto the database.
- [ ] Measure browser/CDN/L1/L2 hits separately alongside HTTP `200`/`304`, origin QPS, p95/p99, and network bytes.
- [ ] Measure true source snapshot age/versions and rejected stale entries, not just HTTP `Age`.
- [ ] Test at least once through a **real HTTP cache** and once direct to origin to isolate differences.
- [ ] Test stale browsers post-server-invalidation, stale `304`s, `404`s post-INSERT, CDN purge failures, and cross-user isolation.
- [ ] Test backend TTL promotion, Redis eviction, delayed loaders, and `stale-if-error`.
- [ ] For multi-JVM/Redis Cluster, test cross-node invalidation/failover/topology rather than a single mocked JVM.
- [ ] Maintain a tracing runbook across browser → CDN → Spring → L1 → L2 → DB plus TTL/purge rollback plans.
- [ ] Never run `FLUSHALL`, mass CDN purges, or Redis/DB overload tests against production.

## Summary

**HTTP TTLs and application cache TTLs are not two names for the same clock.** `Cache-Control: max-age` governs HTTP response freshness in browsers, `s-maxage` governs shared caches like CDNs/reverse proxies, and `Age` tracks HTTP response age. Caffeine `expireAfterWrite` and Redis `EX`/`PX` bound entries in two separate storage tiers, while source commits/versions determine business validity. Clearing Redis does not clear browser copies, and refreshing Caffeine does not force CDNs to stop serving responses still fresh under prior headers.

To prevent conflicts, **start from the freshness/consistency contract**, attach **`sourceVersion`, `sourceValidatedAt`, and `hardDeadline`** to freshness-sensitive copies, and emit **remaining TTL** to Caffeine, Redis, and HTTP responses instead of resetting clocks on every hit. `ETag`, `If-None-Match`, and `304` make revalidation bandwidth-efficient, yet are valid only when the server confirms the current version; `304` must never extend stale Redis copies. For personalized/sensitive data, enforce `private`/`no-store` and authorization isolation instead of chasing shared cache hit rates.

Finally, treat after-commit invalidation, CDN purges, Pub/Sub/Streams/outboxes, TTLs, and read-your-writes version barriers as **complementary tools with distinct scopes**. Test through real browsers/CDNs and multiple Spring JVMs when scaling; measure **source versions/age, HTTP `Age`, per-tier hit/miss, origin QPS, `200`/`304` counts, p95/p99, CPU/GC, and rejected stale reads**. Only when **data is accurate, staleness is bounded, and source load is reduced** are your HTTP and application cache strategies truly aligned.
