# Monitoring Statistics, Removal Notifications, and Loader Failures

## 1. Why Can a Fast Cache Still Be an Operational Problem?

An in-JVM cache like **Caffeine** can drop read latency from tens of milliseconds down to near memory-access speed. However, fast responses alone do not prove the cache design is sound. You also need answers to:

- How many requests **hit**, how many **miss**, and how do trends shift over hours?
- How often does the app actually invoke a **loader** to the DB/API? Are loaders slow, failing, or rejected under overload?
- Why did entries vanish: **TTL expiry**, **size eviction**, **explicit invalidation**, **value replacement**, or **garbage collection**?
- During mass cache misses, does the database suffer unexpected load spikes?
- Are wrong or stale values being served despite a high hit rate?

Caffeine provides three toolsets tied directly to this lesson:

1. **`CacheStats` statistics** via `recordStats()` and `cache.stats()`.
2. **Entry removal notifications** via `RemovalListener` or **automatic eviction notifications** via `evictionListener`, carrying `RemovalCause`.
3. **Observing loader success/failure** in `LoadingCache` and `AsyncLoadingCache`, paired with service-level logging, metrics, and error policies.

This lesson belongs to the **Caffeine** chapter of **DATA_CACHING**. The module's goal is designing caches that lower latency and source load while preserving correctness, freshness, and capacity—applying Caffeine, Redis, and Spring Cache and measuring operational outcomes.

After this lesson, you will be able to:

- Enable and read Caffeine metrics with proper denominators, distinguishing **request misses** from **actual loader runs**.
- Interpret each removal cause without confusing automatic eviction with explicit `invalidate`.
- Write lightweight listeners that never break business logic or serve as durable event channels.
- Handle loader exceptions, failed async futures, timeouts, confirmed "not found" results, and failed refreshes.
- Test expiration without `Thread.sleep`, design alerts, and protect sources during cache incidents.

## 2. Three Observation Paths, Three Different Questions

```mermaid
flowchart LR
    R["Request reads key K"] --> C["Caffeine Cache"]
    C -->|HIT| H["Return value"]
    C -->|MISS| L["Loader to DB / API"]
    L -->|Success| P["May store value in cache"]
    L -->|Failure| E["Report error / fallback per policy"]
    C -. "CacheStats" .-> S["Hits, misses, loads, time, evictions"]
    C -. "RemovalListener" .-> N["EXPLICIT, REPLACED, EXPIRED, SIZE, COLLECTED"]
    N --> O["Removal cause metrics"]
    E --> F["Error logs, retries, alerts, source load"]
```

**Reading `CacheStats`** tells *how the cache is performing*. **Removal notifications** tell *why entries left the cache*. **Loader instrumentation** tells *what happened behind misses and whether data sources are healthy*.

These three counters need not match:

| Question | Primary observation | Notes |
| --- | --- | --- |
| How many cache lookups hit/missed? | `hitCount`, `missCount` | Depends on cache API used and instance scope |
| How many loads succeeded/failed? | `loadSuccessCount`, `loadFailureCount` | One loader can serve multiple waiters |
| How slow are loaders? | `totalLoadTime`, `averageLoadPenalty`; source timers | `CacheStats` does not replace p95/p99 histograms |
| How many entries were evicted automatically? | `evictionCount`, `evictionWeight` | Does not include all removals |
| Why was an entry removed? | `RemovalCause` in listener | Callbacks can run asynchronously or arrive late |
| Is the database overloaded? | Source QPS/latency/errors/connections | High hit rate does not prove source health |

## 3. Enabling Caffeine Statistics with `recordStats()`

By default, meaningful hit/miss/load numbers require **enabling statistics recording** in the cache builder. Manual cache example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;

Cache<String, ProductSnapshot> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

products.put("SKU-42", loadImmutableSnapshot("SKU-42"));

ProductSnapshot a = products.getIfPresent("SKU-42");    // hit
ProductSnapshot b = products.getIfPresent("SKU-UNKNOWN"); // miss

CacheStats stats = products.stats();
System.out.println("hits=" + stats.hitCount());
System.out.println("misses=" + stats.missCount());
System.out.println("hitRate=" + stats.hitRate());
```

This snippet assumes `ProductSnapshot` is an immutable value object and `loadImmutableSnapshot` is application-defined. These lines sit inside a Java method/class rather than a standalone file.

**Important:** `products.put(...)` is a **manual write**. It is not a Caffeine-managed loader invocation, so it does not increment `loadSuccessCount` the way Caffeine-managed loads do. To track manual load costs, instrument `loadImmutableSnapshot` directly or use Caffeine's loading APIs.

### 3.1. `CacheStats` Fields Reference

| Field/method | Practical meaning |
| --- | --- |
| `hitCount()` | Cache lookups recorded as hits |
| `missCount()` | Cache lookups recorded as misses |
| `requestCount()` | Total recorded lookups: hits + misses |
| `hitRate()` | Hit ratio over recorded lookups |
| `missRate()` | Corresponding miss ratio |
| `loadSuccessCount()` | Loads recorded as succeeded by Caffeine stats |
| `loadFailureCount()` | Loads recorded as failed by Caffeine stats |
| `loadCount()` | Total recorded loads |
| `totalLoadTime()` | Cumulative duration of measured loads in **nanoseconds** |
| `averageLoadPenalty()` | Mean load time across recorded loads in **nanoseconds** |
| `evictionCount()` | Entries **automatically evicted** by cache mechanics |
| `evictionWeight()` | Total weight of evicted entries as measured by cache |

These counters are **cumulative since cache/counter creation**, not a trailing 5-minute window. On app restart, the new instance's counters reset to zero. If `CacheStats` is queried without `recordStats()` enabled, never treat zero counters as proof the system had no cache traffic.

### 3.2. Hits and Misses Do Not Equal "Read Database"

Suppose 20 concurrent requests ask for an absent key:

```text
20 callers look up same K
20 callers can each be recorded as a miss on the lookup path
1 load task for K is synchronized/coalesced within the same cache instance
19 other callers wait on or share the first task's result
```

**Twenty misses do not necessarily mean twenty database queries.** Caffeine coordinates per-key loading through several APIs; actual loader runs depend on the method called, miss paths, async configuration, and instance scope. Conversely, manually calling a repository and calling `put` without coalescing can drive source queries higher than cache load metrics suggest.

## 4. Computing Rates Over Time Windows Properly

In dashboards, compare **counter deltas over the same time window**, rather than dividing lifetime totals across replicas of different ages.

Suppose at start and end of 1 minute:

| Counter | Start of minute | End of minute | Delta in minute |
| --- | ---: | ---: | ---: |
| `hitCount` | 90,000 | 99,000 | 9,000 |
| `missCount` | 10,000 | 11,000 | 1,000 |
| `loadSuccessCount` | 1,500 | 1,650 | 150 |
| `loadFailureCount` | 5 | 10 | 5 |

Then:

```text
windowHitRate = 9,000 / (9,000 + 1,000) = 90%

