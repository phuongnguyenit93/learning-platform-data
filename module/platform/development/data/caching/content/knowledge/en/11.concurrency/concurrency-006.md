# Request Cancellation, Wait Bounds, and Cleaning Up Hanging Load Tasks

## 1. Problem: the request expired yet the cache-load task is still running

On a cache miss, an application may query a database, call an HTTP API, or perform an expensive computation to fetch data. If hundreds of requests ask for a key absent from the cache at once, letting each request load independently triggers a **cache stampede**: duplicate tasks compete for connections, CPU, and source resources.

A common technique is **single-flight / request coalescing**: requests for the same key share one load task (*in-flight load*). Then a new question arises: **if one user's request is cancelled or times out, should the shared load task be cancelled along with it?**

The answer is usually **not automatically**. One request ceasing to wait does not mean the database query has stopped, and a future marked timed out does not mean the loading socket or thread has been freed. Without lifecycle management, the in-flight task map can accumulate hanging entries, new requests can wait indefinitely, or stale tasks can keep writing to the cache after becoming invalid.

This lesson belongs to the **Concurrency** chapter of the **DATA_CACHING** module, where we design caches to lower latency and source load while controlling correctness, freshness, and capacity. The focus here is **scoped request cancellation, bounded wait times, resource limits, and cleaning up hanging load tasks**. Examples connect to Caffeine, Redis, and Spring Cache.

After this lesson, you should be able to:

1. Distinguish **request timeout**, **load-task timeout**, **cancellation signal**, and **task actually stopped**.
2. Design single-flight so one waiter timing out does not accidentally cancel work for remaining waiters.
3. Remove `inFlight[key]` at the right time on success, failure, timeout, or cancellation without removing a newer task by mistake.
4. Apply deadlines, concurrency limits, backpressure, and protection against stale results overwriting newer data after timeouts.
5. Test races and measure impacts on latency, source load, memory, and hanging-task counts.

## 2. Components in a single cache miss

Suppose three concurrent HTTP requests need `GET product:SKU-42`. Cache misses occur, and the application layer shares one source load:

```mermaid
flowchart TD
    A["Request A (waits max 200 ms)"] --> F["inFlight[SKU-42]"]
    B["Request B (waits max 800 ms)"] --> F
    C["Request C (waits max 500 ms)"] --> F
    F --> L["Loader: queries data source"]
    L --> DB["Database / API"]
    DB --> L
    L --> X["Completes shared future"]
    X --> Y["Updates cache if result still valid"]
    X --> Z["Cleans up in-flight entry"]
```

We must distinguish:

| Component | Role | Lifecycle |
| --- | --- | --- |
| **Request/waiter** | One call waiting for data to return to a client | Has its own deadline; may end before the loader |
| **Shared flight** | Represents one shared load per key | Observed by multiple waiters together |
| **Loader/owner** | Work executing the source query or computation | Needs independent time and resource bounds |
| **In-flight registry** | Mapping key → active flight | Must be cleaned up after the flight finishes or becomes invalid |
| **Cache entry** | Successfully loaded and accepted value | Governed by TTL, eviction, invalidation, and version |
| **Deadline** | Absolute point beyond which an operation must not wait | Can apply separately to requests and loaders |

A flight may be **shared**, yet waiters **do not necessarily share the same wait budget**. That is why cancelling one waiter and cancelling the flight are two distinct actions.

## 3. Timeline: one request times out while the flight stays useful

Suppose the loader fetches data in 450 ms:

| Time | Event | Outcome |
| --- | --- | --- |
| `t = 0 ms` | A starts loading `K`, opens flight `F1` | Loader runs once |
| `t = 50 ms` | B requests `K`, joins `F1` | No second loader started |
| `t = 200 ms` | A's 200 ms wait expires | A returns timeout/fallback; **`F1` should not necessarily cancel** |
| `t = 450 ms` | Loader finishes validly | B receives result; cache can be updated |
| `t ≥ 450 ms` | Clean up `inFlight[K]` if still pointing to `F1` | New requests can use cache or start a new flight |

