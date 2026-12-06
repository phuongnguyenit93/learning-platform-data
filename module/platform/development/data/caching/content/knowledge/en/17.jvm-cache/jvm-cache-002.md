# ConcurrentHashMap and the Guarantees That Do Not Include TTL

## 1. A Concurrent Map Is Not Yet a Complete Cache

In the **Caching in the JVM** chapter of the **DATA_CACHING** module, an easy caching pattern to write is:

~~~java
private final ConcurrentHashMap<String, ProductSnapshot> cache =
    new ConcurrentHashMap<>();

ProductSnapshot get(String key) {
    return cache.computeIfAbsent(key, this::loadFromDatabase);
}
~~~

This snippet has advantages: threads in the **same JVM** can access the map safely, and `computeIfAbsent` coordinates populating an absent key. However, it leaves fundamental cache questions unanswered:

- Will a record sitting in the map for over 30 days expire automatically?
- When the database updates a price, who invalidates the stale entry?
- If there are one million keys, does the map automatically cap entry count and memory?
- Can a loader reading an old snapshot `put` after an invalidation event?
- With eight Spring Boot pods, do operations on pod A coordinate with pod B?
- When the source times out, what mechanism classifies errors, retries, and blocks cache stampedes?

**ConcurrentHashMap solves concurrency for map operations, not cache lifecycle and freshness policies.** The goal of DATA_CACHING is to reduce latency and data source load while controlling **correctness, freshness, and capacity**; thread safety must be clearly distinguished from TTL, eviction, invalidation, and consistency.

After this lesson, you can explain the atomicity/visibility guarantees of `ConcurrentHashMap`; properly use `putIfAbsent`, `computeIfAbsent`, `compute`, `merge`, and conditional `remove`; recognize risks of mutable values, memory growth, and single-JVM-only single-flight; design caches with Caffeine, Spring Cache, and Redis; and write tests for TTL, races, and overload.

## 2. What Does `ConcurrentHashMap` Provide and Not Provide?

`java.util.concurrent.ConcurrentHashMap` is a `ConcurrentMap` implementation designed for concurrent reads and writes across multiple threads within one Java process.

| Topic | Guarantees You Can Rely On | What Must Not Be Inferred |
| --- | --- | --- |
| Map structure | Public operations per contract are safe for concurrent access | Every business sequence using the map is atomic |
| `get`, `put` | Each operation has well-defined concurrency semantics | `get` followed by `put` is a transaction |
| Conditional operations | `putIfAbsent`, `remove(key,value)`, `replace` check/write atomically | Atomic coordination with a database or Redis |
| Computation | `computeIfAbsent`, `compute`, `merge` coordinate updates per key | Built-in timeouts, refresh, or cluster-wide single-flight |
| Visibility | Key updates have a happens-before relationship with retrievals observing that update | Mutable objects are automatically protected from field modification |
| Iteration | *Weakly consistent* iterators work while the map changes | Atomic snapshot of all keys and values |
| Lifecycle management | The application can remove entries via API | TTL, expire-after-access, size cap, eviction policy |
| Scope | Threads share the **same map object** in one JVM | Key/value synchronization across multiple pods |

### 2.1. Thread-Safe per Operation, Not Thread-Safe Across the Workflow

~~~java
if (!cache.containsKey(key)) {
    cache.put(key, loadFromDatabase(key));
}
~~~

Threads A and B can both observe `containsKey == false` and then both load from the database. Each `containsKey` and `put` is valid, but **the two-step sequence is not atomically protected**. If B loads version 12 and puts first, while A loads version 11 and puts later, the cache can even regress in revision.

### 2.2. CHM Does Not Understand Business Revisions

Even after the DB commits product revision 12, the map still accepts:

~~~java
cache.put("P123", snapshotVersion11);
~~~

CHM does not know revision 11 is stale, nor does it know about TTLs or update events. If only newer snapshots should be accepted, the application must supply revision comparison and **enforce the check at the publication point** with appropriate atomicity.

## 3. Visibility and the Java Memory Model: Safe Publication, Not Magic

CHM has well-defined memory visibility semantics. A mapping update for a key has a **happens-before** relationship with a corresponding retrieval that observes the new value. With immutable values:

~~~java
record ProductSnapshot(
    String productId,
    long sourceRevision,
    long priceMinor,
    String currency
) {}

ConcurrentHashMap<String, ProductSnapshot> map =
    new ConcurrentHashMap<>();

// Writer thread:
map.put("tenant:42:product:P123",
    new ProductSnapshot("P123", 12, 450_000, "VND"));

// Reader thread:
ProductSnapshot current =
    map.get("tenant:42:product:P123");
~~~

A reader observing the published mapping sees the initialized state of the `record` under the corresponding Java Memory Model rules. You do not need to manually slap `volatile` onto every operation to replace the map's built-in guarantees.

However, distinguish three things:

1. **Visibility** of a published value.
2. **Atomicity** of replacing a key's mapping.
3. **Business correctness**: is it the required version, is access still authorized, and is it within the freshness budget?

CHM helps with (1) and partially (2); it does not prove (3).

### 3.1. No Atomic Snapshot Across All Keys

~~~text
Thread A: put(K1, revision=10)
Thread B: put(K2, revision=20)
Thread C: iterates the entire map
~~~

CHM's iterator is **weakly consistent**: it may reflect some concurrent modifications and miss others; it must not be treated as a point-in-time snapshot of the entire map. A `forEach` loop does not make updates to two keys into a transaction.

`size()` and `mappingCount()` under concurrent updates should be treated as operational metrics/estimates, not absolute point-in-time business invariants.

### 3.2. CHM Does Not Accept Null Keys or Values

~~~java
map.put("P123", null); // NullPointerException
~~~

`get` returning `null` means **there is no mapping**, not “searched and the product does not exist”. Negative caching requires a dedicated entry type such as `Found`/`NotFound` or a sentinel, with its own TTL and business rules; never cache timeout errors as NotFound.

## 4. Choosing the Right Atomic Primitive for a Single Key

### 4.1. `get` + `put` Does Not Coalesce Loaders

~~~java
ProductSnapshot current = cache.get(key);
if (current == null) {
    cache.put(key, loadFromDatabase(key));
}
~~~

Two threads missing together can load from the DB concurrently, and each puts a value.

### 4.2. `putIfAbsent` Only Avoids Overwriting at the Put Step