windowLoadFailureRate = 5 / (150 + 5) ≈ 3.23%

missesPerActualRecordedLoad ≈ 1,000 / 155 ≈ 6.45
  (observed ratio only; does not by itself prove request coalescing rate)
```

Interpret that last ratio only once you know how loads are counted, whether refreshes, manual puts, or failed loads occurred, and that scopes align. Numbers above are **hypothetical examples**.

### Four Common Pitfalls

1. **Treating cumulative totals as rates:** `missCount=100,000` does not tell you misses/second.
2. **Dividing by zero:** an idle window with zero requests must not alert or report 100% cache quality.
3. **Blending unrelated cache regions:** a 99% catalog hit rate cannot mask a 50% permission cache hit rate if permissions need strict accuracy.
4. **Looking only at hit rate:** a high-hitting cache serving the wrong version still breaks business logic.

Break metrics down at least by `cacheName`, `instance`/service, and business tier where useful. Never put **raw cache keys, SKUs, user IDs, or unbounded tenant IDs** into metric labels: cardinality explodes observability systems and poses privacy risks.

## 5. Caffeine Measures Only Operations Routed Through Its Managed APIs

Applications touch caches in multiple ways:

```java
products.getIfPresent(key);
products.get(key, k -> repository.load(k));
products.asMap().get(key);
products.put(key, newValue);
products.invalidate(key);
```

**Never assume every line increments the exact same counters.** Lookups, mapping-function loads, `asMap()` accesses, manual writes, and invalidations have distinct accounting rules. To measure actual downstream source traffic, instrument the **source adapter** or repository rather than treating `missCount` as DB QPS.

With `LoadingCache`, Caffeine-managed loaders offer a natural point for load tracking. With manual `Cache` calling repositories before `put`, add separate timers and error counters.

### 5.1. Instrument Actual Loads, Not Just Hit/Miss Events

```text
request → L1 cache hit
request → L1 miss → L2 Redis hit
request → L1 miss → L2 miss → DB load
request → L1 miss → Redis timeout → DB fallback
request → L1 miss → overload/reject
```

Every L1 miss above carries completely different source costs and error behaviors. Labeling them all merely "miss" hides a Redis outage dumping all traffic onto the DB.

## 6. Exporting Metrics with Micrometer and Spring Boot

With Micrometer, bind Caffeine caches to your observability registry. Example **for an app-owned native cache**:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;
import java.time.Duration;

final class ProductCacheModule {
    private final Cache<String, ProductSnapshot> products;

    ProductCacheModule(MeterRegistry registry) {
        this.products = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats()
            .build();

        CaffeineCacheMetrics.monitor(registry, products, "products");
    }
}
```

Assumes Caffeine, Micrometer, and a `MeterRegistry` are configured. **Exact metric names and tags** vary across Micrometer versions, naming conventions, and exporters; verify actual exported names before hardcoding dashboards.