If A calls `sharedFuture.cancel(true)` or applies `orTimeout` **directly to the shared future**, B can receive a cancellation/timeout error even though B still had plenty of wait budget left. That is a *cancellation propagation* bug caused by using the wrong scope.

### Two distinct cancellations

**Cancelling a waiter** means: request A stops awaiting the result, halts work belonging strictly to A, and releases A's waiting state. The flight can continue serving B.

**Cancelling the loader/flight** means: all observers are notified that no result will come from that flight, and the application **attempts to stop** the background query. This can make sense when the flight is no longer useful, exceeded its source deadline, or is about to be superseded, though it requires an explicit policy.

Even with only one waiter left, cancelling the loader is not always beneficial: the loading value could serve the next request. Conversely, letting a loader run too long consumes connections and resources. Decide based on budgets, query cost, and result freshness.

## 4. Request deadlines differ from source timeouts

An application may have multiple time limits:

| Limit | Example | What it actually controls |
| --- | --- | --- |
| **Request deadline** | HTTP request must respond within 300 ms | How long the user waits for the call |
| **Flight/loader deadline** | One cache load takes no more than 2 seconds | Logical lifecycle of the load task |
| **Connection timeout** | Connect to source within 150 ms | Connection establishment phase |
| **Read/query timeout** | Source query max 1.5 seconds | I/O duration per driver capability |
| **Queue wait timeout** | Wait for a load slot max 50 ms | Prevents excessive queue buildup |
| **Lock wait/lease timeout** | Wait for lock or hold lease with a bound | Prevents holding locks forever; does not stop an old owner automatically |

Use an **absolute deadline** on monotonic time for a request flow instead of adding relative timeouts at each layer without subtracting elapsed time. Mental formula:

```text
remaining = requestDeadline - monotonicNow()
if remaining <= 0:
    return TIMEOUT

budgetForNextStage = min(remaining, configuredStageLimit)
```

For instance, if a request has a 300 ms budget and already spent 100 ms traversing the gateway/queue, at most 200 ms remains for waiting on the flight. Never grant an **extra** 300 ms at the cache layer plus **another** 300 ms at the database layer when targeting an end-to-end deadline.

**Future timeouts alone do not stop real queries from running forever.** If the driver does not support proper timeouts/cancellation, threads or sockets can remain held after the response returns. Enforce limits at the client/driver and verify actual stopping behavior in tests.

## 5. States of a flight

To clean up load tasks reliably, define a logical lifecycle:

```mermaid
stateDiagram-v2
    [*] --> RUNNING: Initialize flight
    RUNNING --> SUCCEEDED: Loader returns valid value
    RUNNING --> FAILED: Loader throws error
    RUNNING --> TIMED_OUT: Flight deadline exceeded
    RUNNING --> CANCELLED: Policy proactively cancels flight
    SUCCEEDED --> CLEANED: Clean up registry
    FAILED --> CLEANED: Clean up registry
    TIMED_OUT --> CLEANED: Clean up registry
    CANCELLED --> CLEANED: Clean up registry
    CLEANED --> [*]
```

**At minimum**, every terminal branch must ensure the registry entry stops blocking future loads. Still, separate two events:

1. **Flight is no longer allowed to serve new requests/cache:** it can be marked timed out or cancelled and removed from the registry.
2. **Underlying background work has actually stopped:** thread, DB cursor, HTTP call, connection, or permit has been released.

If you remove a hanging flight from the registry while the underlying task keeps running, new requests can create new flights and the system gradually accumulates **multiple hanging background queries for the same key**. Registry cleanup must therefore accompany real I/O timeouts, concurrency caps, and monitoring of non-exiting tasks.

### Can a late-completing flight PUT into the cache?

Not automatically. If flight `F1` timed out, was invalidated, or was replaced by `F2`, `F1` completing a minute later can carry stale data. Require a publish condition:

```text
if flight is still current for key
   and sourceVersion/generation is valid:
    publish result to cache
else:
    discard late result
```

