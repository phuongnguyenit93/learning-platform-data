# Measuring Read, Write, Load, and Refresh Latency

## 1. Why Must a Cache Be Measured Stage by Stage?

In **DATA_CACHING**, the goal is to reduce **latency and data-source load** while keeping **correctness, freshness, and capacity** under control. Techniques such as cache keys, TTL, eviction, invalidation, stampede protection, Caffeine, Redis, and Spring Cache can only be evaluated realistically when you know **how long each operation takes** and its impact on the whole request.

~~~text
GET /api/products/42
  -> auth/router
  -> cache read
       HIT  -> deserialize -> response
       MISS -> source load -> cache write -> response
  -> HTTP serialize/network
~~~

An endpoint taking 190 ms does not mean Redis GET took 190 ms; most of that time may sit in the database, pool, queue, or serialization. Conversely, a 1 ms Redis GET does not prove the HTTP response is fast if the application still loads lots of data.

You need to answer:

- Do HITs genuinely reduce latency and DB QPS?
- Are MISSes/loads slow or redundantly hitting the source?
- Does writing to cache block, time out, or fail requests?
- Do refreshes finish before staleness exceeds the SLA?
- Are Redis failures counted accurately as ERROR rather than misclassified as MISS?
- Are p95/p99, memory, evictions, and stale reads meeting targets?

> **Rule:** Every latency metric must specify its **measurement boundary, unit, outcome, layer, and workload**. Never add percentiles arbitrarily or call every cache duration "GET latency".

## 2. Read, Write, Load, and Refresh Are Four Distinct Operations

| Operation | Starts | Ends | Question answered |
| --- | --- | --- | --- |
| **Read/lookup** | Before `Cache.get` or Redis `GET` | When entry, MISS, or exception arrives | Is cache lookup fast? |
| **Write/put** | Before `Cache.put` or `SET` | When the operation completes per client API | How long does storing an entry take? |
| **Load** | When loading from DB/API/index starts | When the value is ready or fails | What is the cost of a MISS? |
| **Refresh** | When refresh starts/is scheduled | When the new version is published or fails | How quickly does fresh data converge? |

Distinguish **cache lookup latency** (cache check only) from **cache-backed request latency** (lookup, load, put, mapping, returning to caller). Do not mix the two under one name.

**Business writes** such as updating a product in the DB differ from **cache writes** like Redis `SET`. Invalidation `DEL`/`evict` should also be measured separately to understand how quickly the cache converges after source updates.

## 3. Span Diagram of a Cache MISS

~~~mermaid
sequenceDiagram
    participant U as HTTP client
    participant A as Spring Boot
    participant C as Caffeine L1
    participant R as Redis L2
    participant D as Database
    U->>A: GET /products/42
    A->>C: get
    C-->>A: MISS
    A->>R: GET
    R-->>A: MISS
    A->>D: SELECT product
    D-->>A: Row/version
    A->>R: SET value TTL
    R-->>A: ACK
    A->>C: put
    C-->>A: Completed
    A-->>U: HTTP 200
~~~

A trace may contain:

~~~text
http.server.request
  cache.lookup {layer=l1,outcome=miss}
  cache.lookup {layer=l2,outcome=miss}
  source.load {source=db,outcome=success}
  cache.write {layer=l2,outcome=success}
  cache.write {layer=l1,outcome=success}
  http.response.serialize
~~~

These are **logical boundaries**, not a guarantee that every child span runs strictly sequentially or that their sum equals the HTTP span. Operations can run in parallel, on different executors, or spend queue time outside any span.

On a Caffeine HIT, Redis and DB are not called on this read path. If Redis times out and falls back to DB, the outcome must be **error**, not MISS.

## 4. How Application, Client, and Server Measurements Differ

| Location | What it sees | What it misses |
| --- | --- | --- |
| HTTP timer | Entire service-side request | Which step was slow |
| Application cache wrapper | `Cache.get/put` duration per API | Time spent outside the wrapper |
| Redis driver | Command timing per driver | HTTP mapping and DB loads |
| Redis server `SLOWLOG`/latency | Slow server-side commands | Client pool, queue, network RTT |
| Caffeine `Cache.stats()` | Hit/miss/load/eviction per provider | HTTP p99 and all write durations |
| Repository timer | Cost of loading from DB/index | Redis GET/SET |
| Refresh lifecycle | Refresh duration at chosen boundary | Lag from DB commit to client |
| Distributed tracing | Span relationships for sampled requests | Full distribution if sampled |

**Both layers complement each other:** end-to-end timers reflect user experience, while sub-spans isolate bottlenecks. A 1 ms Redis server execution can still yield high client-side latency due to connection borrowing, client command queues, TLS/network, or deserialization.

## 5. Design Metric Names and Labels Upfront

Logical Micrometer names might be:

~~~text
app.cache.read.duration
app.cache.write.duration
app.cache.load.duration
app.cache.refresh.duration
app.cache.request.duration
app.cache.invalidate.duration
app.cache.refresh.inflight
app.cache.stale_serve.total
~~~

Exported Prometheus names may be normalized and produce `_bucket`, `_count`, and `_sum` depending on backend configuration. Do not assume every name above appears verbatim.

| Label | Bounded values | Meaning |
| --- | --- | --- |
| `cache` | `productById`, `catalogSearch` | Cache family |
| `layer` | `l1`, `l2` | Caffeine/Redis |
| `operation` | `get`, `put`, `load`, `refresh` | Operation type |
| `outcome` | `hit`, `miss`, `success`, `error`, `timeout` | Result |
| `source` | `db`, `search-index` | Loader backend |
| `mode` | `sync`, `async` | Refresh mechanism |
| `region` | Deployment region group | Topology |
| `policy` | `v3`, `v4` | Cache/version policy |

**Never put raw cache keys, emails, user/tenant IDs, access tokens, search keywords, trace IDs, or individual digests into labels.** They create high cardinality, high metrics cost, and data exposure risks. Normalize error classes into a small set like `timeout`, `connection`, `serialization`, `source`, `unknown`, rather than arbitrary exception messages.

## 6. Distinguish HIT, MISS, ERROR, and NOT_FOUND

~~~text
HIT       -> Entry exists and is valid under policy.
MISS      -> No usable entry at that cache layer.
ERROR     -> Timeout, connection error, decode/serializer failure.
NOT_FOUND -> Authoritative source confirmed entity does not exist.
~~~

