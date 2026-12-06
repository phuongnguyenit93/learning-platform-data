# Sharing Load Results or Failures Across Concurrent Requests

> **Chapter:** Concurrency  
> **Module:** DATA_CACHING

Caching reduces latency and pressure on databases/APIs when the same data is read repeatedly. Yet when a key has no value or has just expired, dozens of requests can enter the **cache miss** branch together. If every request loads from the source on its own, the system performs a lot of duplicate work. A common solution is **sharing an in-progress load task** (*single-flight*, *request coalescing*) among concurrent requests for the same key.

One point that is easy to overlook: the shared task does not always succeed. If that single load times out, is rejected, or returns an error, **those waiting on it must also receive the corresponding failure outcome**. The system must distinguish source errors from valid empty data, clean up state after errors, and prevent waiting followers from immediately launching a new retry storm.

In the **DATA_CACHING** module, the goal is to reduce latency and source load while controlling **correctness, freshness, and capacity**. This lesson focuses on how to share **the result or failure of a concurrent load**, while connecting to cache keys, TTL, eviction, invalidation, cache-stampede prevention, Caffeine, Redis, Spring Cache, and operational measurement.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe the roles of **leader**, **follower**, **in-flight task**, and their completion lifecycle.
2. Distinguish **sharing a load future** from **caching a value** and **caching an error**.
3. Design propagation of success, not-found, valid null, and source errors to same-key requests.
4. Handle timeouts, request cancellations, thread interrupts, and cleanup without breaking shared work.
5. Use Caffeine APIs, Spring Cache, and a local in-flight table with Redis cache-aside.
6. Avoid retry storms, infinite error loops, wrong cache keys, and post-invalidation overwrites.
7. Test concurrency and evaluate via actual loads, follower counts, failures, p95/p99, and source system load.

## 2. The problem: one key, many requests, one outcome

Suppose key `tenant:acme:product:42` has just expired on TTL. Over the next 80 ms, 100 requests arrive together. One database load takes 100 ms.

**Without sharing the load:**

~~~text
Request 1   -> cache MISS -> DB SELECT product:42 -> response
Request 2   -> cache MISS -> DB SELECT product:42 -> response
Request 3   -> cache MISS -> DB SELECT product:42 -> response
...
Request 100 -> cache MISS -> DB SELECT product:42 -> response

Up to 100 duplicate source operations can occur.
~~~

**Sharing the in-progress task:**

~~~text
Request 1   -> MISS -> leader -> DB SELECT product:42 --+
Request 2   -> MISS -> follower, waits -----------------+
Request 3   -> MISS -> follower, waits -----------------+ -> same completion
...
Request 100 -> MISS -> follower, waits -----------------+

During a concurrent miss burst, there is only one source load for this key
within the scope of the in-flight coordinator.
~~~

If the source succeeds, followers share the **completed value**. If the source fails, they must receive the **failure signal from the shared task**. They must not automatically fire 99 other queries during that same wait.

**Do not misinterpret the effect:** all 99 followers still experienced a cache miss. They do not turn into 99 cache hits. And because they wait on the leader, individual follower latency **does not drop down to cache-hit latency**. The benefit is removing redundant work, reducing resource contention, and keeping the system more stable under load.

## 3. Leader, follower, and in-flight completion

An in-flight map typically takes the form:

~~~text
inFlight = {
  "tenant:acme:product:42" -> Future<LookupResult> (running),
  "tenant:acme:product:43" -> Future<LookupResult> (running)
}
~~~

- **Leader:** the first request to register the task for the key. It actually performs the load and determines the completion state.
- **Follower:** a request that sees the key already has an in-flight task. It waits on the same future/promise instead of starting a second loader.
- **Completion:** the event where the future transitions to a terminal state: succeeded with a value, failed with an error, or cancelled per a defined mechanism.
- **Cleanup:** after the task ends, the in-flight entry is removed. Subsequent requests can read the cache or start a new load.

~~~mermaid
flowchart TD
    A[Request reads cache] --> B{Valid cache entry exists?}
    B -->|Yes| C[Return cached value]
    B -->|No| D{Key already has in-flight task?}
    D -->|Yes| E[Follower registers to wait on same future]
    D -->|No| F[Atomically register leader by key]
    F --> G[Leader rechecks cache when needed]
    G --> H{Value already present?}
    H -->|Yes| I[Complete future with success]
    H -->|No| J[Execute one source load]
    J --> K{Source load succeeded?}
    K -->|Yes| L[Cache valid result per policy]
    L --> I
    K -->|No| M[Complete future with failure]
    I --> N[Clean up in-flight]
    M --> N
    N --> O[Leader and followers receive result or error]
    E --> O
~~~

