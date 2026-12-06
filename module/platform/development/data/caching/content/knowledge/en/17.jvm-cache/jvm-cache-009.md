# Synchronizing Loaders and Handling Computation Errors

> **Chapter:** Caching in the JVM  
> **Module:** DATA_CACHING

A Spring Boot service uses Caffeine to cache product details. Right when a key expires, 60 requests arrive nearly simultaneously. If the code calls `cache.getIfPresent(key)`, sees a miss, and each request calls the repository on its own, the database can absorb 60 duplicate loads. The developer switches to `cache.get(key, loader)` to synchronize computing the value. Then the repository times out. **Who receives the exception? Which request gets to retry? Does the cache retain the error? If one thread cancels while loading, what happens to the other threads?**

Those questions lie at the heart of **loader synchronization and computation error handling in JVM caches**. Coalescing reduces stampedes, yet without understanding loader lifecycles and failure branches, an app can still exhaust threads, storm retries on errors, mistakenly treat `null` as non-existent, or write back stale results after invalidation.

This lesson belongs to the **DATA_CACHING** module: designing caches to cut latency and source load while controlling correctness, freshness, and capacity; practicing keys, TTL, eviction, invalidation, stampede protection, and distributed caching with Caffeine, Redis, and Spring Cache, then measuring operational impact. The **Caching in the JVM** chapter focuses on intra-process behavior: multiple threads sharing one cache, sharing loads, propagating errors, and cleaning up state properly.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **cache lookup**, **cache load**, **leader/follower**, **cached value**, and **in-flight task**.
2. Explain why `getIfPresent → load → put` races while per-key synchronized lookups avoid redundant loads.
3. Properly use Caffeine `Cache.get`, `LoadingCache`, and `AsyncLoadingCache`, and understand their limits when loaders fail.
4. Classify `FOUND`, `ABSENT`, `EMPTY`, valid `null`, exceptions, timeouts, and cancellation.
5. Design exception propagation, cleanup, retry/backoff, timeouts, and request cancellation without accidentally cancelling shared work.
6. Analyze risks of recursive loaders, long locks, thread-pool starvation, invalidation races, and uncommitted data.
7. Measure actual source loads, waiting requests, source errors, GC/CPU, and write concurrency tests that deterministically trigger races.

## 2. Concurrent Cache Misses Are a Synchronization Problem

Suppose key `tenant:acme:product:42` is absent from the JVM:

~~~text
Thread A: getIfPresent(key) -> null
Thread B: getIfPresent(key) -> null
Thread C: getIfPresent(key) -> null

Thread A: repository.load(42) -> DB query #1
Thread B: repository.load(42) -> DB query #2
Thread C: repository.load(42) -> DB query #3

Thread A/B/C: cache.put(key, value)
~~~

Even when `ConcurrentHashMap` guarantees thread safety for individual map calls, **the multi-step sequence is not atomic**. All three threads can observe a miss before any puts a result.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant K as Cache
    participant DB as Database
    A->>K: getIfPresent(K)
    K-->>A: MISS
    B->>K: getIfPresent(K)
    K-->>B: MISS
    A->>DB: load(K)
    B->>DB: load(K)
    DB-->>A: value
    DB-->>B: value
    A->>K: put(K,value)
    B->>K: put(K,value)
~~~

That is a **check-then-act race**. It worsens with expensive loaders: a 200 ms source call on a key receiving 500 requests/sec implies roughly 100 requests arriving inside one load window under uniform traffic. Without coalescing, they blast the source together.

## 3. What Guarantees Does Loader Synchronization Provide?

Synchronized loading aims to stop multiple threads needing the **same key** from executing redundant overlapping computations:

~~~mermaid
flowchart TD
    R[Request reads key K] --> C{Cache has valid value?}
    C -->|Yes| H[HIT: return value]
    C -->|No| F{In-flight loader active for K?}
    F -->|Yes| W[Wait on or attach to active completion]
    F -->|No| L[Register as leader for K]
    L --> S[Leader invokes source loader]
    S --> O{Outcome?}
    O -->|Success and cacheable| P[Publish value with guards]
    O -->|Error| X[Propagate failure; do not cache error as data]
    P --> E[Complete and release in-flight state]
    X --> E
    W --> E
    E --> A[Caller receives value or failure]
~~~

**Scope of guarantees to state explicitly:**

- Typically **per-key**, not locking the entire cache.
- For in-JVM Caffeine, scope is **one cache instance/JVM**. Other pods run their own loaders and Caffeine instances.
- It avoids **overlapping** loads, not guaranteeing a key is loaded **once in the application's lifetime**.
- When a load fails, a request arriving **after the failure** can start a new load attempt.
- A single load does not mean the result is current if the database/replica changed mid-load.

Distinguishing **load synchronization** from **long-lived value caching** is vital. A successful entry carries TTL, capacity, and eviction rules; an in-flight task usually exists only while the source call is running.

## 4. The Wrong Pattern: `getIfPresent` Followed by `put` Across Threads

~~~java
ProductDto getProduct(ProductKey key) {
    ProductDto cached = products.getIfPresent(key);
    if (cached != null) {
        return cached;
    }

    // Wrong if trying to ensure only one loader runs per key.
    ProductDto loaded = repository.load(key);
    products.put(key, loaded);
    return loaded;
}
~~~

The flaw is not that Caffeine lacks thread safety; **each individual API call is safe**, yet the combined flow is non-atomic. If two loaders read at different snapshots:

~~~text
Thread A: reads source version 8, completes slowly.
Thread B: reads source version 9, completes quickly and puts v9.
Thread A: puts v8 last.
~~~

The cache suffers a **version regression**. Loader coalescing reduces one form of contention, yet parallel writes/invalidations still require versions/generations. Never treat loader synchronization as a substitute for consistency.

## 5. Caffeine `Cache.get(key, mappingFunction)`

With synchronous Caffeine caches, `Cache.get(key, mappingFunction)` offers an **atomic lookup-or-compute path per key**. It fits when the loader fetches data synchronously in the same JVM.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record ProductKey(String tenantId, long productId) {}

