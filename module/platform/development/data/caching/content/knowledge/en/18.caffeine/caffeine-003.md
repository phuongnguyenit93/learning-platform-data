# On-Demand Loading with LoadingCache

## 1. Why Load Data Only When Someone Actually Needs It?

In the **Caffeine** chapter of the **DATA_CACHING** module, suppose a Spring Boot API serves details for 500,000 products. Only a few thousand products are read frequently; loading the entire catalog into the heap on startup wastes memory, slows down startup time, and risks holding many copies that are never used.

**On-demand loading (*lazy loading*)** takes a different approach: only keys that are requested are checked in the cache; when a valid value is absent, a loader fetches data from the source and places the result into the cache. With Caffeine, `LoadingCache<K,V>` is a convenient abstraction for this access pattern:

~~~text
Request GET product P123
    |
    v
LoadingCache.get(key)
    | hit                     | miss / expired
    v                         v
 Return existing           CacheLoader.load(key)
 snapshot                      |
                               v
                         Repository / Redis / DB
                               |
                               v
                         Populate cache per policy
                               |
                               v
                         Return snapshot
~~~

If multiple threads **in the same JVM** miss the same key concurrently, Caffeine can coordinate the computation so each thread does not run an identical load. This is a major benefit for preventing local cache stampedes. However, it is not a **distributed lock**, does not configure a TTL unless specified, does not verify data remains valid after a DB commit, and does not exempt you from measuring capacity, freshness, and latency.

The goal of DATA_CACHING is **reducing latency and data source load while controlling correctness, freshness, and capacity**. This lesson focuses on one specific primitive: **when to use `LoadingCache`, how to configure the loader, and how to handle misses/hits, exceptions, expiration, refresh, concurrency, and operations**.

After this lesson, you will be able to:

1. Distinguish `Cache`, `LoadingCache`, and `AsyncLoadingCache` in Caffeine.
2. Implement loaders with complete keys, immutable values, and heap capacity policies.
3. Distinguish `get`, `getIfPresent`, `getAll`, `put`, and `invalidate`.
4. Understand same-key load coordination and its limits when sources time out or loaders fail.
5. Choose TTL, expiration, refresh, and policies for not-found results.
6. Combine Caffeine L1, Redis L2, Spring Cache, and properly scoped invalidation events.
7. Test concurrency, expiry, error paths, and compare cache hits/misses against DB QPS.

## 2. Mechanics of the Three Cache Types in Caffeine

### 2.1. `Cache<K,V>`: Application Decides How to Load

~~~java
Cache<ProductKey, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .build();

ProductSnapshot existing = cache.getIfPresent(key);
if (existing == null) {
    // Application decides how to load, or:
    ProductSnapshot loaded = cache.get(key, repository::load);
}
~~~

In this example, `cache.get(key, mappingFunction)` uses atomic computation to coalesce loads for a missing key in that cache instance. `getIfPresent` only reads and **does not automatically invoke a loader**.

### 2.2. `LoadingCache<K,V>`: A Default Loader Attached to the Cache

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .build(key -> repository.load(key));

ProductSnapshot snapshot = cache.get(key);
~~~

`LoadingCache.get` returns an existing entry if valid; when absent/expired, the cache uses the provided `CacheLoader` to load and store the resulting value. Callers do not need to repeat `if (miss) load; put` everywhere.

### 2.3. `AsyncLoadingCache<K,V>`: Loader Returns Results Asynchronously

~~~java
AsyncLoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.load(key), executor
            )
        );

CompletableFuture<ProductSnapshot> future = cache.get(key);
~~~

The example requires the corresponding Caffeine and `CompletableFuture` imports. An async cache helps when the architecture aims to **avoid blocking caller threads** while loading, though it does not turn blocking JDBC queries into non-blocking I/O; this example uses a thread pool to run blocking work. You still must manage executor capacity, cancellation, timeouts, and in-flight task counts.

| Type | Read path on miss | Best fit when | Limits to remember |
| --- | --- | --- | --- |
| `Cache` | `get(key, mappingFunction)` to compute, or manual `getIfPresent` | Read paths needing per-operation loaders | Caller manages loading; avoid `getIfPresent + put` races |
| `LoadingCache` | `get(key)` runs default loader | Single consistent loading logic for one value type | Synchronous loader can block request threads |
| `AsyncLoadingCache` | `get(key)` returns a future | Async flows with notable source latency | Executor, future lifecycle, failures, and backpressure still need design |

**There is no "preload all keys" just from using `LoadingCache`.** A cache normally starts cold at boot and keys are computed as requests call `get`; selective eager warmup can be added if needed, as a separate strategy.

## 3. Java/Spring Boot Example: Configuring LoadingCache and a Product Read Service

Assume PostgreSQL is the source of truth, Spring Boot runs across multiple pods, and each pod has a local Caffeine cache. Products are isolated by **tenant** and **product ID**; displayed prices are informational and must be re-verified at checkout.

### 3.1. Typed Keys Instead of Arbitrary Strings

~~~java
import java.util.Objects;

public record ProductKey(String tenantId, String productId) {
    public ProductKey {
        tenantId = Objects.requireNonNull(tenantId).trim();
        productId = Objects.requireNonNull(productId).trim();
        if (tenantId.isEmpty() || productId.isEmpty()) {
            throw new IllegalArgumentException("Empty product cache key");
        }
    }
}
~~~

This represents minimal normalization for the example. In practice, determine whether the product depends on locale, currency, price segment, feature flags, or permission scope; if so, include those dimensions in the key or avoid caching at this layer. **Do not blindly lowercase `productId`** if IDs are case-sensitive, and never mix tenants because of a "shared product ID".

### 3.2. Immutable Values with Revision and Freshness Deadline

~~~java
import java.time.Instant;

public record ProductSnapshot(
    String productId,
    long sourceRevision,
    long displayPriceMinor,
    String currency,
    Instant sourceReadAt,
    Instant freshUntil
) {}
~~~

The `record` here holds immutable fields (String, primitives, Instant). If a value holds a `List` or nested mutable objects, perform defensive copies; `record` does not deep-copy an object graph.

**Two distinct freshness concepts:** `freshUntil` bounds **maximum snapshot age**; `sourceRevision` helps compare newer vs. older states. A snapshot before its deadline can still be stale if the DB just committed a newer revision. Never treat one property as a substitute for the other.

### 3.3. Configuring LoadingCache in Spring Boot

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.Objects;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ProductCacheConfig {
    @Bean
    LoadingCache<ProductKey, ProductSnapshot> productLoadingCache(
        ProductRepository repository
    ) {
        return Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build(key -> Objects.requireNonNull(
                repository.loadSnapshot(key),
                "Repository returned null for " + key
            ));
    }
}
~~~

`ProductRepository` is an application interface with `loadSnapshot(ProductKey)` returning `ProductSnapshot` or throwing a defined error. This uses Java and the Caffeine dependency; it does not automatically provide repository retries, proper transaction isolation, or timeouts. The 20,000 entries / 30 seconds settings are **illustrative values**—measure heap and freshness budgets before applying.

### 3.4. Service Calling `get` Within Scope

