# Asynchronous Loading with AsyncCache and AsyncLoadingCache

> **Module:** DATA_CACHING · **Chapter:** Caffeine

In a Java application, a cache typically speeds up responses on a **cache hit**. The problem appears on a **cache miss**: the request must read from the database, call another API, or build an expensive CPU-bound object. If 100 requests simultaneously ask for a missing key, naive code can trigger 100 identical queries; and if all wait on HTTP threads via `join()`, the server easily exhausts its threads when the source responds slowly.

**Caffeine** provides two key asynchronous abstractions: **`AsyncCache<K,V>`** and **`AsyncLoadingCache<K,V>`**. They represent in-flight loads using `CompletableFuture<V>`, coalesce callers requesting the same key, and integrate with pipelines that do not block waiting threads. However, "asynchronous" **does not turn JDBC into non-blocking I/O**, does not create a distributed lock across multiple JVMs, and does not guarantee newly loaded data stays fresh after a mutation.

In the **DATA_CACHING** module, we design caches to reduce latency and source load while controlling **correctness, freshness, and capacity**. This lesson covers Caffeine APIs, `CompletableFuture` flows, executors, timeouts, TTLs, refresh, cache stampedes, invalidation, Caffeine L1 – Redis L2, Spring Cache, measurement, and repeatable testing.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish synchronous `Cache`/`LoadingCache` from asynchronous `AsyncCache`/`AsyncLoadingCache`.
2. Know when to pass a loader per `AsyncCache.get(key, mappingFunction)` call versus declaring a fixed loader via `buildAsync(loader)`.
3. Use `CompletableFuture` and `CompletionStage` to return results or handle errors **without calling `join()`/`get()` on request paths that must stay non-blocking**.
4. Explain **per-key single-flight within a cache instance** and its limitations across multiple JVMs.
5. Provision executors matched to source characteristics: blocking JDBC, async HTTP, or CPU computation; configure deadlines, bulkheads, and bounded queues.
6. Define behavior when a loader fails, returns `null`, returns nonexistent results, times out, is canceled, or fails a refresh.
7. Protect TTL, `sourceVersion`, generation, and invalidation against **stale fills** from late-completing loads.
8. Safely integrate with Caffeine L1, Redis L2, and Spring Cache, and measure p95/p99, cache hits, source QPS, threads/queues/heap.

## 2. Why Do We Need an Asynchronous Cache API?

With a synchronous cache, code typically looks like:

~~~java
CourseView view = cache.get(key, k -> repository.load(k));
return view;
~~~

If `repository.load(k)` takes 200 ms, the thread calling `cache.get` may have to wait until a value is ready. Caffeine can coalesce loads for the same key, yet waiting requests still tie up threads if they use a blocking API.

With an asynchronous cache:

~~~java
CompletableFuture<CourseView> future = asyncCache.get(
    key,
    (k, executor) ->
        CompletableFuture.supplyAsync(() -> repository.load(k), executor)
);
return future;
~~~

Callers receive a **future** before the load finishes. If the framework supports returning `CompletionStage`/`CompletableFuture` or non-blocking callbacks, the request-handling thread can return to its pool. Once the future completes, the pipeline continues producing the response.

### 2.1. Timeline Flow

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant A as API thread
    participant Cache as AsyncCache
    participant Pool as Loader executor
    participant DB as Source
    C->>A: GET /courses/735
    A->>Cache: get(K, async loader)
    Cache-->>A: CompletableFuture pending
    Note over C,A: Response still pending, thread does not need to block
    Pool->>DB: SELECT course 735
    DB-->>Pool: CourseView v42
    Pool->>Cache: Complete future v42
    Cache-->>A: Callback/completion stage
    A-->>C: HTTP 200 with v42
~~~

The diagram shows that the server can **avoid holding a waiting thread**. It does not mean the HTTP response finishes before the DB replies. The API still waits for the **logical result** or handles a timeout; the difference lies in thread usage and load coalescing.

### 2.2. Async vs. Concurrency vs. Non-Blocking I/O

| Concept | Meaning | Example |
| --- | --- | --- |
| **Asynchronous API** | Function returns a handle to a future result | `CompletableFuture<CourseView>` |
| **Concurrent execution** | Multiple tasks can run overlapped | Loaders running on a thread pool |
| **Non-blocking wait** | Caller thread does not block with `join()/get()` | Compose futures and return |
| **Non-blocking I/O** | I/O uses true async mechanisms in driver/network | Supporting async HTTP/Redis clients |
| **Single-flight** | Multiple same-key lookups share one load | `AsyncCache.get(K, loader)` |

`CompletableFuture.supplyAsync(() -> jdbcQuery())` **still blocks a worker thread while JDBC waits**. It avoids blocking the event-loop/HTTP thread, yet does not eliminate thread, connection pool, and DB costs. True non-blocking I/O requires compatible drivers/protocols, and still requires capping in-flight requests.

## 3. Distinguishing AsyncCache and AsyncLoadingCache

| Property | `AsyncCache<K,V>` | `AsyncLoadingCache<K,V>` |
| --- | --- | --- |
| Created via | `Caffeine.newBuilder().buildAsync()` | `Caffeine.newBuilder().buildAsync(loader)` |
| Knows how to load at creation? | **Not required** | **Yes**, a pre-declared loader |
| How missing values are loaded | `get(key, mappingFunction)` | `get(key)`, using the fixed loader |
| Supports policy-based loader refresh? | Must be organized manually or via fitting abstraction | Suitable for `refreshAfterWrite` and `refresh(key)` per API |
| Return type | `CompletableFuture<V>` | `CompletableFuture<V>` |
| Coalescing scope | Per key within one cache instance | Per key within one cache instance |
| Best fit | Call sites choosing their own loading logic | All keys in the cache share one loading rule |

**Avoid misunderstanding:** `AsyncLoadingCache` is an async cache with a loader, not an "async Redis cache" or a "background worker proactively preloading every key". When nobody requests a key yet, the cache normally does not know it needs loading.

### 3.1. Why Does Choosing the Right Cache Type Matter?

If `course-public` always has one read source and consistent DTO rules, `AsyncLoadingCache` reduces call-site duplication. Conversely, if operations require different loaders depending on request/context, `AsyncCache` lets you pass the mapping function explicitly.

