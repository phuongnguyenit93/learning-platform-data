# In-Process Per-Key Request Coalescing

> **Chapter:** Lookup and Loading  
> **Module:** DATA_CACHING

Caching reduces latency and load on databases, APIs, or compute services. However, when a popular key is uncached or its TTL just expired, hundreds of requests can simultaneously observe a **cache miss** and rush to load **the exact same data**. The data source suffers a sudden load spike right when the cache was supposed to protect it. **In-process per-key request coalescing** (*single-flight*) addresses this by letting **one request load**, while other requests arriving concurrently for the same key **wait for the shared result**.

This lesson belongs to the **DATA_CACHING** module, connecting the goals of reducing latency and source load with controlling correctness, freshness, and capacity. Its focus is coalescing concurrent loads per key within **one process**, relating cache keys, TTL, eviction, invalidation, cache stampede mitigation, usage of Caffeine, Redis, and Spring Cache, and measuring operational effectiveness.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify concurrent misses on the same key and why they trigger abnormal source load.
2. Describe the **leader–follower** mechanism: one request loads while remaining requests share the running task.
3. Distinguish **single-flight**, **caching**, concurrency limits, and distributed locks.
4. Use Caffeine APIs, Spring Cache, or a local in-flight map to coalesce loads per key.
5. Handle errors, timeouts, nulls, not-found outcomes, cancellation, and races with invalidation.
6. Measure effectiveness via avoided source loads, follower counts, wait latency, and resource usage.

## 2. How Many Loads Can One Miss Burst Create?

Suppose an endpoint reads `product:42`. One database read takes roughly 80 ms. Just as this key's TTL expires, 200 requests arrive nearly simultaneously.

**Without coalescing:**

~~~text
Request A    -> MISS -> SELECT product:42 -> response
Request B    -> MISS -> SELECT product:42 -> response
Request C    -> MISS -> SELECT product:42 -> response
...
Request 200  -> MISS -> SELECT product:42 -> response

If all reads start before a new entry is written,
nearly 200 duplicate queries can hit the source.
~~~

**With per-key coalescing:**

~~~text
Request A    -> MISS -> LEADER -> SELECT product:42 ---------+
Request B    -> MISS -> FOLLOWER, waits ---------------------+
Request C    -> MISS -> FOLLOWER, waits ---------------------+ -> shared result
...
Request 200  -> MISS -> FOLLOWER, waits ---------------------+

One source load for the concurrent same-key miss burst within one process.
~~~

Coalescing **cuts redundant work**, yet **does not turn followers into instant cache hits**. Followers still wait for the leader to finish. If the leader takes 80 ms, a follower arriving right after it can wait nearly 80 ms. The primary gain is avoiding hundreds of queries competing for source resources, which can improve tail latency and stability under overload.

This example assumes requests **overlap in time**. If they arrive sequentially after the loader finishes, single-flight alone does not save results for reuse; **caching** is what prevents repeated loads across time.

## 3. Three Paths When Looking Up a Key

| State | Valid Entry in Cache? | Load Task Already Running for Key? | Action |
| --- | --- | --- | --- |
| **Hit** | Yes | Irrelevant | Return stored value. |
| **Miss, nobody loading** | No | No | Register as **leader**, load from source. |
| **Miss, load in progress** | No | Yes | Become **follower**, wait for shared result or error. |

The active task table is commonly called an **in-flight map**:

~~~text
inFlight = {
  "tenant:7:product:42" -> in-progress Future<Product>,
  "tenant:7:product:43" -> in-progress Future<Product>,
  "tenant:7:report"     -> in-progress Future<Report>
}
~~~

**Synchronize per key**, never lock all keys globally: product 42 and product 43 can load in parallel. If results depend on tenant, locale, currency, user permissions, or filters, keys must distinguish every relevant context. Coalescing on the wrong key means sharing the wrong data.

~~~mermaid
flowchart TD
    A[Request looks up cache] --> B{Cache hit?}
    B -->|Yes| C[Return stored data]
    B -->|No| D{In-flight loader exists for key?}
    D -->|Yes| E[Become follower]
    D -->|No| F[Atomically register leader]
    F --> G[Re-check cache if needed]
    G --> H{Data now present?}
    H -->|Yes| I[Complete shared task]
    H -->|No| J[Load source and write cache]
    J --> I
    I --> K[Clean up in-flight]
    E --> L[Receive shared result or error]
    K --> L
