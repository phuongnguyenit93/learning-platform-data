# Distinguishing Data Not Found from Transient Source Errors

> **Module:** DATA_CACHING · **Chapter:** Lookup and Loading

In a *cache-aside* read flow, not finding a **key in the cache** is normal: the application must read the data source and may then populate the cache. However, when reading the source, **the source reporting that an object does not exist** and **the source being unable to provide a reliable answer** are two completely different states. Confusing them can cause the system to return wrong HTTP 404s, store "does not exist" for too long, mask database outages, or unleash read waves that overload the source.

This lesson in the **DATA_CACHING** module focuses on preserving **correctness** when accelerating reads with Caffeine, Redis, or Spring Cache: defining explicit read outcomes, negative-caching only confirmed cases, bounding TTLs, invalidating when data appears, shielding the source during transient failures, and measuring impacts on latency, capacity, and source load.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **cache miss**, **source-confirmed not found**, and **indeterminate due to source error**.
2. Map those states accurately to business/HTTP results and cache-write policies.
3. Design *negative caching* using sentinels and short TTLs, and recognize when not to use it.
4. Handle timeouts, disconnects, rate limits, deserialization errors, replica reads, and permission changes without turning errors into negative results.
5. Write a failure-aware cache-aside read path using Spring Cache or an explicit cache layer.
6. Build test cases and metrics to detect false 404s, newly created data masked by negative caches, and source-overloading miss storms.

## 2. Three Core States That Must Never Be Merged

Consider the API:

~~~http
GET /api/products/735
~~~

The API needs product 735 for the current tenant. Three very different observable states exist:

| State | Meaning | Next Step |
| --- | --- | --- |
| **Cache miss** | No suitable cached copy exists, or the copy expired | Query authoritative source; **do not conclude yet whether product exists** |
| **Confirmed not found** | Authoritative source replied successfully that no object matches the read scope | Return "not found"; negative-cache only if policy allows |
| **Source unavailable / unknown** | Timeout, disconnect, exhausted connections, source failing, or answer unverifiable | Record error; execute bounded fallback/retry; **never cache as NOT_FOUND** |

For example, a database query that ran cleanly and returned 0 rows **may** justify concluding "does not exist within query scope". Conversely, a query that never finished due to a timeout offers zero proof that the ID does not exist.

A memorable rule:

> **"Not found in cache" only means "no cached copy yet"; "source reports not found" can be a business result; "source unreadable" is an unknown state.**

### 2.1. Do Not Confuse HTTP 404 with Infrastructure Failures

Typical mapping at the HTTP layer:

| Business / Infrastructure Condition | Common HTTP Status | Can Create Negative-Cache Entry? |
| --- | --- | --- |
| Product does not exist, confirmed by source for exact tenant/scope | `404 Not Found` | Conditionally yes |
| Client sends invalid ID/format | `400 Bad Request` | No; validate input before cache |
| User lacks permission to view resource | `403 Forbidden` or `404` under non-disclosure policy | **Never share a common NOT_FOUND sentinel** as if genuinely non-existent |
| DB temporarily unreachable, connection pool exhausted, downstream 503 | `503 Service Unavailable` (or suitable system error code) | No |
| Source read exceeded wait timeout | `503` or `504 Gateway Timeout` depending on gateway/architecture role | No |
| Source rejected due to quota/rate limit | `429 Too Many Requests` or suitably mapped dependency status | No |
| Object permanently deleted and API explicitly models that state | Possibly `410 Gone` | Only after confirming contract and freshness rules |

HTTP status is an **API output**, not a direct definition of cached values. An internal service may return domain-specific codes; the read layer's duty is preserving whether absence is "confirmed missing" or "unknown".

### 2.2. Not Every "0 Rows" Result Confirms Absence Reliably

Evaluate source reliability:

- Queries hitting the **primary** or a snapshot meeting consistency needs can confirm absence within the queried scope.
- A **lagging read replica** may not reflect a newly created record yet; "0 rows" shows replica state, not necessarily current truth.
- An asynchronously updated **search index** may not have indexed a new product yet.
- A downstream API returning 404 could stem from authorization or proxy routing, not necessarily "ID absent at authoritative source".
- A query filtering `active=true` returning 0 rows may mean **not visible in active listings**, rather than physically non-existent.