However, if two requests have **different tenants, locales, permissions, or consistency requirements**, they must never share a key just because `courseId` matches. A shared future delivers **the exact same result**, so key and loader contracts must precisely define the sharing scope.

## 4. AsyncCache: Asynchronous Loading at the Call Site

Example service supplying a loader per cache miss:

~~~java
import com.github.benmanes.caffeine.cache.AsyncCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;

public final class CourseAsyncCache {
    private final CourseRepository repository;
    private final ExecutorService loaderPool;
    private final AsyncCache<String, CourseView> cache;

    public CourseAsyncCache(
            CourseRepository repository, ExecutorService loaderPool) {
        this.repository = repository;
        this.loaderPool = loaderPool;
        this.cache = Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .executor(loaderPool)
                .recordStats()
                .buildAsync();
    }

    public CompletableFuture<CourseView> get(String key) {
        return cache.get(key, (k, executor) ->
                CompletableFuture.supplyAsync(
                        () -> repository.loadByCanonicalKey(k), executor));
    }
}
~~~

`CourseRepository` and `CourseView` are hypothetical domain types. This snippet targets Caffeine 3.x API style; verify exact signatures/generics and library version in your project, especially when integrating via Spring Cache.

### 4.1. Why Use the Executor-Receiving Overload?

The `(key, executor)` overload creates an async future using the executor supplied by the cache. Above, `.executor(loaderPool)` is configured, preventing loads from accidentally running on an event loop. Rather than picking ad-hoc executors per request, you have **one controlled place managing loader resources**.

If you use a synchronous overload accepting `Function<K,V>` and call JDBC directly inside it, computation may run on the calling thread depending on the overload/implementation; do not assume the name `AsyncCache` automatically makes every mapping function non-blocking. Expensive loads should explicitly use futures or truly async APIs.

### 4.2. Why Use Canonical Keys?

~~~text
course-public:v3:tenant=17:locale=vi:id=735
~~~

At minimum, consider:

- **Projection/contract version**: public DTO v3 differs from admin DTO v3.
- **Tenant/locale/filters**: requests yielding different outputs need distinct keys.
- **Permission scope**: never lump user-specific results into a shared key.
- **Source consistency**: a request needing `minVersion=43` must not accept an in-flight v42 future as fresh enough just because the key matches.

If a request demands newer data, check version after the future completes and re-read a sufficiently fresh source, or separate routes/cache policies by consistency requirement. **Never trade correctness for load-coalescing rates with wrong cache keys.**

### 4.3. Put Operations and Version Checks

`AsyncCache` can accept application-supplied futures, such as a verified result:

~~~java
cache.put(key, CompletableFuture.completedFuture(verifiedView));
~~~

However, an unconditional `put` **can overwrite** a newer entry when an older loader finishes late; enforce `sourceVersion`/generation conditions at publish time. When atomic compare-and-write or multi-tier coordination is needed, never assume a plain `put` is safe just because a future completed.

## 5. AsyncLoadingCache: Declaring the Loader Once

With a single unified source, code becomes cleaner:

~~~java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

AsyncLoadingCache<String, CourseView> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .executor(loaderPool)
        .recordStats()
        .buildAsync((String key, Executor executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.loadByCanonicalKey(key), executor));

CompletableFuture<CourseView> result =
    cache.get("course-public:v3:tenant=17:locale=vi:id=735");
~~~

Here `buildAsync(loader)` registers shared loading logic. `get(key)` starts the loader when absent or invalid per provider rules; if already loading, other same-key lookups receive the shared future.

### 5.1. Why Does the Loader Receive an Executor?

`AsyncCacheLoader` offers an async loading API accepting key and executor. The executor lets Caffeine pass its configured execution environment; how you use it still decides whether work blocks. With a non-blocking HTTP client returning futures, return the client's future directly instead of wrapping an extra `supplyAsync` layer. With blocking JDBC, dedicate an appropriate pool.

### 5.2. Loaders Relying on Dynamic Context Are Dangerous

Do not let a fixed loader read an HTTP request `ThreadLocal` to determine tenant or permissions. The loader runs on another thread that may lack that context or carry stale context. Encode all representation-affecting parameters in the **canonical key** or pass controlled context into the operation, while enforcing authorization before returning data.

### 5.3. When Using getAll?

Some `AsyncLoadingCache` APIs provide `getAll(keys)` returning a future of multiple values; whether it uses a **true batch loader** or individual loads depends on loader/`asyncLoadAll` support. Never assume `getAll(1000 keys)` makes one DB round-trip if the loader only implements `load(key)`. Measure actual queries and cap batch sizes, concurrency, and keys per request.

### 5.4. Comparing Three Loader Styles

| Approach | Load path | Best fit |
| --- | --- | --- |
| `AsyncCache.get(key, asyncMapping)` | Mapping supplied at call site | Loaders that vary by call site per contract |
| `AsyncLoadingCache.get(key)` | Loader declared on cache | Single projection with unified loading rule |
| Sync `LoadingCache.get(key)` | Caller gets value, may wait | CLIs, small batches, or where blocking threads is acceptable |

Even with `AsyncLoadingCache`, a caller calling `future.join()` on a blocking HTTP thread still risks thread exhaustion. **Async benefits depend on the entire call path, not just the cache class.**

## 6. One Key, Multiple Callers: Single-Flight per Cache Instance

Suppose three requests arrive for the same key K while the source takes 200 ms:

~~~mermaid
sequenceDiagram
    participant R1 as Request A
    participant R2 as Request B
    participant R3 as Request C
    participant Cache as Caffeine AsyncCache
    participant Pool as Loader pool
    participant DB as Database
    R1->>Cache: get(K, loader)
    Cache->>Pool: Initiate one future loading K
    R2->>Cache: get(K, loader)
    Cache-->>R2: Pending future
    R3->>Cache: get(K, loader)
    Cache-->>R3: Pending future
    Pool->>DB: SELECT K
    DB-->>Pool: v42
    Pool->>Cache: Complete future
    Cache-->>R1: v42
    Cache-->>R2: v42
    Cache-->>R3: v42
~~~

This is **request coalescing / single-flight** per key within one cache. It cuts source queries when requests miss concurrently. Keep in mind:

1. **Not a cluster-wide lock.** With 8 JVMs, each has its own Caffeine cache, so 8 same-key loads can still occur.
2. Another key K2 can load in parallel with K1; avoid a global lock across all misses.
3. A shared failed future delivers the same error to multiple callers; never convert it into `NOT_FOUND`.
4. If loaded from a lagging replica, sharing that result reduces QPS but **does not make the value more accurate**.
5. If one caller calls `cancel()` on a shared future, it can affect other callers; isolate per-request deadlines/cancellation from cache futures.

### 6.1. Why getIfPresent Followed by Load and Put Is Not Enough

~~~java
CompletableFuture<CourseView> f = cache.getIfPresent(key);
if (f == null) {
    f = CompletableFuture.supplyAsync(() -> repository.load(key), pool);
    cache.put(key, f);
}
return f;
~~~

This is an **illustrative anti-pattern**: between `getIfPresent` and `put`, multiple threads can all observe a miss and start separate loaders. Use atomic lookup+compute `cache.get(key, mappingFunction)` or a proven single-flight mechanism.

### 6.2. Single-Flight Does Not Bound Total Distinct Keys Loading

If 5,000 distinct keys miss concurrently, 5,000 futures/tasks may be needed even with one loader per key. `maximumSize(20_000)` does not mean "at most 20 concurrent JDBC queries". Add a **source bulkhead/concurrency limit**, bounded queue, and deadlines.

## 7. Designing CompletableFuture End-to-End

A non-blocking endpoint typically executes:

~~~text
HTTP handler
  -> cache.get(key)
  -> thenApply(map/transform)
  -> whenComplete(observe outcome)
  -> complete HTTP response when future finishes
~~~

Conceptual example:

~~~java
public CompletableFuture<CourseResponse> findCourse(
        long tenantId, long courseId, String locale) {
    String key = canonicalKey(tenantId, courseId, locale);
    return asyncCache.get(key)
        .thenApply(view -> CourseResponse.from(view));
}
~~~

Illustrative code assumes `asyncCache` is an `AsyncLoadingCache` and `canonicalKey` is defined. Under Spring MVC, async return types depend on controller/framework support; in reactive stacks, compose `Mono.fromFuture(...)`/appropriate adapters rather than calling `block()` on an event loop.

### 7.1. thenApply vs. thenCompose

~~~java
CompletableFuture<CourseView> course = cache.get(key);

// Synchronous mapping, no nested future:
CompletableFuture<CourseSummary> summary =
    course.thenApply(CourseSummary::from);

// Next step is also asynchronous:
CompletableFuture<CourseDetails> details =
    course.thenCompose(view -> relatedService.loadDetailsAsync(view));
~~~

`thenApply` transforms `V → U`; `thenCompose` flattens `V → CompletionStage<U>`. A common mistake is passing an async function to `thenApply`, yielding `CompletableFuture<CompletableFuture<U>>` and overlooking inner future errors/timing.

### 7.2. Which Thread Runs Callbacks?

A `thenApply` callback without the `Async` suffix may run on the thread completing the future or on the registering thread if already done; never run heavy blocking work inside it. For I/O or substantial CPU work, pick an explicit executor or genuine async APIs.

### 7.3. Never Swallow Exceptions

~~~java
return cache.get(key)
    .whenComplete((value, error) -> {
        if (error != null) {
            metrics.increment("course_load_failed");
        } else {
            metrics.increment("course_load_completed");
        }
    });
~~~

`whenComplete` is suited for observing outcomes; by itself it **does not recover from errors**. For fallbacks or HTTP error mapping, use a purposeful exception-handling stage. Never write `exceptionally(error -> null)` and let null be interpreted as "course does not exist".

## 8. Timeouts and Cancellation: Protect Individual Requests Without Breaking Shared Futures

Suppose the cache is loading K for 500 ms. Request A has a 100 ms deadline, while Request B has 800 ms left. If A directly calls:

~~~java
cache.get(key).orTimeout(100, TimeUnit.MILLISECONDS);
~~~

then `orTimeout` **mutates the `CompletableFuture` instance itself**, which Caffeine may be sharing across callers. When A times out, it can fail the shared future, breaking B and potentially affecting the cached entry.

### 8.1. Create a Separate Future for Request Deadlines

~~~java
CompletableFuture<CourseView> sharedLoad = cache.get(key);

// Derived future: timeout here does not mutate sharedLoad.
CompletableFuture<CourseView> requestResult =
    sharedLoad.thenApply(view -> view)
        .orTimeout(100, TimeUnit.MILLISECONDS);

return requestResult;
~~~

Alternatively use `copy()`/adapters depending on Java version. This isolates only **the waiter's timeout**; timing out does not automatically abort the running JDBC query inside the loader. Enforce query timeouts, HTTP timeouts, or proper cancellation **at the source itself** to prevent hanging tasks.

### 8.2. Do Not Cancel a Shared Future Because One Client Disconnected

~~~text
Client A disconnects
  -> request A ends / derived future cancelled
  -> shared loader K can still serve Client B
~~~

If your framework propagates cancellations automatically, check the integration so it does not accidentally cancel shared cache futures. Conversely, during full shutdown or true loader deadline expiry, controlled cancellation policies may apply while respecting source state and cleanup.

### 8.3. Multi-Layer Deadlines

| Limit | Applied where | Purpose |
| --- | --- | --- |
| **Client/request deadline** | Derived future | Prevent requests hanging indefinitely |
| **Loader deadline** | Source future or I/O operation | Prevent loaders from hanging too long |
| **DB statement/connection timeout** | JDBC/driver/pool | Protect threads and connections |
| **Queue wait limit** | `ThreadPoolExecutor`/bulkhead | Avoid unbounded backlogs |
| **Redis read timeout** | Redis client | Do not stall callers on L2 issues |
| **Retry budget** | Entire pipeline | Prevent retry storms after a miss |

Remaining request time should be propagated across downstream calls; never stack 200 ms timeouts across 5 tiers into an unexpected >1 second request.

## 9. Executor: The Real Foundation of Async Loading