**Critical condition:** leader election must be **atomic per key** (e.g., `putIfAbsent`). Two requests must never both read "no future yet" and both declare themselves leaders via a non-atomic check-then-act sequence.

## 4. Sharing a result does not mean caching the result

| Concept | When does it exist? | What does it hold? | What is required upon completion? |
| --- | --- | --- | --- |
| **In-flight single-flight** | While a single load is running. | The task/future and completion state. | Clean up properly so later requests proceed per policy. |
| **Successful result cache** | After loading succeeds and a valid entry exists. | Value for reuse across request waves. | TTL/eviction/invalidation decide whether it remains usable. |
| **Negative cache** | After the source confirms the item genuinely does not exist. | Business `ABSENT` value or sentinel. | Usually short TTL and invalidation when the item is created. |
| **Controlled failure cache** | When the system intentionally applies a retry-dampening policy. | Temporary failure state, if explicitly designed. | Extreme care with TTL, scope, recovery, and client messaging. |

A future completed with an error can be observed by **every current follower**. That does not mean the error should stay cached for 5 minutes. Normally, **source exceptions are not cached as successful business data**; the in-flight entry is cleaned up so future requests can recover, while retry frequency is throttled via backoff, circuit breakers, or load limits when necessary.

### Timeline

~~~text
t=0ms   A misses, becomes leader, starts DB call.
t=5ms   B misses, gets same future.
t=8ms   C misses, gets same future.
t=80ms  DB call finishes: FOUND product:42.
t=81ms  Future completes; A, B, C receive data; cache stores value.
t=90ms  D arrives: cache HIT, does not enter the old future.
~~~

If at `t=80ms` the DB times out, A/B/C waiting on the same future receive the failure. If D arrives **after the failed future has been cleaned up**, D can start a new load—which is why you must distinguish **sharing a failure within one burst** from **throttling retries across bursts**.

## 5. Classify outcomes before designing the API

Do not use a bare `null` to express every state:

| Situation | Meaning | Can complete the future as success? | Should it be cached as data? |
| --- | --- | --- | --- |
| `FOUND(product)` | Source confirms the item exists. | Yes. | Yes, if policy allows. |
| `EMPTY(list)` | Source returns a valid empty list. | Yes. | Yes, with appropriate TTL/freshness. |
| `PRESENT_NULL` | Source holds an actually valid null business value. | Yes, via sentinel/explicit type. | Depends on backend and policy. |
| `ABSENT` | Source confirmed the item does not exist. | Yes, via explicit result type. | Can be short-term negative-cached. |
| `FAILURE(timeout/503/DB error)` | Failed to load reliable source state. | **Not a business success.** | Normally **not** cached like `ABSENT`/`EMPTY`. |
| `CANCELLED` | A caller or task was cancelled. | Depends on cancellation scope. | Not a business value. |

A simple result type using Java 17:

~~~java
sealed interface LookupResult
    permits LookupResult.Found, LookupResult.Absent {
    record Found(ProductDto product) implements LookupResult {}
    record Absent() implements LookupResult {}
}
~~~

In this example, the future has type `CompletableFuture<LookupResult>`:

- Load found: complete with `Found`.
- Source confirms non-existence: complete with `Absent`.
- Source load fails: `completeExceptionally(exception)`, **never** convert it into `Absent`.

If you need to distinguish "record exists, value field is null," add a `PresentNull` variant. Note that cache backends often do not support null values directly; an explicit result object avoids ambiguity.

## 6. How should successes and failures be delivered?

Suppose three followers are waiting on a leader:

~~~text
leader:   loadProduct(42)
follower: waits on same completion
follower: waits on same completion
follower: waits on same completion
~~~

When the loader returns `Found(product)`, each follower can read the same immutable value. When the loader throws `SocketTimeoutException` or a business exception, the completion must transition to a failed state.

**Separate two error layers:**

1. **Source load task error:** the technical/domain cause that the in-flight coordinator shares among waiters.
2. **Per-HTTP-request error response:** mapping to an appropriate status/body for each caller. Never blindly expose raw source exceptions or stack traces to clients.

One shared failure can map out as:

~~~text
Leader DB timeout -> CompletionException / ExecutionException
                  -> follower A: HTTP 503 + requestId A
                  -> follower B: HTTP 503 + requestId B
                  -> follower C: HTTP 503 + requestId C
~~~

This lets you **share the failure cause** while preserving **each individual request's** correlation ID, trace/span, deadline, and access permissions. Never cache or share an entire HTTP response carrying another request's metadata, auth tokens, or sensitive details.

### Shared failures can amplify outward