Thus "confirmed not found" is always scoped: **what was not found, in which dataset, at what time/consistency level, under which permissions**.

## 3. Cache-Aside Read Flow with Explicit States

### 3.1. Decision Flowchart

~~~mermaid
flowchart TD
    A["Read request"] --> B["Authenticate, validate scope, build key"]
    B --> C["Look up cache"]
    C --> D{"Cache lookup"}
    D -->|"Positive hit"| E["Return valid data"]
    D -->|"Valid negative hit"| F["Return NOT_FOUND per key scope"]
    D -->|"Miss"| G["Read authoritative source"]
    D -->|"Cache error"| H["Bypass or fail per policy"]
    H --> G
    G --> I{"Source read result"}
    I -->|"FOUND"| J["Cache positive value if appropriate"]
    J --> K["Return data"]
    I -->|"Confirmed NOT_FOUND"| L{"Negative caching allowed?"}
    L -->|"Yes"| M["Write NOT_FOUND sentinel with short TTL"]
    L -->|"No"| N["Do not write cache"]
    M --> O["Return NOT_FOUND"]
    N --> O
    I -->|"UNKNOWN / SOURCE_ERROR"| P["Do not write NOT_FOUND"]
    P --> Q["Return error or fallback per policy"]
~~~

The **cache error** branch does not always bypass unconditionally: it is a conditional policy choice. If every request bypasses Redis straight to the database during a Redis outage, the source can collapse from load spikes. Applications need timeouts, concurrency limits, and circuit breakers/backpressure.

### 3.2. State Table That Must Stay Separated

| Cache Lookup Result | Read Source? | Source Outcome | Write Cache? | API Outcome |
| --- | --- | --- | --- | --- |
| Valid positive hit | No | — | No | 200 with appropriate data |
| Valid negative hit | No | — | No | 404 per policy |
| Miss | Yes | FOUND | Write positive entry if permitted | 200 |
| Miss | Yes | Confirmed NOT_FOUND | May write short-TTL sentinel | 404 |
| Miss | Yes | TIMEOUT / UNAVAILABLE | **Never write NOT_FOUND** | Controlled error or agreed fallback |
| Cache error | Policy-dependent | FOUND | Can skip write when cache fails | 200 if source succeeds |
| Cache error | Policy-dependent | Fails too | No | Error; avoid hiding behind 404 |
| Corrupted cache payload | Re-read source if safe | Depends on source | Fix/evict entry per policy | Never silently convert into "does not exist" |

Here a **negative hit** is an entry intentionally recording "object does not exist"; it is **not** a cache miss. Separating the two counters shows whether caching actually blocks repeated missing-ID queries.

## 4. What Is Negative Caching and What Problem Does It Solve?

Negative caching stores **a confirmed negative outcome** for a bounded duration so subsequent requests do not ask the source the exact same question.

Suppose 600 requests/second continuously poll non-existent IDs due to a bot or buggy client, and 80% repeat the same keys within 10 seconds. With an appropriate sentinel, source reads can drop significantly; actual gains must be measured under real key distributions and hit rates within TTL.

Value example:

~~~text
Key: catalog:product-public:v2:tenant=17:id=9999

Value:
  kind: NOT_FOUND
  checkedAt: 2026-01-12T08:30:00Z

TTL: 10 seconds (illustrative only)
~~~

First call: cache miss → source reliably replies "not found" → write sentinel. Next call: cache hit on sentinel → return 404 without hitting source.

**Never use an ambiguous "null" string.** Bare `null` can be misread as "key absent", "missing field", "source returned null", or "decode error". Use a typed wrapper/envelope distinguishing `FOUND` from `NOT_FOUND`, or a separate negative cache with clear policies.

### 4.1. Positive and Negative Entries Have Different Lifecycles

| Aspect | Positive Caching | Negative Caching |
| --- | --- | --- |
| Value | Found data | Sentinel meaning "confirmed not found" |
| TTL | Based on update rate and tolerated staleness | Typically shorter since data **may appear** |
| When object is created | Positive cache populated from source | Must evict related sentinel or wait out TTL if business permits |
| When object is deleted | Stale positive copy needs eviction | Later reads may store sentinel once confirmed |
| When source errors | No fresh value produced | **Never create sentinel** |
| Major risk | Serving stale value | Returning 404 even though object already exists |

