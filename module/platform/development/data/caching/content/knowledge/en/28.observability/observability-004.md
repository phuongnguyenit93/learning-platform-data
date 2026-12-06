# Tracking Errors, Timeouts, and Fallback Requests

A system using Caffeine in front of Redis and PostgreSQL can achieve a 99% cache hit rate yet still suffer a severe outage: Redis timeouts are silently turned into cache misses, every request opens another database query, and users only notice when p99 spikes or the API starts failing. Another system with a 90% hit rate—where fallback is bounded, data never exceeds hard freshness deadlines, and response times remain stable—can operate far more reliably.

To evaluate cache resilience, **looking only at hits and misses is not enough**. You must distinguish **Redis answering that a key is absent** from **Redis not answering**; distinguish **a caller requesting fallback** from **a loader actually touching the source**; distinguish **an error recovered by retry** from **a final error reaching the user**; and measure the impact on **latency, connection pools, freshness, and correctness**. This matters especially when a cache-tier failure can cascade down to the authoritative data source.

The lesson **"Tracking Errors, Timeouts, and Fallback Requests"** belongs to the **Observability** chapter of the **DATA_CACHING** module. The overall goal is designing caches that cut latency and source load while controlling **correctness, freshness, and capacity** through cache keys, TTL, eviction, invalidation, stampede protection, distributed caching, **Caffeine, Redis, and Spring Cache**, and then **measuring operational effectiveness**. This lesson builds an observability model clear enough to investigate outages, define SLOs, instrument code, build dashboards and alerts, and test failure modes.

## 1. Opening Scenario: A Pretty Hit Rate While the Source Overloads

Suppose a reporting API runs across 20 JVMs:

```text
HTTP request QPS         = 40.000
Caffeine L1 hit ratio    = 92% across all eligible requests
Redis L2 hit ratio       = 95% among L1-miss requests
PostgreSQL source budget = 500 aggregate loads/s
Latency per source load  = 250 ms (illustrative)
```

When every tier is healthy:

\[
Q_{L2}=40.000(1-0{,}92)=3.200\ \text{lookups/s}
\]

\[
Q_{\text{source,normal}}=3.200(1-0{,}95)=160\ \text{loads/s}
\]

If Redis fails and code turns every timeout into a miss:

\[
Q_{\text{fallback candidates}}=3.200\ \text{requests/s}
\]

That is **20×** normal source load and **6.4×** the 500 loads/s budget if every candidate opens its own query.

The observability problem is that the system may still report **92% L1 hits**, the API may still return 200s during the first few seconds, and the Redis L2 hit rate may be misreported if timeouts are excluded from the denominator. You need metrics for **Redis errors, fallback demand, actual source calls, and source saturation** to see the incident before the database stops serving.

## 2. A Single Request Has Multiple Independent States

Do not treat "cache outcome" as one single label for the entire request. Model a request across at least four layers:

| Layer | Observation unit | States to distinguish |
| --- | --- | --- |
| L1 Caffeine | Lookup in one JVM | HIT, MISS, EXPIRED/INVALID, LOAD_ERROR |
| L2 Redis | Logical Redis lookup | HIT, MISS, ERROR/TIMEOUT, DECODE_ERROR |
| Source loader | One logical load and physical attempts | SUCCESS_FOUND, NOT_FOUND, ERROR, TIMEOUT, REJECTED |
| API/domain | Final request outcome | OK_FRESH, OK_STALE_ALLOWED, NOT_FOUND, DEGRADED, ERROR |

One request can produce this sequence:

```text
L1 MISS
-> L2 TIMEOUT
-> source fallback permit ACQUIRED
-> DB FOUND
-> Redis PUT TIMEOUT
-> API 200 OK
```

From the **user experience** perspective, the request succeeded; from **infrastructure**, two Redis errors occurred. If you count only `http_server_requests_seconds_count{status="5xx"}`, the cache outage is nearly invisible.

### A Measurement Rule

**Each layer must record its own outcome; never let an eventually successful response erase evidence of failures at earlier layers.**

## 3. Cache MISS Differs from CACHE ERROR

A Redis `GET key` validly returning nil is a **MISS**. A Redis `GET key` timing out is an **ERROR**, because the caller still does not know whether the key exists.

| Situation | Metric classification | Can you infer source data? |
| --- | --- | --- |
| Redis GET returns nil | `miss` | No |
| Redis GET returns valid payload | `hit`, then verify scope/version | Not enough by itself for current state |
| Redis GET times out | `error_timeout` | No |
| Redis connection refused | `error_connect` | No |
| Redis ACL/NOAUTH | `error_auth` | No |
| Redis payload fails deserialization | `invalid_decode` | No |
| Cached result `COUNT=0` | `hit`, value is zero | Valid business result if valid |
| Cached `NOT_FOUND` | `hit_negative` | Source previously confirmed absence per scope |
| PostgreSQL returns 0 rows | `source_not_found` | Valid domain result |
| PostgreSQL times out | `source_error` | No |

**Never fold cache errors into misses** in code for "resilience". Even if a Spring `CacheErrorHandler` suppresses exceptions and invokes the loader, still record `cache_get_error` separately.

## 4. Fallback Is a Decision, Not Yet a Source Call

Separate these milestones:

1. **Fallback eligible:** no usable cached value exists (miss, error, invalid/stale).
2. **Fallback requested:** orchestration decides the source is needed.
3. **Fallback admitted:** source limiter grants a permit.
4. **Fallback coalesced:** request becomes a follower of an in-flight loader.
5. **Fallback started:** the leader actually starts a source load.
6. **Fallback attempt:** a physical DB/HTTP source call, potentially including retries.
7. **Fallback completed:** source returns a result or error.
8. **Fallback served:** source result or permitted stale value is returned to the client.

Example with 1,000 concurrent requests for the same key and Caffeine single-flight:

```text
fallback_requested   = 1.000
source_load_leaders  = 1
coalesced_followers  = 999
physical_db_queries  = 1
```

In practice, when 20 JVMs miss together, each JVM may have one leader; Redis L2 may not coalesce cluster-wide. Therefore, **never use `fallback_requested` to infer DB QPS directly**.

### Measurement Conclusion

To know whether the cache protects the source, measure **source physical attempts** and database concurrency; to know fallback demand, measure **fallback requested/admitted/rejected**. Both groups are essential.

## 5. A Consistent Taxonomy Across the Entire Service

Suggested outcome sets:

```text
CacheLookupOutcome:
    hit_valid
    miss
    hit_stale
    invalid_schema
    invalid_scope
    invalid_revision
    error_timeout
    error_connect
    error_auth
    error_cluster
    error_other

FallbackReason:
    l1_miss_l2_miss
    l2_unavailable
    cache_decode_error
    cache_stale
    min_revision_unmet
    manual_bypass
    rollout_cold_start

FallbackAdmission:
    admitted
    coalesced
    rejected_bulkhead
    rejected_rate_limit
    rejected_deadline
    circuit_open

SourceOutcome:
    found
    not_found
    timeout
    error
    cancelled
```

These are **suggested enum names**, not built-in sets provided by every client or Micrometer. Enums should be **fixed, versioned, and low-cardinality**. Never use raw exception messages, SQL statements, URLs containing user IDs, or Redis keys as metric labels.

### Two Key Choices

- `miss` applies only when the backend **explicitly answers that the entry is absent**.
- `error_timeout` applies when a layer exhausts its timeout budget; separate pool-acquire timeout, connection timeout, and command timeout if deeper analysis is needed.

## 6. Place Metrics at the Boundary Where Events Happen

```mermaid
flowchart TD
    API[HTTP request] --> AUTH[Authorization / scope validation]
    AUTH --> L1[Caffeine L1 lookup]
    L1 -->|hit| RET[Response]
    L1 -->|miss| L2[Redis L2 lookup]
    L2 -->|hit| PROMOTE[Promote to L1]
    PROMOTE --> RET
    L2 -->|miss / error / invalid| DEC[Fallback decision]
    DEC -->|rejected| DEG[Degraded / 503 / allowed stale]
    DEC -->|admitted| SF[Single-flight / source bulkhead]
    SF --> SRC[(PostgreSQL or source read model)]
    SRC --> CACHEPUT[Optional cache put]
    CACHEPUT --> RET
```

Instrumentation points:

- Before/after L1 GET: outcome, lookup duration.
- Before/after Redis GET: attempts, outcome, latency, error family.
- Fallback decision: reason, admitted/rejected/coalesced.
- Leader loader: actual DB call(s), query duration, and result.
- Cache PUT/EVICT: success/failure **separate from GET**.
- Response: final status, fresh/stale/degraded, end-to-end duration.
- Commit/invalidation pipeline: revision, lag, and retry backlog.

**Do not instrument only at the controller or repository.** The controller does not know Redis nil vs. timeout; the repository does not know requests were coalesced as followers.

## 7. Distinguish Logical Operations from Physical Attempts

One logical `cache.get(key)` can trigger multiple network attempts when the client retries:

```text
Logical Redis GET = 1
Physical attempt 1 -> connect timeout
Physical attempt 2 -> success HIT
API result -> OK

cache_lookup_total{outcome="hit"} = 1
redis_attempt_total{outcome="timeout"} = 1
redis_attempt_total{outcome="success"} = 1
cache_retry_recovered_total        = 1
```

If you count only final logical failures, the system looks healthy while Redis is flapping. If you count only physical timeouts, it looks like every request is failing.

Define retry amplification:

\[
A_{\text{retry}}
=\frac{\text{physical attempts}}{\text{logical operations}}
\]

For example, 4,000 logical GETs generating 5,200 physical attempts:

\[
A=5.200/4.000=1{,}30
\]