Coalescing loads avoids 100 database calls, yet one leader failure can affect all 100 requests. This is **failure fan-out**, not 100 independent failure causes. Monitoring should track **one failed source load** and **N affected requests** separately without conflating the two metrics.

## 7. A single-flight pattern with CompletableFuture in one JVM

When the cache/backend does not fully support load coalescing with shared failures, you can build an `inFlight` table:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;

public final class SingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
        new ConcurrentHashMap<>();

    public V call(K key, Callable<V> loader) throws Exception {
        CompletableFuture<V> mine = new CompletableFuture<>();
        CompletableFuture<V> existing =
            inFlight.putIfAbsent(key, mine);

        if (existing == null) {
            // Only one leader runs the loader for the managed key.
            try {
                V value = loader.call();
                mine.complete(value);
                return value;
            } catch (Throwable failure) {
                mine.completeExceptionally(failure);
                if (failure instanceof Error error) throw error;
                if (failure instanceof Exception error) throw error;
                throw new RuntimeException(failure);
            } finally {
                // Remove only the entry belonging to this load.
                inFlight.remove(key, mine);
            }
        }

        // Followers do not run the loader.
        try {
            return existing.get();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw e;
        } catch (ExecutionException e) {
            Throwable cause = e.getCause();
            if (cause instanceof Error error) throw error;
            if (cause instanceof Exception error) throw error;
            throw new RuntimeException(cause);
        }
    }
}
~~~

This is an **illustrative mechanism pattern**, not a complete production library. It uses a synchronous loader and lacks source timeouts, in-flight key caps, recursion guards, or backpressure. Callers must ensure properly scoped keys and add monitoring. If the leader hangs in I/O, all followers can wait indefinitely.

### Why is `putIfAbsent` important?

Two requests miss together:

~~~text
Wrong:
  A: if map.get(key) == null -> true
  B: if map.get(key) == null -> true
  A: map.put(key, futureA)
  B: map.put(key, futureB)
  -> both A and B load from the source.

Right:
  A: putIfAbsent(key, futureA) -> null       -> leader
  B: putIfAbsent(key, futureB) -> futureA    -> follower
~~~

### Why clean up in `finally`?

Failed tasks must not linger indefinitely in the in-flight map as permanently failed futures, unless **there is an explicit, time-bounded, recoverable failure-cache policy**. `inFlight.remove(key, mine)` also prevents mistakenly deleting a newer future if an implementation later adds complex timeout/replacement logic.

### A small state-transition window

In this pattern, the future completes **before** the in-flight entry is removed. A request arriving in that tiny window can receive the already-finished completion instead of starting a new round. That is usually acceptable within a single burst of contending requests. Do not interpret this design as guaranteeing strictly one load across **all requests at all times**.

## 8. Combining with Redis cache-aside

Redis `GET`/`SET` does not automatically coalesce repository calls across missing requests. You can combine a **shared cache** with **local single-flight**:

~~~java
private final SingleFlight<String, LookupResult> flights =
    new SingleFlight<>();

LookupResult getProduct(String tenantId, long id) throws Exception {
    String key = tenantId + ":product:" + id;

    // Cache adapter returns null ONLY when no mapping exists.
    LookupResult cached = redisAdapter.get(key);
    if (cached != null) return cached;

    return flights.call(key, () -> {
        // Recheck after a leader is elected.
        LookupResult secondRead = redisAdapter.get(key);
        if (secondRead != null) return secondRead;

        // Repo returns Found/Absent; source errors throw exceptions.
        LookupResult loaded = repository.lookup(tenantId, id);

        Duration ttl = loaded instanceof LookupResult.Absent
            ? Duration.ofSeconds(15)
            : Duration.ofMinutes(5);

        redisAdapter.put(key, loaded, ttl);
        return loaded;
    });
}
~~~

In this example, `redisAdapter` and `repository` are hypothetical abstractions. You must clarify:

- The Redis adapter returns `null` **only** on cache miss, never using null to represent a valid `ABSENT`.
- `repository.lookup` returns `LookupResult` on query success and **throws an exception** on database timeout or error.
- `redisAdapter.put` can fail after the source read succeeded. Decide: return the loaded result while recording a cache error, or treat the whole operation as failed? There is no single answer for every domain.
- If Redis fails on the initial read, the fallback policy must be explicit; never treat every Redis read exception as equivalent to a cache miss.
- The `flights` table only coalesces requests **within one instance**. Multiple instances can still create separate leaders even when sharing Redis.

**Important:** TTL figures of 15 seconds and 5 minutes are illustrative, not universal defaults. Negative caches must be invalidated when new products appear, and detail caches must be updated/deleted properly after commit.

## 9. Source load succeeds but cache write fails: what to share?

A load can have two outcomes:

~~~text
1. DB SELECT succeeds -> got ProductDto version 9.
2. Redis SET times out -> unknown whether the entry was written.
~~~

If the API contract only requires **returning correct data**, failing the entire request just because Redis could not be written can unnecessarily hurt availability. One option is:

1. Leader loads from the source and gets a reliable result.
2. Attempt to write the cache; on error, **increment metric / log** `cache_write_failure`.
3. Complete the future with the **source result** so followers share it, if correctness is not violated.
4. Do not pretend a cache hit occurred; subsequent requests may need to reload or be throttled.

Conversely, if the business requires **cache publication coupled to a mandatory consistency protocol**, a cache write error may fail the overall operation per contract or trigger a controlled fallback. Distinguish **source load failure** from **cache population failure** in both metrics and handling.

Pseudocode:

~~~java
LookupResult loaded = repository.lookup(tenantId, id);
try {
    redisAdapter.put(key, loaded, ttlFor(loaded));
} catch (CacheWriteException ex) {
    metrics.cacheWriteFailures().increment();
    logger.warn("Cache population failed", ex);
    // If contract permits: still return loaded.
}
return loaded;
~~~

Never use a broad catch block to **swallow database read errors**. Fallback logic applies only to the specific failure class and consistency requirements defined.

## 10. Caffeine: coalescing successful computations, understanding the error branch

With local Caffeine caching:

~~~java
Cache<String, ProductDto> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

ProductDto getProduct(String tenantId, long id) {
    String key = tenantId + ":product:" + id;

    return products.get(key, ignored ->
        repository.loadProduct(tenantId, id));
}
~~~

`Cache.get(key, mappingFunction)` coordinates entry computation **atomically per key**. On a cache miss, competing mapping functions should not compute **the same key concurrently** under this API. However:

- When the loader succeeds, Caffeine can store the value for subsequent reads to hit.
- If the loader throws an exception, no successful value is cached. Waiting requests can observe the error, **but do not assume all nearby requests always receive the exact same exception from a single loader invocation**; depending on timing and execution, a request arriving right after a failed computation may start a new computation.
- If the loader returns `null`, Caffeine does not store a null mapping. Later requests miss again; use a sentinel for valid not-found if negative caching is desired.
- `get` simplifies value-creation synchronization; if you need to mandate that **all concurrent followers receive the exact same failed completion**, an application-layer future table or an appropriate async API provides clearer control.

This is a key difference between **"not computing the same key concurrently"** and **"every request in a failure window shares one task/future."** Without a defined in-flight scope, fast failures can cause multiple **sequential** computations within the same burst.

### AsyncLoadingCache and shared futures

When a loader returns a `CompletableFuture`:

~~~java
AsyncLoadingCache<String, ProductDto> products =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .buildAsync((key, executor) ->
            repository.loadAsync(key));

CompletableFuture<ProductDto> a =
    products.get("tenant:acme:product:42");
CompletableFuture<ProductDto> b =
    products.get("tenant:acme:product:42");
~~~

`repository.loadAsync` is a hypothetical method returning the load's future. For `get` calls on the same key and same in-progress load, callers can observe **the same asynchronous operation**. If the future completes exceptionally, callers holding that future receive the failure; failed entries are not treated as successful values with a TTL. Calls arriving after the failure is handled/removed from the cache can reload.

**Cancellation:** never blindly call `a.cancel(true)` when one HTTP request stops waiting, because the shared future may still be serving `b` and others. Separate the shared future from per-request promises if independent timeouts/cancellations are needed.

## 11. Spring Cache: `@Cacheable(sync = true)` and its limits

Spring Cache allows:

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1",
               sync = true)
    public ProductDto findDetail(String tenantId, Long productId) {
        return repository.loadProduct(tenantId, productId);
    }
}
~~~

`sync = true` asks the cache provider to **synchronize entry loading for the same key** if supported. With a suitable Caffeine backend, it reduces concurrent method execution on miss. Yet:

1. `sync = true` is a **hint to the provider**; verify the exact cache manager and invocation path.
2. It does not imply a **retained failed future** for all concurrent callers if the loader throws; failure, retry, and exception wrapping depend on the provider.
3. You cannot combine `sync = true` with `unless`; there are also restrictions when declaring multiple caches.
4. Under standard Spring proxies, **self-invocation** bypasses the interceptor so the annotation may not execute.
5. Local Caffeine synchronizes only **one JVM**, not stopping other instances from loading the source concurrently.
6. `@Cacheable` handles cache lookup/load; it **does not** dictate HTTP error/timeout policies, circuit breakers, or correctness while DB transactions are changing.

If a strict requirement says "requests missing together must wait on one future and share a specific failure," build an explicit coordinator in the service or use an async API with well-defined semantics. Do not assume adding the annotation alone solves every retry storm.