~~~java
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Clock;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {
    private final LoadingCache<ProductKey, ProductSnapshot> cache;
    private final Clock clock;

    public ProductQueryService(
        LoadingCache<ProductKey, ProductSnapshot> cache,
        Clock clock
    ) {
        this.cache = cache;
        this.clock = clock;
    }

    public ProductSnapshot findForDisplay(
        String tenantId, String productId
    ) {
        ProductKey key = new ProductKey(tenantId, productId);
        ProductSnapshot snapshot = cache.get(key);

        // Absolute bound from the source, not reset when populated into cache.
        if (!clock.instant().isBefore(snapshot.freshUntil())) {
            // Stop serving stale data. Caller can return a contracted error
            // or perform revalidation via a dedicated path.
            throw new StaleSnapshotException("Freshness budget expired");
        }
        return snapshot;
    }
}
~~~

Assumes `Clock` bean and `StaleSnapshotException` are declared by the application. **Notable point:** `expireAfterWrite(30s)` applies from **when it was put into L1**; it does not know how long ago the source originally produced the snapshot. The service checks `freshUntil` to avoid serving data past its budget. This is a **fail-closed display path** example; depending on the business contract, a bounded revalidation path may be used instead, provided it does not loop `get + invalidate` indefinitely.

For **checkout prices**, queries must verify against the proper transaction/source, not rely on `findForDisplay` even on a cache hit.

### 3.5. Serving Hits and Loading Misses

~~~text
Call 1: get(ProductKey[tenant=42, product=P123])
       -> L1 miss -> repository.loadSnapshot(K) -> put -> return.

Call 2 within TTL: get(K)
       -> L1 hit -> returns snapshot; repository does not run.

After entry expires or is invalidated:
       -> get(K) -> loader can run again.
~~~

These semantics apply **within a single `LoadingCache` instance**. On pod restart, the local cache is empty. In an 8-pod cluster, each pod can encounter its own cold miss.

## 4. `get`, `getIfPresent`, `getAll`, `put`, `invalidate`: How Do They Differ?

| API | When entry is absent/invalid | Purpose |
| --- | --- | --- |
| `loadingCache.get(key)` | Uses the attached loader to fetch value | Standard lazy-load read path |
| `loadingCache.getIfPresent(key)` | Returns `null`, **does not load** | Fast lookup without triggering I/O |
| `loadingCache.getAll(keys)` | Loads missing keys; can use bulk loader if supported | Batch key lookup API |
| `loadingCache.put(key, value)` | Writes application-supplied value without loader | Seed cache or publish after computation |
| `loadingCache.invalidate(key)` | Removes mapping by key | Explicit copy invalidation |
| `loadingCache.invalidateAll()` | Invalidates all entries in this instance | Local cache reset; easily causes cold misses |
| `loadingCache.refresh(key)` | Triggers refresh per LoadingCache contract | Proactive key refresh; distinct from invalidate |
| `loadingCache.estimatedSize()` | Reflects approximate entry count only | Capacity/monitoring, not a live-entry guarantee |

### 4.1. Reading Without Triggering I/O

~~~java
ProductSnapshot maybe = cache.getIfPresent(key);
if (maybe == null) {
    // Cache lacks the value; NO load is triggered.
}
~~~

`getIfPresent` is useful for paths that must **not touch the database**, or as a check before going to shared L2. However, writing `getIfPresent` followed by a repository call and `put` allows multiple threads to observe a miss simultaneously; when the goal is loader coalescing, use `get` or `Cache.get(key, function)`.

### 4.2. Loading Multiple Keys with `getAll`

~~~java
Map<ProductKey, ProductSnapshot> snapshots =
    cache.getAll(List.of(keyA, keyB, keyC));
~~~

`getAll` returns mappings found/loaded for the key set. If the `CacheLoader` supports **bulk loading** via `loadAll`, Caffeine can use that path; otherwise, missing keys are loaded via the default per-key mechanism. **Do not assume** calling `getAll` generates a single `WHERE id IN (...)` SQL query if the loader only implements `load(key)`.

Bulk loading must verify tenant scope, key ordering, missing results, exceptions, and batch sizes. Do not send an `IN` clause with hundreds of thousands of keys just to batch round trips and exceed source limits.

### 4.3. `put` Is Not a Way to "Skip" Correctness

~~~java
cache.put(key, snapshotFromEvent);
~~~

This replaces the value per cache policy, but Caffeine **does not know** the old or new snapshot's `sourceRevision`. If event v11 arrives after v12, an unconditional `put(v11)` can regress the cache version. With multiple writers/consumers, build conditional publishing or revision validation where appropriate.

## 5. Concurrent Misses: LoadingCache Reduces Duplicate Same-Key Loads Within One JVM

Suppose 200 threads in one pod call `cache.get(K)` concurrently while `K` is absent. Caffeine coordinates computing the mapping so only one successful loader is needed for the concurrent miss on that key within one cache instance, rather than all 200 threads calling the repository via `getIfPresent; load; put`.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant C as Thread C
    participant L as Caffeine LoadingCache
    participant D as Repository
    A->>L: get(K) -> miss
    L->>D: load(K)
    B->>L: get(K) concurrently
    C->>L: get(K) concurrently
    Note over B,C: Wait on computation for the same key
    D-->>L: Snapshot v12
    L-->>A: v12
    L-->>B: v12
    L-->>C: v12
~~~

**Scope:** one key, one cache object, one JVM, and a miss window where the load completes cleanly. It does **not** mean:

- Each key is loaded only once in the process's lifetime; after expiration/eviction/invalidation, it can reload.
- A failed loader gets cached as a success; a subsequent request after failure can retry loading.
- Other JVMs automatically share the same loader; if 20 pods cold-start together, 20 source loads can still occur.
- A slow loader will not block waiting threads; with synchronous `LoadingCache`, callers can block waiting on the load.
- A newly loaded snapshot is guaranteed to be the latest revision if the DB changes concurrently.

### 5.1. Timing Diagram When Multiple Pods Cold-Miss Together

~~~text
Pod A: LoadingCache_A.get(K) -> DB load #1
Pod B: LoadingCache_B.get(K) -> DB load #2
Pod C: LoadingCache_C.get(K) -> DB load #3

Per pod: multiple threads for K are coalesced.
Cluster-wide: still 3 loaders because L1 is not shared.
~~~

To reduce load further, place **Redis L2** in front of the DB and consider cluster-level coordination on L2 misses combined with source rate/concurrency limits. Never treat `LoadingCache` as a distributed lock.

### 5.2. Avoid Locking the Whole Cache Because of One Hot Key

A slow load for `K1` does not necessarily block `get(K2)` for an independent key, yet internal contention and shared resources like the DB pool can still slow other requests. **Per-key coalescing does not replace a bulkhead:** 10,000 distinct keys missing together can still fire 10,000 source loads unless the application bounds repository concurrency.

## 6. Loader Failures, Returning null, or Source Not Found

### 6.1. Exceptions Normally Do Not Become Valid Cached Values

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder().maximumSize(20_000)
        .build(key -> repository.loadSnapshot(key));
~~~

When `repository.loadSnapshot(key)` throws an error, the loader does not produce a valid value to store for that key. The exception propagates according to Caffeine's API semantics and exception type. **Never assume errors are cached as normal snapshots.**

If many same-key requests arrive while the source is failing, after one failed load, subsequent misses can retry loading. Thus, **coalescing is not a retry budget**. For prolonged source failures, add circuit breakers, timeouts, backoff, and load limits.

### 6.2. `null` Is Not a Negative-Cache Entry

If a loader returns `null`, Caffeine does not store null as a cached value; later reads may load again. Exact return/exception behavior should be verified against your API version, but the core principle is **never interpret null as "NotFound cached for 30 seconds"**.

Specifically:

~~~text
DB confirms product P404 does not exist  -> NotFound may be negative-cached with short TTL.
DB query timeout                         -> Does not confirm NotFound.
Redis L2 unavailable                     -> Does not mean cache key is absent.
Serialization error                      -> Does not mean entity does not exist.
~~~

### 6.3. A Result Type Separating Found and NotFound

~~~java
sealed interface ProductLookup permits Found, NotFound {}

record Found(ProductSnapshot value) implements ProductLookup {}
record NotFound() implements ProductLookup {}

LoadingCache<ProductKey, ProductLookup> lookups =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(10))
        .build(key -> repository.findSnapshot(key)
            .<ProductLookup>map(Found::new)
            .orElseGet(NotFound::new));
~~~

Assumes the repository returns `Optional<ProductSnapshot>` and returns empty only when the source **confirms non-existence**. Network errors, timeouts, and dropped connections must throw exceptions and follow the resilience path; never convert them into `Optional.empty()`. The example uses a shared 10-second TTL for both Found and NotFound to illustrate type safety; production typically needs **different TTLs** or separate cache regions to avoid expiring Found entries too quickly just for NotFound.

### 6.4. Should You Cache Exceptions or "Currently Failing" States?

Some systems use a **cooldown marker** or circuit breaker to avoid hammering a failing source. This is resilience state, distinct from business data; if you choose to cache failures, bound the TTL strictly, classify errors, avoid showing users fake `NotFound` responses, and provide recovery logic. Never turn a transient exception into a permanent source record.

## 7. Expiration: LoadingCache Does Not Pick Business TTLs Automatically

A `LoadingCache` created via `Caffeine.newBuilder().build(loader)` does not automatically age out entries just because it has a loader. Without expiration or invalidation, an entry can live until evicted by another policy or cache destruction.

### 7.1. `expireAfterWrite`: Limiting Time Since Write

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(45))
        .build(repository::loadSnapshot);
~~~

An entry loaded or replaced at `t0` will not be treated as a valid hit after `t0 + 45s` per policy. Repeated reads **do not extend** this deadline, unlike expire-after-access. Once expired, `get(key)` can perform a fresh load.

**Important:** 45 seconds is an **L1** policy, not a guarantee that "the source stays unchanged for 45 seconds". If the price changes after 3 seconds without invalidation, the cache can still serve the stale value within the policy window; tighter freshness requires event/version validation or shorter TTLs.

### 7.2. `expireAfterAccess`: Expiring Unused Keys

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterAccess(Duration.ofMinutes(5))
        .build(repository::loadSnapshot);
~~~

A continuously read hot key can remain in the cache for a very long time. Thus, **expire-after-access is not a hard freshness bound** for mutable business data; it is better suited for freeing idle entries. Policies can be combined when needed, provided you analyze semantics and measure.

### 7.3. Logical Expiration at Read Time vs. Physical Cleanup Time

Caffeine runs maintenance to clean up expired entries. A **logically expired** entry will no longer count as a valid hit, but exactly when a removal listener fires or memory is reclaimed depends on cache activity/maintenance/schedulers. Do not write alerts or tests assuming all objects disappear from the heap at `t=45.000s` if the provider does not guarantee it.

A reader can also still hold a reference to a snapshot retrieved before expiration; calling `invalidate` or expiring an entry does not revoke pointers already handed to a request. If the contract requires checking freshness at decision time, re-check it there.

### 7.4. L1 TTL Must Respect Source Data Age

Suppose Redis L2 loads a snapshot at 10:00:00 with a 120-second TTL; at 10:01:59 Caffeine L1 misses and reads that snapshot. If L1 grants a fresh 30 seconds:

~~~text
10:00:00  Snapshot from source written to Redis L2.
10:01:59  Caffeine loads stale snapshot from Redis; L1 TTL 30s.
10:02:00  Redis TTL expires.
10:02:29  Caffeine L1 finally expires.
~~~

The snapshot could be served for **149 seconds from initial load**, even though L2 TTL was only 120 seconds. If the business mandates a hard 120-second budget from `sourceReadAt`, L1 must check `freshUntil` or use appropriate variable expiration; **never reset the freshness clock** when loading from another tier.

### 7.5. When to Use Per-Entry Variable Expiration?

Caffeine supports per-entry expiration policies via the appropriate API, but they must be built around trustworthy `sourceReadAt`/`freshUntil`, clock skew awareness, and `remaining TTL ≤ 0` edge cases. Do not stuff naive `expiresAt - System.currentTimeMillis()` math into a loader while ignoring overflow or clock drift. When dynamic policies are unnecessary, a fixed expiration **shorter than the freshness budget** paired with an absolute deadline check in the service can be simpler and easier to test.

## 8. `refreshAfterWrite` vs. `expireAfterWrite`

Another requirement is **background refreshing** rather than dropping an entry right at expiry, so requests reading a hot key do not pay the full load latency. Caffeine provides `refreshAfterWrite` for loading caches.

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofSeconds(20))
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build(repository::loadSnapshot);
~~~

**Read the semantics carefully:**

- `refreshAfterWrite(20s)` makes an entry **eligible for refresh** after that interval; it is not a cron job automatically refreshing every key every 20 seconds.
- An access after the threshold can **trigger an asynchronous refresh**, while the existing value continues to be served during the refresh if not yet removed by expiration.
- `expireAfterWrite(2m)` remains an independent expiration limit. If refresh fails and the entry expires, a subsequent `get` takes the miss-load path.
- Concurrency behavior during reload, refresh coalescing, and exception handling depend on the specific Caffeine/loader API used; test against your exact version.
- Executor configuration and refresh duration are part of capacity planning. If refreshes make blocking JDBC calls, constrain background tasks and DB connections.

### 8.1. Does a Failed Refresh Mean Stale Data Is Served Forever?

**No.** Caffeine may retain the old value across a refresh failure while the entry stays valid under the expiration policy; never treat that as indefinite. On repeated refresh failures, monitor `refreshFailure`, snapshot age, hard deadlines, circuit breakers, and choose conditional fallbacks.

### 8.2. Expiration and Refresh Serve Two Different Goals

| Policy | Goal | What it does not guarantee |
| --- | --- | --- |
| `expireAfterWrite` | Stop serving entries past configured cache age | That the source did not change before expiry |
| `refreshAfterWrite` | Opportunity to refresh hot values upon read | That every key refreshes on time or always succeeds |
| `expireAfterAccess` | Evict entries no longer being read | Maximum age of hot values |
| Event invalidation | Invalidate copies early when changes are known | That events reach every pod in order immediately |
| Revision/freshUntil validation | Block certain stale data per contract | That revision metadata itself is fresh if stale |

### 8.3. Refresh Does Not Replace Transactional Verification

A product display snapshot can use soft refreshes. However, at order checkout, price and stock must be confirmed at a source with proper transaction/consistency guarantees; "Caffeine refreshed 1 second ago" is not proof of correctness at decision time.

## 9. Size, Weight, and Eviction: Cache Memory Is Finite

Using `LoadingCache` with a long expiration and no capacity policy allows millions of keys to accumulate in each pod's heap. Caffeine helps bound the cache:

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats()
        .build(repository::loadSnapshot);
~~~

`maximumSize` is an entry-count-based management bound; Caffeine's admission/eviction policy strives to retain more useful keys rather than accepting and keeping everything blindly. `estimatedSize()` can reflect pending maintenance work and should not be treated as an exact live-entry count at every instant.