final class ProductCache {
    private final ProductRepository repository;

    private final Cache<ProductKey, ProductDto> cache =
        Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats()
            .build();

    ProductCache(ProductRepository repository) {
        this.repository = repository;
    }

    ProductDto get(ProductKey key) {
        return cache.get(key, ignored -> repository.load(key));
    }
}
~~~

If a value already exists, `mappingFunction` is skipped. On a miss, Caffeine coordinates computing and installing the result by key, preventing overlapping duplicate loads within that cache instance.

### Limits to Understand

1. `get` can **block callers** while the mapping function executes. Never put unbounded hanging I/O inside a loader.
2. Computations must be **short, bounded, and safe to execute**; slow loaders lengthen wait times for other threads.
3. Never update the same cache in a way that causes recursion or lock cycles inside the mapping function, especially on the **same key**.
4. If the mapping function **returns null**, Caffeine stores no mapping; subsequent reads miss again.
5. If the mapping function **throws an exception**, no value is cached. Later requests retry computation; exceptions are never negative-cached.
6. Caffeine `get` synchronizes only within **this cache instance**. Other instances sharing the database can still load the same key.

**Failure warning:** “one loader per key” does not mean **every request arriving near an error** receives the same exception from one loader call. When a loader fails fast without storing a mapping, subsequent requests can trigger **sequential** attempts even within the same HTTP burst.

## 6. `LoadingCache`: Centralizing the Loader

When every caller shares one loading rule, `LoadingCache` embeds the loader in cache configuration:

~~~java
import com.github.benmanes.caffeine.cache.LoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;

final class ProductLookupCache {
    private final ProductRepository repository;

    private final LoadingCache<ProductKey, ProductLookup> cache;

    ProductLookupCache(ProductRepository repository) {
        this.repository = repository;
        this.cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(3))
            .recordStats()
            .build(key -> repository.lookup(key));
    }

    ProductLookup get(ProductKey key) {
        return cache.get(key);
    }
}
~~~

Here `repository.lookup(key)` is an assumed method returning an explicit result type. Using `LoadingCache` across a service avoids repeating non-atomic **lookup → load → put** code at every call site.

### `Cache.get` vs. `LoadingCache.get`

| Aspect | `Cache.get(key, function)` | `LoadingCache.get(key)` |
| --- | --- | --- |
| Loader declaration | At each call site | Bound to cache at build time |
| Per-key atomicity on miss | Yes, per API semantics | Yes, via Caffeine loader mechanism |
| Consistent loading rules | Depends on call-site discipline | Easier with a centralized loader |
| Null/error handling | Does not store null or exceptions as valid values | Same; subsequent reads may reload |
| Shared policies | Requires service-layer discipline | Convenient for single-source caches |

Never pass **two semantically different mapping functions** to `Cache.get` under the same key/cache name. Request order would decide which value gets cached, corrupting business semantics. Every key must represent one consistent semantic output.

## 7. Not Found, Null, and Computation Errors Are Three Distinct States

Using `null` for everything blurs cache misses, missing records, and failed database queries.

| Source Outcome | Valid Conclusion | Loader Behavior | Cache Long-Term? |
| --- | --- | --- | --- |
| Record found | `FOUND(value)` | Succeeds | Yes, per TTL/size |
| Query succeeded, no record | `ABSENT` | Query succeeded | Short negative cache optional |
| Query succeeded, empty list | `EMPTY(list)` | Succeeds | Yes, per policy |
| Valid business null | `PRESENT_NULL` | Succeeds with explicit type/sentinel | Depends on policy/provider |
| Database timeout / connection error | `FAILURE` | Exception | **Never** store as `ABSENT` |
| Caller cancelled request | `CANCELLED` per caller | Does not mean source failed | Not business data |

Explicit Java 17 representation:

~~~java
sealed interface ProductLookup
        permits ProductLookup.Found, ProductLookup.Absent {
    record Found(ProductDto value) implements ProductLookup {}
    record Absent() implements ProductLookup {}
}

ProductLookup lookup(ProductKey key) {
    return repository.find(key)
        .<ProductLookup>map(ProductLookup.Found::new)
        .orElseGet(ProductLookup.Absent::new);
}
~~~

The loader **returns `new ProductLookup.Absent()`** when the source confirms absence; this non-null Java value can be cached. The loader **throws an exception** when source state cannot be determined. If `PRESENT_NULL` must also be distinguished, add a dedicated variant instead of turning errors into nulls.

### Negative Caches Need Separate Bounds

`ABSENT` typically uses a shorter TTL than `FOUND` because new records can be created afterward. When an `INSERT` commits, invalidate the matching negative entry per contract. Never store a DB 503 error as `Absent` to “shed load”; that **trades correctness for fake hit rates**.

## 8. Handling Exceptions in Synchronous Loaders

When calling:

~~~java
ProductLookup result = cache.get(key, ignored -> {
    return repository.lookup(key); // Can throw a runtime exception.
});
~~~

If the repository throws a runtime exception, no value is cached. Since standard Java mapping functions do not allow checked exceptions directly, wrap transient source errors into a clear semantic exception and map it to an HTTP status:

~~~java
final class SourceUnavailableException extends RuntimeException {
    SourceUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

ProductLookup load(ProductKey key) {
    try {
        return repository.lookup(key);
    } catch (TransientDatabaseException e) {
        throw new SourceUnavailableException(
            "Product source temporarily unavailable", e);
    }
}
~~~

`TransientDatabaseException` is an assumed data-adapter exception. Wrap only appropriate errors; never catch all `Exception`s and return `Absent`. HTTP handlers can map `SourceUnavailableException` to 503 with the caller's correlation ID while **withholding stack traces and internal infrastructure details**.

### Critical Post-Error Behavior

~~~text
t=0   A misses, starts loader.
t=5   B arrives, waits on the active computation.
t=80  A's loader fails.
t=81  Cache still has no valid value.
t=82  C arrives, immediately starts a fresh loader.
~~~

Within one traffic window, a fast-failing loader triggers **repeated sequential attempts**. Caffeine coalesces overlapping work yet supplies no automatic backoff, retry budget, circuit breaker, or temporary failure dampening.

## 9. Why Never Cache a Raw `Throwable`?

A tempting shortcut is storing:

~~~text
cache[key] = {
  value: null,
  error: SourceTimeoutException,
  ttl: 300s
}
~~~

Without careful contracts, users can keep seeing errors for 5 minutes even after the source recovers. Further issues:

- Exceptions carry stack traces, internal causes, or sensitive context.
- Errors tied to one caller/credential must never leak across tenants or permissions.
- Timeouts differ fundamentally from confirmed absence.
- Retaining `Throwable` values pins unnecessary object graphs, hurting heap and GC.
- An error right before DB commit/failover completes can become invalid milliseconds later.

When **failure dampening** is required, define an explicit policy:

~~~text
State: SOURCE_TEMPORARILY_UNAVAILABLE
Scope: appropriate cache group / source / tenant
Retry-after: short, bounded, with recovery probing
Client: receives transient error or valid fallback
~~~

That is a **retry throttling policy**, not caching a `FOUND` or `ABSENT` data value. Implement it with circuit breakers, semaphores, or dedicated failure-dampening state rather than storing exceptions under normal data keys.

## 10. Retrying Inside a Loader Amplifies Load

A coalesced loader should not blindly retry multiple times internally:

~~~text
50 callers for key K
  -> 1 leader
     -> DB query #1 times out
     -> retry #2 times out
     -> retry #3 times out
  -> all 50 callers wait long and still fail
~~~

The source still absorbed **3 calls**, not 1, due to internal retries. If 1,000 distinct keys fail together, the source absorbs 3,000 calls despite having one leader per key.

**Coordinate these together:**

1. Explicit source I/O timeouts.
2. Overall request deadlines so retries never exceed caller patience.
3. Retry budgets (count/time/capacity), separating transient vs. permanent errors.
4. Exponential backoff + jitter to avoid synchronized retries.
5. Circuit breakers and backpressure during widespread source outages.
6. Bounded concurrent source loads across **different keys**.

Never retry permanent failures like invalid input, schema mismatches, or business constraint violations; that only wastes CPU and adds latency.

## 11. Per-Key Synchronization Does Not Cap Total Source Load

Suppose 100 distinct keys miss concurrently. `Cache.get(key, loader)` prevents duplicates **within each key**, yet imposes no ceiling on how many distinct keys load in parallel. If each key runs a JDBC query, the database still absorbs 100 concurrent queries.

A second layer of defense is a **semaphore/concurrency budget** protecting the source:

~~~java
import java.util.concurrent.Semaphore;

final class GuardedLoader {
    private final Semaphore sourcePermits = new Semaphore(16);
    private final ProductRepository repository;

    GuardedLoader(ProductRepository repository) {
        this.repository = repository;
    }

    ProductLookup load(ProductKey key) {
        boolean acquired = sourcePermits.tryAcquire();
        if (!acquired) {
            throw new SourceBusyException("Source load budget exhausted");
        }
        try {
            return repository.lookup(key);
        } finally {
            sourcePermits.release();
        }
    }
}
~~~

`SourceBusyException` and `repository` are assumed components. This **fail-fast** pattern uses non-blocking `tryAcquire()`; another design may allow a bounded timed wait. Across multiple JVMs, 16 permits per JVM means cluster-wide concurrency scales with pod count. Size the **shared source budget**, not just a single pod's cap.

**Never execute unbounded source calls inside global `synchronized`/locks**: serializing all keys makes one slow key A stall unrelated key B. Per-key synchronization combined with a total load budget balances isolation and protection.

## 12. `AsyncLoadingCache`: Using `CompletableFuture` to Share Work

When sources expose async APIs or request threads must not block, `AsyncLoadingCache` manages in-flight futures:

~~~java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

final class AsyncProductCache {
    private final AsyncLoadingCache<ProductKey, ProductLookup> cache;

    AsyncProductCache(ProductRepository repository) {
        this.cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(3))
            .buildAsync((key, executor) ->
                CompletableFuture.supplyAsync(
                    () -> repository.lookup(key), executor));
    }

    CompletableFuture<ProductLookup> get(ProductKey key) {
        return cache.get(key);
    }
}
~~~

`repository.lookup` here is a synchronous call **offloaded to an executor**. This does not convert blocking JDBC into non-blocking I/O: an executor thread remains occupied for the query duration. With true non-blocking clients, the loader can return the client's future directly without tying up a thread.

### What Is Shared?

While a key is loading, `get(key)` calls share **the same async computation** instead of starting redundant loaders. Callers holding the shared future observe its completion:

~~~text
Future<ProductLookup>
    ├── complete(Found(product))
    ├── complete(Absent())
    └── completeExceptionally(timeout/error)
~~~

Upon success, the cache stores the value. When the loading future **completes exceptionally**, Caffeine does not store it as a valid entry and removes the failed load; subsequent requests trigger a new load. Never assume nearby requests share **one** exceptional completion forever once the failed entry has been evicted.

## 13. Future Completion, Error Unwrapping, and API Boundaries

Calling `join()` on a failed future throws `CompletionException` wrapping the root cause; `get()` throws `ExecutionException`. Service APIs should unwrap and classify the **cause** instead of treating the wrapper as the source error.

~~~java
CompletableFuture<ProductLookup> future = cache.get(key);

return future.handle((value, error) -> {
    if (error == null) {
        return mapToHttpResponse(value);
    }
    Throwable cause = unwrapCompletion(error);
    return mapFailureToHttpResponse(cause);
});
~~~

`unwrapCompletion` and the mapping helpers are illustrative abstractions. They must **preserve the underlying cause** for technical logs/traces while returning clean responses to callers; `ABSENT` maps to 404 per business rules, whereas a DB timeout maps to 503/504—never the same status.

### Failure Fan-Out