~~~

When multiple requests arrive together, leader election **must be atomic**; checking `inFlight.get(key) == null` and then inserting a future in two separate steps can let two requests both become leaders. In cache-aside flows, re-checking the cache inside the leader avoids redundant loading if another request populated the cache between the two checks.

## 4. How Does Single-Flight Differ from Caching?

| Mechanism | What Is Held or Coordinated | What It Solves |
| --- | --- | --- |
| **Cache** | Completed, valid results per TTL/eviction. | Avoids reloading across multiple points in time. |
| **Single-flight** | **In-progress load task** for the same key. | Coalesces *concurrent* requests. |
| **Semaphore** | Number of concurrently running loads. | Caps total source pressure. |
| **Rate limiter** | Number of requests permitted per time window. | Bounds rate; does not share results itself. |
| **Distributed lock** | Processing ownership across multiple processes. | Cross-instance coordination with its own costs and risks. |

Timeline:

~~~text
10:00:00.000  A arrives, cache MISS -> leader starts load
10:00:00.005  B arrives, cache MISS -> follower waits on A
10:00:00.008  C arrives, cache MISS -> follower waits on A
10:00:00.080  A finishes, writes cache, B/C receive same result
10:00:01.000  D arrives -> cache HIT, skips single-flight
10:05:00.000  TTL expires -> new miss wave may begin
~~~

Single-flight does not replace TTL and invalidation. If a loader returns `null` that cannot be cached, or the source fails, requests arriving after the task finishes can start a new load wave.

## 5. Using Caffeine to Coalesce Loads Per Key

**Caffeine** is an in-JVM-memory cache. `Cache.get(key, mappingFunction)` provides atomic per-key computation semantics, so concurrent requests for the same key within one instance do not execute independent mapping functions in parallel.

Java example where `ProductDto` and `ProductRepository` are application-defined types:

~~~java
Cache<String, ProductDto> productCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

ProductDto getProduct(String tenantId, long productId) {
    String key = tenantId + ":product:" + productId;
    return productCache.get(key, ignored ->
        repository.loadProduct(tenantId, productId)
    );
}
~~~

Key takeaways:

- Valid entry present: `get` returns the cached value without reloading.
- No entry present: loader runs for the key; concurrent calls for the same key are synchronized.
- Two distinct keys compute independently without a global lock.
- `expireAfterWrite` and `maximumSize` govern entry lifetime and count, **not** freshness guarantees when the database changes.
- A loader throwing an exception creates no successful cache entry. Subsequent requests can retry.
- Caffeine does not store `null` mappings. If a loader returns null, subsequent call waves after completion continue to miss.

### Not-Found Results Need Explicit Representation

If the database returns a valid not-found and you want to avoid repeated queries, return a **non-null** value such as `Absent`:

~~~java
sealed interface LookupResult
    permits LookupResult.Found, LookupResult.Absent {
    record Found(ProductDto product) implements LookupResult {}
    record Absent() implements LookupResult {}
}

Cache<String, LookupResult> productCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .build();

LookupResult findProduct(String tenantId, long productId) {
    String key = tenantId + ":product:" + productId;
    return productCache.get(key, ignored ->
        repository.find(tenantId, productId)
            .<LookupResult>map(LookupResult.Found::new)
            .orElseGet(LookupResult.Absent::new)
    );
}
~~~

Here `repository.find` returns `Optional<ProductDto>` after a **successful** query, and throws an exception on database failure. `Absent` means "source confirmed product does not exist", **not timeout**. The example shares one TTL for brevity; in production, negative caching typically requires a separate TTL, size limits, and invalidation when objects are created.

### LoadingCache and AsyncLoadingCache

`LoadingCache.get(key)` uses a configured loader, fitting synchronous loading. For sources returning `CompletableFuture`, `AsyncLoadingCache` supports sharing load futures per key:

~~~java
AsyncLoadingCache<String, ProductDto> asyncCache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .buildAsync((key, executor) ->
            repository.loadAsync(key)
        );