### 9.1. Long-Tail Keys Can Push Out Hot Keys

~~~text
Hot set:       500 products accounting for 80% of requests
Long-tail set: 300,000 rarely read products
L1 Capacity:   20,000 entries
~~~

As long-tail traffic rises, admission/eviction decisions affect hit ratio and DB QPS. Do not tune solely by `maximumSize`; examine key distribution, read frequency, source load cost, and retained heap.

### 9.2. `maximumWeight` When Values Differ in Size

~~~java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((ProductKey key, ProductSnapshot value) ->
            estimateWeightBytes(value))
        .build(repository::loadSnapshot);
~~~

`estimateWeightBytes` is an application **estimator** that must return a non-negative integer weight per contract. For example, a 64 MiB total weight limit is only accurate if `weigher` accurately estimates the footprint you need to bound; Caffeine **does not measure actual heap bytes**, and weight is typically computed upon entry creation/replacement rather than tracking mutations inside value objects. Prefer immutable snapshots and heap profiling.

**Do not use `maximumSize` and `maximumWeight` together as two independent limits**; pick one capacity strategy compatible with your builder/provider. The snippets illustrate alternative cache configurations, not lines to combine into a single builder.

### 9.3. Distinguishing Eviction from Invalidation

- **Eviction:** the cache drops a key due to capacity/admission policy; does not imply the source changed.
- **Expiration:** the entry passed its valid lifetime.
- **Invalidation:** the application explicitly removes it due to business changes, events, or resets.
- **Refresh:** loads a newer version, potentially keeping the old one temporarily per policy.

Each affects hits/misses and source load differently. Configured Caffeine stats/removal notifications aid analysis, but always cross-check DB QPS, API latency, and stale reads.

## 10. Cache Key Design: Lazy Loading Is Only Right When Keys Identify Values Accurately

`LoadingCache` assumes the same key can safely reuse the same value. If a key omits a dimension, the cache can return **wrong data with an impressive hit ratio**.

| Value depends on | Example dimension for key | Risk if omitted |
| --- | --- | --- |
| Tenant | `tenantId` | Cross-customer data leak |
| Locale | `vi-VN` / `en-US` | Wrong language descriptions |
| Currency | `VND` / `USD` | Wrong price/unit displayed |
| Price segment | `retail` / `wholesale` | Exposing wrong tier pricing |
| Schema version | `v4` | Stale cached value incompatible with code |
| Value-affecting feature flags | Appropriate flag/version value | Variant outputs mixed together |
| Authorization scope | Scope, or avoid caching sensitive values | Data leak across users/roles |

### 10.1. Stable Canonicalization

Two representations of the same tenant/product must map to the same logical key **when business rules permit**:

~~~text
tenant:42:product:P123
tenant:042:product:P123
~~~

If "042" is merely another spelling of ID 42, normalize it. If IDs are strings and "042" is a distinct tenant from "42", never strip leading zeros arbitrarily. **The domain schema dictates canonicalization**, not an indiscriminate `toLowerCase()`.

### 10.2. Value Objects Must Be Immutable

~~~java
record ProductDetails(
    String productId,
    long revision,
    List<String> tags
) {
    ProductDetails {
        tags = List.copyOf(tags);
    }
}
~~~

CHM/Caffeine protects internal map structures and cache operations, **not another thread mutating a nested mutable object** held by multiple readers. Use immutable snapshots; if nested elements themselves are mutable, `List.copyOf` does not deep-copy them.

### 10.3. Key Explosion Hurts Cache Effectiveness

`search:{query}:{sort}:{filters}:{page}:{locale}:{user}` can generate millions of rarely reused keys. Lazy loading beats eager prewarming here, yet still needs admission/size caps. If a value is almost never read twice, caching it costs more in heap and maintenance than avoiding the source load saves.

## 11. Combining Caffeine L1 and Redis L2: Loaders Need Not Read DB Directly

In a Spring Boot cluster, a practical setup uses `LoadingCache` as **L1**, whose loader **reads Redis L2 first**:

~~~mermaid
flowchart TD
    U["Request GET K"] --> L{"LoadingCache L1 get(K)"}
    L -->|Hit| H["Return local copy"]
    L -->|Miss| R{"Loader reads Redis L2"}
    R -->|Valid hit| P["Populate Caffeine L1"]
    P --> H
    R -->|Miss| D["Source with timeout / load budget"]
    D --> V["Check revision and freshness"]
    V --> S["Conditionally publish L2"]
    S --> P
~~~

### 11.1. Multi-Tier Loader Skeleton

~~~java
interface SharedSnapshotCache {
    ProductSnapshot readValid(ProductKey key);
    void publishIfAcceptable(ProductKey key, ProductSnapshot snapshot);
}

@Bean
LoadingCache<ProductKey, ProductSnapshot> productL1(
    SharedSnapshotCache redisL2,
    ProductRepository repository
) {
    return Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(15))
        .recordStats()
        .build(key -> {
            ProductSnapshot shared = redisL2.readValid(key);
            if (shared != null) return shared;

            ProductSnapshot loaded = repository.loadSnapshot(key);
            redisL2.publishIfAcceptable(key, loaded);
            return loaded;
        });
}
~~~

This skeleton illustrates the flow. `SharedSnapshotCache`, `ProductRepository`, timeouts, `readValid`, and `publishIfAcceptable` must be implemented by the application; `publishIfAcceptable` is not built into Redis. Under concurrent updates, decide where revision validation runs and when an older loader is permitted to return a snapshot to the request.

### 11.2. Why Can Multiple DB Loads Still Happen Despite Redis L2?

~~~text
8 pods miss L1 simultaneously.
8 loaders check Redis L2 concurrently -> miss.
8 loaders all query PostgreSQL.
8 loaders all attempt to publish to Redis.
~~~

L1 single-flight **only coalesces within each pod**. To reduce cluster-wide duplicate DB loads, you can use a per-key Redis lease with an owner token and **compare-token-and-delete**; losers wait/recheck Redis with a deadline + jitter. Even then, Redis locks/failovers do not guarantee strong transactional mutual exclusion, and an expired lease cannot stop a stalled loader from publishing afterward.

### 11.3. Do Not Let Redis Errors Trigger "Everyone Hit the DB"

When `Redis GET` times out, that means **L2 is unavailable**, not that the key is absent. If the loader treats every Redis failure as a miss and falls through to the DB, a Redis outage can cause a source load storm. Use source bulkheads, retry budgets, circuit breakers, and freshness-aware fallbacks; returning `503` is sometimes better than taking down the database.

### 11.4. Managing TTL Across Both Tiers

For snapshots carrying `freshUntil`, `readValid` must reject expired data. The Caffeine L1 load path must re-check absolute freshness when serving; never let a fresh 15-second L1 TTL extend a nearly expired L2 snapshot. Use variable expiration or mandatory business-level checks.

## 12. When Loaders Are Slow: Timeouts, Bulkheads, and Request Wait Time

A simple synchronous `LoadingCache` runs the loader on the lookup path; if the loader blocks on the DB, callers of `get` wait. Multiple same-key requests can share one computation instead of hitting the DB together, yet **waiting threads** and **user latency** remain real costs.

### 12.1. Separating Three Time Budgets

~~~text
Request deadline: total time allowed for an API response.
Loader timeout:   time limit for querying Redis/DB/upstream HTTP.
Cache expiration: duration a value is considered usable.
~~~

