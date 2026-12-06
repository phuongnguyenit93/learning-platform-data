# Tracking Hits, Misses, Loads, Evictions, and Expirations

## Learning Objectives

In the **Observability** chapter of the **DATA_CACHING** module, adding a cache only truly succeeds if you can answer with concrete metrics: **how many requests are served from cache, how many must load from the source, why entries disappear, whether data is expired or has the wrong version, and whether the system is actually faster or cheaper?**

A dashboard showing a "95% cache hit rate" is not enough. It can mask Redis failures, continuous Caffeine evictions, a query group that almost always misses, requests waiting on loaders, or an entry that is business-expired even though the backend still reports the key as present. This lesson guides you through tracking **HIT, MISS, LOAD, EVICTION, EXPIRATION**, and related signals across multiple tiers: **local Caffeine, distributed Redis, Spring Cache, and HTTP/CDN**.

After this lesson, you can:

- Consistently define **lookup, physical HIT/MISS, logical HIT, STALE, ERROR, BYPASS, LOAD, refresh, eviction, expiration, and explicit invalidation**.
- Calculate **per-tier hit rates**, the overall origin-avoidance ratio, and saved origin work; avoid adding percentages that have different denominators.
- Understand why **cache MISS does not always equal origin LOAD** when single-flight, batch loading, negative caching, refresh, or retries are involved.
- Read Caffeine `CacheStats` with `recordStats()` enabled; distinguish `loadSuccessCount`, `loadFailureCount`, `evictionCount`, and `RemovalCause`.
- Understand when Caffeine cleans up expired entries, the impact of `expireAfterWrite`, `expireAfterAccess`, `refreshAfterWrite`, and the limitations of `estimatedSize()`.
- Observe Redis via `INFO stats`, `INFO keyspace`, `INFO memory`, and `TTL/PTTL`; interpret `keyspace_hits`, `keyspace_misses`, `expired_keys`, and `evicted_keys` within their proper scope.
- Avoid confusing Redis `expired_keys` with the exact number of logical expirations or `evicted_keys` with explicit `DEL`.
- Record metrics safely with Micrometer/Actuator and instrumentation at the **cache adapter**, without attaching high-cardinality raw keys, users, or tenants as metric labels.
- Design dashboards, SLIs/SLOs, alerts, and tracing to diagnose **stampedes, cache churn, stale data, backend errors, cold starts, and pod imbalance**.
- Test time/expiration deterministically, as well as load failures, size eviction, invalidation, multi-tier caching, and Redis outages.
- Make data-driven decisions for tuning TTL, capacity, admission policy, single-flight, and index/query optimization.

## 1. Why Is Observing a Cache More Complex Than Observing a Map?

An application may read through multiple tiers:

```mermaid
flowchart LR
    A[HTTP request] --> B{Browser/CDN HIT?}
    B -->|Yes| C[Return representation]
    B -->|No| D[Spring API]
    D --> E{Caffeine L1 HIT?}
    E -->|Yes| F[Return read DTO]
    E -->|No| G{Redis L2 HIT?}
    G -->|Yes| H[Populate L1]
    H --> F
    G -->|No| I[Single-flight / origin limiter]
    I --> J[(Database or source API)]
    J --> K[Publish L2/L1]
    K --> F
```

At each tier, the word "HIT" has a different denominator and meaning:

- Browser HIT: the request may **never hit the network**.
- CDN HIT: the request may **never reach the Spring application**.
- Caffeine HIT: no call to Redis is required.
- Redis HIT: no call to the database is required.
- Database LOAD: the source executes the work, potentially coalescing multiple callers into one loader.

You cannot take Redis's `cache hit` and treat it as the percentage of all user requests served from cache. Redis only sees requests that **missed Caffeine**, and a CDN may have absorbed millions of requests before that.

### 1.1. Two Metric Layers to Separate

**Backend/provider metrics**: Caffeine records lookups, loads, and removals; Redis records dictionary hits/misses, expired/evicted keys, memory, and commands. These reflect **what the provider saw**.

**Logical/application metrics**: whether a request was served from a value with the **right scope, still valid, and right version**, or was rejected due to staleness/error; how many times the authoritative source was loaded; and what p95/p99 latency users experience. These reflect **business semantics**.

A physical HIT can still be **logically STALE**. For example, Redis returns a Product v41 payload, but the application already knows the minimum `sourceVersion` is v42; it must reject it and not count it as a successful business HIT.

## 2. Define Measurement Vocabulary Before Building Dashboards

| Result/Event | Definition at the boundary | Where to count? |
| --- | --- | --- |
| **LOOKUP** | A single query to a cache tier by logical key | `lookup_total` for that tier |
| **HIT** | Value exists and passed the boundary's validity checks | `lookup{result="hit"}` |
| **MISS** | No valid entry exists because it is absent or expired according to the provider | `lookup{result="miss"}` |
| **STALE_REJECTED** | Bytes/value exist but fail hard deadline/source revision/tenant/schema checks | Separate `lookup{result="stale"}` |
| **ERROR** | Timeout, connection failure, deserialization error, backend fault | Separate `lookup{result="error"}` |
| **BYPASS** | Intentionally skipping cache due to policy/feature flag/security | `lookup{result="bypass"}` or separate counter |
| **LOAD_ATTEMPT** | A loader begins loading the authoritative source | `origin_load_started_total` |
| **LOAD_SUCCESS** | Loader completes validly | `origin_load_completed{result="success"}` |
| **LOAD_FAILURE** | Loader fails due to source error/timeout | `origin_load_completed{result="failure"}` |
| **REFRESH** | Refreshing an existing value per policy | Separate refresh counter if needed |
| **EVICTION_CAPACITY** | Entry removed due to capacity/weight limits | `removal{cause="size"}` |
| **EXPIRATION** | Entry exceeds expiry policy and is removed/marked invalid | `removal{cause="expired"}` / separate logic |
| **INVALIDATION** | Application explicitly deletes entry to protect consistency | `invalidate_total` |
| **REPLACEMENT** | Old value is replaced with a new value | `removal{cause="replaced"}` if provider exposes it |

The metric names in this lesson are **illustrative instrumentation conventions**, not built-in defaults in Caffeine, Micrometer, Spring, or Redis. Depending on the provider, some causes are grouped together or only detected after maintenance runs.

### 2.1. Agree on Which "HIT" Drives Decisions

You can track two levels:

```text
storage_hit:
  provider returns object / Redis has bytes

valid_hit:
  identity/tenant/schemaVersion/sourceVersion/validUntil are all valid
  and caller authorization is checked at the right boundary
```

For effectiveness and correctness dashboards, **valid HIT** is usually more trustworthy. For backend memory diagnostics, **storage HIT** remains valuable for understanding how many entries exist.

### 2.2. ERROR Is Not MISS

A Redis GET timeout does not prove a key does not exist. If you catch the exception, return `null`, and record MISS:

- Hit rate drops artificially.
- A cache outage looks like eviction or a cold start.
- The application can fall back to the database without bounds.
- Incidents become harder to detect.

Separating `HIT/MISS/STALE/ERROR/BYPASS` is the minimum observability boundary.

## 3. Cache Entry Lifecycle and Where Counters Are Emitted

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> PRESENT: publish/load
    PRESENT --> PRESENT: lookup HIT
    PRESENT --> PRESENT: replace/refresh
    PRESENT --> EXPIRED: TTL/hard deadline reached
    PRESENT --> EVICTED: capacity/weight pressure
    PRESENT --> INVALIDATED: explicit invalidation
    EXPIRED --> ABSENT: provider cleanup/read miss
    EVICTED --> ABSENT
    INVALIDATED --> ABSENT
    ABSENT --> PRESENT: reload
```

This is a **logical diagram**, not a mandatory state machine in every provider:

- In Caffeine, expired entries may physically remain in the data structure until the next read, write, or maintenance cycle; they are simply no longer considered fresh.
- In Redis, a key whose TTL expires may be deleted by **lazy expiration** on access or by background **active expiration**.
- Eviction occurs due to capacity/memory policy; an entry can be evicted **before its TTL**.
- Explicit invalidation/`DEL` is not expiration.
- Replacement/refresh can keep the key present while updating its value/`sourceVersion`.

**A key is deleted only once**, whereas requests across tiers can emit many events over time. Do not infer "number of MISSes = number of expired entries".

## 4. Hit Rate: Formula and Denominator Pitfalls

For a single cache tier, assuming you only count lookups returning valid HIT/MISS results:

\[
H = \frac{\text{hits}}{\text{hits}+\text{misses}}
\]

\[
M = 1-H
\]

Example:

```text
Caffeine L1:
  hits     = 8.000
  misses   = 2.000
  errors   = 0
  lookups  = 10.000

H_L1 = 8.000 / (8.000 + 2.000) = 80%
```

If there are 1,000 errors, you must **report the error rate separately**. Do not automatically convert errors into misses and call the hit rate "cache health"; the nature of an error is different.

### 4.1. When the Denominator Is Zero

A cache name receives no calls during the observation window:

```text
hits=0, misses=0
```

The hit rate is **undefined/N/A**, not 0% or 100%. The dashboard can display "No data" or follow an explicit mathematical rule; avoid turning missing traffic into a false performance signal.

### 4.2. Do Not Average Per-Pod Hit Rates

Pod A:

```text
9.000 lookups, 8.100 hits -> 90%
```

Pod B:

```text
1.000 lookups, 100 hits -> 10%
```

Across the fleet:

```text
(8.100+100) / (9.000+1.000) = 82%
```

Do not take the simple average (90% + 10%) / 2 = 50% when traffic differs. **Sum counters first, then divide**; if using time-series, sum `rate(hit)` and `rate(miss)` over the same window.

## 5. Hit Rate Across Two Tiers: Caffeine L1 and Redis L2

Suppose in one minute there are 10,000 requests arriving at Spring:

```text
L1 lookups       10.000
L1 HITs           8.000
L1 MISSes         2.000

