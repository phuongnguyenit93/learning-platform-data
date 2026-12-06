# Load Coalescing for the Same Key and Multi-JVM Limits

A product API can receive thousands of requests asking for the same `productId` right as a cache entry expires. If every request queries PostgreSQL independently, **1,000 identical requests can trigger 1,000 queries**, causing connection pool contention, inflating p99 latency, and slowing the data source down. Caffeine provides APIs that **coalesce loading work for the same key within a single cache instance**, commonly called *single-flight*, *request coalescing*, or *load coalescing*.

However, a Spring Boot application running on 20 JVMs has **20 independent Caffeine caches**. If the same key misses across all JVMs, Caffeine can coalesce hundreds of requests **inside each JVM**, yet the source can still receive **20 duplicate loads**. That boundary is crucial to understand before designing **cache stampede** protection for distributed systems.

This lesson belongs to the **Caffeine** chapter in the **DATA_CACHING** module. The goal is to understand load coalescing via `Cache.get`, `LoadingCache`, `AsyncLoadingCache`, and Spring Cache; distinguish **per-key coalescing in one JVM** from **cluster-wide coordination**; know when to use Redis L2, distributed locks, backpressure, refresh, or read-through; and measure outcomes without sacrificing **correctness, freshness, capacity, and resilience**.

## 1. The Problem Begins with Concurrent Cache Misses

Consider a simple cache-aside flow:

```java
ProductView getProduct(ProductKey key) {
    ProductView cached = cache.getIfPresent(key);
    if (cached != null) {
        return cached;
    }

    ProductView loaded = repository.loadProduct(key);
    cache.put(key, loaded);
    return loaded;
}
```

This snippet looks fine when tested with one request. Yet under concurrent threads:

```text
T=0ms   Request A: getIfPresent(k) -> miss
T=1ms   Request B: getIfPresent(k) -> miss
T=2ms   Request C: getIfPresent(k) -> miss
T=3ms   A calls DB
T=4ms   B calls DB
T=5ms   C calls DB
T=150ms A, B, C write back the same result
```

All three requests read the same record yet triggered three source loads. On very hot keys, requests arriving while the source is still responding multiply duplicate loads.

### What Is a Cache Stampede?

A **cache stampede** occurs when many concurrent requests try to reload data simultaneously because the cache lacks a valid entry. Common triggers:

- A key's TTL just expired.
- A writer just invalidated a hot key.
- A key was evicted under RAM pressure.
- Redis/L1 lost data after a restart or failover.
- Autoscaled new instances started cold without warm caches.
- Many users query the same nonexistent ID, repeating a `NOT_FOUND` query.

**Load coalescing** reduces **duplicate concurrent source work for the same key**, rather than turning expired data into valid data or eliminating hits on hot keys that are already cached.

## 2. Quantifying Pressure When a Key Misses Concurrently

Suppose a key receives:

- \(\lambda_k=8,000\) requests/second.
- Source load duration \(L=0.25\) seconds.
- Zero cache hits initially, with requests falling through to the DB.

Under steady arrival rate:

\[
N_{\text{requests in load window}}\approx\lambda_k\times L
\]

\[
N\approx8,000\times0.25=2,000
\]

Roughly **2,000 requests** can arrive within 250 ms before the first load completes. Not every request necessarily fires a DB query due to queues, schedulers, or another cache layer; this is an **inbound pressure estimate** showing why a miss can amplify into thousands of source operations.

Across 20 JVMs with roughly balanced load:

```text
8,000 req/s / 20 JVMs = ~400 req/s/JVM

Within 250ms:
  ~100 requests for same key/JVM

No coalescing:   potentially thousands of queries cluster-wide
Local coalescing: ideally ~1 load/JVM during miss wave
                  -> roughly 20 loads cluster-wide
Distributed coalescing: potentially fewer if coordination succeeds
```

**Keep the two boundaries separate:** Caffeine single-flight cuts load *inside one JVM*; dropping down to **one load across the entire cluster** requires a shared layer or external coordination.

## 3. Four Concepts Never to Confuse

| Concept | Question solved | What Caffeine can do |
| --- | --- | --- |
| **Cache hit** | Is there a valid entry to return immediately? | Reads value in JVM |
| **Single-flight / coalescing** | If multiple callers miss the same key, do they share one load? | Yes, with appropriate APIs, **within the same cache instance** |
| **Eviction / expiration** | When are entries removed for space or age? | Supports `maximumSize`, `maximumWeight`, `expireAfter*` |
| **Invalidation / consistency** | When the source changes, is the old entry still usable? | Provides local delete APIs, but does not auto-detect DB commits or fan out to other JVMs |

**Coalescing is not a cache hit:** followers still **wait** on the running loader. If the loader is slow, all followers suffer that latency; only DB query count drops.

**Coalescing is not correctness:** a loader reading a lagging replica or completing after invalidation can still carry stale data. Freshness and versioning must be designed separately.

## 4. `Cache.get(key, mappingFunction)`: The First Choice

Caffeine provides an API to retrieve or compute a value from a mapping function when absent. Across calls for **the same key on the same cache instance**, Caffeine coordinates computation to avoid redundant concurrent invocations.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.UUID;

record ProductKey(UUID tenantId, UUID productId) {}

record ProductView(UUID productId, String name, long priceMinor,
                   long sourceRevision) {}

class CachedProductReader {
    private final ProductRepository repository;

    private final Cache<ProductKey, ProductView> cache =
        Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats()
            .build();

    CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    ProductView read(UUID tenantId, UUID productId) {
        ProductKey key = new ProductKey(tenantId, productId);
        return cache.get(key, repository::loadProduct);
    }
}
```

Here, `ProductRepository` is an assumed interface/type whose `loadProduct(ProductKey)` method returns `ProductView`. Authorization checks must execute **before** calling `read`; never put permission checks solely inside the loader because the loader skips on cache hits.

### Why Does This Differ from `getIfPresent` Followed by `put`?

Caffeine coordinates per-key computation inside `get(key, mappingFunction)`; manual `getIfPresent → load → put` **provides no atomic load-coalescing contract** across threads.

Equally, never assume Caffeine coalesces **across dissimilar code paths**. If one path calls `get` while another calls the repository directly and calls `put`, both can run concurrent loads. **All load paths for the same data type should funnel through one coordinator.**

### When the Loader Fails or Returns null

- If the loader throws an exception, callers receive the failure per API mechanics; no successful cached entry is stored.
- If the loader returns `null`, Caffeine does not keep `null` as a normal cache hit; subsequent requests can call the source again.
- If hundreds of requests await a failing loader, they can all receive the error and immediately retry: **single-flight does not prevent post-failure retry storms**.
- Negative caching `NOT_FOUND` requires an **explicit sentinel/DTO** with its own TTL, distinct from `null` or timeouts.

**Never wrap a loader in `catch(Exception) { return null; }` and treat null as product-not-found.** That turns source errors into wrong business decisions.

## 5. Caffeine Coalesces per Key, Not Across All Keys in One Queue

When loading three distinct keys concurrently:

```text
Thread A -> get(k1, loader)
Thread B -> get(k1, loader)
Thread C -> get(k2, loader)
Thread D -> get(k3, loader)
```

Ideally:

- A and B share the work for `k1`.
- C still loads `k2` concurrently.
- D still loads `k3` concurrently.

Caffeine does not enforce a global limit like **"at most 20 DB queries across all keys"**. If an API sees 20,000 distinct keys miss together, per-key single-flight barely reduces total loads.

### Protecting the Source with a Dedicated Bulkhead

A source-wide concurrency cap:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

class BoundedProductLoader {
    private final ProductRepository repository;
    private final Semaphore permits = new Semaphore(32);

    ProductView load(ProductKey key) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(80, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new SourceOverloadedException("loader capacity exhausted");
            }
            return repository.loadProduct(key);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new SourceOverloadedException("interrupted", e);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

This illustrates a **per-JVM bulkhead** capping concurrent source loads at 32, not a cluster-wide limit. `tryAcquire` bounds how long callers **wait for a permit**, not the running JDBC query timeout; configure source/HTTP timeouts separately.

If 20 JVMs each hold a 32-permit semaphore, the cluster can still run **640 concurrent loads**. Never call a per-JVM cap "cluster-wide DB protection at 32 queries".

## 6. `LoadingCache` for a Unified Loader

If every entry in a cache region loads identically, use `LoadingCache<K,V>`:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductView> products =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .recordStats()
        .build(key -> boundedLoader.load(key));

ProductView view = products.get(new ProductKey(tenantId, productId));
```

For a given key and cache instance, `LoadingCache.get` uses Caffeine's loading mechanism. It centralizes loading logic, error handling, and load statistics.

Key points to watch:

1. **Do not bypass the loader by calling the repository elsewhere** if you rely on single-flight.
2. **Avoid loaders depending on unkeyed context**, such as locale-dependent pricing keyed only by ID.
3. **Never recursively load the same key** from inside its own loader; depending on the call path, this causes deadlock/recursion errors or broken semantics.
4. **Never hold application locks across loader calls** if DB/invalidation paths also need those locks, preventing lock-order cycles.
5. **Never let callers mutate a cached mutable value**, corrupting data for other readers.
6. **Never equate a succeeding loader with reading the latest source version** when querying lagging read replicas.

`LoadingCache` implements **per-JVM automatic loading**. It creates no network coordination across instances.

## 7. `AsyncLoadingCache`: Multiple Callers Share a Future

Caffeine also supports async caches:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.CompletableFuture;

AsyncLoadingCache<ProductKey, ProductView> asyncProducts =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(() -> boundedLoader.load(key), executor));

CompletableFuture<ProductView> future =
    asyncProducts.get(new ProductKey(tenantId, productId));
```

Concurrent same-key `get` calls on an async cache share the **in-progress async computation**, rather than launching a fresh future/DB load per caller.

### Benefits and Costs

- **Does not block calling threads** while loading, provided callers compose the future asynchronously.
- Cuts duplicate same-key loads and shares completion.
- Requires managing **executors, queue capacity, cancellation, timeouts, and errors**.
- Blocking JDBC still consumes an executor thread; wrapping in `CompletableFuture` does not make it non-blocking I/O.
- On exceptional completion, inspect Caffeine's removal/recovery behavior for failed entries and caller retry logic.
- If one caller cancels a **shared future**, impact depends on how the app exposes futures; avoid letting one HTTP client abort work other followers still await.

### Follower Timeout vs. Loader Timeout

A request with a 100 ms deadline may **stop waiting** on the future after 100 ms while the loader still needs 200 ms to finish. That does not mean the DB query stopped or the entry will not populate.

Good designs separate:

- **Request wait timeout**.
- **Source read timeout**.
- **Total load task timeout**.
- **Task cancellation policy when no consumers remain**.
- **Maximum waiting followers**.

Each affects latency and resources differently. Never give every timed-out follower its own fresh DB retry immediately, or coalescing is defeated.

## 8. Spring Cache `@Cacheable(sync=true)`: Know Its Exact Scope

In Spring:

```java
@Service
class ProductQueryService {
    private final ProductRepository repository;

    @Cacheable(
        cacheManager = "localCaffeineCacheManager",
        cacheNames = "productCard",
        key = "#p0.toString() + ':' + #p1.toString()",
        sync = true
    )
    public ProductView read(UUID tenantId, UUID productId) {
        return repository.loadProduct(new ProductKey(tenantId, productId));
    }
}
```

`sync=true` instructs Spring to ask the cache provider to synchronize value computation per key where supported. With Caffeine properly configured, it aims to stop concurrent same-key loaders **within that JVM's cache instance**.

**Never infer:**

- `sync=true` creates a Redis distributed lock.
- `sync=true` ensures all 20 JVMs run only one DB query.
- `sync=true` guarantees reading the latest DB commit.
- `sync=true` automatically enforces authorization on cache hits.
- `sync=true` freely combines with `unless`, multiple cache regions, or arbitrary cache operations regardless of Spring constraints.

Spring Cache imposes specific version/contract constraints on `sync=true` combinations; check your exact version docs and write integration tests against the real `CacheManager`.

### Proxy and Self-Invocation Pitfall

If another method inside the same bean calls `this.read(...)`, the call **bypasses the Spring cache proxy/interceptor**. `@Cacheable` does not apply and expected coalescing does not run.

Similarly, putting authorization **inside the cached method** lets cache hits skip permission checks. Place authorization in a facade that always runs before cache access, and include tenant plus all output-affecting dimensions in the key.

### Sample CaffeineCacheManager Configuration

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CaffeineConfig {
    @Bean("localCaffeineCacheManager")
    CacheManager localCacheManager() {
        var manager = new CaffeineCacheManager("productCard");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(30_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats());
        return manager;
    }
}
```