A Redis timeout **is not a MISS**, and a database timeout **is not `NOT_FOUND`**. Folding errors into MISS masks Redis outages, drives up origin load while dashboards think the cache is cold, and risks writing bad negative caches.

Example logical counters:

~~~text
cache_read_total{cache="productById",layer="l2",outcome="hit"}
cache_read_total{cache="productById",layer="l2",outcome="miss"}
cache_read_total{cache="productById",layer="l2",outcome="error"}
source_load_total{source="db",outcome="not_found"}
~~~

`@Cacheable` typically skips the business method body on HIT. Therefore, a metric placed **only inside the method body** measures MISS loads, **not full HIT lookup latency**. Instrument the cache abstraction, proxy/interceptor, or facade at the proper boundary.

## 7. Hit Rate and Error Rate Formulas Must State Clear Denominators

Suppose 10,000 cache reads:

| Outcome | Count | Hypothetical `Cache.get` p95 |
| --- | ---: | ---: |
| HIT | 8.200 | 3 ms |
| MISS | 1.700 | 4 ms |
| ERROR | 100 | 80 ms |

These numbers are illustrative. Hit rate over lookups that returned HIT/MISS:

\[
h=\frac{8200}{8200+1700}\approx82.83\%.
\]

Error rate over all attempts:

\[
e=\frac{100}{10000}=1\%.
\]

If you want "share of all attempts receiving a HIT", that is `8200/10000=82%`. Both definitions can be useful, provided you **state the denominator**. Never turn ERROR into MISS and report a hit-rate dip while ignoring availability.

**HIT p95 = 3 ms and MISS p95 = 4 ms do not mean end-to-end MISS takes 4 ms**: after a MISS come a 150 ms DB load and a 10 ms PUT. Track `app.cache.request.duration` or HTTP latency separately.

## 8. Cache Writes: Enqueue Latency Differs from Completion Latency

`cache.write.duration` can include key/value serialization, connection borrowing, sending Redis `SET`, waiting for the reply, and decoding. For Caffeine `put`, it is mostly a local JVM update.

If writes are async or fire-and-forget, **method return** may only mean the command was enqueued, not acknowledged by the server. In that case, measure both:

~~~text
cache.write.enqueue.duration
cache.write.completion.duration
cache.write.inflight
~~~

Slice by backend/operation/payload-size bucket; do not compare Redis write p99 and Caffeine write p99 as the same operation. A client timeout **does not prove Redis did not execute `SET`**; record `timeout/unknown` rather than assuming rollback.

For `DEL`/`evict` and fan-out invalidation, measure `cache.invalidate.duration` alongside **invalidation propagation lag**: the time from source commit until read paths stop returning the old version. A 2 ms `DEL` does not mean all Caffeine JVMs or CDNs are clean.

## 9. Loading Data: Separate DB Wait, Query, Mapping, and Cache Fill

Example MISS breakdown:

~~~text
Redis GET:                  3 ms (MISS)
DB pool acquire:           8 ms
DB SQL query:             86 ms
Entity -> DTO mapping:     5 ms
Redis SET + serialization:12 ms
Response mapping:          4 ms
~~~

If **source load** is defined as DB connection borrow, query, and transform, it takes `8+86+5=99 ms`. **Cache write** is 12 ms, **lookup** is 3 ms, and **end-to-end** includes the remaining time.

| Metric | Scope to publish | Purpose |
| --- | --- | --- |
| `source.load.duration` | Connection wait + query + mapping | Cost of the loader |
| `source.query.duration` | Actual query at DB/index | Isolate DB bottleneck |
| `cache.write.duration` | Serialization + cache put | Cost of cache fill |
| `cache.read.duration` | Pure lookup | Cost of HIT/MISS |
| `app.cached_query.duration` | Lookup + source + fill + mapping | Total caller experience |

When using `Cache.get(key, Callable)` or `LoadingCache.get`, calling `get` **may run the loader**, so it is no longer a pure lookup. Measure the loader separately or name the timer `cache.get_or_load.duration` so dashboards are not misled.

## 10. One Running Loader Can Make Many Callers Wait

Within one JVM, Caffeine `cache.get(key, loader)` or Spring `@Cacheable(sync=true)` (where supported by the provider) can coalesce concurrent callers on the same key. Suppose 10 callers MISS together:

~~~text
One DB loader runs for 120 ms.
Nine other callers wait for the result.
Source load count may = 1.
Caller wait count may = 10.
~~~

Track **loader execution duration**, **caller wait duration**, **in-flight loads**, **coalesced wait count**, source queries, and load errors. Measuring only the loader hides 10 slow HTTP requests; measuring only HTTP makes it look like the DB ran 10 queries.

Local single-flight does not span multiple JVMs; a shared Redis cache also does not automatically prevent all concurrent MISSes across replicas. Measure **source load amplification** before adding distributed locks.

## 11. Refresh Has Multiple Milestones, Not a Single Duration

Distinguish:

1. **Eligible:** the entry becomes eligible for refresh per policy.
2. **Scheduled/triggered:** refresh is requested and queued.
3. **Started:** the loader begins reading the source.
4. **Completed/published:** the new version is written/published in cache, or fails.

~~~text
T0 entry v7 loaded
T1 eligible for refresh
T2 request touches entry, schedules refresh
T3 worker starts running loader
T4 source returns v8
T5 cache publishes v8
~~~

Then:

\[
T_{\mathrm{queue}}=T3-T2,\qquad
T_{\mathrm{load}}=T4-T3,\qquad
T_{\mathrm{publish}}=T5-T2.
\]

To measure **business latency since DB commit of v8**:

\[
T_{\mathrm{freshness.lag}}
=T_{\mathrm{firstServeV8}}-T_{\mathrm{sourceCommitV8}}.
\]

This differs from `refresh.duration`; measure source/index lag, invalidation delivery, and multi-tier propagation. Metrics like `refresh.started/completed/failed/inflight` and `refresh.last_success_age` distinguish "no refreshes happening" from "refreshes are slow".

## 12. Caffeine `refreshAfterWrite` Does Not Run in the Background Every TTL

