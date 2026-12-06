# Managing Executors and Resources for Asynchronous Tasks

> **Chapter:** Caffeine  
> **Module:** DATA_CACHING

A Java/Spring Boot service uses **Caffeine `AsyncLoadingCache`** to load products from a database. Normally, cache hits are high and endpoints respond quickly. After an invalidation wave or new deployment, thousands of keys miss simultaneously. Loaders spawn large numbers of `CompletableFuture` instances, the source thread pool saturates, queues grow, the JDBC connection pool drains, and requests time out. Switching from a synchronous to an asynchronous API **does not magically add processing capacity**: without executor management, only the bottleneck location moves.

**Executors** govern which tasks run, how many run or wait, which work gets rejected, and how shutdown unfolds. With Caffeine, distinguish **the cache's internal executor**, **the loader execution pool**, **HTTP/RPC request threads**, and **data-source connection pools**. They can share a pool or live in separate pools, each option carrying distinct costs and failure modes.

This lesson belongs to the **DATA_CACHING** module: learning to design caches that reduce latency and source load while preserving correctness, freshness, and capacity; practicing cache keys, TTLs, eviction, invalidation, cache stampede defense, and distributed caching; and applying Caffeine, Redis, and Spring Cache with operational measurement. In the **Caffeine** chapter, the focus is designing, measuring, and managing **asynchronous cache tasks** so hit-rate gains are never traded away for unbounded queues, deadlocks, or source overload.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **synchronous loading**, **asynchronous loading**, **executor handoff**, and **truly non-blocking I/O**.
2. Explain the roles of the executor passed to Caffeine, the executor running loaders, and request/Redis/JDBC threads.
3. Configure `ThreadPoolExecutor` with **thread counts, bounded queues, rejection policies, thread naming, and shutdown**.
4. Use `AsyncLoadingCache` and `CompletableFuture` properly without blocking event loops or accidentally canceling shared futures.
5. Control concurrency across distinct keys; understand why **one loader per key** does not stop overall source overload.
6. Distinguish **caller deadlines**, **queue wait**, **source timeouts**, **refresh timeouts**, and **cancellation**.
7. Spot starvation, deadlocks, queue buildup, retry storms, and stale repopulation.
8. Measure active threads, queue depth, task rejections, pending loads, GC/CPU, and p95/p99, and test failure states.

## 2. Four Places Work Happens on a Read Path

~~~mermaid
flowchart LR
    R[HTTP / RPC request thread] --> A[Caffeine AsyncLoadingCache]
    A -->|Cache hit| V[Available future / value]
    A -->|Cache miss| E[Executor running loader]
    E --> S[Database / Redis / API client]
    S --> C[Complete CompletableFuture]
    C --> A
    C --> R
    A -. Maintenance / refresh scheduling .-> M[Cache executor / maintenance]
~~~

An application can span several distinct pools:

| Pool/component | Work performed | Risk when saturated |
| --- | --- | --- |
| **HTTP request workers / event loop** | Accept requests, build responses, orchestrate flow | Requests stall; blocked event loops stall many connections |
| **Caffeine cache executor** | Async cache tasks/maintenance/refresh per cache config | Cache work slows or fails execution; depends on executor usage and Caffeine API |
| **Application loader executor** | `repository.load` code, remote API calls, mapping/serialization | Queues grow, tasks reject, long source wait times |
| **JDBC connection pool / HTTP client pool** | Actual resources talking to sources | Threads stall waiting for permits/connections even if loader pool has idle threads |

**Distinguish ownership:** Caffeine uses a builder `Executor` for async operations per API and config. Loaders may **use the executor passed into the callback** or **explicitly pick a separate executor**. Never assume writing `buildAsync(...)` automatically puts every `repository.load(...)` on your intended pool.

## 3. Where Do Synchronous and Asynchronous Differ?

### 3.1. Synchronous — Caller Executes or Awaits the Load

~~~java
Cache<ProductKey, ProductDto> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .build();

ProductDto product = cache.get(key, repository::load);
~~~

On a miss, the mapping function runs synchronously and callers may block until loading completes. Caffeine coordinates per-key loading; sibling same-key requests wait.

### 3.2. Asynchronous — Caller Receives a Future

~~~java
AsyncLoadingCache<ProductKey, ProductDto> asyncCache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.load(key), executor));

CompletableFuture<ProductDto> future = asyncCache.get(key);
~~~

Here `get(key)` returns `CompletableFuture<ProductDto>` so callers can compose asynchronously or attach callbacks. **Yet `repository.load` remains a blocking call**, merely offloaded onto another thread via `supplyAsync`. If that pool has 8 threads and all 8 stall on I/O, at most 8 loads run inside that pool.

### 3.3. Truly Non-Blocking I/O

If the database/API client exposes a non-blocking API returning a future:

~~~java
.buildAsync((key, executor) ->
    reactiveOrAsyncRepository.loadAsFuture(key));
~~~

This **may** avoid tying up a thread during network waits, depending on the library/driver. Even so, completion callbacks, decoding, validation, and cache population still require appropriate CPU/executors. Never conclude "async = uses zero threads".

### Key Takeaway

**Async is a work-completion model, not a throughput guarantee.** Throughput remains bounded by CPU, network, database connections, quotas, concurrency, and source throttling.

## 4. The Default Executor and Why Not to Depend on It Blindly

In many Caffeine setups, the default executor for async operations is **`ForkJoinPool.commonPool()`**. That resource is **shared across the JVM** with other application code and libraries using the common pool.

A common path:

~~~java
AsyncLoadingCache<Key, Value> cache =
    Caffeine.newBuilder()
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> blockingJdbcRead(key), executor));
~~~

If Caffeine passes the common pool and the loader executes **blocking JDBC**, shared worker threads get tied up for long stretches. That contention starves unrelated async tasks across the JVM.

### When Can `commonPool` Be Reasonable?

- Short, primarily CPU-bound calculations with moderate, benchmarked workloads.
- Internal tasks that never hold connections or locks for long.
- No latency-isolation requirements between caching and other JVM tasks.

### When Should You Configure a Dedicated Pool?

- Loaders call **blocking JDBC, Redis, HTTP**, or variable-latency I/O.
- Batch cache misses can spawn many concurrent loads.
- The app runs event loops, HTTP worker pools, or critical tasks needing isolation.
- You need isolated tracking of **active tasks, queues, and rejections** for cache loads.
- You need a **shutdown policy** so threads/resources do not linger on app exit.

**Do not automatically label `ForkJoinPool.commonPool` a bug.** The mistake is running unsuitable or unthrottled blocking work on a shared pool. Dedicate a pool whenever isolation, resource caps, and metrics justify it.