No single TTL fits every system. A 10–15 second sentinel may suit a public catalog yet be far too long if a user just created a resource and expects immediate visibility. Depending on the problem, **not negative-caching** can be the right call.

### 4.2. Rules for Writing a Sentinel

Write a negative entry only when **all** of these hold:

1. Authenticated and scoped appropriately by query/tenant; never mix results across users who must not share data.
2. Source replied cleanly and result semantics mean "does not exist", not timeout or insufficient permission.
3. Source replication/indexing/sync lag fits the conclusion, or a stronger source-recheck mechanism exists.
4. TTL and post-creation/restoration invalidation paths are designed.
5. Sentinel value has a distinct representation impossible to confuse with cache miss or valid empty responses.

For list APIs, an "empty list" can be a **successful HTTP 200 outcome**, not "404 for an object". Keep semantics exact per endpoint.

## 5. Transient Source Errors: Must Return an "Unknown" State

### 5.1. Errors That Must Never Become NOT_FOUND

- Database disconnect, exhausted connection pool, deadlock, or timeout.
- Downstream RPC/API returning `500`, `502`, `503`, `504`.
- Quota exhaustion or rate limiting, unless the protocol specifies another business outcome.
- Request canceled before the source returns a reliable answer.
- Response deserialization/parsing failure preventing knowing what the source returned.
- Unsynced replica when contract requires immediate read-after-write.

None of these prove the record is absent. Converting them to 404 creates a failure chain:

~~~text
DB timeout
    -> catch(Exception) { return Optional.empty(); }
    -> 404 for an object that still exists
    -> negative cache stores "NOT_FOUND"
    -> DB recovers yet API keeps returning 404 until sentinel expires
~~~

`catch(Exception) { return Optional.empty(); }` is an **anti-pattern**—do not use it. It destroys the distinction between "no record" and "indeterminate".

### 5.2. Retries Are Not Always Beneficial

Transient network errors can be retried, provided retries include:

- **Attempt caps**, per-attempt timeouts, and an overall request deadline.
- Backoff with jitter where appropriate; avoid synchronized instance retry storms.
- Retrying only safe/idempotent calls; an API "read" might still trigger downstream side effects, so check the contract.
- Circuit breakers or concurrency limits to avoid piling onto an overloaded source.
- Explicit classification of **non-retryable outcomes**: confirmed absent data, validation errors, permission denials.

Never loop indefinitely trying to turn an error into a result. If the source remains unavailable, surface an unavailable status with appropriate error codes and sufficient observability to investigate.

### 5.3. Conditional Fallback to Stale Data

Some systems permit *stale-if-error*: if a **previously confirmed positive value** exists, it can be served during an extra window while the source fails.

This is a **dedicated extension policy**, not built into cache-aside by default. Specify:

- Which objects permit stale fallback (e.g., public catalog descriptions) and which strictly forbid it (e.g., access permissions or sensitive financial data).
- Maximum stale age, how it is recorded, and how monitoring is notified.
- Whether the cache provider retains payloads after TTL expiry; many providers drop/hide entries once TTL expires.
- How requests refresh once the source recovers to exit stale mode.

**Never use an expired negative sentinel as justification to return 404 during a source outage.** That a resource once did not exist never proves it still has not been created.

## 6. Modeling Source Read Outcomes with Explicit Types

A clean read layer should express at least three states:

~~~text
SourceLookup<T> =
    Found(T value)
  | NotFound
  | Unavailable(error)
~~~

In Java/Spring, typical implementation uses:

- `Optional<ProductView>` representing a **successful source query** that either found or did not find a record.
- Separately classified exceptions representing **source unable to answer cleanly**, e.g., `DataAccessException` for data-access layer errors.
- Never catching all exceptions and returning `Optional.empty()`.

### 6.1. Spring Boot Example: Cache Positive, Never Cache Errors

An illustrative Spring Cache read path where the repository is assumed to scope results by tenant:

~~~java
public record ProductPublicView(
    long id,
    String name,
    long amountMinor,
    String currency
) {}
~~~