~~~java
LoadingCache<String, ProductSnapshot> cache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .recordStats()
                .refreshAfterWrite(Duration.ofSeconds(30))
                .build(key -> productRepository.load(key));
~~~

In Caffeine, `refreshAfterWrite` makes an entry **eligible for refresh after an interval**, and refresh is triggered when the entry **is accessed**. An infrequently accessed key will not necessarily refresh right at the 30-second mark.

During asynchronous refresh, callers may still receive the old value per cache semantics; if refresh fails, the cache may retain the old value. Therefore, measure **refresh results, the age of values actually served, and source versions**, not just `refreshCount`.

`expireAfterWrite` differs from `refreshAfterWrite`: an expired entry is typically unusable in normal lookups; do not assume `getIfPresent` retrieves a stale value after expiration. For TTL-only caches without explicit refresh, a loader running on a MISS **should not be labeled as a refresh** when the contract separates the two operations.

**`Cache.stats().averageLoadPenalty()` is not an end-to-end refresh SLO**: it only reflects load timings recorded by Caffeine, excluding DB commit → index update → CDN propagation.

## 13. Micrometer: Measuring `Cache.get` at the Right Boundary

A wrapper around Spring's `Cache` measures the **cache lookup API** even when `@Cacheable` skips the business method on HITs.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.cache.Cache;

public final class TimedCacheReader {
    private final MeterRegistry registry;

    public TimedCacheReader(MeterRegistry registry) {
        this.registry = registry;
    }

    public Cache.ValueWrapper get(Cache cache, Object key) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        try {
            Cache.ValueWrapper wrapper = cache.get(key);
            outcome = wrapper == null ? "miss" : "hit";
            return wrapper;
        } finally {
            Timer timer = Timer.builder("app.cache.read.duration")
                    .description("Elapsed time of cache lookup API")
                    .tag("cache", "productById")
                    .tag("layer", "l2")
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry);
            sample.stop(timer);
        }
    }
}
~~~

This illustration **hardcodes `cache=productById`, `layer=l2`**. In production, register the wrapper/adapter per cache name/backend using a finite label allowlist. Never take arbitrary cache names from requests as metric labels.

**Important note on null:** in Spring Cache, `cache.get(key)` returns a `ValueWrapper`; a **non-null wrapper** can wrap a `null` value validly cached per policy. Do not check `wrapper.get()==null` to declare a MISS. Depending on the provider, null caching may be disabled.

`finally` ensures elapsed time is recorded even on exception; `outcome=error` remains intact if `cache.get` throws. To separate timeout/connection/serializer errors, **map exceptions to a bounded set of labels**, never raw exception messages or raw keys.

**Limitation of this example:** only calls going through the wrapper are measured; if `@Cacheable` uses a different `CacheManager`/`Cache`, these metrics **will not appear**. To instrument all lookups via Spring Cache, wrap/register the cache adapter or use verified framework integration—never add a wrapper and claim the whole system has hit/miss timing.

## 14. Measuring `Cache.put` and Unknown Outcomes on Timeout

Similarly, a write path can be instrumented:

~~~java
public void put(Cache cache, Object key, Object value) {
    Timer.Sample sample = Timer.start(registry);
    String outcome = "error";
    try {
        cache.put(key, value);
        outcome = "success";
    } finally {
        sample.stop(Timer.builder("app.cache.write.duration")
                .tag("cache", "productById")
                .tag("layer", "l2")
                .tag("operation", "put")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry));
    }
}
~~~

In the snippet, `registry` is a field like in `TimedCacheReader` above. This measures a **synchronous `put` call**; if the adapter only enqueues async work, instrument when the future/command actually completes as well.

**Do not equate a client-side timeout with a server-side failure:** Redis may execute `SET` and lose the ACK, leaving the app with a timeout while the value was actually written. The outcome from the client's perspective is `error/timeout`—**never use that metric to conclude the entry is definitely absent**. For critical cache fills, use version guards and reconciliation rather than blindly retrying stale snapshots.

Categorize cache PUTs by purpose:

| Write type | Boundary | Additional metrics |
| --- | --- | --- |
| Fill after MISS | Repository returns value → `put` completed | `cache.fill.duration`, source load outcome |
| Prewarm | Job starts → loads/writes succeed | Job completion / entry count |
| Event-driven cache update | Event accepted → cache updated | Event propagation lag |
| Invalidate | `evict`/DEL command → acknowledged | `invalidate.duration`, missed events |
| Async write | Enqueue → future completes | Pending operations, timeouts |

## 15. Measuring the Loader with Micrometer: Measure Only the Source, Not HITs

A method running **on cache MISS** can be timed separately:

~~~java
public ProductSnapshot loadFromSource(long productId) {
    Timer.Sample sample = Timer.start(registry);
    String outcome = "error";
    try {
        ProductSnapshot snapshot = repository.read(productId);
        outcome = snapshot == null ? "not_found" : "success";
        return snapshot;
    } finally {
        sample.stop(Timer.builder("app.cache.load.duration")
                .tag("cache", "productById")
                .tag("source", "db")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry));
    }
}
~~~

`repository`, `ProductSnapshot`, and `registry` are illustrative application dependencies/types. If `repository` throws a timeout, `outcome` stays `error`, not `not_found`.

**When Hibernate JPA first-level or second-level cache is active**, a repository call may not hit the physical database; measure JDBC/SQL calls separately to speak about **DB QPS** or SQL latency. The loader metric answers "how long did the service take to load the value", not how many SQL statements ran.

For finer breakdown, you can add `source.pool_wait.duration`, `source.query.duration`, and `source.mapping.duration`, though fewer meaningful metrics paired with tracing for slow requests is preferable. Putting too many timers inside tight loops increases overhead.

## 16. Why `@Timed` on a Business Method Is Not Enough

Example:

~~~java
@Cacheable(cacheNames = "productById", key = "#p0")
@Timed(value = "product.service.time")
public ProductSnapshot getProduct(long id) {
    return repository.read(id);
}
~~~

Do not assume `product.service.time` always measures **both cache lookup and loader**. Depending on how Spring AOP aspects/observations are registered and advisor ordering, the timer may wrap outside the caching interceptor or run only when the method body executes; `@Timed` also requires the appropriate aspect/instrumentation configuration and does not emit metrics on its own.

**A more robust design:**