~~~java
ProductSnapshot loaded = loadFromDatabase(key);
ProductSnapshot existing = cache.putIfAbsent(key, loaded);
return existing != null ? existing : loaded;
~~~

Only one value wins when the key is absent, yet **both loaders already ran beforehand**. Do not treat `putIfAbsent` as cache stampede protection for the source read step.

### 4.3. `computeIfAbsent` Coordinates Computation for an Absent Key

~~~java
ProductSnapshot snapshot =
    cache.computeIfAbsent(key, this::loadFromDatabase);
~~~

In `ConcurrentHashMap`, mapping computation for an absent key is **atomic**. The mapping function is applied at most once per compute invocation when the key is in an eligible state per contract; competing updates may block while the computation runs.

This **does not mean “loaded strictly once forever”**:

- If the mapping function returns `null`, no entry is inserted.
- If the mapping function throws an exception, no mapping is created; subsequent calls can retry.
- After `remove` or invalidation, the next compute can reload.
- With 10 JVMs, each local CHM can compute the same logical key.
- If the source changes between two reads, CHM does not compare old vs. new revisions.

### 4.4. `compute` and `merge` Are for Atomic Updates

~~~java
ConcurrentHashMap<String, Long> counts = new ConcurrentHashMap<>();

counts.merge("P123", 1L, Long::sum);
counts.compute("P123", (k, old) -> old == null ? 1L : old + 1L);
~~~

Unlike a separate read-then-put:

~~~java
long old = counts.getOrDefault("P123", 0L);
counts.put("P123", old + 1L); // Race: lost increment.
~~~

The `merge` and `compute` lines are **two separate alternatives**, not two statements required to run back-to-back to increment once. For very hot metrics counters, `LongAdder` may fit better; it also does not produce an exact global sum under concurrent updates.

### 4.5. Conditional remove/replace Prevents Deleting a Newer Mapping

~~~java
ProductSnapshot observed = cache.get(key);
if (observed != null) {
    cache.remove(key, observed);
}

// In another update flow:
cache.replace(key, expectedSnapshot, updatedSnapshot);
~~~

The condition is evaluated atomically by the map, useful when one thread tries to delete a previously observed object that another thread just replaced. The comparison relies on the value's equality semantics; it does not inherently understand business revisions.

## 5. `computeIfAbsent` and the Cost of Slow Loaders

~~~java
return cache.computeIfAbsent(
    key,
    k -> database.loadProduct(k) // May time out after several seconds.
);
~~~

CHM must coordinate the computation with competing updates on that key. If the database times out after 10 seconds, multiple requests missing a hot key may wait and inflate p99.

**Allowing only one concurrent computation per key does not imply proper timeouts or resilience.** You need:

- Loader timeout limits and an overall request deadline.
- A concurrency limit on loaders across different keys using a bulkhead.
- Transient error classification before retrying; use backoff + jitter, max attempts, and a retry budget.
- No unbounded I/O or non-idempotent side effects inside the mapping function.
- Avoid having the mapping function mutate the same map or re-enter the key: this risks recursion/update conflicts, and Java can throw `IllegalStateException` for certain recursive updates.

### 5.1. One JVM Is Not a Cluster

~~~text
Pod A: ConcurrentHashMap_A.computeIfAbsent(K)
Pod B: ConcurrentHashMap_B.computeIfAbsent(K)
Pod C: ConcurrentHashMap_C.computeIfAbsent(K)
~~~

Three **independent** maps can all load from the database simultaneously. To reduce cluster-wide duplicate loads, use Redis L2 and coordination on L2 misses, or apply source load limits. Per-key operations in CHM are not a distributed lock.

### 5.2. Key Normalization Also Governs Coalescing

`tenant:42:product:P123` and `tenant:042:product:P123` might represent the same entity yet become two keys if not canonicalized; `tenant:42:locale:vi:product:P123` and the English version **must** be two keys when payloads differ. Wrong cache keys increase duplicate loads or mix data across tenants/locales.

## 6. Mutable Values: A Safe Map Structure Does Not Make Inner Objects Safe

~~~java
class MutableProduct {
    String id;
    java.math.BigDecimal price;
    java.util.List<String> tags;
}

ConcurrentHashMap<String, MutableProduct> cache =
    new ConcurrentHashMap<>();

MutableProduct product = cache.get("P123");
product.price = new java.math.BigDecimal("450000");
product.tags.add("sale");
~~~

Two threads can hold **references to the same object**. Updating `price` and `tags` here **bypasses `compute` and `put`**, so CHM does not protect them from data races. A reader may observe an updated price alongside an old tag list, or modify a non-concurrent collection while another thread iterates it.

### 6.1. Prefer Immutable Snapshots

~~~java
import java.math.BigDecimal;
import java.util.List;

record ProductSnapshot(
    String productId,
    long revision,
    BigDecimal price,
    List<String> tags
) {
    ProductSnapshot {
        tags = List.copyOf(tags); // Defensive copy.
    }
}
~~~

When the price changes, create a new snapshot and replace **the mapping**, rather than mutating the cached object:

~~~java
cache.put("P123", new ProductSnapshot(
    "P123", 12, new BigDecimal("450000"), List.of("sale")
));
~~~

`List.copyOf` copies the list structure but **does not deep-copy mutable elements**. For values with nested objects, choose a deeper immutable model or perform appropriate defensive copying.

### 6.2. Do Not Cache JPA Entities Attached to a Persistence Context

Hibernate/JPA entities may carry lazy proxies, dirty tracking, mutable collections, and transaction lifecycles. An entity instance read and modified across concurrent requests easily produces confusing states. Cache **session-detached DTOs/snapshots** carrying revision and freshness metadata, preventing readers from mutating source entities via cached references.

### 6.3. Atomic Map Updates Do Not Make Multi-Field Mutations on Mutable Values Atomic

`cache.compute(key, (k, value) -> ...)` only provides a per-key mapping update boundary for threads coordinating via the map. If another thread already grabbed a reference to `value` and mutates it outside the map, it **is not** obeying the same critical section; you cannot claim races are eliminated.

## 7. Completely Missing Guarantees: TTL, TTI, Refresh, and Eviction

**TTL (*time to live*)** caps how long a snapshot is usable from a reference point. **TTI / expire-after-access** relates to idle duration without access. **Eviction** frees space when the cache reaches its limit. **Refresh** reloads a new value upon a condition. These are distinct policies.