L2 lookups        2.000
L2 HITs           1.500
L2 MISSes           500
```

The correct ratios are:

```text
L1 hit rate = 8.000 / 10.000 = 80%

L2 conditional hit rate
  = 1.500 / 2.000 = 75%

Overall cache-served rate
  = (8.000 + 1.500) / 10.000
  = 95%

Logical origin misses
  = 500 / 10.000 = 5%
```

If the HIT probabilities at each tier over that tier's exact request set are `h1` and `h2`:

\[
H_{\text{overall}}=h_1+(1-h_1)h_2
\]

\[
P(\text{origin miss})=(1-h_1)(1-h_2)
\]

This is a **sequential read-path model** without errors, bypasses, or STALE responses, where every L2 MISS requires one logical origin lookup. By itself, it does not tell you the actual number of SQL statements executed.

### 5.1. Why Not Add 80% + 75%?

Because Redis L2's denominator **consists only of the 2,000 requests that missed L1**, not the initial 10,000 requests. 75% of 2,000 is 1,500 HITs, which corresponds to 15% of requests reaching the app.

### 5.2. CDN/Browser Changes the Denominator Once Again

If a CDN handles 90,000 requests and forwards only 10,000 requests to Spring:

- The app L1/L2 overall 95% still speaks only about the **10,000** requests reaching the app.
- Across 100,000 client requests, 90,000 CDN-served + 9,500 app-cache-served = 99,500 requests avoided the origin in this example.
- Note that browser HITs may **not appear in CDN logs**; client-side RUM or network observation is needed to understand them further.
- If requests are blocked by auth/gateway or edge-specific failures, you must define the exact denominator before calculating.

## 6. MISS Does Not Equal LOAD

A common mistake:

> "500 cache MISSes means the database received 500 queries."

Not necessarily.

### 6.1. Mechanisms That Diverge the Counts

- **Single-flight:** 500 callers MISS the same key, and only one loader actually calls the source.
- **Batch/MGET:** 100 logical misses can be handled by a single batch query.
- **Negative cache:** a `NOT_FOUND` HIT avoids the source without returning a FOUND value.
- **Refresh-ahead:** source LOADs occur without a direct request MISS.
- **Retry:** one logical MISS can generate multiple source attempts.
- **Fallback:** a Redis error can trigger a source load even though it was not a MISS.
- **Request canceled:** a MISS occurs, but loading never starts because the deadline expired.
- **Stale-while-revalidate:** a request receives a permitted stale value while simultaneously triggering a background refresh.
- **Fan-out:** one logical request can access multiple cache keys and multiple sources.

Therefore, separate at least:

```text
cache_lookup_total{tier,result}
origin_load_started_total{source,reason}
origin_load_completed_total{source,result}
origin_load_duration_seconds
singleflight_join_total{query_class}
refresh_started_total / refresh_completed_total
```

### 6.2. Calculating "Saved Origin Work" Correctly

A simple approximation:

```text
estimated_saved_calls
≈ eligible_requests - observed_origin_loads
```

This is meaningful only when **one uncached request corresponds to one source load**, there are no differing batch/aggregations, and an appropriate baseline exists. In production, you can measure **before-and-after origin QPS/CPU/IO** under the same workload to evaluate benefit rather than claiming every HIT saves one query.

### 6.3. Load Success/Failure Differs from Cache PUT Success/Failure

```text
Source load SUCCESS, Redis PUT ERROR
    -> Valid source result obtained for the request
    -> Source load success = 1
    -> Cache publish failure = 1

Source load ERROR
    -> Source load failure = 1
    -> Do NOT cache ERROR as an EMPTY result

Cache HIT, no source call
    -> Source load = 0
```

Counting each stage accurately helps pinpoint whether a fault lies in the source or in the cache publication layer.

## 7. Eviction, Expiration, and Invalidation Are Not the Same Event

### 7.1. Capacity Eviction

A cache with `maximumSize=1000` must drop entries when entry count or weight exceeds policy. The provider selects victims according to its algorithm, not necessarily the oldest entry.

**Signals:**

- Evictions due to `SIZE` rise rapidly.
- Hit rate drops on hot keys due to cache churn.
- Source LOADs increase even though TTLs remain long.
- Heap or Redis capacity reaches its threshold.

### 7.2. Time-Based Expiration

An entry exceeds its lifetime:

```text
expireAfterWrite=60s
  -> 60s from the relevant write/replace

expireAfterAccess=60s
  -> 60s from the last access counted by the provider

hard sourceValidUntil
  -> business deadline tied to the source snapshot
```

Expiration reflects **age policy**, not proof that the underlying source actually changed.

### 7.3. Explicit Invalidation

An update to Product v42 may call:

```java
cache.invalidate(productKey);
```

or Redis `DEL key`. This is **proactive invalidation**, not expiration or size eviction. If the backend only exposes a total removed-keys counter, application metrics are needed to know the business reason.

### 7.4. Replacement/Refresh

A loader or writer may replace v41 with v42 **while the key still exists**. Do not count replacement as MISS or size eviction. With refresh, the old snapshot may still be served while the new loader runs depending on provider semantics; monitor **refresh lag, `sourceVersion`, and freshness**.

| Cause | Characteristic | Investigation direction |
| --- | --- | --- |
| Size eviction | Working set exceeds capacity | Value size, maxSize/maxWeight, admission |
| Expiration | Policy lifetime / hard deadline | TTL, access/write pattern, source age |
| Explicit invalidate | Domain event / admin action | Write rate, event fan-out, lag |
| Replacement | New value for the same key | Refresh/update cadence, version races |
| Error/bypass | Unreadable or disallowed cache usage | Backend health, policy, auth |
| Schema mismatch | Bytes exist but cannot be decoded | Rolling deploy, serializer migration |

## 8. Caffeine CacheStats: Built-In Counters

Caffeine provides statistics via `recordStats()`.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;

Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build();

String a = cache.get("SKU-123", key -> "Product v41");
String b = cache.get("SKU-123", key -> "Product v99");

CacheStats stats = cache.stats();

long hitCount = stats.hitCount();
long missCount = stats.missCount();
long loadSuccess = stats.loadSuccessCount();
long loadFailure = stats.loadFailureCount();
long evictions = stats.evictionCount();
long totalLoadNanos = stats.totalLoadTime();
double hitRate = stats.hitRate();
```

With **exactly two `Cache.get` calls** in the example, assuming no eviction, expiration, or other contention, you will observe one MISS/successful load and one HIT.

### 8.1. Meaning of Each Counter

| Caffeine CacheStats | Practical meaning |
| --- | --- |
| `requestCount()` | Number of cache lookups recorded by stats |
| `hitCount()` | Provider lookups returning an entry |
| `missCount()` | Provider lookups finding no valid entry |
| `hitRate()` | HIT ratio from provider counters; check semantics when there are no requests |
| `missRate()` | MISS ratio from provider counters |
| `loadSuccessCount()` | Number of successful loads/refreshes recorded by the stats recorder |
| `loadFailureCount()` | Number of failed loads/refreshes recorded by the recorder |
| `totalLoadTime()` | Total loading time in nanoseconds in stats |
| `averageLoadPenalty()` | Average load time computed by the recorder |
| `evictionCount()` | Number of removals Caffeine treats as eviction |
| `evictionWeight()` | Total weight of evicted entries when weight info is configured |

These numbers are **not business SLIs** if your code performs validation outside the cache, manual source calls, or uses other tiers.

### 8.2. When Does `loadCount` Not Reflect Source Calls?

Example of hand-written cache-aside:

```java
String value = cache.getIfPresent("SKU-123");
if (value == null) {
    value = source.load("SKU-123");
    cache.put("SKU-123", value);
}
```

`getIfPresent` records HIT/MISS, but calling `source.load` outside Caffeine's loader API means `loadSuccessCount()` **does not automatically know** about that call. If you need the number of source calls, instrument at the `source.load`/repository boundary.

Similarly, a Redis L2 HIT followed by `cache.put` into Caffeine is not a Caffeine loader fetching from the DB.

### 8.3. When Stats Can Be Double-Counted

If code calls `getIfPresent(key)` and then on MISS calls `cache.get(key, loader)`, Caffeine can record **two lookups** across the two methods. Before interpreting hit rate, inspect the exact provider API calls and adapter behavior.

## 9. Caffeine RemovalCause: Separating EXPIRED, SIZE, and EXPLICIT

A single total `evictionCount` does not tell you whether entries were lost due to a full cache or expiration. Caffeine lets you observe removal causes via a listener:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.RemovalCause;
import java.time.Duration;

Cache<String, ProductCard> cache = Caffeine.newBuilder()
        .maximumSize(5_000)
        .expireAfterWrite(Duration.ofSeconds(45))
        .recordStats()
        .removalListener((String key, ProductCard value,
                          RemovalCause cause) -> {
            // Instrument only low-cardinality cause, not key/value.
            telemetry.recordCacheRemoval(
                    "productById", "l1", cause.name());
        })
        .build();