1. Use HTTP server timers/observations to measure the full endpoint.
2. Use a proper cache adapter/metric binding to measure GET/PUT/HIT/MISS separately.
3. Use a loader/repository timer at the boundary that actually loads the source.
4. Measure refresh via future/task lifecycle, not via an incidental GET.
5. Test HIT/MISS/ERROR and verify the corresponding series/counters actually increment.

If using Spring Boot Actuator/Micrometer cache metrics, verify the provider, registered caches, and configuration version. **Cache hit/miss/eviction counters do not automatically include latency histograms for every GET/PUT.** Never assume an existing cache metric measures every boundary you want based on its name alone.

## 17. Caffeine `recordStats`: Reading the Numbers Accurately

With Caffeine:

~~~java
Cache<String, ProductSnapshot> l1 = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(60))
        .recordStats()
        .build();

l1.getIfPresent("product:42");

CacheStats stats = l1.stats();
long hits = stats.hitCount();
long misses = stats.missCount();
long loadsOk = stats.loadSuccessCount();
long loadsFailed = stats.loadFailureCount();
double avgLoadNanos = stats.averageLoadPenalty();
long evictions = stats.evictionCount();
long estimated = l1.estimatedSize();
~~~

This illustrative snippet requires the corresponding Caffeine, `Duration`, and `CacheStats` imports. **For a `Cache` without a loader**, calling `getIfPresent` records hit/miss counters but does not produce source load statistics. A `LoadingCache`/loader or explicit loader API call is what generates load stats.

**Scope and limits:**

- `hitCount/missCount`: lookups recorded by Caffeine, not total HTTP requests.
- `loadSuccessCount/loadFailureCount`: loads recorded per provider semantics, not guaranteed 1:1 with user requests.
- `averageLoadPenalty()`: **Caffeine's mean load time**, not p95/p99, typically in nanoseconds per the API.
- `evictionCount()`: policy/capacity evictions; **expiration/removal** is not automatically equivalent to eviction.
- `estimatedSize()`: estimated entry count, **not heap bytes**, and may wait for maintenance to reflect removals.
- `recordStats()`: must be enabled to collect stats; carries minor overhead that should still be measured on real workloads.

When using `refreshAfterWrite`, verify how provider stats count refreshes in your exact version and load path. **Do not equate `loadSuccessCount` with "cache MISS count"** when explicit refreshes or prewarming exist.

## 18. Redis/Lettuce: Client Command Time Differs from Server Time

Redis clients can expose command latency collectors, tracing, or observations depending on version and integration—for instance **Lettuce** metrics. Check directly in your runtime environment:

- **Client observed command duration:** from which driver boundary to which point?
- **Pool borrow latency:** is an idle connection available or waiting?
- **Pending commands:** are commands queued before reaching Redis?
- **Network RTT/TLS:** cross-zone/AZ hops, load, and response size?
- **Redis server execution time:** how long did the server spend executing the command?
- **Response deserialization time:** how long did the client spend decoding a large value?

~~~text
Observed Cache.get:  105 ms
  connection pool wait: 60 ms
  command pending:      20 ms
  transport+server:     15 ms
  deserialize:          10 ms
~~~

These numbers are hypothetical for breakdown purposes. Never assume an empty `SLOWLOG` means Redis adds no latency; `SLOWLOG` mainly captures operations exceeding a server-side execution threshold and excludes client queue wait and network time.

**Redis `INFO commandstats`/latency monitoring** and driver metrics are supplementary signals, not substitutes for application timers. Commands such as `MGET`, pipelining, Lua, or Cluster redirections have different boundaries than a simple `GET`; group dashboards by command family.

## 19. Measuring Async Refresh: Do Not Stop the Clock on Enqueue

An executor-backed refresh has two milestones:

- **Schedule-to-completion:** from when the request schedules the task until the loader future finishes, including queue wait.
- **Execute-to-completion:** from when the worker starts loading until the loader finishes, excluding queue wait.

Simple example measuring schedule-to-loader-completion:

~~~java
public CompletableFuture<ProductSnapshot> refreshAsync(
        String key, Executor executor) {
    Timer.Sample sample = Timer.start(registry);
    return CompletableFuture
            .supplyAsync(() -> repository.reload(key), executor)
            .whenComplete((value, error) -> {
                String outcome =
                        error == null ? "success" : "error";
                sample.stop(Timer.builder(
                        "app.cache.refresh.work.duration")
                        .tag("cache", "productById")
                        .tag("mode", "async")
                        .tag("outcome", outcome)
                        .publishPercentileHistogram()
                        .register(registry));
            });
}
~~~

This is an **illustrative method**, requiring `CompletableFuture`, `Executor`, and `Timer` imports plus your application's publish path. **The timer here stops when the loading future finishes, excluding any subsequent publish to Redis/Caffeine.** Do not name it `refresh.publish.duration` unless publish is actually measured.

If `supplyAsync` is rejected by the executor **at submission time**, record `rejected` separately and close/handle the sample; the snippet above does not handle that branch. If threads hang or futures never complete, add watchdogs/deadlines and an `inflight` metric so hung refreshes do not look like "zero errors".

To measure queue delay, capture `scheduledAt` and `startedAt` using a monotonic clock; to measure **time-to-new-value-visible**, stop the clock **after cache publish/visibility is confirmed**, not merely when the loader returns.

## 20. Distinguishing Clocks for Duration vs. Freshness Age

**Duration within one process:** use monotonic time via `Timer.Sample`/equivalent or `System.nanoTime()`. Never compute durations from two wall-clock reads that NTP adjustments can shift.

**Freshness age linking source and cache:** typically relies on source commit timestamp, source revision/watermark, `generatedAt`, or index generation. When timestamps come from different hosts, account for **clock skew and publish boundaries** rather than subtracting unsynchronized clocks.

A cached result might carry metadata:

~~~json
{
  "productId":42,
  "sourceVersion":8,
  "sourceCommittedAt":"2026-12-05T03:00:00Z",
  "cacheLoadedAt":"2026-12-05T03:00:02Z"
}
~~~

`cacheLoadedAt - sourceCommittedAt` in this example can approximate **initial load lag** if clocks are reliable. Across multiple JVMs or a CDN with a Redis snapshot, never treat `generatedAt` as proof of database freshness. For correctness, **compare source versions/watermarks** when required and measure publish/first-correct-serve timing along the pipeline.