## 12. Follower timeouts differ from loader timeouts

Suppose the leader calls the database with a 2-second source timeout. Follower A only has **100 ms** left in its HTTP deadline; follower B has **800 ms**; the leader has **2 seconds** for the source work.

~~~text
t=0ms    leader starts DB query
t=20ms   follower A joins, wait budget 100ms
t=30ms   follower B joins, wait budget 800ms
t=120ms  follower A's deadline expires -> stops waiting and returns timeout
t=240ms  DB completes -> leader and B receive result
~~~

**Follower A timing out does not mean the leader should be cancelled.** If A cancels the shared future, B loses the result even though the DB is about to return. Distinguish:

| Limit type | Applies to | What to do on expiration |
| --- | --- | --- |
| **Request deadline** | An HTTP/RPC caller. | Stop waiting for that caller; do not break the shared future. |
| **Follower wait timeout** | How long a follower accepts waiting for completion. | Return error / choose governed fallback; do not automatically start another loader. |
| **Source I/O timeout** | One leader database/API call. | Complete loader with shared error; source resources must be bounded. |
| **In-flight lease/watchdog** | Lifecycle of a managed task. | Clean up/cancel safely, avoid eternal hangs and avoid removing a newer task. |
| **Retry backoff** | Interval before the next load attempt after an error. | Prevent post-failure requests from immediately hammering the source together. |

In the synchronous `SingleFlight` example, `existing.get()` waits **unboundedly**. Production needs deadlines and overload handling; `existing.get(timeout, unit)` only bounds the follower's wait and **does not stop** a running loader. In async code, wrap the shared future with per-request views for deadlines and avoid turning a follower timeout into shared-source cancellation.

## 13. When the leader is interrupted or the process fails

**Leader throws an exception:** complete the shared future with `completeExceptionally` so followers receive the failure; clean up the in-flight entry after completion.

**Leader thread is interrupted:** if the loader respects interruption, it can throw `InterruptedException`. Preserve the interrupt flag where appropriate and ensure the future is never left incomplete. Never catch and ignore it without completing the future.

**Leader hangs on I/O:** if the source client lacks a timeout, the task can stay in the map forever while followers wait endlessly. Apply source timeouts, deadlines, concurrency limits, slow-task alerts, and conditional cleanup.

**Instance crashes:** all futures in RAM vanish. Requests connected to that instance can fail; surviving/new instances start fresh loads. Local single-flight **does not provide durable task recovery**, nor is it a task queue.

**Multi-instance systems:** if three JVMs miss a Redis key together, there can be three leaders, one per JVM. If cluster-wide synchronization is required, use distributed coordination or accept bounded duplicate loads. Distributed locks must have owners, timeouts/leases, post-lock cache rechecks, and expired-lease guards; they do not automatically broadcast results/errors to every caller.

## 14. Shared errors can trigger subsequent retry storms

Single-flight for 500 requests avoids 499 source calls in one wave, yet if the loader fails and all clients retry after 100 ms, a new wave forms immediately:

~~~text
Wave 1: 500 requests -> 1 leader -> DB timeout -> 500 error responses
                                       |
                                 client retries
                                       v
Wave 2: 450 requests -> 1 leader -> DB timeout -> 450 error responses
                                       |
                                 keeps retrying ...
~~~

Even if each wave issues only one query, **continuous back-to-back queries** keep pressuring a failing or overloaded DB. If 100 distinct keys fail together, hundreds of concurrent leaders can still arise.

Complementary safeguards:

| Mechanism | Role |
| --- | --- |
| **Backoff + jitter** | Prevents clients/leaders from retrying in lockstep at the same timestamp. |
| **Circuit breaker** | Temporarily blocks source calls when error rates cross a threshold, with controlled recovery probing. |
| **Global/key concurrency limit** | Stops too many source loads from running concurrently across distinct keys. |
| **Bounded queue/backpressure** | Caps waiting requests and memory usage. |
| **Retry budget** | Caps total retries, preventing transient errors from multiplying into thousands of requests. |
| **Conditional stale-if-error** | If business rules allow, serves a controlled stale copy when the source cannot load. |
| **Short-lived failure dampening** | Briefly avoids re-calling the source right after a failure, **distinct from absent caching**; requires transparent policy. |

### Should you cache errors for a few seconds?

Never blindly cache `timeout` or `503` as a business value. A **failure dampening** mechanism or `circuit breaker` may deliberately avoid re-calling the source briefly, provided it:

- Clearly separates **FAILURE** from `ABSENT` and `EMPTY`.
- Has an expiration and recovery condition.
- Returns an error status to the request when no valid fallback exists.
- Scopes only **transient** errors appropriately; permission errors, invalid input, or tenant-specific failures must not bleed across scopes.
- Never keeps old errors indefinitely after the source has recovered.