This snippet still needs project imports, constructors, and `@EnableCaching` or Spring auto-configuration. Enabling per-JVM caching **does not make the cache a cluster-wide singleton**.

## 9. Two-JVM Scenario: The Ceiling of Local Coalescing

Suppose **two JVMs, A and B**, each receive 100 requests for `p-42` over 200 ms, while a DB load takes 300 ms.

```mermaid
sequenceDiagram
    participant A1 as Requests on JVM A
    participant CA as Caffeine A
    participant B1 as Requests on JVM B
    participant CB as Caffeine B
    participant DB as PostgreSQL
    A1->>CA: 100 requests GET p-42
    B1->>CB: 100 requests GET p-42
    CA->>DB: 1 load p-42 (local leader A)
    CB->>DB: 1 load p-42 (local leader B)
    DB-->>CA: ProductView
    DB-->>CB: ProductView
    CA-->>A1: Followers receive value
    CB-->>B1: Followers receive value
```

When requests overlap cleanly and route through Caffeine's single-flight API, DB queries drop from **200 down to around 2**. This is a **conditional ideal**: evictions, short TTLs, loader errors, mid-flight invalidations, or bypass paths can raise total loads.

### JVM Count Is a Rough Floor, Not a Guarantee

With \(J\) JVMs each running one leader for the same key during one miss wave:

\[
N_{\text{load,cluster}}\approx J
\]

Yet \(J\) is an ideal for **one steady load window**. There is no guarantee cluster loads stay \(\le J\): failures/retries, repeated miss waves, concurrent invalidations, and newly booting pods can push loads higher.

If the source is very expensive or allows only one cluster-wide computation, add another coordination layer or change the data strategy.

## 10. How Does Shared Redis L2 Help Local Caffeine?

A common two-tier pattern:

```mermaid
flowchart LR
    A[API A] --> CA[Caffeine A]
    B[API B] --> CB[Caffeine B]
    C[API C] --> CC[Caffeine C]
    CA -->|miss| R[(Redis L2)]
    CB -->|miss| R
    CC -->|miss| R
    R -->|L2 miss| DB[(PostgreSQL)]
```

Benefits:

- Once JVM A populates Redis L2, later L1 misses on JVM B/C **hit L2** without querying the DB.
- Redis survives independent of API instance lifecycles (subject to infrastructure, TTL, and availability), easing post-deploy cold loads.
- Redis shares values across JVMs that individually see few repeated reads per key.
- Caffeine absorbs Redis GETs on scorching-hot keys.

Still, a **Redis miss does not automatically designate a single leader**:

```text
A: L1 miss, Redis miss -> query DB
B: L1 miss, Redis miss -> query DB
C: L1 miss, Redis miss -> query DB
```

A, B, and C can all miss Redis **before A finishes writing the value**. Redis is a shared cache, **not automatic distributed single-flight** for cache-aside.

### Extra Costs of Two Tiers

You must manage:

- Different L1 and L2 TTLs.
- Post-commit invalidation across all L1 copies and L2.
- Source revisions and stale fills across concurrent loaders.
- Memory across multiple Caffeine replicas.
- Redis network failures, evictions, hot shards, and replica lag.
- Distinct admission and negative-caching policies per tier.

**Never add Redis just to "cure all stampedes".** Measure source loads before/after, verify whether Redis L2 actually raises reuse, and gauge how much distributed coordination is warranted.

## 11. When Is Distributed Single-Flight Needed?

A distributed coordinator brings its own costs and failure modes. Consider it when:

1. A hot key misses across many JVMs simultaneously.
2. **Each source load is very expensive**: heavy aggregations, reports, costly queries, quota-limited third-party APIs.
3. Even after local Caffeine coalescing, total loads (~JVM count) **exceed source capacity**.
4. You can define a **safe coordination key scoped by tenant and representation**.
5. You have timeouts, rollbacks, version guards, and degraded behavior when the coordinator fails.

Distributed locks are unnecessary when:

- Source loads are cheap and 20 parallel JVM loads fit well inside SLO/DB budgets.
- L2 hit rates are high and simultaneous misses are rare.
- Data can be published via snapshots/prewarming instead of on-demand loading.
- Redis coordination overhead exceeds the queries saved.

### Decide From Real Load, Not Slogans

| Concurrent JVMs missing | Cost of one load | Approach to consider |
| ---: | --- | --- |
| 2 | 2 ms DB, ample source headroom | Caffeine single-flight may suffice |
| 20 | 5 ms DB, ample source headroom | Usually favor L2 + monitoring |
| 40 | 700 ms aggregation | Distributed coalescing may pay off |
| 100 | External API capped at 5 req/s | Needs coordination + rate limits; consider precomputing |
| Any | Load has non-idempotent business side effects | Keep side effects out of cache loaders; use authoritative source |

Numbers are **qualitative illustrations**, not rigid thresholds.

## 12. Distributed Locks in Redis: What They Can and Cannot Do

A simple coordination flow:

```text
1. GET cache key -> miss
2. Try SET lock-key owner-token NX PX 3000
3. Acquired lock -> leader reads source
4. Leader writes cache if version is valid
5. Leader releases lock matching owner token

Failed to acquire lock -> follower:
    wait boundedly, re-read cache, backoff+jitter,
    or fallback/degrade per policy
```