~~~text
1 source load times out.
20 callers joined that completion.

source_load_failure_total += 1
request_failure_total     += 20 (if no caller has a fallback)
~~~

One loader failure impacts many requests. Conversely, seeing 20 HTTP 503s does not mean the database was queried 20 times. Measure **actual source loads**, **coalesced followers**, and **affected requests** separately.

## 14. Cancelling One Request Must Not Cancel the Shared Future

This is a subtle bug with `AsyncLoadingCache`. Suppose two HTTP requests ask for the same key:

~~~text
t=0   A calls cache.get(K) -> shared future F is loading.
t=5   B calls cache.get(K) -> observes the same F.
t=20  Client A closes connection / hits HTTP deadline.
t=100 Loader finishes; B still wants the value.
~~~

If A's cancellation handler invokes `F.cancel(true)`, A flips **F into cancelled state**, breaking B and every other follower. Even if the underlying driver ignores cancellation, followers lose their completion.

**Rule:** a caller's timeout/cancellation is **private to that caller**. Cancel the shared source load only if the coordinator knows with certainty nobody still wants it and cancellation is safe; in most apps, avoid that premature optimization initially.

| Component | Cancelled When A Disconnects? |
| --- | --- |
| A's own promise/response | **Yes**; stop waiting and release caller resources |
| Shared future serving B | **Not automatically** |
| JDBC/HTTP source operation | Only with an explicit policy, zero remaining interest, and safe cancellation |
| Already stored cache entry | Never merely because one client disconnected |

### APIs That Mutate the Target Future

Certain methods mutate **the exact `CompletableFuture` they are called on**. Calling `orTimeout(...)` or `completeOnTimeout(...)` directly on the shared future can terminate it according to **one** caller's deadline. Instead, wrap it in a **per-caller dependent future** that receives the shared outcome while enforcing an independent timeout.

## 15. Per-Caller Timeout Pattern

A minimal approach creates a per-request “view” `CompletableFuture` with a scheduled alarm, leaving the shared future untouched:

~~~java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static <V> CompletableFuture<V> withCallerDeadline(
        CompletableFuture<V> shared,
        Duration timeout,
        ScheduledExecutorService scheduler) {

    CompletableFuture<V> perCaller = new CompletableFuture<>();

    ScheduledFuture<?> alarm = scheduler.schedule(
        () -> perCaller.completeExceptionally(
            new TimeoutException("Request wait deadline exceeded")),
        timeout.toNanos(),
        TimeUnit.NANOSECONDS
    );

    shared.whenComplete((value, error) -> {
        if (error == null) {
            perCaller.complete(value);
        } else {
            perCaller.completeExceptionally(error);
        }
    });

    perCaller.whenComplete((value, error) -> alarm.cancel(false));
    return perCaller;
}
~~~

This pattern assumes a **lifecycle-managed scheduler** and a positive, non-overflowing `timeout` in nanoseconds. `CompletableFuture.complete(...)` settles once, so whichever arrives first (source completion or deadline) wins without being overwritten. Cancelling `perCaller` leaves `shared` intact.

**Remaining production requirements:**

- Bounded scheduler cleanly shut down on service exit.
- Source operations enforce their own timeouts, not just follower wait caps.
- If a caller cancels, the `whenComplete` callback on `shared` can still retain `perCaller` until `shared` settles; infinitely hung sources leak memory.
- Cap waiting requests instead of attaching hundreds of thousands of callbacks without backpressure.
- `shared` and its value must still obey freshness/version contracts.

Notably, `get(timeout, unit)` on a follower only limits **follower wait time**, not loader execution time. Both deadline layers must be configured.

## 16. Distinguishing Timeout, Interruption, and Cancellation

### Source Timeout

DB or HTTP client exceeds its load budget. The loader must terminate with an error so Caffeine cleans up the failed load state and the app applies retry policies.

### Thread Interruption

A synchronous loader can catch `InterruptedException` while waiting on an interruptible semaphore, queue, or I/O:

~~~java
try {
    return doBlockingLoad();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new SourceUnavailableException(
        "Interrupted while loading source", e);
}
~~~

Here `doBlockingLoad` is an assumed API. Restoring the interrupt flag is standard good hygiene when handling interruptions, though propagation details depend on the framework and call path. **Never swallow an interruption and return empty**: an incomplete source read must never be interpreted as `ABSENT`.

### Future Cancellation

Cancellation is a future/task state, not proof that underlying I/O stopped. `cancel(true)` does not force every HTTP/JDBC driver to abort, especially blocking I/O ignoring interrupts. Measure **active source operations** and manage permits/pools explicitly rather than merely counting cancelled futures.

## 17. Long-Running Loaders Can Starve Thread Pools

Loader synchronization eliminates duplicate calls, not waiting:

~~~text
Tomcat worker pool: 200 threads.
Redis/DB slows to 3 seconds.
100 requests miss the same key:
    1 leader blocks on DB.
    99 followers also block waiting for the load.
=> Most worker threads remain tied up.
~~~

Source queries drop, yet the worker pool can still run dry if many requests **wait** concurrently. This is critical with fixed servlet worker pools or sluggish sources.

### Mitigations

1. Align source timeouts with request deadlines.
2. Cap waiters per key and total keys loading simultaneously.
3. Use proper async/reactive paths where high concurrent I/O is needed; never run blocking JDBC on event-loop threads.
4. Under overload, fail fast or bound queues instead of scaling threads endlessly.
5. Keep circuit breakers and retry budgets separate from per-key synchronization.
6. Monitor worker queue lengths, blocked threads, pool active counts, and p95/p99 wait times.

**Do not adopt async APIs purely for aesthetics:** `CompletableFuture.supplyAsync(() -> blockingJdbcCall(), executor)` shifts blocking onto another pool without removing occupied threads. Size both the executor and DB pool, and reject cleanly when the source slows down.

## 18. Reentrancy, Recursive Loads, and Deadlocks

Never write a loader that queries the cache again for the **same key currently being computed**:

~~~java
// Design flaw illustration; NEVER use in production.
ProductDto broken(ProductKey key) {
    return cache.get(key, k ->
        cache.get(k, ignored -> repository.load(k)));
}
~~~

The outer loader is computing `key` while the inner call waits on or computes **that same key**. Depending on implementation and path, recursive updates/waits trigger runtime exceptions, hangs, or deadlocks; it never magically “reuses the active computation”.

Another hazard is **multi-key cycles**:

~~~text
Thread A loads key X, needs cached key Y.
Thread B loads key Y, needs cached key X.
Both block waiting on each other when loaders are synchronous.
~~~

### Rules to Avoid Wait Cycles

- Loaders should simply fetch from the **authoritative source** with minimal side effects and bounded execution time.
- Never call `get` for the same key inside a mapping function.
- Avoid holding business locks inside loaders that wait on another cache's loader.
- If genuine multi-key dependencies exist, enforce a **strict lock ordering** or compute outside synchronized regions before publishing.
- Never run unbounded network calls inside cache callbacks or maintenance hooks.

**Caffeine does not promise arbitrary cache dependency graphs are deadlock-free.** Dependency graphs must be designed and tested at the application layer.

## 19. `ConcurrentHashMap.computeIfAbsent`: When Is It Appropriate?

Java provides `ConcurrentHashMap.computeIfAbsent` to atomically compute a missing key mapping:

~~~java
ConcurrentHashMap<ProductKey, ProductDto> simple =
    new ConcurrentHashMap<>();

ProductDto value = simple.computeIfAbsent(key, repository::load);
~~~

It avoids check-then-act races and works well for small, process-lifetime caches needing no TTL or eviction. However:

| Feature | `ConcurrentHashMap` | Caffeine |
| --- | --- | --- |
| Atomic compute when absent | Yes | Yes, via `Cache.get`/loader APIs |
| Write/access TTL expiration | Not built in | Yes |
| Size/weight eviction | Not built in | Yes |
| Cache statistics | Build manually | Built-in `recordStats` |
| Async loading / refresh policies | Build manually | Dedicated APIs |
| Capacity, admission, maintenance policies | Must build manually | Provided by cache library |

### Two Critical `computeIfAbsent` Rules

1. The mapping function **must not modify the same map** recursively or contend dangerously during computation; Java warns that recursive updates may fail or throw.
2. If the function returns null or throws, **no mapping is stored**. Fast failures cause subsequent threads to execute the function repeatedly.

Using `ConcurrentHashMap` as a cache without TTL or capacity bounds risks unbounded heap growth under high key cardinality. For real caches, Caffeine is usually far cleaner.

## 20. Spring Cache `@Cacheable(sync=true)` and Synchronization Scope

Spring Cache offers `sync = true` to ask the provider to synchronize loading for a key on misses:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productDetails",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductDto getProduct(String tenantId, Long productId) {
        return repository.load(new ProductKey(tenantId, productId));
    }
}
~~~

**Verify the actual cache provider and call path.** With a properly configured Caffeine cache in Spring, `sync=true` can leverage per-key atomic loading; do not assume every `CacheManager` gives identical guarantees.

Common limitations:

- Cannot combine `sync=true` with `unless` on the same cache operation.
- Multi-cache declarations or combined annotations may have restrictions with `sync=true`; verify your Spring version's exact semantics.
- `sync=true` defines no circuit breaker, retry budget, timeout, or exception-caching policy.
- With default Spring proxies, **self-invocation** inside the same bean bypasses the interceptor.
- Caffeine synchronization covers only one JVM; other pods still load concurrently.
- Spring Cache may cache nulls via wrappers depending on provider settings; never assume `null` has identical semantics to raw Caffeine.

### How Are Errors Shared?

Never treat `sync=true` as **exception caching**. When the method fails, no valid DTO is cached; subsequent requests invoke the method again depending on timing and provider. Use a source/coordinator policy to throttle retries after failures. **Never return `null` on a DB timeout just to avoid throwing an exception.**

## 21. Refresh After Write: Loader Fails While Stale Entry Remains

Caffeine supports `refreshAfterWrite` to make an entry **eligible for refresh** after a duration, distinct from expiration:

~~~java
LoadingCache<ProductKey, ProductDto> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .refreshAfterWrite(Duration.ofMinutes(2))
    .expireAfterWrite(Duration.ofMinutes(10))
    .build(key -> repository.load(key));
~~~

Under typical configuration:

- After `refreshAfterWrite`, when accessed, Caffeine can initiate a refresh (entries are not automatically refreshed at minute 2 if unread).
- While refreshing, readers can keep receiving the **existing value** per refresh semantics.
- On success, the value is replaced per policy.
- On failure, the cache usually **retains the old value** and logs the refresh error rather than replacing it with null or a source error.
- `expireAfterWrite` remains a separate expiration limit; verify how refresh interacts with source contracts in your application.

**Retaining the old value aids availability yet raises freshness concerns.** If the entry exceeds `hardDeadline` or fails a session's minimum version, never return it as fresh simply because refresh failed and the cache kept it.

### Refresh Storms

Many keys warmed together hit refresh eligibility around the same time. Combine controlled refresh scheduling, per-entry TTL jitter where suitable, source concurrency/rate limits, and failure monitoring. Per-key refresh does not replace a global load budget.

## 22. Avoid Caching Results from Uncommitted Transactions

Even a thread-safe synchronized loader can violate **transaction boundaries**:

~~~text
Transaction A:
    UPDATE product:42 price 159000 -> 149000 (uncommitted).
    Call cache.get(product:42, loader).
    Loader reads inside transaction A -> sees price 149000.
    Caffeine publishes price 149000.
    A ROLLS BACK due to constraint.

Request B in same JVM reads cache -> sees 149000 while DB still holds 159000.
~~~

This occurs when a path loads data **modified inside an uncommitted transaction** and publishes it to a shared cache. Loader synchronization does not stop uncommitted values from escaping DB isolation.

Mitigations:

1. Never publish reads executed **inside an uncommitted write transaction** into a cross-request shared cache.
2. In cache-aside, invalidate/update entries after successful commit per policy.
3. With `@Transactional` and `@CachePut`/`@CacheEvict`, verify transaction boundaries and interceptor ordering; “after method” does not always mean “after commit”.
4. For post-commit events, use Spring `@TransactionalEventListener(AFTER_COMMIT)` or transaction-aware caching, plus an outbox when durable delivery is needed.
5. Keep transaction-local temporary state out of JVM-wide Caffeine before commit.

This ensures fast cache hits never compromise transactional correctness.

## 23. Invalidation While a Loader Is Running

A race not solved by synchronized loading alone:

~~~text
T1  Loader A starts reading product version 8.
T2  Writer B commits DB version 9.
T3  B invalidates Caffeine/Redis product key.
T4  A finishes source load of version 8.
T5  A publishes value 8 to cache after invalidation.
T6  Request C can HIT value 8.
~~~

This is **stale repopulation**. Even with one loader per key at a time in a JVM, that loader may start before commit and finish after invalidation.

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Database
    participant K as JVM Cache
    participant B as Writer B
    A->>DB: Read snapshot v8
    B->>DB: COMMIT v9
    B->>K: invalidate key
    DB-->>A: v8 (completes late)
    A->>K: publish v8
    Note over K: Cache can hold v8 again
~~~

### Safeguards

| Mechanism | Effect | Limitations |
| --- | --- | --- |
| **Version-aware publication** | Refuses overwriting v9 with v8 | Needs ordered versions and atomic check/write |
| **Key generation/fencing** | Old-generation loader cannot publish under new generation | Requires accurate generation propagation and lost-event handling |
| **Read-your-writes barrier** | Requests requiring `minVersion` 9 reject v8 | Protects only requests carrying tokens/markers |
| **Sufficiently fresh read source** | Bypasses lagging read replicas when freshness matters | Raises primary load or wait latency |
| **Short TTL + invalidation** | Caps stale window when events arrive | Does not eliminate races or guarantee immediacy |

**Note:** checking `cache.getIfPresent(key)` before `put` is not atomic against concurrent writers. In-memory JVMs can use atomic per-key state/generation CAS; Redis can use Lua scripts/CAS/fencing. Never build a guard out of separate `GET version → PUT value` calls without concurrency control.

## 24. Synchronizing Loaders in Multi-Tier Caches

An application might stack:

~~~text
Thread -> Caffeine L1 -> Redis L2 -> DB primary/replica
~~~

On L1 miss, the L1 loader reads Redis L2, and on L2 miss reads the DB:

~~~java
ProductLookup get(ProductKey key) {
    return caffeine.get(key, ignored -> {
        ProductLookup cachedL2 = redisAdapter.find(key);
        if (cachedL2 != null && freshnessAccepts(cachedL2)) {
            return cachedL2;
        }
        ProductLookup loaded = repository.lookup(key);
        redisAdapter.putWithTtl(key, loaded);
        return loaded;
    });
}
~~~

This is pseudocode; adapter and freshness functions are assumed. It **coalesces L2/DB loads per key within one JVM**, while other app instances still run their own Caffeine instances and loaders:

~~~text
App A (JVM 1): L1 MISS K -> leader A -> Redis MISS -> DB call #1
App B (JVM 2): L1 MISS K -> leader B -> Redis MISS -> DB call #2
~~~

Cluster-wide coalescing requires distributed coordination or accepting bounded duplicate loads. Distributed locks/leases need owners, expirations, crash cleanup, and fencing; they do not automatically **return the same Java future** across JVMs or propagate one shared exception object.

### L2 Failure Does Not Mean Source Failure

If Redis is unreachable while the DB is healthy, policy may bypass L2 and load once per key from the source. Yet if dozens of JVMs all bypass Redis simultaneously, the DB can melt down. Enforce **source load budgets**, timeouts, circuit breakers, and explicit fallbacks. Conversely, a sufficiently fresh Redis HIT can keep serving requests during a brief DB outage within consistency limits.

## 25. CPU, GC, and Waiting Threads: Synchronization Has a Cost

Single-flight is not free:

- Internal synchronization, key lookups, and cache bookkeeping overhead.
- The leader still executes the entire source load.
- Followers block or retain callbacks/futures until the leader finishes.
- Large results increase Caffeine retained heap even while eliminating duplicate load objects.
- Repeated fast failures invoke the mapping function repeatedly, raising allocation and CPU usage.

For instance, 100 threads loading a 2 MiB DTO concurrently without coalescing allocate massive duplicate objects. Coalescing cuts redundant DTO builds, yet retains the **large object graph** longer in cache while HTTP serialization still creates per-request buffers.

### Measure the Right Metrics

| Metric | Question Answered |
| --- | --- |
| `cache_hit_total` / `cache_miss_total` | Ratio of lookups finding a valid value |
| `source_load_total` / `load_duration` | How many source calls occurred and how long they took |
| `inflight_keys` | How many keys are currently loading |
| `followers_waiting` / `join_total` | How many requests coalesced onto active loads |
| `follower_wait_duration` | p50/p95/p99 wait time for completion |
| `load_success_total` / `load_failure_total` | Loader success/error rate by failure class |
| `requests_affected_by_load_failure` | How many requests one source timeout impacted |
| `source_retry_total` / `breaker_open_total` | Whether a retry storm or circuit opening occurred |
| `cache_write_failure_total` | Source succeeded yet cache population failed |
| Allocation MiB/s, JVM heap/GC pause, CPU | Whether coalescing cut cost and kept memory healthy |
| Stale result/version rejects | Whether synchronization accidentally served stale data |

With Caffeine, `recordStats()` surfaces some hit/miss/load/eviction counts. It does not necessarily provide business-defined **follower counts**; add coordinator instrumentation if needed. Never derive follower counts naively by subtracting loader successes from cache misses when windows or semantics differ.

## 26. Concurrency Testing: Catch Real Races, Not Just Sequential Flows