| Policy | Example | Built into `ConcurrentHashMap`? |
| --- | --- | --- |
| Expire after write | Considered expired 60 seconds after entry creation/replacement | **No** |
| Expire after access | Expires after 5 minutes without access | **No** |
| Variable expiration | Each key has its own `freshUntil` | **No** |
| Refresh after write | After 30 seconds, a read can trigger a refresh | **No** |
| TTL grace / stale-while-revalidate | Allows brief staleness while reloading in the background | **No** |
| Physical cleanup | Deletes expired entries to free heap | **No** |
| Size/weight-based eviction | Keeps only the hot set within budget | **No** |
| Admission policy | Decides whether to admit a new key over a retained hot key | **No** |
| Cache metrics | Hit/miss, eviction/expiration, load duration | No built-in dedicated cache stats suite |

A mapping inserted via `put` can persist until the application explicitly deletes/replaces it, the map is garbage collected, or the JVM exits. **There is no secret timer** causing CHM to purge entries when a TTL elapses.

### 7.1. Logical Expiry Differs from Physical Removal

Suppose code manually checks:

~~~text
if now >= entry.expiresAt:
    return cache miss
~~~

That is only **logical expiration**: not returning an expired entry. If the key is never read again, an expired entry remains in the map occupying heap forever. Reclaiming memory requires **physical cleanup**, an eviction policy, or a dedicated cache structure.

### 7.2. TTL Does Not Prove Data Is the Latest

With a 60-second TTL, if the database changes after 5 seconds, the map can still serve the stale version for the remaining 55 seconds. TTL only bounds snapshot age per policy; it does not provide **event invalidation**, source revisions, or transactional consistency.

### 7.3. Do Not Confuse Capacity Eviction with Business Invalidation

- **Eviction**: an entry leaves the cache because it is less valuable to keep or due to memory pressure, not because the database changed.
- **Expiration**: an entry is no longer valid by time limit.
- **Invalidation**: the application or a business event actively invalidates a copy.

CHM does not distinguish these reasons. Scattering manual `remove` calls in many places makes it hard to know why the hit ratio dropped.

## 8. Unbounded Capacity: A Local Cache Can Exhaust JVM Heap

A query cache with high-cardinality dimensions easily multiplies keys:

~~~text
20,000 users
× 10 search queries/user
× 5 filter/sort combinations
= 1,000,000 logical keys
~~~

CHM holds **strong references** to keys and values plus map structural overhead. If entries contain large object graphs, retained heap can far exceed serialized JSON size.

**Without `maximumSize`, there is no policy to proactively drop less useful keys.** A cache with a great hit ratio can simultaneously drive up GC pauses, degrade p99, and eventually cause OOMKilled.

### 8.1. Operational Consequences

- Heap and old generation grow, leading to more frequent full/mixed GCs.
- Unused objects stay inside the map and cannot be GC'd.
- Container restarts wipe all of L1, sending traffic straight to Redis/DB.
- One tenant with high query cardinality evicts or crowds out other tenants' cache space.
- Personalized data stays retained longer than intended without invalidation.

### 8.2. Initial Budget Estimation

Suppose heap allocated for the local cache is `M` and average retained size per entry is `W`:

\[
\text{entryBudget} \approx \left\lfloor \frac{M}{W}\right\rfloor
\]

**Illustrative** example: 128 MiB for cache at 4 KiB retained/entry yields roughly:

\[
\frac{128\times1024}{4}=32{,}768\text{ entries}
\]

This number is **not a production setting**. Object headers, key sizes, alignment, pointer graphs, serializers, and value size distributions all affect memory; measure actual heap. When entry sizes vary widely, **weight** limits are usually more meaningful than key counts.

### 8.3. `remove` Does Not Immediately Free All Memory

After `remove`, a value becomes eligible for GC only if no other references exist. An in-flight request may still hold the old snapshot. Conversely, a map holding expired entries that no request ever reads again continues referencing them until cleanup runs. This is why **logical TTL** must be paired with heap management.

## 9. Hand-Rolling TTL with CHM: Possible, but Easy to Miss Edge Cases

A minimal pattern wraps each value with a write timestamp:

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

// Uses object identity for conditional remove; do not override equals.
final class TimedEntry<T> {
    private final T value;
    private final long writtenAtNanos;

    TimedEntry(T value, long writtenAtNanos) {
        this.value = Objects.requireNonNull(value);
        this.writtenAtNanos = writtenAtNanos;
    }

    T value() { return value; }
    long writtenAtNanos() { return writtenAtNanos; }
}

final class SimpleLazyTtlCache<T> {
    private final ConcurrentHashMap<String, TimedEntry<T>> map =
        new ConcurrentHashMap<>();
    private final long ttlNanos;

    SimpleLazyTtlCache(Duration ttl) {
        if (ttl.isZero() || ttl.isNegative()
                || ttl.compareTo(Duration.ofDays(1)) > 0) {
            throw new IllegalArgumentException("TTL must be 0..1 day");
        }
        ttlNanos = ttl.toNanos();
    }

    void put(String key, T value) {
        map.put(key, new TimedEntry<>(value, System.nanoTime()));
    }

    Optional<T> getFresh(String key) {
        TimedEntry<T> observed = map.get(key);
        if (observed == null) return Optional.empty();

        long elapsed = System.nanoTime() - observed.writtenAtNanos();
        if (elapsed < ttlNanos) {
            return Optional.of(observed.value());
        }

        // Remove only the observed mapping to avoid deleting a newer value.
        map.remove(key, observed);
        return Optional.empty();
    }
}
~~~

Assume `T` is non-null, TTL is bounded well below `nanoTime` wraparound, values are published immutably, and all readers go through `getFresh`. This is a **lazy TTL illustration**, not a production cache.

### 9.1. Why Use `System.nanoTime()`?

`System.nanoTime()` measures **elapsed time** within the same process, not wall-clock time. If you use `System.currentTimeMillis()` for timeouts and the host clock shifts due to NTP/admin adjustments, relative deadlines can stretch or shrink unexpectedly. For cross-service/pod business deadlines, use a reliable absolute reference like `freshUntil` with a dedicated clock-skew policy.

### 9.2. What Conditional Remove Protects Against

~~~text
Thread A: get K -> sees expired entry v10.
Thread B: put K -> replaces with v11.
Thread A: remove(K, observedV10) -> does not delete v11.
~~~