Example command:

```redis
SET load-lock:{tenant-A:product-42} "unique-owner-token" NX PX 3000
```

`NX` creates the key only if absent; `PX 3000` sets a 3-second lease. Owner tokens must be **unique per lock acquisition** so one worker never deletes another worker's lock.

### Safe Token-Checked Release

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Never run:

```redis
DEL load-lock:{tenant-A:product-42}
```

without checking ownership. If A's lease expired and B acquired a fresh lock, A must never delete B's lock.

### Locks Do Not Guarantee Once-Only Loading in Every Case

- Leases can expire while loader A is still running; B acquires the lock and loads concurrently.
- A client disconnecting right after `SET NX` may **not know whether the lock succeeded**.
- Redis failover can lose lock state on the new primary depending on replication and timing.
- Oversized lock TTLs stall followers too long; followers need timeouts.
- If a leader crashes before putting the result, followers must recover.
- Code paths bypassing the coordinator can still load redundantly.

Thus, this distributed lock is an **operational duplicate-reduction mechanism**, not absolute proof a side effect runs exactly once cluster-wide.

**Never put financial, authorization, or stock-deduction decisions inside a loader relying solely on a Redis lock for exactly-once guarantees.** Use transactions, unique constraints, idempotency, and source synchronization.

## 13. Race After Lock Expiry: Stale Leader Overwrites Newer Data

An easily overlooked scenario:

```mermaid
sequenceDiagram
    participant A as Leader A
    participant DB as Database
    participant R as Redis lock/cache
    participant B as Leader B
    A->>R: Acquire 3s lease lock
    A->>DB: Read product rev=17
    DB-->>A: rev=17
    Note over A: Worker A stalls > 3s
    Note over R: Lock A expires
    B->>R: Acquire new lock
    B->>DB: Read product rev=18
    DB-->>B: rev=18
    B->>R: Cache put rev=18
    A->>R: Cache put rev=17 (late)
    Note over R: Stale overwrite if using unconditional SET
```

Even though B legally acquired the lock and wrote rev 18, A can wake up after its lease expired. Token-safe lock release **does not block stale cache puts**.

### Version Fencing (Revision Guard)

One approach stores:

- `sourceRevision` inside the payload.
- `minimumKnownRevision` or **version floor** after commits/invalidations.
- **Atomic** compare-and-write `putIfFresh` logic.

Pseudo-contract:

```text
putIfFresh(key, candidateRev, candidateValue):
    if candidateRev < minimumKnownRevision(key):
        reject
    if existingValueRev(key) > candidateRev:
        reject
    otherwise:
        atomically write candidate and its expiration
```

Note that comparing only against **the currently cached value** is **insufficient**: after `DEL`/expiry/eviction, the key can be empty even though the source committed rev 18. A stale reader holding rev 17 finds no rev 18 to compare against.

### Lua Illustration with Same-Slot Version Floor

Assuming **monotonically increasing per-object source revisions**, the cache uses:

```text
product:{tenant-A:p-42}:floor
product:{tenant-A:p-42}:data
```

Both keys share the same hash tag so Redis Cluster allows single-script execution.

```lua
-- KEYS[1]: version floor (highest known revision)
-- KEYS[2]: cached data
-- ARGV[1]: candidate revision, integer string
-- ARGV[2]: serialized payload
-- ARGV[3]: data TTL, positive milliseconds
local candidate = tonumber(ARGV[1])
local floor = tonumber(redis.call('GET', KEYS[1]) or '-1')

if not candidate or not floor or candidate < floor then
    return 0 -- reject late-arriving version
end

-- floor is retained so revision knowledge survives DEL/data expiry.
redis.call('SET', KEYS[1], ARGV[1])
redis.call('SET', KEYS[2], ARGV[2], 'PX', ARGV[3])
return 1
```

**Important:** this illustrative script is only safe when *candidate revisions come reliably from the source*, `floor` is raised on **every protected commit/invalidation**, and **floor metadata is never lost while stale writers exist**. Production implementations must handle TTLs, versioning, schemas, large integer precision (Lua number limits), floor retention/eviction, `DELETE`/tombstones, replication, and Redis failures. For 64-bit revisions exceeding exact Lua number integers, adapt comparison logic accordingly. **Never treat this snippet as a complete strong-consistency solution.**

Keeping `floor` with no TTL grows cardinality and RAM; expiring `floor` early reopens stale-fill windows. Plan retention and durable storage appropriately when strict consistency is required.

## 14. Protecting Loads in Redis Cluster and Multi-Key Operations

Redis Cluster maps keys to **hash slots**, so multi-key scripts/transactions must respect slot rules.

A key group for one object:

```text
catalog:product:{t-A:p-42}:value
catalog:product:{t-A:p-42}:floor
catalog:product:{t-A:p-42}:load-lock
```

Sharing hash tag `{t-A:p-42}` places them in the same slot. Never give **every key for an entire tenant** the same hash tag `{tenant-A}`; one hot tenant will overload a single slot/node.

### Topology Changes Mid-Lock or Mid-Load

During Redis Cluster resharding or failover:

- Clients must follow `MOVED`/`ASK`, refresh topology, and retry boundedly.
- Timeouts during acquire/release do not reveal whether the command ran.
- After failover, an unreplicated lock or version floor may be absent on the new primary.
- If a script touches keys in different slots, `CROSSSLOT` is a **design bug**, not something retries fix.
- Never let all JVMs bypass coordination and stampede the DB just because Redis flickers.

**Distributed coalescing aims to optimize load, not turn Redis into an authoritative transactional database.**

## 15. Backpressure: Bound Both Leaders and Followers

Per-key single-flight reduces query counts, not all resource pressure. Two distinct resource pools exist:

1. **Leaders/loaders:** actual queries holding DB connections, CPU, and network.
2. **Followers/waiters:** waiting requests holding threads, futures, heap, or HTTP connections.

A hot key can have **1 DB load and 50,000 waiting followers**. If followers block threads, the API still runs out of threads.

### Sample Budget