CompletableFuture<ProductDto> result =
    asyncCache.get("tenant7:product:42");
~~~

`repository.loadAsync` is a hypothetical application method returning a future representing the load. If one HTTP request stops waiting, do not blindly `cancel` a future shared with other followers. Separate per-request deadlines from source I/O timeouts and bound active tasks.

## 6. When You Must Manage In-Flight Tasks Yourself

Suppose cache-aside uses Redis with basic `GET`/`SET` operations. Two closely timed `GET` requests can both miss; Redis does not coalesce two application database reads automatically. You can keep an **in-JVM** `ConcurrentHashMap<K, CompletableFuture<V>>` to share load work.

The following Java 17 pattern uses `putIfAbsent` to elect a leader:

~~~java
import java.util.concurrent.*;

public final class SingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
        new ConcurrentHashMap<>();

    public V execute(K key, Callable<V> loader) throws Exception {
        CompletableFuture<V> own = new CompletableFuture<>();
        CompletableFuture<V> existing = inFlight.putIfAbsent(key, own);

        if (existing == null) { // Leader
            try {
                V value = loader.call();
                own.complete(value);
                return value;
            } catch (Throwable failure) {
                own.completeExceptionally(failure);
                if (failure instanceof Error error) throw error;
                if (failure instanceof Exception ex) throw ex;
                throw new RuntimeException(failure);
            } finally {
                // Remove only the task owned by this attempt.
                inFlight.remove(key, own);
            }
        }

        // Follower: receives the leader's result or failure cause.
        try {
            return existing.get();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw interrupted;
        } catch (ExecutionException wrapped) {
            Throwable cause = wrapped.getCause();
            if (cause instanceof Error error) throw error;
            if (cause instanceof Exception ex) throw ex;
            throw new RuntimeException(cause);
        }
    }
}
~~~

**This pattern only illustrates single-process synchronization.** It omits caching, wait timeouts, key limits, and overload handling. `putIfAbsent` makes leader registration atomic. `remove(key, own)` ensures a leader removes only its own future, avoiding accidentally removing a newer load in extended implementations. `completeExceptionally` propagates the failure cause to followers; `finally` cleans up the task so later requests can retry.

Watch out for three critical cases:

- **Loader recursively calls `execute` on the same key:** the leader can turn into a follower of its own incomplete future, causing deadlock. Avoid this recursion or detect it before waiting.
- **Leader stalls on I/O indefinitely:** the future persists and followers hang; configure source-client timeouts plus corresponding monitoring/cleanup.
- **One follower is interrupted:** that request stops waiting, while the leader and remaining followers can proceed. Never treat one follower's departure as a reason to delete the shared task.

### Combining Single-Flight with Redis Cache-Aside

~~~java
private final SingleFlight<String, ProductDto> flights =
    new SingleFlight<>();

ProductDto getProduct(String key) throws Exception {
    ProductDto cached = redisCache.getProduct(key);
    if (cached != null) return cached;

    return flights.execute(key, () -> {
        // Double-check after entering the leader/follower group.
        ProductDto alreadyLoaded = redisCache.getProduct(key);
        if (alreadyLoaded != null) return alreadyLoaded;

        ProductDto loaded = repository.loadProduct(key);
        redisCache.putProduct(key, loaded, Duration.ofMinutes(5));
        return loaded;
    });
}
~~~

This example assumes the Redis adapter's `getProduct` returns null **only when the key is absent**, while the repository returns a non-null `ProductDto` on success. If the domain allows null or not-found results, use explicit result types/sentinels so misses are never confused with data. Redis connection failures are also not cache misses; handle and measure them separately.

**Limitation:** the `flights` map above lives in **one JVM**. If four instances miss a Redis key simultaneously, each instance can elect its own leader and all four load from the source.

## 7. Spring Cache with @Cacheable(sync = true)

Spring Cache offers `@Cacheable(sync = true)` to ask the cache provider to **synchronize loading for the same key** when supported by the provider. It is an abstraction-level hint, not a promise of cross-instance synchronization.

~~~java
@Configuration
@EnableCaching
public class CacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("products");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5)));
        return manager;
    }
}

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#p0", sync = true)
    public ProductDto getProduct(Long productId) {
        return repository.loadProduct(productId);
    }
}
~~~