~~~java
@Service
public class ProductReadService {
    private final ProductRepository repository;

    public ProductReadService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productPublicViewV2",
        key = "#tenantId + ':' + #productId",
        unless = "#result == null"
    )
    public ProductPublicView loadPublic(long tenantId, long productId) {
        // Optional.empty() only when query completes with zero records.
        // DB errors must propagate to the error-handling layer.
        return repository.findPublicView(tenantId, productId)
                .orElse(null);
    }
}
~~~

Callers outside `loadPublic` can map outcomes:

~~~java
ProductPublicView view = productReadService.loadPublic(tenantId, productId);
if (view == null) {
    throw new ProductNotFoundException(productId);  // HTTP 404
}
return view;                                         // HTTP 200
~~~

If the repository throws an exception due to timeout/disconnect, the method never returns `null`; the exception routes to source-error handling (e.g., 503) via an appropriate exception handler. Spring Cache normally does not write cache entries when a method throws an exception. `unless = "#result == null"` guarantees **null results are not cached** here.

**Example limitations:**

- `ProductRepository`, error mapping, and permission checks must be implemented per the real application. This illustrates keeping the three states separate.
- Cached objects must align with tenant/permissions and schema; if views vary by locale or price tier, include those dimensions in the key.
- Calls must go through the Spring proxy for `@Cacheable` to work under default AOP; **self-invocation** within the same bean can skip the interceptor.
- TTL resides in provider configuration (Redis/Caffeine), not set by `@Cacheable` itself here.
- This example **does not negative-cache**, since sentinels need separate TTL and invalidation.

### 6.2. For Negative Caching, Use Explicitly Typed Values

The pseudocode below illustrates a cache store supporting per-write TTL, independent of Redis or Caffeine specifics:

~~~text
readProduct(tenantId, productId):
    authorize(tenantId, productId)
    key = "product-public:v2:tenant=" + tenantId + ":id=" + productId

    try:
        entry = cache.get(key)
    catch CacheUnavailable:
        record(cache_lookup_error)
        entry = MISS                       # bypass per policy

    if entry is FOUND(value):
        return OK(value)
    if entry is NOT_FOUND:
        return NOT_FOUND

    try:
        result = repository.findByTenantAndId(tenantId, productId)
    catch SourceTimeout or SourceUnavailable:
        record(source_error)
        return UNAVAILABLE                 # never set sentinel

    if result is FOUND(value):
        cache.putBestEffort(key, FOUND(value), ttl=5_minutes)
        return OK(value)

    if result is CONFIRMED_NOT_FOUND:
        cache.putBestEffort(key, NOT_FOUND, ttl=10_seconds)
        return NOT_FOUND
~~~

**Important assumption:** `repository.findByTenantAndId` must separate confirmed outcomes from timeouts, disconnects, and other exceptions. `putBestEffort` may ignore only **classified cache-write errors** when API policy permits; never swallow programming bugs or permission errors. If bypassing cache is disallowed due to source pressure or consistency, replace the cache-error branch with controlled failure.

### 6.3. Separate TTLs for Positive and Negative

With `@Cacheable` using one cache name and fixed TTL, positive and negative entries share that cache name's expiration policy. To assign different TTLs:

1. Use provider APIs (e.g., `RedisTemplate` with per-key TTL) behind a controlled abstraction.
2. Split into two separate namespaces/caches with clear TTL and lookup rules.
3. Use a cache supporting per-entry expiry if supported by provider and integration.

Each option adds invalidation complexity. Never stuff a sentinel into a normal DTO and hope a single `@Cacheable` picks the right TTL automatically.

## 7. Invalidation When New Data Appears

Negative caching carries a signature risk: **the record is created while the sentinel is still alive**.

Example:

~~~text
t0: GET product 9999 -> source returns NOT_FOUND -> cache sentinel TTL 30s
t1: POST creates product 9999 -> DB commit succeeds
t2: GET product 9999 -> hits old sentinel -> 404 (violates read-after-write expectation)
t30: Sentinel expires; next read sees the record
~~~

If the business requires creators to see data immediately at t2, design one of:

- **Evict the sentinel after create commits successfully**, across relevant keyspaces/tenants/locales/versions.
- Use key versions/generations so new requests miss old-generation sentinels.
- On paths requiring immediate consistency, bypass negative cache or read a sufficiently consistent source.
- If eventual consistency is acceptable, define a **specific staleness threshold** and matching TTL.

### 7.1. Race Between Loader and Creation Command

Even with post-commit eviction, this can happen:

~~~text
Request R                           Request W
---------------------------------   --------------------------------
MISS
Reads source, sees ID 9999 absent
                                    Creates ID 9999, commits
                                    Evicts NOT_FOUND sentinel
Writes new NOT_FOUND sentinel
Subsequent GET hits NOT_FOUND despite ID existing
~~~

Because R writes after eviction, the negative entry **reappears**. This is the negative-cache variant of stale repopulation in cache-aside.

Fixes depend on consistency needs: version/generation-guarded puts, versioned read sources, synchronizing loaders with writes, or disabling negative caching on strict paths. "Evict post-commit" is important, yet **does not by itself guarantee** eliminating every race.

### 7.2. Tenants, Permissions, and "Hiding Existence"

Suppose an API intentionally returns 404 when a user lacks permission to view a resource, hiding its existence. Caching that 404 under a key with only `productId` lets an **authorized** user get 404 from an unauthorized user's cached entry.

Safer options:

- Enforce permission checks at the right boundary prior to cache lookup, keeping cached values within a **shareable scope**.
- Include tenant and permission scope/groups in the key if they determine results, accounting for permission changes and invalidation.
- Never negative-cache "unauthorized" as a shared "does not exist".
- For sensitive data or rapidly changing permissions, consider skipping negative caching.

**Cache keys cannot replace authorization.** Even with fully scoped keys, applications must still enforce permission checks per policy.

## 8. Sources with Replicas and Eventually Consistent Data

With read replicas, search indexes, or event-driven projections, "not found" can be a **transient state caused by sync lag**, even when queries succeed error-free.

~~~text
t0: Primary DB commits product 735
t1: Read replica has not received new record yet
t2: GET via replica -> returns 0 rows
t3: App negative-caches for 60 seconds
t4: Replica catches up, yet requests still hit sentinel until TTL expires
~~~

Here the source did not "fail" with 503, yet "product absent" **violates read-after-write requirements**. Choose per consistency SLA:

| Requirement | Approach |
| --- | --- |
| Read right after create must see record | Route relevant reads to primary, use read-your-writes token/version, or bypass negative cache |
| Multi-second propagation lag tolerated | Keep sentinel TTL inside staleness budget and measure replica/index lag |
| Search results only need approximate freshness | Cache queries under separate freshness policy; separate empty lists from search errors |
| Resources tied to permissions or payments | Enforce appropriate guarantees; never negative-cache casually |

"Retry once on primary when replica returns not found" can help some flows, yet requires controlling primary load and verifying consistency rules; never apply blindly to all requests.

## 9. When the Source Fails: Protecting the System from Miss Storms

In cache-aside, every cache miss can reach the source. If the cache was cleared, TTLs expired en masse, or Redis went down, hundreds of requests can hit the source together:

~~~text
        Cache lacks entry / Redis error
                     |
            Many request misses
                     |
        DB / downstream / search cluster
                     |
        Growing queues, timeouts, 5xx errors
~~~

Never lower dashboard 5xx counts by deliberately returning 404 and caching sentinels: HTTP error charts may look "better", yet **correctness is broken**.

### 9.1. Common Protective Measures

| Measure | Purpose | What to Watch |
| --- | --- | --- |
| Per-key single-flight in one instance | Concurrent requests for same key share one load | Does not prevent cross-instance concurrent misses |
| Distributed load coordination | Reduces duplicate loaders across instances | Lock/lease, timeouts, dead owners, source still failing |
| Circuit breaker | Stops calling persistently failing source temporarily | Must never turn open state into "not found" |
| Bulkhead/concurrency limit | Protects connections/threads/DB | May have to reject excess requests with clear errors |
| Retry backoff + jitter | Prevents synchronized retry waves | Respect total deadline and attempt caps |
| Controlled TTL jitter/refresh | Smooths mass expirations | Does not cure concurrent misses on one hot key without coordination |
| Bounded stale-if-error | Preserves availability where staleness allowed | Follow freshness contracts; never casually serve stale negatives |