These are not synonymous. A 30-second TTL **does not cap the loader at 30 seconds**, and a 500 ms source timeout **does not mean the snapshot stays valid for 500 ms**.

Illustrative 900 ms request budget:

| Component | Illustrative budget |
| --- | ---: |
| Validation + authorization | 80 ms |
| L1/L2 reads | 70 ms |
| Loader/source (including allowed retries) | 600 ms |
| Serialization/response margin | 150 ms |

If a request already spent 600 ms before entering `cache.get`, do not grant the loader another 600 ms as if the request just started. Across tiers, propagate **remaining deadlines** or enforce caps where I/O originates.

### 12.2. Bulkheads Protect the Source Across Different Keys

~~~mermaid
flowchart TD
    A["Many L1 misses on distinct keys"] --> B["Per-key LoadingCache"]
    B --> C{"Permit available in source bulkhead?"}
    C -->|Yes| D["Query source with timeout"]
    D --> E["Snapshot/revision validation"]
    E --> F["Populate cache"]
    C -->|No| G["Fail/bounded wait/fallback per policy"]
~~~

L1 coalescing only merges same-key requests; it does not cap how many distinct keys load concurrently. If 10,000 keys miss together and the DB supports 40 active queries from the entire service, you need a properly sized dependency/cluster-level limit; `Semaphore(40)` **per pod** across 10 pods allows up to 400 concurrent queries.

### 12.3. Retries Inside Loaders Can Amplify Storms

~~~text
500 keys miss and the database times out.
Each loader retries 3 additional times.
Up to 500 × (1 + 3) = 2,000 source attempts.
~~~

If the API gateway, service, and DB driver also retry independently, attempts multiply. A healthy policy classifies transient errors, bounds attempts, uses exponential backoff + jitter, enforces an overall deadline, applies a retry budget, and caps source concurrency. **Jitter only spreads retries over time; it does not reduce total max attempts.**

### 12.4. Does Using Async Cache Solve Blocking Automatically?

`AsyncLoadingCache` returns a `CompletableFuture`, letting callers continue other work or compose asynchronously. Still, if `supplyAsync` runs blocking JDBC, threads and connections remain finite. Canceling the future does not necessarily cancel the running JDBC query; enforce driver/dependency timeouts and bounded executors/bulkheads. Never switch from sync to async only to spawn unbounded futures for missing keys.

## 13. Invalidation and Versioning: Loaders Do Not Automatically Know When the DB Changes

`LoadingCache` knows when an entry is absent/expired and how to invoke the loader, but **does not directly observe database transactions**. A loaded snapshot does not automatically stay valid once another writer commits new data.

### 13.1. Two Divergent Timelines

~~~mermaid
sequenceDiagram
    participant R as Reader + LoadingCache
    participant D as Database
    participant W as Writer
    participant E as Invalidation
    R->>D: Load P123 from source
    D-->>R: Snapshot revision 10
    Note over R: Computation still in progress
    W->>D: COMMIT revision 11
    W->>E: ProductChanged revision 11
    E->>R: Request L1 invalidation
    Note over R: Pre-commit read value may still persist in flight
~~~

**Never conclude** "because `cache.get` is atomic per key, every read after DB commit is guaranteed to see the new revision." Exact ordering among cache computation, local invalidation, and publication depends on the protocol and provider; outside the JVM, invalidation events can arrive late or be lost. A loader holding snapshot v10 can also still be returned to callers or published through another API after the source moves to v11.

With manual `getIfPresent -> load -> put` or event-driven `put` paths, the **read–invalidate–put** risk is even clearer:

~~~text
Reader starts loading v10.
Writer commits v11 and invalidates cache.
Reader finishes loading v10 and puts it back after invalidation.
~~~

To avoid stale fills, maintain a consistent version/epoch protocol across **all put paths**; Caffeine does not understand business revisions on its own.

### 13.2. Ordering Source and Cache Updates

For cache-aside:

~~~text
DB transaction:
    UPDATE product SET revision = 11 ...
    INSERT outbox ProductChanged(revision=11)
    COMMIT both

After commit:
    Relay/CDC publishes event
    Consumer invalidates/updates Redis L2
    Fan out invalidation/revision to Caffeine L1 instances
~~~

Without an outbox, post-commit callbacks can **lose events** if the process dies after commit and before publishing. With an outbox, events can still arrive late or duplicated; consumers must handle idempotency and versions.

**Never evict the cache before transaction commit** and claim the update is complete: concurrent requests can miss and reload old pre-commit DB snapshots, or the transaction might roll back.

### 13.3. Blocking Publications Below Minimum Revision

A conceptual design:

~~~text
On event ProductChanged(K, revision=11):
    atomically relative to local publish(K):
        minKnownRevision[K] = max(minKnownRevision[K], 11)
        invalidationEpoch[K]++
        invalidate L1[K]

On loader completion(K, snapshot v10):
    atomically relative to invalidation(K):
        if snapshot.revision < minKnownRevision[K]:
            reject snapshot, bounded reload or fail
        else if epoch changed since loader started:
            revalidate/reject as policy requires
        else:
            allow put
~~~

**Must be atomic relative to local publish:** checking the epoch in one step and calling `put` separately lets an event slip in between. Use per-key gates, versioned state machines, or appropriate primitives. Epoch metadata must also have its own lifecycle and capacity bounds; keeping an unbounded epoch map creates a different memory leak.

Even with a sound local guard, if the **event has not reached** the pod yet, the local epoch does not know about revision 11. Strong consistency decisions must check sufficiently consistent source/metadata at decision time.

### 13.4. Cluster-Wide Invalidation Scope

~~~text
Pod A: Caffeine LoadingCache A — revision 10
Pod B: Caffeine LoadingCache B — revision 10
Redis L2: revision 10
DB commit: revision 11
~~~

Calling `cache.invalidate(key)` inside Pod A **does not clear Pod B's cache**. Deleting the key in Redis L2 does not clear L1 caches either. Fan-out requires delivering events to every pod, or a revision-verifying read path; with Redis Pub/Sub, offline pods can miss events. A shared Redis Streams consumer group across pods has **work-sharing** semantics, not per-JVM event broadcast.

### 13.5. Invalidation on Sensitive Data

Do not use local Caffeine snapshots and TTLs as proof that a just-revoked permission is immediately inactive, or that a checkout price remains valid after an update. At such decision points, the source of truth and business transaction/version guards are mandatory; the cache is strictly a bounded-staleness optimization.

## 14. Direct Caffeine vs. Spring Cache Annotations: Two Distinct Layers

Earlier examples injected a `LoadingCache<ProductKey, ProductSnapshot>` bean directly. The Spring Cache abstraction uses `CacheManager`, `@Cacheable`, `@CacheEvict`, and adapters. Both can coexist, but do not assume **every Caffeine bean automatically becomes an annotation-managed cache**.

### 14.1. Using Caffeine Directly

~~~java
@Service
final class ProductReadService {
    private final LoadingCache<ProductKey, ProductSnapshot> local;

    ProductReadService(LoadingCache<ProductKey, ProductSnapshot> local) {
        this.local = local;
    }

    ProductSnapshot find(ProductKey key) {
        return local.get(key);
    }
}
~~~

You directly control key types, loader, `get` timing, and `invalidate` points, making per-call measurement straightforward. Application code must handle exceptions, freshness, and fan-out.

### 14.2. Using `@Cacheable` with `CaffeineCacheManager`