```

`ProductCard` and `telemetry` are application types/components; the listener above is illustrative.

Common causes:

| RemovalCause | Explanation | Is it capacity eviction? |
| --- | --- | --- |
| `SIZE` | Evicted due to size/weight limit | Yes |
| `EXPIRED` | Expired per expiry policy | No |
| `EXPLICIT` | Explicitly invalidated/removed | No |
| `REPLACED` | Old value was replaced | No |
| `COLLECTED` | Key/value GC-collected when cache is configured with weak/soft references | Not a size eviction |

**Caffeine's `CacheStats.evictionCount()` can include removals that the provider classifies as eviction, such as expiration, size, or collected.** To distinguish causes, use a listener or separate cause metric; do not label every `evictionCount` as "cache full".

### 9.1. Listeners Are Not Synchronous Audit Logs

Removal listeners can execute asynchronously depending on the executor/provider configuration. Therefore:

- The callback does not necessarily happen at the exact deadline timestamp.
- Events can arrive delayed relative to user requests.
- Do not perform blocking network I/O or serialize large payloads inside a listener.
- Do not rely on the callback as a guarantee to wipe secrets across all copies.
- If the telemetry pipeline drops events, removal cause counts can be incomplete.
- Do not place raw cache keys or values into metric labels or traces.

For business workflows requiring exact invalidation auditing, instrument **domain invalidation commands/events** separately instead of relying solely on local removal callbacks.

## 10. Caffeine Expiration: Expiration Time Is Not Cleanup Time

An entry with `expireAfterWrite(30s)`:

```text
T0: PUT key=A
T+30s: freshness policy exceeded
T+45s: no reads/writes/maintenance
T+46s: lookup A -> MISS, cleanup may occur
```

From T+30s onward, the value is expired according to policy, but that **does not mean `RemovalCause.EXPIRED` was emitted right at T+30s**.

### 10.1. Cleanup Triggers

Caffeine performs maintenance work alongside cache activity and configured scheduling. When a listener receives `EXPIRED` depends on workload, executor, and scheduler.

Therefore:

- Do not treat the callback timestamp as the source of truth for "when the entry expired".
- Do not alert "expirationCount == 0 → TTL is broken" if the cache has low activity.
- Test time using a ticker/controlled clock and cache operations rather than flaky `Thread.sleep`.
- `estimatedSize()` is an estimate; it is not guaranteed to immediately reflect every expired entry awaiting cleanup.
- Do not call `cleanUp()` on every request just to count expired entries; it can add overhead.

### 10.2. `ExpireAfterAccess` and Hot Data

`expireAfterAccess(5m)` allows a hot entry to stay alive as long as it is accessed continuously. If source data requires a hard max age ≤ 5 minutes, **`expireAfterAccess` is not sufficient**. You need `validUntil`/`sourceVersion` or an expiry policy with a hard deadline.

### 10.3. `RefreshAfterWrite` Differs from `ExpireAfterWrite`

For a `LoadingCache` with `refreshAfterWrite`:

- An entry becomes eligible for refresh after the configured interval.
- A request may receive the old value while refresh is in progress, depending on provider semantics.
- Refresh can have load successes/failures without necessarily causing a cache MISS.
- If the domain allows stale-while-refresh, track `refresh_started`, `refresh_failure`, `stale_served`, and source age.
- If refresh is not triggered due to lack of traffic, `refreshAfterWrite` does not automatically mean periodic refresh of every key on schedule.

**Distinguish "entry is eligible for refresh" from "entry is expired and must not be served".**

## 11. Measuring Source Freshness Deadlines, Not Just Provider TTL

A value can carry metadata:

```json
{
  "schemaVersion": 3,
  "sourceVersion": 42,
  "generatedAt": "2026-12-05T03:00:00Z",
  "validUntil": "2026-12-05T03:01:00Z",
  "payload": {"sku": "SKU-123", "priceMinor": 1090000}
}
```

The cache backend may report a HIT for the key, but the application must reject it if:

- `now >= validUntil`.
- `sourceVersion` is below the required watermark/generation.
- `schemaVersion` is unsupported.
- Identity/tenant/visibility scope does not match.
- Caller authorization denies access.

### 11.1. Observing Application-Level Decisions

```text
app_cache_lookup_total{
  cache="productById",
  tier="redis_l2",
  result="storage_hit"
}

app_cache_validation_total{
  cache="productById",
  reason="hard_ttl_expired"
}

app_cache_validation_total{
  cache="productById",
  reason="source_version_old"
}
```

These metric names and label syntax are design examples. In a counting system, clearly define **how many outcomes a single request is tagged with** to avoid double counting: you can keep `provider.lookup` and `app.validation` as two separate series.

### 11.2. Remaining Hard TTL Across L2 → L1

```text
L2 result generated at T0, valid until T0+60s.
A new pod fetches from Redis at T0+55s.
```

If Caffeine L1 grants a fresh 60s TTL, L1 could serve the value 55 seconds past its source deadline.

```text
remaining = max(0, validUntil - now)
l1_ttl = min(local_max_ttl, remaining)
```

Metrics should include `hard_deadline_rejected_total`, `source_age_seconds`, or a histogram per cache group, without attaching keys or users to labels.

## 12. Spring Cache: Annotation Metrics and Provider Metrics Can Diverge

Spring `@Cacheable` uses the cache abstraction. Each invocation may:

1. Skip caching due to `condition`.
2. Call the cache provider lookup.
3. HIT → return cached value, **without running the method body**.
4. MISS → execute the method body and possibly put.
5. Skip put due to `unless` or an exception.
6. Trigger multiple lookups if the method has multiple `cacheNames`/a cache resolver.

### 12.1. Example Code

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogReadService {
    private final CatalogRepository repository;

    public CatalogReadService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productById",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductView product(String tenantId, String sku) {
        return repository.loadProduct(tenantId, sku);
    }
}
```

`CatalogRepository` and `ProductView` are application types; joining keys with `:` is only safe if IDs are validated/encoded to prevent delimiter collisions. For multi-tenant workloads, authorization must run before the read method and the value must have the proper scope.

### 12.2. Where Can Counts Diverge?

- `condition=false`: the method runs, but the provider sees no LOOKUP. This is not a cache MISS.
- `unless=true`: the method runs after a MISS, but the result is not stored; the next call may MISS again.
- Exception: the method throws an error; it must not be counted as a negative cache HIT.
- `this.product(...)` self-invocation in proxy mode can bypass the interceptor.
- A cache adapter calling `Cache.get` multiple times can produce more lookup counts than invocation counts.
- A method with multiple `cacheNames` can generate multiple provider requests.

To measure business hit rate, instrument at the use-case/cache adapter or verify actual provider semantics through integration tests.

### 12.3. Authorization Note

Putting mandatory authorization or auditing inside a `@Cacheable` method body can cause them to be **skipped on HITs**. Security checks must sit at a layer that always executes; high cache metrics cannot be treated as proof of correctness.

## 13. Configuring Caffeine with Spring Boot/Micrometer

An illustrative configuration using Spring Cache and Caffeine:

```yaml
spring:
  cache:
    type: caffeine
    cache-names:
      - productById
      - productSearchPage
    caffeine:
      spec: maximumSize=10000,expireAfterWrite=120s,recordStats
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

You need appropriate Spring Boot Actuator and Micrometer registry/Prometheus exporter dependencies/configuration and endpoint access controls. Do not expose `/actuator/metrics` or `/actuator/prometheus` publicly to the internet without policy/segmentation.

### 13.1. Meter Names Depend on Version and Binding

Micrometer typically supports binding cache metrics such as:

```text
cache.gets
cache.puts
cache.evictions
cache.size
cache.load ...
```

However, **meter names, tags, and availability vary by Micrometer/Spring Boot/provider/registry version**. Do not hardcode names from conceptual documentation and assume they already exist in your deployment.

Verify:

- Whether the Caffeine cache has `recordStats()` enabled.
- Whether the cache bean was created and registered with the metrics binder.
- Whether cache names are statically configured or dynamically created after the binder runs.
- Whether there are multiple `CacheManager`s or a `CompositeCacheManager`.
- Whether registry export and endpoint security are configured properly.
- What meters the Actuator endpoint actually shows as bound.
- Whether double instrumentation occurs if both the binder and manual counters are used.

### 13.2. Dynamically Created Caches Easily Miss Metrics

A `CaffeineCacheManager` that creates a cache name after auto-binding time may lack meters compared to caches registered early. When observability is required, declare cache names/caches explicitly or register metrics for new caches according to your framework setup.

### 13.3. Different Cache Managers Must Be Distinguished

In an application using both Caffeine and Redis:

```text
cache_name=productById, provider=caffeine, tier=l1
cache_name=productById, provider=redis, tier=l2
```

Having the same cache name does not mean the same object. Dashboards need `provider/tier`; otherwise you can easily sum two lookup counters for one logical request by accident.

## 14. Custom Boundary Instrumentation with Micrometer

When using a cache adapter with explicit outcomes, measure at the exact point where HIT/MISS/ERROR is decided.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

public final class CacheTelemetry {
    private final MeterRegistry registry;

    public CacheTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    public void lookup(String cache, String tier, String result) {
        registry.counter(
                "app.cache.lookup",
                "cache", cache,
                "tier", tier,
                "result", result).increment();
    }

    public void originLoad(
            String source, String result, long elapsedNanos) {
        registry.counter(
                "app.cache.origin.load",
                "source", source,
                "result", result).increment();

        Timer.builder("app.cache.origin.duration")
                .tag("source", source)
                .tag("result", result)
                .publishPercentileHistogram()
                .register(registry)
                .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }

    public void removal(String cache, String cause) {
        registry.counter(
                "app.cache.removal",
                "cache", cache,
                "cause", cause).increment();
    }
}
```

Strengths:

- Consistent names, labels, and result enums across the application.
- Keeps labels low-cardinality.
- Separates `result=error` from `result=miss`.
- Measures source duration independently of lookups.
- Can add `sourceVersion`/hard-deadline validity counters in the same adapter if needed.

Limitations:

- This is **custom instrumentation**; nothing is emitted unless these methods are called.
- Constructing a timer builder on every request has overhead; in high-traffic apps, pre-register meters for fixed label combinations.
- `result` must belong to a finite allowlist; never pass raw exception messages.
- If a source load fails before telemetry is recorded, use proper `try/finally`/catch so duration and failures are not missed.
- Do not double-count the same event if the Caffeine binder already collects that event type for the same purpose.

## 15. Adapter Example: Distinguishing L1 HIT, L2 HIT, MISS, and ERROR

Architectural pseudocode:

```text
readProduct(tenant, sku):
    authorizeCaller(tenant, sku)
    key = canonicalKey(tenant, sku)

    local = caffeine.getIfPresent(key)
    if local != null:
        if valid(local, tenant, sku):
            count(l1, HIT)
            return local.value
        count(l1, STALE)
    else:
        count(l1, MISS)

    try:
        shared = redis.get(key)
        if shared == null:
            count(l2, MISS)
        else if valid(shared, tenant, sku):
            count(l2, HIT)
            populateL1WithRemainingDeadline(shared)
            return shared.value
        else:
            count(l2, STALE)
    catch RedisException:
        count(l2, ERROR)
        applyCircuitBreakerAndOriginBudget()

    result = singleFlight(key, () ->
        originBulkhead(authoritativeSource.load(key)))
    countOriginLoadOnlyForActualLoader()

    validateVersionAndDeadline(result)
    conditionalPublishL2AndL1(result)
    return result
```

Functions like `valid`, `singleFlight`, and `countOriginLoadOnlyForActualLoader` are pseudocode that the application must implement.

### 15.1. Count in One Place and Keep the Denominator Stable

Define that each tier receives **one final outcome** per lookup according to the protocol:

```text
l1: HIT | MISS | STALE | ERROR | BYPASS
l2: HIT | MISS | STALE | ERROR | BYPASS
```

If a valid source result is served after a Redis ERROR, still record **L2 ERROR**—do not rewrite it as MISS to make the dashboard look prettier.

### 15.2. Security Metrics Do Not Replace Authorization

If a cached value has the wrong tenant or schema, record `validation_rejected{reason="scope_mismatch"}` and do not return the value. Never put real tenant IDs or user IDs into metric labels; if investigation is needed, use access-controlled and redacted traces.

### 15.3. Do Not Ignore High Error Rates When Hit Rate Looks Good

If Redis reports 99% HITs on successful calls while 40% of calls time out, the service still has a severe incident. Dashboards must plot **lookup error rate** alongside hit rate; do not "compute hit rate over successful calls and hide failures".

## 16. Redis INFO stats: Reading Counters Properly

Redis provides aggregate counters via:

```redis
INFO stats
```

Common fields:

```text
keyspace_hits:...
keyspace_misses:...
expired_keys:...
evicted_keys:...
total_commands_processed:...
instantaneous_ops_per_sec:...
```

Meaning:

| Field | Approximate meaning on the Redis server | Should NOT be inferred |
| --- | --- | --- |
| `keyspace_hits` | Number of successful dictionary key lookups | App logical valid HIT for a single cache |
| `keyspace_misses` | Number of key lookups finding no key | Number of HTTP MISSes or DB loads |
| `expired_keys` | Number of keys deleted by Redis due to expiration | Number of keys crossing TTL at exact deadline |
| `evicted_keys` | Number of keys evicted by Redis due to memory eviction | Number of `DEL` or TTL-expired keys |
| `total_commands_processed` | Commands processed by Redis | Number of logical cache reads |
| `instantaneous_ops_per_sec` | Server-estimated command rate | App QPS for a single service |

These counters are **typically cumulative since startup/counter reset**, and their scope is **one Redis server/node**, not an application namespace/tier if multiple services share Redis.

### 16.1. Redis Overall Keyspace Hit Rate Is Not Your Service's Cache Hit Rate

If Redis simultaneously serves:

- Product GET/SET from service A.
- Session store from service B.
- SET/ZSET and Lua scripts from service C.
- Queues or counters from service D.

`keyspace_hits/keyspace_misses` reflects total key lookups across the server. You cannot derive the hit rate for `productById` alone without application-level instrumentation or a cache-namespace-aware exporter.

### 16.2. Derive Rates from Counters Instead of Reading Raw Totals

Suppose:

```text
T0: keyspace_hits=120000, keyspace_misses=30000
T1: keyspace_hits=122000, keyspace_misses=30500

delta HIT  = 2000
delta MISS = 500

Window HIT rate = 2000 / (2000 + 500) = 80%
```

Do not take a ratio of cumulative counters accumulated over many days and conclude that **the last 5 minutes** are healthy. Use windowed deltas/rates, especially when configuration or workload just changed.

## 17. Redis INFO keyspace, Memory, and TTL

```redis
INFO keyspace
INFO memory
INFO stats
TTL catalog:prod:product:SKU-123
PTTL catalog:prod:product:SKU-123
```

`INFO keyspace` can return lines like:

```text
db0:keys=120000,expires=100000,avg_ttl=95000
```

Meaning:

- `keys`: number of keys currently in the logical Redis database according to stats.
- `expires`: number of keys with expiration metadata.
- `avg_ttl`: estimated average TTL of expiring keys, in Redis's display unit (typically milliseconds).
- Does not guarantee every key will survive until its deadline.
- Redis Cluster partitions the keyspace across nodes; observe the right node/shard.

### 17.1. What Do TTL/PTTL Return?

Under standard Redis semantics:

```text
TTL key = -2   -> key does not exist
TTL key = -1   -> key exists but has no expiration
TTL key >= 0   -> remaining time in seconds

PTTL is similar but in milliseconds
```

A cached value meant to offload the source that **accidentally has no TTL** can linger until eviction or invalidation; include policy tests checking for `TTL=-1` on groups that must expire.

### 17.2. Sampling TTL Safely

Do not run `KEYS cache:*` in large-scale production just to build a TTL histogram. Options:

- Instrument remaining TTL directly during application PUT/GET.
- Sample a bounded set of keys from a controlled source.
- Use rate-limited `SCAN` for investigations when needed, understanding it is not a point-in-time snapshot and can return duplicates.
- Analyze node-level `INFO keyspace` for trends.
- Do not expose raw sensitive keys on dashboards or in logs.

### 17.3. Memory Is Crucial for Diagnosing Expiration vs. Eviction

Monitor:

```text
used_memory
used_memory_peak
used_memory_rss
maxmemory
mem_fragmentation_ratio
evicted_keys
expired_keys
allocator / replication / AOF impacts by topology
```

Do not look only at `used_memory/maxmemory`: Redis memory depends on allocator behavior, replication/persistence buffers, and `maxmemory` policy. Evictions can climb before operators see OS RAM look "full".

## 18. Redis Expiration: Lazy, Active, and Observability Limits

With `SET key value EX 60`:

- The key has a Redis-managed deadline.
- If the key is accessed after the deadline, Redis can delete it via **lazy expiration**.
- Redis also proactively finds and deletes expired keys in **active expiration** cycles.
- `expired_keys` increments when Redis performs the deletion, **not necessarily at the exact second the key crossed its TTL**.

### 18.1. Why Doesn't `expired_keys` Equal Request MISSes?

A key may expire and never be accessed again. Or a key accessed 100 times after deletion can generate many misses from **a single key expiration**.

```text
T0: SET A EX 10
T+10s: A expires
T+12s: Redis deletes A, expired_keys +1
T+13s: 100 GET A -> 100 misses
```

**Do not calculate "expiration rate = expired_keys / misses" as a universal business metric.**

### 18.2. Redis Keyspace Notifications

Redis can emit notifications for certain keyspace/keyevent events when `notify-keyspace-events` is configured appropriately, such as expired or evicted events.

However:

- Pub/Sub notifications are **not a durable event log**.
- Events can be lost when subscribers disconnect or lag.
- An expired event reflects **key deletion**, not an exact wall-clock deadline guarantee.
- Redis Cluster requires understanding per-node/shard subscriptions.
- Enabling too many notifications incurs overhead.
- Do not rely on notifications as the sole guarantee for deleting data, revoking permissions, or business invalidation.

If you need durable invalidation, use domain events/outbox or a mechanism with retries and reconciliation aligned with your SLA.

## 19. Redis Eviction: Measuring Memory Pressure, Not Confusing with TTL

Redis eviction depends on `maxmemory` and `maxmemory-policy`, such as allkeys/volatile/noeviction policy families depending on version and configuration.

### 19.1. What Does Rising `evicted_keys` Suggest?

- Memory demand exceeds budget and Redis is reclaiming keys.
- The hot set is competing with one-off query results.
- TTLs may be too long relative to capacity.
- Payloads may be too large.
- Another service sharing the Redis node is consuming capacity.
- The keyspace has high cardinality or missing TTLs.

**Do not jump to "TTL is too short" from high `evicted_keys`.** Eviction and expiration have different root causes.

### 19.2. When Evictions Rise Before HTTP p99 Degrades

Redis L2 may be evicting while Caffeine L1 is still warm. This can temporarily mask risk:

- Newly started pods will MISS both L1 and Redis, hitting the DB.
- Redis failover or resharding can shift hit distribution.
- Eviction increases origin LOAD when hot keys return.

Monitor **L2 eviction, L1 hits, origin QPS, and cold pod loads** together; do not wait for user-facing p99 to degrade before acting.

### 19.3. `noeviction` Also Has a Failure Mode

With a non-evicting policy, Redis can reject memory-increasing writes when reaching the limit. In that case `evicted_keys` can stay low or zero while **cache writes fail**. Monitor Redis command errors, write failures, memory, and `maxmemory`—do not treat "`evicted_keys=0`" as proof of health.

### 19.4. Explicit `DEL` Is Not Eviction

`DEL key` triggered by `ProductChanged` should be recorded by an **application invalidation counter**. Redis `evicted_keys` does not count proactive deletions.

## 20. Counter Resets, Pod Restarts, and Redis Cluster

Counter-type metrics are **monotonic within a process lifetime**. On process restart, they can reset to 0; failovers or exporter resets can also shift series.

### 20.1. Using `rate`/`increase` with Awareness of Resets

In Prometheus, for example on an app/exporter-provided metric:

```promql
sum by (cache, tier, result) (
  rate(app_cache_lookup_total[5m])
)
```