Here, when concurrent calls for the same key pass through the **Spring proxy**, the Caffeine backend can coalesce computing one value. Keep in mind:

- `sync = true` supports a limited feature set; it cannot be combined with `unless` or multiple cache names simultaneously.
- Different providers implement it differently; test against your exact `CacheManager`.
- With default Spring proxies, **self-invocation** (another method in the same object calling `getProduct`) can bypass the interceptor.
- Local Caffeine is per-instance. Neither the cache nor per-key synchronization propagates across nodes.
- If products belong to tenants, `key = "#p0"` is safe only if `productId` is globally unique across tenants; otherwise include tenant in the key.

`@Cacheable(sync = true)` coalesces miss loads; `@CacheEvict` and transactions still require proper design to control freshness. Synchronizing loads **does not guarantee** eliminating every read–update race.

## 8. Handling Errors, Timeouts, and Request Cancellation

A failing leader can cause **multiple followers to fail together**. That is sensible when the source is unavailable, yet failures must never be turned into empty or not-found results and cached long-term.

| Event | Desired Behavior | What to Avoid |
| --- | --- | --- |
| Leader loads successfully | Complete future and store valid result. | Writing wrong key or stale value. |
| Leader throws exception | Propagate failure to followers; clean up in-flight. | Caching errors as `[]`, null, or fake `ABSENT`. |
| Leader is very slow | Bound wait times and source timeouts. | Hanging requests or immortal tasks. |
| Follower hits deadline | Stop waiting in that request; keep shared task alive if others still need it. | Canceling shared future for one follower. |
| Redis connection lost | Record cache error, fall back per policy. | Treating every Redis error as a normal miss. |
| Source recovers after error | New requests can retry loading. | Keeping failed futures stuck in in-flight forever. |

A negative `ABSENT` result is valid only after **the source confirmed the object is absent**. If the database times out, the accurate outcome is **FAILURE**, not `ABSENT` or `EMPTY`.

Distinguish **follower wait timeout** from **source task timeout**. Replacing `existing.get()` with `existing.get(timeout, unit)` limits **how long a follower waits**, yet **does not stop the running loader**. The source task still needs HTTP/SQL client timeouts, circuit breakers, or appropriate cancellation controls. When sharing futures, never let one follower's `cancel` break other followers' needs.

Never block holding a broad lock across I/O. With async flows, use futures/promises so other requests register callbacks without tying up synchronous wait threads, paired with limits on active tasks.

## 9. Per-Key Single-Flight Does Not Solve All Concurrent Load

Suppose 10,000 requests arrive simultaneously for **10,000 distinct keys**. There is no duplicate key work to coalesce; the system can still start 10,000 loads. Combine with:

| Measure | What It Solves |
| --- | --- |
| **Per-key single-flight** | Coalesces overlapping requests for the same key. |
| **Concurrency limit / semaphore** | Caps total concurrent source queries. |
| **Bounded queue / backpressure** | Caps waiting requests and memory consumption. |
| **TTL jitter** | Prevents batches of keys from expiring simultaneously. |
| **Early refresh** | Spreads update load before keys expire, if freshness allows. |
| **Stale-while-revalidate** | Cuts read-path waiting using stale copies, if business allows. |
| **Prewarming hot keys** | Prepares frequently accessed results for cold starts. |

Do not pick long TTLs or serve stale data solely to boost hit rate while violating freshness limits. For inventory, balances, or permissions, authoritative source verification at transaction time may remain mandatory.

### Do Not Lock Too Broadly

A global `synchronized` lock around all loads forces `product:42` to wait on unrelated `product:43`. Instead, use **one in-flight task per key**, optionally paired with a semaphore to cap total resources.

### Do Not Let the In-Flight Map Grow Unbounded

Live futures consume memory. If loaders hang or many unique keys arrive, the map can swell. Bound I/O, active keys, queues, and wait times; clean up state on completion; monitor active in-flight keys and waiting followers.

## 10. Race Between Single-Flight and Invalidation

Coalescing loads **does not guarantee consistency** when source data changes:

~~~text
T1  Request A: cache MISS, leader reads product version 8.
T2  Request B: writes database version 9, commits.
T3  Request B: invalidates product:42.
T4  Request A: finishes stale read and writes version 8 into cache.
T5  Request C: cache HIT on version 8 although source is version 9.
~~~