**HTTP `Age`** is a browser/CDN HTTP caching concept, not the age of a Redis entry or Caffeine `expireAfterWrite`. Each layer must be measured under its own contract.

## 21. Histograms, p50, p95, p99: Why Averages Are Not Enough

Suppose out of 1,000 cache lookups, 990 take 2 ms and 10 take 500 ms:

\[
\bar t=\frac{990\cdot 2+10\cdot500}{1000}
=6.98\ \text{ms}.
\]

An average near 7 ms sounds great, yet **1% of requests** wait 500 ms. For an endpoint with a 100 ms SLA, that matters.

Observe at least:

| Stat | Meaning | Caveat |
| --- | --- | --- |
| Count/rate | Operations per second | Low sample counts make percentiles noisy |
| Mean | Total duration / count | Hides tail latency |
| p50 | Median | Misses 1% outliers |
| p95 | Approximate threshold covering 95% of observations | Can miss infrequent timeouts |
| p99/p99.9 | Tail latency | Needs proper buckets/resolution and enough samples |
| Max | Highest observed value | Sensitive to noise and observation window |
| Error/timeout rate | Failed fraction of operations | Never exclude exceptions from the timer |

**Do not add source p95 + Redis p95 to infer HTTP p95.** Percentiles of two distributions do not add linearly like means; the same request rarely hits every tail simultaneously. To know end-to-end p95, measure the end-to-end histogram **directly**.

Always specify **units** on timers: Micrometer uses `Duration`, and backends like Prometheus typically export durations in **seconds**. Never label a Grafana axis "milliseconds" while plotting raw seconds values.

## 22. Prometheus: `histogram_quantile` for Per-Cache HIT p95

Suppose Micrometer Timer `app.cache.read.duration` has histograms enabled and exports to Prometheus under the corresponding name. An example query:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, cache) (
    rate(app_cache_read_duration_seconds_bucket{
      outcome="hit",
      layer="l2"
    }[5m])
  )
)
~~~

This query estimates **p95 of Redis L2 HIT reads**, aggregating histogram buckets across instances by cache. For p99, change `0.95` to `0.99`. Verify actual series names, labels, and bucket configuration: this snippet **will not work** if the timer does not publish histogram buckets or the exporter renames metrics.

Count rate by outcome:

~~~promql
sum by (cache, outcome) (
  rate(app_cache_read_duration_seconds_count[5m])
)
~~~

When reading dashboards:

- `histogram_quantile` on classic histograms is an **approximation from buckets**; coarse buckets make p99 inaccurate.
- Aggregate with `sum by (le,cache)` before computing the percentile across the fleet. **Never average per-JVM p99 values**.
- Do not mix HIT and MISS if measuring **HIT latency**.
- Do not mix Caffeine L1 and Redis L2 since their RTTs differ.
- With very low traffic in a 5-minute window, quantiles become noisy or meaningless.
- Series with `outcome="timeout"` or `"error"` should be inspected for both count and latency, never dropped from availability reporting.

Set concrete SLOs, such as **Redis GET HIT p95 below a measured threshold**, paired with **error rate and source QPS**. A fast p95 while a circuit breaker bypasses all Redis calls does not prove the system is healthy.

## 23. Multi-Tier Ratios Cannot Be Combined Unconditionally

A multi-tier dashboard might show:

~~~text
L1 Caffeine HIT rate:         85% of requests reaching L1
L2 Redis HIT rate:            70% of requests that MISSED L1
Source loader success rate:   99% of source load attempts
~~~

If L1 receives 10,000 logical lookups, **85% HIT** means 8,500 served by L1 and 1,500 going to L2 (assuming no other errors/bypasses). If L2 hits 70% of those 1,500:

~~~text
L1 HIT:         8,500
L2 HIT:         1,050
Source-needed:    450
~~~

**Share served by either cache tier** under this model:

\[
\frac{8500+1050}{10000}=95.5\%.
\]

Do not compute `85% + 70% = 155%`, and do not average the two ratios. The L2 rate has **only requests reaching L2 in its denominator**, so combine counters/rates over the same time window and bypass rules.

During a stampede, `source-needed = 450` does not necessarily mean 450 **source calls**: coalescing can reduce loads, while retries or duplicate loaders can increase attempts. Measure both request paths and actual source calls.

## 24. Load and Refresh Metrics: Watch Count, Duration, and Errors Together

Two jobs can both have `refresh.duration p95 = 100ms` yet behave completely differently:

~~~text
Job A: 1 refresh/sec, 100% success, 0 backlog.
Job B: 1000 refreshes/sec, 70% success, 3000 tasks pending.
~~~

Combine these metrics:

| Group | Latency | Volume/health |
| --- | --- | --- |
| Read | HIT/MISS lookup p95/p99 | HIT/MISS/ERROR QPS |
| Write | Put completion p95/p99 | PUT/timeout/serialization failure rate |
| Load | DB/index load p95/p99 | Loader successes/failures/inflight |
| Refresh | Queue delay, execution, publish p95/p99 | Requested/started/succeeded/failed/inflight |
| Freshness | Source commit → first-correct-serve lag | Stale serve rate, age distribution |
| Resilience | Redis failover/reconnect duration | Breaker OPEN, retries, source fallback QPS |
| Capacity | Eviction/size and heap pressure | Entries, used memory, GC, churn |

**Never call a cache healthy just because refresh time is low** if hundreds of jobs fail every minute or new versions fail to publish. Instrument **refresh outcomes, queue backlog, and freshness age** to know which version users actually see.

## 25. Tracing Diagnoses Individual Requests; It Does Not Replace Histograms

Sample trace:

~~~text
http.server GET /products/{id}     184.0 ms
  auth.filter                       3.0 ms
  cache.read l1 / miss              0.3 ms
  cache.read l2 / miss              6.7 ms
  source.load                      162.0 ms
    db.pool.acquire                  9.0 ms
    db.query                        145.0 ms
    map.dto                           8.0 ms
  cache.write l2                   10.0 ms
  cache.write l1                    0.2 ms
  http.serialize                    1.8 ms
~~~

This timeline is **illustrative**. Spans can overlap or have gaps, so never add durations unconditionally. Traces show **why one request was slow**, whereas histograms show **the distribution across all traffic**.