Checking and publishing must be **atomically synchronized within the protected scope** if guarding against invalidation races, because an invalidation can interleave between check and PUT. Checking `inFlight[key] == F1` and then calling `cache.put` as two independent operations is not a strong enough barrier.

## 6. Single-flight and proper registry cleanup

A common design uses a thread-safe map:

```text
inFlight: Map<CacheKey, SharedFlight>
```

Basic rules:

1. Only **one flight** is initialized per key within the registry's scope.
2. Subsequent waiters receive a **private view** of the shared future, without authority to arbitrarily cancel the original future.
3. When a flight succeeds, fails, or is marked invalid, call `remove(key, expectedFlight)` instead of blind `remove(key)`.
4. A counter or semaphore bounds actual loaders; never let the registry become an unbounded queue.
5. A flight evicted due to timeout must not write to the cache after the key generation has changed.

### 6.1. Why is `remove(key, expected)` needed?

Suppose:

```text
t0: inFlight[K] = F1
t1: F1 times out, entry is removed
t2: new request creates F2 => inFlight[K] = F2
t3: F1's cleanup callback runs late
```

If the callback at `t3` runs `inFlight.remove(K)`, it **mistakenly deletes F2**. Another request can then create `F3`, leading to duplicate loaders.

By contrast, `inFlight.remove(K, F1)` removes the entry only if the stored value is still `F1`, so **it does not delete F2**.

### 6.2. Java example: waiter timeout independent of shared future

The following snippet illustrates a **local in-JVM registry** using `CompletableFuture`. `repository.fetchWithSourceDeadline` is a hypothetical method configured with source timeouts and connection limits; `loaderExecutor` must have bounded capacity/queueing.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

class ProductFlights {
    private final ConcurrentHashMap<String, CompletableFuture<ProductDto>> inFlight =
            new ConcurrentHashMap<>();
    private final Executor loaderExecutor;
    private final ProductRepository repository;

    ProductFlights(Executor loaderExecutor, ProductRepository repository) {
        this.loaderExecutor = loaderExecutor;
        this.repository = repository;
    }

    CompletableFuture<ProductDto> loadForRequest(String sku, long waitMillis) {
        CompletableFuture<ProductDto> shared = inFlight.computeIfAbsent(
            sku,
            key -> CompletableFuture.supplyAsync(
                () -> repository.fetchWithSourceDeadline(key),
                loaderExecutor)
        );

        // Attach callback after computeIfAbsent: entry is already published in the map.
        // remove(key, shared) does not mistakenly delete a newer flight.
        shared.whenComplete((value, error) -> inFlight.remove(sku, shared));

        // Request's OWN dependent future:
        CompletableFuture<ProductDto> requestView =
            shared.thenApply(Function.identity());

        // orTimeout completes requestView, NOT shared.
        return requestView.orTimeout(waitMillis, TimeUnit.MILLISECONDS);
    }
}
```

This illustrates **bounding a waiter's wait**, not a complete solution for hanging loaders. Read its assumptions carefully:

- `thenApply` creates a new dependent future; calling `orTimeout` on `requestView` does not apply `orTimeout` to `shared`. Similarly, if a request explicitly calls `cancel` on `requestView`, do not assume the background loader stopped.
- `shared.whenComplete` is attached per call in this illustration; `remove(key, shared)` is safe for the expected value, though with many waiters you should optimize to attach only one cleanup callback per flight.
- `computeIfAbsent` ensures only one new mapping is installed for the same key in the map; the callback itself does not turn source loading with Redis or a database into a transaction.
- If `supplyAsync` is rejected because the executor is full, handle the error/overload explicitly. Never swap in an executor with an unbounded queue.
- If the loader **never completes**, `shared` and the registry entry **stay alive**. You still need a separate loader deadline, I/O abortion mechanism, and monitoring.
- This snippet manages only **one JVM** and omits TTL, invalidation, versioning, and result-caching policy. Do not use it as a production implementation without adding those parts.

### 6.3. Preventing another subtle cleanup race

If you register the cleanup callback inside the mapping function of `computeIfAbsent`, a loader that finishes extremely fast **before the mapping is inserted into the map** can trigger cleanup while the map still lacks the entry, making `remove` a no-op; the completed entry is then inserted into the map and can linger there. Attaching cleanup **after receiving the flight from the map**, as shown above, avoids this case. In an optimized implementation, use a `SharedFlight` wrapper whose lifecycle hook attaches at publication time or an atomic entry-management function.

## 7. Loader timeouts and cleanup: must also handle real resources

An independent loader deadline can be modeled as:

```text
startFlight(K):
    admission = acquireSlotOrRejectWithinBound()
    if admission failed:
        return OVERLOADED

    flight = registerUniqueFlight(K)
    scheduleOwnerDeadline(flight, maxLoadAge)
    runSourceRequestWithRealTimeout(flight)