Suppose:

```text
Per JVM:
  max 20 in-flight source loads (across all keys)
  max 500 total waiting followers
  max 250ms waiting for a leader
  max 1,500ms per source load

Cluster-wide:
  16 JVMs
  max local sum = 16 × 20 = 320 source loads
  measured safe DB budget = only 200 in-flight
```

These numbers are **not default recommendations**. The example shows a **20-per-JVM cap is not enough** to keep the cluster under 200. Set service-wide quotas, coordination, or per-pod budgets from real capacity.

### Handling Excess Followers

Depending on business rules:

- Return `503 Service Unavailable` or appropriate retry status with `Retry-After` if contracted.
- Serve **bounded stale values** if policy permits.
- Return a degraded response without faking live accuracy.
- Wait with a timeout then retry with backoff/jitter—never busy-loop.
- Use bounded queues or async APIs for genuinely slow operations.
- Never spawn new DB loads for excess followers.

**Successful coalescing does not guarantee good p99.** If the leader is very slow, all followers wait together; monitor leader duration and waiter p99 separately.

## 16. When Loaders Fail: Stopping a Second Retry Wave

Scenario:

```text
1,000 requests miss together
  -> single-flight collapses to 1 loader
  -> loader DB times out at T=500ms
  -> all 1,000 callers receive the error
  -> all callers retry immediately
  -> a second stampede begins
```

Coalescing helps the first wave, yet **does not coordinate the retry wave**.

Mitigations:

- Exponential backoff **with jitter** and max retry counts.
- Circuit breakers when the source fails continuously.
- Optional **short error cooldown** to dampen retry storms, without turning errors into `NOT_FOUND`.
- Bounded queues/waiters.
- Overall request + retry deadlines.
- Separating retryable from non-retryable errors.
- For scorching-hot keys, a single coordinated refresh with controlled delay.
- Fast-fail when the source is saturated.

**Never negative-cache DB timeouts as product absence.** Negative caching only applies to verified `NOT_FOUND` within tenant/business scope with explicit TTL and invalidation.

## 17. Coalescing During Refresh vs. During Cache Miss

Caffeine supports `refreshAfterWrite` on suitable loading caches. It makes an entry **eligible to refresh** before expiry forces a miss reload:

```java
LoadingCache<ProductKey, ProductView> cache =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .refreshAfterWrite(Duration.ofSeconds(20))
        .expireAfterWrite(Duration.ofSeconds(30))
        .build(key -> boundedLoader.load(key));
```

Distinguish clearly:

- **Mandatory load on cache miss:** no valid entry exists; callers may have to wait.
- **Refresh within hard deadline:** attempts loading a fresh copy while callers keep using the current value **if business rules permit**.
- **Slow refresh past deadline:** must not keep treating the old copy as valid just because a refresh is running.
- **Failed refresh:** never extends the source hard deadline from an unverified attempt.

### When Does Refresh Start?

`refreshAfterWrite(20s)` does not fire a timer for every key at second 20. In `LoadingCache`, refreshes typically **trigger on access past the threshold**. Without traffic, keys may expire without refreshing.

For hot keys, access-triggered refresh fires promptly; for cold keys, scheduled prewarming rarely pays off. If a scheduler on 20 JVMs refreshes the same key simultaneously, it can still trigger **20 loads**, so manage distributed ownership when loads are expensive.

## 18. Consistency: Single-Flight Does Not Guarantee the Latest Data

Example:

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Caffeine
    A->>DB: SELECT product rev=17
    DB-->>A: rev=17
    W->>DB: UPDATE rev=18; COMMIT
    W->>C: invalidate(product)
    A->>C: rev=17 result returns late
    Note over C: Requests may receive stale data; stale fill needs a policy
```

Caffeine prevents duplicate loaders **within the same cache instance**; it cannot prevent the DB from changing mid-load. Cache behavior after `invalidate` depends on exact operations and synchronization, yet **a response already handed rev17** also fails if the caller needed rev18.

### Three Common Consistency Contracts

| Contract | Requirement | Cache impact |
| --- | --- | --- |
| **Bounded eventual freshness** | Staleness capped at N seconds | TTL, invalidation, and measure commit-to-visible |
| **Read-your-writes** | After writing rev18, actor reads at least rev18 | Pass `minRevision`, bypass lower entries |
| **Authoritative transaction decisions** | Final price/stock deduction/sensitive auth must be exact | Never rely solely on cache hits; verify at DB/source |

**Reducing source queries** is only a win if responses still satisfy the chosen contract.

### `minRevision` for Requests Needing Fresh Data

```text
readProduct(key, minRevision=18):
    hit = Caffeine.getIfPresent(key)
    if hit != null and hit.revision >= 18 and notExpired(hardDeadline):
        return hit

    # Do not serve cached rev17 to satisfy this request.
    loaded = authoritativeSource.loadAtLeastRevision(key, 18)
    return loaded
```

This is pseudocode. True read-your-writes requires a source capable of returning sufficiently fresh revisions (e.g., primary or waiting on replica replay), plus put paths guarded against regression. **Plain `cache.get(key, loader)` has no awareness of an external `minRevision`**; build explicit methods and validation.

## 19. Cache Key Scope and Authorization Cannot Be Skipped

Coalescing is safe only if callers sharing a key are genuinely **permitted to share the same result**.

Dangerous example:

```text
Key: product:42
Request A belongs to tenant-A
Request B belongs to tenant-B
Same productId=42, different data/prices
```

Keying by `product:42` lets single-flight merge both requests into **one loader**, leaking cross-tenant data.

A safer key:

```java
record ProductKey(UUID tenantId, UUID productId, String locale) {}
```

Access can also depend on actor, role, policy version, or feature flags. Never stuff raw tokens or PII into keys; identify **every dimension changing the value**, keep authorization outside lookup, and use normalized identities.

A solid pipeline:

```text
HTTP request
  -> authenticate actor
  -> run mandatory authorization checks
  -> canonicalize key by tenant/view/locale
  -> Caffeine/Redis lookup
  -> return response