If using unconditional `map.remove(key)`, A could accidentally delete the v11 snapshot B just wrote. `remove(key, observed)` avoids this race for the observed mapping.

In the example above, `TimedEntry` intentionally uses **object identity** rather than a `record` with value-based `equals`. If two distinct entries happen to have equal fields (e.g., identical coarse-grained timestamps and equal values), value-based `equals` in conditional remove could fail to distinguish the new mapping from the old one. A per-entry identity/token avoids that **ABA** issue, though it still provides no source revision guard.

### 9.3. Remaining Gaps

- **No proactive cleanup**: expired keys never read again stay in the map.
- **No size cap**: one million valid keys can still exceed heap.
- **No load coalescing**: concurrent misses hit the source together if callers load manually.
- **No refresh**: every miss must reload or callers must design refresh separately.
- **No per-key TTL**: example uses a single `ttlNanos` for the whole map.
- **No event invalidation**: DB changes before TTL still serve the stale snapshot.
- **No atomic freshness check with DB updates**: value can go stale between `getFresh` check and response send.
- **No hit/miss, eviction, or load latency metrics** unless the app adds them.
- **No distinction between expired and absent key** in the return value.
- **No stale-publish prevention** when an old loader finishes late after invalidation.

**Do not use this lazy TTL pattern as an excuse to rebuild all of Caffeine.** Every new requirement—refresh, async loading, key weights, stats, stampede protection, per-entry expiry—quickly makes custom code more complex than a battle-tested library.

## 10. Common Races in DIY Caches

### 10.1. Thread A Sees Expired While Thread B Already Refreshed

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant M as ConcurrentHashMap
    participant B as Loader B
    A->>M: GET K -> expired v10
    B->>M: PUT K = v11
    A->>M: remove(K, observed v10)
    M-->>A: false, mapping changed
    Note over M: v11 remains intact
~~~

Conditional remove prevents **accidentally deleting a newer mapping**, though A still has to handle the cache miss and an appropriate deadline.

### 10.2. Read–Invalidate–Put: An Old Loader Re-inserts a Deleted Entry

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant D as Database
    participant W as Writer
    participant M as Local map
    R->>M: GET K -> miss
    R->>D: Load P123
    D-->>R: snapshot revision 10
    W->>D: COMMIT revision 11
    W->>M: REMOVE K after commit
    R->>M: PUT snapshot revision 10
    Note over M: Cache holds stale copy again after invalidation
~~~

CHM knows nothing about `COMMIT` and does not record “minimum version must be ≥11” when a key is deleted. `computeIfAbsent` helps coordinate loaders **within one map**, but cannot prevent races with DB commits or events from another system.

### 10.3. Two Loaders Publish, Older Copy Arrives Late

~~~text
Loader A reads revision 10, pauses.
Loader B reads revision 11, puts v11.
Loader A wakes up, unconditionally puts v10.
Final cache = v10, even though final DB = v11.
~~~

A revision-aware update in CHM:

~~~java
void applyIfNewer(
    ConcurrentHashMap<String, ProductSnapshot> cache,
    String key, ProductSnapshot incoming
) {
    cache.compute(key, (k, current) -> {
        if (current == null) return incoming;
        return incoming.revision() > current.revision()
            ? incoming
            : current;
    });
}
~~~

This rule rejects lower versions **while the newer entry still exists**, but if the entry already expired or was removed, `current == null` and the older version can be accepted. Protecting across invalidations requires a **watermark/epoch** that does not vanish with the cached value, versioned keys, or source verification when business rules require it. In-CHM operations also do not coordinate other JVMs.

## 11. Caffeine: Concurrent Map Plus Lifecycle and Memory Policies

When a local in-JVM cache is needed, **Caffeine** provides dedicated mechanisms atop a concurrent cache structure: capacity management, expiration, loading, refresh, and stats (depending on configuration).

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> local = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();

ProductSnapshot hit = local.getIfPresent("tenant:42:product:P123");
~~~

Here:

- `maximumSize(20_000)` is a **cache-policy entry cap**, instead of keeping all keys forever; actual maintenance/admission can be asynchronous by design.
- `expireAfterWrite(30s)` bounds lifecycle from entry creation/replacement time.
- `recordStats()` enables retrieving metrics such as hits/misses and relevant evictions/loads when appropriate.
- `getIfPresent` does not automatically load from the source on miss; the caller must define fallback/loader behavior.

### 11.1. Comparing Three Common Caffeine Policies

| Policy | Goal | Consequences to Understand |
| --- | --- | --- |
| `expireAfterWrite(30s)` | Entry expires based on write/replace time | Frequent reads do not extend snapshot lifetime |
| `expireAfterAccess(5m)` | Entry expires after an idle period | Hot keys can live very long even if source changes; unsuitable as sole hard freshness bound |
| `refreshAfterWrite(30s)` | After the set duration, an eligible read can trigger refresh | Does not periodically refresh all keys automatically; may serve stale value during refresh; not equivalent to expiration |

**Caffeine does not automatically know about database changes.** TTL/expiration alone is still insufficient if business requirements demand immediate post-commit invalidation. Similarly, `expireAfterAccess` keeping hot values in cache for a long time can cause staleness without event/revision validation.

### 11.2. Logical Expiration and Memory Cleanup

An expired Caffeine entry will not be returned as a valid hit under the expiration policy. Physical removal and listeners may be processed via cache accesses/writes/maintenance; do not assume a background thread deletes it at the exact deadline millisecond unless a scheduler is configured and verified. This is the difference between **read-result semantics** and **when heap is reclaimed**.

### 11.3. Concurrent Loaders

~~~java
import com.github.benmanes.caffeine.cache.LoadingCache;

LoadingCache<String, ProductSnapshot> loading =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .build(key -> repository.loadSnapshot(key));

ProductSnapshot value = loading.get("tenant:42:product:P123");
~~~

`LoadingCache.get` coordinates loads for the corresponding key **within one instance**. During miss bursts, requests for the same key can avoid duplicate source calls. Yet I/O can be slow, fail, or interleave with invalidation; timeouts, budgets, and correctness policies are still needed at the service layer.

If heap must be bounded by value size, consider `maximumWeight` with a `weigher`, but estimate retained footprint and test in practice; weight is not automatically inferred from the actual bytes of an object graph.