Sending blocking JDBC to `ForkJoinPool.commonPool()` by default competes with CPU tasks and makes backpressure hard to observe. A dedicated loader pool with a **bounded queue** is far easier to manage:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService loaderPool = new ThreadPoolExecutor(
    8,                       // core pool size
    16,                      // max pool size
    30, TimeUnit.SECONDS,    // keep alive
    new ArrayBlockingQueue<>(128),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

These are **illustrative sizes only**; tune against DB connection pools, source capacity, load durations, traffic, and SLOs. `AbortPolicy` rejects tasks when pool/queue are full; convert rejections into controlled overload/fallback responses rather than silently executing loaders on request threads.

### 9.1. Why Can CallerRunsPolicy Be Dangerous?

`CallerRunsPolicy` executes the task directly on the calling thread under overload. If the calling thread is an event loop or HTTP request thread, blocking JDBC work **blocks the very thread async design aimed to protect**. Pick rejection policies knowing the call path, not just to avoid exceptions.

### 9.2. Relationship to the DB Connection Pool

If HikariCP has 10 connections and `loaderPool` allows 200 concurrent JDBC tasks, most tasks queue at the connection pool. Adding threads does not add DB capacity and often worsens p99. Balance them:

~~~text
Max active DB loads <= connection budget and source capacity
Queue length        <= wait acceptable within SLO
Wait time           <= request/source deadline
~~~

### 9.3. Caffeine's Executor Is Not Always All Source Costs

`Caffeine.newBuilder().executor(pool)` sets the executor Caffeine uses for async API work. If your loader calls `CompletableFuture.supplyAsync(..., otherPool)`, work runs on `otherPool`; instrument **the pool actually running the work**, not only the builder's executor.

### 9.4. Intentional Shutdown

On JVM stop, loader pools and DB connections must close cleanly per app lifecycle. Pending futures can fail cleanly; requests need clear error handling. Never create a `newFixedThreadPool` per request, which causes uncontrolled thread growth.

## 10. When a Loader Fails Exceptionally or Returns null

A source read can yield several outcomes:

| Source outcome | Cache meaning | Handling |
| --- | --- | --- |
| Valid DTO returned | Cache positive entry | Validate version/scope, populate cache |
| Confirmed nonexistent | May cache negative sentinel separately | Short TTL, invalidate on CREATE |
| Timeout/503/connection loss | **Transient error**, not NOT_FOUND | Complete future exceptionally, bounded fallback/retry |
| Deserialize/contract error | Cache/source protocol bug | Record metric, never mask as null |
| Loader returns `null` | Not a normal cached value | Distinguish absent clearly; avoid confusing missing/error |
| Permission denied | Principal-specific authorization decision | Never cache globally as nonexistent object |

In Caffeine async loading, futures completing exceptionally or without a valid value do not become durable positive cache entries; Caffeine removes failed load entries per API semantics. Still, verify exact version behavior across `get`/`put`/loaders, as cleanup timing can affect immediate observations. Never build long-lived error caching without a negative-cache policy.

### 10.1. Negative Caches Should Use Explicit Result Types

Instead of returning null for both "missing record" and "source read failed", use:

~~~java
sealed interface LookupResult<T>
    permits LookupFound, LookupNotFound {}

record LookupFound<T>(T value) implements LookupResult<T> {}
record LookupNotFound<T>() implements LookupResult<T> {}
~~~

This Java 17+ example requires real types and serializers in production. Source failures must remain **exceptional completions**, never converted to `LookupNotFound`. Negative entries need separate TTLs and invalidation if the object is later created.

### 10.2. Retries Must Have a Budget

Do not write:

~~~text
catch error:
    return cache.get(key)  # immediate unbounded retry
~~~

A failing loader with all callers retrying immediately creates a worse stampede than the original miss. Retries need max attempts, exponential backoff/jitter where suitable, an overall deadline, and circuit breakers/bulkheads. Never blindly retry 400/403 or validation errors.

## 11. TTL, Expiration, and Refresh with AsyncLoadingCache

Caffeine offers multiple independent policies:

- `expireAfterWrite`: entry invalidates after write/load age per provider semantics.
- `expireAfterAccess`: expiry based on access, which can keep hot keys alive longer.
- `maximumSize`/`maximumWeight`: eviction bounding the working set.
- `refreshAfterWrite`: loading-cache entry becomes **eligible for refresh** after an interval, very different from immediate hard expiry.

### 11.1. Age-Based Refresh Eligibility Example

~~~java
AsyncLoadingCache<String, CourseView> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofSeconds(45))
        .expireAfterWrite(Duration.ofMinutes(2))
        .executor(loaderPool)
        .buildAsync((String key, Executor executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.loadByCanonicalKey(key), executor));
~~~

`refreshAfterWrite` does not provide a default background scheduler scanning every key at second 45. Typically, **an access once the entry is old enough** triggers refresh. During refresh, the cache may keep returning the existing value if permitted by Caffeine policy; once truly expired, reads become misses and wait for a new load. Verify exact version/provider behavior whenever business logic depends on strict timing.

### 11.2. Refresh Is Not Reload-on-Miss

~~~text
Entry absent                     -> fresh load, caller awaits future
Entry present & refresh-eligible -> may return stale entry, trigger refresh
Entry hard-expired               -> stale entry must not be served per policy
~~~

**Calling `cache.get(key)` does not always invoke the loader**; on valid hits, requests avoid touching the source. Conversely, an entry evicted by `maximumSize` misses **before** reaching TTL.

### 11.3. Soft TTL vs. Business Hard Cutoff

Example course metadata envelope:

~~~json
{
  "tenantId": 17,
  "courseId": 735,
  "sourceVersion": 42,
  "loadedAt": "2026-01-12T09:00:00Z",
  "freshUntil": "2026-01-12T09:01:00Z",
  "swrUntil": "2026-01-12T09:01:30Z",
  "hardExpiresAt": "2026-01-12T09:03:00Z",
  "value": {
    "title": "Cache Design"
  }
}
~~~

Business rules may permit **stale-while-revalidate** (SWR) for public data during a short window; `hardExpiresAt` forbids serving past-age values even if the cache still holds a succeeded future. Caffeine `refreshAfterWrite` and `expireAfterWrite` carry provider semantics and do not automatically implement full SWR/SIE policies with permissions, source errors, and these deadlines.

### 11.4. Refresh Failures

When a refresh times out, never reset `loadedAt` or the old value's hard deadline. Some policies/providers keep the old entry on refresh failure; the application must still inspect source age and verify whether stale serving is allowed. Never turn an exception into a fresh TTL for stale data. Past the cutoff, return an error or load a sufficiently fresh source per contract.