Attributes to set:

~~~text
cache.name = "productById"
cache.layer = "l2"
cache.operation = "get"
cache.outcome = "miss"
cache.policy.version = "v4"
redis.command = "GET"
~~~

**Never place raw cache keys, emails, access tokens, search keywords, SQL bind values, or `subjectRef` into spans.** When sampling only 1% of traces, do not extrapolate fleet p99 from sampled spans. Use histograms for SLOs and traces for drill-down and trace-ID correlation.

## 26. Instrumentation Overhead and Cardinality

Instrumentation itself has a cost. Creating a meter per raw key, adding spans around every `Map.get`, or logging every HIT can add latency and heap pressure.

Best practices:

1. Tag by **cache family, operation, layer, and outcome**—never by key or user.
2. Pick histogram buckets aligned with SLOs rather than hundreds of buckets on every timer.
3. Never log every HIT at INFO; use sampling and redaction during investigations.
4. Instrument **each boundary once** to avoid double counting when multiple interceptors wrap `Cache.get`.
5. Check built-in metrics/spans from Actuator/Observation before adding custom ones.
6. Verify CPU, allocations, GC, and p95/p99 before and after enabling instrumentation under equivalent workloads.
7. If your exporter does not emit `_bucket`, `histogram_quantile` will have no data even if the Timer has count/sum.
8. Never use exception messages or unmasked SQL text as metric labels.

**A detailed dashboard is not worth it if the collection cost overloads the cache and monitoring stack.**

## 27. Measuring Freshness and Correctness Alongside Latency

A 1 ms cache HIT returning an expired product price past SLA is still a failure. Track the path from source commit until cache tiers stop serving the prior version:

~~~text
T0 DB commits product v8.
T1 Search index has v8.
T2 Redis key/invalidation or generation g28 ready.
T3 JVM Caffeine L1 stops serving v7.
T4 CDN, if present, stops serving v7.
T5 User observation receives v8.
~~~

Measurements:

\[
T_{\mathrm{index.lag}}=T1-T0,\quad
T_{\mathrm{L1.invalidation.lag}}=T3-T0.
\]

`T5-T0` is **observed source-to-user latency**, though you must state how it is measured and account for clock skew across hosts. **Source versions/index generations** and controlled probes are usually more reliable than subtracting unsynchronized timestamps.

Increasing TTL can reduce MISSes while lengthening the stale window; lowering TTL raises source QPS and loader latency. Evaluate **latency, availability, and freshness together**, not GET p95 alone. For transactional data requiring strict correctness, a cache HIT never replaces an authoritative decision check.

If verifying version on every HIT is too expensive, use sampled verification or canaries where permitted. Clearly state whether **stale-read figures cover 100% of traffic or a sample**.

## 28. Setting User-Facing SLOs and Allocating Latency Budgets

A **hypothetical contract for learning how to measure**:

- HTTP p99 ≤ 250 ms under the defined workload.
- Redis L2 HIT p95 ≤ 10 ms.
- Cache lookup error rate ≤ 0.5% outside planned maintenance windows.
- Source load p95 ≤ 180 ms.
- Public product freshness lag ≤ 60 seconds after publish.
- During a Redis outage, source fallback QPS stays below capped capacity with zero permission errors.

A budget for one MISS request:

~~~text
Authentication/validation:    15 ms
Redis lookup:                  8 ms
DB source load:              130 ms
Redis write:                  12 ms
Mapping/HTTP response:        15 ms
Reserve:                      20 ms
Total modeled budget:        200 ms
~~~

Here the stage budgets sum to 200 ms **for one specific sequential scenario**, not HTTP p95. Never add **Redis p95 + DB p95** to claim end-to-end p95. Measure the real end-to-end request histogram and inspect traces for slow requests.

If the HTTP deadline is 200 ms while the Redis command timeout is 300 ms, the request can time out before fallback runs. Instrument **timeouts, pool wait, and retries** to evaluate your budget design.

## 29. Alerts Must State Impact and Likely Cause

| Signal | What might be happening | Inspect next |
| --- | --- | --- |
| HTTP p99 and 5xx spike | Users are impacted | Traces and per-stage latency |
| Redis L2 TIMEOUT spikes | Cache unavailable | Reconnect/pool/queue |
| Source QPS rises as hit rate falls | Cold cache, key churn, eviction | TTL, rollout, `maxmemory` |
| Source load p99 rises | DB/search slow | Pool wait, query plan |
| Cache write p95 rises | Slow SET/serialization/network | Payload size, pending commands |
| Refresh inflight/backlog grows | Executor falling behind | Queue wait, loader errors |
| Refresh success drops | Failing to load new values | Last-success age, freshness |
| Version mismatch rises | Stale cache after commit | Index/event/L1/CDN invalidation |
| Caffeine GC/heap grows | Local cache too large | Weight, evictions |
| Invalidations fail | System may retain stale entries | Outbox lag, retry/reconciliation |

Alerts need **sufficient request volume and sustained duration**. 1 error out of 2 requests does not mean the same thing as 10,000 out of 20,000. For critical SLOs, use multi-window burn rates; never page on a single `p99 > threshold` sample.

**Low hit rate is not always an incident:** long-tail searches or cold starts can be expected. Conversely, a 99% HIT serving unauthorized or expired data is still a failure.

## 30. Unit Tests: Verifying Counters and Timer Boundaries

A test suite using `SimpleMeterRegistry` or a test registry should cover:

1. **HIT:** non-null wrapper, read timer outcome `hit` +1, loader does not run.
2. **MISS:** `Cache.get` returns null wrapper, read timer `miss` +1, loader measured separately.
3. **Cached null:** wrapper exists with `wrapper.get()==null`, not miscounted as MISS.
4. **Cache exception:** `finally` stops timer with outcome `error`, not recorded as `NOT_FOUND`.
5. **PUT success/error:** write timers record the right outcome and do not overlap read timers.
6. **Loader `NOT_FOUND`:** source validly returns null per policy; timeouts are not mapped to `not_found`.
7. **Refresh future:** success/failure/rejection counts are accurate; timer does not stop at enqueue.
8. **No sensitive labels:** metric tags contain no keys, emails, tokens, keywords, or digests.
9. **Spring proxy:** HIT exercises the interceptor, incrementing lookup metrics even though the method body does not run.
10. **Caffeine `recordStats`:** tests enable statistics and verify count/load boundaries.
11. **Histogram:** `_bucket/_count/_sum` exist under the right exporter/config, not just the Timer bean.