onLoaderSuccess(flight, data):
    if flight still active and generationValid(flight):
        publishCacheAtomicallyWithFence(flight, data)
        finishSharedFlight(data)
    else:
        discardLateData()
    cleanupRegistryIfSameFlight()
    releaseResourceSlotWhenWorkerActuallyExits()

onLoaderFailureOrOwnerDeadline(flight, reason):
    markTerminalAndNotifyWaiters(reason)
    attemptAbortSourceOperation()
    cleanupRegistryIfSameFlight()
    // If thread/I/O is still running: DO NOT treat resources as freed.
    releaseResourceSlotWhenWorkerActuallyExits()
```

**This is state pseudocode**, not a directly runnable API. Two points matter:

- **Task logically expired** and **resources actually freed** are two different states. When a query refuses to cancel, releasing the semaphore too early allows real active tasks to exceed the limit.
- Completion, timeout, cancellation, and error branches can race. Use atomic state flags or lifecycle state machines so **only one branch wins** and cleanup is idempotent. Never delete a newer flight or emit results twice.

### Cancellation at the source layer

| Task type | What to configure | Practical limitation |
| --- | --- | --- |
| HTTP client | Connect/read/request timeouts; call cancellation API if available | Future timeout does not necessarily close the socket |
| JDBC/database | Query timeout, driver statement cancellation, pool timeout | Driver and DB may not stop immediately; transactions still need cleanup |
| CPU computation | Poll cancellation/interrupt flags at safe points | Tasks that ignore flags keep running |
| Executor task | Bounded queue, max workers, interrupt handling | `Future.cancel(true)` usually only **requests an interrupt**, not guaranteed termination |
| Redis or network client | Command timeout, connection limits, operation timeout | Client-side timeout does not mean the server-side command was cancelled |

If a loader holds a transaction or connection, ensure resources are closed in `finally` or via reliable resource management. A future evicted from the map whose cursor/connection remains alive is a **resource leak**.

## 8. Choosing policy when the last waiter leaves

There are two approaches, depending on data type:

| Policy | Advantage | Risk |
| --- | --- | --- |
| **Continue loader even with zero waiters** | Can populate cache for upcoming requests; avoids discarding nearly finished work | Keeps using connections/CPU and risks loading unneeded data |
| **Attempt to cancel loader when zero waiters remain** | Cuts unnecessary background work | Race-cancels when a new waiter just joined; source may ignore cancellation |

If using a **reference count** to track active waiters, incrementing/decrementing the waiter count and deciding to cancel must be synchronized with new waiters joining. A timeout callback from A must never abort work B just registered for.

Moreover, "no waiters left" **does not always mean** "no demand remains": cache warm-up can intentionally run loaders unattached to HTTP requests. Define explicit ownership and policy per flight type.

## 9. Protecting the system from unbounded waiting

### 9.1. Concurrency limits

Suppose cache misses occur continuously across many different keys. Single-flight coalesces **same-key** requests only, so 10,000 loaders can still spawn for 10,000 keys. You need:

- Bounded concurrent loaders via executor/semaphore.
- Bounded queue length; wait-for-slot deadlines.
- Priority or load partitioning by tenant/feature when fairness is required.
- Early rejection or graceful degradation per contract under overload, rather than waiting endlessly.
- Controlled retries/backoff so source errors do not multiply traffic.

**Backpressure** means the system proactively slows or rejects new work when resources run low, preventing overload from cascading into databases and downstream services.

### 9.2. Distinguish timeouts, overload, and absent data

Never lump every outcome into a cache miss:

| Outcome | Meaning | Reference handling |
| --- | --- | --- |
| Cache miss | No valid value in cache | May load source if budget remains |
| Loader returns "not found" | Source confirms no record exists | Optionally negative-cache with separate TTL |
| Request timeout | Caller cannot wait any longer | Return timeout/fallback; shared flight may keep running |
| Loader timeout | Source failed to reply within loader deadline | Fail flight, try aborting I/O, clean up, protect source |
| Overload/rejected | No slot or queue capacity for new work | Return overload / circuit-breaker error; do not spawn unbounded loaders |
| Cancelled | Request or flight cancelled per policy | Must distinguish waiter cancellation from owner cancellation |

Never **cache a timeout exception as a "not found" result**. Doing so turns a transient outage into persistent wrong data for the duration of the TTL.

## 10. Late load results, invalidation, and freshness

Suppose `F1` loads product price version 21, yet logically times out; another request starts `F2` and loads version 22 after a database update.

```mermaid
sequenceDiagram
    participant F1 as Loader F1
    participant R as Registry/Cache
    participant DB as Database
    participant F2 as Loader F2
    F1->>DB: SELECT K (reads V21, slow)
    Note over R: F1 exceeds deadline, removed from registry
    F2->>DB: SELECT K (reads V22)
    DB-->>F2: V22
    F2->>R: PUT K = V22
    DB-->>F1: V21 (finishes late)
    F1->>R: Attempts PUT K = V21
    Note over R: Must reject F1's stale result