With Spring Cache and `CaffeineCacheManager`:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
class CacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productDetails");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats());
        return manager;
    }
}
```

Spring Boot Actuator/Micrometer can auto-bind caches **managed by the app and known at bind time**, depending on version and setup. If caches are created dynamically after meter binding, verify they are actually registered rather than assuming Actuator captures every dynamic cache automatically.

### 6.1. Enabling Stats Alone Is Not Enough

A complete dashboard still needs:

- **HTTP request rate**, error rate, p95/p99.
- **DB/API source QPS**, timeouts, connection pool usage, p95/p99 latency.
- **Redis L2 hits/misses and errors** in multi-tier caches.
- **Loader rejections, retries, circuit breakers**, and fallbacks.
- **Stale value / version mismatches** if strict freshness contracts apply.

Caffeine's average load penalty **does not replace** source latency histograms; if 99% of loads take 5 ms and 1% take 5 seconds, the mean hides severe tail latency.

## 7. `RemovalCause`: Why an Entry Left the Cache

In Caffeine, removal notifications identify the reason via `RemovalCause`:

| `RemovalCause` | Meaning | Example |
| --- | --- | --- |
| `EXPLICIT` | Application explicitly deleted the entry | `cache.invalidate("SKU-42")` or manual clear |
| `REPLACED` | Mapping replaced by another value during an update | `cache.put(K, newValue)` replacing old entry |
| `EXPIRED` | Entry expired under expiration policy | `expireAfterWrite` or `expireAfterAccess` |
| `SIZE` | Entry removed due to capacity or admission/eviction policy | `maximumSize`, `maximumWeight` |
| `COLLECTED` | Key or value collected by GC under weak/soft references | `weakKeys`, `weakValues`, or `softValues` |

**`maximumSize` does not mean every insert strictly evicts the oldest entry.** Caffeine's replacement policy accounts for access patterns; tests should check counts and causes rather than guessing specific victims unless guaranteed by API.

### 7.1. "Removal" Is Not Always "Eviction"

```text
cache.invalidate(K)         → removal with EXPLICIT
cache.put(K, replacement)   → can emit removal with REPLACED
cache cleans expired K      → removal with EXPIRED
cache evicts due to maxSize → removal with SIZE
GC collects weak value      → removal with COLLECTED
```

Under `RemovalCause.wasEvicted()`, **automatic** causes (`SIZE`, `EXPIRED`, `COLLECTED`) are separated from deliberate actions (`EXPLICIT`, `REPLACED`). This matters because `evictionCount` must not be read as total deletions/replacements.

**Not every `put` necessarily triggers a `REPLACED` callback:** if an operation did not replace an existing mapping per API semantics, do not equate `put` calls with removal notifications.

## 8. How `RemovalListener` and `evictionListener` Differ

Caffeine offers two hooks serving different purposes:

| Aspect | `removalListener(...)` | `evictionListener(...)` |
| --- | --- | --- |
| Cause scope | Notifies all removals, including explicit/replace and automatic evictions | Fires only on automatic evictions per qualifying cause |
| Callback semantics | Dispatched **asynchronously via executor** | **Synchronous** eviction notification on the corresponding operation path |
| Impact of heavy callbacks | Backlogs executor, delays observability, consumes background resources | Directly increases cache latency and contention |
| Best used for | Logging/metrics/diagnosing all removal causes | Very lightweight logic needing immediate reaction to automatic eviction |
| Durable across process crashes? | **No** | **No** |
| Guarantees post-DB-commit business events? | **No** | **No** |

Exact async/dispatch mechanics depend on executor setup and library version. **Never treat callback order as a transaction log**; the entry may already be gone before an async listener runs.

### 8.1. Capturing Causes with a Lightweight Listener

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.RemovalCause;
import com.github.benmanes.caffeine.cache.RemovalListener;
import java.time.Duration;
import java.util.concurrent.atomic.LongAdder;

LongAdder automaticEvictions = new LongAdder();
LongAdder explicitRemovals = new LongAdder();
LongAdder replacements = new LongAdder();

RemovalListener<String, ProductSnapshot> listener = (key, value, cause) -> {
    // Keep callbacks brief; never call DB/network or block requests.
    if (cause.wasEvicted()) automaticEvictions.increment();
    if (cause == RemovalCause.EXPLICIT) explicitRemovals.increment();
    if (cause == RemovalCause.REPLACED) replacements.increment();
};

Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .removalListener(listener)
    .build();
```

These `LongAdder` counters are illustrative. In production, export counters tagged by the **fixed `cause` enum** rather than creating per-key time series. With weak/soft references, `key` or `value` inside the callback can be `null`; check for null per listener contract before dereferencing.

**Double-counting warning:** `automaticEvictions` here is a listener counter, while `cache.stats().evictionCount()` is the cache's cumulative counter. If both are exported, **never sum them into a single "entries evicted" total**; they observe the same events with different notification delays.

### 8.2. When to Use `evictionListener`?

Use it only when you genuinely need synchronous reaction to **automatic evictions** while ignoring `EXPLICIT`/`REPLACED`. Example:

```java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(1_000)
    .evictionListener((String key, ProductSnapshot value, RemovalCause cause) -> {
        // Example only: update an in-memory counter; must stay lightweight.
        evictionCounter.increment();
    })
    .build();
```

Assumes `evictionCounter` is an app-managed thread-safe counter. Never make HTTP calls, write to databases, process large JSON, or hold long locks inside synchronous eviction callbacks. Callbacks are not transaction boundaries and run on paths directly affecting cache latency.

### 8.3. Why `removalListener` Is Unfit as a Reliable Event Channel

- Callbacks run on an executor that can lag, reject under load, or exit before draining on shutdown.
- One Caffeine instance only sees **that JVM's cache**, not sibling pods.
- Callback order is not database commit order.
- Listeners provide no at-least-once or exactly-once delivery guarantees to external systems.
- If a callback throws, the app needs logging/metrics; never assume Caffeine replays it like a message queue.

When reliable notification of **committed business changes** is required, use a proper event/outbox contract. Removal listeners belong to **measuring and diagnosing cache health**.

## 9. Notification Time Does Not Equal Expiration Time

With expiration, an entry stops being **valid to read** right at TTL expiry, whereas physical cleanup and notifications may wait until cache maintenance runs on subsequent reads/writes or via a configured scheduler.

```text
t=0s    PUT K with expireAfterWrite(60s)
t=60s   Entry past valid lifetime per policy
t=65s   A get/maintenance pass notices and drops entry
t>=65s  Async RemovalListener receives EXPIRED
```

Timestamps are illustrative. **Never interpret "callback arrived at t=65s" as "entry was valid until t=65s".** Never deduce exact TTLs from callback timing. Likewise, `estimatedSize()` can look slightly high before maintenance runs and must not be treated as a millisecond-accurate counter.

### 9.1. Using `cleanUp()` in Controlled Tests

`cache.cleanUp()` runs pending cache maintenance work. It is great in expiration/eviction tests, though it does not turn the cache into a real-time business scheduler and does not force async executor callbacks to finish immediately unless drained.

In production, never spin a loop calling `cleanUp()` endlessly just to "chase TTLs"; measure overhead first, and use appropriate scheduler/policy APIs when prompt expiration is needed.

## 10. Things Never to Put Inside Removal Callbacks

Never use listeners to:

1. **Emit payment/order events:** cache notifications are not business transactions.
2. **Delete source records on `SIZE` eviction:** caches hold copies; eviction does not mean delete from DB.
3. **Call `cache.get(K)` recursively with heavy loads** without analyzing recursion, deadlocks, or eviction loops.
4. **Log full payloads, tokens, or PII:** cached values can contain sensitive data.
5. **Run slow operations** like HTTP retries, heavy serialization, DB calls, or lock waits.
6. **Rely on exact callback order** to reconstruct business object change history.