`rate` is designed to compute counter rates over a window and handle resets when enough samples exist. Do not naively subtract `value(now) - value(5m ago)` across restarts and end up with negative numbers.

### 20.2. Redis Cluster: Which Node Is Being Measured?

Each Redis node/shard has its own:

- `keyspace_hits`/`keyspace_misses`.
- `expired_keys`/`evicted_keys`.
- Memory/CPU/commands.

When aggregating across the cluster:

- Know node roles, primary/replica status, and traffic routing.
- Do not double-count replication/internal commands as user cache operations.
- Resharding/failover can shift key and counter distribution.
- One hot shard may not stand out in a cluster-wide average.

When an application simply needs to measure logical cache reads, instrumentation in the **client adapter** is usually more reliable and easier to tag with cache names than inferring from Redis server totals.

### 20.3. Caffeine Per-Pod Stats Also Reset

A `CacheStats` snapshot on Pod A does not share the lifecycle of Pod B. During a 30-pod rollout:

- Hit rate temporarily dips because new pods are cold.
- Total entries/evictions across the fleet change.
- Dashboards need awareness of deployment/version/pod age without introducing unnecessary label cardinality.
- You can build hit-ratio panels comparing canary vs. stable deployments to catch regressions.

## 21. Histograms and Percentiles: Good HITs Can Still Leave p99 Bad

Cache latency should be measured across at least three paths:

```text
L1 HIT latency
L2 HIT latency (network + deserialize)
MISS latency (lookup + queue + source + publish)
```

And measure **end-to-end request p95/p99**.

### 21.1. Hypothetical Example Values

```text
L1 HIT:       0,2 ms
L2 HIT:       3 ms
Origin MISS:  200 ms
Hit overall:  95%
```

The mean may look good, yet the 5% of requests on the 200 ms path still dominate upper percentiles. Do not compute an overall p99 by adding or weighted-averaging two separate p99s; percentiles do not add linearly.

### 21.2. Track Origin LOAD, Not Just LOOKUP

A sensible dashboard includes:

- `cache.get.duration` p50/p95/p99 per tier.
- `origin.load.duration` p50/p95/p99 per source.
- `origin.load.inflight` and bulkhead rejections.
- `cache.put.duration` and write errors.
- `app.request.duration` p50/p95/p99.
- `db.connection.wait`, Redis connection/command wait.
- Event invalidation lag.

If Redis HITs are fast but deserializing a 2 MiB payload is slow, measuring only Redis command time misses the true cost.

### 21.3. Histograms Have a Cost

Do not enable high-cardinality histograms per key. Use finite cache names/query classes, buckets aligned with SLOs, and controlled trace sampling. If a metric receives no traffic, the dashboard should show "no observations", not treat 0 nanoseconds as a great p99.

## 22. Operationally Meaningful Dashboard Architecture

A good cache dashboard has more than a single hit-rate chart.

### 22.1. Group A — User Impact

- API QPS, success/error rate, and p50/p95/p99.
- Cache-enabled vs. baseline/canary request latency.
- Fraction of requests served validly, stale fallback rate.
- Auth/tenant isolation observations and data correctness errors.

### 22.2. Group B — Cache Effectiveness by Tier

- L1/L2/edge lookup outcomes and **conditional hit rates**.
- Overall origin-avoided ratio over eligible requests.
- Hit rate by cache name/query class, not only global.
- Distinct keys, hot-key skew, one-off rate, and value size.
- Negative cache HIT vs. positive HIT if relevant to the domain.

### 22.3. Group C — Entry Creation and Removal

- Load success/failure/refresh QPS.
- Load latency, source inflight, and coalesced waiters.
- Caffeine removal causes `SIZE`/`EXPIRED`/`EXPLICIT`.
- Redis `expired_keys`/`evicted_keys` rates.
- App invalidation totals/lag and `sourceVersion` rejections.
- Cache entry count/`estimatedSize`/memory/TTLs.

### 22.4. Group D — Fault Tolerance

- Redis timeout/connection errors, circuit breaker state.
- Origin QPS/CPU/IO, JDBC pool wait.
- Stampede/bulkhead rejections/retry attempts.
- Cold start/warmup time.
- Load/refresh errors after deployment.
- Replication/failover/cluster node health.

### 22.5. Group E — Cost and Privacy

- Heap/GC, Redis memory/CPU/network, CDN egress/origin requests.
- Cache payload bytes and serialization overhead.
- Metric label cardinality.
- Stale/permission/cross-tenant violations.
- No PII or raw keys in logs, traces, or dashboards.

## 23. PromQL Example: Hit Rate per Tier

Assuming the application exports custom metrics whose Prometheus-normalized name is `app_cache_lookup_total`:

```promql
sum by (cache, tier) (
  rate(app_cache_lookup_total{result="hit"}[5m])
)
/
sum by (cache, tier) (
  rate(app_cache_lookup_total{result=~"hit|miss"}[5m])
)
```

**Condition:** each tier lookup records one outcome and raw metric labels match the example. When error/stale/bypass counts are significant, chart those ratios **separately**; do not treat a ratio over success-only samples as overall availability.

### 23.1. Error Rate

```promql
sum by (cache, tier) (
  rate(app_cache_lookup_total{result="error"}[5m])
)
/
sum by (cache, tier) (
  rate(app_cache_lookup_total{result=~"hit|miss|stale|error"}[5m])
)
```

### 23.2. Logical Stale-Rejection Rate

```promql
sum by (cache, tier) (
  rate(app_cache_lookup_total{result="stale"}[5m])
)
/
sum by (cache, tier) (
  rate(app_cache_lookup_total{result=~"hit|miss|stale|error"}[5m])
)
```

### 23.3. Counting Actual Source Loads

```promql
sum by (source, result) (
  rate(app_cache_origin_load_total[5m])
)
```

For LOADs, separate attempt, completion, and success/failure; do not use a single series for both start and completion, which would double-count.

### 23.4. Avoiding Division by Zero

When the denominator is zero, the panel should show N/A or no traffic. PromQL may produce NaN or an empty series depending on the expression; **do not use tricks that turn it into 100%**, making operators think the cache is performing wonderfully.

## 24. SLIs/SLOs and Alerts: Avoid "HIT < 90% Pages On-Call"

A hot-product cache and an arbitrary search-query cache have very different reusability. You cannot apply the same "90% hit rate target" to every cache.

### 24.1. Useful SLIs

| SLI | Meaning | Must distinguish |
| --- | --- | --- |
| Valid cache-served ratio | Serves valid data without calling source | Correct scope/TTL/version |
| Cache lookup error rate | Backend/decoder failures | Distinct from MISS |
| Origin load rate | Actual pressure on source | Refresh/retries/single-flight |
| API latency p95/p99 | User-facing impact | Includes cache & queue |
| Stale-served ratio | Serving data beyond SLA | Stale rejected vs. stale served |
| Invalidation lag | Source commit until tiers see change | Multiple pods/edge |
| Eviction pressure | Dropping entries due to memory | Size vs. TTL expiry |
| Load failure ratio | Source load failures | Excludes provider cache misses |
| Redis memory headroom | Remaining capacity | Eviction/noeviction behavior |
| Negative-cache correctness | NOT_FOUND does not mask CREATE/revoke | TTL/invalidations |

### 24.2. Cause-and-Effect Alerts

Some example conditions **requiring tuning to your baseline**:

- Redis error rate rises **and** origin QPS spikes.
- L1 HIT drops sharply right after deploy, accompanied by DB pool wait.
- Caffeine `SIZE` removals increase, memory nears budget, origin LOAD rises.
- Redis eviction rate rises on one shard and L2 hit drops.
- Load failures or source p99 rise during cache churn.
- Invalidation lag exceeds business freshness budget.
- Stale-served or cross-tenant violations appear (correctness/security priority).
- API error budget burns faster than SLO allows.

Do not set a context-free rule like "expired_keys too high ⇒ incident"; a short-TTL, high-traffic workload may be expiring exactly by design.

### 24.3. Alerts Should Guide Operators to Action

A good alert suggests:

```text
Symptom: origin QPS increased 4x in 10 minutes.
Correlated: L2 errors rising, L1 stable.
Likely cause: Redis degraded -> heavy fallback.
Action: inspect Redis nodes/client timeouts,
        enforce source limiter, check circuit breaker.
```

Do not force the on-call engineer to hunt for the cause across 50 unorganized panels.

## 25. Diagnosing Low HIT Rate: Do Not Raise TTL Immediately

A low hit rate has many possible causes:

| Accompanying observation | Hypothesis | What to try |
| --- | --- | --- |
| Very high distinct keys, one request per key | One-off workload | Admission policy, don't cache every query |
| Many equivalent raw URL variants | Non-canonical keys | Normalize filters/sort/defaults |
| Caffeine `SIZE` removals rising | Capacity too small or values too large | Weight/heap profiling, hot-set size |
| `EXPIRED` removals rising and reads repeat past TTL | TTL too short relative to reuse | Adjust within freshness SLA |
| Very high invalidation QPS | Writes keep cache constantly cold | Narrow invalidation, versioned groups |
| Redis `evicted_keys` rising | Memory pressure / other services | Maxmemory, shard, payload, namespace |
| High deployment/pod churn | L1 constantly cold | Redis L2, rollout/warmup, per-pod age |
| High cache `ERROR` | Backend incident | Circuit, timeout, client pool, health |
| Spring `@Cacheable` not intercepting | Self-invocation / misconfiguration | Integration test proxy/bean |
| Many `condition=false` | Cache intentionally bypassed | Measure bypasses, review policy |
| Negative results not cached | Repeated nonexistent ID requests | Negative TTL if domain allows |
| Large query results, short TTL | High PUT cost with low reuse | Selective caching or source optimization |

### 25.1. Diagnosis Order