### 9.2. Negative Caching Also Needs Stampede Protection

If thousands of requests query a non-existent ID on an empty cache before the first sentinel is written, all can query the source together. Use single-flight/coordination just like positive caching. Only when the source confirms absence reliably should the sentinel be stored for the proper key scope.

With multiple tiers (Caffeine L1 → Redis L2 → DB), align sentinel representations, lifetimes, and invalidation across tiers. Evicting Redis while Caffeine holds an old negative entry can keep returning 404s.

## 10. Observability and Alerting Specifically for Negative Results

### 10.1. Counters to Separate

| Logical Metric | Labels/Categories to Separate | Purpose |
| --- | --- | --- |
| `cache_lookup_total` | `positive_hit`, `negative_hit`, `miss`, `error` | Never merge negative hits with misses |
| `source_lookup_total` | `found`, `confirmed_not_found`, `timeout`, `unavailable`, `other_error` | Distinguish absent source data from source errors |
| `negative_cache_write_total` | `success`, `skipped`, `failure` | Track when sentinels are populated |
| `negative_cache_invalidation_total` | By creation/restoration/deletion reason | Track newly appearing data |
| `http_requests_total` | 200, 400, 403, 404, 429, 503, 504... | Observe true API behavior and rate shifts |
| Latency histogram | Cache get, source load, HTTP p95/p99 | Assess performance and tail latency |
| Source | DB queries/s, connection wait, CPU, timeouts | Catch overloading fallbacks |

These are **illustrative metric names** to map onto Micrometer/OpenTelemetry/Prometheus. Never put user IDs, tokens, or full cache keys into metric labels due to cardinality and security risks.

### 10.2. Alerts for Abnormal 404s

Not every 404 spike is a technical failure. Scanning non-existent IDs can raise 404s while the source remains healthy. However, investigate when:

- 404s spike **immediately after** source timeouts/503s rise.
- Negative-hit rate jumps abnormally after a new cache rollout.
- Users create an object and immediate GETs return 404 longer than SLA bounds.
- 404 rates diverge sharply across instances/tenants or between primary and replica.
- Source recovers yet negative hits stay high without proper invalidations.

### 10.3. Benefit Estimation Example

Suppose:

- 300 reads/second target IDs confirmed absent by the source.
- Within the TTL window, 70% can become negative hits.
- Each origin lookup runs one DB query.

Avoidable queries roughly equal:

~~~text
300 × 0.70 = 210 queries/second
~~~

This is an estimate; measure actual DB queries/s and key distribution. If a negative TTL produces false 404s when new data appears, **load savings cannot compensate for business errors**.

## 11. Essential Test Case Suite

Run these scenarios with the exact TTL and cache scope intended for production:

| Case | Setup | Expected Outcome |
| --- | --- | --- |
| 1. Cache miss, data exists | Delete entry for existing ID | 200; creates positive entry; next read hits |
| 2. Source confirms absent | Missing ID, healthy DB | 404; if negative caching enabled, writes bounded-TTL sentinel |
| 3. Negative hit | Call same ID/tenant within TTL | 404 from sentinel, zero DB queries |
| 4. Source timeout | Simulate timeout on cache miss | Source error, **no sentinel written** |
| 5. Source errors then recovers | First call errors, next source returns FOUND | Next call returns 200; not blocked by false 404 |
| 6. Create resource after negative cache | Write sentinel then commit new record | Appropriate evict/version; new GET sees resource within SLO |
| 7. Slow loader writes after create | Let R get old NOT_FOUND, W commit/evict, R resume write | Never serve 404 past policy; verify race prevention |
| 8. Lagging replica | Primary has record, replica does not yet | Complies with read-after-write contract; sentinel does not prolong error |
| 9. Cross-tenant/permission | Same ID under different scopes | Never share unauthorized outcomes, even if HTTP masks with 404 |
| 10. Redis error | GET/SET throws exception | Controlled bypass or fail; never turn cache error into NOT_FOUND |
| 11. Stampede on missing ID | Concurrent requests on empty cache | Source load bounded; no DB spike past threshold |
| 12. L1 and L2 | Caffeine holds stale sentinel, Redis evicted | L1 never violates committed freshness |