## 5. Who Owns the Executor? Two Configuration Patterns

### Pattern A — Using the Executor Passed by Caffeine into the Loader

~~~java
ExecutorService cacheExecutor = Executors.newFixedThreadPool(8);

AsyncLoadingCache<ProductKey, ProductDto> cache =
    Caffeine.newBuilder()
        .executor(cacheExecutor)
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.load(key), executor));
~~~

`.executor(cacheExecutor)` sets the executor Caffeine uses for async API work; the callback uses that `executor` parameter to offload source loads. **Pro:** simple, one visible pool. **Con:** blocking loaders can contend for threads with cache/refresh/maintenance tasks sharing the same executor.

### Pattern B — Separating Loader Executor and Maintenance Executor

~~~java
ExecutorService maintenanceExecutor =
    Executors.newSingleThreadExecutor();

ExecutorService ioLoaderExecutor =
    Executors.newFixedThreadPool(8);

AsyncLoadingCache<ProductKey, ProductDto> cache =
    Caffeine.newBuilder()
        .executor(maintenanceExecutor)
        .buildAsync((key, ignoredExecutor) ->
            CompletableFuture.supplyAsync(
                () -> repository.load(key), ioLoaderExecutor));
~~~

The callback intentionally **ignores** `ignoredExecutor` and uses a dedicated pool for blocking source calls, clarifying ownership boundaries. Note that standard `newFixedThreadPool` uses an unbounded queue in Java, so **this snippet is not yet production-safe** if misses are uncapped.

**Behavior note:** not every Caffeine internal task dispatches identically across all APIs/versions; the builder executor is not a general-purpose app scheduler. Verify against **the actual execution paths used** (async load, refresh, maintenance) and observe the pools rather than assuming all cache work stays on one pool.

## 6. Estimating Concurrent Loads with Little's Law

Under growing load, a helpful back-of-the-envelope formula is:

\[
L \approx \lambda W
\]

Where:

- `L` is the number of tasks in the system (running **plus waiting**, in steady state).
- `\lambda` is the average arrival rate of load tasks per second.
- `W` is the average time a task spends in the system (seconds).

**Hypothetical example:** 400 distinct keys miss per second, each source load averages 250 ms, ignoring queue wait:

\[
L \approx 400\times0.25=100
\]

Roughly **100 concurrent loads need progress** at once. An 8-thread pool cannot execute 100 blocking JDBC calls concurrently; most sit in the queue, lengthening completion times. If the source slows from 250 ms to 1 second, backlogs explode.

### Simple Capacity Calculation

Suppose 8 worker threads, each blocking load averaging 200 ms with no other bottleneck:

\[
\text{Theoretical max throughput}
\approx\frac{8}{0.2}=40\ \text{loads/s}
\]

If 100 **distinct keys** continuously require loading every second, the pool cannot keep the queue stable. The figure 40 loads/s is an **ideal upper-bound model**, not a guarantee; JDBC pools, DB throughput, CPU mapping, retries, and tail latency distributions can push real throughput much lower.

**Crucial point:** cache miss requests do not necessarily equal source loads: **same-key** requests can coalesce via single-flight, whereas **distinct keys** each consume load budget.

## 7. ThreadPoolExecutor: Configuring Bounded Queues

Control pool resources explicitly with:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

static ThreadPoolExecutor newBoundedCacheLoaderPool() {
    AtomicInteger threadId = new AtomicInteger();
    ThreadFactory namedThreads = task -> {
        Thread thread = new Thread(
            task, "cache-loader-io-" + threadId.incrementAndGet());
        thread.setDaemon(false); // Lifecycle-managed shutdown.
        return thread;
    };

    return new ThreadPoolExecutor(
        4,                       // corePoolSize
        8,                       // maximumPoolSize
        30, TimeUnit.SECONDS,    // keepAliveTime for workers above core
        new ArrayBlockingQueue<>(64),
        namedThreads,
        new ThreadPoolExecutor.AbortPolicy()
    );
}
~~~

Values **4/8 threads, queue 64** are purely illustrative. In standard `ThreadPoolExecutor`, tasks enter the queue once core threads are busy and only scale from core to maximum once the queue fills. Thus `core=4,max=8` **does not mean 8 threads always run before queuing**.

### Why Do Bounded Queues Matter?

When the source slows down, every miss creates a `Runnable`/`CompletableFuture` holding references to keys, contexts, and payloads. With an unbounded queue:

~~~text
8 threads blocked on I/O
10,000 queued tasks
 each task retaining keys, callbacks, references ...

=> memory grows, request deadlines expire while stale tasks keep running
   => cache populates late, potentially with outdated snapshots
~~~

Bounded queues force the system to **make explicit overload decisions**—reject, shed traffic, restrict key groups, or fall back—instead of silently accepting infinite work.

### Why Use AbortPolicy?

`AbortPolicy` throws `RejectedExecutionException` when pool/queue are saturated or shut down. That produces an explicit pressure signal you can translate into proper HTTP errors or controlled fallbacks. Never catch it and return `ABSENT`—the source **was never queried**, so absence is unknown.

`CallerRunsPolicy` can execute blocking source loads right on the calling thread—including **event-loop threads**—destroying async non-blocking behavior and spiking tail latency. Use it only when you fully understand and accept blocking the caller.

## 8. Combining a Bounded Executor with AsyncLoadingCache

Define clear key and result semantics:

~~~java
record ProductKey(String tenantId, long productId) {}

sealed interface ProductLookup
        permits ProductLookup.Found, ProductLookup.Absent {
    record Found(ProductDto value) implements ProductLookup {}
    record Absent() implements ProductLookup {}
}
~~~

`Absent` means the query **succeeded and found no record**; database timeouts or pool rejections must remain **failures**, never `Absent`.

Spring bean example (assuming standard annotations, Caffeine, and concurrency imports):

~~~java
@Configuration
class ProductCacheConfig {
    @Bean(name = "productCacheIoPool", destroyMethod = "shutdown")
    ThreadPoolExecutor productCacheIoPool() {
        return newBoundedCacheLoaderPool();
    }

    @Bean(name = "cacheMaintenancePool", destroyMethod = "shutdown")
    ExecutorService cacheMaintenancePool() {
        return Executors.newSingleThreadExecutor(
            r -> new Thread(r, "cache-maintenance"));
    }

    @Bean
    AsyncLoadingCache<ProductKey, ProductLookup> productLookupCache(
            ProductRepository repository,
            @Qualifier("productCacheIoPool") ThreadPoolExecutor ioPool,
            @Qualifier("cacheMaintenancePool") ExecutorService maintenance) {

        return Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .executor(maintenance)
            .recordStats()
            .buildAsync((key, ignoredExecutor) ->
                CompletableFuture.supplyAsync(
                    () -> repository.lookup(key), ioPool));
    }
}
~~~