1. Are there enough LOOKUP samples?
2. Did Errors/STALE/BYPASS increase, or did true MISSes increase?
3. Which tier has misses? L1, L2, CDN?
4. Were entries lost due to capacity, expiration, invalidation, or process restart?
5. Is there actual query key reuse?
6. Are `sourceVersion`/TTLs forcing expiration correctly per SLA?
7. Does tuning improve source QPS/latency without creating staleness?

**Never extend TTLs just to make hit rate look pretty** when pricing, permissions, or business state have strict freshness requirements.

## 26. High Hit Rate Can Still Make the System Worse

### 26.1. High HIT, Huge Payloads

Redis returns 1 MiB JSON for many requests; the source SQL query only takes a few ms, while Redis GET + network + decode + heap allocation push p99 up. A high hit rate does not prove lower total cost.

### 26.2. High HIT, Stale Values

A Caffeine entry using `expireAfterAccess` that is read continuously can live for a very long time even after the source updated. `HIT=99%` looks nice technically, but the **freshness SLO fails**.

### 26.3. High HIT, Permissions Bypassed

A `@Cacheable` method performing authorization inside the method body gets skipped on HITs, causing data leaks while the API returns fast 200s. Cache metrics do not prove security.

### 26.4. High HIT, Cache Only Serves a Small Subset

90% of user requests are already served by the CDN, so Spring only receives 10%. A 99% Redis HIT on that subset says nothing about frontend latency or origin bytes if response construction consumes CPU outside Redis.

### 26.5. High HIT, Hidden LOAD Failures

A custom adapter catches timeouts, returns an unapproved stale fallback, and records HIT. You must instrument **logical stale-served** and policy outcomes rather than treating "provider returned a value" as the final result.

## 27. Load Duration, Queue Wait, and Cache Stampedes

A MISS request can include:

```text
Cache L1 lookup:          0,2 ms
Cache L2 lookup:          2,0 ms
Single-flight wait:     120,0 ms
Origin bulkhead wait:     0,0 ms (follower does not acquire)
Source load:             50,0 ms (loader only)
Serialization:            1,0 ms
```

If you measure only duration inside the loader, most users wait 120 ms while the "50 ms load" dashboard fails to explain why.

### 27.1. Metrics to Separate

- `singleflight_join_total`.
- `singleflight_wait_duration_seconds`.
- `origin_load_attempt_total`.
- `origin_load_inflight`.
- `bulkhead_rejected_total` and `bulkhead_wait_duration_seconds`.
- `source_execution_duration_seconds`.
- `cache_write_duration_seconds` and failures.
- End-to-end API latency.

### 27.2. Same Key vs. Many Keys

When 1,000 requests for the same key MISS:

- Caffeine `Cache.get(key, loader)` can coalesce loaders within one instance.
- Multiple pods can still spawn multiple loaders if Redis L2 also MISSes.
- Origin LOAD can be many times smaller than MISS.
- Waiter counts can be high and create queue/caller pressure.

When 1,000 requests **each ask for a different key**, single-flight does not help; you need origin concurrency/rate limits and query admission.

### 27.3. When LOAD Fails

Record failure counts and duration when a loader throws or times out. Do not cache an exception as `"NOT_FOUND"` unless the domain produces an explicit negative result from an authoritative source.

## 28. Negative Caching and Empty Results Need Separate Metrics

`NOT_FOUND` from the source can be cached briefly to avoid repeated requests for nonexistent IDs. But do not merge the following outcomes:

```text
FOUND
NOT_FOUND
EMPTY_QUERY_RESULT
FORBIDDEN
SOURCE_TIMEOUT
CACHE_ERROR
BULKHEAD_REJECTED
```

### 28.1. What Can You Observe?

- `negative_cache_hit_total`: requests served by a valid NOT_FOUND marker.
- `negative_cache_miss_total`: marker absent.
- `negative_cache_created_total`: source confirmed NOT_FOUND.
- `negative_cache_invalidated_total`: CREATE/RESTORE or TTL.
- `source_error_total`: timeout/error, **must not be written into negative cache**.

### 28.2. High Negative HIT Is Not Necessarily Good

An endpoint bombarded with random IDs may generate many negative cache entries with little reuse; memory churn increases and Redis eviction pushes out hot values. Measure **negative key reuse, rate, TTL, and cardinality**.

### 28.3. Security Boundary

`FORBIDDEN` does not automatically equal `NOT_FOUND`. If two users have different permissions, a shared negative marker lacking principal/visibility scope can leak existence or hide valid data. Metrics must never record raw user or resource IDs in labels.

## 29. Tracking Invalidation and Stale Overwrites

A timeline:

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Source DB
    participant W as Writer
    participant C as Redis/Caffeine
    A->>DB: Read Product v41
    DB-->>A: Snapshot v41
    Note over A: A processes slowly
    W->>DB: Commit Product v42
    W->>C: Invalidate/publish v42
    A->>C: Late Put v41
    Note over C: With unconditional put, cache can regress to v41
```

Metrics to separate:

- `domain_change_committed_total`.
- `cache_invalidation_event_received_total`.
- `cache_invalidation_applied_total`.
- `cache_invalidation_failed_total`.
- `cache_invalidation_lag_seconds`.
- `cache_publish_rejected{reason="older_source_version"}`.
- `cache_stale_rejected_total`.
- `cache_stale_served_total` if policy permits and auditing is needed.

### 29.1. Version Regression Cannot Be Inferred from Hit Rate Alone

Caffeine/Redis provider HITs do not know `sourceVersion`; the application must validate. When a key has been `DEL`eted, a version stored **only inside the deleted key** is not enough to prevent stale resurrection—you may need a generation, watermark, or tombstone.

### 29.2. Event Lag and Freshness

With a transactional outbox, measure delays across stages:

```text
DB commit timestamp -> outbox dispatch
dispatch -> invalidation consumer receive
receive -> Redis/L1/edge apply
apply -> reader actually sees new version
```

Measuring only when the consumer receives the event does not prove **all pods** have invalidated. Freshness SLOs may require synthetic probes/canary reads, version-aware sampled validation, or active tests.

### 29.3. Expiration Does Not Replace Invalidation

Even with a 30-second TTL, a revoked permission that must take effect immediately cannot rely on `expired_keys` rising 30 seconds later. Expiration is a policy fallback bounding staleness, not the source of truth for authorization.

## 30. Measuring Economic Benefit Instead of Chasing 100% HIT

Caching saves origin work but introduces costs:

```text
Source calls avoided
+ Origin CPU/IO latency saved
- Cache lookup/network/serialization cost
- Cache writes + memory + eviction/GC
- Invalidation/refill/refresh costs
- Operational complexity
```

### 30.1. Hypothetical Workload Example

```text
Requests:                 1.000/s
Cache HIT:                   40%
HIT path cost:               2 ms
MISS path cost:            100 ms
Optimized SQL without cache: 12 ms
```

Mean with cache:

```text
T_cache = 0,40×2 + 0,60×100 = 60,8 ms
```

Without cache, an optimized query takes about **12 ms** under the assumption. A 40% hit rate is not enough for cache-only to win on mean latency in this example, even before counting memory/invalidation.

Conversely, at 50,000 QPS across 100 hot keys, caching can save massive origin capacity even if individual queries are already optimized; you must also measure origin capacity.

### 30.2. A Minimal Cost Dashboard

- Origin calls/s, DB CPU/IO, and connection wait.
- Cache tiers read/write QPS, memory, network bytes.
- API p95/p99 and error/retry rates.
- Value bytes p50/p95 and key count/cardinality.
- Invalidation/expiration/eviction, refresh overhead.
- Stale/permission correctness.
- Redis/compute/CDN cost per usage unit if available.

Never use hit rate as the sole KPI for whether "the cache is worth the money".

## 31. Testing Caffeine Metrics with a Controlled Ticker

Testing with `Thread.sleep(10000)` is slow and flaky. Caffeine supports a ticker to simulate time:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CacheStatsTest {
    @Test
    void countsMissHitAndTimeExpiry() {
        AtomicLong nowNanos = new AtomicLong();

        Cache<String, String> cache = Caffeine.newBuilder()
                .ticker(nowNanos::get)
                .expireAfterWrite(Duration.ofSeconds(10))
                .recordStats()
                .build();

        assertEquals("v1",
                cache.get("A", key -> "v1"));   // MISS + LOAD
        assertEquals("v1",
                cache.get("A", key -> "v2"));   // HIT

        assertEquals(1, cache.stats().missCount());
        assertEquals(1, cache.stats().hitCount());
        assertEquals(1, cache.stats().loadSuccessCount());

        nowNanos.set(Duration.ofSeconds(11).toNanos());

        assertNull(cache.getIfPresent("A"));    // Expired -> MISS
        cache.cleanUp();                         // Drain maintenance

        assertEquals(2, cache.stats().missCount());
    }
}
```

### 31.1. What This Test Does Not Assert

- Does not assert that the `EXPIRED` callback fires at exact second 10.
- Does not guarantee every Caffeine build/version shares identical listener scheduling order.
- Does not test Redis/HTTP/Spring interceptors.
- Does not assert the source was loaded a second time; after `getIfPresent` returns `null`, the example has not invoked a new loader yet.
- Does not test `RemovalCause.SIZE`; that requires a dedicated capacity test.

### 31.2. Testing Size-Based Eviction

To test `SIZE`, create a cache with a small `maximumSize`, insert more keys, and call `cleanUp()`; however, Caffeine's eviction policy is not FIFO by default. Tests should verify **capacity and removal cause occur under sufficient conditions**, rather than asserting a specific key must be evicted.

If the listener is async, wait for events with bounded synchronization rather than arbitrary `Thread.sleep`.

## 32. Integration Testing: Spring Cache, Redis, and Multi-Tier

### 32.1. Spring Proxy Path