### 11.5. Refreshing One Key Can Still Generate Multi-Node Source Load

Across 8 instances, each with its own `AsyncLoadingCache`, key K can be refreshed 8 times once eligible. Measure total loads across JVMs rather than assuming `AsyncLoadingCache` coordinates the whole cluster.

## 12. Caffeine AsyncCache Is Not a Distributed Cache

~~~mermaid
flowchart TD
    C["API request"] --> L1["AsyncLoadingCache L1 inside JVM"]
    L1 -->|"Hit / pending future"| R["Response via CompletionStage"]
    L1 -->|"Miss"| L2["Shared Redis L2"]
    L2 -->|"Hit"| L1
    L2 -->|"Miss"| DB["DB / data source"]
    DB --> L2
~~~

An `AsyncLoadingCache` in JVM A **does not share futures** with JVM B. When Redis L2 also misses, A and B can both query the DB. That is the limit of local single-flight.

### 12.1. L1 Holds Objects, L2 Holds Bytes

| Layer | Characteristics | What to measure |
| --- | --- | --- |
| **Caffeine Async L1** | Local futures and objects, no network GET | Hit/miss, pending loads, heap, GC, executor |
| **Redis L2** | Bytes over network, shared across instances | RTT, serialization, memory, TTL, timeouts |
| **DB/source** | Authoritative data or replica | Source QPS, pool wait, source version/lag |

Even when Redis holds v42, another instance's Caffeine L1 can still hold v41. **Redis DEL does not automatically delete L1 entries**; use invalidation fan-out, backup TTLs, generation/resync, or consistency checks as required.

### 12.2. Do Not Leave Pending Futures Unbounded

An async load that never finishes keeps futures alive and accumulates waiting callers. Protect with source timeouts, queue limits, request deadlines, and monitor **in-flight loads**, not just `maximumSize`. Cache hit ratio does not reveal stuck tasks or blocked connection pools.

### 12.3. Example Loader Combining Redis and DB

~~~text
loadAsync(key):
    return redis.getAsync(key)
      .thenCompose(bytes ->
          if bytes exists and envelopeUsable(bytes):
              return completedFuture(decode(bytes))
          else:
              return loadSourceAsync(key)
                  .thenCompose(value ->
                      safePublishToRedisAsync(key, value)
                        .handle((ignored, cacheError) -> value)))
~~~

This is pseudocode. Real implementations must preserve **sourceVersion, loadedAt, and hard cutoffs**, and must not silently swallow errors when publish/validation is needed for strong consistency. If Redis GET fails, falling back to DB must stay within the **source concurrency budget**; never interpret Redis errors as business "key does not exist".

## 13. Spring Cache and AsyncLoadingCache

`@Cacheable` operates via `CacheManager` and a cache abstraction; it does not automatically turn every method into a Caffeine `AsyncLoadingCache`. In Spring apps, there are two paths:

1. Use the **Caffeine API directly** in a service with explicit loader/`CompletableFuture`, retaining exact Caffeine semantics.
2. Use the **Spring Cache abstraction** if your Spring Framework/CacheManager version supports compatible async retrieval/result adaptation.

### 13.1. Direct Caffeine Inside a Spring Service

~~~java
@Service
public class CourseReadService {
    private final AsyncLoadingCache<String, CourseView> cache;

    public CourseReadService(
            CourseRepository repository, Executor loaderPool) {
        this.cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .executor(loaderPool)
            .buildAsync((String key, Executor executor) ->
                CompletableFuture.supplyAsync(
                    () -> repository.loadByCanonicalKey(key), executor));
    }

    public CompletableFuture<CourseView> findAsync(String key) {
        return cache.get(key);
    }
}
~~~

Assumes `Executor loaderPool` is declared as a proper bean and Caffeine uses a compatible version. Avoid creating a new thread pool per request. If a request has its own deadline, create a **derived future** before applying timeout instead of mutating the shared `cache.get(key)`.

### 13.2. @Cacheable with CompletableFuture

Modern Spring Framework versions (6.1+) support cache-aware adaptation for `CompletableFuture` and certain reactive types when backed by a capable provider. With `CaffeineCacheManager`, async modes such as `setAsyncCacheMode(true)` depend on version and configuration. Verify **Spring Framework, Spring Boot, CacheManager, Cache.retrieve, and `sync=true` semantics** in your real project.

Conceptual example of a future-returning method:

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId",
    sync = true
)
public CompletableFuture<CourseView> findAsync(
        long tenantId, String locale, long courseId) {
    return CompletableFuture.supplyAsync(
        () -> repository.loadPublic(tenantId, courseId, locale),
        loaderPool);
}
~~~

**Do not paste this snippet into an app and assume it uses Caffeine AsyncLoadingCache.** Spring Cache delegates to whichever cache the manager provides; providers vary in async retrieval support. Only **direct Caffeine API usage** or verified custom setup guarantees `buildAsync(loader)` semantics.

### 13.3. Two Pitfalls: Proxies and Transactions

- **Self-invocation:** calling `this.findAsync(...)` from another method in the same bean typically bypasses the `@Cacheable` interceptor under standard Spring proxy mode.
- **Transaction context:** offloading JDBC onto `supplyAsync` threads does not automatically propagate `@Transactional`, persistence contexts, security principals, or request ThreadLocals. Transactions are thread-bound; open proper transaction boundaries inside worker/source services or use transaction-aware async mechanisms. Never trigger JPA lazy-loading outside a transaction and wonder why it fails.

### 13.4. Redis and CompositeCacheManager

When combining Caffeine L1 and Redis L2, a standard `CompositeCacheManager` **picks the first manager owning the named cache**, rather than implementing `L1 miss → L2 hit → fill L1`. Multi-tier pipelines require explicit services/decorators with clear contracts; local async cache is just one piece.

## 14. Late-Arriving Results: Invalidation and Stale Fill

Single-flight and futures do not know if the database changed while the loader was running. Example:

~~~mermaid
sequenceDiagram
    participant R as Reader AsyncLoader A
    participant DB as Primary DB
    participant W as Writer
    participant Cache as Caffeine / Redis
    R->>DB: Load course v41
    Note over R: Future not yet complete
    W->>DB: UPDATE course, COMMIT v42
    W->>Cache: Invalidate / bump generation
    R->>Cache: Complete future with v41
    Note over Cache: Must block v41 from resurrecting after invalidation