```

**Merely removing `F1` from the registry does not protect the cache from a late `PUT`.** When publishing, check generation/fencing tokens or versions and execute the conditional update atomically within the corresponding scope.

A clean policy:

```text
Cache entry = { value, sourceVersion, generation }

On invalidate K:
    increment generation(K) and invalidate entry

When loader wants to publish:
    write only if current generation equals starting generation
    and sourceVersion is not below accepted watermark
```

In a distributed cache, metadata must be durable and shared enough for all instances to obey. If the watermark disappears while an old loader is still running, the guard can vanish. Retaining metadata by TTL must account for **maximum realistic load time** and tasks that refuse to cancel.

**Another separate point:** blocking F1's PUT does not automatically prevent F1 from returning V21 to an old request that started waiting before version 22 committed. If *read-your-writes* or strong read consistency is required, design version verification / re-reads before returning responses within the guaranteed scope.

## 11. Caffeine: async loading and cancellation

Caffeine supports local caching and synchronous/asynchronous loading. With `AsyncLoadingCache`, multiple requests for the same key can share a cache-managed load result, yet **how requests attach timeouts must not break the shared future**.

Illustrative Java example:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

AsyncLoadingCache<String, ProductDto> cache = Caffeine.newBuilder()
    .maximumSize(5_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .executor(boundedExecutor)
    .buildAsync((String sku, Executor executor) ->
        CompletableFuture.supplyAsync(
            () -> repository.fetchWithSourceDeadline(sku), executor)
    );

// This future belongs to the shared cache load for the key:
CompletableFuture<ProductDto> shared = cache.get("SKU-42");

// Create a separate future before attaching the request's timeout:
CompletableFuture<ProductDto> requestView =
    shared.thenApply(Function.identity());

return requestView.orTimeout(250, TimeUnit.MILLISECONDS);
```

This snippet assumes `boundedExecutor`, `repository`, and `ProductDto` are defined, and the tail sits inside a method returning `CompletableFuture<ProductDto>`. Key points:

- **Never call `orTimeout` directly on `shared`** when requests can have distinct deadlines; `orTimeout` completes the future it is invoked on with a timeout error.
- Request timeout does not automatically ensure the Caffeine loader stopped; you still need real source timeouts, a bounded executor, and monitoring.
- A failed load future is handled according to the provider's error mechanics; verify behavior on your exact Caffeine version and never convert timeouts into success values.
- When the cache is invalidated while a loader is running, test load/write behavior across invalidation under your exact API. If consistency barriers between source transactions and cache are needed, add versioning/generation explicitly.
- `expireAfterWrite` limits entry age after writing; **it does not replace a deadline for an in-flight loader**.

With the synchronous `cache.get(key, mappingFunction)` API, Caffeine coordinates per-key computation to reduce duplicate loads, yet if the mapping function blocks on I/O without a timeout, callers can wait a very long time. When source latency is unstable, separate background loading from request deadlines and consider an async mechanism with clear backpressure.

## 12. Redis: bounding distributed lock waits and handling lease expiry

In multi-instance architectures, single-flight inside one JVM coalesces only local requests. Multiple app instances can still miss together and load from the source. One coordination option is a **distributed lock** with a lease duration:

```redis
# Illustrative example: token must be unique per lock acquisition
SET lock:product:SKU-42 token-abc NX PX 3000
```

If the command returns `OK`, the app holds the lock for up to roughly 3 seconds per Redis expiry (unless a valid renewal mechanism exists). When failing to acquire the lock:

- Never wait forever; use a **lock-wait deadline** and backoff with jitter.
- Recheck the cache after waiting briefly; if another owner succeeded, the request simply reads the cache.
- Past the deadline, return a timeout/fallback instead of creating unbounded waiting threads.

### Releasing the lock must verify the token

Never run a blind `DEL lockKey`: the previous owner's lock may have expired and been claimed by another owner. Unlocking must delete the lock only if the token still matches.

```lua
-- KEYS[1] = lock key, ARGV[1] = owner's token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Running the script within the right Redis scope checks the token and deletes the lock atomically. **Yet an unlock token is not a data-protection fence for source/cache writes.**

### Lock expiry does not mean the old loader stopped

```text
t0: A acquires lock with 3s TTL, starts slow query
t3: A's lock expires, B acquires new lock and loads data V22
t4: B writes cache V22, releases lock
t5: A finishes late with V21, tries writing cache V21
```

Without governing A's write, the stale value can overwrite the newer value. Therefore:

1. Size the lock duration to match the loader deadline; **never treat lock TTL as a job-cancellation mechanism**.
2. If lease renewal is needed, only the valid owner may renew and total hold duration must be capped.
3. Use a **monotonically increasing fencing token** or source version at the write site when ordering guarantees are required, rather than relying only on a random unlock token.
4. Design for Redis disconnects, failover, timeouts, and locks expiring while owners are still running.

Redis does not automatically form an atomic transaction between a database query and the cache. A distributed lock reduces duplicate loads when used properly, yet does not solve every race with source updates.

## 13. Spring Cache: `sync = true` is not a general timeout

Example:

```java
@Cacheable(cacheNames = "productDetails", key = "#sku", sync = true)
public ProductDto getProduct(String sku) {
    return repository.fetchWithSourceDeadline(sku);
}
```

`sync = true` is a hint asking the provider to synchronize same-key loads when supported. Never infer that it automatically provides:

- Timeouts for HTTP requests or database queries;
- Source query cancellation when a client disconnects;
- Cluster-wide loader limits across all application instances;
- Cleanup for hanging I/O tasks;
- Safe invalidation and fencing with source transactions.

If the backend is Caffeine in each JVM, coordination spans only that cache instance; if it is shared Redis, behavior depends on `CacheManager`, `Cache`, and the specific implementation. The same annotation can exhibit different concurrency behavior across environments.

In Spring WebFlux/reactive or async code, understand subscriber/request cancellation and how it propagates to real clients/drivers. A reactive timeout cancels the subscriber, **not necessarily** blocking work running on a separate executor unless written explicitly with cancellation control.

## 14. Fallbacks and stale-while-revalidate when unable to wait

When a request nears its budget, options include:

| Option | When appropriate | What to watch out for |
| --- | --- | --- |
| **Return timeout/error** | High correctness required; no valid value | User experience and retry storms |
| **Return bounded stale value** | Non-sensitive content; business accepts staleness | Must enforce *maximum staleness* and staleness metrics |
| **Stale-while-revalidate** | Return old copy immediately, refresh in background with control | Background loader still needs deadline, concurrency cap, and cleanup |
| **Wait for another owner** | Flight already running and budget remains | Set deadline, avoid tight polling |
| **Bypass cache / read source directly** | Freshness required and source capacity available | Can spike load if many requests bypass simultaneously |

Never use a stale fallback to bypass checks on **access permissions, billing, inventory, or safety constraints** when business rules demand fresh data or source confirmation.

With stale-while-revalidate, responses return very fast yet background loaders still require **deadlines and publish conditions**. If every request tries refreshing the same key while a loader is stuck, the cache can cause a **background stampede** even while user latency looks healthy.

## 15. Monitoring: how do you know tasks are hanging?

Cache hit/miss counts are insufficient to diagnose cancellation and cleanup. Also measure:

| Suggested metric | Question to answer |
| --- | --- |
| `cache_load_inflight` | How many flights are currently loading? Per key or system-wide? |
| `cache_load_oldest_age_ms` | How long has the oldest flight been running? |
| `cache_waiters_active` | How many requests are still waiting on flights? |
| `cache_waiter_timeout_total` | How many waiters exhausted budget while flights kept running? |
| `cache_owner_timeout_total` | How many loaders exceeded their own deadline? |
| `cache_cancel_requested_total` / `cancel_effective_total` | How many cancellations were requested vs. actually stopped the source? |
| `cache_late_result_discarded_total` | How many late results were rejected from publishing? |
| `cache_load_queue_wait_ms` / `load_executor_rejected_total` | Are queues growing or tasks being rejected due to overload? |
| `cache_load_coalesced_total` | How many waiters reused an existing flight's result? |
| `cache_source_qps` / `source_connection_usage` | Does reducing stampedes actually reduce source load? |
| `cache_load_failure_total` / `load_duration_p95_p99` | Are loaders failing or abnormally slow? |

Metric names are illustrative examples to implement, **not default metric names** from Caffeine, Redis, or Spring Cache. Avoid attaching user keys or full object IDs as time-series labels due to cardinality explosion; group by cache name, status, or source type.

### Trade-off example

Suppose 1,000 requests in one second all need key K:

```text
Without single-flight:
  Worst case can spawn nearly 1,000 duplicate source loads