When using a fake clock for TTL/age or a controlled executor for refresh, separate **business simulation clocks** from execution timers; if the metric clock never advances, zero-duration tests do not prove instrumentation captures real latency.

## 31. Fault Injection: Latency Must React Accurately to Injected Faults

| Isolated test scenario | Fault injected | Expected telemetry |
| --- | --- | --- |
| Slow Redis GET | Delay command reply via test proxy | `cache.read` p95/p99 rises; timeouts get separate outcome |
| TCP blackhole | Drop connect packets | Connect timeout, request deadline, fallback QPS |
| Pool exhaustion | Hold all pool connections | Borrow wait rises, GET slow even if server is fast |
| Redis primary failover | Switch primary in test Sentinel/Cluster | Driver errors, reconnect, recovery latency |
| Lost SET ACK | Server executes but drops reply | Write timeout/unknown outcome, no assumed rollback |
| Slow DB query | Delay loader | `source.load` p99 and end-to-end MISS p99 rise |
| Hot key expiration | Concurrent callers hit same key after TTL | Inflight loaders, source amplification, caller wait |
| Full refresh executor | Block worker/test executor deterministically | Refresh queue delay/inflight rise |
| Refresh loader error | Controlled exception | Refresh failures, last-success age/stale serve |
| Lost invalidation event | Block consumer in test | Freshness/version mismatch and propagation lag rise |
| Caffeine memory pressure | Small capacity in workload test | Evictions, L1 misses, L2/source QPS rise |
| Full Redis cluster outage | Test Redis unavailable | Cache ERROR, breaker OPEN, bounded fallback |
| Mixed key schema rollout | v3 and v4 apps live together in test fleet | Cold misses, key cardinality, source load |

**Never induce network partitions or run blocking Redis commands in production** just to observe them. Use a test cluster, controlled network proxy, and test clocks. Use barriers/latches to reproduce race conditions deterministically.

**Inject at the right stage:** TCP connection refused fails fast and does not substitute for a silent blackhole; pool exhaustion does not mean high Redis CPU; a loader exception is not a normal cache MISS. Use metrics to verify your boundaries capture each fault cleanly.

## 32. Case Study: High HIT Rate, Yet HTTP p99 Remains Bad

A system has **8 Spring Boot replicas**, Caffeine L1, Redis L2, and a database. Hypothetical observation window:

~~~text
HTTP p99:                      460 ms
L1 hit rate:                     85%
L2 hit rate on L1 misses:        70%
Redis server execution p95:       1 ms
Redis client GET p99:           95 ms
Source DB load p95:            170 ms
Caffeine refresh failures:    rising
~~~

**Proper interpretation:**

1. Out of 10,000 logical lookups with no errors/bypasses in the same window, L1 HITs are ~8,500; L2 receives 1,500 and HITs 1,050; 450 require the source.
2. Redis server execution p95 of 1 ms **does not rule out** pool wait, client queues, network, or deserialization pushing client GET p99 to 95 ms.
3. HTTP p99 of 460 ms **cannot be derived** by adding source p95 and GET p99. Inspect end-to-end histograms and traces of the slow requests.
4. Rising refresh failures can trigger more stale serves or misses/reloads when entries expire, depending on policy.
5. The cache write path might also be slow due to serialization or page size; measure it before blaming only the DB.

**Investigation plan:**

- Compare `cache.read{layer=l1}`, `cache.read{layer=l2}`, `source.load`, `cache.write`, `refresh.work`, and HTTP latency over the same window.
- Inspect Redis pool wait, pending commands, and retries broken down by region and cache name.
- Check DB SQL QPS, pool saturation, load concurrency, and duplicate loads when hot keys expire.
- Cross-check Caffeine `recordStats` against refresh failures, queue backlog, and actual source-version age.
- Use tracing to examine specific tail HTTP requests rather than looking at a normal cache HIT and extrapolating.
- Apply TTL jitter/coalescing/bulkheads if metrics show a stampede; do not just bump Redis timeouts.
- Canary the fix under comparable traffic; compare HTTP p95/p99, source QPS, cache errors, memory, and stale reads before and after.

**Case takeaway:** you need **timing, volume, outcomes, layers, and freshness** together. A single HIT rate never explains tail latency.

## 33. Anti-Patterns in Cache Latency Observability

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| Calling every GET timer "Redis latency" | May include load, queue, mapping | Define pure lookup vs. get-or-load |
| Instrumenting only `@Cacheable` business methods | HITs skip the method body | Instrument adapter/interceptor and HTTP metrics |
| Mixing HIT/MISS/ERROR p95 | Different paths, masks errors | Separate histograms by outcome and layer |
| Averaging per-JVM p99s | Quantiles don't average like means | Sum histogram buckets then compute percentile |
| Adding Redis p95 + DB p95 | Does not yield HTTP p95 | Measure end-to-end separately |
| Looking only at mean latency | Hides 1% outliers | Track p95/p99 and error rates |
| Treating Caffeine `averageLoadPenalty` as GET p99 | It's a mean load penalty | Dedicated timers for HIT/MISS and loader |
| Treating `SLOWLOG` as all Redis latency | Omits client pool/queue/network | Driver + app-level timers |
| Stopping refresh timer on enqueue | New version may not be loaded yet | Measure completion and publish |
| Treating refresh success as fresh everywhere | L1/CDN/index may still be stale | Source watermark and stale lag |
| Folding timeouts into MISS | Masks cache outage, spikes origin load | Separate error outcome, fallback budget |
| Adding L1 85% + L2 70% | Wrong denominators | Conditional/multiplicative reasoning |
| Putting raw key/user ID in metric labels | Cardinality explosion / PII leak | Low-cardinality family/layer/outcome |
| Too many buckets/timers/spans | Instrumentation causes slowdown | SLO-based buckets, bounded labels |
| Ignoring cache put/eviction metrics | Misses fill cost and capacity pressure | Write/invalidate timers and size |
| Treating TTL as max age from DB commit | Index/Redis/L1/CDN add lag | End-to-end freshness SLO |
| Testing only with healthy Redis | Misses failovers and retry storms | Isolated fault injection |