~~~java
@Bean
CaffeineCacheManager caffeineCacheManager() {
    CaffeineCacheManager manager =
        new CaffeineCacheManager("productSnapshots");
    manager.setCaffeine(Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats());
    return manager;
}

@Cacheable(
    cacheNames = "productSnapshots",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1",
    sync = true
)
public ProductSnapshot find(String tenantId, String productId) {
    return repository.loadSnapshot(new ProductKey(tenantId, productId));
}
~~~

These two illustrative snippets belong inside configuration/service classes with proper Spring/Caffeine imports and caching enabled in the app. With annotations, the method serves as **the loader path** in the cache abstraction on misses; with a direct `LoadingCache` bean, the loader is declared at `build(loader)`. They **do not automatically share the same cache instance**.

### 14.3. Meaning of `sync = true`

`sync=true` asks the cache provider to coordinate one same-key load when supported; it **does not become a distributed lock** across JVMs. Actual semantics depend on `CacheManager`/provider, Spring proxies, and framework version.

In Spring proxy mode, self-invocation from another method in **the same bean** typically bypasses the interceptor. Calling `this.find(...)` may skip caching behavior. Rely on integration tests and real tracing rather than just reading annotations.

### 14.4. `ConcurrentMapCacheManager` Does Not Have TTL

~~~java
@Bean
CacheManager cacheManager() {
    return new ConcurrentMapCacheManager("productSnapshots");
}
~~~

Spring's `ConcurrentMapCacheManager` uses a local concurrent map without `expireAfterWrite`/`maximumSize` just because `@Cacheable` is present. When you need TTL and capacity inside the JVM, explicitly configure a provider like Caffeine.

### 14.5. Avoid Unintended Double Caching

If `@Cacheable` wraps a method that internally calls a `LoadingCache.get` bean, you can accidentally create **two L1 caches** with different TTLs, key formats, and invalidations. This muddies hit/miss stats and extends snapshot age. Maintain intentional multi-tiering with explicit ordering, such as `Caffeine L1 → Redis L2 → DB`, and end-to-end freshness policies.

## 15. Observing and Optimizing LoadingCache with Metrics

With `recordStats()` enabled, `LoadingCache.stats()` returns readable cache statistics:

~~~java
import com.github.benmanes.caffeine.cache.stats.CacheStats;

CacheStats stats = cache.stats();
double hitRate = stats.hitRate();
long hitCount = stats.hitCount();
long missCount = stats.missCount();
long loadSuccess = stats.loadSuccessCount();
long loadFailure = stats.loadFailureCount();
long evictionCount = stats.evictionCount();
long loadNanos = stats.totalLoadTime();
~~~

Values are cumulative counters scoped to the cache instance while instrumentation is active; for per-minute rates, compute **deltas between two timestamps**, distinguishing counter resets after pod restarts.

### 15.1. Never Misinterpret Metrics

| Metric | Question | Warning |
| --- | --- | --- |
| Cache hit/miss | How many `get` calls avoided local loading? | High hits do not prove fresh values |
| Load success/failure | How often did the loader succeed or fail? | Does not equal request count or source attempt count when loader retries |
| Total load time | How much total time did loaders spend? | For p95/p99, add per-operation timers/histograms |
| Eviction count/weight | Is there capacity pressure? | Does not include explicit invalidations |
| Estimated size | Roughly how many entries are held? | Pending maintenance/expiration skews live-entry counts |
| Java heap/GC | Is L1 consuming excessive heap or pausing GC? | Do not monitor `maximumSize` alone |
| Redis GET QPS | Is L1 truly cutting L2 round-trips? | Rising L1 misses can bottleneck Redis |
| DB QPS, connections | Is source load actually lower? | Refreshes and retries still consume source capacity |
| Source revision / data age | Are served payloads within policy? | Not provided out-of-the-box by Caffeine `CacheStats` |
| API p50/p95/p99 | How does caching improve user latency? | Good p50 can mask terrible p99 from cold misses |

### 15.2. Approximate Source Load Formula for Two-Tier Caches

Given request rate `R`, L1 hit ratio `H_1`, and L2 hit ratio `H_2` **among requests missing L1**. Ignoring refreshes, retries, multi-key operations, and duplicate loads:

\[
\text{DB loads/s} \approx R(1-H_1)(1-H_2)
\]

For example, `R=1,200/s`, `H_1=80%`, and `H_2=90%`:

\[
1,200\times0.2\times0.1\approx24\text{ DB loads/s}
\]

However, loader retries, cache stampedes, or prewarming can push actual DB attempts higher. Single-flight/coalescing lowers load executions below miss count. Therefore, instrument **logical misses**, **actual loader invocations**, **source attempts**, and **retries** separately.

### 15.3. Metric Cardinality

Never use raw `tenantId`, `productId`, or cache keys as per-request metric labels: series counts can explode into the millions. Use `cacheName`, `loadStatus`, `dependency`, `zone`, and `deploymentVersion`; inspect individual keys via sampled tracing and access-controlled logs.

## 16. Testing LoadingCache Against Actual Guarantees

Do not settle for "get returns a value". A cache is only useful when **valid misses load, valid hits skip loading, errors are not misclassified, TTLs do not extend arbitrarily, and concurrency does not trigger source storms**.

### 16.1. Test A — Two gets on the Same Key Load Only Once While Valid

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class LoadingCacheBasicsTest {
    @Test
    void loadsOnlyOnMissAndReusesTheHit() {
        AtomicInteger loaderCalls = new AtomicInteger();
        LoadingCache<String, String> cache =
            Caffeine.newBuilder().maximumSize(100)
                .build(k -> "value-" + loaderCalls.incrementAndGet());

        assertEquals("value-1", cache.get("P123"));
        assertEquals("value-1", cache.get("P123"));
        assertEquals(1, loaderCalls.get());
    }
}
~~~

No real database is required to verify the cache primitive. To confirm total source calls in a multi-tier setup, write integration tests against real Redis/repositories or explicitly counted adapters.