To test synchronized loading reliably, use latches/barriers rather than launching 20 threads and hoping they overlap.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

@Test
void onlyOneOverlappingLoadForSameKey() throws Exception {
    var cache = Caffeine.newBuilder().<String, String>build();
    AtomicInteger loads = new AtomicInteger();
    int n = 16;
    CountDownLatch ready = new CountDownLatch(n);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch loaderEntered = new CountDownLatch(1);
    CountDownLatch releaseLoader = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(n);

    try {
        var callers = IntStream.range(0, n)
            .mapToObj(i -> CompletableFuture.supplyAsync(() -> {
                ready.countDown();
                awaitUninterruptiblyForTest(start);
                return cache.get("K", key -> {
                    loads.incrementAndGet();
                    loaderEntered.countDown();
                    awaitUninterruptiblyForTest(releaseLoader);
                    return "value";
                });
            }, pool))
            .toList();

        if (!ready.await(3, TimeUnit.SECONDS)) {
            throw new AssertionError("Callers not ready");
        }
        start.countDown();
        if (!loaderEntered.await(3, TimeUnit.SECONDS)) {
            throw new AssertionError("Loader not entered");
        }
        assertEquals(1, loads.get());

        releaseLoader.countDown();
        for (var caller : callers) {
            assertEquals("value", caller.get(3, TimeUnit.SECONDS));
        }
        assertEquals(1, loads.get());
    } finally {
        releaseLoader.countDown();
        start.countDown();
        pool.shutdownNow();
    }
}

// Test-only helper; never swallow interrupts like this in production.
static void awaitUninterruptiblyForTest(CountDownLatch latch) {
    boolean interrupted = false;
    for (;;) {
        try {
            latch.await();
            break;
        } catch (InterruptedException e) {
            interrupted = true;
        }
    }
    if (interrupted) Thread.currentThread().interrupt();
}
~~~

This is a **JUnit 5 example**, assuming Caffeine and `@Test` imports, with timeouts to avoid hung tests. It proves **no overlapping source loaders run for the same key while the leader is held**, though it does not prove every follower joined before the leader was released. For deeper verification, instrument wait hooks or use explicit futures to observe shared identity.

### Testing Failures: Do Not Misinfer Semantics

With synchronous `Cache.get`, **do not** assert that all 16 callers receive **the exact same exception from a single loader** when the mapping throws fast; callers arriving after failure can trigger sequential attempts. Verify instead that:

1. Exceptions never turn into `ABSENT` or normal values.
2. Failures do not leave a valid entry cached indefinitely.
3. Retry policies bound source calls under sustained failures.
4. Once the source recovers, a new load succeeds.
5. Metrics accurately distinguish source failures from affected request errors.

### Testing Async Shared Exceptional Completion

With `AsyncLoadingCache`, let the test control the loader future:

~~~java
@Test
void concurrentAsyncReadersObserveSharedFailure() {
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

Add JUnit/CompletableFuture/Caffeine imports in your real test file. Crucially, both A and B obtain futures **before** `pending` completes; afterward, the failed async entry is evicted and new requests trigger fresh loads. Never interpret this test as proving errors stay “cached” across waves.

## 27. Error and Operational Scenarios Test Matrix

| Scenario | What to Verify |
| --- | --- |
| 30 requests for same key while loader runs | Fewer source loads than check-then-act; no duplicate loaders in same cache instance |
| 30 requests arriving after fast exception | Do not assume one shared failure; backoff/circuit breaker blocks tight retry storms |
| Loader returns `null` | Mapping not stored as valid value; `null` not confused with `ABSENT` |
| Loader returns `Absent` | Negative cached per dedicated TTL; invalidated when source creates record |
| Loader throws timeout/503 | Failure propagated; clean HTTP mapping; never cached as empty |
| Cache write fails after source succeeds | Clear fallback/source-return policy; `cache_write_failure` logged separately |
| Follower A hits deadline, B still waits | A does not cancel the shared future serving B |
| Shared source task hangs | Source timeout, bounded waiters, and cleanup trigger properly |
| Loader calls cache for same key | No deadlock/recursive update; design avoids dependency cycles |
| Key A loader slow, Key B can still load | No unnecessary cache-wide locking |
| Many distinct keys miss together | Global/per-source concurrency cap enforces limits |
| Requests from two tenants share same ID | Results and errors never shared under tenant-less keys |
| DB transaction rolls back after loader publishes | Uncommitted data never exposed in JVM-wide cache |
| Loader v8 finishes after v9 invalidation | Never regresses version or serves v8 against contract |
| Async refresh fails | Old value served only within permitted freshness limits |
| 20 JVMs miss same Redis key concurrently | Recognize coalescing is local; bound total source loads |
| Source recovers after circuit breaker opens | Controlled probing/retry; errors not retained indefinitely |
| JVM cache near heap limit | Eviction/GC and loaders avoid OOM or unbounded queues |

## 28. Which API Fits Which Situation?

| Situation | Typical Best Choice | Accompanying Conditions |
| --- | --- | --- |
| Sync loader per key, small/medium values | Caffeine `Cache.get(key, function)` | Source timeouts, TTL/weight, clear runtime error types |
| All callers share one loading source | Caffeine `LoadingCache` | Uniform key semantics; explicit not-found handling |
| Async I/O needing per-key future | Caffeine `AsyncLoadingCache` | Bounded executor; isolate caller timeout/cancel from shared future |
| Spring Cache on query methods | `@Cacheable(sync=true)` if provider supports | Check proxies, `unless` constraints, and error paths |
| Concurrent map only, no TTL/eviction | `ConcurrentHashMap.computeIfAbsent` | No recursion; bound key cardinality externally |
| Must share exact exceptional completion per wave | Explicit per-key future coordinator | Atomic registration, cleanup on settle, bounded waiters/retries |
| Multi-JVM/region concurrent key misses | Distributed coordination or load budgets | Never mistake local single-flight for cluster-wide |
| Source easily overloaded by multi-key misses | Per-source semaphore, rate limit, circuit breaker | Prevent slow loaders from causing request/thread storms |

**Never pick “async” or “distributed locks” just because they sound advanced.** Choose the simplest mechanism satisfying source limits, failure lifecycles, freshness, capacity, and latency goals.

## 29. Practice Exercises

### Exercise A — Atomic Lookup

Three threads call `getIfPresent(key)` concurrently, all see misses, and each calls `repository.load` and `put`. How many source loads can happen? Which API change reduces load?

**Hint:** up to three; switch to `cache.get(key, loader)` or `LoadingCache.get(key)` to coordinate per key within the cache instance.

### Exercise B — Loader Fails Instantly

100 near-simultaneous requests call `Cache.get(key, loader)`; the loader throws an exception in 1 ms. Is there guaranteed to be only one source load across the wave?

**Hint:** no. Because failure stores no valid mapping, requests arriving right after failure can retry immediately. Use backoff/circuit breakers under sustained errors.

### Exercise C — Null or Absent?

Repository returns `Optional.empty()` after a successful query. The service wants to cache 404 for 10 seconds. Should `null` be the cached value? What if the DB times out?

**Hint:** use an `Absent` sentinel with an intentional TTL; `null` creates no standard Caffeine mapping. Timeouts must fail, never map to `Absent`.

### Exercise D — Two Followers and One Cancellation

Async loader F is serving A and B. A hits its HTTP deadline and calls `F.cancel(true)`. What happens to B?

**Hint:** B can receive cancellation/failure of the shared future; give A its own future wrapper and do not cancel F merely because A stopped waiting.

### Exercise E — Permission-Dependent Keys

Two tenants both have product ID 42. Tenant A's loader returns a DTO tailored for A; tenant B joins because the cache key is just `product:42`. Where is the bug?

**Hint:** incomplete key and broken authorization scope; both results and errors get shared wrongly. Keys must include tenant/context affecting output, and permissions must be checked per caller.

### Exercise F — Refresh Failure

Cache holds v8; after two minutes, refresh fails due to DB timeout. Caffeine keeps v8. Can v8 be served indefinitely to an API with a hard 5-minute freshness contract?

**Hint:** no. Enforce hard expiry bounds, bounded error fallbacks, or sufficiently fresh source reads. Availability never overrides freshness contracts.

### Exercise G — Invalidation and Loader

A loader reads v8 before a writer commits v9. The writer invalidates the key; the loader then publishes v8. Does `Cache.get` solve all of this?

**Hint:** no; that is stale repopulation. You need version/generation/fencing and fresh-enough source reads.

### Exercise H — Many Distinct Keys Missing Together

An app uses per-key single-flight, 2,000 distinct keys miss concurrently, and each loader takes a DB connection. Why can the DB still overload?

**Hint:** one leader per key still equals 2,000 leaders. You need global source QPS/concurrency budgets, bounded queues, and backpressure.

### Exercise I — Measuring Failure Fan-Out

One source load times out while 40 requests joined the same future and receive 503. How many `source_load_failures` and how many `affected_requests` do you record?

**Hint:** one source load failure and 40 affected requests (assuming no fallback). Never count 40 database failures.

## 30. Production Readiness Checklist

- [ ] Cache keys include tenant, permissions, filters, locale, version, and every value-affecting parameter.
- [ ] Check-then-act `getIfPresent → load → put` is never used where loader coalescing is required.
- [ ] `Cache.get`/`LoadingCache`/`AsyncLoadingCache` is chosen to match source semantics.
- [ ] Synchronization is strictly **per key**; never lock all keys behind one slow loader.
- [ ] Loaders never call cache for the same key or form cross-key lock cycles.
- [ ] Loaders enforce source timeouts, interruption policies, and clear error types.
- [ ] `FOUND`/`ABSENT`/`EMPTY`/valid-null are separated cleanly from exceptions.
- [ ] Timeouts, 503s, and `Throwable`s are never cached as valid business values.
- [ ] Error paths never wedge keys in-flight forever; subsequent requests can recover.
- [ ] Retry budgets/backoff/jitter, circuit breakers, and concurrent source load caps exist.
- [ ] Shared async futures are never cancelled merely because one caller disconnects.
- [ ] Followers enforce private deadlines without unbounded waiting or unbounded callbacks.
- [ ] Spring `@Cacheable(sync=true)` is verified against provider, proxies, and configuration limits.
- [ ] Uncommitted data from source transactions is never published to shared caches.
- [ ] Version-aware writes/generations prevent late loaders from overwriting post-invalidation data.
- [ ] Multi-tier and multi-JVM caches explicitly scope coalescing and TTLs.
- [ ] `maximumSize`/`maximumWeight` and TTLs prevent cache churn and OOM.
- [ ] Both success paths and **failure paths** are tested with controlled latches and futures.
- [ ] Metrics track real source loads, follower waits, affected requests, retries, GC/CPU, and stale responses.
- [ ] High-cardinality raw cache keys, user IDs, or tokens are kept out of metric labels.

## Summary

**Loader synchronization and computation error handling** in JVM caches serve two paired goals: eliminating duplicate loads when threads miss the same key concurrently and **preserving accurate failure semantics**. Caffeine `Cache.get`/`LoadingCache` coordinates synchronous per-key computations; `AsyncLoadingCache` lets callers on the same key share an in-flight future. On source success, the cache stores the proper value; on timeouts or exceptions, failures must propagate cleanly rather than turning into `ABSENT` or caching errors indefinitely. Requests arriving after failures can reload, requiring **retry budgets, timeouts, circuit breakers, and concurrency caps** to prevent load storms.

Synchronizing loaders **does not guarantee** committed data, stop post-invalidation stale repopulation, or coalesce across JVMs. Combine **properly scoped keys, versions/generations, post-commit invalidation, TTL/eviction, source load budgets, and per-caller cancellation**, verified through deterministic concurrency tests and metrics. A sound cache does more than boast a high hit rate—it **propagates failures accurately, recovers cleanly after outages, protects the source from overload, and refuses to serve corrupted data**.