This is **stale repopulation**. Single-flight only minimizes duplicate same-key loads; it does not order **updates against load result publication**.

Options depending on consistency needs:

1. If bounded staleness is allowed: TTL and post-commit invalidation reduce how long stale copies survive, while accepting the race risk.
2. If overwriting newer data must be prevented: use **per-key generation/version** and atomic conditional writes; leaders publish only if version/generation has not changed.
3. If strict consistency is required: serialize loads and updates per key or design ordered cache-update protocols.
4. With transactions: avoid invalidating **before commit**, which lets other requests reload uncommitted versions.

Merely placing a `version` field inside the payload **without checking conditions before writing** does not stop the race. Coordination must also consider local versus distributed cache scopes.

## 11. Single Process Differs from Multiple Instances

Suppose four JVMs behind a load balancer share Redis:

~~~text
                  Redis: product:42 absent
                             |
              +--------------+--------------+
              |              |              |
          Instance A     Instance B     Instance C ... D
            leader A       leader B       leader C     leader D
              |              |              |           |
              +--------------+--------------+-----------+
                             |
                    Database / upstream
~~~

Each JVM sees only futures in its own `inFlight` map. If all four instances receive requests missing the key together, **there can be four leaders** instead of one cluster-wide leader. Shared Redis does not turn `GET` into distributed single-flight.

To coordinate cluster-wide, consider distributed locks, centralized loading, or distributed refresh. Yet distributed locks require timeouts, owner tokens, safe release, lease-expiration handling, and **re-checking the cache after winning load ownership**. If the source tolerates bounded duplicate reads, local single-flight + concurrency limits + TTL jitter is often simpler.

Never claim "each key loads only once" without stating **scope**. The accurate claim is "at most one concurrent load for the same key **within one process's in-flight table**", given implementation and request-overlap assumptions.

## 12. Measuring Operational Effectiveness

Hit rate alone is insufficient: follower requests **all observe a miss** even though only one actually hits the source. Measure separately:

| Metric | Meaning |
| --- | --- |
| `cache_hit_total` / `cache_miss_total` | Requests hitting cache or entering miss path. |
| `singleflight_leader_total` | Times a new load task started. |
| `singleflight_join_total` | Requests that joined an already running task. |
| `inflight_keys` | Keys currently undergoing a load task. |
| `singleflight_wait_duration` | Follower wait duration (p50/p95/p99). |
| `load_started_total` / `load_failure_total` | Actual source loads started and failed. |
| `source_load_duration` | Load duration and tail distribution. |
| `origin_qps`, CPU, database I/O | Source load before and after. |
| `cache_eviction_total`, memory | Misses from insufficient capacity or key churn. |

For example, in a burst of 100 **genuinely concurrent same-key** requests, one leader and 99 followers means up to 99 fewer loads compared to every request loading independently. Yet those 99 followers **are not cache hits**; they entered the miss branch and waited on the leader.

A descriptive ratio is:

~~~text
coalesced_fraction =
    joined_followers / (joined_followers + leaders)

Example: 99 / (99 + 1) = 99% during one burst.
~~~

This is the fraction of requests coalesced **within the single-flight flow**, not the application-wide hit rate. Also monitor source load counts, request p95/p99 latency, error/timeout rates, and CPU/memory of the in-flight table. Never use raw cache keys or user IDs as metric labels due to high cardinality and data-exposure risks.

## 13. Concurrency Test Matrix

Tests must generate **time-overlapping requests**. Running requests sequentially and seeing one load is insufficient: that may simply be cache hits after the first call.

| Scenario | What to Verify |
| --- | --- |
| 20 concurrent misses on **one key** | One leader, followers share result; source sees one load in process. |
| 20 concurrent misses on **20 distinct keys** | Independent keys load in parallel within capacity bounds. |
| Slow 200 ms loader | Followers do not open duplicate same-key queries. |
| Loader throws exception | Error propagates to followers, in-flight cleaned up; next call can retry. |
| Loader returns `null` | Behavior matches cache provider contract without confusing misses with valid nulls. |
| Repository confirms not found | Not treated as error; uses sentinel/negative TTL if needed. |
| One follower hits deadline | Does not cancel shared task for remaining waiters. |
| Hanging loader | I/O timeout exists and futures do not accumulate unboundedly. |
| Invalidation while leader loads | Does not overwrite newer version per chosen consistency rule. |
| Two instances miss Redis together | Up to one leader **per instance** may appear. |
| Same ID across two tenants | Never share tasks or cache values across wrong scope. |