## 12. Spring Cache: `@Cacheable` Does Not Add TTL to `ConcurrentMapCache`

Spring Cache is an **abstraction**: annotations and `CacheManager` determine lookup/write points, while the provider determines storage, expiration, eviction, and distribution.

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class ProductQueryService {
    private final ProductRepository repository;

    ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productDetails",
        key = "'v4:tenant:' + #p0 + ':product:' + #p1"
    )
    public ProductSnapshot find(String tenantId, String productId) {
        return repository.loadSnapshot(tenantId, productId);
    }
}
~~~

This snippet only shows where Spring performs cache lookup/put via an interceptor, assuming caching is enabled and configured. It **contains no TTL**. If the backing provider is `ConcurrentMapCache`, entries can stay alive until code evicts, clears, or the instance stops.

### 12.1. `ConcurrentMapCacheManager` Is Typically for Simple Environments

~~~java
import org.springframework.cache.CacheManager;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.Bean;

@Bean
CacheManager simpleCacheManager() {
    return new ConcurrentMapCacheManager("productDetails");
}
~~~

This manager creates caches over an in-process concurrent map structure; **do not infer** that `productDetails` will expire after 30 seconds just because a `@Cacheable` annotation uses it.

An important difference: raw `ConcurrentHashMap` forbids null values, whereas Spring `ConcurrentMapCache` can support **caching null results using an internal marker** when configured to allow nulls. Never assume a provider behaves identically to the native map.

### 12.2. Use `CaffeineCacheManager` When TTL and Size Caps Are Needed

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ProductCacheConfiguration {
    @Bean
    CaffeineCacheManager caffeineCacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productDetails");
        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .recordStats()
        );
        return manager;
    }
}
~~~

When the application actually uses the `CaffeineCacheManager` bean above, the `productDetails` cache will be governed by those policies. In applications with **multiple CacheManagers**, select the proper bean via configuration or qualifiers; never assume every `@Cacheable` uses Caffeine simply because the dependency is on the classpath.