This indicates **30% extra attempts**, not that 30% of logical requests failed. Pair it with recovery/error rates and latency.

## 8. Define a Metric Contract Before Building Dashboards

A metric is only useful when it has:

- **Name:** durable and meaningful.
- **Unit:** seconds, bytes, count, or ratio.
- **Event boundary:** before or after retries, after load or after response.
- **Scope:** L1/L2/source, cache region, and operation.
- **Outcome taxonomy:** hit/miss/error/rejected.
- **Cardinality policy:** allowed labels and max values.
- **Denominator:** which event set ratios divide by.
- **Ownership:** team responsible for maintenance.
- **Instrumentation version:** annotate dashboards when semantics change.
- **SLO relationship:** does this signal indicate user or data health?

Example contract:

```yaml
name: app_cache_lookup
kind: counter
unit: operations
when: after_one_logical_cache_get
labels:
  cache_tier: [l1, l2]
  cache_region: finite-configured-list
  outcome: [hit, miss, stale, invalid, error]
privacy:
  exclude_raw_keys: true
  exclude_tenant_ids: true
owner: platform-cache
```

This is an **illustrative example in the lesson**, not a file you need to create. A cache region might be `product_card` or `merchant_dashboard`; avoid dynamic regions like `product_card_tenant-123`.

## 9. Counters, Timers, Gauges, and Histograms

| Type | Example | When to use |
| --- | --- | --- |
| Counter | `app_cache_lookup_total` | Cumulative event counts; compute rates via `rate()` |
| Timer/Histogram | `app_cache_get_duration_seconds` | Latency distribution p50/p95/p99 |
| Gauge | `app_cache_inflight` | Current active work/queue depth |
| Counter | `app_fallback_total` | Fallback demand and decision outcomes |
| Counter | `app_source_load_total` | Actual source loads |
| Gauge | `app_invalidation_backlog` | Pending invalidations |
| Histogram | `app_commit_to_visible_seconds` | Commit-to-visible lag |
| Gauge | `app_cache_entries` | Current capacity if provider exposes it |

**Count errors with counters, never gauges that reset arbitrarily.** Note that metric names across Micrometer, Prometheus, and OpenTelemetry can differ due to exporter conventions. For example, a Micrometer `Timer` typically exports histogram count/sum/buckets per registry rules; verify the actual series names in Prometheus instead of assuming raw Java names match verbatim.

## 10. Minimal Metric Set for a Two-Tier System

| Example metric name | Type | Recommended labels |
| --- | --- | --- |
| `app_cache_lookup_total` | Counter | tier, region, outcome |
| `app_cache_lookup_duration_seconds` | Histogram | tier, region, operation |
| `app_cache_operation_error_total` | Counter | tier, region, operation, family |
| `app_cache_retry_total` | Counter | tier, region, operation, result |
| `app_fallback_total` | Counter | region, reason, decision |
| `app_fallback_wait_duration_seconds` | Histogram | region, outcome |
| `app_source_load_total` | Counter | source, region, reason, outcome |
| `app_source_load_duration_seconds` | Histogram | source, region, outcome |
| `app_source_inflight` | Gauge | source, pool |
| `app_source_bulkhead_rejected_total` | Counter | source, region |
| `app_cache_coalesced_total` | Counter | region, tier |
| `app_cache_put_total` | Counter | tier, region, outcome |
| `app_cache_evict_total` | Counter | tier, region, outcome |
| `app_cache_stale_rejected_total` | Counter | region, reason |
| `app_cache_revision_gap` | Gauge/histogram per contract | region/scope class |
| `app_cache_invalidation_lag_seconds` | Histogram | event family, region |

This is a **recommended custom instrumentation set**, not out-of-the-box Spring Boot Actuator defaults. Rename to match internal conventions, but avoid changing semantics across services without updating dashboards.

## 11. Hit Rate Must State Its Denominator Clearly

Cache tier hit ratio:

\[
H=\frac{N_{\text{hit}}}{N_{\text{hit}}+N_{\text{miss}}}
\]

This expression covers **successful lookups returning valid hit/miss**, excluding errors. Therefore, always report alongside it:

\[
A_{\text{lookup}}=
\frac{N_{\text{hit}}+N_{\text{miss}}}
{N_{\text{hit}}+N_{\text{miss}}+N_{\text{error}}}
\]

With 9,000 HIT, 500 MISS, and 500 ERROR:

\[
H=9.000/9.500\approx94{,}74\%
\]

\[
A_{\text{lookup}}=9.500/10.000=95\%
\]

Reporting 94.74% hits without reporting the **5% Redis lookup error rate** causes readers to miss the primary incident.

### How to Handle STALE/INVALID States

Decide consistently which numerator or denominator they belong to. A `HIT_STALE` physically finds an entry yet **is not a `HIT_VALID`** for freshness. Measure at least:

- **Physical entry hit** per provider.
- **Business usable hit** after schema/scope/version/hard-TTL checks.
- **Stale served within contract**.
- **Stale rejected**.

Never substitute provider cache hit ratio for **usable cache hit ratio** when the adapter enforces version or authorization validation.

## 12. L1/L2 Conditional Hit Rate and Combined Hit

In a two-tier cache:

- L1 hit rate is over **eligible requests passing through L1**.
- L2 hit rate is over **L1 misses that actually reach L2**.
- L2 error rate is over **logical L2 lookups**.
- Source loads do not equal cache misses when retries, coalescing, or errors occur.

Ignoring errors and complex invalidations, combined hit:

\[
H_{\text{combined}}=H_{L1}+(1-H_{L1})H_{L2}
\]

Example `H_L1=0,92`, `H_L2=0,95`:

\[
H_{\text{combined}}=0{,}92+0{,}08\times0{,}95=0{,}996
\]

Or **99.6%** of requests hit at least one tier in this simplified model.

**Never add 92% + 95% = 187%.** And do not apply this formula if L2 hit ratio is measured over **all traffic** or if errors are folded into misses without separate accounting.

## 13. Fallback Rate Needs at Least Three Denominators

A dashboard can show:

**A — Share of requests requesting fallback**

\[
F_{\text{requested}}=
\frac{\text{fallback requested}}
{\text{eligible API reads}}
\]

**B — Share of fallback requests that actually start a loader**

\[
F_{\text{leader}}=
\frac{\text{source load leaders}}
{\text{fallback requested}}
\]

**C — Share of source loads that fail**

\[
F_{\text{source error}}=
\frac{\text{source loads error/timeout}}
{\text{source loads started}}
\]

Without stating the denominator, "10% fallback" is ambiguous: 10% of API requests, 10% of L2 misses, or 10% of source permits rejected?

### Never Use HTTP Request Count as Source Query Count

One request may read three cache keys and open two DB queries; or 1,000 requests may be served by one single-flight leader. Distinguish **logical source loaders vs. physical SQL/HTTP attempts**.

## 14. Classify Fallback Reasons Separately

| Reason | Cause | Typical remediation differs |
| --- | --- | --- |
| `normal_miss` | Key absent / expired / evicted | Warmup / TTL / admission / key reuse |
| `cache_unavailable` | Redis timeout, cluster failure | Breaker, routing/timeouts, fallback budget |
| `cache_decode_error` | Schema/serializer error | Rollout/codec fix, targeted key invalidation |
| `cache_stale` | Soft/hard deadline missed | Refresh, freshness contract |
| `cache_version_mismatch` | Revision below `minRevision` | Version-aware load/guard |
| `manual_bypass` | Feature toggle / debug / critical read | Audit config, source load |
| `authorization_unverifiable` | Unable to verify permissions | Fail-closed or auth source; never trust cache |
| `cold_deployment` | L1 restart / namespace change | Controlled warmup |

**A fallback request can have multiple contributing factors** (L1 miss, L2 timeout, invalid revision). Pick one **primary reason** for low-cardinality metrics, keeping sequence details in traces/logs when needed.

## 15. Never Label "Fallback Succeeded" Just Because the API Returned 200

Possible outcomes include:

```text
Fallback attempt:
    source FOUND -> 200 OK FRESH
    source NOT_FOUND -> 404 (verified, authorized)
    source TIMEOUT -> 503
    source busy -> 503 or degraded
    stale L1 within hard deadline -> 200 OK STALE_ALLOWED
    stale expired -> unusable, error or alternate fallback
```

A `200 STALE_ALLOWED` can satisfy the **availability SLO** while consuming or failing the **freshness SLO** if staleness exceeds bounds. A source `NOT_FOUND` does not mean fallback failed; it is a valid business outcome.

### Two Metric Layers

- **Technical recovery:** did the fallback source request complete?
- **Business fulfillment:** did the user receive data that is fresh enough, properly scoped, and invariant-compliant?

**Avoid a single `"fallback_success"` counter used to conclude cache failures have no product impact.**

## 16. Timeout Budgets: Measure Timeout Types, Not Just Exception Counts

A Redis read spends time across:

```text
DNS / topology discovery
  -> TCP connect / TLS handshake
  -> client connection pool wait
  -> command queue wait
  -> network round-trip
  -> Redis processing
  -> deserialize
  -> application validation
```

Depending on the client, each step exposes different metrics; an app timer wrapping the whole `cache.get` measures the aggregate at the application boundary.

Classify timeouts:

- **Connection timeout:** unable to open socket/connection.
- **Pool acquire timeout:** client couldn't borrow a connection within budget.
- **Command timeout:** command didn't receive a reply within its limit.
- **Overall request timeout:** total operation exceeded deadline, possibly across attempts.
- **Source loader timeout:** PostgreSQL or upstream HTTP was slow.
- **Follower wait timeout:** request waited too long on a single-flight leader.
- **Queue timeout:** waiting on a source bulkhead/worker exceeded budget.