~~~

Even if `cache.invalidate(key)` was called, loader A may still hold v41 outside the cache, or a manual `put`/Redis SET pipeline can finish after invalidation. **Never assume an async future completing after a commit is automatically valid.**

### 14.1. Three Distinct Mechanisms

| Problem | Control mechanism | Cannot be replaced by |
| --- | --- | --- |
| Multiple requests loading K together | Per-key single-flight | Long TTL |
| Old loader overwriting newer value | `sourceVersion` + atomic compare-and-set, fencing | Lock owner token alone |
| Old loader writing into **empty key after invalidation** | Generation/epoch or minVersion/fresh source | Comparing only against existing entry |

### 14.2. A Version-Aware Loader Policy

~~~text
asyncLoad(key, requiredMinVersion):
    loaded = readSourceMeetingVersion(key, requiredMinVersion)
    if loaded.version < requiredMinVersion:
        return CONSISTENCY_NOT_SATISFIED
    return loaded

publish(key, loaded, generationAtStart):
    if generationAtStart != currentGeneration(key):
        REJECT_OLD_GENERATION
    else if loaded.version < currentMinimumSourceVersion(key):
        REJECT_STALE_SOURCE
    else:
        atomicConditionalStore(key, loaded)
~~~

This is a design concept, not a built-in Caffeine API. For distributed Redis L2, check-and-write must be atomic at the authoritative store. Inside local Caffeine, separate callbacks can still execute after a key is invalidated; application-level versioning/generations and response policies must be designed explicitly.

### 14.3. Writing Cache Before Commit Can Leak Uncommitted Data

A transaction modifying price/visibility in the DB and pushing the new value into cache before `COMMIT` exposes uncommitted state to other requests. If the DB rolls back, the cache does not roll back automatically. The standard path is **source commit → controlled invalidation/refresh**; for reliable delivery use a transactional outbox. Even post-commit eviction still needs stale-fill protection against loaders that read older snapshots.

## 15. Read Replica Lag and Consistency Under Async Loading

An async loader may read from a lagging read replica:

~~~text
T0: Primary has course version 42.
T1: Writer COMMITs version 43 on primary.
T2: Old Redis/Caffeine entries are invalidated.
T3: Async loader GETs from replica still at v42.
T4: Async cache populates v42 with a fresh 120s TTL.
T5: Replica catches up to v43 1 second later.
~~~

This is not caused by Caffeine using futures. The read source was not fresh enough, and caching **amplified a 1-second replication lag into 120 seconds of staleness**.

### 15.1. Different Consistency Contracts

- **Eventual consistency:** public metadata may allow measured staleness with explicit TTLs and SLOs.
- **Read-your-writes:** after a mutation, the client sends `minSourceVersion=43`; cached or loaded v42 must not satisfy this request.
- **Monotonic reads:** a client that already saw v43 must not revert to v42 on a later read if the contract requires monotonicity.
- **Permissions, inventory/checkout:** critical decisions must read/verify at an authoritative source, never relying on stale cached futures.

### 15.2. Authoritative Read Sources

Read from the primary for requests needing newer versions, or wait up to a bounded timeout for a replica to replay past the commit watermark before falling back. For single objects carrying `sourceVersion`, verify the version; for multi-row queries, one row's version **does not prove a consistent aggregate snapshot**. A perfectly coalesced loader reading a stale source still returns wrong data.

## 16. AsyncCache and Negative Caching

A future returning `null` or failing exceptionally is a poor way to express "confirmed nonexistent object".

~~~text
Source:
  SELECT succeeds, 0 rows            -> CONFIRMED_NOT_FOUND
  DB timeout / Redis unavailable     -> TRANSIENT_ERROR
  Replica has not replayed CREATE    -> POSSIBLY_STALE_SNAPSHOT
  Access denied                      -> AUTHORIZATION_DECISION
~~~

If business logic permits negative caching, use explicit result types and a dedicated negative TTL (e.g., 10 seconds instead of 120 seconds for positive entries). Invalidate negative caches after CREATE/RESTORE; never cache a 403 disguised as 404 in a shared sentinel across users.

### 16.1. Source Errors Must Not Become Negative Cache Hits

Dangerous code:

~~~java
return repository.loadAsync(key)
    .exceptionally(error -> null); // Source error disguised as absent
~~~

Correct behavior: failed futures stay exceptional completions; HTTP/business layers decide retries, overload handling, **bounded** stale-if-error, or errors. Never cache a 503 error as a nonexistent entity.

## 17. Performance: Load Counts, Latency, and Thread Costs

Suppose key K receives `1,200 requests/s` and a DB load takes `100 ms`. Without coalescing, requests landing inside one miss window are roughly:

~~~text
1,200 requests/s × 0.100 s ≈ 120 requests
~~~

This estimates steady arrival rate, ignoring bursts/queuing. An `AsyncCache` can cut **duplicate loaders for K within one JVM**, though callers still await the same future. If the source slows to 500 ms under load, waiter count grows quickly. Across 8 JVMs, local single-flight can still trigger around 8 loads for K if traffic is balanced and L2 also misses.

### 17.1. What Async Improves and What It Does Not

| Metric | Potential improvement | Condition |
| --- | --- | --- |
| HTTP threads blocked waiting | Can drop sharply | Framework genuinely supports async completion |
| Duplicate same-key source loads | Can drop | Use atomic `get`/loader, not separate get/put |
| Database query duration | **Not automatically reduced** | Must optimize queries/indexes/source |
| Redis RTT | **Not automatically reduced** | Depends on L2/driver networking and connection tuning |
| API p99 | Can improve or worsen | Must measure executors/queues/timeouts/GC |
| Heap | May rise due to futures/queues/in-flight state | Bound pending tasks and `maximumSize` |
| Consistency | Not automatically improved | Requires TTL/versioning/invalidation/proper source |

### 17.2. Cost of Futures and Callbacks

Every future/callback allocates metadata, closure references, request context, and dependent stages. If 50,000 requests await one loader and each attaches multiple stages, memory consumption rises noticeably. Measure allocations, pending stages, request concurrency, queues, and heap—not just Caffeine cache size.

## 18. Metrics to Collect