An `ABSENT` confirmed by the source after a successful query can be negative-cached; that is **not** a source failure requiring a circuit breaker.

## 15. Sharing stale fallbacks: when is it allowed?

If the source cannot load but the cache holds an **expired** copy or backup copy, the service may choose *stale-if-error*:

~~~text
At t=0: cached value version 8 reaches normal TTL expiry.
At t=1: many requests miss together, leader tries loading new version.
At t=2: database times out.
If policy permits stale up to 30 seconds:
    return value version 8 with appropriate stale/fallback metadata.
If not permitted:
    return error, do not pretend it is fresh data.
~~~

**Do not assume TTL-expired data is still retrievable** on every cache provider. Caffeine or Redis may have already purged the value; stale fallback requires **designing a backup retention region** or a refresh mechanism that intentionally retains old values.

Data classes easy to consider for stale-on-error: public catalogs, articles, non-critical recommendations. Data classes usually unsafe for stale fallbacks on critical decisions: **balances, quotas, access permissions, inventory used for order confirmation**.

If the leader decides to fall back, it can share a **status-tagged fallback result** with followers. Never silently label an outdated copy as `FOUND_FRESH`; freshness is part of the response contract.

## 16. Wrong key means wrong data and wrong shared errors

Single-flight coordinates **by key**. If a key omits parameters that change the outcome, a request can share work with a **non-equivalent** request.

Unsafe example:

~~~text
inFlight["product:42"] concurrently serves:
  tenant A / product 42
  tenant B / product 42
~~~

If IDs collide across tenants, results can leak cross-tenant. Likewise:

- Same ID but different locale/currency.
- Same endpoint but different filters or permission scopes.
- Same resource but different requested version/snapshot.
- Same username but different privileges or personalized data.

**Rule:** coalesce only requests that by contract **can share the exact same source load and result**. Authorization checks must still run per caller; never let a follower inherit the leader's permissions. Request-specific 403/401 errors must not be shared with callers having different privileges just because they share a resource ID.

## 17. Load coalescing does not replace post-invalidation freshness protection

Suppose A is loading version 8; B updates the DB to version 9 and invalidates the cache; A finishes slowly and writes version 8 into the cache:

~~~text
T1  A: cache MISS, starts DB read version 8.
T2  B: DB COMMIT version 9.
T3  B: invalidates product:42.
T4  A: writes version 8, completes shared future.
T5  A's followers can receive version 8.
T6  Later requests can hit version 8.
~~~

A task can be coalesced cleanly in terms of **load count**, yet still share a **stale result**. Single-flight only guarantees work is not duplicated while running; it **does not guarantee validity after source updates**.

Mitigations depending on the consistency contract:

1. **Per-key version/generation:** the loader binds to the generation read before loading. If the generation advances, old results cannot be published under the new generation.
2. **Version-aware cache write:** write only when the version is not older than an authoritative watermark, using atomic compare-and-write where needed.
3. **Read-your-writes barrier:** post-write requests carry `minVersion` and reject lower results, including completions from an in-flight future.
4. **Read a sufficiently fresh source:** fallbacks from lagging read replicas must not be blindly treated as updated.
5. **TTL and post-commit invalidation:** shrink stale windows, though they do not prevent the race alone.

**A follower requiring a higher version than the leader started loading** cannot automatically accept a lower-version result. You may need to separate flight keys by snapshot/generation or verify version **before returning** and perform a sufficiently fresh read, even if that reduces request coalescing.

## 18. Observing waiting requests and source failures

Monitoring only cache hit rate misses how well single-flight works. Measure:

| Metric | Meaning |
| --- | --- |
| `singleflight_leaders_total` | Times a per-key task actually started. |
| `singleflight_joins_total` | Requests that became followers. |
| `singleflight_inflight_keys` | Keys currently running a task. |
| `singleflight_wait_duration` | p50/p95/p99 duration followers waited. |
| `singleflight_success_total` | Source tasks completed successfully. |
| `singleflight_failure_total` | Source tasks failed, broken down by timeout/connection/5xx. |
| `singleflight_affected_requests_total` | Requests impacted together by a failed completion. |
| `source_load_total` / `source_load_duration` | Source load count and load duration. |
| `cache_write_failure_total` | Cases where source load succeeded but cache population failed. |
| `retry_attempts_total`, `circuit_open_total` | Retry storms and source protection state. |
| `stale_result_rejected_total` | Results rejected because version/generation was too old. |
| `request_latency` and `origin_qps` | Real impact on users and the source. |

Illustrative example over **one burst** of 100 concurrent requests:

~~~text
singleflight_leaders_total increments:          1
singleflight_joins_total increments:           99
source_load_total increments:                   1
source_load_failure_total increments:           1  (if loader times out)
request errors from this completion:          100  (if no valid fallback)
~~~

**One failed source load does not mean only one HTTP request failed.** Conversely, 100 failed requests do not mean 100 failed source queries. Separating both metrics makes incident analysis accurate.

Never use cache keys, user IDs, or tokens as high-cardinality metric labels. Group by service, cache name, source type, error class, and region; detailed logs/traces must be guarded by access permissions and data policies.

## 19. Concurrency testing: deliberately hold the leader so followers join

If a loader runs too fast, 100 requests started together may no longer **overlap in time** when they check the cache. A test saying "100 threads and only one DB call" once the cache is filled **is insufficient** to prove future sharing; it might simply be 99 cache hits.

A good test uses latches/barriers:

~~~text
1. Cache empty, inFlight empty.
2. Create N requests for the same key.
3. Barrier so they start lookup together.
4. Hold leader inside loader via latch so followers can join.
5. Verify active source call count = 1.
6. Release loader with success -> all callers receive same result.
7. Repeat: release loader with exception -> joined callers receive failure.
8. Verify in-flight is cleaned up and later requests can start a new round.
~~~

In JUnit/Java, use `CountDownLatch` to coordinate. To confirm **N-1 callers actually joined**, use a join metric/hook or coordinator barrier; do not infer it merely from threads having started.

### Test A — Success

~~~text
Given: cache MISS for key A.
When: 20 concurrent callers, leader source returns FOUND(v12) after release.
Then:
  1 source load in the burst.
  19 followers actually joined the same future (verified by test join hook).
  All callers receive FOUND(v12).
  Entry cached per policy and inFlight cleaned up.
~~~

### Test B — Failure fan-out

~~~text
Given: cache MISS for key A.
When: 20 concurrent callers, loader throws SourceTimeoutException.
Then:
  1 source load for the joined group.
  All waiting callers receive the corresponding failure.
  Timeout is not cached as ABSENT or EMPTY.
  InFlight does not retain a failed future permanently.
~~~

### Test C — Follower timeout

~~~text
Given: leader takes 400ms; follower A has 50ms deadline, B has 800ms.
When: A stops waiting at 50ms.
Then:
  A receives its own timeout.
  Shared loader continues while demand remains.
  B receives the successful result around 400ms.
~~~

### Test D — Distinct keys do not block each other

~~~text
Given: A and B both cache MISS with distinct keys.
When: loader A is held by a latch; loader B can finish.
Then:
  B does not wait on A just for sharing the cache.
  If a global concurrency limit exists, wait times follow the limit policy.
~~~

### Test E — Failure retry

~~~text
Given: first burst had a source timeout, inFlight was cleaned up.
When: a new request arrives after the error.
Then:
  A new load attempt can start per retry policy.
  Backoff/circuit breaker can intentionally reject early.
  No infinite retry storm or caching errors as data.
~~~

### Test F — Invalidation race

~~~text
Given: leader starts loading version 8.
When: writer commits version 9 and invalidates before leader finishes.
Then:
  Version 8 is not returned/written in violation of consistency contract.
  Version barrier or generation check works properly.
~~~

## 20. Source and caller behavior matrix

| Leader / source task | Waiting followers | Requests arriving after task ends | What to protect |
| --- | --- | --- | --- |
| Succeeds `FOUND` | Receive shared result | Usually cache hit | Key, permissions, freshness. |
| Succeeds `ABSENT` | Receive shared negative result | Negative hit if policy exists | Do not confuse source errors with absent; short TTL and invalidation. |
| Succeeds `EMPTY` | Receive shared empty list | Cache hit if valid | Distinguish valid empty from errors. |
| Source timeout | Receive failure | Can retry per policy | Do not keep exception as data; prevent retry storms. |
| Leader I/O hangs | Need wait deadlines | May keep joining if not cleaned up | Source timeout, bounded in-flight, and backpressure. |
| One follower cancels | Remaining followers' completion unaffected | Depends on loader | Per-caller cancellation; do not auto-cancel shared future. |
| Cache population fails after source success | Receive result or failure per contract choice | May miss again | Separate source success from cache write failure. |
| Stale source result after invalidation | Must check version/generation | Must not cache stale copy against requirements | Prevent stale repopulation. |

**Never share a failure indefinitely.** The purpose of single-flight is **sharing an in-progress load**, not turning a transient outage into a permanent cache state.

## 21. Practical scenarios

### Exercise 1 — Load failure across 50 requests