```

Never place authorization solely inside the loader, because **cache hits and followers waiting on a shared load do not execute their own loader**. Every request must be authorized under its own contract.

## 20. Negative Hot Keys: Many Requests Querying a Nonexistent ID

Suppose a bot continuously hammers:

```text
GET /products/nonexistent-123
10,000 requests/second
```

If the loader returns `null` and nothing is cached, short-term single-flight collapses duplicate queries briefly, but right after the loader finishes, the next wave **misses again**.

Consider negative caching:

```java
sealed interface ProductLookup permits Found, NotFound {}

record Found(ProductView value) implements ProductLookup {}
record NotFound() implements ProductLookup {}
```

For requests sharing `ProductKey`, `NotFound` is an **explicit cached value** when an authoritative DB confirms non-existence. Use a short TTL and post-CREATE invalidation.

Constraints:

- Never convert an actor's `FORBIDDEN` into a shared negative marker.
- Never turn timeouts or Redis outages into `NotFound`.
- Never cache millions of random IDs unboundedly, or key cardinality overflows L1/L2.
- After new data is created, expire/invalidate negative markers within the freshness SLO.
- A loader that read absence before `CREATE` can write back a negative marker after invalidation; enforce versioning/generations or accept bounded staleness.

**Negative caching is a business consistency choice**, not automatic behavior of `cache.get` returning `null`.

## 21. With Two Cache Tiers, Do Not Double Stale Age

Suppose:

```text
T=0s   Redis L2 stores product rev17, TTL=60s
T=55s  JVM A misses L1, reads rev17 from Redis
T=55s  JVM A caches in Caffeine, expireAfterWrite=20s
T=60s  Redis L2 expires
T=70s  Caffeine A can still hit rev17
```

L1's TTL starts when **written to L1**, ignoring when the source originally validated the snapshot. Therefore, **L1 TTL=20s and L2 TTL=60s do not mean a 60s max source age**.

An envelope should carry:

```json
{
  "sourceRevision": 17,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {"id":"p-42","name":"Backpack"}
}
```

When promoting L2 → L1, preserve `hardExpiresAt`. On hits, check the deadline and cap L1 residence to the remaining time until expiry. Never reset source metadata simply because a **Redis read** succeeded.

If local TTL uses a monotonic ticker per JVM while deadlines cross nodes, account for clock skew and deadline math. **Never compare `System.nanoTime()` between two JVMs.**

## 22. Invalidation Fan-Out: 20 JVMs Hold 20 Caches

A writer commits rev18 and calls `invalidate(k)` on Caffeine in JVM A.

```mermaid
flowchart TD
    W[Writer: DB COMMIT rev18] --> IA[Invalidate Caffeine A]
    W --> IR[Invalidate Redis L2]
    IA --> A[Caffeine A: key gone]
    IR --> R[Redis: key gone]
    B[Caffeine B: rev17 still present] --> U[Request B can still receive rev17]
    C[Caffeine C: rev17 still present] --> U