- Obtain the `@Cacheable` bean from Spring `ApplicationContext`.
- Call twice with the same key; verify repository invocation count.
- Check provider counters are recorded when `recordStats` is enabled.
- Test `condition=false` and `unless=true` to see differing request counts.
- Test self-invocation to demonstrate interceptor bypass in standard proxy mode.
- Verify auth/authorization on HIT still runs when designed properly.

### 32.2. Redis Lookup and TTL

- `SET key EX`, confirm positive `PTTL` near the expected range.
- After expiry, `GET` is MISS; do not require `expired_keys` to increment at exact wall-clock time.
- Proactive `DEL` must not be labeled `EXPIRED`.
- In a sandbox test with `maxmemory`, simulate eviction and read per-node `evicted_keys`.
- Redis timeout must record `ERROR`, not `MISS` or `NOT_FOUND`.
- Reconnect recovery must not reset app-level `sourceVersion` policy.

### 32.3. Multi-Tier Readback

With 100 sample requests, verify:

```text
L1 HIT               70
L1 MISS              30
L2 HIT on MISS       24
L2 MISS               6
Overall cache served 94
Origin logical misses 6
```

Verify that `origin_load_started` may **not equal 6** if single-flight, batching, or refills are active; tests must match the actual protocol rather than forcing all counts to be identical.

### 32.4. Stale Rejection

- Redis returns an envelope with a past `validUntil` → storage HIT but logical STALE.
- `sourceVersion` below watermark → reject, do not serve stale.
- L2 value has only 2 seconds left before deadline → L1 must not grant a fresh 60-second TTL.
- Wrong cache schema/version → separate decode error / validation rejection.
- Tenant mismatch → security reject, never counted as valid HIT.

## 33. Alerting and Fault Injection Matrix

| Scenario | Signal to observe | Desired outcome |
| --- | --- | --- |
| Fresh Caffeine pod starts | L1 MISS rises, L2 HIT may rise | Origin QPS within budget |
| L1 `maximumSize` reduced 10× | `SIZE` removals rise | Cache churn visible, memory assessed |
| TTL reduced from 120s to 10s | `EXPIRED`/LOAD rise with workload | Better freshness, source cost known |
| Redis `maxmemory` pressure | `evicted_keys` rises | Capacity alert, not confused with TTL |
| 100% Redis timeout | `ERROR` rises, not faked as MISS | Circuit/bulkhead/fallback protects source |
| Redis `noeviction` memory full | Write errors rise | Do not require `evicted_keys` to rise |
| 1,000 callers on same key | Single-flight joins rise | Actual origin loads far fewer than callers |
| 1,000 distinct keys | Source concurrency rises to cap | Backpressure, no overload |
| Source errors | Load failure counter rises | Do not cache `ERROR` as `EMPTY` |
| Expired key never accessed | Callback may not fire | Do not tie SLOs to callback timing |
| Manual `ProductChanged` invalidation | Invalidation events rise | Not mislabeled as expiration |
| Loader v41 puts after v42 | Publish rejected / old-version metric | No stale served |
| Permission revoked | Auth denied on cached value | No leak despite cache HIT |
| Wrong CDN header `public` | Security test fails | Stop/purge shared caching |
| Near-zero L2 TTL copied to L1 | Logical validation / hard TTL | Does not extend source age |
| Mixed old/new schema pods rollout | Decode/validation counters | Fail-safe, clear migration |
| Cache metrics exporter restart | Counter reset handled | Rates accurate, no negative values |
| Redis Cluster reshard | Per-node skew observed | Fleet totals understood accurately |
| High-cardinality filters | Distinct keys ↑, HIT ↓ | Selective admission / query optimization |
| Queue/connection wait rises | Source/load p99 ↑ | Origin limiter / tuning |

### 33.1. Fault Injection Must Measure Impact

Confirming "a Redis timeout happened" is not enough. Measure:

- Cache ERRORs, retries, source QPS/latency.
- Active origin loads, bulkhead rejections.
- API p95/p99, 5xx/503, and user impact.
- Recovery time when Redis returns.
- Whether stale or forbidden data was served.
- Whether metrics preserve outcome classification.

## 34. Diagnostic Runbook When Cache Hit Rate Drops Unexpectedly

Suppose `productById` L1 hit rate drops from 92% to 54% over 10 minutes:

**Step 1 — Validate the metric.** Same `cacheName`? Was the provider binding reset? Did pod count increase? Did `recordStats` config change? Is the LOOKUP denominator stable?

**Step 2 — Check error vs. MISS.** If Redis errors rose, it is a backend incident. If Caffeine misses rose while Redis HITs remain healthy, look at L1 cold start, eviction, or TTL.

**Step 3 — Compare eviction and expiration.** Rising `RemovalCause.SIZE` → check capacity/entry sizes. Rising `EXPIRED` → check TTL/access pattern. Rising explicit invalidations → check write rate/event fan-out.

**Step 4 — Inspect key reuse.** Did query parameter changes, schema key version, locale/tenant scope, or a rolling deployment create new keys? Never strip scope from keys just to boost hits and cause cross-tenant leaks.

**Step 5 — Inspect the source.** Are origin LOAD QPS/latency, DB pool wait, and CPU rising? If single-flight is working, higher MISSes may not linearly increase origin calls.

**Step 6 — Check correctness.** Are there `sourceVersion`/`validUntil` mismatches? Do not "fix" hit rate by removing validation or setting infinite TTLs.

**Step 7 — Intervene safely.** Increase capacity, adjust admission/TTL within SLA, fix canonical keys, deploy Redis L2, or optimize SQL. Compare before and after under the same workload.

### 34.1. Runbook When Redis `evicted_keys` Spikes

1. Check Redis node/shard, role, and `maxmemory-policy`.
2. Inspect `used_memory`, `used_memory_peak`, RSS, and fragmentation.
3. Identify the service/cache namespace generating writes or large values.
4. Check for `TTL=-1`, high-cardinality queries, and negative-cache bursts.
5. Check hot-key churn and L2 hit shifts.
6. Check origin QPS and cold-pod behavior.
7. Reduce payloads, tighten admission, tune TTL within SLA, or add capacity/shards if appropriate.
8. Ensure control state/generation keys are not evicted and breaking correctness.

### 34.2. Runbook When `expired_keys` Spikes

1. Is this normal TTL policy behavior?
2. Did recent workloads introduce many unique keys?
3. Is the app repeatedly PUTting short-TTL entries?
4. Did cache hit rate and origin LOAD degrade?
5. Do event invalidation or source freshness rules require short TTLs?
6. Never increase TTL if doing so serves stale prices or permissions.

## 35. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "A 95% cache hit rate means the system is healthy" | Need p95/p99, origin QPS, memory, freshness, and security |
| "Redis `keyspace_hits` is my service's HITs" | It covers Redis server/node lookups across all clients |
| "L1 80% + L2 75% = 155%" | Different denominators; 95% overall in the example |
| "500 MISS = 500 DB queries" | Single-flight, batching, retries, and refresh change the count |
| "Cache LOAD is Redis SET" | Source loading and cache publishing are two distinct steps |
| "Caffeine `evictionCount` is only SIZE" | Can include multiple causes the provider classifies as eviction |
| "Expired callback fires at the exact second TTL ends" | Cleanup and notification can lag |
| "`expired_keys` is keys that just reached their deadline" | Counts keys actually deleted by Redis due to expiry |
| "`evicted_keys` includes `DEL` and TTL" | Eviction is memory-driven, separate from expiry and `DEL` |
| "Redis `TTL=-1` means expired" | -1 means the key exists with no expiration |
| "A physical HIT is always a valid HIT" | Can be stale, wrong tenant/schema/version |
| "`@Cacheable` always invokes the method body" | HITs can bypass the method body |
| "Caffeine `recordStats` automatically counts all source calls" | Manual loads outside the loader API are not tracked automatically |
| "Redis `INFO keyspace` replaces app instrumentation" | Knows nothing about cache name, tenant, or business validity |
| "No EXPIRED events means no expirations" | Maintenance/cleanup may simply not have run yet |
| "Increasing TTL always improves effectiveness" | Can serve stale prices/permissions and violate SLAs |
| "Cache error is a MISS" | ERROR differs from key absence |
| "Negative `NOT_FOUND` is an ERROR" | A negative result is a valid source outcome, unlike a timeout |
| "Counter drop after restart means traffic dropped" | Counters reset; compute rate/increase |
| "Average pod hit rate is the fleet hit rate" | Must sum hits and lookups first |
| "A high-cardinality key makes a better metric label" | Explodes time-series cardinality and can leak PII |
| "Single-flight solves all stampedes" | Only coalesces same-key misses, not distinct keys |
| "CDN HITs show up in Spring Actuator" | CDN HITs never reach Spring |
| "Redis timeout = `NOT_FOUND`" | Infrastructure fault; must not be cached as negative result |
| "L1 TTL lower than L2 guarantees correctness" | Copying an old L2 value can still extend the source deadline |
| "Eviction=0 means memory is healthy" | `noeviction` can lead to write failures |
| "Optimizing HITs requires dropping `sourceVersion` validation" | Never trade off correctness |

## 36. Production Readiness Checklist for Cache Observability