**Limitations of this sample:**

1. `ProductRepository`/DTO are illustrative; the repository enforces its **own source timeouts**.
2. Bounded `ioPool` can throw `RejectedExecutionException` immediately at dispatch; call sites must handle errors cleanly without dropping responses.
3. `maintenance` also needs lifecycle management. A single thread is illustrative and not guaranteed sufficient for every cache workload.
4. Caffeine `maximumSize` bounds **entry count**, not incoming request rates, queued waiters, or memory of pending source tasks.
5. Bean methods and qualifiers illustrate Spring wiring; verify qualifier names and lifecycles in real apps.
6. Only one JVM holds this pool; 20 pods with identical configs can fire far more concurrent loads than a shared source budget allows.

### Why Not Share One Executor Across the Whole Application?

If blocking loaders share one executor with maintenance, HTTP, or unrelated logic, a cache-miss storm starves unrelated features. Separate pools isolate risk and enforce quotas, though **too many tiny pools** add thread overhead, context switching, and reduce capacity sharing. Base pool splits on workload and metrics.

## 9. Tracing an AsyncLoadingCache.get Execution

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant K as AsyncLoadingCache
    participant Q as Bounded loader executor
    participant S as Source
    R->>K: get(ProductKey)
    alt Valid cached future/value exists
        K-->>R: Existing CompletableFuture
    else Miss requires load
        K->>Q: Submit loader task
        alt Executor accepts
            K-->>R: Pending CompletableFuture
            Q->>S: repository.lookup
            S-->>Q: Found/Absent or error
            Q->>K: Complete future
        else Executor rejects
            Q-->>K: RejectedExecutionException
            K-->>R: Failure requiring handling
        end
    end
~~~

**Per-key atomicity:** overlapping `get(key)` calls share one loading flight (single-flight within the cache instance) rather than dispatching redundant loaders. However, once a loader fails fast or an entry drops, requests arriving **after completion** can initiate new loads. That is why **async cache is not a circuit breaker**.

**Never assume identical rules across every Caffeine API:** `AsyncCache.get(key, asyncMappingFunction)`, `AsyncLoadingCache.get(key)`, and `LoadingCache.get(key)` have different callback signatures; check exact version signatures instead of mixing synchronous functions with future-returning functions.

## 10. Cost of Post-Completion Callbacks

Many developers count threads running `repository.lookup` while forgetting callbacks:

~~~java
cache.get(key)
    .thenApply(this::validate)
    .thenApply(this::mapToResponse)
    .thenAccept(this::recordResult);
~~~

`thenApply`/`thenAccept` stages **without the `Async` suffix** can run on the thread completing the future (or the registering thread if already complete). Heavy JSON serialization, Redis calls, or blocking I/O inside those callbacks keeps loader worker threads occupied after the DB has already responded.

Alternative:

~~~java
cache.get(key)
    .thenApplyAsync(this::expensiveMapping, cpuExecutor)
    .thenAccept(this::recordResult);
~~~

`thenApplyAsync` offloads mapping onto a designated executor. Yet it adds task/queue hops; for trivial mappings, switching threads per stage raises **CPU/context-switching overhead**. Dedicate a CPU executor only when profiling shows a real bottleneck, not blindly on every stage.

### Callbacks Can Block Event Loops

If a reactive/event-loop framework calls `join()` or `get()` on a future, the event loop blocks. Even a plain `thenApply` callback can run on a network client's event-loop thread if that thread completed the future; never place blocking logic in callbacks lacking explicit executor control.

Rule: **never block event-loop threads**, keep CPU-heavy work off sensitive threads, and avoid pointless executor hops.

## 11. Refresh and Maintenance Are Not the Same as Initial Loading

Caffeine supports `refreshAfterWrite` on caches with loaders:

~~~java
AsyncLoadingCache<ProductKey, ProductLookup> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofMinutes(2))
        .expireAfterWrite(Duration.ofMinutes(10))
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.lookup(key), executor));
~~~

Refresh tasks execute through the cache's API/loader/executor. Unlike expiration:

- `refreshAfterWrite(2m)` makes entries **refresh-eligible** after 2 minutes since write; it **does not guarantee automatic refresh at minute 2** without a request or explicit trigger.
- During refresh, stale copies can keep serving readers per loading-cache semantics.
- On refresh success, the cache replaces the entry per policy.
- On refresh failure, the cache normally **keeps the old value and logs/records the error** instead of storing an exception as a value.
- `expireAfterWrite(10m)` enforces expiration separately; **refresh never replaces hard freshness contracts**.

### Why Must Refresh Executors Be Monitored?

Batch warming 10,000 keys at the same write time causes many keys to hit refresh eligibility together. Those refresh jobs compete with live cache misses for source capacity. Sharing an executor without limits lets background refreshes delay critical user misses.

Mitigations: controlled TTL/refresh jitter, refresh rate limits, priority/quotas per job class, concurrent load caps, and tracking **refresh attempts/failures** separately from cold loads. Never write an unbounded cron scanning the entire cache unless strictly justified.

## 12. TTL Is Not a Loader Timeout

A common bug:

~~~java
Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofSeconds(30))
    .buildAsync((key, executor) ->
        CompletableFuture.supplyAsync(
            () -> repository.lookup(key), executor));
~~~

A developer assumes "after 30 seconds the source load aborts." **Wrong:** TTL governs cached entry lifetime, **not JDBC/HTTP call deadlines**. A stalled loader can hold source threads and waiting futures indefinitely without explicit source timeouts.

Design **multiple independent clocks**:

| Clock | Scope | When expired |
| --- | --- | --- |
| **Queue wait budget** | Task waiting before execution | Reject/drop unneeded tasks if supported |
| **Source I/O timeout** | Actual JDBC/HTTP/API call | Source call fails per client semantics |
| **Caller deadline** | Individual HTTP/RPC request | Caller stops waiting; does not auto-cancel shared future |
| **Refresh/load watchdog** | Shared cache loading task | Controlled termination/cleanup; prevent immortal futures |
| **Entry TTL** | Cached value validity | Miss or refresh per policy |
| **Freshness hard deadline** | Permitted source snapshot age | Stop serving as fresh even if cache key exists |

**Distinction:** `CompletableFuture.orTimeout(...)` completes the future exceptionally without guaranteeing underlying blocking driver I/O terminates. Nor should one caller's timeout be applied directly onto a shared future awaited by other followers.

## 13. Caller Timeouts Differ from Shared-Future Timeouts