50 requests miss the same key together. The leader queries the database and throws a timeout after 200 ms; 49 requests joined the future. How many source loads occurred and how many requests can fail? Should the timeout be cached for 10 minutes as `ABSENT`?

**Hint:** one source load, yet up to 50 requests receive failures; never turn a timeout into absent. To throttle retries, use time-bounded backoff/circuit breakers with explicit classification.

### Exercise 2 — Caffeine loader fails very quickly

100 requests start close together, and the `Cache.get(key, function)` loader always throws an exception after just 1 ms. Is it guaranteed the loader is called only once across all 100 requests?

**Hint:** no. A failed loader creates no successful cache mapping; requests arriving after a failure can retry computation. Distinguish synchronizing same-key calls **while the loader is running** from sharing a single completion over a defined window.

### Exercise 3 — Cancelling one follower

Follower A leaves the page after 50 ms; follower B still wants the result, and the leader load takes 150 ms. What is the risk if A calls `cancel(true)` on the shared future?

**Hint:** B can lose the result / receive cancellation too. Separate A's deadline from the shared work and design reference-counted cancellation if truly needed.

### Exercise 4 — Negative caching

The repository returns `Optional.empty()` after a successful query: the product does not exist. Can this result be shared? What differs if the database times out?

**Hint:** an explicit `ABSENT` can be shared and negative-cached with an appropriate TTL; a timeout must be a failure, never completed as "success with empty."

### Exercise 5 — Wrong key

Two tenants both have product ID 42; the coordinator uses only key `product:42`. What risk exists beyond wrong data?

**Hint:** tenant B's follower can receive results or errors tied to tenant A's permissions/context. Use tenant-scoped keys and enforce authorization for every caller.

### Exercise 6 — Coalesced load still returns stale data

The leader read version 8; another writer committed version 9 and invalidated. The leader then completes version 8 for 30 followers. Did single-flight malfunction?

**Hint:** it coalesced loads properly, yet **does not guarantee consistency**. You need versioning/generation and read barriers per your freshness contract.

### Exercise 7 — Redis write fails after source succeeds

The DB returns `FOUND(version=12)`, but Redis `SET` times out. Must you return 503 to all 20 followers?

**Hint:** not necessarily. If the goal is returning correct data and the DB result is trustworthy, you can deliver the result to followers, record a cache-write error metric, and throttle subsequent loads. If cache publication is mandatory by contract, use a dedicated policy; never confuse source load failure with cache write failure.

## 22. Pre-deployment checklist

- [ ] Key encodes tenant, permissions, filters, version, and every parameter that changes the source result.
- [ ] Leader elected atomically per key; no global lock across all keys.
- [ ] Followers actually wait on **the same future/completion** rather than calling the source again.
- [ ] Explicit states exist for `FOUND`/`ABSENT`/`EMPTY`/valid null and **FAILURE**.
- [ ] Source errors propagate as failures, never stored as empty business results.
- [ ] Completions finish and in-flight entries are cleaned up on both success and exception paths.
- [ ] Loaders have timeouts and the system bounds concurrent loads / in-flight keys / waiters.
- [ ] Followers have independent deadlines; cancelling one request does not accidentally cancel shared work.
- [ ] Retry budgets, backoff, jitter, or circuit breakers handle prolonged source errors.
- [ ] Clear policy exists when the source succeeds yet cache writing fails.
- [ ] When using Caffeine/Spring, provider semantics are verified on both success **and error paths**.
- [ ] When using Redis, single-flight in one JVM is understood **not to guarantee** one leader across the cluster.
- [ ] Caller-specific HTTP responses, tokens, or metadata are never shared, especially in multi-tenant environments.
- [ ] Version/generation/read barriers protect against invalidation and write races causing stale results.
- [ ] Leaders, followers, source loads, affected requests, retries, p95/p99, and stale-read incidents are measured.
- [ ] Concurrency tests use latches/barriers ensuring requests truly join the same in-flight task.

## Summary

**Sharing load results or failures across concurrent requests** means multiple requests needing the same key share **one in-flight task**: the leader loads from the source while followers await completion; when the source succeeds they receive the result, and when it fails they receive the **shared task's failure** instead of re-querying the source en masse. Getting this right requires **classifying business outcomes and errors, atomic leader registration, future cleanup, per-caller cancellation/deadlines, and retry-storm prevention**. Caffeine and Spring Cache help synchronize per-key loads, yet require understanding how the provider handles error paths; Redis cache-aside can add in-JVM single-flight without automatically achieving cluster-wide coordination. And even when loaded only once, results must still be verified for **freshness, permissions, and correctness** before serving. Evaluate effectiveness via **avoided source loads, follower counts, failure fan-out, p95/p99 latency, and source load**—not hit rate alone.