**Do not lump all types into one `redis_timeout` metric and assume the Redis server is slow.** Pool starvation can come from the application spawning too many connections or requests, not Redis CPU.

## 17. Distributed Timeout Budget: Measure Across the Chain

An API with a **250 ms** deadline might allocate:

```text
Auth + input validation:        20 ms
L1 lookup:                      2 ms
Redis L2 GET:                  25 ms
Fallback queue / permit:       15 ms
PostgreSQL read:              140 ms
Serialize/write response:      20 ms
Safety margin:                 28 ms
                              -------
Total:                        250 ms
```

This is an **illustrative budget**, not a default config. If Redis times out after 200 ms and the app grants DB another 200 ms, the request can no longer meet its 250 ms goal.

Measure:

- Remaining request deadline upon entering Redis.
- Actual duration spent in each phase.
- Retry delays.
- Time spent waiting for a source permit.
- Actual source service time.
- Work canceled when the deadline expires.

### Do Not Assume Future Timeouts Always Cancel Underlying I/O

`CompletableFuture.orTimeout` can fail the caller while the underlying JDBC or Redis call continues running. API timeout metrics and source in-flight counts can **diverge after the request completes**. Measure actual physical source loads, not only visible futures.

## 18. p95/p99 and Histograms Matter More Than Means

Suppose Redis GET shows:

```text
99% requests: 2 ms
1% requests: 300 ms
Average: ~4,98 ms
```

A ~5 ms average looks fine, yet the 1% tail can blow the request deadline. Track:

- p50: typical operation.
- p95/p99: tail latency.
- Timeout count/rate by operation.
- Connection pool wait p95/p99.
- Source fallback wait p95/p99.
- End-to-end API p95/p99.

**Do not sum per-tier p99s to compute API p99**: quantiles do not add linearly, and requests follow different paths. To diagnose tail causes, use **distributed traces** and per-path histograms.

### Histograms Supporting SLOs

In Prometheus, if buckets exist for `app_cache_lookup_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.99,
  sum by (le, cache_tier) (
    rate(app_cache_lookup_duration_seconds_bucket[5m])
  )
)
```

This expression assumes **classic histogram buckets** with that name; with Prometheus native histograms or another exporter, adjust the syntax. Verify the actual emitted metrics before putting queries into production.

## 19. What Spring Boot Actuator/Micrometer Gives You Out of the Box vs. What Is Missing

In a Spring Boot app, Micrometer/Actuator can provide:

- HTTP server request duration/count.
- HikariCP JDBC connection pool metrics (if used).
- JVM/GC/thread/CPU metrics.
- Caffeine cache metrics when stats are enabled and properly bound.
- Redis client metrics/latency depending on client/config/observation setup.

However, it does **not provide by default** these business metrics:

- Fallbacks requested due to Redis errors.
- Fallbacks rejected due to a source bulkhead.
- Cache hits rejected because `minRevision` was not met.
- Permission mismatches.
- Source load leaders vs. coalesced followers.
- Business stale responses.
- Commit-to-cache-visible lag.
- Stale fills after invalidation.

These must be instrumented **in orchestration code or the domain adapter**. Do not assume enabling `management.endpoints.web.exposure.include=prometheus` tells you why fallbacks occur.

## 20. Caffeine: Enable `recordStats` and Understand Its Limits

Example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductCard> localCache = Caffeine.newBuilder()
    .maximumSize(100_000)
    .expireAfterWrite(java.time.Duration.ofSeconds(30))
    .recordStats()
    .build();
```

The provider then exposes `localCache.stats()` with request/hit/miss/eviction/load-time figures per API. When Spring/Micrometer is configured appropriately, those cache metrics can be bound.

**However, check how you call the cache:**

- `getIfPresent` vs. `get(key, loader)` have different semantics.
- Native hit/miss knows nothing about tenant, revision, or hard-deadline validity.
- A healthy local Caffeine cache does not prove Redis L2 is healthy.
- Reload/refresh failures must be instrumented.
- Stats are per cache instance/JVM; aggregating in Prometheus must avoid double-counting logical requests.
- Enabling metrics carries overhead, cardinality, and version differences; test with real configs.

### A Caffeine HIT Can Still Be Unusable

If the cached entry is rev42 while the request requires `minRevision=43`, the native cache returns a hit, yet the app must record **`hit_invalid_revision`** and trigger fallback. Do not alter the provider hit counter; add a separate business-validation metric.

## 21. Redis Metrics Need Both Client-Side and Server-Side Sources

**Client-side** sees:

- Connection/pool acquire time.
- Command timeouts and failure families.
- Retry/redirect counts if instrumented.
- Network RTT.
- Client serialization/codec duration.
- Rate of logical GETs.

**Redis-side** sees:

- `INFO stats`: `keyspace_hits` / `keyspace_misses`, evicted/expired keys depending on version.
- `INFO memory`: memory usage, fragmentation, and `maxmemory` pressure.
- Connected clients / rejected connections.
- Server command latency/slowlog where appropriate.
- Replication/Cluster topology/failover health.
- CPU and network throughput.

### Redis Server Keyspace Hit Ratio ≠ API Hit Ratio

Redis `keyspace_hits` / `keyspace_misses` measures server-wide key lookups on relevant commands, potentially spanning **other apps, other keys, and other command types**. It does not split by cache region, knows nothing of Caffeine L1, and knows nothing about post-validation usability.

Use client/app metrics for **per-business-path** effectiveness; use Redis `INFO` for **backend infrastructure** troubleshooting.

## 22. Redis Cluster: Monitor Per-Shard While Keeping Service Totals

In Redis Cluster, a single node can degrade independently:

```text
Shard/Node S1: 2ms p99
Shard/Node S2: 250ms p99
Shard/Node S3: 3ms p99
```

Looking only at the cluster mean can hide a hot slot. Track:

- Per-node/shard command p99 and errors.
- Redis Cluster topology, slot migrations, and failover events.
- Client `MOVED`/`ASK`/`TRYAGAIN`/`CLUSTERDOWN`, classified cleanly.
- Key distribution/hot-key signals, protecting sensitive data.
- Connection pool behavior to each node.
- Shared source fallback by cache region, not only by node.

**Never attach raw Redis keys as Prometheus labels to find hot keys.** Use sampling, safe key fingerprints in bounded-retention traces/logs, and dashboards aggregated by region/shard.

## 23. Spring Cache `ErrorHandler` Can Make Errors "Disappear"

A `CacheErrorHandler` can suppress a Redis GET exception so the method executes and returns the source value. From the API perspective, the response succeeds; from the repository perspective, the source ran; yet without metrics in the handler, **you cannot tell whether fallback came from a MISS or a Redis outage**.

Sketch:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.interceptor.CacheErrorHandler;

final class ObservableCacheErrorHandler implements CacheErrorHandler {
    private final CacheTelemetry telemetry;

    ObservableCacheErrorHandler(CacheTelemetry telemetry) {
        this.telemetry = telemetry;
    }

    @Override
    public void handleCacheGetError(
            RuntimeException exception, Cache cache, Object key) {
        telemetry.cacheError(
            cache.getName(), "get", classify(exception)
        );
        // Only suppress if source fallback is separately bounded.
    }

    @Override
    public void handleCachePutError(
            RuntimeException exception, Cache cache,
            Object key, Object value) {
        telemetry.cacheError(
            cache.getName(), "put", classify(exception)
        );
        // Consider propagating if cache PUT is part of a consistency protocol.
        throw exception;
    }

    @Override
    public void handleCacheEvictError(
            RuntimeException exception, Cache cache, Object key) {
        telemetry.cacheError(
            cache.getName(), "evict", classify(exception)
        );
        throw exception; // Evict error may leave stale entries behind.
    }

    @Override
    public void handleCacheClearError(
            RuntimeException exception, Cache cache) {
        telemetry.cacheError(
            cache.getName(), "clear", classify(exception)
        );
        throw exception;
    }

    private String classify(RuntimeException error) {
        return "backend_error"; // replace with allowlisted exception classes
    }
}
```

`CacheTelemetry` is an illustrative adapter to implement. Register `CacheErrorHandler` via the appropriate Spring mechanism for your version, test actual exception types, and ensure **fail-open GETs do not drive the source past budget**. Note that the handler only sees errors inside Spring Cache interceptor operations; loader or reactive async errors may need instrumentation at a different boundary.

## 24. Never Infer Source Fallback From Repository Call Count Alone

If `repository.load` runs, you cannot tell from the call alone whether it was:

- A normal cache miss.
- Cache unavailable.
- Request `minRevision` too high causing bypass.
- Scheduled refresh.
- Background cache warming.
- An API intentionally reading the source for transactional exactness.
- A test/reconciliation load.
- A retry of a source loader.

Pass a **classified reason context** to the source adapter or record it in orchestration:

```text
SourceLoadContext {
    origin: "request" | "scheduled_refresh" | "reconcile"
    reason: "normal_miss" | "cache_unavailable" | ...
    cacheRegion: "product_card"
    requiredMinRevision: optional
}
```

Avoid arbitrary `ThreadLocal` usage in async/WebFlux code; use an explicit immutable context or controlled Reactor Context. Never put raw tenant/user IDs into metrics, though context can safely support authorization and redacted tracing.

## 25. Micrometer: Example Measuring Lookup, Fallback, and Source Load

An illustrative telemetry adapter:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.Set;

final class CacheTelemetry {
    private final MeterRegistry registry;
    private static final Set<String> OUTCOMES =
        Set.of("hit", "miss", "stale", "invalid", "error");

    CacheTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    void lookup(String tier, String region,
                String outcome, Duration elapsed) {
        String safeOutcome = OUTCOMES.contains(outcome)
            ? outcome : "error";

        Counter.builder("app.cache.lookup")
            .tag("tier", tier)
            .tag("region", region)
            .tag("outcome", safeOutcome)
            .register(registry)
            .increment();

        Timer.builder("app.cache.lookup.duration")
            .tag("tier", tier)
            .tag("region", region)
            .register(registry)
            .record(elapsed);
    }

    void fallback(String region, String reason, String decision) {
        Counter.builder("app.fallback")
            .tag("region", region)
            .tag("reason", reason)
            .tag("decision", decision)
            .register(registry)
            .increment();
    }

    void sourceLoad(String region, String outcome, Duration elapsed) {
        Counter.builder("app.source.load")
            .tag("region", region)
            .tag("outcome", outcome)
            .register(registry)
            .increment();

        Timer.builder("app.source.load.duration")
            .tag("region", region)
            .tag("outcome", outcome)
            .register(registry)
            .record(elapsed);
    }
}
```

**This sample is intentionally simplified.** Add allowlist/validation for **tier, region, reason, and decision**, not just `outcome`; configure histogram/SLO buckets; reuse meters cleanly per registry behavior; enforce error taxonomy; handle async timing; and guarantee each event is recorded once. `Counter.builder(...).register` typically returns the existing meter for the same name/tags, but unbounded dynamic tags must never be created.

In a Prometheus registry, `app.cache.lookup` may export as `app_cache_lookup_total`, so **verify exact exported names and labels** for your Micrometer version and exporter.

## 26. Instrumenting at the Cache Adapter: Preserving the Root Cause

A directional example for Redis lookup:

```java
import java.time.Duration;

CacheRead readRedisWithTelemetry(String key, String region) {
    long started = System.nanoTime();
    String outcome = "error";

    try {
        String json = redis.opsForValue().get(key);

        if (json == null) {
            outcome = "miss";
            return new CacheMiss();
        }

        try {
            CacheEnvelope value = decoder.decode(json);
            if (!isUsable(value)) {
                outcome = "invalid";
                return new CacheInvalid("validation_failed");
            }

            outcome = "hit";
            return new CacheHit(value);
        } catch (CodecException problem) {
            outcome = "invalid";
            telemetry.cacheError(region, "get", "decode");
            return new CacheInvalid("decode_error");
        }

    } catch (RedisConnectionFailureException error) {
        outcome = "error";
        telemetry.cacheError(region, "get", "connection");
        return new CacheUnavailable(error);
    } catch (QueryTimeoutException error) {
        outcome = "error";
        telemetry.cacheError(region, "get", "timeout");
        return new CacheUnavailable(error);
    } finally {
        telemetry.lookup(
            "l2", region, outcome,
            Duration.ofNanos(System.nanoTime() - started)
        );
    }
}
```

This is **Java pseudocode**: `CacheRead`, `decoder`, `CacheEnvelope`, exception classes, `isUsable`, `redis`, and telemetry methods must be built against your real Spring Data Redis/client types. Some timeout exceptions may subclass or be wrapped under `DataAccessException`; classify carefully and avoid double counting.

**Key takeaways from this pattern:** record the outcome in `finally` so every logical lookup is counted once; cache MISS does not enter `catch`; decode failure is `invalid`, not `miss`; and raw keys never enter metrics.

### Instrumenting Code Outside the `try` Block

If key construction, authorization, or policy validation fails **before Redis GET**, do not record that failure as `redis_get_timeout`. Tracing spans can pinpoint the failing step, while cache metrics start only when the cache operation actually executes.

## 27. Attaching the Fallback Reason to the Source Loader

An adapter can take explicit context:

```java
enum FallbackReason {
    NORMAL_MISS,
    CACHE_UNAVAILABLE,
    CACHE_INVALID,
    CACHE_STALE,
    REQUIRED_REVISION
}

enum FallbackDecision {
    ADMITTED,
    COALESCED,
    REJECTED_BULKHEAD,
    REJECTED_DEADLINE
}

record LoadRequest(
    ProductKey key,
    FallbackReason reason,
    long minRevision
) {}
```

Then:

```text
request source load
  -> record fallback_total{reason,decision}
  -> if coalesced: do NOT record new physical source query
  -> if admitted leader: record source_load_started
  -> for each actual DB retry: record source_attempt
  -> on completion: record source duration/outcome
```

A request can become a **follower** of a leader after hitting a cache error; if tracing design allows, link the follower's trace to the shared load. Never attach raw `ProductKey` as a Prometheus label.

### Coalescing Ratio

One definition:

\[
C=\frac{\text{fallback requests coalesced}}
{\text{fallback requests admitted or coalesced}}
\]

A high ratio can look good when a hot key is cold, yet it also signals **many callers waiting on the same loader**. Pair it with follower wait p95/p99 and request deadlines to see whether users are actually served in time.

## 28. Tracing a Request From HTTP Through Redis to the Source

A sound trace:

```text
HTTP GET /api/products/{id}                         115 ms
  ├─ authz.verify_scope                         4 ms
  ├─ caffeine.lookup                            0.2 ms [miss]
  ├─ redis.get                                  25 ms [timeout]
  ├─ fallback.decide                            0.5 ms [reason=cache_unavailable]
  ├─ bulkhead.wait                              15 ms [admitted]
  ├─ source.read                                60 ms [found]
  ├─ redis.put                                  9 ms [error_connect]
  └─ response.serialization                      1 ms