Suppose A and B both read `product:42`. A has 100 ms left in its HTTP deadline, B has 1 second; the source takes 300 ms:

~~~text
t=0ms      A calls cache.get(K) -> shared future F.
t=10ms     B calls cache.get(K) -> same F.
t=100ms    A hits deadline, stops waiting, returns timeout.
t=300ms    F finishes cleanly, B receives value.
~~~

If A calls:

~~~java
cache.get(key).orTimeout(100, TimeUnit.MILLISECONDS);
~~~

it mutates **the shared `CompletableFuture` itself**, causing B to fail too. If A calls `cancel(true)` upon client disconnect, B loses its result as well. **Never assume one caller owns a shared future.**

### Creating Isolated Completion Views per Caller

A Java **future wrapper** that leaves the shared future untouched:

~~~java
import java.time.Duration;
import java.util.concurrent.*;

static <T> CompletableFuture<T> withCallerTimeout(
        CompletableFuture<T> shared,
        Duration deadline,
        ScheduledExecutorService scheduler) {

    CompletableFuture<T> caller = new CompletableFuture<>();

    ScheduledFuture<?> alarm = scheduler.schedule(
        () -> caller.completeExceptionally(
            new TimeoutException("Caller deadline exceeded")),
        deadline.toNanos(),
        TimeUnit.NANOSECONDS);

    shared.whenComplete((value, failure) -> {
        if (failure == null) {
            caller.complete(value);
        } else {
            caller.completeExceptionally(failure);
        }
    });

    caller.whenComplete((value, failure) -> alarm.cancel(false));
    return caller;
}
~~~

Assumes positive `deadline` fitting within `toNanos()` and an active `scheduler`. When timeout fires first, `caller` completes exceptionally while `shared` keeps running to serve B and populate cache. Canceling `caller` does not cancel `shared`.

**Limitation:** `shared.whenComplete` retains a reference to `caller` until `shared` resolves, even past timeout. If the source hangs forever, callbacks accumulate retained heap. Production needs **real source timeouts**, capped waiters, and framework cleanup.

### Deadline Schedulers Also Consume Resources

Never call `Thread.sleep(...)` inside loader pools to enforce timeouts. Use a lifecycle-managed scheduler with zero blocking work inside alarm callbacks. Schedulers have queues, memory, and threads; at tens of thousands of requests/s, measure and optimize timeout overhead.

## 14. Source Timeouts Must Be Configured on Real Clients

A timed-out `Future` does not necessarily abort an in-flight JDBC query or HTTP request:

~~~text
HTTP caller timeout:           300 ms
Shared future timeout:         500 ms
JDBC query timeout:              ?    (unset)

Callers stop waiting while loader threads remain stuck on I/O.
~~~

Consequences:

- Loader pool threads remain occupied, queuing other keys.
- DB connection pools drain even though HTTP already returned 504s.
- Tasks finishing far later can try populating cache with stale snapshots.
- In-flight futures, callbacks, and request contexts linger in memory.

Policies should distinguish:

1. **Connection acquisition timeout:** waiting for a DB/HTTP connection from the pool.
2. **Connect/read/query timeout:** enforced inside the real client/driver.
3. **Total load deadline:** total budget including queue wait and retries.
4. **Caller deadline:** per-request only, without killing shared work.
5. **Driver-level cancellation:** requests cancellation without assuming thread interrupts abort all I/O.
6. **Version/generation fencing:** blocks late tasks from overwriting fresh data.

No single timeout set fits every product; choose from SLOs and source budgets.

## 15. Rejection Is Backpressure, Not a Cache Miss

When the pool saturates:

~~~text
Core workers:      4
Maximum workers:   8
Queue capacity:   64
Workers and queue are full.
New task -> RejectedExecutionException.
~~~

If code treats rejection like a cache miss and executes the repository on the request thread:

~~~java
try {
    return cache.get(key);
} catch (RejectedExecutionException ex) {
    return CompletableFuture.completedFuture(repository.load(key));
}
~~~

the bounded executor **no longer protects the source**. On reactive/event loops, that blocking fallback tanks throughput across all connections.

### Handling Rejections per Contract

~~~java
CompletableFuture<ProductLookup> lookupAsync(ProductKey key) {
    try {
        return cache.get(key);
    } catch (RejectedExecutionException rejected) {
        metrics.cacheLoadRejected().increment();
        return CompletableFuture.failedFuture(
            new SourceBusyException(
                "Cache load capacity exceeded", rejected));
    }
}
~~~

`cache`, `metrics`, and `SourceBusyException` are illustrative abstractions; `failedFuture` requires Java 9+. Besides synchronous dispatch exceptions, some async paths return **exceptionally completed futures**; adapters must observe and handle both.

Return `503`/`429` per service contract, business-approved stale-if-error, throttle warmups/refreshes, or queue-limit ingress. **Never turn rejections/timeouts into successful `ABSENT`/`EMPTY`/`null`**: the source never confirmed the business state.

## 16. Bounding the Executor Alone Is Insufficient: Control Distinct Keys

A cache with `maximumSize(20_000)` can still face 100,000 **distinct misses** rapidly if keys include unnormalized timestamps or arbitrary filters:

~~~text
Cache maximumSize = 20,000 entries.
Load executor = 8 threads + 64 queued tasks.
Input = 100,000 distinct keys/minute.

Many miss calls can spawn pending futures/callbacks,
even though cache only retains bounded finished entries.
~~~

**Cache capacity is not in-flight capacity.** Protections:

- Canonicalize keys; never cache request IDs, nonces, or single-use keys.
- Enforce admission controls for cold keys or oversized values.
- Add semaphores/rate limits capping total **source loads across distinct keys**.
- Bound pending waiters/callbacks so hot keys cannot queue infinite requests.
- Drop aged tasks from queues once deadlines pass instead of blindly executing stale work.
- Apply ingress backpressure when cache misses must not overload the DB.

Across 30 pods with 8 loader threads each, up to **240 concurrent loaders** can hit the source when every pool saturates. Shared connection pools and source capacity must tolerate that sum or enforce cluster-wide quotas.

## 17. Single-Flight Handles Duplicate Keys, Not Multi-Key Overload

~~~text
100 requests for product:42 in one JVM:
    Caffeine can share one running load/future.

100 requests for 100 distinct keys:
    Can spawn 100 separate loader tasks.
    8 workers execute; the rest queue or reject.
~~~

Caffeine coalesces loads **per key per cache instance**; sibling pods have separate Caffeine caches and leaders. Redis L2 cuts source loads when populated; on Redis misses, multiple pods still query the DB together.