| Logical metric | Grouping/units | Question answered |
| --- | --- | --- |
| `caffeine_lookup_total` | hit/miss per cache | How many requests avoided loads? |
| `caffeine_load_total` | success/failure per cache | Are sources failing or retrying? |
| `caffeine_load_duration_seconds` | p50/p95/p99 | How long does one loader take? |
| `async_inflight_keys` | Count of unique loading keys | Are many distinct keys missing concurrently? |
| `async_waiters_total` | Count of waiting callers | Is one hot key piling up waiters? |
| `async_coalesced_total` | Count of shared loader hits | Is single-flight helping? |
| `loader_executor_active_threads` | Thread count | Is the pool saturated? |
| `loader_executor_queue_depth` | Queue length | Is a backlog forming? |
| `loader_rejected_total` | Count | Are source loads rejected due to overload? |
| `request_timeout_total` | Count per endpoint | Are user deadlines realistic? |
| `source_db_reads_total` | QPS/primary/replica | Did duplicate loads drop? |
| `redis_get_duration_seconds` | p95/p99/timeouts | Is L2 a bottleneck? |
| `stale_fill_rejected_total` | Count | Are stale loaders arriving post-mutation? |
| `cache_eviction_total` | size/TTL where cause exists | How are memory and TTL behaving? |
| `jvm_gc_pause_seconds` | p95/p99 GC | Are heap/futures hurting GC? |
| `api_request_duration_seconds` | p50/p95/p99 and errors | Are users actually seeing gains? |

Metric names are illustrative. Caffeine `recordStats()` plus Micrometer/JFR/OpenTelemetry cover part of this, but **do not automatically track waiter counts, in-flight futures, or timeout reasons**. Those require custom instrumentation. Never place raw cache keys/user IDs/tokens in high-cardinality labels; use sampled traces with masking for hot-key debugging.

### 18.1. Measuring Latency at the Right Layer

~~~text
request_duration
  = time from HTTP entry to response completion

cache_hit_latency
  = lookup + mapping/serialization if any

loader_duration
  = from starting real source load to completion

queue_wait
  = time a task waits in the executor queue
~~~

Never sum individual component p99s to estimate API p99; measure end-to-end under representative concurrency and arrival patterns. Returning a future immediately **does not mean response latency is 0**.

## 19. Testing AsyncCache with Controllable Futures

To verify single-flight, use an incomplete `CompletableFuture` and have multiple lookups call `get` rather than relying on `Thread.sleep()`.

### 19.1. Unit Test for Per-Key Single-Flight

~~~java
import com.github.benmanes.caffeine.cache.AsyncCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

@Test
void manyLookupsShareOneLoadForSameKey() {
    AsyncCache<String, String> cache = Caffeine.newBuilder().buildAsync();
    AtomicInteger loadCalls = new AtomicInteger();
    CompletableFuture<String> gate = new CompletableFuture<>();

    List<CompletableFuture<String>> pending =
        IntStream.range(0, 100)
            .mapToObj(i -> cache.get("K", (key, executor) -> {
                loadCalls.incrementAndGet();
                return gate;
            }))
            .toList();

    assertEquals(1, loadCalls.get());
    assertTrue(pending.stream().noneMatch(CompletableFuture::isDone));

    gate.complete("v42");
    CompletableFuture.allOf(
        pending.toArray(new CompletableFuture<?>[0])).join();
    assertTrue(pending.stream().allMatch(f -> f.join().equals("v42")));
}
~~~

This tests multiple lookups while **a load remains pending**, not a microsecond-simultaneous 100-thread race stress test. It proves the app does not start 100 loaders for the same key in this scenario. Add multi-threaded barrier tests for real concurrency and tests verifying distinct keys still load in parallel.

### 19.2. Testing That Caller Timeouts Do Not Break Shared Futures

~~~text
SETUP:
  Loader K returns a pending future.
  Request A waits at most 20 ms via a derived stage.
  Request B waits at most 200 ms via a derived stage.

ASSERT:
  A times out at A's deadline.
  Shared loader K stays pending, not completed exceptionally by A.
  Complete loader with v42 after 50 ms.
  B receives v42.
  Cache retains value per policy.
~~~

Never call `orTimeout()` directly on the original future in production; if tested, write a negative test proving failure leaks to B to catch the anti-pattern. Use controllable clocks/latches or schedulers rather than tight sleeps.

### 19.3. Error and Concurrency Test Matrix

| Case | Setup | Expected |
| --- | --- | --- |
| Already completed hit | K has v42 | Source not called; valid future completes |
| Pending same-key lookups | 100 GET K before loader finishes | One loader in the same cache instance |
| Two independent keys | K1/K2 miss together | No global lock blocking them needlessly |
| Loader exceptional completion | DB timeout | Waiters receive error; cache does not store as NOT_FOUND |
| Source returns no rows | Confirmed absent | Dedicated negative policy, not mixed with timeout |
| Caller timeout | A short deadline, B long | A does not mutate shared future for B |
| Caller cancellation | A disconnects | B still gets result if loader remains useful |
| Executor queue full | Bounded pool saturated | Clear rejection/backpressure; event loop never blocked |
| JDBC thread blocking | Source holds connection 300 ms | Measure pool wait and active thread counts |
| Refresh eligible | Entry reaches refresh threshold | Refreshes per API; hard cutoff respected |
| Refresh failure | Transient source error | Does not extend old value indefinitely |
| Async stale fill | Loader A v41, writer commits v42/evicts | Do not publish/serve v41 violating freshness SLO |
| Replica lag | Replica v41, primary v42 | Request with minVersion=42 rejects v41 |
| Redis L2 outage | Local miss, L2 unavailable | DB bulkhead/deadline engages |
| Multi-instance burst | 8 JVMs miss key K together | Local coalescing is not mistaken for distributed lock |
| Tenant mismatch | Two tenants share course ID | Never merge futures or mis-scope cache |
| Spring proxy call | Self-invocation in same bean | Test catches bypassed interceptor |
| Transaction context | Async worker reads JPA off request thread | Proper transaction exists or error is caught |
| JVM shutdown | Loader pool closes with pending work | Futures/HTTP fail cleanly and clean up |
| High volume of unique keys | 10,000 keys miss | Source QPS and memory/pool stay within limits |

### 19.4. Integration Testing with Real Providers