With single-flight in one instance:
  May need only 1 active loader for K
  (other requests wait together for the result)

Yet if the loader hangs for 30 seconds:
  1,000 waiters or waves of new requests can still get dragged down,
  unless each waiter has a deadline and the flight has a bounded lifecycle.
```

Do not report only "saved 999 source reads" while ignoring **p99 wait latency**, waiter timeouts, occupied connections, and recovery after loader failure.

## 16. Testing concurrency scenarios

In tests, use latches/barriers or fake loaders that pause and release deterministically; avoid relying solely on arbitrary `Thread.sleep`.

### 16.1. Waiter timeout does not cancel shared owner

```text
R1 starts flight F1 for K, deadline 100 ms.
R2 joins F1, deadline 600 ms.
Hold loader incomplete past 100 ms.

Assert:
  R1 finishes with timeout/fallback.
  R2 still awaits F1; F1 was not cancelled by R1's timeout.
Let loader finish validly before 600 ms.
  R2 receives result, only one source call.
  inFlight[K] is cleaned up.
```

### 16.2. Hanging loader exceeds deadline

```text
R1 creates F1; fake source stops responding.
Exceed maxLoadAge of F1.

Assert:
  F1 completes logically with timeout error.
  inFlight[K] no longer retains F1 indefinitely.
  System attempts to abort source or accounts for still-live task.
  Real concurrency limit is not exceeded when new requests arrive.
```

### 16.3. Old cleanup does not delete new flight

```text
F1 for K times out and leaves registry.
R2 creates F2 => inFlight[K] = F2.
F1's cleanup callback runs late.

Assert:
  inFlight[K] is still F2.
  No F3 is created just because of F1's callback.