In Java, `CountDownLatch` or `CyclicBarrier` can synchronize multiple requests' starting lines. Have the loader wait on another latch until followers enter the miss path, then release the result. Assert directly against **repository call counts** rather than guessing from runtime duration.

## 14. Common Implementation Mistakes

1. **Non-atomic check-then-act:** two requests both see no future and create two leaders.
2. **Skipping the second cache check:** leader loads unnecessarily after another request just populated the key.
3. **Not cleaning up in-flight on error:** later requests hang or keep receiving stale errors.
4. **Locking the entire cache:** unrelated keys block one another, hurting throughput.
5. **Not bounding active loads:** thousands of distinct keys still cause overload.
6. **Carelessly canceling shared futures:** one follower ruins everyone else's result.
7. **Wrong cache keys:** different tenants or filters receive shared data.
8. **Loader calling the same key recursively:** risks waiting on itself.
9. **Confusing load coalescing with consistency:** ignores load–invalidation races.
10. **Confusing local with distributed scope:** multiple instances still spin up multiple leaders.

## 15. Practice Scenarios

**Exercise 1 — One hot key.** An instance receives 100 simultaneous requests for `product:42` on an empty cache; each source load takes 120 ms. If coalesced cleanly, how many source reads occur during the miss burst? Will followers respond in 1 ms?

*Hint:* One source load occurs; followers wait for the shared result so follower latency still depends on the leader.

**Exercise 2 — Many unique keys.** 2,000 simultaneous requests arrive for 2,000 distinct keys. Why does single-flight barely reduce total loads? What extra mechanisms are needed?

*Hint:* There is no duplicate key work; add concurrency limits, backpressure, memory bounds, source optimization, or batching.

**Exercise 3 — Four instances.** Each instance receives 30 simultaneous requests missing a Redis key. With local single-flight only, at most how many concurrent loads come from these instances?

*Hint:* Up to four leaders, one per JVM; never claim one cluster-wide load.

**Exercise 4 — Source failure.** A loader catches a timeout, returns `List.of()`, and caches it for 10 minutes. What is wrong even though requests were coalesced?

*Hint:* An error was disguised as a valid empty result. Surface failures per failure policy and never cache them as data.

**Exercise 5 — Stale value returns.** A leader reads version 8; an update commits version 9 and invalidates; the leader writes version 8 afterward. Does load coalescing fix this?

*Hint:* No. You need checked generation/version at write time or ordering coordination between loads and updates.

## 16. Implementation Checklist

- Keys sufficiently isolate every context that alters results.
- Leader election is atomic **per key**, never a global lock.
- Appropriate TTL/eviction exists and valid values are cached after successful load.
- Null/not-found results are not confused with cache misses or source errors.
- Futures complete and clean up properly on both success and failure.
- Separate timeout/cancellation policies exist for leader and followers.
- Bounds exist on concurrent loading keys, source connections, and waiting requests.
- Races with invalidation/transactions are checked against consistency requirements.
- Understand single-instance scope and multi-node scaling costs.
- Before/after metrics exist: loads started, follower counts, source QPS, p95/p99, errors, evictions, and memory.

## Summary

**In-process per-key single-flight** lets concurrent requests share **one active load task**, cutting duplicate loads, curbing cache stampedes, and shielding data sources. It **complements** caching: single-flight coalesces active work, while caching stores completed results. Caffeine provides atomic per-key loading via `get(key, loader)`; Spring Cache offers `@Cacheable(sync = true)` when provider-supported; Redis cache-aside apps can add a local in-flight future table. Always handle nulls, failures, timeouts, concurrency limits, and invalidation races, and never mistake a per-JVM in-flight table for cluster-wide coordination. Verify effectiveness via **avoided source loads, follower counts, latency, and correctness**, not hit rate alone.