## 34. Cache Latency Instrumentation Design Checklist

~~~yaml
# Illustrative design sheet, not runnable Spring Boot config.
service: DATA_CACHING
chapter: Observability
topic: Measuring read, write, load, and refresh latency
boundaries:
  read: cache-get-only-unless-explicitly-get-or-load
  write: completion-not-only-enqueue
  load: source-fetch-and-mapping-defined
  refresh: scheduled-started-loaded-published-distinguished
  invalidate: separate-from-write
metrics:
  units: consistent
  histograms: enabled-for-slo-critical-timers
  percentiles: computed-from-aggregated-buckets
  dimensions:
    - cache-family
    - cache-layer
    - operation
    - bounded-outcome
  neverLabel:
    - raw-cache-key
    - user-or-tenant-id
    - token-or-search-keyword
  counters:
    - hit-miss-error
    - loader-success-failure
    - refresh-success-failure
    - stale-serve
resilience:
  timeout: cache-error-not-cache-miss
  source-fallback-qps: bounded-and-measured
  stampede: track-coalesced-and-duplicate-loads
  breaker-and-connection-wait: monitored
freshness:
  source-watermark: when-needed
  refresh-publish-version: observable
  stale-budget: business-defined
backend:
  caffeineRecordStats: enabled-when-useful
  redisClientVsServer: measured-separately
  springCacheHits: verified-through-interceptor
quality:
  - no-double-counting
  - histogram-export-verified
  - bounded-label-cardinality
  - trace-sampling-reviewed
  - error-and-fault-injection-tested
  - before-after-comparison
~~~

Questions to answer before rollout:

1. Does the read timer measure pure lookup or lookup + load?
2. Does the write timer stop on enqueue or on cache backend completion?
3. Does the loader timer measure actual DB queries or a repository call possibly hitting ORM cache?
4. Does refresh measure from trigger, executor start, source return, or publish?
5. Is freshness tracked by TTL or by source watermark/commit version?
6. Where are `@Cacheable` HITs measured if the method body is skipped?
7. Is Caffeine `recordStats` enabled and not confused with p99?
8. Is Redis client pool wait separated from server execution?
9. Are histogram buckets exported with enough resolution around the SLO?
10. Is fleet p99 computed from aggregated buckets rather than averaging JVM p99s?
11. Are ERRORs/timeouts accidentally counted as MISS?
12. Are L1, L2, loader, refresh, and fallback QPS separated?
13. Are labels and traces free of raw users, keys, secrets, and keywords?
14. Have you injected Redis timeouts, slow DB, hot-key stampedes, and refresh failures?
15. After adding instrumentation, did CPU, GC, or HTTP p99 jump unexpectedly?

## 35. Self-Check Questions

1. How does cache lookup latency differ from cache-backed request latency?
2. Why does a 1 ms Redis GET not prove HTTP GET is fast?
3. Distinguish a business write from a cache write.
4. Which spans can a cache read MISS produce?
5. Why must a non-null `ValueWrapper` holding a `null` value not be counted as a MISS?
6. How can placing a timer inside a `@Cacheable` method miss HITs?
7. How do source load duration and SQL query duration differ?
8. Is Caffeine `averageLoadPenalty()` a mean or a p95/p99?
9. Why is `estimatedSize()` not exact heap bytes?
10. What kinds of client-side wait are invisible to Redis `SLOWLOG`?
11. How does async write enqueue differ from completion?
12. Does a Redis `SET` timeout prove the server did not write the data?
13. Distinguish refresh eligibility, queue delay, execution, and publish.
14. Does `refreshAfterWrite` automatically update every entry every 30 seconds even without accesses?
15. Can a read receive the old version during an async refresh?
16. How does freshness lag from DB commit differ from refresh execution duration?
17. Why are Caffeine stats insufficient to prove the whole system has fresh data?
18. With 8,200 HIT, 1,700 MISS, and 100 ERROR, what is the hit rate over successful lookups?
19. With 85% L1 HIT and 70% L2 HIT on L1 misses, what is the combined two-tier HIT rate without errors?
20. Why shouldn't you add Redis p95 + DB p95 to infer HTTP p95?
21. How can a ~7 ms mean hide 1% of queries taking 500 ms?
22. What conditions are required for `histogram_quantile(0.95, ...)`?
23. Why shouldn't you average per-JVM p99s?
24. Are 3 error-free requests enough to claim an availability SLO is met?
25. Which metric labels are safer than raw keys or user IDs?
26. Why does stopping a refresh timer on enqueue make refreshes look artificially fast?
27. During a Redis outage, how can source QPS change?
28. Design a fault injection test distinguishing pool wait from Redis server latency.
29. Is a high cache HIT rate with stale reads exceeding SLA a success?
30. Which metrics tell you whether a p99 spike came from Redis, the loader, or refresh?
31. How do you test that HIT, MISS, cached null, and exceptions are all recorded accurately?
32. Design a multi-tier cache dashboard showing rates, latency, errors, freshness, and source cost.

## 36. Conclusion: Measure the Whole Path, Not Just One Number

**Measuring read, write, load, and refresh latency** is foundational to the **Observability** chapter in **DATA_CACHING**. Separate **cache lookup**, **cache put**, **source load**, and **refresh lifecycle**, because each operation has distinct boundaries, outcomes, payloads, clocks, and latencies. Across **Caffeine, Redis, and Spring Cache**, know whether a metric comes from the provider API, Redis driver, server, repository, or full HTTP request.

Combine **Micrometer timers/histograms, Caffeine stats, Redis client/server metrics, and distributed tracing**. Analyze p95/p99 by layer and outcome, aggregate histograms properly, never add percentiles arbitrarily, and never put keys or users into metric labels. Track **HIT/MISS/ERROR, write/load/refresh success, in-flight queues, source QPS, evictions, timeouts, and freshness lag** together.

A caching strategy only proves its worth when numbers demonstrate **users get faster responses, data sources carry less load, and results remain accurate and fresh within business contracts**—even when Redis fails, the database slows down, or refreshes fail.

**A good measurement answers not only "how long did it take?", but also "where is it waiting, why is it slow, and did the user receive the right version of the data?"**