If entries wrap closeable resources (file handles, connections, native buffers), caches are usually **not the ideal store** unless resource ownership and reference lifetimes are strictly managed. Closing a resource inside an async listener can fire while a request still holds a shared reference, causing use-after-close bugs. Separate resource lifecycles from eviction or use explicit reference counting.

## 11. Removal Notifications and Eviction Stats Can Temporarily Diverge

Suppose the cache just evicted 100 entries via `maximumSize`. `CacheStats` counters increment as statistics record them, while `RemovalListener` callbacks wait on the executor. Briefly:

```text
cache.stats().evictionCount() = 100
listener_eviction_counter     = 92
callbacks still queued        = 8   (illustrative snapshot)
```

Do not jump to concluding 8 entries were "lost" from one instant snapshot. Measure queue/executor latency, await completion in tests, or distinguish the two metrics. Conversely, if listener callbacks **spike while `evictionCount` stays flat**, most events are likely `EXPLICIT` or `REPLACED`.

Diagnostic guide:

| Signal | First thing to inspect |
| --- | --- |
| `SIZE` rises alongside `missRate` | Cache too small, key churn, hot set too large, bad cache key design |
| `EXPIRED` spikes in waves with source QPS | Aligned TTLs, missing jitter, lacking warmup/coalescing |
| `EXPLICIT` spikes abruptly | Invalidation campaign, deployment, write/invalidation events |
| `REPLACED` rises continuously | Refresh loops, repeated puts, rapid updates on one key |
| `COLLECTED` appears unexpectedly | Inspect weak/soft reference policy and GC; never treat GC as TTL |
| Load failures climb, evictions flat | Source failing on misses; entries never created to evict |

These are **investigation pointers**, not proof of root cause. Correlate with trace/correlation-ID logs, source metrics, and config/traffic changes.

## 12. Classify Loader Failures Before Choosing Handling

When a cache miss invokes a loader, several outcomes can occur:

| Outcome | Meaning | Reference policy |
| --- | --- | --- |
| **Succeeded with data** | Source returned valid record | Cache snapshot if schema/revision valid |
| **Confirmed absent** | Authoritative source reports no record | Return not found; negative-cache only with separate TTL |
| **Source timeout / connection error** | Unknown whether record exists | Never convert to "not found"; bounded retry or fail |
| **Overload / pool exhausted** | No capacity left to call source | Backpressure, fail fast, never spawn unbounded loaders |
| **Deserialize / schema violation** | Read payload incompatible | Never cache corrupt data; meter and fix schema/version |
| **Data older than minRevision** | Source/replica returned stale value | Do not publish into newer generation; try fresh source or fail |
| **Waiter cancellation** | Request stopped waiting | Do not kill shared loader while other waiters remain |
| **Loader finished after invalidation** | Result may be stale | Enforce version/generation fence before put |

**A loader failure is not a fresh cache miss you can retry immediately forever.** If the database is down, concurrent missing requests retrying continuously multiply load on the failing source. Next sections examine specific Caffeine APIs and failure handling.

## 13. `LoadingCache`: Tracking Synchronous Load Failures

`LoadingCache` attaches a default loader to fetch values when valid mappings are missing:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;