With Caffeine L1 + Redis L2 + PostgreSQL, mocking repositories alone misses network races, Redis timeouts, replica lag, and source transactions. Use an integration environment with two independent connections and barriers to inject mutations **between** the loader reading a version and future completion, then inspect the cache post-invalidation.

## 20. Case Study Exercise

An online learning platform runs:

- 8 Spring Boot instances, each with Caffeine L1.
- Shared Redis L2; PostgreSQL primary takes updates, replica serves most cache misses.
- `GET /courses/735` receives **1,200 requests/second**.
- Each source load takes ~**100 ms**, occasionally spiking to 450 ms.
- `CourseView` currently uses synchronous `LoadingCache` over JDBC.
- The team wants to switch to `AsyncLoadingCache` keeping a 120-second TTL.
- After an admin edits a course, primary commits v43 while replica lags on v42 for 1.5 seconds.
- Some clients require **read-your-writes**, needing at least v43.

The team proposes:

1. Use `Caffeine.newBuilder().buildAsync(key -> repository.load(key))` and immediately call `join()` in the controller.
2. Run all JDBC loaders on the common pool.
3. Apply `orTimeout(100ms)` directly on `cache.get(key)`.
4. Assume local async guarantees one loader across all 8 JVMs.
5. On Redis miss, read the replica and put unconditionally.
6. Measure only hit ratio before and after.

**Questions:**

1. Does switching to async and calling `join()` in the controller avoid blocking threads?
2. At `1,200 req/s` and `100 ms`, roughly how many requests land in one miss window without coalescing?
3. Should you pick `AsyncCache` or `AsyncLoadingCache` for this fixed projection? Why?
4. Why do blocking JDBC calls need a dedicated executor, bulkhead, and DB connection pool budget?
5. How can calling `orTimeout()` directly on the cache future propagate errors to other requests?
6. Across 8 JVMs, roughly how many same-key loads can still occur despite per-JVM single-flight?
7. Why can reading v42 from a replica keep stale data in cache for the full new TTL after v43 commits?
8. How should you design `minSourceVersion=43` handling and version/generation fencing?
9. Propose at least six metrics and five tests to validate performance and correctness.

### 20.1. Suggested Answers

**1.** No. Calling `join()` on the request thread still blocks it; async APIs only help when the framework composes/completes the response via futures without tying up threads.

**2.** Roughly `1,200 × 0.1 = 120 requests`; if the source slows to 450 ms, around `1,200 × 0.45 = 540 requests` in a similar window, excluding bursts/queuing.

**3.** `AsyncLoadingCache` fits when all keys of a projection share one loader; `AsyncCache` fits when passing mappings per call site. Both return `CompletableFuture`.

**4.** Blocking JDBC still holds worker threads and DB connections; the common pool makes load control hard; monitor queues/active threads, cap concurrency, set timeouts, and handle rejections.

**5.** `orTimeout` mutates the shared future itself; A hitting its deadline causes B to fail. Use a derived future/copy for per-caller deadlines.

**6.** Local single-flight reduces it to roughly **one loader per JVM** for concurrent misses, so 8 JVMs can still issue ~8 loaders. If Redis L2 hits, DB may be avoided; eliminating multi-JVM loads requires distributed coordination.

**7.** After eviction, the async loader reads v42 from the replica and SETs v42 with a 120-second TTL, stretching a 1.5-second replication lag into prolonged staleness. Query the primary or a replica verified at the commit watermark/`minVersion`.

**8.** For requests needing v43, verify cache hits and loader results meet v43; select a sufficiently fresh source and publish only if generation/current minimum version allows. CAS comparing only against an existing key fails when the key was just evicted and absent.

**9.** Measure local/cache hit/miss, source loads started/coalesced, inflight keys, waiter count, executor active/queue/rejections, DB QPS/pool wait, HTTP p95/p99, Redis RTT, timeouts, stale-fill rejects, and `sourceVersion` lag. Test same-key single-flight, shared-future timeout, executor saturation, multi-JVM, replica lag, stale fills, negative caching, and transaction context.

## 21. Pre-Use Checklist for Async Loading

~~~text
Does the cache use a fixed loader (AsyncLoadingCache) or per-call (AsyncCache)?
Has blocking join/get been removed from request paths?
For JDBC, is there a dedicated executor and real DB timeout?
Are executor queue, max threads, and rejection policy bounded?
Do thenApply/whenComplete callbacks avoid blocking event loops?
Is thenCompose used properly for nested futures?
Do callers avoid calling orTimeout/cancel directly on shared futures?
Are request deadlines separated from source/Redis/queue deadlines?
Do keys cover tenant, locale, projection, permissions, and schema version?
Are only callers with matching freshness requirements coalesced?
Are single-key loads atomic, avoiding separate getIfPresent + put?
Do unique in-flight keys respect the source concurrency budget?
Do errors/timeouts stay exceptional completions rather than becoming NOT_FOUND?
Do negative sentinels have separate TTLs and CREATE invalidation?
Is refreshAfterWrite understood as eligibility, not a hard cron?
Do soft/hard TTLs and stale-if-error enforce hard cutoffs from loadedAt?
Do replica loaders satisfy the request's minVersion/commit watermark?
Can slow loaders finish after invalidation/DB commit?
Does conditional put/generation block stale fills even on empty keys?
Are Spring @Cacheable proxies and async cache managers verified?
Is transaction/JPA context preserved or re-established across threads?
Is Caffeine L1 invalidated when Redis L2 changes?
During Redis outages, do source loads have bulkheads/circuit breakers?
Do metrics cover loader latency, waiters, executor queues, GC, and HTTP p99?
Have async exceptions, cancellation, concurrency, crashes, and rollbacks been tested?
During JVM shutdown, how are in-flight futures and executors drained?
~~~

**Remember:** `AsyncCache` accepts a loader at the call site; `AsyncLoadingCache` holds a cache-wide loader suited for unified loading and refresh rules. Both use `CompletableFuture` to organize asynchronous loading and **coalesce same-key requests within a JVM**. Yet to make a system truly fast and correct, you must **not block callers**, bound executors and sources, isolate per-request timeouts from shared futures, separate errors from NOT_FOUND, and protect versions/invalidations when loaders finish late. Asynchrony is purely **an execution mechanism**; freshness, source load, and consistency remain contracts that must be designed and measured.