| Control | Primary protection |
| --- | --- |
| Per-key single-flight | Duplicate same-key source calls |
| Source semaphore/bulkhead | Too many distinct keys loading simultaneously |
| Bounded executor queue | Pending work exceeding memory budget |
| Retry budget/backoff | Retry storms during source outages |
| TTL jitter | Mass simultaneous key expirations |
| Circuit breaker | Hammering a continuously failing source |
| Distributed coordination | Duplicate cross-JVM loads when truly justified |

Never confuse "using async" with "having backpressure"; each layer protects a different dimension.

## 18. Loader Retries Can Multiply Source Load

~~~text
100 distinct keys, one leader each.
Each loader retries 3 attempts on timeout.
=> Up to 300 source calls in a single wave.
~~~

If HTTP clients also retry, attempts multiply further. Enforce:

- Retry only transient failures, never unrecoverable schema/constraint errors.
- Exponential backoff + jitter with capped attempts and overall deadlines.
- All retries share the same **source budget** as initial attempts.
- Circuit breakers during widespread source failures; never cache exceptions as business values.
- Separate `load_failure` from post-source `cache_write_failure`.

Calling `Thread.sleep(...)` inside loader pools during backoff **pins idle workers**. For long backoffs, scheduled delayed retries free threads while introducing bounded state/timer tracking.

### Never Retain Failures Indefinitely

A failed `AsyncLoadingCache` load does not install a successful entry. Callers holding that failed future observe the failure, while subsequent requests can retry. For brief multi-second **failure dampening**, build an explicit policy layer with recovery logic instead of storing `Throwable` long-term under business keys.

## 19. Deadlocks and Thread-Pool Starvation

Consider a two-worker pool:

~~~text
T1: loads A, internally calls cache.get(B).join().
T2: loads C, internally calls cache.get(D).join().
Loads B and D get queued onto that same two-worker pool.

No free workers remain to run B or D -> starvation/deadlock.
~~~

Similar hazards happen when a loader calls the cache for **the same key currently loading** or creates an A→B→A dependency cycle. Depending on APIs and call paths, this causes blocks, exceptions, or invalid recursive updates.

Rules:

1. Loaders should execute timeout-bounded source calls, **never recursively depending on the same cache key**.
2. Never block with `join()`/`get()` on an executor thread when the awaited future executes on that same pool.
3. Use `thenCompose`/async composition for chained futures, knowing which thread runs callbacks.
4. For multi-key dependencies, enforce a strict acyclic dependency DAG.
5. Test with tiny pools and near-full queues, not only idle developer laptops.

## 20. Completion Callbacks Also Consume Threads

~~~java
CompletableFuture<ProductLookup> future = cache.get(key);
future.whenComplete((value, error) -> {
    // Never run long blocking I/O here without knowing
    // which thread executes the callback.
});
~~~

Non-Async `whenComplete` and `thenApply` run on the future-completing thread or the registering thread if already complete. Expensive callbacks keep loader threads pinned after the source finished.

For CPU-heavy stages:

~~~java
cache.get(key)
    .thenApplyAsync(this::expensiveMapping, cpuExecutor)
    .thenAccept(this::recordResult);
~~~

Assign dedicated executors when profiling confirms a bottleneck. For tiny callbacks, bouncing every stage across pools increases **queuing, context switches, and CPU**. Never block event loops, maintenance threads, or sensitive callbacks.

## 21. Memory and GC of Pending Tasks

Cached values are not the only heap consumers. Pending tasks/futures retain:

~~~text
CompletableFuture instances and callback chains
Cache keys, tenant contexts, and captured variables
Runnables, Callables, source request states
In-flight DTOs/buffers
Trace/span metadata
Request-scoped objects if lambdas capture poorly
~~~

**Hypothetical estimate:**

~~~text
10,000 pending tasks/futures
× 4 KiB average retained closures/context
= roughly 40,000 KiB ≈ 39.1 MiB

Excluding payloads, thread stacks, driver buffers,
queue nodes, and full object graphs.
~~~

`4 KiB` is illustrative, **not a fixed `CompletableFuture` size**. Measure with JFR allocation sampling, heap profilers, approved heap histograms/dumps, and container memory rather than guessing from class names.

### Never Capture Full HTTP Requests

~~~java
// Risky: retains whole HTTP request and excess references:
CompletableFuture.supplyAsync(
    () -> repository.lookup(parseKeyFrom(httpRequest)), pool);
~~~

Extract minimal `ProductKey`, tenant/locale, or metadata **before submitting**. Never capture raw requests, sessions/tokens, or bulky graphs inside tasks that may sit queued. Enforce authorization per caller; share cached results only across callers with equivalent key/security semantics.

## 22. Lifecycle: Shutting Down Executors on Application Stop

An unmanaged custom executor **never shut down** leaks threads, connections, and resources across redeploys. With Spring:

~~~java
@Bean(destroyMethod = "shutdown")
ThreadPoolExecutor cacheLoaderPool() {
    return newBoundedCacheLoaderPool();
}
~~~

`shutdown()` stops accepting new tasks, yet **does not await completion of running loads**. A bounded shutdown helper:

~~~java
void stopPool(ThreadPoolExecutor pool) {
    pool.shutdown();
    try {
        if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
            pool.shutdownNow(); // Interrupts workers; I/O may still lag.
        }
    } catch (InterruptedException interrupted) {
        pool.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Illustrative logic. When pairing `@Bean(destroyMethod="shutdown")` with custom lifecycle hooks, ensure **single clear ownership and shutdown order** rather than assuming duplicate hooks cooperate cleanly.

### Shutdown Sequence to Follow

1. Stop admitting new traffic / flip readiness probe down per deployment setup.
2. Halt new warmup/refresh job submissions.
3. Reject new source submissions and drain running tasks within a **bounded grace period**.
4. Past deadline, cancel/abort per policy and emit metrics for unfinished tasks.
5. Close DB/HTTP clients **after** loaders relying on them finish where possible.
6. Verify non-daemon threads and schedulers terminate so processes exit within container deadlines.

If Spring closes datasources **before** the loader pool, active tasks hit avoidable errors. Order lifecycle via bean dependencies/phases. **Never let a cache service shut down a framework-shared executor** still used elsewhere.

## 23. Invalidation and Late-Completing Tasks

When source data changes, running loaders can finish with stale values:

~~~text
T1  Async loader A starts reading product v8.
T2  Writer B commits product v9.
T3  B invalidates Caffeine/Redis.
T4  New loader C loads v9 and publishes.
T5  Loader A completes late with v8.
~~~

**Per-key single-flight does not guarantee freshness.** Understand Caffeine's behavior when an in-flight future gets invalidated/replaced, and add application guards so v8 is never served or cached if contracts demand `>= v9`.

Guards:

- **Key generation/fencing:** tag tasks with starting generation; if generation bumps on invalidation, old tasks cannot publish under newer keys.
- **Version-aware publication:** compare versions atomically at stores when regression must be blocked.
- **Source watermarks:** query primary or replicas caught up to required commit points.
- **Read-your-writes barriers:** requests passing `minVersion=9` reject v8 even if an old future just resolved.
- **Post-commit invalidation:** never publish uncommitted transaction DTOs; rollbacks must not leave invalid cache values.
- **Hard deadlines:** copying Redis L2 → Caffeine L1 must preserve remaining source age.

### Async Does Not Propagate Transactions Across Threads

Spring transactions are typically thread-bound. `CompletableFuture.supplyAsync` running on a worker pool **does not inherit** the HTTP caller's transaction context. Loaders querying sources must establish proper new transaction boundaries instead of assuming caller `@Transactional` annotations apply.

## 24. Propagating Trace, Security, and Tenant Contexts Safely

Worker pools reuse threads, whereas request `ThreadLocal` values are absent on loader threads:

~~~text
Request thread:
  traceId, tenantId, securityContext, transaction context.

Loader thread:
  ThreadLocals may be empty or hold stale leftover context.
~~~

**Never rely blindly on `ThreadLocal` to build cache keys.** Pass tenant, locale/market, schema/permission scopes explicitly in **canonical keys**. Keep authorization per request; followers must never inherit a leader's permissions merely by sharing a product ID.

When propagating trace/observability/security contexts, use framework-compatible context propagation or task decorators, and **always clean up** afterward so context never leaks into subsequent tasks on reused threads. Never call `SecurityContextHolder.setContext` without guaranteed clearing.

Data-protection rules:

- Capture minimal tenant/key/version; never capture raw tokens or entire sessions.
- Never cache responses containing correlation IDs, stack traces, or request-specific secrets.
- Normalize keys for tenant/role/filters while bounding cardinality.
- Never put raw cache keys, user IDs, or tokens into metric labels.

## 25. Spring Cache: `@Cacheable(sync = true)` Is Not `@Async`

Spring Cache example:

~~~java
@Cacheable(cacheNames = "productDetails",
           key = "#p0 + ':' + #p1",
           sync = true)
public ProductDto getDetail(String tenantId, Long productId) {
    return repository.load(new ProductKey(tenantId, productId));
}
~~~

`sync=true` asks supporting providers to synchronize per-key loading on misses; with properly configured Caffeine, it cuts duplicate computations **within one cache instance**. However:

- It does not automatically offload the method to a loader executor or return `CompletableFuture`.
- It does not configure timeouts, retry budgets, rejections, or circuit breakers.
- It does not cap concurrent misses across distinct keys.
- Under default Spring proxies, **self-invocation** bypasses the cache interceptor.
- Support for `CompletableFuture`/reactive returns and `sync=true` limitations vary across Spring Cache/provider versions; test your exact runtime.

`@Async` requires Spring executor dispatch. Combining `@Cacheable` and `@Async` on the same method does not guarantee interception order, what gets cached, or failure semantics. For strict requirements, split cache services from loader services and test **success, rejection, timeout, and future cancellation** explicitly rather than guessing from annotations.

## 26. Observing Executors, Caches, and Sources on One Timeline

Hit rate alone cannot evaluate async workloads. A cache with a 95% hit rate can still saturate queues if the 5% misses are slow loaders, or if one hot-key failure stalls thousands of waiters until timeout.

| Metric | Meaning | Warning sign |
| --- | --- | --- |
| `cache_loader_active_threads` | Threads actively executing loads | Pinned near max for sustained periods |
| `cache_loader_pool_size` | Current worker count | Stuck at max while backlog grows |
| `cache_loader_queue_depth` | Queued tasks awaiting workers | Climbs steadily without draining |
| `cache_loader_rejections_total` | Executor task rejections | Spikes during miss waves/deploys |
| `cache_loader_submissions_total` | Dispatch attempts | Unusually high across distinct keys |
| `cache_loader_queue_wait_seconds` | Queue wait before execution starts | p95/p99 approaches request deadline |
| `cache_loader_run_seconds` | Loader execution time on worker | Slow tail I/O or costly CPU mapping |
| `cache_inflight_keys` | Keys with active loading futures | Climbs without clearing after errors |
| `cache_waiters_per_key` (aggregate/histogram) | Followers awaiting one flight | Single hot key stalling thousands |
| `cache_load_failure_total` | Failures by root cause | Retry storms or open circuits |
| `cache_requests_affected_by_failure_total` | Callers impacted per failed completion | Wide failure fan-out |
| Caffeine hits/misses/load time/evictions | Cache efficiency and admission | Churn or overly short TTL |
| Source connection pool active/pending | Downstream bottleneck | Loader threads stalled waiting on connections |
| JVM heap/GC/CPU and Redis RTT | Infrastructure cost | Queues/callbacks straining memory and CPU |
| HTTP p95/p99/error rate | End-user experience | Great hit rate masking terrible tail latency |

### Reading `ThreadPoolExecutor` Metrics

~~~java
ThreadPoolExecutor ioPool = newBoundedCacheLoaderPool();

int active = ioPool.getActiveCount();
int poolSize = ioPool.getPoolSize();
int queued = ioPool.getQueue().size();
long completed = ioPool.getCompletedTaskCount();
long submittedApprox = ioPool.getTaskCount();
~~~

These are **approximate snapshots** under concurrency; `getActiveCount` and `getTaskCount` are not strict transactional counters. Never rely on `submittedApprox - completed` as an exact count of pending futures, especially with rejections or cancellations. Instrument **submit, start, finish, and reject** directly when precise queue-wait and run latencies are needed.

### What Caffeine Stats Provide and What They Lack

`recordStats()` and `cache.stats()` cover hits/misses, load success/failure, load time, and evictions per API. However, `stats()` **is not an executor dashboard**; active threads, queue waits, rejections, waiter counts, and shared failure fan-out require dedicated instrumentation.

In Spring Boot, publish gauges/counters/timers with Micrometer or your observability stack. Exact metric names vary by version/setup, so verify actual emitted metrics. Label by cache group, service, error class, and region—**never raw keys, user IDs, or tokens**.

## 27. CPU, GC, Context Switching, and Total Async Overhead

Async loading avoids blocking request threads, yet introduces tasks, callbacks, queues, executor hops, and longer-lived objects:

~~~text
Request -> Future -> queue entry -> loader thread
        -> DB row/DTO -> callback chain -> HTTP response
~~~

Resources to watch:

- **Source loader CPU:** mapping, deserializing, serializing cached values.
- **Scheduler/thread CPU:** task creation, dispatch, context switches, contention, callbacks.
- **JVM allocations:** futures, callbacks, contexts, DTOs, temporary buffers.
- **Retained heap:** pending tasks and cached entries keeping graphs alive.
- **GC pauses and concurrent GC CPU:** rise when many tasks/futures accumulate.
- **Thread stacks:** extra workers consume virtual/resident memory per runtime.
- **JDBC/HTTP connections:** loader pool threads never expand connection pool limits.

### When Do More Threads Make Things Worse?

If the DB allows 16 connections and you spin 128 loader threads, most threads simply wait on connections. Context switching and stack memory rise with **zero throughput gain**. When sources are already saturated, adding threads worsens DB queuing and p99.

### A Comparison Worth Running

Compare under identical request mixes and key distributions:

~~~text
Config A: 8 loader workers, queue 64.
Config B: 16 loader workers, queue 64.

Measure:
  Source QPS and timeout rates
  Average/p95 queue wait and run durations
  Executor rejection rate
  JDBC connection wait times
  JVM CPU/GC/heap
  HTTP p95/p99 and error rates
~~~

If Config B increases DB timeouts and p99 despite fewer rejections, B is worse. **Reducing rejections is counterproductive if it overloads the source.**

## 28. Concurrency Testing with Latch-Controlled Sources

A clean, controlled test flow:

~~~text
1. Create empty AsyncLoadingCache for key K.
2. Loader increments counter and returns an incomplete CompletableFuture.
3. Call cache.get(K) from multiple callers before completion.
4. Assert loader started only once for K.
5. Complete future with value; assert all callers see result.
6. Repeat with completeExceptionally; joined callers receive failure.
7. Once failure cleanup finishes, new requests can run a fresh loader.
~~~

JUnit 5 example (assuming JUnit/Caffeine/CompletableFuture imports):

~~~java
@Test
void sameKeyReadersShareAnInflightLoad() {
    AtomicInteger loads = new AtomicInteger();
    CompletableFuture<String> pending = new CompletableFuture<>();

    AsyncLoadingCache<String, String> cache = Caffeine.newBuilder()
        .buildAsync((key, executor) -> {
            loads.incrementAndGet();
            return pending;
        });

    CompletableFuture<String> a = cache.get("K");
    CompletableFuture<String> b = cache.get("K");

    assertEquals(1, loads.get());
    pending.complete("value");
    assertEquals("value", a.join());
    assertEquals("value", b.join());
}
~~~

This guarantees A and B execute **before completion**. Do not conclude from this alone that "every burst always triggers only one load": after a fast failure, the entry clears and subsequent requests initiate fresh loads.

### Testing Failure Fan-Out

~~~java
@Test
void failurePropagatesToExistingReaders() {
    AtomicInteger loads = new AtomicInteger();
    CompletableFuture<String> pending = new CompletableFuture<>();

    AsyncLoadingCache<String, String> cache = Caffeine.newBuilder()
        .buildAsync((key, executor) -> {
            loads.incrementAndGet();
            return pending;
        });

    CompletableFuture<String> a = cache.get("K");
    CompletableFuture<String> b = cache.get("K");
    assertEquals(1, loads.get());

    pending.completeExceptionally(
        new IllegalStateException("source unavailable"));

    assertThrows(CompletionException.class, a::join);
    assertThrows(CompletionException.class, b::join);
}
~~~

**Never assert that a later request arriving after failure cleanup must receive the exact same exception instance**; Caffeine does not retain source failures indefinitely.

## 29. Testing Queue Saturation, Timeouts, and Shutdown

### Controlled Rejection Test

A bounded pool with one worker and one queue slot:

~~~java
@Test
void saturatedPoolRejectsNewTask() throws Exception {
    CountDownLatch entered = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);

    ThreadPoolExecutor pool = new ThreadPoolExecutor(
        1, 1, 30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(1),
        new ThreadPoolExecutor.AbortPolicy());
    try {
        pool.execute(() -> {
            entered.countDown();
            try {
                release.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });
        assertTrue(entered.await(3, TimeUnit.SECONDS));

        pool.execute(() -> { }); // Waiting in queue.
        assertThrows(RejectedExecutionException.class,
            () -> pool.execute(() -> { }));
    } finally {
        release.countDown();
        pool.shutdownNow();
    }
}
~~~

JUnit example requiring concurrent API and assertion imports. It proves rejection triggers **before the JVM consumes unbounded memory**. Next, test the adapter translating rejections into backpressure/errors per contract without running loaders inline or caching `Absent`.

### Deadline/Cancellation Test

~~~text
Given: shared future F waiting on source for 300 ms.
       caller A deadline 50 ms, caller B deadline 1 s.
When: A stops waiting at 50 ms.
Then:
  A times out; F is not canceled.
  B receives result when F finishes.
  Source call count stays 1 for the shared flight.
~~~

For time-based tests, use controllable schedulers/fake clocks instead of arbitrary `Thread.sleep` to avoid flakiness. Always enforce test timeouts so CI never hangs.

### Shutdown Test

~~~text
Given: loader executor has one active task and one queued task.
When: application initiates shutdown.
Then:
  No new tasks accepted.
  Active tasks get a bounded grace period.
  Overdue tasks handled per policy without hanging process.
  JDBC/client resources close safely after loaders.
  Metrics/logs record pending/rejected tasks.
~~~

### Refresh/Starvation Test

Flood the executor with refresh tasks, then submit a live cache miss; when sharing a pool, does the live miss breach its latency SLO? Compare against isolated pools/quotas or throttled refreshes. This catches systems with great hit rates yet awful p99 during mass refreshes.

## 30. Failure Matrix to Design Before Production

| Incident | Symptom | Mitigation |
| --- | --- | --- |
| Bounded queue full | `RejectedExecutionException` | Backpressure, metrics, conditional fallbacks |
| Hanging JDBC loader | Active threads maxed, queue grows | Real query/connect timeouts, watchdogs, source health checks |
| Single caller hits deadline | HTTP 504, shared future still running | Per-caller wrapper; never cancel shared future |
| Many distinct keys miss | Cluster-wide loads exceed capacity | Source bulkheads/rate limits, key admission |
| Hot key miss | Many followers await one leader | Single-flight, follower wait budgets |
| Fast recurring loader errors | Repeated back-to-back attempts | Circuit breakers, retry budgets, failure dampening |
| Mass refreshes | Live loads slow down | Throttle/prioritize/separate refresh budgets |
| Blocking I/O on `commonPool` | Unrelated JVM tasks starve | Isolated bounded I/O executor |
| Heavy `thenApply` callback | Loader thread pinned post-source | Assign dedicated CPU-bound executor |
| Nested `join` on same pool | Deadlock/starvation | Async future composition; forbid cycles and blocking |
| Async tasks retain raw requests | Heap/PII retention spikes | Capture minimal keys/contexts only |
| Task completes post-invalidation | Stale repopulation | Generation/version-aware publication |
| Source transaction rollback | Cache holds uncommitted state | Publish/invalidate strictly on transaction boundaries |
| Redis L2 unavailable | JVMs bypass straight to DB | Global/source load caps and clear fallbacks |
| Executor not closed on shutdown | Lingering threads, hanging pods | Single ownership, deadline-bounded graceful stop |
| Raised max threads with tiny DB pool | Higher CPU/GC, worse latency | Benchmark source capacity, keep headroom |

## 31. Practice Exercises

### A. "Async" Pool Yet Source Still Bottlenecks

`AsyncLoadingCache` runs `supplyAsync(() -> repository.load(k), executor)` with 8 workers; blocking JDBC `repository.load` takes 500 ms. If 100 distinct keys miss simultaneously, what is the simple theoretical max throughput in loads/second?

**Hint:** `8 / 0.5 = 16` loads/s assuming no other bottleneck. Queue backlog grows whenever arrival rate exceeds service rate. Async does not make JDBC non-blocking.

### B. Why Is `CallerRunsPolicy` Dangerous?

A reactive API calls `cache.get(key)` on an event-loop thread; the load executor fills up and uses `CallerRunsPolicy`. What happens?

**Hint:** the blocking load executes directly on the event-loop thread, stalling many unrelated connections. Use rejection/backpressure and bounded source budgets.

### C. Cancellation Breaks Sibling Followers

Two requests share future F; Request A disconnects and calls `F.cancel(true)`. B still needs the result. How should you redesign this?

**Hint:** wrap F in a per-caller future/deadline for A; never cancel the shared future. Enforce source timeouts on the driver/task owner.

### D. Do More Threads Increase Throughput?

The DB pool has only 12 connections and the DB is near saturation. Raising loader workers from 8 to 64—will that give 8× throughput?

**Hint:** no; most workers simply block waiting for connections, raising contention/CPU/GC and often worsening p99.

### E. TTL Does Not Stop Loaders

Caffeine uses `expireAfterWrite(30s)`; a loader has been hanging on the network for 2 minutes. Does that mean the load timeout is 30 seconds?

**Hint:** no. Entry TTL differs from source and caller timeouts. Configure deadlines on clients and coordinators.

### F. Exception After Pool Saturation

The cache loader fails submission with `RejectedExecutionException`. A developer catches it and caches `ProductLookup.Absent()` for 5 minutes. Why is that wrong?

**Hint:** the source was never queried, so existence is unknown. Return backpressure/fallback errors properly without caching fake absence.

### G. Refreshes vs. Live Traffic

5,000 keys hit refresh eligibility simultaneously, filling the source executor. A newly missed hot key waits far too long. How do you mitigate?

**Hint:** refresh jitter, bounded concurrency, separate priority/budget, selective refreshes, and monitor queue wait/p99.

### H. Shutdown

An app redeploys while a loader executor created via `newFixedThreadPool` is never closed. What risks arise, especially with non-daemon threads?

**Hint:** thread/resource leaks, processes failing to exit within deadlines, lingering connections. Establish clear ownership and bounded graceful shutdown.

### I. Source Data Versioning

Task A loads version 8, writer commits version 9 and invalidates, Task A completes late and puts v8. Is good executor management enough?

**Hint:** no. You need generation/fencing/version-aware publication and sufficiently fresh read paths—thread-pool tuning alone cannot fix stale writes.

## 32. Production Deployment Checklist

- [ ] Identified exact threads/pools running loaders, Caffeine internal tasks, HTTP workers, and callbacks.
- [ ] Blocking JDBC/HTTP never runs on event loops or unthrottled shared `commonPool`.
- [ ] Bounded loader executor has tested core/max threads, bounded queue, and rejection policy.
- [ ] `CallerRunsPolicy` is not silently running blocking loads on sensitive threads.
- [ ] Clear executor owner; Spring beans/lifecycles shut down within container deadlines.
- [ ] Source clients enforce real connection/query/read timeouts; TTL is never treated as a timeout.
- [ ] Source deadlines, queue waits, caller deadlines, and hard freshness deadlines are separated.
- [ ] Caller timeouts/cancellations never abort shared futures needed by sibling followers.
- [ ] Executor overload emits proper rejection/backpressure per contract, never `ABSENT`/`EMPTY`.
- [ ] Source concurrency/rate budgets cover distinct keys across all JVMs combined.
- [ ] Cache keys cover tenant, filters, permissions, schema, and all payload-affecting parameters.
- [ ] Raw HTTP requests, tokens, and bulky contexts are never captured into queued tasks.
- [ ] Async callbacks never perform blocking I/O or heavy mapping on inappropriate threads.
- [ ] Nested futures never `join` on the same bounded pool, nor recursively load the same key.
- [ ] Retry budgets/backoff/jitter and circuit breakers exist; `Throwable` is never cached indefinitely.
- [ ] Refreshes/warmups have dedicated quotas without starving live requests.
- [ ] Generation/version barriers block slow loaders from publishing stale data post-invalidation.
- [ ] Uncommitted source transactions never populate cache; Spring transaction boundaries verified.
- [ ] Instrumented active/pool size, queue depth, queue wait, run times, rejections, in-flight/followers.
- [ ] Instrumented Caffeine hits/misses, load success/fail, source QPS, error rates, CPU/GC, p95/p99.
- [ ] Tested shared success/failure, caller cancellation, rejection, pool starvation, shutdown, and races.
- [ ] Cache values/metadata uphold TTL, memory bounds, and source freshness contracts.

## Summary

**Managing executors and resources for async tasks** is essential when using Caffeine `AsyncLoadingCache` or refreshes: wrapping work in a `CompletableFuture` never eliminates I/O, CPU, memory, or connection costs. Pick **pools matched to workload type**, separate Caffeine maintenance executors from blocking loader executors, enforce **bounded queues, rejections, and source concurrency budgets**, and manage callback threads plus shutdown lifecycles.

For same-key misses, Caffeine coalesces in-flight work, yet **does not cap distinct keys missing concurrently** and does not prevent retry storms. Deadlines must separate **caller, queue, source, and freshness**; canceling one request must not break futures serving others. Across multiple JVMs, Spring Cache, and Redis L2, add **versioning/generations, post-commit invalidation, and cluster-wide load limits** to preserve correctness. Evaluate results via **queue waits, task rejections, origin QPS, CPU/GC, memory, p95/p99 latency, and data freshness**, never cache hit rate alone.