LoadingCache<String, ProductSnapshot> products = Caffeine.newBuilder()
    .maximumSize(5_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build(sku -> repository.loadSnapshotWithQueryTimeout(sku));

try {
    ProductSnapshot value = products.get("SKU-42");
    return value;
} catch (RuntimeException loadFailure) {
    // Handle failure per API contract; never treat all errors as NOT_FOUND.
    recordSourceFailure(loadFailure);
    throw loadFailure;
} finally {
    CacheStats stats = products.stats();
    observeLoadCounters(stats);
}
```

This snippet illustrates code inside a service class, assuming `ProductSnapshot`, `repository`, `recordSourceFailure`, and `observeLoadCounters`. Avoid calling `stats()` and publishing metrics inside a `finally` block on **every** high-QPS request; periodic meter binding/scraping is far better. The example merely highlights **the error path and observation point**.

### 13.1. When a Loader Throws an Exception

When a loader throws, the corresponding `get` call normally fails and Caffeine records a **load failure** for that managed load. Because no valid entry was stored, the next request may reload—meaning **a prolonged source outage can trigger repeated misses and retries**.

```text
Request A: get(K) -> MISS -> loader calls DB -> timeout
Request B: get(K) -> MISS -> loader calls DB again -> timeout
Request C: get(K) -> MISS -> loader calls DB again -> timeout
```

Never solve this by caching exceptions permanently; that turns a brief hiccup into a lingering outage even after the source recovers. Instead:

- Configure real timeouts in JDBC/HTTP clients.
- Guard loaders with semaphores, rate limits, bounded queues, or circuit breakers.
- Cap retries with exponential backoff + jitter.
- Apply stale fallback **only when business rules allow**.
- Track `loadFailureCount` and **actual source QPS**, not just `hitRate`.

### 13.2. Model "Not Found" Differently from "Source Error"

Caffeine does not store Java `null` as a normal cache entry. If a loader returns `null` for "absent", the cache may not retain that negative result and later requests reload. Never return `null` on DB timeouts either.

Use an explicit result wrapper:

```java
import java.util.Optional;

LoadingCache<String, Optional<ProductSnapshot>> products =
    Caffeine.newBuilder()
        .maximumSize(5_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats()
        .build(sku -> repository.findSnapshot(sku)); // Optional.empty = confirmed absent

Optional<ProductSnapshot> result = products.get("SKU-NOT-FOUND");
```

This shows **explicit negative caching**. `Optional.empty` is valid only when the source confirms absence; network errors, timeouts, and quota errors must **throw distinct exceptions**. Here both positive and negative entries share a 30-second TTL; if business rules need distinct TTLs, use an appropriate expiry policy or separate cache.

Holding negative entries too long delays visibility of **newly created records**; balance TTL, invalidation, and versioning.

### 13.3. Never Confuse Load Failures with Response Failures

If a miss triggers a failing loader yet the service falls back to a permitted stale copy, **the request can succeed** even as `loadFailureCount` rises. Conversely, if `get` hits stale wrong-version data, the request returns HTTP 200 despite breaking business expectations.

Track separately:

```text
cache_load_failure_total   // failed cache load tasks
api_error_total            // error responses returned
stale_fallback_total       // responses served via valid stale fallback
revision_mismatch_total    // cached entries rejected as too stale
```

Names are design suggestions, not built-in Caffeine counters.

## 14. `AsyncLoadingCache`: Shared Futures and Asynchronous Failures

With `AsyncLoadingCache`, `get(K)` returns a `CompletableFuture` awaited by multiple same-key requests. When the loader ends with an exception, the future completes exceptionally and the load path needs proper monitoring.

Example:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

AsyncLoadingCache<String, ProductSnapshot> products = Caffeine.newBuilder()
    .maximumSize(5_000)
    .recordStats()
    .buildAsync((String sku, Executor executor) ->
        CompletableFuture.supplyAsync(
            () -> repository.loadSnapshotWithQueryTimeout(sku), executor)
    );

CompletableFuture<ProductSnapshot> shared = products.get("SKU-42");

// Do not mutate shared future state with request A's individual timeout.
CompletableFuture<ProductSnapshot> requestView =
    shared.thenApply(Function.identity());

return requestView.orTimeout(250, TimeUnit.MILLISECONDS);
```

Assumes the enclosing method returns `CompletableFuture<ProductSnapshot>` and the repository configures real source timeouts. Key differences:

1. **A future completing with an error** does not mean the loader was canceled and freed its thread/socket. Enforce timeouts in the source client.
2. **One waiter's timeout must not fail the shared future** other waiters depend on. Calling `orTimeout` directly on `shared` breaks all waiters; derive `requestView` first.
3. On async load failure, Caffeine handles failed entries per async cache contract; verify exact version behavior. Never assume a failed future becomes a **valid negative-cache entry**.
4. When handling `CompletionException` or `ExecutionException`, unwrap and classify the **root cause**: timeout, overload, not found, or schema error—never lump them as "cache miss".
5. One request can **hit its deadline** while the loader succeeds shortly after and warms the cache for others. Separate **waiter timeout** metrics from **loader failure** metrics.

### 14.1. Future Observation Callbacks Must Not Cause Cascading Errors

A lightweight logging/metric callback:

```java
shared.whenComplete((value, error) -> {
    if (error != null) {
        sourceLoadFailureCounter.increment();
        logSourceLoadFailure(error);
    }
});
```

Counters and loggers are illustrative. **Never attach that callback per waiter onto the shared future and treat callback hits as loader failures**: if 100 waiters attach it, one failed load gets counted 100 times. Instrument **unique load tasks** where the loader starts or at the source adapter; count **affected requests** at the request layer.

### 14.2. Executor Saturation and Backlogs Are Also Load Failures

If the loader executor fills up, submitting tasks throws rejections. Monitor:

- Active workers, queued tasks, and rejected tasks.
- Active shared flights and max flight age.
- Queue wait time before the source is actually called.
- Loaders that timed out logically while underlying I/O is still stuck.

Looking only at `loadFailureCount` misses overload happening **before the loader even starts** or hung loaders that have not completed to increment failure counters.

## 15. `refreshAfterWrite`: Failed Refreshes Differ from Failed Initial Loads

`refreshAfterWrite` refreshes cached data per Caffeine policy, though its behavior must be understood accurately:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, ProductSnapshot> products = Caffeine.newBuilder()
    .maximumSize(5_000)
    .refreshAfterWrite(Duration.ofMinutes(2))
    .expireAfterWrite(Duration.ofMinutes(10))
    .recordStats()
    .build(sku -> repository.loadSnapshotWithQueryTimeout(sku));
```

Meaning:

- Once an entry reaches the refresh threshold, **qualifying accesses** can trigger a refresh. `refreshAfterWrite` **is not a periodic timer** refreshing all keys when unread.
- While refresh runs, requests may continue receiving **the existing value retained per refresh policy**.
- If refresh fails, Caffeine may keep the old value rather than replacing it with an exception. That helps availability, yet **does not guarantee business freshness**.
- `expireAfterWrite` is a separate expiration limit. An entry failing refreshes long enough expires, returning reads to the miss/reload path.
- Refresh successes/failures and expiry removals **are distinct phenomena**. Never equate "refresh failed" with "entry evicted".

### 15.1. Example of a Failed Refresh

```text
t0       cache K = V41, loaded cleanly
t2m      K reaches refresh threshold; request arrives, triggers reload
t2m+     source times out, refresh fails
         cache may keep returning V41 on eligible reads
t3m      another request hits V41
         hit rate looks great, even though DB already holds dataRevision V42
```

If an endpoint needs **read-your-writes** or hard staleness caps, never let stale refreshes slip past the contract by default. Enforce `dataRevision`, `loadedAt`, `maxStaleAge`, or version fencing on the read path. Measure **refresh failures + stale serves + age/revision**, not just hits/misses.

### 15.2. When the Application Refreshes Explicitly

Several Caffeine APIs allow explicit per-key refresh calls. Design:

1. Refresh frequency, concurrency, and rate limits against the source.
2. Never refresh all keys in one wave causing a **background stampede**.
3. Prevent slow old loaders from overwriting newer revisions post-invalidation.
4. Do not force user latency to wait on all refreshes unless business rules demand it.
5. Separate refresh-failure logs/metrics from initial-miss-failure metrics.

## 16. Loader Failures: Alerts and Retries Must Match Source Capacity

Suppose an API gets 1,000 requests/s at a 95% cache hit rate, each miss firing one source query:

```text
Normal cache:
  1,000 × (1 - 0.95) = 50 source calls/s

Source errors drop many entries, hit rate falls to 20%:
  1,000 × (1 - 0.20) = 800 misses/s

If each miss retries twice beyond the initial call:
  up to 800 × 3 = 2,400 source calls/s (simple estimate)
```

Percentages and QPS are **illustrative**. Single-flight, quotas, L2 caching, and traffic skew alter real counts. Still, unbounded retries when the source is already failing amplify load precisely when the source is weakest.

### 16.1. A Bounded Response Policy

```mermaid
flowchart TD
    A["Caffeine miss / refresh"] --> B{"In-flight task for same key?"}
    B -->|Yes| W["Join flight; separate timeout"]
    B -->|No| C{"Source quota & circuit allow?"}
    C -->|No| F["Valid stale / overload / error"]
    C -->|Yes| D["Load with real timeout"]
    D --> E{"Outcome?"}
    E -->|Success, valid version| P["Publish snapshot; success metric"]
    E -->|Confirmed absent| N["Not found / negative TTL policy"]
    E -->|Transient error| R["Bounded retry + jitter if budget remains"]
    R --> D
    P --> Z["Finish flight; clean up resources"]
    N --> Z
    F --> Z
```

**Error paths must be bounded:**

- Bound **total deadline**, retry counts, and slot wait times.
- Cap loader concurrency at **the right scope**: a per-JVM semaphore is not a cluster-wide quota.
- For sources with per-second quotas, add a **rate limiter**; concurrency caps alone do not cap QPS when loaders return fast.
- Retries across gateway + Spring service + HTTP client **multiply together**. Budget the product.
- When a request times out, never release the source permit while the actual JDBC/HTTP call is still running.

During a Redis outage in Caffeine L1 + Redis L2, never blindly send **all** L1 misses unboundedly to the database; that turns a cache outage into a database outage.

## 17. Dashboard Design: Turning Metrics into Operational Decisions

Signals to place side by side:

| Group | Suggested metrics | Check when shifting |
| --- | --- | --- |
| Traffic | `api_requests_total`, p95/p99 | Real volume, traffic peaks, new endpoints |
| Cache reads | `cache_hits`, `cache_misses`, window hit rate | TTLs, key distribution, cold starts |
| Cache loads | `load_success`, `load_failure`, load duration p95/p99 | Source timeouts, connection pools, schema bugs |
| Capacity | `cache_estimated_entries`, `cache_evictions` | Undersized cache, working set > RAM |
| Cause | `removals_by_cause{cause=...}` | `SIZE`, `EXPIRED`, `EXPLICIT`, `REPLACED`, `COLLECTED` |
| Loader concurrency | `source_load_inflight`, `queue_depth`, `rejected` | Bounded executors, semaphores, retries |
| Database/API | `source_qps`, `source_error_rate`, p95/p99 | Are misses overloading the source? |
| Freshness | `stale_age`, `revision_mismatch` | High hit rate yet serving stale data |
| JVM | `jvm_heap_used`, GC pauses, allocations | Payload bloat, listener backlog, cache churn |
| Redis L2 (if present) | L2 hits/misses, timeouts, memory/evictions | Is L2 absorbing L1 misses? |

Metric names are **conceptual suggestions**, not necessarily exact library names. Always check actual metric names and labels in your app registry.

### 17.1. A Single Alert on Hit Rate Is Noisy

Hit rate can drop because:

- A fresh deploy left Caffeine L1 cold.
- A new endpoint reads a new key range.
- TTL is too short or a cache region was cleared.
- Keys added tenant/locale/version, raising cardinality.
- Redis L2 disconnected, pushing upstream loads up.

Each cause calls for a different response. Alert on combinations like **rising window miss rate** + **rising source QPS or load failures** + **degrading API latency/errors**, rather than solely "hit rate below 90%".

### 17.2. Alerts Based on Loader Failure Rate

Over a 5-minute window:

```text
loadFailureRate =
    ΔloadFailureCount /
    (ΔloadSuccessCount + ΔloadFailureCount)
```

Require a **minimum sample denominator** so a single failure on one request does not page on-call. Tier severity: warning if failures rise while valid fallbacks keep the API green; critical if sources fail, queues climb, p99 degrades, and critical endpoints fail.

## 18. Testing Statistics Deterministically

For Caffeine with `recordStats()`, a basic hit/miss test:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;

@Test
void recordsHitsAndMisses() {
    Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(10)
        .recordStats()
        .build();

    cache.put("a", "value");
    assertEquals("value", cache.getIfPresent("a")); // hit
    assertNull(cache.getIfPresent("missing"));        // miss

    assertEquals(1, cache.stats().hitCount());
    assertEquals(1, cache.stats().missCount());
    assertEquals(2, cache.stats().requestCount());
}
```

The test performs two explicit lookups. Never add extra `getIfPresent` calls in subsequent assertions while forgetting they increment hit/miss counts. Under background refreshes or concurrent requests, counters may include activity beyond simple assumptions.

### 18.1. Testing That Load Failures Do Not Become Successful Hits

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

@Test
void recordsLoaderFailure() {
    AtomicInteger calls = new AtomicInteger();
    LoadingCache<String, String> cache = Caffeine.newBuilder()
        .recordStats()
        .build(key -> {
            calls.incrementAndGet();
            throw new IllegalStateException("database unavailable");
        });

    assertThrows(IllegalStateException.class, () -> cache.get("a"));
    assertEquals(1, calls.get());
    assertEquals(1, cache.stats().loadFailureCount());
}
```

This simulates synchronous loader exceptions. In production suites, also test timeouts, rejected executions, `null`/negative caching, and async future errors, as each reports failure differently.

## 19. Testing Removal Causes with a Fake Clock

Never write TTL tests relying on `Thread.sleep(1000)`: they are slow and flaky on CI. Caffeine accepts a **test-controlled ticker** and `cleanUp()` to run maintenance:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.RemovalCause;
import com.github.benmanes.caffeine.cache.RemovalListener;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

@Test
void reportsExpiredRemoval() {
    AtomicLong timeNanos = new AtomicLong();
    AtomicReference<RemovalCause> observed = new AtomicReference<>();
    RemovalListener<String, String> listener = (key, value, cause) ->
        observed.set(cause);

    Cache<String, String> cache = Caffeine.newBuilder()
        .expireAfterWrite(Duration.ofSeconds(1))
        .ticker(timeNanos::get)
        .executor(Runnable::run) // Test: execute callback inline for determinism
        .removalListener(listener)
        .recordStats()
        .build();

    cache.put("a", "x");
    timeNanos.addAndGet(TimeUnit.SECONDS.toNanos(2));
    cache.cleanUp();

    assertEquals(RemovalCause.EXPIRED, observed.get());
}
```

**Caveat:** Caffeine still has internal maintenance mechanics and callback behavior dependent on config. Inline `Runnable::run` simplifies test verification, yet should not be used blindly for heavy listeners in production. With real async executors, await callbacks via latches with finite timeouts.

### 19.1. Testing `EXPLICIT` vs. `SIZE`

```text
Test EXPLICIT:
    put K = V
    invalidate(K)
    assert removal listener receives cause EXPLICIT
    assert eviction listener receives no event (explicit action)

Test SIZE:
    maximumSize(1)
    put multiple distinct keys
    cleanUp()
    assert at least one automatic eviction with cause SIZE
    do not hardcode which victim key left unless guaranteed by policy
```

### 19.2. Testing `REPLACED` and `COLLECTED`

- `REPLACED`: overwrite an existing mapping with a new value, then verify `REPLACED` once the callback finishes.
- `COLLECTED`: applies only to weak/soft reference caches; since GC timing is non-deterministic, avoid brittle unit tests expecting immediate collection after `System.gc()`. Isolate into integration/stress tests designed for non-determinism.

## 20. Testing Async Load and Refresh Failures

Minimum scenarios to simulate:

### 20.1. Two Waiters, One Failing Loader

```text
R1 misses, creating future F1 for key K.
R2 misses same key, joins F1.
Fake source holds F1 then calls completeExceptionally("timeout").

Assert:
    only one real loader ran per cache scope
    both R1 and R2 observe the flight failure
    loader failure metric counts 1 flight, not 2 per waiter
    in-flight registry/state is cleaned up
```

### 20.2. One Waiter Times Out While Loader Still Serves Sibling Waiter

```text
R1 waits at most 100 ms.
R2 waits at most 800 ms.
Loader completes at 300 ms.

Assert:
    R1 times out, R2 receives valid data
    shared future is not broken by R1's timeout
    source call count = 1
```

### 20.3. Failing Refresh Does Not Serve Stale Forever

```text
Cache K = revision 41, past refreshAfterWrite.
Refresh source repeatedly times out.
Primary database committed revision 42.

Assert:
    refresh errors are recorded
    old value returns only if contract allows
    under minRevision=42, revision 41 is rejected as invalid
    cache loads/refreshes do not trigger infinite retries
```

### 20.4. Late-Arriving Loader After Invalidation

```text
F1 reads revision 41 and pauses before PUT.
Writer COMMITs 42 and invalidates K.
F2 loads 42 and publishes.
F1 finishes late.

Assert:
    revision 42 is never overwritten by 41 when fenced
    stale-fill rejection metric increments
```

**Note:** business-level invariants like `minRevision` and fencing require **application wrapper logic**. `recordStats()` and removal listeners alone **do not** add version-consistency guarantees to Caffeine.

## 21. Runbook: When Misses or Load Failures Suddenly Spike

| Step | Question/action | Evidence needed |
| --- | --- | --- |
| 1. Scope incident | One cache, one pod, or entire cluster? | Cache name, instances, deploy timestamp |
| 2. Check traffic | Did request rate or key distribution shift? | RPS, unique keys, tenant/endpoint mix |
| 3. Check removal causes | Did `SIZE`, `EXPIRED`, `EXPLICIT`, or `REPLACED` jump? | Cause metrics and safely tagged events |
| 4. Check load failures | Source timeouts, rejected executors, or schema errors? | Exception classes, source error logs |
| 5. Check sources | Did DB connections/QPS/p99 spike? | Repository/HTTP client metrics |
| 6. Check cache tiers | Is L1 cold or did Redis L2 stop hitting? | L1/L2 hits/misses and Redis health |
| 7. Contain blast radius | Throttle warms/refreshes, enforce quotas, bounded retries, valid stale | Error budgets, remaining source headroom |
| 8. Recover | Bounded hot-set warmup, verify invalidation/versions | Time-to-recover, fresh-hit rate |
| 9. Confirm health | Did p95/p99 and load failures drop without bad data? | SLOs, revision mismatches, source QPS |

### Diagnostic Case Study

```text
Before deploy:
  hit rate 96%, SIZE evictions low
  DB 100 QPS, p99 50 ms

After deploy:
  hit rate 55%, SIZE evictions surged
  DB 700 QPS, p99 450 ms
  loadFailureCount climbing
```

Do not jump to "database failure is the root cause". The new release may have shrunk `maximumSize`, broken cache keys to spike cardinality, or introduced a self-inflicted refresh loop. Compare removal causes, entry counts, new key counts, and config diffs before scaling up DB connection pools.

Conversely, if `loadFailureCount` climbed *before* misses jumped post-TTL, the root cause may be a **slow source** failing reloads rather than cache capacity.

## 22. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`recordStats()` measures all DB queries." | It measures cache-API-managed operations; source adapters need separate metrics. |
| "99% hit rate means data is accurate." | Values can be stale, wrong-tenant, or mutated via shared references. |
| "One cache miss equals one source call." | Single-flight, L2 caches, and fallbacks break 1:1 mapping. |
| "`evictionCount` counts all `invalidate` calls." | Automatic evictions and explicit removals are separate categories. |
| "`RemovalCause.REPLACED` is an eviction error." | Replacement can be a normal update, not capacity starvation. |
| "Removal listener runs the exact instant TTL hits." | Expiration maintenance and async callbacks can lag. |
| "Removal listeners can emit reliable business events." | No durability or transactional guarantees like an outbox. |
| "`evictionListener` is safe for heavy DB calls." | Runs synchronously on cache paths, hurting latency. |
| "Failed loaders get cached as not found." | Timeouts/exceptions must stay separate from confirmed absence. |
| "`orTimeout` on a shared future cancels only one request." | It fails the shared future for all waiting callers. |
| "`refreshAfterWrite` refreshes every key every 2 min on a schedule." | Refreshes normally trigger on accesses past eligibility age. |
| "Failed refresh guarantees an immediate cache miss." | Old values may remain served per policy; enforce freshness separately. |
| "No listener callback means zero evictions." | `RemovalListener` runs asynchronously via an executor. |
| "Raising TTL always improves caching." | Longer TTLs raise hits yet increase staleness; never replace versioning/invalidation. |
| "Loader failure count tracks all failed requests." | One failed load affects many waiters; fallbacks can hide request errors. |

## 23. Self-Check Questions

**Q1.** Why must Caffeine have `recordStats()` enabled before relying on `hitRate`, `loadFailureCount`, and `evictionCount`?

**Q2.** A 1-minute window records 9,000 hits, 1,000 misses, 150 load successes, and 5 load failures. What are the window hit rate and load failure rate?

**Q3.** A cache with `maximumSize=1000` logs many `EXPLICIT` callbacks in `RemovalListener`. Can you conclude the cache lacks capacity? Why?

**Q4.** How does `RemovalCause.SIZE` differ from `EXPIRED`? Does `REPLACED` count as an automatic eviction?

**Q5.** Why should `removalListener` never be used to emit business events requiring zero message loss?

**Q6.** An entry has `expireAfterWrite(60 seconds)`. The callback receives `EXPIRED` at 65 seconds. Does that mean the entry was legally served as a valid hit until second 65?

**Q7.** A `LoadingCache` hits a database timeout. Should it return `Optional.empty` and cache it for 10 minutes as "not found"?

**Q8.** Two requests await the same future loading `K`. A times out early while B still has budget left. How do you apply timeouts without breaking B?

**Q9.** When `refreshAfterWrite` fails, the cache can keep serving the stale copy. What extra metrics prevent mistaking high hit rate for correctness?

**Q10.** A service has 10 pods, each seeing 50 concurrent same-key misses using per-key synchronous `LoadingCache`. Can you assume the database is called only once system-wide?

**Q11.** Why are eviction tests using `Thread.sleep` flakier than tests using a fake ticker and `cleanUp()`?

**Q12.** If `RemovalListener` callbacks take 500 ms doing network I/O, what risks remain despite asynchronous execution?

### Suggested Answers

1. Without stats enabled, counters do not track real activity; configure stats and verify how API paths are instrumented.
2. Hit rate = `9,000/(9,000+1,000)=90%`; load failure rate = `5/(150+5)≈3.23%`.
3. **No.** `EXPLICIT` is deliberate invalidation; capacity starvation shows up as `SIZE`, rising misses, and capacity pressure.
4. `SIZE` stems from capacity limits; `EXPIRED` from expiration; `REPLACED` is an explicit mapping update, not an automatic eviction.
5. Listeners can run asynchronously, are lost on process crashes, and are detached from DB commits; use outbox/event logs for reliability.
6. **No.** Detection, cleanup, and notification can lag past the entry's logical expiration boundary.
7. **No.** Timeouts do not prove absence; surface errors and apply bounded retries/fallbacks. Negative-cache only confirmed absence.
8. Create a separate derived future for A and call `orTimeout` on it, leaving the loader's shared future untouched.
9. Refresh failures, stale age, version mismatches, source latency/timeouts, and counts of stale-fallback responses.
10. **No.** Per-instance single-flight does not coordinate across 10 pods; multiple pods can load simultaneously.
11. Fake clocks make expiration deterministic and `cleanUp()` runs maintenance synchronously without relying on CI OS thread scheduling.
12. Executor backlogs, rising RAM/wait times, lost notifications on shutdown, masked source errors; and with synchronous listeners, direct cache latency spikes.

## 24. Production Checklist

- [ ] `recordStats()` enabled on Caffeine caches needing measurement, with matching meter bindings.
- [ ] Dashboards use **windowed counter deltas/rates**, never mixing disparate instance uptimes.
- [ ] Hits/misses, loader successes/failures, and actual DB/API QPS are tracked separately.
- [ ] Removals are tracked by **cause**, never mixing `EXPLICIT` into capacity evictions.
- [ ] Listeners stay short, never log sensitive payloads, and never put cache keys in metric labels.
- [ ] Removal/eviction callbacks are never used in place of outboxes or business events.
- [ ] Real timeouts configured for JDBC/HTTP loaders, bounded executors, and cold-cache admission controls.
- [ ] Waiter timeouts/cancellations never break shared loader futures.
- [ ] Retries are bounded; source errors remain separate from verified not-found states.
- [ ] `refreshAfterWrite` enforces source limits and clear freshness/staleness policies.
- [ ] Tests cover hit/miss/load-failure stats and `EXPIRED`/`EXPLICIT`/`SIZE` removal causes.
- [ ] Expiration tests use fake tickers or deterministic controls rather than arbitrary sleeps.
- [ ] Observability covers API p95/p99, loader/source latency, heap/GC, and Redis L2 if present.
- [ ] Runbooks exist distinguishing cache sizing, TTLs, invalidation, source outages, and cold deploys.

**Conclusion:** In **DATA_CACHING**, Caffeine becomes reliably operable only when you observe **hits/misses**, understand **why entries leave**, and handle **loader failures** without turning a source hiccup into a cache stampede. `CacheStats` provides core metrics; `RemovalListener` and `evictionListener` reveal causes; repository/API instrumentation plus timeouts, rate limits, and versioning tie numbers back to business impact. Measure proper windows, test async callbacks thoroughly, and always evaluate correctness, freshness, capacity, and latency together.