1. Are `HIT/MISS/STALE/ERROR/BYPASS` defined under a clear contract?
2. Are provider physical HITs separated from application logical HITs?
3. Are metrics tagged by `cache_name`, `tier`, `provider`, and `result` with low label cardinality?
4. Is `origin_load_started/completed` measured independently of MISS?
5. Are single-flight joins/waiters and refreshes measured?
6. Are durations recorded for Redis GET, decode, source load, cache PUT, and end-to-end requests?
7. Is Caffeine `recordStats()` enabled and are caches bound to metrics?
8. Are removal causes `SIZE/EXPIRED/EXPLICIT/REPLACED` tracked when needed?
9. Are Caffeine lazy cleanup and listener timing understood?
10. Are Redis `keyspace_hits/misses` observed on the right node and not mistaken for service-level rates?
11. Are `expired_keys/evicted_keys` rates, `maxmemory`/`used_memory`/RSS, and write errors monitored?
12. Are unexpected `TTL=-1` keys and hard source deadlines monitored?
13. Are L1 conditional, L2 conditional, and overall hit rates calculated with the right denominators?
14. Is browser/CDN traffic that never hits the backend accounted for separately?
15. Are per-pod/fleet ratios computed from summed counts and reset-aware queries?
16. Are negative caching and source errors measured separately?
17. Are invalidation lag, `sourceVersion` publish rejections, and stale-served counts measured?
18. Are origin QPS/CPU/DB connection pool wait tracked to measure actual saved work?
19. Are dashboards available for hot vs. long-tail queries, payload bytes, and admission?
20. Are correctness/security SLOs independent of hit rate?
21. Are Redis failures, cold L1, memory pressure, time expiry, and stampedes tested?
22. Are Spring proxy/self-invocation and `condition`/`unless` annotations tested?
23. Has a data privacy review verified no raw keys, tokens, or PII appear in metrics/traces?
24. Are alerts linked to specific runbooks rather than fixed HIT thresholds alone?
25. Can caching be safely disabled or bypassed if observability detects a staleness violation?
26. Are baselines/canaries compared before changing TTL, capacity, or serializers?
27. Are synthetic checks in place to detect unauthorized or cross-tenant cache HITs?

## 37. Comprehensive Case Study Exercise

An e-commerce platform runs 10 Spring Boot pods with per-pod Caffeine L1, shared Redis L2, PostgreSQL, and a public CDN. Operations reports "95% cache hit rate, system healthy." Five-minute metrics show:

```text
Requests reaching Spring:            100.000
Caffeine L1 lookups:                 100.000
Caffeine L1 HIT:                      70.000
Caffeine L1 MISS:                     30.000

Redis L2 lookups:                     30.000
Redis L2 HIT:                         24.000
Redis L2 MISS:                         6.000

Origin loads actually started:         3.500
Origin load failures:                    100
Redis timeout errors:                    500 (logged separately)
Caffeine SIZE removal events:          4.000
Caffeine EXPIRED removal events:       1.200
Caffeine explicit invalidations:       2.500
Redis expired_keys delta:             8.000
Redis evicted_keys delta:             5.000
```

Additional symptoms:

- After a deploy, Caffeine HIT dropped from 90% to 70%.
- One Redis shard has memory near its limit and many arbitrary search keys.
- Some keys returned HIT from Redis even though `validUntil` had already passed.
- API p99 spiked during Redis timeouts, and DB pool wait climbed.
- A Redis `DEL` ran on `ProductPriceChanged`, yet the dashboard labeled it as "expired".
- An `ALLOW` permission entry remained in Caffeine after an admin revoked it.
- Micrometer tags include raw email, SKU, and user ID.
- The team proposes raising all cache TTLs from 30 seconds to 30 minutes.

### 37.1. Questions

1. Calculate Caffeine L1 hit rate.
2. Calculate Redis L2 conditional hit rate.
3. Calculate overall cache-served ratio over the 100,000 requests reaching Spring, setting aside the separately described ERROR/STALE cases.
4. Why should you not add the two hit-rate percentages together?
5. Why does having 6,000 Redis MISSes but only 3,500 origin loads started not necessarily indicate an instrumentation bug?
6. What mechanisms can make origin LOADs differ from MISSes?
7. If 100 origin loads fail, what is the failure rate out of 3,500 attempts?
8. Which outcome must a Redis timeout record, and why not MISS?
9. How do Caffeine `SIZE` and `EXPIRED` differ?
10. Does `CacheStats.evictionCount` necessarily equal the 4,000 `SIZE` removals?
11. Why does Redis `expired_keys` = 8,000 not mean 8,000 request MISSes?
12. Why did `evicted_keys` climb noticeably even though TTLs had not expired?
13. Which event should Redis `DEL` triggered by `ProductChanged` be counted under?
14. If a Redis key returns HIT but the source hard deadline is in the past, can it count as a valid HIT?
15. Does Caffeine `recordStats()` automatically count a manual source load outside `cache.get(key, loader)`?
16. If a source load starts on a cache MISS and succeeds, but Redis PUT fails, how should source success be counted?
17. If the CDN served 900,000 requests before Spring, which denominator do the above hit rates apply to?
18. Can the fleet hit rate be calculated by simply averaging the 10 pods?
19. Which metrics distinguish L1 being cold due to a rolling deployment vs. TTL?
20. Which metrics distinguish Redis expiration from memory pressure?
21. Why shouldn't all cache TTLs be increased to 30 minutes just to boost HITs?
22. What kind of issue is an `ALLOW` permission remaining in Caffeine after revocation? Can HIT rate detect it?
23. Why must raw emails or tokens never be used as metric labels?
24. Propose six core panels for a cache dashboard.
25. Propose five cause-and-effect alerts.
26. Name four Caffeine expiry/removal tests and four Redis/failure tests.
27. Write the overall HIT formula for two tiers in terms of `h1` and `h2`.
28. Propose a runbook when Redis `evicted_keys` suddenly spikes.
29. When source loader v41 writes after v42, what instrumentation is needed?
30. Propose measurements to verify the cache genuinely lowers database cost, rather than just showing a pretty HIT ratio.

### 37.2. Reference Answers

1. `70.000/100.000 = 70%`.
2. `24.000/30.000 = 80%`.
3. `(70.000+24.000)/100.000 = 94%` under a clean lookup model. If the 500 Redis ERRORs fall inside the 30,000 lookups, then this summary dataset is **not yet consistent as a complete outcome table**; verify counters and never classify errors as MISSes to make numbers look nicer.
4. L2 receives only the L1 MISS subset, giving it a denominator of 30,000 rather than 100,000.
5. Single-flight, batch queries, cancellation/bulkheads, negative entries, or measurement windows; inspect the protocol.
6. Single-flight, batching, retries, refresh-ahead, fallback on ERROR, request cancellation.
7. `100/3500≈2,86%` of load attempts assuming every started load completed within the window; if some remain in-flight, use matched completions as the denominator.
8. `ERROR`, because the backend did not confirm the key is absent.
9. `SIZE` is due to capacity/weight; `EXPIRED` is due to policy lifetime and cleanup.
10. No. Provider stats may include other removal causes such as expiry/collected, and callback timing can differ.
11. `expired_keys` counts keys deleted due to expiration, not individual request misses.
12. Redis `maxmemory` pressure, large payloads/high-cardinality keys, competing workloads.
13. Explicit `invalidation_total` or domain event, not expiration.
14. No; storage HIT but logical `STALE_REJECTED`.
15. No. Source calls outside the loader API require separate instrumentation.
16. Source load SUCCESS; Redis publication ERROR recorded separately.
17. The denominator of `100.000` requests reaching Spring; CDN HITs do not appear in app metrics.
18. No; sum HITs and LOOKUPs across all pods before dividing.
19. Pod age/restart/deployment markers, L1 size/`estimatedSize`, L2 hits, origin QPS.
20. Redis `expired_keys`/`evicted_keys` rates, memory/`maxmemory`, TTL distribution, write errors.
21. It can violate data freshness, permission revocation, increase staleness, and increase memory usage.
22. Integrity/security revocation failure; requires `sourceVersion`/`policyEpoch`, invalidation lag, and auth-on-hit tests; HIT rate alone is insufficient.
23. Data leakage and high time-series cardinality; use low-cardinality classes and redacted traces.
24. API p95/p99; per-tier HIT/MISS/ERROR; origin LOAD/QPS; removal causes/TTL; Redis memory/evictions; stale/invalidation lag.
25. Redis ERROR + origin QPS surge; L1 MISS + DB wait; Redis eviction + memory pressure; stale-served; invalidation lag exceeding SLA.
26. Caffeine: ticker expiration, load stats, size removal cause, explicit invalidate; Redis: TTL -1/-2, expiry miss, outage ERROR, memory eviction/cluster monitoring.
27. `h1+(1-h1)h2`, provided there are no errors/bypasses and assumptions hold.
28. Check shard, policy, memory/RSS, keys/payloads, high-cardinality traffic, origin QPS, admission/capacity, version control safety.
29. `cache_publish_rejected{reason=older_source_version}`, `sourceVersion` watermark, stale regression tests, and event latency traces.
30. Compare origin SQL QPS/CPU/IO/connection waits, API p95/p99, Redis/Caffeine memory/network, and correctness before and after on the same workload or canary.

## Key Takeaways

**HIT, MISS, LOAD, EVICTION, and EXPIRATION are distinct signals**: lookup HIT/MISS measures value reuse at a tier; LOAD measures actual source fetching; EVICTION measures entries dropped for capacity/other provider causes; EXPIRATION reflects time-based lifecycle; and explicit INVALIDATION is an application decision. In a **Caffeine L1 → Redis L2 → database** stack, L2's hit rate is **conditional on L1 MISSes**, overall ratios must share a consistent request denominator, and one MISS does not automatically mean one source call due to single-flight, batching, refresh, retries, and errors. **Caffeine `CacheStats`** requires `recordStats()` and should be paired with `RemovalCause` to separate `SIZE`/`EXPIRED`/`EXPLICIT`. **Redis `keyspace_hits/misses`, `expired_keys`, and `evicted_keys`** are server/node-level counters—not per-cache-name or business-validity metrics; expiration can run lazily/delayed and memory eviction differs from `DEL`. **Proper observability** includes `HIT/MISS/STALE/ERROR/BYPASS` outcomes, origin LOAD success/failure/duration, TTL/hard deadlines, invalidation lag, `sourceVersion`, capacity/memory, API p95/p99, and security checks. Optimizing a cache does not mean maximizing hit rate: the goal is **reducing latency and origin load while keeping data accurate, fresh, and safe in operations**.