```

### 16.4. Stale result does not overwrite newer copy

```text
F1 reads version 21 but pauses before publish.
Writer commits version 22 and invalidates K.
F2 loads version 22, publishes.
F1 resumes and tries to publish version 21.

Assert:
  Cache does not regress from 22 to 21.
  Late-result rejection count is recorded.
```

### 16.5. High load and source errors

- Many distinct keys miss together: executor/queue do not grow unboundedly.
- Source returns error immediately: in-flight entry is cleaned up and subsequent calls can retry per policy.
- Redis lock expires while owner still runs: old owner cannot delete new owner's lock.
- Client disconnects: only that client's waiter is cancelled unless policy says otherwise.
- App restarts mid-flight: RAM registry vanishes, yet external source/locks may not stop immediately; timeouts and recovery must exist.
- Source is several times slower than deadline: backoff/circuit breaker curbs retry storms.

## 17. Design selection rules

| Question | If the answer is "yes" | What to design |
| --- | --- | --- |
| Many requests reading one hot key? | Stampede risk | Per-key single-flight and proper admission control |
| Request deadlines differ? | One waiter may leave before others | Independent per-waiter futures/timeouts |
| Can the source hang? | Shared future won't finish on its own | Real source timeouts, owner deadlines, bounded executor |
| Multiple instances? | Local registry is insufficient | Multi-instance coordination with deadlines/leases, or accept controlled duplicate loads |
| Updates/invalidations during load? | Old results may PUT late | Generation/version fences and conditional publish |
| Can stale data be served briefly? | Can reduce user errors | Staleness-bounded fallback; never for sensitive data |
| Need zero leaked resources? | Logical cleanup alone is not enough | Track actual threads, connections, permits, and running tasks |

## 18. Self-check

**Question 1.** Two requests A and B share a data-load future. A times out before B. Why should you not call `orTimeout` directly on the shared future with A's deadline?

**Question 2.** A flight is removed from `inFlight` due to timeout, yet its JDBC query keeps running. Has the system released all resources?

**Question 3.** Why should cleanup callbacks use `remove(key, expectedFlight)` instead of `remove(key)`?

**Question 4.** A cache uses `expireAfterWrite(60s)`, yet a loader hangs for 5 minutes before putting. Did the TTL solve the loader timeout?

**Question 5.** A Redis lock has a 3-second TTL. Owner A slows down for 5 seconds, the lock expires, and B acquires a new lock. Why can A calling `DEL lockKey` cause a bug, and how do you release the lock more safely?

**Question 6.** Does single-flight in App A stop App B from loading the same key? Does `@Cacheable(sync=true)` automatically supply deadlines and cleanup for HTTP requests?

**Question 7.** Why should a timed-out flight F1 not be written to the cache by default when it completes late, especially if the source changed version?

**Suggested answers:**

1. `orTimeout` completes the future it is called on with a timeout; if that is the shared future, B is affected too. Create a separate dependent future for A.
2. No. Removing from the registry reflects only logical state; the query/connection still holds resources until it finishes or is actually aborted.
3. A late cleanup callback from F1 must not delete F2 just created for the same key.
4. No. Entry TTL starts when the item is stored per configuration; it does not impose a deadline on an active load task.
5. A's lock may now belong to B; blind deletion deletes B's valid lock. Use a unique token and an atomic token-compare-and-delete operation.
6. Not automatically. Single-flight and `sync=true` usually depend on provider scope; request/source deadlines and lifecycle management must be handled separately.
7. F1 may hold an old version and overwrite a newer one. Check generation/version and enforce atomic publish conditions within the consistency scope.

**Conclusion:** In **DATA_CACHING**, optimizing cache misses with single-flight is only the first step. A reliable mechanism needs **separate deadlines for waiters and loaders**, **owner-scoped cancellation**, **limits on active work**, **registry cleanup that never deletes newer flights**, and **rejection of late invalid results**. Only then does the system reduce source load without turning a cache stampede into unbounded queues, resource leaks, or stale data written back into the cache.