```

To bound staleness across all JVMs:

- **Short L1 TTL** if the business tolerates that window.
- **Fan-out invalidation** to every JVM holding the cache.
- **Generation/minRevision checks** when stricter freshness is needed.
- **Reconciliation** when nodes miss events or reconnect.
- **Bypass L1** on paths needing immediate verification when coherence cost is too high.

Kafka with all instances in one consumer group **does not broadcast** every event to all JVMs; partition records typically go to one consumer in the group. Redis Pub/Sub reaches online subscribers yet drops messages for offline pods. Tight freshness requires recoverable event distribution or version verification.

### Post-Commit Events

Clearing caches **before** DB commit allows readers to miss, load pre-commit stale data, and repopulate caches. Thus invalidation generally fires **after commit**, paired with race/stale-fill guards. For critical delivery, use **transactional outbox** or CDC with retries and idempotency.

Never run cluster-wide `invalidateAll()` on small updates. It triggers cold-miss storms, defeats Caffeine, and spikes Redis/DB load.

## 23. Choosing Between Local-Only, L1+L2, and Distributed Coordination

Decision guide:

| Scenario | Approach to try first | Conditions |
| --- | --- | --- |
| One JVM, concurrent reads of same key | `Cache.get`/`LoadingCache` | Side-effect-free loader, properly scoped key |
| 20 JVMs, good Redis L2 hit rate | Caffeine L1 + Redis L2 | Sound invalidation and TTLs |
| 20 JVMs, very hot key misses, very costly DB query | Local single-flight + Redis L2 + distributed coordination | Lock budget, version guard, fallback |
| Many distinct keys missing together | Bulkhead/concurrency limits | Per-key single-flight is not enough |
| Hot key with massive **Redis hits** | Caffeine L1, smaller payload | Locks do not reduce GETs on hits |
| Reference data allowing short staleness | Soft refresh/stale-while-revalidate with hard deadline | Clear freshness SLO |
| Checkout pricing / inventory reservation | Authoritative transactional source | Cache never makes final decision |
| Large, rarely repeated values | Projections/pagination/object storage or bypass | Avoid heap duplication |
| Cluster-wide Redis outage | Source load caps and degradation | Never treat timeouts as ordinary misses |

The pragmatic order is **measure bottlenecks → pick the simplest fix meeting SLO → load/fault test → add distributed coordination only if duplicate source loads remain too high**.

## 24. Measuring Coalescing Effectiveness: Hit Rate Is Not Enough

A system can show a 99% hit rate yet fire 500 DB queries on every miss. Conversely, strong coalescing cuts DB queries sharply even when initial miss rates barely budge.

### Essential Metrics

| Signal | Question |
| --- | --- |
| `caffeine_requests_total` hits/misses per region/instance | What fraction of lookups resolved in L1? |
| `loader_invocations_total` by cache region/controlled top-K | How much actual source loading ran? |
| `coalesced_waiters_total` or custom counter | How many requests shared an in-flight load? |
| `loader_inflight`, `loader_concurrency_max` | Are we exceeding the source load budget? |
| `loader_duration_seconds` p50/p95/p99 | Are slow leaders stalling followers? |
| `waiter_duration_seconds` p95/p99 | How long do users wait despite lower DB load? |
| `waiter_timeout_total`, `queue_rejected_total` | Are followers or queues saturating? |
| `redis_l2_get_rate` and hits/misses | Is L1 reducing Redis GETs and Redis cutting DB misses? |
| `distributed_lock_acquired/contended/expired` | Is coordination working or causing contention? |
| `source_query_qps`, `source_pool_wait` | Did the source actually get relief? |
| `cache_put_rejected_older_total` | Are version policies blocking stale loaders? |
| `commit_to_visible_lag`, stale-read sampling | Is freshness preserved? |
| JVM heap/GC, Redis latency/network | Is caching increasing resource pressure? |

**Never assume Caffeine `CacheStats` includes a "coalesced waiters" field.** Follower counts, lock contention, and leader counts require custom instrumentation in your app's adapters/loaders. Never tag metrics with unbounded raw `productId`, tokens, or tenant IDs.

### Directional Coalescing Ratio

You can define:

\[
R_{\text{coalescing}}
=1-\frac{\text{source load executions}}
{\text{request misses needing that source}}
\]

For a single wave:

```text
1,000 requests suffer cache miss
20 source loader executions
R = 1 - 20/1,000 = 98%
```

This is a **wave-specific ratio under a fixed counting rule**; do not apply it blindly across workloads with negative results, multi-object loads, early failures, background refreshes, or L2 hits. Before/after comparisons require consistent denominators.

## 25. Benchmarking Across JVM Counts: Watch the Source, Not Just Cache Stats

A controlled experiment:

**Data:** one product `p-42`; simulated 300 ms side-effect-free loader; source calls counted explicitly.

**Steps:**

1. Run 1 JVM, clear cache, send 100 concurrent same-key requests.
2. Run 5 JVMs, 100 requests each, all missing together.
3. Run 20 JVMs, 100 requests each, all missing together.
4. Repeat with shared Redis L2.
5. Repeat with timeout-bounded distributed coordination.
6. Repeat under leader crash, Redis timeout, key expiry, and 3× slower DB.
7. Compare request latency p95/p99, actual loads, in-flight loads, and event freshness.

### Qualitative Expectations

| Setup | Total requests | Ideal source loads in one same-key miss wave |
| --- | ---: | ---: |
| 1 JVM, uncoordinated `getIfPresent → load → put` | 100 | Up to ~100 |
| 1 JVM, Caffeine `get(key, loader)` | 100 | Roughly **1** |
| 5 JVMs, local Caffeine | 500 | Roughly **5** |
| 20 JVMs, local Caffeine | 2,000 | Roughly **20** |
| 20 JVMs, Redis L2 missing simultaneously | 2,000 | Still roughly **20** or more depending on timing |
| 20 JVMs, working distributed coordination | 2,000 | Potentially near **1**, though not guaranteed unconditionally |

Numbers are idealized **within one wave**, assuming requests overlap cleanly in a single load without retries, failures, or mid-wave invalidations. Never turn this table into a guarantee that "Caffeine always runs 1 query per JVM" across all schedules.

### Concurrency Test Using Latches/Barriers

```java
@Test
void sameKeyLoadsOnceInsideOneCacheInstance() throws Exception {
    AtomicInteger loads = new AtomicInteger();
    CountDownLatch loaderStarted = new CountDownLatch(1);
    CountDownLatch allowLoadToFinish = new CountDownLatch(1);

    Cache<String, String> cache = Caffeine.newBuilder().build();

    ExecutorService pool = Executors.newFixedThreadPool(16);
    try {
        List<Future<String>> futures = new ArrayList<>();

        for (int i = 0; i < 16; i++) {
            futures.add(pool.submit(() ->
                cache.get("same-key", key -> {
                    loads.incrementAndGet();
                    loaderStarted.countDown();
                    try {
                        if (!allowLoadToFinish.await(2, TimeUnit.SECONDS)) {
                            throw new IllegalStateException("test loader timeout");
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(e);
                    }
                    return "value";
                })));
        }

        assertTrue(loaderStarted.await(2, TimeUnit.SECONDS));
        allowLoadToFinish.countDown();

        for (Future<String> result : futures) {
            assertEquals("value", result.get(3, TimeUnit.SECONDS));
        }
        assertEquals(1, loads.get());
    } finally {
        allowLoadToFinish.countDown();
        pool.shutdownNow();
    }
}
```

JUnit test requiring standard imports. It verifies **load coalescing within one cache instance** under concurrency; to evaluate real load, add start barriers ensuring full overlap, measure latency, and test across multiple real JVMs/containers. A single-JVM test **cannot prove distributed single-flight**.

## 26. Failure and Boundary Test Matrix

| Case | Expected outcome |
| --- | --- |
| 100 threads, same key, same JVM | Coalesces into one valid load in the wave |
| 100 threads, 100 distinct keys | Cache is not globally locked by one key; source bulkhead still required |
| 20 JVMs missing the same key | Never assume total loads drop to 1 |
| Loader returns valid value | Entry retained with proper TTL and scope |
| Loader returns `null` | Does not automatically become a valid negative entry |
| Loader throws exception | Error is not cached as `NOT_FOUND`; retries are bounded |
| Loader takes 2 seconds | Follower timeouts/queue budgets trigger instead of hanging |
| Follower times out while leader still runs | Does not cause retry storm or break shared work |
| Leader crashes holding distributed lock | Lease expiry and follower recovery succeed |
| Redis lock expires before load finishes | Slow worker does not overwrite newer revision |
| Redis fails over mid-acquire/release | Never assume locks or ACKs have exactly-once guarantees |
| Floor and value on different Redis Cluster slots | Catch `CROSSSLOT` and fix key hash-tag design |
| Hot key hitting Redis continuously | Evaluate L1/bytes rather than treating locks as a fix |
| Writer commits while loader runs | Version/invalidation policy blocks contract-violating stale fills |
| `@Cacheable(sync=true)` across 2 JVMs | Synchronization stays scoped to actual provider, not distributed |
| `@Cacheable` self-invocation | Caught by integration test verifying proxy behavior |
| Key missing tenant | Test fails; no cross-tenant data mixing |
| Actor permissions revoked while cached | Every request still runs authorization |
| Negative cache followed by `CREATE` | Negative marker expires/invalidates within SLO |
| L2 TTL=60s, copied to L1 at 55s | Never served past source hard deadline |
| Redis outage + 20,000 requests/s | Bulkheads/rate limits prevent DB overload |
| 50,000 unique keys miss concurrently | Per-key coalescing is insufficient; source concurrency stays bounded |
| Refresh from lagging replica | Never treat stale loaded snapshot as newest |
| Scaling from 5 to 50 JVMs | Measure total source loads, heap, and refresh duplication |

**Testing must focus on event ordering and actual work counts**, not merely "API returned 200". Use latches/barriers, controllable clocks/tickers, and fault injection to catch races sequential tests miss.

## 27. Case Study: Flash Sale Across 24 JVMs

An e-commerce platform runs:

```text
24 Spring Boot API instances
Local Caffeine: productCard, expireAfterWrite=15s
Redis L2: TTL=60s
PostgreSQL: authoritative primary

Hot key: product p-42
  12,000 GET/s cluster-wide
  Payload: 3 KiB
  Source load p95: 250ms, p99: 800ms

Requirements:
  Display reference prices may be stale within the published SLO
  Checkout prices and inventory holds must verify at source
  During Redis outages, DB safely handles at most 200 concurrent loads
```

At T0, a writer commits rev18 and invalidates Redis. Each JVM holds an independent Caffeine cache; a few JVMs have not received the invalidation event yet, while the rest miss and read Redis. Redis misses too. One worker stalls while others load rev18.

### Questions

1. At 12,000 GET/s and p95 load=250ms, roughly how many requests arrive in 250ms?
2. If traffic distributes evenly across 24 JVMs, how many requests does each JVM see in 250ms?
3. From roughly how many DB loads down to how many **per JVM** can Caffeine `get(key, loader)` reduce this wave?
4. Why can the cluster still see around 24 DB loads even though every instance coalesces locally?
5. Does Redis L2 automatically synchronize loaders missing concurrently?
6. When is distributed coordination worthwhile, and when is it not worth the cost?
7. With Redis lock TTL=300ms and loader p99=800ms, what race must be guarded against?
8. If one leader gets rev17 while another instance already wrote rev18, how do you block stale overwrite?
9. If one instance still hits Caffeine rev17, was Redis invalidation enough?
10. During a Redis outage, how must follower memory/connections and concurrent source loads be bounded?
11. Can you move all permission checks inside the `@Cacheable` method body to save CPU?
12. Which metrics prove DB load dropped without increasing stale reads?
13. When a loader fails, should callers retry all together or use cooldown/backoff and deadlines?
14. When does a 3 KiB key/payload belong in L1, and when should it bypass for maximum freshness?

### Calculation and Architecture Hints

Over 250 ms at steady traffic:

\[
12,000\times0.25=3,000\text{ requests}
\]

Spread evenly across 24 JVMs:

\[
3,000/24=125\text{ requests/JVM}
\]

For a clean concurrent same-key miss wave, local Caffeine can collapse ~125 requests/JVM into one loader/JVM, leaving **~24 source loads cluster-wide** instead of thousands. That is ideal and excludes retries, evictions, failures, or multiple waves. Distributed coordination can cut loads further for costly DB queries, given **timeouts, owner tokens, version guards**, and safe fallbacks.

Display prices can live in Caffeine L1 if **TTLs, invalidation, hard deadlines, and revision policies** satisfy the freshness SLO. Checkout prices and stock deductions must use the authoritative transactional source. During Redis outages, local single-flight does not replace a system-wide **DB bulkhead**.

### Implementation Checklist

- [ ] Distinguished `getIfPresent → load → put` from `cache.get(key, loader)`.
- [ ] All code paths loading the same key go through a single unified coordinator/cache loader.
- [ ] Keys include tenant and output-affecting dimensions; authorization runs before hits and followers.
- [ ] Identified when `Cache`, `LoadingCache`, and `AsyncLoadingCache` apply.
- [ ] Never treating Spring `@Cacheable(sync=true)` as a distributed lock.
- [ ] Measured per-key loads **per JVM and cluster-wide**.
- [ ] Loader timeouts, waiter timeouts, bounded queues, and source bulkheads configured.
- [ ] Loader failure retry/backoff strategy prevents second-wave stampedes.
- [ ] With Redis coordination: owner tokens/leases, safe release, and follower recovery exist.
- [ ] Source revision/CAS/fencing or explicit staleness policy handles expired locks.
- [ ] Post-commit invalidation covers all tiers/instances per freshness SLO.
- [ ] L1 never extends source age when copying older values from L2.
- [ ] Negative caching separates verified absence from timeouts/forbidden.
- [ ] Tested multi-JVM behavior, Redis failover, stale fills, slow sources, and hot keys.
- [ ] Instrumented loader counts, waiter latency, source QPS, p95/p99, memory, and commit-to-visible.

## Conclusion

**Caffeine can coalesce same-key loads using `Cache.get(key, loader)`, `LoadingCache`, or `AsyncLoadingCache`, but its coordination scope stops at one cache instance inside one JVM.** Across multiple JVMs, each instance can still launch its own loader for the same key; Redis L2 shares loaded values afterward without **automatically synchronizing concurrent cache misses**. When cluster-wide loads still exceed the source budget, consider distributed coordination or precomputation while keeping **timeouts, backpressure, retry budgets, single-flight, and recovery mechanisms**.

Load coalescing solves **duplicate work**, not **freshness, invalidation, commit races, or authorization**. A reliable system checks **tenant keys, source revisions, hard deadlines, stale-fill guards, and authoritative sources** alongside load reduction. Real effectiveness must be proven through **actual source load counts, waiting follower counts, p95/p99 latency, Redis/DB QPS, memory, and commit-to-visible lag**, never cache hit rate alone.