### 16.2. Test B — 24 Threads on the Same Key, One Successful Loader

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class LoadingCacheConcurrencyTest {
    @Test
    void coalescesOneSuccessfulLoadForSameKey() throws Exception {
        AtomicInteger calls = new AtomicInteger();
        CountDownLatch start = new CountDownLatch(1);
        CountDownLatch loaderEntered = new CountDownLatch(1);
        CountDownLatch releaseLoader = new CountDownLatch(1);

        LoadingCache<String, String> cache =
            Caffeine.newBuilder().maximumSize(100).build(key -> {
                calls.incrementAndGet();
                loaderEntered.countDown();
                if (!releaseLoader.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Test loader timed out");
                }
                return "revision-12";
            });

        ExecutorService pool = Executors.newFixedThreadPool(24);
        try {
            List<Future<String>> results = new ArrayList<>();
            for (int i = 0; i < 24; i++) {
                results.add(pool.submit(() -> {
                    start.await();
                    return cache.get("P123");
                }));
            }

            start.countDown();
            assertTrue(loaderEntered.await(5, TimeUnit.SECONDS));
            releaseLoader.countDown();

            for (Future<String> result : results) {
                assertEquals(
                    "revision-12", result.get(5, TimeUnit.SECONDS)
                );
            }
            assertEquals(1, calls.get());
        } finally {
            releaseLoader.countDown();
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

**What this test proves:** within a single cache instance, for one absent key, a succeeding loader, and no concurrent invalidation, threads share the same result. It **does not** prove that during loader timeouts, multi-pod cold starts, or Redis failover only one DB load happens cluster-wide.

### 16.3. Test C — Expiration via Fake Ticker Without Sleep

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class LoadingCacheExpirationTest {
    @Test
    void reloadsAfterExpireAfterWrite() {
        AtomicLong tickerNanos = new AtomicLong();
        AtomicInteger loads = new AtomicInteger();

        LoadingCache<String, String> cache =
            Caffeine.newBuilder()
                .ticker(tickerNanos::get)
                .expireAfterWrite(30, TimeUnit.SECONDS)
                .build(key -> "v" + loads.incrementAndGet());

        assertEquals("v1", cache.get("P123"));
        tickerNanos.addAndGet(TimeUnit.SECONDS.toNanos(29));
        assertEquals("v1", cache.get("P123"));
        tickerNanos.addAndGet(TimeUnit.SECONDS.toNanos(2));
        assertEquals("v2", cache.get("P123"));
        assertEquals(2, loads.get());
    }
}
~~~

`ticker` simulates internal cache time, ideal for testing expiration without sleeping. It **does not control database clocks, Redis TTLs, or `Instant.now()`**; if code checks `freshUntil`, inject a `Clock` or controllable time source into the service and test source-age logic separately.

### 16.4. Test D — Loader Errors Never Become NotFound

~~~text
Given: Loader for GET product P123 throws a database timeout.
When: LoadingCache.get(P123).
Then:
  Request receives a failure per contract, not NotFound.
  No fake snapshot is stored on timeout.
  A later request can retry loading if policy permits.
  Breaker/retry budget prevents request storms on prolonged errors.
~~~

Also test when the source genuinely confirms `NotFound`. If using a `ProductLookup` type with `NotFound`, verify it carries its own TTL and gets invalidated when the product is later created.

### 16.5. Test E — `getIfPresent` Does Not Call Source

~~~java
AtomicInteger loads = new AtomicInteger();
LoadingCache<String, String> cache = Caffeine.newBuilder()
    .build(key -> "v" + loads.incrementAndGet());

assertNull(cache.getIfPresent("P123"));
assertEquals(0, loads.get());

assertEquals("v1", cache.get("P123"));
assertEquals(1, loads.get());
~~~

Example requires standard JUnit 5 imports and assertions. This check matters whenever code uses `getIfPresent` on a fallback path to avoid I/O.

### 16.6. Test F — Refresh Eligibility Is Not a Cron Job

~~~text
1. Use fake ticker, LoadingCache refreshAfterWrite=20s.
2. Load K successfully, holding v10.
3. Advance ticker to 21s WITHOUT calling get(K).
4. Assert you do not assume the loader ran on a cron schedule.
5. Call get(K), wait for async refresh to be triggered/complete.
6. When refresh returns v11, verify cache updates per policy.
7. Make reload fail; inspect old entry behavior within expiry
   and verify hard freshness deadlines are never breached.
~~~

When refreshes use an async executor, tests should use controllable executors/tickers, explicit futures, and clear deadlines—**never arbitrary sleeps**. Test against the exact Caffeine version/API used in production, as reload/maintenance callback timing can vary.

### 16.7. Test G — Newer Data Is Never Overwritten by Stale Snapshots

~~~text
1. Loader A starts reading product v10 and pauses before publish.
2. Writer commits v11 and emits invalidation/revision event.
3. Pod processes event, updating minimumRevision=11.
4. Resume A.
5. If contract forbids regression, v10 must not be published
   once the pod knows revision 11 exists.
6. Assert actual responses, not just invalidation call counts.
~~~

Also run a test with **two pods** where one pod is offline when the event fires; local guards only block events observed locally. Use latches/barriers or fake adapters to force race interleavings rather than relying on CPU timing.

## 17. Choosing Lazy Loading vs. Prewarm/Async by Workload

`LoadingCache` fits when a key set has repeated access, source loading has meaningful latency, and the app wants to trade heap for fewer reads. Still, not every dataset belongs in L1.

### 17.1. Four Workloads

**A. Catalog with 500 hot keys and 300,000 long-tail keys.** Lazy loading with `maximumSize` and reasonable TTL retains most of the hot set without prewarming everything. Measure misses/evictions before increasing cache size.

**B. Endpoint with concentrated load right after deploy.** Newly started pods have empty caches and face concurrent same-key traffic. `LoadingCache` coalesces within a JVM; Redis L2 helps across pods. You can prewarm **a controlled hot-key subset**, without letting every pod prewarm the DB simultaneously.

**C. Source with 3-second p99 or frequent timeouts.** Synchronous `LoadingCache.get` blocks request threads for long durations. Choose `AsyncLoadingCache` with a bounded executor, timeouts/bulkheads, business-approved stale fallbacks, or fast-fail paths. Never "fix" this by extending TTL past the freshness budget.

**D. Results almost never read twice.** Continuous misses plus memory/maintenance overhead make Caffeine counterproductive. Analyze admission, key cardinality, and source cost; direct reads or batch queries are often better.

### 17.2. Decision Matrix

| Question | Signal for LoadingCache | When another/extra mechanism is needed |
| --- | --- | --- |
| Are keys read repeatedly? | Meaningful Caffeine hit ratio | Continuously unique keys reduce value |
| Can source load block requests? | Sync loader fits latency budget | Async/timeout/circuit breaker for slow I/O |
| Do values have finite usable age? | Expiration + freshness metadata | Strict decisions require source checks |
| Multiple pods? | Per-pod L1 lowers latency | Redis L2/coordination if cluster misses together |
| Frequent source updates? | TTL suffices within stale budget | Domain events, version/fencing, invalidation |
| Large uneven values? | `maximumWeight` + weigher | Profile heap, admission, and serialization |
| Need bulk loading? | `getAll` can help | `CacheLoader.loadAll` and bounded batch SQL |
| Source returns NotFound or timeout? | Clear result type/exception policy | Negative caching TTL; never mask network errors |

### 17.3. Impact on Cache Warmup

Lazy loading shifts part of the cost from **startup** to **first requests**, so post-deploy p99 can spike even if steady-state p50 looks great. To balance:

1. Select hot keys from observed traffic, not the whole catalog.
2. Rate-limit prewarming and bound source concurrency.
3. Stagger warmup timing across pods using jitter.
4. When L2 is already warm, populate Caffeine from Redis rather than the DB.
5. Preserve `freshUntil`/revisions; never grant fresh deadlines to old snapshots.
6. Monitor memory and evictions so prewarming does not push out live hot keys.

## 18. Hands-On Exercise: Building LoadingCache for a Multi-Pod Catalog

### 18.1. Context

System setup:

- 8 Spring Boot pods, each running Caffeine L1; shared Redis L2; PostgreSQL as source of truth.
- 200,000 products, with 500 hot products driving 75% of reads.
- API averages 1,000 req/s, peaking at 3,000 req/s. DB reads take p50 20 ms, p99 180 ms.
- Each product snapshot includes: `tenantId`, `productId`, `locale`, `sourceRevision`, `sourceReadAt`, `freshUntil`, `displayPriceMinor`.
- **Display** descriptions/prices allow bounded staleness per business rules; **checkout** prices must never be decided solely from cache.
- Redis L2 can occasionally lose hot keys due to TTL, eviction, or failover; product updates emit domain events after DB commit.

### Task A — Build Standard Cache and Keys

1. Build an immutable `ProductKey` containing all payload-affecting dimensions; verify tenant isolation and locale.
2. Create an immutable `ProductSnapshot` carrying revision, absolute freshness deadline, and payload.
3. Configure `LoadingCache` with `maximumSize`, `expireAfterWrite`, and `recordStats` using **initial assumptions** tunable via measurements.
4. Write the loader to check Redis L2 first; call PostgreSQL only on L2 miss.
5. Distinguish Redis `MISS` from `UNAVAILABLE`: prevent all traffic from flooding the DB during Redis outages.

### Task B — Prove Per-Pod Coalescing

~~~text
Given: K is absent from cache; source load takes 150 ms.
When: 200 threads concurrently call LoadingCache.get(K) on one instance.
Then: assuming loader succeeds and no invalidation intervenes,
      200 source loads must not occur; assert actual loaderCalls.

Next: run the same test across 8 cold pods.
Then: measure remaining source loads after Caffeine and Redis L2.
~~~

Separate metrics clearly:

- `originalRequests`: 200 or more.
- `L1Misses`: lookups finding no valid L1 value.
- `actualL1LoaderInvocations`: actual loader executions.
- `RedisHits`, `RedisMisses`.
- `DBSourceAttempts`, including retries if any.

Never equate per-thread misses with DB queries. When one loader is running, many callers count as misses without each triggering its own load.

### Task C — Pick TTL and Refresh by Freshness

Suppose the source reads snapshot v12 at 10:00:00, `freshUntil=10:02:00`, and Caffeine `expireAfterWrite=15s`. One pod misses L1 at 10:01:59 and loads v12 from Redis.

1. Compute how long v12 is **still permitted** to be served per `freshUntil` (only about one second).
2. Explain why it cannot be served for 15 seconds just because L1 freshly inserted it.
3. If using `refreshAfterWrite(10s)`, describe when refresh triggers and what data is served while refresh runs.
4. Simulate consecutive refresh failures; determine when stale serving must halt at the hard deadline.
5. Explain the difference between "short TTL for freshness" and "eviction from heap pressure".

### Task D — Error Design and Testing

Implement tests/fault injection for:

~~~text
T1: Loader succeeds -> same-key hit does not re-query DB.
T2: Loader throws exception -> not cached as fake NotFound.
T3: Source returns genuine NotFound -> negative-cached with separate TTL.
T4: Fake ticker passes expireAfterWrite -> get performs a new load.
T5: 100 concurrent threads miss together -> loader count drops sharply.
T6: 8 cold pods + Redis miss -> measure cluster-wide duplicate DB calls.
T7: Redis unavailable -> DB fallback respects quota/bulkhead.
T8: DB commits v13, v12 loader finishes late -> block stale publish.
T9: One pod misses invalidation event -> handle reconnect/freshness.
T10: Long-tail requests surge -> maximumSize/heap/GC stay within budget.
~~~

Do not assert HTTP status codes alone. Cross-check `sourceRevision`, `freshUntil`, actual loader counts, DB QPS, Caffeine hit ratio, and p95/p99 before/during/after each fault.

### Task E — Compare Three Strategies

| Approach | Strengths | Limits/risks |
| --- | --- | --- |
| Manual `ConcurrentHashMap.get/put` | Simple, minimal dependencies | Must hand-roll TTL, eviction, single-flight; prone to duplicate loads |
| Per-pod Caffeine `LoadingCache` | Lazy loading, local coalescing, TTL/capacity/stats | Loader can block; other pods still miss; needs invalidation |
| Caffeine L1 + Redis L2 + budgeted loader | Cuts round-trips and shares hot set across pods | Higher complexity: distributed misses, failover, versions, source protection |

Compare on **the same workload**, not nanosecond `HashMap.get` microbenchmarks. Although a cache provider adds minor overhead, cutting DB queries and stabilizing heap often improves end-to-end latency drastically.

## 19. Deployment Checklist and Self-Check Questions

### 19.1. Pre-Production Checklist

| Item | Verification question |
| --- | --- |
| Key correctness | Does the key include tenant/locale/currency/segment/schema and canonicalize properly? |
| Value safety | Is the snapshot immutable? Does it carry source revision and deadline if needed? |
| Loader ownership | Is there one clear load path? Are L2 hit, miss, and unavailable distinguished? |
| Timeouts | Do Redis/DB calls have timeouts fitting the request deadline? |
| Coalescing | Tested multiple concurrent threads for the same key in one JVM? |
| Distributed misses | Evaluated multiple pods missing L2 concurrently against DB capacity? |
| Failure semantics | Are exceptions, `null`, NotFound, and timeouts distinguished? |
| Negative caching | Does NotFound have its own TTL and never store transient source errors? |
| Expiration | Are `expireAfterWrite`/`expireAfterAccess` chosen per business rules? |
| Refresh | Understood that `refreshAfterWrite` is not a cron job? Background budget set? |
| Memory | `maximumSize` or `maximumWeight` sized within heap budget? |
| Invalidation | Are DB commit, outbox/events, and L1 fan-out protocols defined? |
| Stale loaders | Are revision/epoch checks enforced at publish time if required? |
| Spring integration | Using proper CacheManager or direct LoadingCache without accidental double caching? |
| Instrumentation | Are CacheStats, DB attempts, p95/p99, heap/GC, and data age tracked? |
| Resilience | Tested Redis outage, source timeout, pod restart, and lost events? |

### 19.2. Self-Check Questions

1. How does `LoadingCache.get(key)` differ from `getIfPresent(key)` when a key is absent?
2. Why is `LoadingCache` called lazy loading rather than preloading the entire catalog?
3. How does `Cache.get(key, mappingFunction)` differ from `getIfPresent; load; put` in atomicity?
4. How are concurrent same-key misses coalesced within one JVM? Why do multiple pods still load redundantly?
5. Does a mapping function throwing an exception or returning `null` create a valid cached entry?
6. How does a verified NotFound differ from a timeout or unavailable Redis?
7. Does `getAll(keys)` guarantee a single batched SQL query? What is required for bulk loading?
8. Why does `expireAfterWrite` not guarantee the source stayed unchanged between loads?
9. Is `expireAfterAccess` suitable as a hard freshness limit for hot keys?
10. Does `refreshAfterWrite` run automatically on a schedule for unread keys?
11. If refresh fails, can stale data be served forever? What is the role of `freshUntil`?
12. Why must a nearly expired L2 snapshot never receive a full fresh TTL in L1?
13. When values vary in size, why use `maximumWeight` with a weigher?
14. Does an L1 `LoadingCache` ensure Pod B receives invalidations from Pod A?
15. Why does Caffeine not automatically block revision 10 if a writer committed revision 11?
16. Is `@Cacheable(sync=true)` equivalent to an automatic `LoadingCache` or a distributed lock?
17. If 10,000 distinct keys miss concurrently, is per-key single-flight enough to protect the DB?
18. Which metrics prove lazy loading is simultaneously fast, cuts source load, **and preserves freshness**?

**Completion criteria:** You can use **Caffeine `LoadingCache` for on-demand loading**, accurately distinguish hits/misses, `get` vs. `getIfPresent`, and understand same-key coalescing in one JVM along with its limits. You configure TTL/refresh/capacity from business requirements, separate NotFound from source errors, implement budgeted loaders with timeouts, and know when Redis L2 or invalidation is needed. Finally, you validate results with concurrency/expiration tests, cache hits/misses, DB QPS, p95/p99, heap, and stale reads—ensuring **DATA_CACHING** reduces latency and source load while controlling correctness, freshness, and capacity.