### 11.1. Timeline Verification Example

An error-handling test case:

~~~text
T0: Delete key for product 735.
T1: Configure repository to time out.
T2: Call GET /products/735 -> 503 (e.g.), cache stays MISS.
T3: Configure repository to return ProductView(735).
T4: Call GET /products/735 -> 200; cache stores FOUND.
T5: Call again -> 200 from cache, repository not called.
~~~

If T4 still returns 404, the application likely cached a negative result from the T2 error or suffered key/version/permission mixing. Inspect cache payloads, middleware layers, and L1/L2 caches rather than guessing from HTTP status alone.

## 12. Case Study Exercise

An online learning platform exposes `GET /courses/{id}`:

- 120 requests/second, some querying non-existent course codes.
- PostgreSQL primary handles course creation; a read replica serves many GET requests.
- Shared Redis across 6 instances; positive TTL 5 minutes.
- Product requires that immediately after an instructor creates a course, they can view it.
- When PostgreSQL is unavailable, the API must report clear errors without fabricating bad data.

**Questions:**

1. The replica returns 0 rows right after primary creates a course. Should a 60-second NOT_FOUND sentinel be cached?
2. Redis misses, replica times out. Should the API return 404 or a source error? Should the result be cached?
3. For genuinely non-existent course codes, when does negative caching help?
4. An instructor creates a course while a negative sentinel still exists: what mechanism is required?
5. If bypassing Redis is permitted during Redis disconnects, how must PostgreSQL be protected?
6. List at least five metrics/test cases to validate the solution.

### 12.1. Suggested Solution

**1.** Never write a long sentinel based on a potentially lagging replica, as it breaks "viewable right after creation". Route creator reads to primary, use read-your-writes or version guarantees ensuring freshness; if negative-caching this path, prove it never masks new records.

**2.** Timeouts mean "unknown", so return an appropriate source error (e.g., 503/504 per architecture) or approved fallback. **Never** write a NOT_FOUND entry.

**3.** When missing keys repeat frequently in short windows, source absence confirmation is trustworthy, and the business accepts 404s within the defined TTL. Scope sentinels properly by tenant/permissions.

**4.** Invalidate sentinels post-commit; for stronger guarantees, solve the race where a loader writes NOT_FOUND after creation, e.g., using versions/generations or bypassing negative cache on immediate-consistency read paths.

**5.** Short Redis timeouts, DB read concurrency limits, circuit breakers/backpressure, and monitoring query/s, connection pools, and p95/p99. Unbounded bypass can take down the database despite "fallback" logic.

**6.** Measure positive hit/negative hit/miss separately, source found/not-found/timeout, abnormal 404s, create-to-visible delay, DB queries/s, 5xx errors, p95/p99, post-commit invalidation, and race/replica-lag tests.

## 13. Pre-Rollout Checklist

~~~text
Endpoint and authoritative data source:
Exact meaning of "not found" per tenant/permissions:
Read source (primary/replica/index); can it lag behind updates?
Source result contract: FOUND / CONFIRMED_NOT_FOUND / UNAVAILABLE:
Paths for positive cache hit / negative hit / miss / cache error:
Which source errors retry? Timeouts and overall limits:
Enable negative caching? Why or why not?
How are sentinels encoded to avoid confusion with cache miss/null?
Negative TTL and max staleness accepted by business:
Do keys include proper tenant/locale/permission scope/version?
Which entries are invalidated on create/delete/permission change?
How are races between miss loader and writer handled?
Caffeine L1 + Redis L2 present? How is invalidation synchronized?
Bypass DB on cache outage? Backpressure/bulkheads?
Stale-if-error enabled for positive data? Which paths prohibit it?
Metrics: negative hits, source timeouts, false 404s, DB QPS, p95/p99:
Tests: source error -> recovery, create -> read, replica lag, concurrency:
~~~

**Takeaway:** Cache miss means **read the source to find out**, confirmed not found allows **returning 404 and optionally negative caching**, while timeout/unavailable only means **source state could not be verified**. A sound cache preserves that boundary across value serialization, TTL selection, exception handling, invalidation, and distributed deployment. The goal of DATA_CACHING is reducing latency and source load **while still returning the right answer**.