```

These durations are illustrative; real totals include overhead and spans can overlap. Tracing helps answer:

- Did Redis actually time out before the source load?
- How much time did the request spend retrying?
- How long did the source query take?
- Was there waiting on a semaphore or single-flight?
- After source load succeeded, did cache PUT fail?
- Did the request return fresh, stale, or degraded?
- Did tenant authorization run on cache hits?

**A single request trace does not replace fleet-wide metrics.** Use smart sampling for errors and degraded requests within privacy and cost budgets.

## 29. Safe Semantic Conventions and Span Attributes

With OpenTelemetry, many clients/frameworks emit HTTP/DB spans automatically. Custom cache spans should use a small set of **stable** attributes:

```text
cache.system         = "redis"
cache.tier           = "l2"
cache.region         = "product_card"
cache.operation      = "get"
cache.outcome        = "error"
cache.error_family   = "timeout"
fallback.reason      = "cache_unavailable"
fallback.decision    = "admitted"
source.name          = "postgres_product_projection"
result.freshness     = "fresh"
```

This is an **illustrative custom schema**, not a claim that these exact names are official OTel semantic conventions. Official OTel fields for DB/HTTP evolve across versions; check your instrumentation release and avoid emitting two attributes with the same meaning.

### Do Not Put Into Spans

- Raw Redis keys containing tenant/user/PII.
- SQL literals with customer data.
- Full product/order JSON payloads.
- `Authorization` headers, JWTs, or cookies.
- Emails, phone numbers, account numbers, or card data.
- A `tenantId` tag with near-customer cardinality unless protected by policy.

Use an **opaque trace ID** for correlation; for specific incident forensics, access-controlled audit logs can store a safe resource fingerprint under a defined retention policy.

## 30. Correlating Metrics, Traces, and Logs

Each signal plays a distinct role:

| Tool | Best for answering |
| --- | --- |
| **Metrics** | "What % of Redis GETs errored over the last 5 minutes?" |
| **Traces** | "Which steps did this request take, and where did it wait?" |
| **Logs** | "What was the specific exception, operation, or trace?" |

A structured log:

```json
{
  "event": "cache_fallback_triggered",
  "traceId": "trace-opaque-789",
  "cacheRegion": "merchant_dashboard",
  "tier": "l2",
  "cacheOutcome": "error",
  "errorFamily": "timeout",
  "fallbackDecision": "admitted",
  "remainingDeadlineMs": 86,
  "sourceBudget": "normal"
}
```

At 100,000 errors/sec, never log a stack trace per request. Use **sampling/rate limiting** and metric counters so the observability pipeline itself does not overload.

### Correlation Workflow

When Prometheus shows `cache_error_rate` rising at 10:00, pick sampled exemplars/traces to inspect Redis and DB spans, then look up `traceId` in logs for the exception family. **Never automatically promote trace attributes into metric labels** if they contain PII or high cardinality.

## 31. PromQL: Redis GET Error Rate by Cache Region

Suppose the counter is:

```text
app_cache_lookup_total{
    tier="l2",
    region="product_card",
    outcome="hit|miss|error|invalid|stale"
}
```

Error rate:

```promql
sum by (region) (
  rate(app_cache_lookup_total{
    tier="l2",
    outcome="error"
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(app_cache_lookup_total{
      tier="l2"
    }[5m])
  ),
  1e-9
)
```

The result is a **fraction 0..1** assuming counters and outcomes are consistently instrumented; multiply by `100` for percentages.

Distinguish:

- `error`: the final logical lookup failed.
- Physical attempt timeouts that recovered on retry: tracked in `cache_retry_attempt_total` or `cache_command_error_total`.
- `invalid`: schema/decode failure, distinct from Redis network errors.

**Never exclude errors from the denominator of a cache availability SLI.**

## 32. PromQL: Error-Excluded Cache Hit Rate with Clear Labeling

Example L2 hit ratio **among successful lookups returning hit/miss**:

```promql
sum by (region) (
  rate(app_cache_lookup_total{
    tier="l2", outcome="hit"
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(app_cache_lookup_total{
      tier="l2", outcome=~"hit|miss"
    }[5m])
  ),
  1e-9
)
```

This is not "availability". Name the panel explicitly:

> Redis L2 hit rate **among successful hit/miss lookups**

If a cache region changes code to count `stale` as `hit`, comparing before and after on the same dashboard is invalid. Version your taxonomy and instrumentation.

### Guarding the Denominator with `clamp_min`

When a region has zero traffic, clamping a near-zero denominator yields 0 or an absent series—do not turn that into an error alert. Add a **minimum sample traffic** condition or display "insufficient data", especially when evaluating SLOs.

## 33. PromQL: Source Fallback Traffic Broken Down by Reason

Counter:

```text
app_fallback_total{
    region="product_card",
    reason="normal_miss|cache_unavailable|cache_stale|...",
    decision="admitted|coalesced|rejected_bulkhead|..."
}
```

Fallback request rate:

```promql
sum by (region, reason) (
  rate(app_fallback_total[5m])
)
```

Fallbacks due to Redis unavailability:

```promql
sum by (region) (
  rate(app_fallback_total{
    reason="cache_unavailable"
  }[5m])
)
```

**The unit of `rate` here is events/s**, not a percentage. To express it as a fraction of eligible API reads, divide by `rate(eligible_api_reads_total)` over the same scope and window.

### Avoid Double Counting

If a request passes `fallback_requested`, then `fallback_admitted`, then `source_loaded`, do not count all three as "3 fallback requests". Keep lifecycle/outcome fields separate and count each stage individually, or emit one decision outcome per unique logical request.

## 34. PromQL: Actual Source Queries Generated

Example counter from the **leader loader**:

```promql
sum by (source, region, reason) (
  rate(app_source_load_total{
    outcome=~"found|not_found|timeout|error"
  }[5m])
)
```

However, if a metric increments **only on loader completion**, during a 30-second hang many in-flight loads remain invisible. Add:

- `source_load_started_total`: increments when the leader begins.
- `source_attempt_started_total`: increments as each physical query/HTTP call starts.
- `source_inflight`: active gauge.
- `source_load_total{outcome}`: increments on completion.

To measure **actual DB QPS**, `source_attempt_started_total` (or a DB query metric) is closer to reality than `source_load_total` because a loader can retry multiple times. If each loader runs two SQL statements, define the metric accordingly.

## 35. PromQL: Share of Fallbacks Rejected Due to Overload

```promql
sum by (region) (
  rate(app_fallback_total{
    decision="rejected_bulkhead"
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(app_fallback_total[5m])
  ),
  1e-9
)
```

This is a **fraction of fallback decision events** under the defined taxonomy. If `app_fallback_total` increments across multiple stages for one request, the denominator is double-counted—ensure each logical fallback emits **one final decision** for this metric.

**Bulkhead rejection is not a failure of the protection mechanism**: it may be required to keep the DB from collapsing. However, if user-visible degraded/503 responses breach SLO, capacity or policy needs tuning.

## 36. Retry Amplification and Recovered Errors

Example:

```promql
sum by (cache_region) (
  rate(app_cache_attempt_started_total[5m])
)
/
clamp_min(
  sum by (cache_region) (
    rate(app_cache_logical_operation_started_total[5m])
  ),
  1e-9
)
```

A ratio > 1 indicates extra retry or redirection attempts. **It may not equal retry count + 1** if a logical operation sends subcommands or pipelines; standardize the instrumentation boundary.

Signals to read alongside it:

- Final logical `error rate`.
- Physical timeout rate.
- Attempt amplification.
- Average/p99 retry delay.
- Retry exhaustion rate.
- Circuit breaker OPEN duration.
- DB fallback candidate/actual QPS.

A high retry-recovery rate can signal that **the client is successfully masking transient faults** while infrastructure is degrading. Do not wait until exhausted retries spike to alert.

## 37. Alerting on Redis Errors: Thresholds and Window Lengths

Illustrative alert rule:

```yaml
groups:
  - name: caching
    rules:
      - alert: RedisCacheReadErrorsHigh
        expr: |
          (
            sum by (region) (
              rate(app_cache_lookup_total{tier="l2",outcome="error"}[5m])
            )
            /
            clamp_min(
              sum by (region) (
                rate(app_cache_lookup_total{tier="l2"}[5m])
              ),
              1e-9
            )
          ) > 0.02
          and on(region)
          sum by (region) (
            rate(app_cache_lookup_total{tier="l2"}[5m])
          ) > 10
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Redis L2 lookup error rate high for {{ $labels.region }}"
```

The **2% over 5 minutes** threshold with `> 10 lookups/s` is just an example. Real SLOs and alerts must reflect your baseline, error budget, traffic volume, and runbook.

### Do Not Alert Only on Redis Errors

Redis can return replies cleanly while p99 climbs, causing gateway timeouts. Also alert on:

- Cache tail latency.
- Fallback source QPS/inflight.
- DB connection pool wait.
- Source bulkhead rejections.
- API degraded/503 responses.
- Freshness SLOs.
- Invalidation backlog.

**A good alert expresses user impact or cascade risk**, not just that one Redis node returned an error.

## 38. Multi-Window SLO Burn Rate for the Read Path

Suppose an endpoint has a **99.9%** availability SLO over a period; the error budget is:

\[
B=1-0{,}999=0{,}001
\]

If user-visible errors average 1%, burn rate is:

\[
\text{Burn}=\frac{0{,}01}{0{,}001}=10
\]

The system consumes error budget 10× faster than the sustainable average pace.

### Define the Right SLI

If Redis fails yet source fallback succeeds within deadline without staleness, **do not automatically count the Redis error as a user-visible SLO failure**. Conversely, if source fallback returns stale data outside contract or p99 breaches the latency SLO, the request fails quality expectations despite returning HTTP 200.

Relevant SLIs:

- **User-visible availability**: requests meeting contract.
- **Latency**: share of requests within latency objective.
- **Freshness**: share of values within maximum staleness.
- **Cache backend health**: logical Redis error/timeout rate.
- **Source protection**: fallback load stays within budget.

Multi-window burn alerts (combining short and long windows) reduce paging on brief spikes while still catching sustained issues; **avoid copying fixed burn multipliers** across services without checking each SLO.

## 39. Using Freshness SLOs to Verify "The Cache Is Still Accurate"

A cached snapshot:

```json
{
  "sourceRevision": 1842,
  "asOf": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "value": {
    "paidCount": 1250
  }
}
```

On a cache hit at 03:00:45, the value is 15 seconds past its hard deadline. Redis GET can still return bytes (if physical TTL is longer), yet it **must not count as a usable hit** under contract.

Measure:

- `cache_physical_hit_total`: provider returned a value.
- `cache_usable_hit_total`: value satisfies scope/schema/freshness.
- `cache_stale_rejected_total`: exceeded hard deadline.
- `stale_served_total`: stale yet within permitted grace window.
- `served_data_age_seconds` histogram or sampled summary.
- `min_revision_unmet_total`.
- `commit_to_visible_lag_seconds` across the pipeline.

**Age via `now - asOf` and commit-to-visible lag are not always identical.** A projection can set `asOf=now` before catching up to an older event; measure watermarks and completeness when exactness matters.

## 40. Testing a Redis Outage Must Also Verify Correctness

A proper fail-open system can let a Redis GET timeout → PostgreSQL source read → return 200. Still check:

- Was the user authorized before the cache lookup?
- Did the source read use the proper tenant predicate?
- Could cached negative `NOT_FOUND` be confused with cache MISS?
- Could a source timeout get turned into `COUNT=0`?
- Did stale values stay within hard deadlines?
- Did `sourceRevision` satisfy the request's `minRevision`?
- Could a retried/slow old loader write back a lower revision after invalidation?
- Are Redis `SET`/`EVICT` errors instrumented and retried per policy?
- Are payment/stock decisions still verified against the authoritative source?

**Availability and correctness must be observed together.** Otherwise, fallback simply increases the number of HTTP 200s returning wrong content.

## 41. Observing Invalidation: `EVICT` Failure Differs from `GET` Timeout

A writer:

```text
T0 DB updates product rev43 -> COMMIT
T1 Publish invalidation event
T2 Redis DEL K times out
T3 Cache still holds rev42
T4 Reader GET K -> HIT rev42
```

At T4, `Redis GET` looks healthy; the real issue is **incomplete invalidation** or a stale-fill race.

Needed metrics:

- `cache_evict_total{outcome="error"}`.
- `cache_invalidation_pending`.
- `invalidation_retry_attempt_total`.
- `invalidation_dead_letter_total`.
- `invalidation_event_to_applied_seconds`.
- `cache_stale_write_rejected_total`.
- `cache_revision_gap`.
- `commit_to_visible_seconds`.

**Do not monitor only Redis GET timeouts.** A stale cache hit after a failed `EVICT` rarely shows up in infrastructure error dashboards.

## 42. Source Loader Errors and Cache Errors Must Be Separate Series

A Spring Cache call can execute:

```text
Redis GET succeeded MISS
PostgreSQL read failed TIMEOUT
```

In this case:

```text
cache_lookup_total{outcome="miss"} += 1
source_load_total{outcome="timeout"} += 1
cache_operation_error_total{operation="get"} += 0
```

Conversely:

```text
Redis GET TIMEOUT
PostgreSQL read succeeded FOUND
```

Produces:

```text
cache_lookup_total{outcome="error"} += 1
fallback_total{reason="cache_unavailable",decision="admitted"} += 1
source_load_total{outcome="found"} += 1
```

**If you look only at exceptions bubbling out of Caffeine `get(key, loader)` or Spring `Cache.get(key, Callable)`**, you can mislabel a DB timeout as a "cache load error". Separate spans and metrics at the cache backend boundary vs. source repository boundary.

## 43. Timeout Telemetry for Reactive and Asynchronous Code

In WebFlux / Project Reactor:

- `Mono.empty()` can be a valid source/cache miss.
- `Mono.error(...)` carries errors that need classification.
- `timeout(Duration)` can terminate the publisher while underlying I/O is not canceled immediately.
- `retryWhen` placed outside fallback can unintentionally retry both Redis and DB.
- `publishOn`/`subscribeOn` can drop tracing context if instrumentation is misconfigured.
- Shared `Mono.cache()` can leak data across request scopes if keyed/scoped improperly.

An instrumentation path should map cleanly:

```text
subscribe event -> logical operation started
onNext Hit/Miss -> final outcome
onError -> error classification
onCancel -> cancelled outcome, if separate
doFinally -> elapsed time / inflight decrement
```

If both `doOnError` and `doFinally` increment `error_total`, you **double-count**. One logical operation gets one final outcome, while physical retries are counted separately.

### Async Leader/Follower

When 500 futures await a shared loader, measure:

- Leader source load count.
- Follower count.
- Follower wait duration.
- Follower timeouts/cancellations.
- Loader retries.
- `sourceRevision` of the value when put.
- Whether most requests actually receive the shared result.

**A high coalescing ratio where 95% of followers time out is still a terrible experience.**

## 44. Fallback When Cache Is Skipped Intentionally While Source Is Healthy

Sometimes cache is bypassed because of:

- Forced refresh to read a post-write revision.
- Queries requiring strong exactness.
- Cache values disallowed by policy.
- A feature flag disabling cache during rollout.
- An incident bypass to prevent cross-tenant leaks.

These generate **intentional source loads**, not Redis errors. Folding them all into `cache_unavailable` blames Redis unfairly on dashboards.

A taxonomy for source loads:

```text
origin=cache_miss
origin=cache_unavailable
origin=manual_bypass
origin=forced_revision
origin=scheduled_refresh
origin=background_warmup
origin=reconciliation
```

**Each origin needs a clear denominator boundary.** A scheduled background refresh must not enter "HTTP fallback rate" just because it calls the same repository.

## 45. Cache Stampede: Measuring Leaders, Followers, and Actual Source Load

A hot key receives **3,000 requests/s**, and source loading takes **400 ms**:

\[
N_{\text{arrivals during one load}}
=3.000\times0{,}4=1.200
\]

Across 20 JVMs, per-JVM Caffeine single-flight ideally reduces one wave to around **20 source leaders** for that key (ignoring L2 network timing, scheduling, and key skew). That is an **estimate**, not a strict guarantee of one loader per JVM.

Metrics to evaluate:

| Metric | Meaning |
| --- | --- |
| `cache_coalesced_total` | Requests that joined an active leader |
| `cache_load_leader_started_total` | Leaders created |
| `cache_load_wait_seconds` | Follower wait latency |
| `source_attempt_started_total` | Actual source queries |
| `cache_load_failure_total` | Leader failures; check for retry storms |
| `source_bulkhead_rejected_total` | Blocked loads |
| `inflight_cache_loads` | Keys currently loading at a point in time |

If leader failures climb during an outage, followers retrying together can trigger an attempt storm. You may need failure cooldowns, circuit breakers, and retry jitter—but **never turn `SOURCE_UNAVAILABLE` into `NOT_FOUND`**.

## 46. Capacity Metrics and Evictions Explain Miss Storms

Redis command health can look fine while MISSes spike due to memory pressure:

```text
Redis used memory hits maxmemory
Evictions rise
L2 hit rate drops
DB load rises
API p99 rises
```

This is **not a Redis timeout** initially, yet it can trigger a cascade.

Track:

- Redis memory/fragmentation, eviction rate, and expiry rate.
- Working set / hot-key count (via privacy-safe aggregates).
- Caffeine `estimatedSize`/weighted size and eviction counters.
- Key cardinality per cache region.
- Payload size distribution.
- JVM heap/GC pauses.
- L1 hit ratio after rolling restarts.
- DB QPS correlated with miss/eviction spikes.

**Do not simply increase TTL** to fix misses if the cache is already full: longer TTLs can worsen churn and evict hot keys. Tune admission, size/weight limits, and key design.

## 47. Cardinality Control for Metrics and Tracing

A metric with labels:

```text
cache_region = 10 values
tier         = 2
outcome      = 5
operation    = 4
```

Potential series:

\[
10\times2\times5\times4=400
\]

Add `userId` with **1,000,000 values**:

\[
400\times1.000.000=400.000.000
\]

This is a **theoretical cardinality** before filtering to real active combinations, yet enough to show the danger. Prometheus and metrics backends cannot serve as a key-value database storing every request's identity.

### Allowed Labels

- Normalized region from a finite set.
- Tier `l1`/`l2`.
- Operation `get`/`put`/`evict`/`refresh`.
- Outcome enum.
- Allowlisted error family.
- Environment/service, source class.
- Route template (never raw URL).
- Cache provider, logical node role.

### Disallowed Labels

- Raw Redis keys.
- Order ID, user ID, or tenant ID without an explicit cardinality/PII budget.
- Search queries, session tokens, emails.
- Exception messages and SQL text.
- URL query strings containing arbitrary user input.

In traces and logs, still enforce **sampling, privacy, access control, and retention**.

## 48. Observability Security: Telemetry Can Leak Data Itself

Never log:

```json
{
  "cacheKey": "profile:tenant-A:an@example.test",
  "cacheValue": "{\"salary\":...}",
  "authorization": "Bearer eyJ..."
}
```

Instead:

```json
{
  "cacheRegion": "user_profile",
  "operation": "get",
  "outcome": "error",
  "errorFamily": "timeout",
  "traceId": "opaque-trace-id",
  "sampledKeyFingerprint": "opaque-nonreversible"
}
```

If generating a fingerprint, choose a scheme that prevents reversing guessable user IDs (e.g., HMAC with a properly managed secret if genuinely needed). Do not assume a plain hash of an email is safe anonymization.

**Track cross-tenant scope mismatches** via outcome metrics and controlled audits; never dump one tenant's data into another user's error logs.

## 49. Recommended Operations Dashboard: Six Connected Areas

A cache resiliency dashboard should include six sections:

1. **User experience:** HTTP QPS, 5xx/degraded, p95/p99, and freshness SLI.
2. **L1 local cache:** usable hit, miss, eviction, JVM heap/GC.
3. **L2 distributed cache:** Redis logical errors/timeouts, RTT, conditional hit/miss, failover.
4. **Fallback funnel:** requested → admitted/coalesced/rejected → source leader → attempts → outcome.
5. **Source protection:** DB query QPS, inflight, pool wait, timeouts, bulkhead rejections.
6. **Correctness pipeline:** invalidation lag, stale serves/rejections, revision gaps, reconciliation mismatches.

### Clear Funnel Labeling

```text
eligible API reads                40.000/s
  L1 hit                          36.800/s
  L1 miss                          3.200/s
    Redis L2 hit                   3.040/s
    Redis L2 miss                    160/s
    Redis L2 error                     0/s
      fallback requested            160/s
      source leaders                <=160/s
      physical source attempts      <=? measured
```

During a Redis outage:

```text
L1 miss                          3.200/s
Redis L2 error                    3.200/s
fallback requested                3.200/s
source admitted                   bounded
source coalesced                  measured
source rejected                   measured
physical source attempts          source capacity protected
```

**The funnel separates demand from actual load.** Each arrow does not strictly conserve counts when retries, parallel source reads, or multi-key requests occur; state measurement units clearly.

## 50. SLOs and Error Budgets for Cache Resiliency

Example contract:

```text
API read availability:
    >=99.9% meeting contract over rolling 28 days

API read latency:
    >=99% requests <250ms

Dashboard freshness:
    >=99.9% responses <=30s behind source watermark

Cache GET errors:
    operational indicator, does not replace user SLO

Source budget:
    <=500 physical aggregate loads/s sustained
    <=120 concurrent loads (per measured capacity)
```

Numbers are **illustrative**. If one source query averages 250 ms, Little's Law implies that at 500 queries/s roughly:

\[
L=500\times0{,}25=125
\]

queries are executing on average, **exceeding the 120 cap** under the steady-state model. That shows 500 QPS and 120 concurrency cannot coexist if 250 ms is the slot hold time. Adjust the budget, optimize the query, or separate queue wait from service duration.

**Set feasible SLOs using capacity measurements**, not random QPS/timeout guesses. Conflicting alert thresholds cause permanent noise.

## 51. Multi-Path Observability Test Matrix

| Case | Execution path | Expected metric/trace |
| --- | --- | --- |
| 1 | Valid L1 HIT | One L1 hit lookup, no L2/source |
| 2 | L1 MISS, L2 HIT | L1 miss, L2 hit, promote |
| 3 | L1 MISS, L2 MISS | L2 miss, fallback reason `normal_miss` |
| 4 | L2 TIMEOUT, source FOUND | L2 error + fallback `cache_unavailable` + source found |
| 5 | L2 timeout retry then hit | Physical error attempt and logical hit |
| 6 | L2 `CLUSTERDOWN` | Cluster error, breaker/degraded |
| 7 | Redis auth/ACL error | Not counted as miss, config alert |
| 8 | Redis payload invalid schema | Invalid/decode, not network timeout |
| 9 | Cache GET success, DB timeout | Cache miss + source timeout, no cache error |
| 10 | Source load succeeds, PUT fails | Separate PUT error, HTTP may be 200 |
| 11 | DB commits, EVICT fails | Evict error + invalidation backlog |
| 12 | Cached value rev42, request `minRevision=43` | Usable hit false, `invalid_revision` |
| 13 | Cached `COUNT=0` | HIT zero value, no fallback |
| 14 | Negative `NOT_FOUND` cache | Negative HIT per domain |
| 15 | Cache MISS, SQL returns no row | Source `NOT_FOUND` |
| 16 | Cache/backend error and DB error | Separate cache/source errors + user 5xx |
| 17 | 1,000 requests same key | 1,000 fallback requests, far fewer leaders |
| 18 | 1,000 distinct keys | Leaders can be high; bulkhead engages |
| 19 | Single-flight leader timeout | Follower waits/errors measured separately |
| 20 | Per-source retry 2 attempts | 1 logical load, 2 physical attempts |
| 21 | Canceled retry | Cancellation/timeout not double-counted |
| 22 | Circuit breaker OPEN | Cache attempts drop, fallback/degraded clear |
| 23 | Source bulkhead exhausted | Rejections rise, inflight stays within budget |
| 24 | Redis eviction surge | Misses rise, evictions rise, no fake command timeouts |
| 25 | Caffeine local expiry | L1 MISS, no Redis backend error |
| 26 | Redis failover/reshard | `MOVED`/`ASK`/timeouts per client semantics |
| 27 | Auth denied before cache | No private cache lookup, denial metric |
| 28 | Cross-tenant envelope mismatch | `invalid_scope`, data not returned |
| 29 | Stale allowed within deadline | API stale served, accurate data age |
| 30 | Stale beyond deadline | Rejected, not counted as usable hit |
| 31 | CDC invalidation lag | Commit-to-visible SLO monitored |
| 32 | Redis timeout suppressed by `CacheErrorHandler` | Error metric still emitted |
| 33 | Spring proxy self-invocation | Detected cache interceptor bypass |
| 34 | Reactor `Mono.empty()` from source | Not turned into Redis timeout |
| 35 | Async caller cancels while loader still runs | Source inflight still measured accurately |
| 36 | Thousands of bad-key requests | Metric labels bounded, logs sampled |
| 37 | Cache region with zero traffic | Alerts avoid division by zero |
| 38 | Slow DB while Redis hit rate looks good | DB p99/capacity still visible |
| 39 | Cache failure returns HTTP 200 via fallback | Cache error visible even without 5xx spike |
| 40 | Prolonged cache outage | Recovery, breaker, DB budget, and freshness traced |

A test checking only the response value **is not enough**; observability tests must assert **counters, labels, and trace statuses** under controlled paths.

## 52. Testing Spring/Micrometer with an In-Memory Registry

Test skeleton:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CacheTelemetryTest {
    @Test
    void cacheErrorNotCountedAsMiss() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        CacheTelemetry t = new CacheTelemetry(registry);

        t.lookup("l2", "product_card",
            "error", java.time.Duration.ofMillis(25));

        double errors = registry.get("app.cache.lookup")
            .tags("tier", "l2", "region", "product_card",
                  "outcome", "error")
            .counter().count();

        assertEquals(1.0, errors);

        // If the code tracks MISS metrics in the same test, assert it did not increment.
        // Depending on the registry, an uncreated meter may be absent altogether.
    }
}
```

Additional tests to write:

- Separate metrics for PUT/EVICT failures.
- Source loader found/error counts.
- Fallback reason and decision.
- Max tag values / canonical region enforcement.
- Histogram buckets in the right unit.
- Logical attempts vs. retries.
- Counter increments do not double-count across `finally` and `onError`.

**A `SimpleMeterRegistry` test verifies only instrumentation code**, not Redis/Actuator/Prometheus exporter integration.

## 53. Staged Fault Injection Scenarios

### Scenario A — Redis GET Nil

```text
Given Redis healthy, key absent.
When API reads key.
Then L2 outcome = MISS.
And fallback reason = normal_miss.
And cache error count unchanged.
```

### Scenario B — Redis Timeout Then Source OK

```text
Given Redis command timeout.
When API read arrives.
Then L2 outcome = ERROR timeout.
And fallback reason = cache_unavailable.
And source load attempt occurs only if admitted.
And API may return 200 if source meets contract.
```

### Scenario C — Cache PUT Fails After Successful Source Read

```text
Given source returns ProductCard rev42.
And Redis SET times out.
Then cache_put_error increments.
And source success remains visible.
And API behavior follows best-effort cache policy.
```

### Scenario D — EVICT Fails After Commit

```text
Given source commits product rev43.
And Redis eviction fails.
Then invalidation_pending/attempt/error signals change.
And stale rev42 must not violate request minRevision/hard freshness.
```

### Scenario E — Source Limiter Caps Outage Load

```text
Given Redis unavailable and 3.200 candidates/s.
And source budget <3.200/s.
Then source admitted/physical attempts respect budget.
And rejected/degraded decisions are observable.
And DB pool wait does not grow without limit.
```

Run these experiments only in authorized environments; never intentionally break production. For Redis Cluster failover, test client timeouts, retry amplification, and recovery—mocked exceptions alone cannot reproduce topology and connection behavior.

## 54. Quantitative Exercise: Traffic Spike and Redis Outage

Problem:

```text
API QPS                  = 40.000/s
L1 usable hit            = 92%
Redis L2 conditional hit = 95%
Source safe QPS          = 500/s
Source query duration    = 250ms
20 JVMs
Local source semaphore   = 8 permits/JVM
Redis outage duration    = 60s
```

### Normal State

\[
Q_{L2}=40.000\times0{,}08=3.200/s
\]

\[
Q_{\text{source}}=3.200\times0{,}05=160/s
\]

### During Redis Outage

\[
Q_{\text{fallback candidate}}=3.200/s
\]

Without coalescing or a limiter, a source budgeted for 500/s faces demand at **6.4×** its safe limit.

### Concurrency Cap from Local Semaphores

\[
C_{\text{cluster,max}}=20\times8=160
\]

If each query holds a slot for 250 ms, Little's Law gives throughput around:

\[
Q_{\text{approx}}=160/0{,}25=640/s
\]

That **still exceeds the 500/s safe QPS** if semaphores are the only guard. Add a rate budget/source limiter or lower local permits based on replica count and peak service time.

### If Single-Flight Coalesces 80% of Requests

Suppose **out of the 3,200 fallback candidates/s**, 80% coalesce into followers that do not open their own source attempt, excluding retries:

\[
Q_{\text{source leaders}}\approx3.200\times0{,}20=640/s
\]

640/s still exceeds the 500/s budget. Thus **high coalescing alone may not be enough**—add bulkheads, rate limits, precomputation, stale policy, or degraded responses.

### Over 60 Seconds

With steady 3,200 candidates/s:

\[
N_{\text{fallback requested}}=3.200\times60=192.000
\]

Actual source work must be read from `source_attempt_started_total`, not inferred from 192,000. If the limiter averages 500 attempts/s:

\[
N_{\text{source attempts}}\le500\times60=30.000
\]

assuming no bursts over the cap and 500 is the **physical attempts/s budget**, including retries. The remaining requests must coalesce, receive valid stale copies, wait within a finite budget, or get rejected/degraded—never secretly creating extra DB traffic.

## 55. Exercise: Designing a Dashboard to Catch Redis Timeouts Before DB Outage

A team has:

```text
L1 Cache: Caffeine, 20 JVMs
L2 Cache: Redis Cluster
Spring CacheErrorHandler suppresses GET exceptions
PostgreSQL source loads: 160/s normal
Redis operation timeout: 30ms
API latency objective: p99 <250ms
Fallback bulkhead: present but uninstrumented
Observability: currently only cache hit rate and HTTP 5xx
```

### Questions

1. Why is cache hit rate insufficient to detect a Redis outage?
2. Which outcome (HIT/MISS/ERROR) should Redis GET nil record?
3. Where should suppressed Cache GET timeouts be instrumented?
4. Why does source load count differ from fallback requested count?
5. How should coalesced followers and waiters be measured?
6. If Redis GET retries once and then hits, how are the logical error and physical timeout recorded?
7. Should a cache PUT error after a successful DB read necessarily return HTTP 500?
8. What consistency signals are needed for an EVICT failure after DB commit?
9. Why does rising `redis_evicted_keys` not mean Redis GET commands are erroring?
10. How do you distinguish a connection pool timeout from slow Redis command processing?
11. Why do you need a p99 histogram in addition to mean latency?
12. Which labels must be excluded from Prometheus due to cardinality/PII?
13. Write a PromQL query for the error rate across Redis L2 logical lookups.
14. Write a PromQL query for fallback requested/s broken down by `reason`.
15. What metrics reveal actual DB QPS and retries?
16. If a request returns HTTP 200 after Redis fails, can it be called "zero cache errors"?
17. When the DB bulkhead rejects requests, how do you evaluate user-visible SLO vs. source protection?
18. Should `source_load_duration` include queue wait or split into two timers?
19. Does a `HIT_STALE` count toward usable hits?
20. What fault injection test proves Redis timeouts are not counted as cache misses?
21. During a Redis Cluster failover, which per-shard metrics are useful?
22. During cache warmup after recovery, how do you prevent a retry/warmup storm?
23. Should a 2% error rate over 5m at 1 lookup/s alert the same as 2% at 10,000/s?
24. How do `asOf` and watermarks differ when measuring freshness SLOs?
25. Design six primary panels and two alerts with runbooks.

### Answer Guidelines

- You need **logical L2 GET outcomes**, `cache operation errors`, and physical retry attempts—not hit rate alone.
- Fallback funnel tracks `requested/admitted/coalesced/rejected/started/completed`.
- Actual origin QPS is measured at the driver/source attempt boundary alongside inflight and pool wait.
- HTTP p99, 5xx, stale served/rejected, and freshness SLIs remain the user-facing signals.
- Caffeine provides provider stats but knows nothing about L2 health or correctness.
- Redis server `keyspace_hits` is an infrastructure metric, not a replacement for the application's L2 conditional hit rate.
- Prometheus labels must be bounded enums, never raw tenant/user/cache keys.
- Alerts need threshold + traffic volume gates and multi-window SLO burn.
- Tests must cover Redis nil, Redis timeout, decode error, DB timeout, PUT/EVICT failures, and concurrent fallback.
- Runbooks prioritize protecting the source, separating backend errors from misses/evictions, and checking freshness after recovery.

## 56. Runbook When Fallback Traffic Spikes Suddenly

1. **Read fallback reason**: `normal_miss`, `cache_unavailable`, `cache_decode_error`, `cache_stale`, or `manual_bypass`?
2. **Confirm cache health**: Redis GET logical errors, physical retries, per-node latency, connection pool wait.
3. **If errors are suppressed**, inspect `CacheErrorHandler` and traces so they aren't mistaken for MISS.
4. **If MISSes rose**, check L1 restarts, TTLs, key namespaces, Redis evictions/expirations, and working set.
5. **Measure the source funnel**: candidates → admitted/coalesced/rejected → physical DB calls.
6. **Protect the source immediately**: circuit breaker, source bulkhead, queue shedding, retry budgets; never allow unbounded fallback.
7. **Check latency and user impact**: API p95/p99, 5xx, stale served/degraded.
8. **Check freshness/consistency**: hard deadlines, `minRevision`, invalidation backlog, stale fills.
9. **If decode errors**, inspect rolling deployments, schemas, and serializers rather than retrying indefinitely.
10. **If Redis Cluster errors**, inspect topology, failovers, shard hotness, and client retries.
11. **Controlled recovery**: half-open probes, selective hot-key warming—never refill the whole corpus at once.
12. **Post-recovery reconciliation**: confirm source QPS returns to baseline, revisions/freshness match, and invalidation backlogs drain.
13. **Document postmortem**: missing metrics, alert delay, peak retry amplification, and tests to add.

**Do not treat every spike by extending TTLs or scaling Redis.** The bug may live in a codec, source query, key cardinality, connection pool, or missed invalidation; classify first before touching production.

## 57. Runbook When Redis Looks Healthy Yet API p99 Is Bad

This can happen:

```text
Redis GET success rate = 99.99%
Redis p99 = 3ms
API p99 = 900ms
PostgreSQL p99 = 800ms
```

This shows **Redis GET is not the only bottleneck**. Possibilities:

- High L1/L2 miss rate due to key cardinality or invalidation.
- Source loader fan-out and DB pool wait.
- Caffeine GC/heap pressure.
- Single-flight followers waiting too long on a loader.
- Heavy serialization or huge value sizes.
- Slow authorization or another backend dependency.
- App thread pool/executor saturation.
- Source-layer retries invisible in Redis metrics.

Steps:

1. Trace slow requests by route and cache region.
2. Compare L1 miss, conditional L2 miss, and actual source calls.
3. Separate source queue wait from query service time.
4. Inspect GC, pools, and executors.
5. Check whether refreshes/revalidation, `minRevision`, or hard deadlines invalidate hits.
6. Measure distinct keys, working set, and evictions.
7. Remediate accordingly: indexing/materialization, admission, query shaping, preloading, limiters.
8. Verify correctness after any TTL or fallback change.

**A healthy Redis does not guarantee a healthy API; a fast cache hit does not guarantee fresh data.**

## 58. Runbook When Cache Errors Are Masked by Successful Responses

When HTTP 5xx stays near zero while DB queries jump suddenly:

1. Check Redis GET logical error rate and physical timeouts.
2. Check `CacheErrorHandler` suppression behavior.
3. Compare fallback reason distribution before and after the load jump.
4. Look for traces showing Redis timeout → DB found → HTTP 200.
5. Check source QPS, concurrency, and headroom to prevent cascades.
6. Temporarily cap retries and open breakers per policy if Redis is failing.
7. If fallback exceeds budget, degrade less critical endpoints.
8. Ensure alerts fire on error rate + fallback load rather than relying solely on HTTP 5xx.
9. When Redis recovers, watch for warmup storms, stampedes, and stale fills.
10. Audit error handling: **never write `catch (Exception) -> return null`** in a cache adapter.

**User-visible success does not erase underlying infrastructure failures.** Track recovery through logical and physical cache operations, not just HTTP status codes.

## 59. Instrumentation and Acceptance Checklist

- [ ] Clear taxonomy for HIT/MISS/STALE/INVALID/ERROR.
- [ ] Redis GET nil is not counted as a timeout.
- [ ] Redis timeouts are not turned into MISS by catch/suppress.
- [ ] Cached `COUNT=0` and negative `NOT_FOUND` are treated as valid domain results.
- [ ] L1 and L2 have separate metrics with proper conditional denominators.
- [ ] Physical cache attempts and logical lookups are counted separately.
- [ ] Retry recovery and retry exhaustion have metrics.
- [ ] PUT/EVICT/CLEAR/REFRESH errors are not folded into GET.
- [ ] Fallback reasons are classified by root origin.
- [ ] Counters exist for fallback requested/admitted/coalesced/rejected.
- [ ] Source leader loads, actual physical attempts, and inflight are measured.
- [ ] Source bulkhead and single-flight follower wait times have histograms.
- [ ] HTTP/API latency p95/p99 and 5xx/degraded are tracked.
- [ ] Freshness `asOf`/watermark/hard deadlines are verified.
- [ ] Source version/authorization/scope mismatches never count as usable hits.
- [ ] Caffeine `recordStats` and Micrometer bindings match real configs.
- [ ] Redis client and server metrics are not conflated as the same hit ratio.
- [ ] Spring `CacheErrorHandler` suppressing errors still instruments them.
- [ ] Redis Cluster per-node/shard latency, routing, and failovers are monitored.
- [ ] Connection, pool acquire, command, and source timeouts are separated.
- [ ] Exponential retries/jitter/deadlines and amplification are measured.
- [ ] Circuit breaker OPEN/HALF_OPEN and bulkhead rejections have metrics.
- [ ] Invalidation backlog, CDC lag, and commit-to-visible lag are tracked.
- [ ] Cache cold starts, evictions, and key cardinality have signals.
- [ ] No raw cache keys, tenant/user IDs, query text, or PII in labels.
- [ ] Logs/traces redact payloads/headers/tokens with appropriate sampling.
- [ ] PromQL dashboards use consistent denominators/units and traffic gates.
- [ ] Alerts do not rely solely on HTTP 5xx or Redis server INFO.
- [ ] SLOs cover availability, latency, freshness, and source protection.
- [ ] Tests cover nil/timeout/decode/PUT/EVICT/source error/failover.
- [ ] Tests verify 1,000 followers on one key do not double-count source loads.
- [ ] Tests verify Redis outage stays within PostgreSQL budget.
- [ ] Tests verify tenant rights and revisions on both cache hits and fallbacks.
- [ ] Controlled warmup/recovery runbook and postmortem template exist.
- [ ] Real Prometheus series names verified for the active exporter/version.
- [ ] Owners assigned for metric contracts and triage.

## 60. Decision Matrix When Observing the Fallback Path

Summary table:

| Observed state | Proper interpretation | Priority action |
| --- | --- | --- |
| MISS up, errors ~0, evictions up | Keys evicted early / working set exceeds RAM | Sizing / admission / key cardinality |
| MISS up after rollout, errors 0 | New namespace/key version or cold L1 | Warmup, rollout pacing, and source limiter |
| Redis timeouts up, fallback up | Cache backend degrading | Breaker, bounded fallback, inspect Redis |
| Redis errors high while HTTP 200 stays high | Fallback is masking backend failure | Check DB headroom and suppressed errors |
| Fallback requested high, source attempts low | Single-flight or limiter is working | Check follower p99 and rejections |
| Source attempts > fallback leaders | Source retries or multiple queries per load | Check retry amplification and SQL cost |
| GET healthy, EVICT errors up | Freshness/invalidation risk | Durable retry / version guard |
| HIT high, stale rejected high | TTL/hard deadline or projection lag | Freshness pipeline, refresh/version |
| Redis p99 low, API p99 high | Bottleneck outside Redis GET | Traces, source/GC/queues |
| Cache errors low yet cross-scope mismatches exist | Security / cache-key / serializer bug | Incident response and stop data leak |
| Post-recovery Redis hits up while source stays high | Cache warming / stampede / other traffic | Inspect funnel and physical source queries |

**Never act solely on one red chart on a dashboard.** Identify the root cause, impacted tier, source budget, correctness invariants, and user impact.

## Conclusion

To **track errors, timeouts, and fallback requests**, observe the full path **Caffeine L1 → Redis L2 → source loader → PostgreSQL → response** with explicit outcomes and exact measurement boundaries. **A cache miss is a valid lookup outcome, a Redis timeout is a backend error, and requesting fallback does not automatically mean a DB query executed.** Therefore, hit rate is only one lens; combine it with **cache error/timeout rates, retry amplification, fallback admitted/coalesced/rejected counts, physical source QPS, queue wait, circuit breakers, bulkheads, user p99, and freshness**.

In the **DATA_CACHING** module, solid telemetry guides choices around TTLs, cache keys, eviction, invalidation, stampede defense, and Caffeine/Redis/Spring Cache architecture without sacrificing **correctness, freshness, or capacity**. Use Micrometer, Prometheus, and OpenTelemetry to tie together metrics, traces, and logs—paying close attention to denominators, units, histograms, cardinality, and privacy. Verify everything via fault injection covering **Redis GET nil, timeouts, decode failures, source timeouts, cache PUT/EVICT failures, full Redis outages, and recovery**. A truly resilient system doesn't just keep returning responses when the cache breaks: **it knows where failures happened, how much traffic hit fallback, whether the source stayed protected, and whether users received accurate data within committed bounds.**