### 12.3. Meaning of `@Cacheable(sync = true)`

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1",
    sync = true
)
public ProductSnapshot find(String tenantId, String productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

`sync=true` asks the cache implementation to synchronize loading of the same key when supported. It **does not mean Spring creates a distributed lock across all pods**, nor does it choose a TTL. Verify behavior for your actual provider and framework version.

In Spring proxy mode, calling a cached method from **within the same bean** via self-invocation usually bypasses the cache interceptor. The application may then hit the source on every call despite the annotation. Verify with integration tests/traces instead of just reading the code.

### 12.4. Does `@CacheEvict` Automatically Run After Commit?

~~~java
@CacheEvict(cacheNames = "productDetails",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1")
public void invalidate(String tenantId, String productId) {
    // Application-layer invalidation path.
}
~~~

`@CacheEvict` triggers eviction via the interceptor/CacheManager; it does not prove **timing relative to a DB transaction commit** and does not broadcast invalidation to Caffeine in other JVMs. If the database rolls back, or an after-commit callback is lost when the process crashes, cache state can become wrong or delayed.

For data requiring reliable events, combine a transaction/outbox with consumers and design broadcast/version validation; that is an architectural responsibility **outside CHM and annotations**.

## 13. Single JVM, Multiple JVMs, and Multi-Tier Caches: Scope of Guarantees Changes

`ConcurrentHashMap` and a Caffeine instance are both **L1 local caches**. If a cluster has eight pods, there are eight independent memory spaces:

~~~mermaid
flowchart TD
    U["Client"] --> L["Load balancer"]
    L --> A["Pod A: Caffeine / ConcurrentHashMap A"]
    L --> B["Pod B: Caffeine / ConcurrentHashMap B"]
    L --> C["Pod C: Caffeine / ConcurrentHashMap C"]
    A --> R["Shared Redis L2"]
    B --> R
    C --> R
    R --> DB["Source-of-truth Database"]
~~~

### 13.1. A Local Hit Does Not Check Redis

If Pod A holds revision 10 in L1, Redis has been updated to revision 11, yet Pod A still hits L1, requests routed to A can receive the stale copy **without ever calling Redis**.

~~~text
Database:  revision 11
Redis L2:  revision 11
Pod A L1:  revision 10
Pod B L1:  revision 11
~~~

Adding a concurrent map on pod A does not change this situation. You need event-based **L1 invalidation**, revision/epoch validation, an L1 TTL within the freshness budget, or bypassing the local cache at decision points.

### 13.2. Event Broadcast vs. Work-Sharing Consumer Groups

If using Redis Pub/Sub to signal invalidation, subscribed pods receive events; an offline pod can miss them because Pub/Sub does not retain messages for replay. If using Redis Streams with **one shared consumer group across pods**, each event is typically delivered to one worker member, **not** broadcast to every L1.

To make every pod evict its Caffeine cache, design a fanout topology, revalidation/replay after reconnect, or fallback TTL/version checks. No in-JVM map library handles message delivery on its own.

### 13.3. Caffeine L1 and Redis L2 Have Different TTLs

Suppose:

~~~text
10:00:00 Redis L2 loads snapshot v10, TTL 120s
10:01:59 Pod A L1 misses, fetches snapshot v10 from Redis
10:02:00 Redis entry expires
10:02:14 Pod A L1 expires only after its own 15s TTL
~~~

If the total freshness budget from when the source snapshot was loaded is only **120 seconds**, L1 granting a fresh 15-second TTL starting at 10:01:59 exceeds the budget. You cannot look only at `L1 TTL=15s` and conclude maximum staleness is 15 seconds.

### 13.4. Propagating Source Metadata Across Tiers

~~~json
{
  "tenantId": "42",
  "productId": "P123",
  "sourceRevision": 47,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:02:00Z",
  "payload": {
    "displayPriceMinor": 450000,
    "currency": "VND"
  }
}
~~~

When promoting from Redis to Caffeine:

~~~text
remaining = freshUntil - trustedNow
effectiveL1Ttl = min(configuredL1Ttl, remaining)
if remaining <= 0:
    do not treat snapshot as fresh
~~~

`freshUntil` must reflect the validity boundary of the source snapshot, never reset when crossing a cache tier; account for clock skew/replica lag when comparing times across hosts. **Revisions must still be checked**: a snapshot within its time window can still be stale after a newer DB commit.

## 14. Invalidation, Consistency, and Races Not Solved by CHM

An application might call `map.remove(key)` when the database updates. Yet you must distinguish:

1. **DB commit:** the change has become the source of truth.
2. **Cache invalidation:** removing/replacing copies so subsequent requests load accurate data.
3. **In-flight loader:** a request that read an old snapshot but has not written it to cache yet.
4. **Inter-process fanout:** other instances may hold different local copies.

### 14.1. Post-Commit Invalidation Is Necessary but Not Sufficient

If you evict **before DB commit**, a cache-miss request can read the old version and put it back; the transaction could also roll back. If you evict **after commit**, the business ordering is cleaner, yet there is a window where the process can crash after commit before emitting the event.

**Transactional outbox** writes the DB update and event record in the **same transaction before commit**, enabling a relay/CDC to publish durable post-commit events. Still, an outbox does not prevent delayed events, duplicate consumer deliveries, or in-flight loaders writing stale copies after eviction.

### 14.2. Local Revision Checks Need Proper Atomic Publication

If the map still holds a revision 12 entry, a `compute` comparing revisions can reject revision 11. But once revision 12 has been removed via `remove`, `current == null`; a revision 11 loader could be accepted.

To protect reliably against observed events, maintain a **watermark/epoch** separate from the cached value and serialize:

~~~text
on event Invalidated(K, minRevision=12):
    atomic relative to local publish(K):
        localEpoch[K]++
        minRevision[K] = max(minRevision[K],12)
        remove cache[K]

on loader finish snapshot(K,revision=11):
    atomic relative to event handler:
        if epoch changed during load or revision < minRevision[K]:
            reject snapshot / retry bounded
        else:
            publish snapshot
~~~

If you check the epoch and then perform a network call or separate map put **outside the same critical section**, an event can interleave in between. You need an appropriate per-key gate/lock/atomic state and bounded metadata lifecycle; an unbounded watermark map can also cause a memory leak.

**A local epoch only prevents races with events the instance has observed.** If a pod was offline and missed events, it cannot know the newer revision. For strict consistency requirements, read/verify at the source or revision metadata with suitable guarantees at decision time.

### 14.3. Never Use Cache to Prove Transactional Invariants

Display prices might tolerate a few seconds of staleness per contract. Yet for order checkout prices, inventory, or revoked permissions, simply calling `get` from CHM/Caffeine with a TTL does not guarantee a valid decision. Use DB transactions, versions, atomic conditional updates, idempotency, or an appropriate consistency protocol at the decision point.

## 15. Observability: CHM Does Not Provide Cache Statistics Out of the Box

With raw CHM, you have to instrument every branch yourself:

~~~text
getIfPresent(K):
    value exists AND fresh?    -> cache hit
    key absent?                -> cache miss
    key exists but expired?    -> expiration
    value revision too old?    -> stale rejection
    loader called?             -> source load attempt
    source timeout?            -> load failure
    memory limit crossed?      -> ??? CHM has no eviction policy
~~~

Do not call `map.size()` a hit ratio; key count does not tell you how many requests avoided querying the source.

### 15.1. Essential Metrics

| Group | Recommended Metrics | Question |
| --- | --- | --- |
| Access | L1 requests, hit, miss, hit ratio | How many reads were served from the JVM? |
| Loading | Loader calls, load success/failure, load p95/p99 | Does Caffeine/CHM truly reduce DB QPS? |
| Capacity | Estimated size/weight, JVM heap, GC pause, OOM restarts | Is the cache within memory budget? |
| Expiration | Expired/miss count, time since source read | Are entries expiring per policy? |
| Eviction | Eviction count/reason, admission behavior | Are hot keys getting evicted due to lack of space? |
| Correctness | Served revision, source revision mismatch, stale fill rejected | Are fast hits returning stale data? |
| Distribution | L1 per-pod hit/miss, invalidation lag, Redis L2 QPS | Is one pod staying stale longer than others? |
| Source | DB QPS, connection pool, CPU, latency p95/p99 | Does the cache truly cut load during peaks? |
| Resilience | Retry attempts, circuit open, bulkhead rejects, stampede | Are source errors being amplified? |

Caffeine has `recordStats()` providing built-in statistics; the application still needs freshness, revision, and database load metrics. Do not put every product ID/user ID/key into metric labels; high cardinality consumes observability memory and risks leaking data.

### 15.2. A Baseline Is Needed Before Optimizing

A local cache can give great p50 latency while failing to improve p99 if concurrent cold misses trigger stampedes. Measure with the **same key distribution**, read/write ratio, TTL, pod count, and source load when comparing custom CHM against Caffeine.

**Operational conclusions must rely on** hit ratio, p95/p99, source QPS, heap/GC, expiration behavior, and stale reads—not just a nanosecond `map.get()` microbenchmark.

## 16. Testing: Correct Concurrency Does Not Mean Correct Expiration

### 16.1. Test A — `computeIfAbsent` Coalesces One Load Within One JVM

The following JUnit 5 example forces 20 threads to start reading an empty key together:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ConcurrentMapLoadingTest {
    @Test
    void oneMappingFunctionForOneConcurrentMiss()
            throws Exception {
        ConcurrentHashMap<String, String> map =
            new ConcurrentHashMap<>();
        AtomicInteger loaderCalls = new AtomicInteger();
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(20);

        try {
            List<Future<String>> futures = new ArrayList<>();
            for (int i = 0; i < 20; i++) {
                futures.add(pool.submit(() -> {
                    start.await();
                    return map.computeIfAbsent("P123", key -> {
                        loaderCalls.incrementAndGet();
                        return "snapshot-v12";
                    });
                }));
            }
            start.countDown();
            for (Future<String> future : futures) {
                assertEquals("snapshot-v12", future.get());
            }
            assertEquals(1, loaderCalls.get());
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

This test proves behavior when the mapping function succeeds, returns a non-null value, and the key is not removed. **It does not prove only one loader runs across pods**: adding another JVM/process increases actual loaders.

### 16.2. Test B — Two Separate Operations Can Load Together

~~~text
Given: map does not contain key K.
1. Thread A calls get(K) -> null, pauses before load.
2. Thread B calls get(K) -> null, pauses before load.
3. Let both run loadFromDatabase(K).
4. Both A and B call put(K, snapshot).
5. Assert sourceLoaderCalls = 2.
~~~

Repeat with `putIfAbsent`: **only one mapping wins**, yet both loaders already executed. Use latches/barriers to force ordering; do not rely on `Thread.sleep` and hope a race appears.

### 16.3. Test C — Caffeine Expiration with a Fake Ticker

No need to wait 30 real seconds to test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeineExpiryTest {
    @Test
    void entryExpiresAfterThirtySecondsOfTickerTime() {
        AtomicLong fakeNanos = new AtomicLong(0);
        Cache<String, String> cache = Caffeine.newBuilder()
            .ticker(fakeNanos::get)
            .expireAfterWrite(30, TimeUnit.SECONDS)
            .build();

        cache.put("P123", "v12");
        assertEquals("v12", cache.getIfPresent("P123"));

        fakeNanos.addAndGet(TimeUnit.SECONDS.toNanos(31));
        assertNull(cache.getIfPresent("P123"));
    }
}
~~~

The goal is to verify **read semantics** after the deadline. Whether the key has been purged from internal structures at that exact instant is a separate maintenance concern; do not assert immediate physical removal unless the provider guarantees it.

### 16.4. Test D — Hand-Rolled Lazy TTL Must Also Check Heap

~~~text
1. Put 100,000 keys with timestamps before TTL expiry.
2. Advance fake time past expiry.
3. Never read the expired keys again.
4. Check map.size() without any cleanup.
5. Entries can still exist and occupy heap.
6. Add a cleanup mechanism or use Caffeine with capacity/expiration.
~~~

**Expected result:** `getFresh` not returning an expired value only proves **logical TTL**. There is no promise that keys leave memory if never accessed again.

### 16.5. Test E — Conditional Remove Must Not Delete a Newer Entry

~~~text
1. Thread A reads expired TimedEntry v10.
2. Hold A before calling remove(K, observedV10).
3. Thread B puts TimedEntry v11.
4. Release A: remove(K, observedV10) must fail.
5. Assert map still contains v11.
~~~

For values with custom `equals`, also test two distinct mappings that compare equal. The `TimedEntry` example uses identity equality specifically to distinguish the observed instance.

### 16.6. Test F — Stale Loader After Invalidation

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant D as Database
    participant W as Writer
    participant L as CHM/Caffeine L1
    A->>D: Read revision 10
    D-->>A: Snapshot v10
    Note over A: Hold before cache put
    W->>D: COMMIT revision 11
    W->>L: Invalidate K
    A->>L: Put snapshot v10
    Note over L: Without epoch/version check, v10 can return
~~~

The test must assert the policy: if **no regression after an observed event** is required, A's publish must be blocked by an epoch/revision guard; if bounded staleness is allowed, check the deadline and stale age metrics. Do not evaluate correctness merely by `loaderCalls=1`.

### 16.7. Test G — Multiple Pods and L1 Invalidation

~~~text
Given: 3 Spring Boot pods, each with Caffeine L1 at revision 10.
When: writer commits revision 11, invalidates Redis L2, and emits event.
Then: each pod must stop serving revision 10 per chosen policy.

Inject faults:
  Pod C offline when Pub/Sub emits event.
  Redis L2 times out.
  Loader A holds v10 and puts after invalidation.
  One pod restarts with cold Caffeine.

Assert:
  Appropriate replay/revalidate/TTL fallback occurs.
  No unbounded fallback to DB.
  Source revisions and response age stay within contract.
~~~

Verifying these scenarios requires integration tests against real providers or an environment accurately modeling their semantics. Mocking `ConcurrentMapCache` is insufficient to test Redis reconnects, outbox delivery, or Caffeine maintenance.

## 17. Choosing CHM, Caffeine, or Redis Based on Real Requirements

### 17.1. Decision Table

| Requirement | `ConcurrentHashMap` | Caffeine L1 | Redis L2 |
| --- | --- | --- | --- |
| Small, immutable lookup table tied to JVM lifecycle | **Suitable** | Usable but adds dependency | Usually unnecessary |
| Concurrent get/put and atomic per-key updates | Yes | Dedicated APIs with cache policies | Atomic commands/scripts within Redis scope |
| TTL after write/access | **Must build manually** | Supported | Server-side TTL/expiration |
| Entry count/weight cap and eviction | **Must build manually** | Supported | Redis-level maxmemory/eviction policies |
| Auto-loading/single-flight per key | `computeIfAbsent` in one map, handle loader carefully | LoadingCache/Cache.get per key in instance | Needs suitable coordination/adapter |
| Cache stats | Manual instrumentation | Built-in cache stats when enabled | Redis stats + app hit/miss tracking |
| Shared across multiple JVMs | **No** | Not automatic | **Yes**, over network |
| Cluster-wide invalidation | **No** | Not automatic | Needs domain events/fanout to L1 |
| DB transactional correctness guarantee | **No** | No | No; DB/source still decides |
| Behavior during brief Redis outage | Valid local entries remain usable | Valid local entries remain usable | Can be unavailable during failover |

**Pragmatic rule:** CHM makes sense for **small maps with explicit code-managed lifecycles** (e.g., an in-process immutable registry/lookup), not as the default for **source-data caches needing TTL, capacity, loading, and invalidation**. For real L1 caches, Caffeine substantially reduces custom code and testing burden.

### 17.2. A Practical Design in DATA_CACHING

~~~text
API Request
    |
    v
Caffeine L1 [maxSize, expireAfterWrite, stats]
    | miss
    v
Redis L2 [key namespace, TTL, memory policy]
    | miss
    v
Source loader [single-flight/coordination, timeout, retry budget]
    |
    v
Database [transaction, revision, source of truth]

DB change -> outbox/event -> Redis invalidation
                          -> L1 broadcast/revision validation
~~~

Each tier has a clear role:

- **Caffeine:** cuts round trips and Redis load; manages local heap.
- **Redis:** shares the hot set across pods; manages shared-tier TTL/memory.
- **Source loader:** reduces duplicate loads; protects DB from cache stampedes.
- **DB/transaction:** safeguards business correctness.
- **Invalidation/revision:** shrinks the stale window and blocks re-publishing old data.

If a system runs a single instance with small data, building a Redis L2 is not mandatory; measure latency and load before adding complexity.

### 17.3. Checklist for Replacing DIY CHM with Caffeine

1. Inventory all `get/put/remove/compute` paths and key mappings in use; avoid silently changing semantics.
2. Define the **source of truth**, TTL/freshness budget, and invalidation events.
3. Choose `expireAfterWrite` vs. `expireAfterAccess` based on business rules, not hit ratio alone.
4. Set `maximumSize` or `maximumWeight` according to measured heap budgets.
5. Use immutable values and enough revision/freshUntil metadata to detect staleness.
6. Verify loader behavior under errors, timeouts, cancellation, and cache stampedes.
7. If Spring Cache manages the provider, define the CacheManager and cache names properly; confirm annotations are actually intercepted.
8. Run concurrency + expiry + capacity + recovery tests; compare L1/DB QPS/p99 metrics before and after.

Never switch from CHM to Caffeine just by swapping constructors and assume **you now have distributed consistency**. That is a separate problem relying on events, revisions, and multi-JVM coordination.

## 18. Hands-On Exercise: Turning a ConcurrentHashMap into a Lifecycle-Managed Cache

### Context

A catalog API runs **8 Spring Boot pods**, each using CHM to cache product details. Keys consist of tenant ID and product ID. Users complain about occasionally seeing stale prices after updates; meanwhile, one pod restarted due to excessive heap growth.

Current code:

~~~java
class ExistingProductCache {
    private final ConcurrentHashMap<String, ProductSnapshot> map =
        new ConcurrentHashMap<>();

    ProductSnapshot find(String tenantId, String productId) {
        String key = tenantId + ":" + productId;
        ProductSnapshot cached = map.get(key);
        if (cached != null) return cached;

        ProductSnapshot loaded =
            repository.loadSnapshot(tenantId, productId);
        map.put(key, loaded);
        return loaded;
    }
}
~~~

Assume 200,000 distinct keys accessed per instance, averaging roughly 3 KiB retained size per entry, with Redis L2 available and DB as the source of truth. **Display** prices may be briefly stale; **checkout** prices must be verified at the source transaction. Solve the following tasks.

### Task 1 — Failure Analysis

Identify at least six flaws:

1. `get` followed by `put` does not coalesce two loaders for the same key.
2. CHM has no TTL: entries can hold snapshots indefinitely.
3. No max size/weight: local heap grows with key cardinality.
4. No invalidation from the database or Redis reaching each JVM.
5. An old loader can `put` after an invalidation.
6. No metrics for hits/misses, load latency, eviction, or source revision.

Preliminary retained footprint: `200,000 × 3 KiB ≈ 586 MiB` just for data entries under the assumption; real usage adds overhead and size variance. That is an **estimate**, requiring heap profiling to confirm.

### Task 2 — Choose Cache Policies

Proposed design:

| Component | Requirement-Driven Choice |
| --- | --- |
| Logical key | Tenant + product + locale/price segment if affecting value; schema versioned |
| Caffeine L1 | Bounded size/weight, short TTL per freshness budget, `recordStats` |
| Redis L2 | Appropriate TTL, key namespace, memory/eviction policy |
| Snapshot | Immutable DTO, source revision, absolute freshness deadline |
| Source loader | Local single-flight, bounded concurrent loads, timeout and retry budget |
| Update path | DB commit + outbox/event + monitored Redis/L1 invalidation |
| Order pricing | Verify at source of truth and transaction; never trust cache alone |

Explain why `expireAfterAccess` is unsuitable as the **sole hard freshness limit** for a very hot product.

### Task 3 — Replace Code and Verify

1. Replace CHM with Caffeine using `maximumSize` and `expireAfterWrite`.
2. Use an immutable `ProductSnapshot`; switch the loader to `Cache.get` or `LoadingCache.get` appropriately.
3. Verify source load count when 100 threads concurrently request one key.
4. Use a fake ticker to confirm entries expire per policy.
5. Inspect heap and p95/p99 under high-cardinality long-tail keys.
6. Have a writer commit a new revision and invalidation event; test an old loader putting after the event.
7. Simulate an offline pod missing fanout, then reconnecting; measure the stale window.

### Task 4 — Evaluate Operational Results

Compare the old CHM and new Caffeine under identical workloads:

~~~text
L1 hit ratio / miss ratio
Source load attempts and duplicate load count
DB QPS, connection usage, error rate
API p50/p95/p99
Heap retained size, GC pause, OOM/restarts
Expired/evicted entries and key cardinality
Stale responses, revision mismatch, invalidation delay
Redis L2 hit/miss/QPS when L1 is cold
~~~

If Caffeine stabilizes heap yet DB QPS jumps too high because TTL was set too short, optimization is not complete. Tune admission, size/weight, TTL, and stampede protection **using measured data**.

### Self-Check Questions

1. Why is `ConcurrentHashMap` thread-safe, yet `get` + `put` can still run two loaders?
2. How do `putIfAbsent` and `computeIfAbsent` differ regarding when the loader is called?
3. What memory visibility relation does CHM have between `put` and a retrieval observing that value?
4. Why does a mutable `List` inside a cached value still race even though the map is thread-safe?
5. Is `get` returning `null` in CHM enough to distinguish “not loaded yet” from “not found”?
6. Why is conditional `remove(key, value)` better than `remove(key)` under concurrent refreshes?
7. If `expiresAt` is only checked on read, why can memory from unread keys keep growing?
8. Do `expireAfterWrite` and `expireAfterAccess` behave differently for a hot key read continuously?
9. Does `refreshAfterWrite` mean every entry refreshes automatically on a cron schedule?
10. Does `@Cacheable` backed by `ConcurrentMapCacheManager` automatically provide a TTL?
11. Does `@Cacheable(sync=true)` turn a local cache into a distributed lock?
12. If Redis L2 is at revision 12, why can Caffeine L1 on pod A still return revision 11?
13. Why do a 15-second L1 TTL and a 120-second L2 TTL fail to prove a 120-second max snapshot age?
14. If an old loader puts after `invalidate`, does CHM automatically reject the stale entry?
15. Which metrics together prove the cache is faster, saves source work, and **remains sufficiently fresh**?

**Completion criteria:** you accurately distinguish **`ConcurrentHashMap` concurrency guarantees** from **the cache policies it lacks**, especially TTL, expiration, eviction, and memory budgeting. You know how to use atomic map operations properly without expecting them to replace transactions, revisions, or cross-JVM synchronization; configure Caffeine and Spring Cache concretely; and measure impact via hit/miss, heap, p99, DB QPS, and stale reads. This forms the foundation for building **fast, capacity-bounded, and freshness-controlled** in-JVM caches in the DATA_CACHING module.
