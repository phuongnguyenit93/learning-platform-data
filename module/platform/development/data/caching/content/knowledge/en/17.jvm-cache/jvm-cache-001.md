# Using a Map to Illustrate a Simple Cache and Its Limits

> **Module:** DATA_CACHING · **Chapter:** Caching in the JVM
>
> A `Map` in Java is enough to express the basic idea of a cache: using a **cache key** to look up a previously computed or source-read result, avoiding expensive work on subsequent accesses. However, `HashMap`/`ConcurrentHashMap` **does not automatically become a production-ready cache**: it lacks capacity limits, TTL, eviction, invalidation on source changes, monitoring, load control on misses, and synchronization across multiple JVMs. This lesson builds a small cache to observe these issues, then explains why Caffeine, Redis, and Spring Cache are usually more suitable in real systems.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the `cache-aside`/lazy loading mechanism with `Map<K, V>` and distinguish between cache hit, cache miss, and the authoritative source.
2. Write a Java example looking up a `Map` by a stable key, recognizing the difference between `get` returning `null` and a **non-existent result** from the source.
3. Identify the limitations of `HashMap` in multithreaded applications; know that `ConcurrentHashMap` solves structural safety but does not automatically solve all races.
4. Experiment with adding TTL using monotonic time, removing expired entries, and understanding why TTL does not imply memory bounds or guarantee freshness after commit.
5. Explain eviction, LRU, admission, object references, and the risk of memory leaks/GC pauses when a cache is unbounded.
6. Analyze cache stampede, invalidation, DB update events, multi-instance deployments, permissions/tenants, and misconfigured cache keys.
7. Plan the migration from a hand-rolled `Map` to in-JVM Caffeine, shared multi-instance Redis, or Spring Cache, then measure effectiveness via hit/miss, p95/p99, source load, and freshness.

## 2. The Simplest In-JVM Cache Is a Map

Suppose an API provides the name and description of a product. Querying the source takes about 15 ms, yet many reads repeatedly request the same product with unchanged parameters. With a `Map`, the application can retain the read result:

~~~mermaid
flowchart TD
    A["GET /products/982"] --> B["Build cache key with proper scope"]
    B --> C{"Map has valid value?"}
    C -->|Yes: cache hit| D["Return stored ProductCard"]
    C -->|No: cache miss| E["Repository reads DB/source"]
    E --> F{"Source has data?"}
    F -->|Yes| G["Map.put(key, card)"]
    G --> H["Return ProductCard"]
    F -->|No| I["Return NotFound per contract"]
~~~

This is **cache-aside**: application code decides when to check the cache, load from the source, write to the cache, and delete stale entries. The data source (authoritative DB/API) does not automatically know how many copies are held in the JVM heap.

### 2.1. Three Concepts to Separate

| Concept | Meaning | Example |
| --- | --- | --- |
| **Source of truth** | Where the valid state of an object is decided | `product` table in the primary DB |
| **Cache key** | Semantic identity used to reuse a result | `product-card:v1:tenant:42:id:982:locale:vi` |
| **Cache value** | Copy of the result, optionally with revision/observation time | `ProductCard` DTO with `sourceRevision=7` |

The cache is not where final prices, available inventory, or access permissions are decided if business logic requires the current state. It should only be used under an **acceptable stale data contract**, together with defined TTL/invalidation policies.

### 2.2. Minimal Java 17 Example, Illustrating the Idea Only

~~~java
// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        long sourceRevision,
        String title
) {}
~~~

~~~java
// ProductRepository.java
import java.util.Optional;

public interface ProductRepository {
    // empty only when the authoritative source confirms non-existence.
    Optional<ProductCard> loadCard(long tenantId, long productId);
}
~~~

~~~java
// SimpleMapCardCache.java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class SimpleMapCardCache {
    private final ProductRepository repository;
    private final Map<String, ProductCard> cache = new HashMap<>();

    public SimpleMapCardCache(ProductRepository repository) {
        this.repository = repository;
    }

    public Optional<ProductCard> read(long tenantId, long productId) {
        if (tenantId <= 0 || productId <= 0) {
            throw new IllegalArgumentException("Invalid identifier");
        }

        // Simple example: key is unambiguous when both IDs are positive longs.
        String key = "product-card:v1:tenant:" + tenantId
                + ":id:" + productId;
        ProductCard hit = cache.get(key);
        if (hit != null) {
            return Optional.of(hit);
        }

        Optional<ProductCard> loaded =
                repository.loadCard(tenantId, productId);
        loaded.ifPresent(card -> cache.put(key, card));
        return loaded;
    }

    public void invalidate(long tenantId, long productId) {
        cache.remove("product-card:v1:tenant:" + tenantId
                + ":id:" + productId);
    }
}
~~~

Because this is a plain `HashMap`, the example **is only suitable for single-threaded access or with external synchronization**. Do not copy this code directly into a Spring Boot service serving concurrent HTTP requests. The snippet also does not cache NotFound, has no TTL, no eviction, no version guard, and does not support synchronization with other JVMs.

Important academic point: `Map` only has a contract to store and retrieve **in memory**; it has no concept of “valid for how long” or “delete when the DB commits”.

## 3. What Does a Cache Hit Actually Save?

Suppose 10,000 requests look up the same group of products, of which 8,000 read a valid value from the cache:

~~~text
requests                  = 10,000
cache hits                =  8,000
cache misses              =  2,000
hit ratio                 =  8,000 / 10,000 = 80%
assumed source reads      =  2,000 if each miss loads from source once
~~~

This is a **simple estimate**. A miss might not trigger a source read if the cache gets populated while the request is waiting, or it might trigger multiple reads under concurrent requests, retries, and failed loads. Therefore, a high hit ratio alone is not enough to conclude that exactly 8,000 SQL queries were saved.

| Read Path | Work Required | Primary Load Source |
| --- | --- | --- |
| `HashMap` hit | Compute hash, match key, return object reference | CPU/heap in JVM |
| `HashMap` miss | Query repository/DB then `put` | Source I/O, deserialization, GC |
| `ConcurrentHashMap` hit | Thread-safe lookup | CPU, memory, contention depending on workload |
| Caffeine hit | Lookup cache with TTL/size/admission policies | CPU/heap and cache management overhead |
| Redis hit | Send command over network, deserialize value | Redis + network + application CPU |

When the cache resides in the JVM, values do not have to travel over TCP on every hit, so it can be very fast. The trade-off is that **heap is multiplied by the number of instances**, data is not automatically shared, and long-lived references can increase GC pressure.

## 4. The Cache Key Must Accurately Represent the Data

Cache key mistakes can be more dangerous than cache misses. For example, the `product` table has `productId=982` in two different tenants. If you only use:

~~~text
product:982
~~~

then a request from tenant 42 could return tenant 84's object if the key is shared; that is a **data leak**, not merely a wrong hit rate.

A more appropriate key:

~~~text
product-card:v1:tenant:42:id:982:locale:vi:currency:VND
~~~

Include only dimensions that actually affect the value in the key: tenant, permissions/visibility, locale, currency, projection, filters, structure version, etc. If the value varies by permission, encoding only the tenant is not necessarily enough; permissions must be checked **on every request** and an appropriate caching mechanism chosen.

### 4.1. Keys Should Be Stable and Normalized

- The same semantic query should yield the same key; do not attach a request ID or “current” timestamp unnecessarily.
- Normalize case, whitespace, filter ordering, or locale **according to the business contract**; two different locales are not necessarily equivalent.
- Do not take unverified data from a URL/token to self-determine an authorized tenant.
- For keys made from Java objects, `equals` and `hashCode` must be consistent; prefer **immutable** record/DTO keys.
- If a mutable key is modified after `put`, the entry may become unfindable or corrupt map behavior. Never mutate a key after inserting it into a `HashMap`/`ConcurrentHashMap`.

~~~java
// A record-based cache key provides stable equals/hashCode.
public record ProductCardKey(
        long tenantId, long productId, String locale) {}
~~~

If a key contains sensitive data, do not emit the raw key into logs/metrics. When Redis is needed, add a prefix/schema version and stable encoding across instances; a JVM key is not automatically a compatible Redis key if serializers differ.

## 5. Why Is HashMap Unsafe for a Multithreaded Cache?

A Java web service serves many concurrent requests. With a shared `HashMap`, one thread may call `put` while another calls `get`/`remove`; `HashMap` **does not guarantee thread safety** under concurrent modifying access without synchronization. The map structure, visibility of changes across threads, and read results may behave unexpectedly.

~~~mermaid
sequenceDiagram
    participant A as HTTP request A
    participant B as HTTP request B
    participant M as Cache Map
    participant D as Database
    A->>M: get(K)
    M-->>A: miss
    B->>M: get(K)
    M-->>B: miss
    A->>D: SELECT K
    B->>D: SELECT K
    D-->>A: Value rev 7
    D-->>B: Value rev 7
    A->>M: put(K, rev 7)
    B->>M: put(K, rev 7)
    Note over A,B: Duplicate loads; HashMap is also unsafe under concurrent modification
~~~

There are **two separate problems**: (1) `HashMap` is not thread-safe under concurrent modification; (2) two requests both see a miss and redundantly load from the source. Even when replaced with `ConcurrentHashMap`, the `get → DB → put` sequence can still suffer from a **cache stampede**. A thread-safe map does not make a multi-step workflow atomic.

### 5.1. ConcurrentHashMap Is an Improvement, Not the Finish Line

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<ProductCardKey, ProductCard> cache =
        new ConcurrentHashMap<>();

ProductCard value = cache.get(key);
if (value == null) {
    value = repository.loadCard(
            key.tenantId(), key.productId()).orElse(null);
    if (value != null) cache.putIfAbsent(key, value);
}
~~~

`ConcurrentHashMap` makes operations like `get` and `putIfAbsent` safe against races per the map's contract. However, A and B can still **both call the repository** before one calls `putIfAbsent`. `putIfAbsent` only avoids overwriting an entry when it already exists; it **does not coalesce source loads**.

If you need to return the exact value stored in the map, you must also inspect the `putIfAbsent` return value: A's source data might differ from what B inserted if a writer committed in between. Answer consistency must be based on the business contract, not merely the map API.

### 5.2. computeIfAbsent Reduces Duplicate Loads per Key Within One JVM

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

private final ConcurrentMap<ProductCardKey, ProductCard> cache =
        new ConcurrentHashMap<>();

public ProductCard getOrLoad(ProductCardKey key) {
    return cache.computeIfAbsent(key, ignored ->
            repository.loadCard(key.tenantId(), key.productId())
                    .orElse(null));
}
~~~

With `ConcurrentHashMap`, the mapping function is coordinated atomically for the same key, so concurrent requests can share the loaded value. **Do not apply the same conclusion to `HashMap.computeIfAbsent` when multiple threads modify the map**.

Important limitations:

- The mapping function should be **short** and not recursively update the very map being computed. Slow I/O inside the mapping function can hold a bin lock, affecting competing/colliding keys; source timeouts are required.
- If the loader returns `null`, the map **does not store** an entry, and the next call queries the source again. There is no negative caching.
- If the loader throws an exception, no successful value is cached. The next call may load again immediately, creating a retry storm if the source is failing.
- There is no TTL, eviction, revision check, concurrency protection across **multiple different keys**, or coordination across JVMs.
- A loader can finish after a source change and resurrect an old value if the invalidation protocol is not designed alongside the read path.

### 5.3. Why Is Global synchronized Not a Good Enough Solution?

~~~java
// All keys are forced to wait on a single shared lock when loading from source.
public synchronized ProductCard loadWithGlobalLock(ProductCardKey key) {
    ProductCard value = map.get(key);
    if (value != null) return value;
    ProductCard loaded = source.loadCard(key);
    map.put(key, loaded);
    return loaded;
}
~~~

This is an **illustration**, assuming `map` and `source` are declared fields. A single shared lock can cause key A waiting on the DB to block independent key B. It still does not synchronize with other pods and does not manage TTL or capacity. For real applications, Caffeine, per-key single-flight, and source load limits are generally preferred.

## 6. A Map Without TTL: How Long Will a Value Live?

`HashMap` does not automatically expire entries. A `put` retains references to the key and value until `remove`, `clear`, value replacement, or the map itself becomes unreachable. If the DB is modified, the cached copy **remains the stored snapshot**:

~~~text
t=00:00  DB title = "Version A"; Map.put(K, "Version A")
t=00:01  DB title = "Version B"; COMMIT
t=00:02  Map.get(K) -> "Version A"
t=30:00  Map.get(K) -> still "Version A" if not invalidated
~~~

Without TTL/invalidation, staleness can persist indefinitely. TTL is the first step of cache lifecycle management, but **TTL does not mean the cached copy matches the DB at the time of the request**.

| Policy | How Expiry Is Calculated | Trade-offs |
| --- | --- | --- |
| **Expire-after-write** | From entry creation/update | Hot keys may expire suddenly, causing miss bursts |
| **Expire-after-access** | From access per provider rules | Hot keys keep getting extended; stale data can live long |
| **Refresh-after-write** | Reaches refresh threshold on access/loading thread | May serve stale copy while refreshing; refresh failures need policy |
| **TTL + invalidation** | Fallback expiry plus deletion after update | Events can be delayed or lost; old readers may write back |
| **Hard age** | Caps snapshot age even across multiple tiers | Requires accurate source observation timestamp, not reset when copying L2 to L1 |

For the DATA_CACHING module, stale tolerance must be decided by **business requirements**. Catalog cards might be stale for a window; checkout steps, balances, authoritative inventory, or revoked permissions must be verified under a stronger contract at the source.

## 7. Building a Small TTL Cache with ConcurrentHashMap

The following snippet is solely for **learning mechanics**, illustrating expire-after-write with a monotonic clock and per-key coordination via `compute`. It **does not yet have** size-based eviction, proactive cleanup, or multi-JVM support.

~~~java
// LearningTtlCache.java - Java 17
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Function;
import java.util.function.LongSupplier;

public final class LearningTtlCache<K, V> {
    private record Entry<V>(V value, long loadedAtNanos) {}

    private final ConcurrentMap<K, Entry<V>> entries =
            new ConcurrentHashMap<>();
    private final long ttlNanos;
    private final LongSupplier ticker;

    public LearningTtlCache(Duration ttl, LongSupplier ticker) {
        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        this.ttlNanos = ttl.toNanos();
        this.ticker = ticker; // Production: System::nanoTime.
    }

    public V getOrLoad(K key, Function<K, V> loader) {
        Entry<V> result = entries.compute(key, (k, old) -> {
            long now = ticker.getAsLong();
            if (old != null) {
                long age = now - old.loadedAtNanos();
                if (age >= 0 && age < ttlNanos) return old;
            }
            V fresh = loader.apply(k);
            if (fresh == null) return null; // Do not cache NotFound.
            return new Entry<>(fresh, ticker.getAsLong());
        });
        return result == null ? null : result.value();
    }

    public void invalidate(K key) {
        entries.remove(key);
    }

    public int sizeIncludingExpired() {
        return entries.size();
    }
}
~~~

Usage:

~~~java
LearningTtlCache<ProductCardKey, ProductCard> cache =
        new LearningTtlCache<>(
                Duration.ofSeconds(20), System::nanoTime);

ProductCard value = cache.getOrLoad(
        new ProductCardKey(42, 982, "vi"),
        key -> repository.loadCard(
                key.tenantId(), key.productId()).orElse(null));
~~~

### 7.1. Explaining the Lifecycle

- `compute` is atomic per key per the `ConcurrentHashMap` contract. If multiple requests for the same key arrive close together, the loader can be coalesced when a value is stored successfully, though a heavy loader can still stall operations in the same bin.
- `ticker` measures **elapsed time inside the JVM**. `System.nanoTime()` is suitable for elapsed time measurement; it is **not** a UTC timestamp and should not be serialized as a shared mark across processes. Tests can inject a fake ticker that advances on demand.
- `loadedAtNanos` is captured after the loader completes so TTL is not counted while the DB query is still running.
- With a 20-second TTL, a request after 20 seconds can reload. If the loader reads from a lagging replica, the fresh TTL **does not prove** the newly loaded snapshot is current.
- If `loader` returns null, the entry is removed/not stored. Without a negative sentinel, repeated queries for a non-existent ID still hit the source.

### 7.2. Unresolved Limitations

1. `Duration.toNanos()` can overflow for extremely large TTLs; production must bound duration configurations.
2. Loader exceptions will propagate; DB/HTTP client timeouts, retry budgets, and error classification are needed—do not turn source errors into NotFound.
3. `compute` keeps loading work inside the map operation; unsuitable for slow I/O or very large key counts lacking concurrency limits.
4. The cache **does not proactively clean up expired entries without a read**. One million rarely used keys can still occupy heap even though logically expired.
5. `invalidate` only deletes a local key. It does not participate in DB transactions or synchronize across pods.
6. A writer can commit between when the loader reads the DB and when the value is published; there is no revision fence or transaction between DB and Map.
7. If values are mutable, callers receiving the same reference can mutate the cached object and corrupt data; immutable DTOs should be preferred.

### 7.3. TTL Expiration Does Not Mean RAM Has Been Returned

~~~text
Logical expiry:    Entry is not used to serve responses.
Physical removal:  Key/value is no longer reachable through the map.
GC reclaim:        The JVM may subsequently reclaim the memory.
~~~

`sizeIncludingExpired()` counts even entries whose TTL has expired if nobody has accessed them. **You cannot conclude that a 20-second TTL guarantees the object is GC'd after 20 seconds**: memory depends on the reference graph, cleanup cycles, and GC. This is a practical reason to use a cache library with reliable eviction and maintenance rather than writing a custom map.

## 8. Why Does a Map Lack Eviction and Admission Policies?

If there are 2 million unique keys per day and the application puts every result into a `HashMap`, the entry count will grow without bound unless `remove` is called. The JVM may experience:

- Nearly full heap, long GC pauses, degraded throughput and p99.
- `OutOfMemoryError` if further allocation is impossible.
- CPU wasted on allocation/serialization and memory pressure.
- Cache pollution by “read-once” keys, wasting RAM.
- With multiple pods, **each pod keeps a copy**, so cluster-wide memory can scale with instance count.

Entry/byte bounds and an **eviction policy** decide which keys stay when space runs out. Common policies include:

| Policy | Entry Selection Rule | Strengths / Limitations |
| --- | --- | --- |
| **FIFO** | Evicts the earliest inserted entry | Simple, ignores access hotness |
| **LRU** | Evicts the least recently accessed entry | Good with locality; large sequential scans can cause pollution |
| **LFU** | Favors frequently accessed entries | Useful for hot keys; requires counting/aging mechanism |
| **Size/weight bound** | Caps key count or estimated entry weight | Prevents unbounded growth; does not guarantee freshness |
| **Admission policy** | Decides whether a newly missed value is worth admitting into the cache | Reduces pollution from one-hit keys |
| **TTL/expiry** | Removes entries no longer valid by time | Does not pick optimal victims under memory pressure |

A large 5 MB value and a small 200-byte value both count as **one entry** under `maximumSize`. For workloads with widely varying payload sizes, consider a weight-based bound, remembering that weight is a configured **estimate** and does not necessarily reflect exact heap bytes.

## 9. Illustrating LRU with LinkedHashMap and Its Limitations

The JDK provides `LinkedHashMap` supporting access order via the `accessOrder=true` parameter, allowing an illustration of **LRU** and an entry count cap:

~~~java
// LearningLruCache.java - JDK illustration, not Caffeine.
import java.util.LinkedHashMap;
import java.util.Map;

public final class LearningLruCache<K, V> {
    private final Map<K, V> entries;

    public LearningLruCache(int maximumEntries) {
        if (maximumEntries <= 0) {
            throw new IllegalArgumentException("maximumEntries must be > 0");
        }
        this.entries = new LinkedHashMap<K, V>(16, 0.75f, true) {
            @Override
            protected boolean removeEldestEntry(Map.Entry<K, V> eldest) {
                return size() > maximumEntries;
            }
        };
    }

    public synchronized V get(K key) {
        return entries.get(key);
    }

    public synchronized void put(K key, V value) {
        entries.put(key, value);
    }

    public synchronized void invalidate(K key) {
        entries.remove(key);
    }

    public synchronized int size() {
        return entries.size();
    }
}
~~~

With `accessOrder=true`, `get` also mutates internal access order inside the map. Because `LinkedHashMap` is not thread-safe and access-order `get` can modify structure, the example uses `synchronized` on **both get and put**. `removeEldestEntry` is invoked during entry insertion lifecycle; it bounds entry count after insert and **does not handle TTL cleanup or byte-exact memory reduction**.

### Testing LRU Order

~~~java
LearningLruCache<Integer, String> lru = new LearningLruCache<>(2);
lru.put(1, "A");
lru.put(2, "B");
lru.get(1);        // 1 becomes the more recently accessed key.
lru.put(3, "C");   // Exceeds two entries -> evicts 2.

assert lru.get(2) == null;
assert "A".equals(lru.get(1));
assert "C".equals(lru.get(3));
~~~

This is a good exercise for **access-based eviction**, but should not be treated as a production cache: every hit holds a shared lock, and there is no TTL, negative value handling, asynchronous maintenance, admission, statistics, or memory weighting. Placing `repository.load(...)` inside `synchronized` means one slow DB query blocks all keys; placing it outside allows concurrent misses to duplicate loads.

### LRU Does Not Solve Freshness

A key can be accessed continuously and thus never evicted by LRU even after source data changes. Eviction answers **“what to keep in RAM when space is scarce?”**, while TTL/invalidation answers **“is this value still permitted to be served?”**. A system needs both mechanisms, typically adding admission and total loader limits.

## 10. Do Not Arbitrarily Store Nulls, Exceptions, and Mutable Objects

### 10.1. Three Different Meanings of null

~~~text
map.get(K) == null
  -> No entry in cache yet?
  -> A null entry stored in HashMap?
  -> Did the source confirm NotFound yet?
~~~

`HashMap` allows null keys/values in some operations, whereas `ConcurrentHashMap` **does not accept null keys/values**. In both, `get` returning null **is insufficient** to infer that the DB has no record. With `HashMap`, you can use `containsKey` to tell whether a key is mapped to null; however, caching negative results as `null` often confuses semantics.

A better approach is a typed result:

~~~java
// LookupResult.java
public sealed interface LookupResult<T>
        permits LookupResult.Found, LookupResult.Missing {
    record Found<T>(T value) implements LookupResult<T> {}
    record Missing<T>() implements LookupResult<T> {}
}
~~~

`Missing` should only be created when **the authoritative source confirms genuine non-existence**. It differs from timeouts, SQL exceptions, 403s, or a read replica that has not yet seen a commit. If caching `Missing`, typically use a **short negative TTL**, limit cardinality, and invalidate after CREATE.

### 10.2. Do Not Cache Source Errors as Valid Results

Incorrect example:

~~~java
try {
    return repository.loadCard(id);
} catch (Exception error) {
    return null; // Caching null/Missing turns a DB 500 into a 404.
}
~~~

When the DB times out, the service must surface an error or fallback per contract, not assert that the resource does not exist. If the next request arrives 100 ms later after the DB recovers, a negative entry recorded from a timeout error could keep the API returning wrong results until the TTL expires.

### 10.3. A Map Holds References, Not Automatic Immutable Copies

~~~java
Map<String, java.util.List<String>> cache = new HashMap<>();
cache.put("roles:42", new java.util.ArrayList<>(java.util.List.of("VIEW")));
java.util.List<String> roles = cache.get("roles:42");
roles.add("ADMIN");  // Directly mutated the list sitting inside the cache.
~~~

This illustrates how sharing a **mutable object** lets one caller affect another caller. Prefer immutable DTOs (`record` with truly immutable fields), defensive copies when needed, and **never cache objects holding references to a request/session, HTTP response stream, ORM entity with lazy proxies, or closeable resources**.

A `record` does not automatically make a `List` field deeply immutable: a record holding a mutable list still lets that list be mutated unless copied with `List.copyOf`. Both memory retention and serializers must also be considered when moving values between Caffeine and Redis.

## 11. A Map Does Not Auto-Invalidate When Source Data Changes

Suppose a `ProductCard` is cached in the JVM. An administrator edits the title in the database:

~~~mermaid
sequenceDiagram
    participant U as Admin
    participant S as Write service
    participant D as DB primary
    participant C as Local Map
    participant R as Reader
    U->>S: Update title
    S->>D: UPDATE + COMMIT revision 8
    D-->>S: OK
    R->>C: get(product 982)
    C-->>R: Value revision 7
    Note over R,D: DB is updated but Map still holds the old version
~~~

Calling `Map.remove(key)` after DB commit can reduce staleness, but only if the service knows **every dependent key** and the event reaches the right instance. There is no default atomic transaction spanning the DB and heap cache.

### 11.1. Evict After Commit, Not After an Uncommitted UPDATE Call

If you evict before DB commit, a reader can miss and reload the old revision into the Map right before the writer commits. If you cache the new value before commit, other readers can see uncommitted state, and then the DB might roll back. Separate the authoritative source and the copy:

~~~text
DB transaction: UPDATE/INSERT -> COMMIT
After commit: invalidate or refresh cache, with error handling
~~~

With Spring, `@Transactional` for the DB **does not enroll Caffeine or Redis in rollback**. `@TransactionalEventListener(AFTER_COMMIT)` helps tie callback timing to a successful commit when configured properly, but in-memory events do not survive crashes. When invalidation intent must be recoverable, consider a transactional outbox, retries, and measuring event age.

### 11.2. A Reader Can Write Back Stale Data After Invalidation

~~~text
t0  Reader A: cache miss -> DB reads revision 7
t1  Writer B: DB COMMIT revision 8
t2  Writer B: Map.remove(key)
t3  Reader A: Map.put(key, revision 7)
t4  Reader C: Map.get(key) -> revision 7 (stale)
~~~

**A successful remove does not prevent a slow reader from putting back an old value.** Under eventual consistency, a short TTL and monitoring may be acceptable within the stale budget. For stricter requirements, use a revision/version fence, epoch-scoped keys, or check source revision within the proper scope. `ConcurrentHashMap` only protects in-map operations, **not DB I/O within a shared transaction**.

### 11.3. Invalidation Across All Cache Key Dimensions

If the same product appears in:

~~~text
product-card:v1:tenant:42:id:982:locale:vi
product-card:v1:tenant:42:id:982:locale:en
product-search:v1:tenant:42:filter:...
catalog-summary:v2:tenant:42
~~~

modifying the product can affect multiple derived caches, not just the ID-keyed cache. Use events containing dependency scope, group epochs/versions, or appropriate TTLs. Avoid calling `clear()` on the entire cache whenever a single record changes if that causes every key to miss simultaneously and overloads the source.

## 12. Concurrent Cache Misses: Stampede Still Happens with Map

A single request does not reveal all concurrency issues. Suppose 500 requests query a hot product right when the TTL expires. If the code is simply:

~~~java
ProductCard value = map.get(key);
if (value == null) {
    value = repository.loadCard(key); // Nearly all 500 requests can reach here.
    map.put(key, value);
}
~~~

it can generate nearly **500 duplicate source queries**. Even if `map` is a `ConcurrentHashMap` and every individual operation is thread-safe, `get → load → put` **is not an atomic operation**.

### 12.1. Ways to Reduce Load Spikes

| Mitigation | Role | Limitations |
| --- | --- | --- |
| `ConcurrentHashMap.computeIfAbsent` | Coordinates loaders for the same key in one map when value is absent | Heavy mapping function can block; no TTL/capacity |
| Caffeine `Cache.get(key, loader)` | Coalesces loads for the same key within **one JVM** via cache API | Not cluster-wide single-flight; needs timeout and error policy |
| Local single-flight via Future | Shares in-flight work for the same key | Must clean up Future, handle cancel/timeout; can increase memory |
| TTL jitter | Staggers expiry across **different keys** | Does not prevent 500 requests for the same key from missing |
| Refresh ahead | Refreshes before expiry per policy | Can serve stale copy; background refresh failures need handling |
| Source bulkhead/semaphore | Limits total loaders/DB connections | Does not deduplicate identical data |
| Redis lease/distributed coordination | Reduces duplicate loaders across pods when needed | Expired lease can yield two leaders; does not guarantee exactly-once |

Before adding a complex distributed lock, measure concurrent misses for the same key in one JVM and the instance count. For a small service, local Caffeine loading API + source limits may suffice. With hundreds of pods losing cache simultaneously, cluster-wide duplicate loads must still be measured.

### 12.2. Source Errors Also Need Coalescing and Retry Limits

If a leader loading from the DB times out, followers must not immediately retry their own individual source requests; that is a **retry storm**. Design appropriate deadlines, backoff, circuit breakers, and retry budgets. A 500 error must not be stored as NotFound; cache errors can fall back to the source **only within load budgets**.

## 13. A Map in One JVM Is Not a Cluster-Wide Shared Cache

Suppose a Spring Boot service runs three pods, each creating:

~~~java
private final Map<ProductCardKey, ProductCard> cache =
        new ConcurrentHashMap<>();
~~~

In reality, there are **three independent maps**, each in its own JVM heap. Pod A calling `cache.put` does not make pod B or C see the entry; pod A calling `cache.remove` does not invalidate B/C either.

~~~text
Pod A (JVM A)  Map[K]=rev 7
Pod B (JVM B)  Map[K]=rev 8
Pod C (JVM C)  Map[K]=miss
                 |
            DB primary rev 8
~~~

| Issue | Impact |
| --- | --- |
| **Unsynchronized data** | A and B can return different versions |
| **Cold cache after deploy** | New pods have no data and must load from source |
| **Memory duplication** | One value is replicated across multiple JVMs |
| **No shared hit rate** | Hit/miss depends on routing and each pod's uptime |
| **Evictions do not propagate** | Removing from A does not remove from B |
| **Replica count changes** | Scaling from 3 to 30 can spike miss QPS to the source |

An L1 cache in the JVM remains very useful when low latency is the goal, but requires **per-pod TTL/eviction** and an invalidation policy when source data changes. If shared cache state is needed to reduce duplicate loads across pods, Redis L2 can be used, but **Redis does not automatically invalidate L1 Maps**.

### 13.1. L1 + L2 Model

~~~mermaid
flowchart TD
    U["HTTP request"] --> L1["In-JVM Caffeine L1"]
    L1 -->|Valid hit| R["Return"]
    L1 -->|Miss / stale| L2["Shared Redis L2"]
    L2 -->|Valid hit| P["Populate L1 per revision and TTL"]
    P --> R
    L2 -->|Miss| D["DB primary or sufficiently fresh source"]
    D --> W["Write Redis L2, Caffeine L1 if valid"]
    W --> R
~~~

Adding a cache tier creates **more state** to manage: independent L1/L2 TTLs, post-commit invalidation, Caffeine hits even when Redis is newer, Redis replica lag, differing key schemas, and stale-write races. Never assume “if L2 is fresh, L1 is fresh”.

### 13.2. Read-Your-Writes Does Not Happen Automatically with a Map

A user updates a product on pod A, and the next GET goes to pod B, which still holds an old revision. If the API requires seeing your own writes immediately after commit, options include:

- Returning the committed DTO in the write response.
- Passing a minimum revision/commit token so the read path refuses older revisions.
- Routing reads to the authoritative source (or waiting for the appropriate version) when needed.
- Using invalidation/revision epochs per contract, with handling for failed events.

Never skip permission checks or consistency levels on a Map hit just because an object was “recently read”. For decisions requiring immediate correctness, verify at the source with appropriate transactions/concurrency conditions.

## 14. Replace Hand-Rolled Maps with Caffeine for Serious JVM Caching

Caffeine is a Java caching library with policies for maximum size/weight, expiry, refresh, loading, and statistics. It is designed to solve many operational problems that a demo `Map` would have to implement and verify manually.

### 14.1. Cache-Aside Using Cache.get(key, loader)

~~~java
// CaffeineProductCardCache.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;

public final class CaffeineProductCardCache {
    private final ProductRepository repository;
    private final Cache<ProductCardKey, ProductCard> cache =
            Caffeine.newBuilder()
                    .maximumSize(20_000)
                    .expireAfterWrite(Duration.ofSeconds(60))
                    .recordStats()
                    .build();

    public CaffeineProductCardCache(ProductRepository repository) {
        this.repository = repository;
    }

    public Optional<ProductCard> read(ProductCardKey key) {
        // Auth must be checked before calling this method.
        ProductCard value = cache.get(key, k ->
                repository.loadCard(
                        k.tenantId(), k.productId()).orElse(null));
        return Optional.ofNullable(value);
    }

    public void invalidateAfterCommit(ProductCardKey key) {
        cache.invalidate(key);
    }

    public com.github.benmanes.caffeine.cache.stats.CacheStats stats() {
        return cache.stats();
    }
}
~~~

Compared to the `HashMap` demo:

- `maximumSize(20_000)` enforces an **entry count** limit, not 20,000 bytes.
- `expireAfterWrite(60 s)` sets a load/write TTL; it does not replace invalidation on DB changes.
- `Cache.get(key, loader)` coordinates loading the same key within **one cache instance**, typically avoiding multiple concurrent requests calling the repository for the same key in the same JVM.
- `recordStats()` helps track hits/misses, loads, and evictions to identify operational impact.
- `invalidate` still affects only that cache instance; it does not automatically sync across Redis or other pods.

**Example limitation:** When the repository returns `Optional.empty()`, the loader returns null, so **NotFound is not stored**. If thousands of requests arrive for the same non-existent ID, each flight finishes without an entry and subsequent requests reload. For negative caching, use a typed sentinel or a separate cache with a short negative TTL and permission checks.

### 14.2. Do Not Assume Caffeine Is a Distributed Cache

Caffeine manages RAM **in-process**. It does not replicate data to other JVMs, nor does it keep copies on the same revision after a DB commit. Scaling to 30 pods produces 30 independent local caches. If using L1 Caffeine + L2 Redis, loaders/invalidation must be designed at both tiers; merely adding a dependency does not make Caffeine create a Redis L2.

### 14.3. Capacity by Entry Count or Weight?

When values are relatively uniform in size, `maximumSize` is usually simple to start with. If values vary drastically, Caffeine offers `maximumWeight` combined with `weigher`:

~~~java
Cache<ProductCardKey, ProductCard> weighted =
        Caffeine.newBuilder()
                .maximumWeight(10_000_000)
                .weigher((ProductCardKey key, ProductCard card) ->
                        Math.max(1, card.title().length()))
                .build();
~~~

Weight here is only the **title character count per the example weigher**, not heap bytes. `maximumWeight(10_000_000)` caps total weight per that function and does not mean the cache consumes exactly 10 MB. A production weight function must match payload characteristics and be cheap; with complex object graphs/metadata, real heap measurement is required.

## 15. Spring Cache: Convenient Abstraction That Does Not Solve All Policies Automatically

Spring Cache enables using `@Cacheable`, `@CachePut`, and `@CacheEvict` with a `CacheManager`. When configured with Caffeine as the provider, a method invoked through a Spring proxy can use local caching without manual `get/put` in the body.

### 15.1. Configuring CaffeineCacheManager

~~~java
// LocalCacheConfiguration.java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class LocalCacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
                "catalogCards");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(60))
                .recordStats());
        return manager;
    }
}
~~~

### 15.2. Cached Read by Tenant/ID

~~~java
// CachedProductCardReader.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedProductCardReader {
    private final ProductRepository repository;

    public CachedProductCardReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogCards",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductCard load(long tenantId, long productId) {
        return repository.loadCard(tenantId, productId)
                .orElse(null);
    }
}
~~~

This is a Spring Boot example with suitable Spring Cache and Caffeine dependencies; security and serialization must still be configured for real systems. `sync=true` asks the provider to synchronize the loader per its supported contract; with Caffeine, it can reduce concurrent misses in the JVM, **not create a distributed lock**. Handling of null, Optional, and `sync` constraints depends on the provider/framework version; inspect and test rather than assuming the provider negative-caches null.

### 15.3. Pitfalls of the Abstraction

1. `@Cacheable` only runs when calls pass through the proxy in default mode; self-invocation within the same bean typically bypasses caching advice.
2. TTL is not a built-in property of `@Cacheable`; it is configured on the `CacheManager`/provider.
3. `@CacheEvict` runs after the method succeeds by default advice order, **not automatically after DB commit** when a method has `@Transactional` and multiple interceptors. Verify actual transaction boundaries.
4. Values from a method whose access depends on the principal must not be cached by `productId` alone and returned directly before checking authorization.
5. `sync=true` does not prevent stampedes across multiple pods, nor does it run invalidation/revision guards across JVMs.
6. Do not confuse Caffeine cache names and key builders with Redis key namespaces/serializers if switching providers.

A clean separation of concerns is to let an **outer service check permissions**, then call an internal caching bean for well-scoped data. Even then, verify whether the data differs by principal. For secured data, authorization decisions must be checked at the boundary of **every request**, including cache hits.

## 16. When to Move from Caffeine to Redis or Combine Both?

| Need | Learning Map | Caffeine L1 | Redis L2 / Distributed |
| --- | --- | --- | --- |
| Understanding get/put/miss concepts | **Very suitable** | Suitable | Unnecessary for demos |
| Multithreaded safety | Manual sync/`ConcurrentHashMap` | Dedicated cache API | Redis server + cluster client |
| TTL/eviction/admission | Must implement manually | Built-in policies, requires config | TTL/maxmemory, Redis eviction policies and capacity |
| In-process hit latency | Very low | Very low, with management overhead | Includes network RTT + serializer |
| Sharing across multiple pods | No | Not automatically shared | Can share values in Redis |
| Surviving JVM restart | No | No | Possible depending on Redis topology/persistence; not durable like a DB |
| Post-DB-commit invalidation | Custom design | Custom design | Custom design, can use outbox/events |
| Observability | Manual metrics | Built-in stats and integration metrics | Redis metrics, client instrumentation |
| Cache stampede control | Manual implementation | In-JVM coalescing per API | No automatic multi-pod single-flight; needs separate coordination when required |
| Transactional data consistency | Not guaranteed | Not guaranteed | Not guaranteed |

**Choose by concrete goal:** Caffeine fits when the working set is small/medium, hits must be fast, and per-instance copies are acceptable. Redis fits when sharing values, offloading source reads across pods, or running distributed topologies; in return, it adds network, serialization, failover, and cache-coherence concerns. Both tiers can be combined, but that complicates state; not every system needs both.

## 17. Measuring the Value and Cost of a JVM Cache

A Map cache can make a demo faster without necessarily making production better. Effectiveness must be measured **across requests, source load, and memory**, alongside tracking correctness errors.

| Group | Metric | What It Answers |
| --- | --- | --- |
| Cache | Hit count, miss count, hit ratio per cache name | How many requests avoided loading from the source? |
| Loader | Load count, success/error, duration p95/p99, concurrent loads | How much work is the source doing? |
| Memory | Entry count, bytes/heap estimate, live heap, allocation rate, GC pause | Is the Map retaining too many references or hurting tail latency? |
| Lifecycle | Expired entries, eviction cause (SIZE/EXPIRED), negative entries | Is the cache churning/polluted or is TTL too short? |
| Source | DB/API QPS, CPU, connection pool, timeouts | Is the cache actually reducing source load? |
| API | p50/p95/p99 latency, errors, throughput | Are users seeing the benefit? |
| Consistency | Stale reads, source revision gap, invalidation lag, read-your-writes violations | Is the cache returning data within contract? |
| Multi-instance | Hit/miss per pod, warmup after deploy, duplicate loader count | Is one hot pod hiding cold caches on other pods? |

### 17.1. Hit Ratio Formula and Its Limits

~~~text
hitRatio = hits / (hits + misses)

sourceReadRatio = sourceReads / totalRequests

loadErrorRatio = loadErrors / totalLoaderAttempts
~~~

Every denominator must be consistent. If requests go through Caffeine L1 and then Redis L2, the L2 cache hit ratio is typically computed over **L2 lookups**, not total requests. Never add the hit ratios of two tiers directly. If concurrent misses are coalesced, many API misses can produce **a single source read**.

### 17.2. Latency Estimation on the Same Workload

Suppose a cache hit takes 0.1 ms, a source load on miss takes 20 ms, and the hit ratio is 80%. Under an idealized average model:

\[
E[L] \approx 0.8\times 0.1 + 0.2\times 20 = 4.08\text{ ms}
\]

This is only an **illustrative estimate**, excluding auth, serialization, connections, retries, GC, queues, DB pools, cache overhead, and p99 distribution. If misses arrive concurrently or mass eviction occurs, some requests suffer very high latency despite a nice average. Benchmark with a representative workload and concurrency.

### 17.3. Estimating Memory from Entry Count Can Be Way Off

`entries.size() × DTO size on paper` typically underestimates RAM because it omits key objects, bucket/node structures, references, object headers, strings, arrays, metadata, and allocator/GC overhead. With Caffeine `maximumWeight`, weight can also be a **logical unit**, not bytes.

Measure memory using JVM metrics, a heap profiler in a suitable environment, `live heap after GC`, and value size distributions. Do not use assumed estimates to set hard production capacities without load testing. When the cache grows near memory limits, inspect GC pauses and OOM risk before increasing TTL.

### 17.4. Never Put Raw Keys in Metric Labels

A million product IDs or tokens as metric labels cause cardinality explosions and can leak data. Use cache name, operation, outcome, size band, eviction type, and source error categories. To investigate a specific hot key, use sampled traces/logs with masking/anonymization and proper access control.

## 18. Testing a Map Cache with Controlled Time and Concurrency

### 18.1. Essential Test Cases

| Test | Setup | Expectation |
| --- | --- | --- |
| First miss | Empty cache, repository returns value | Source loaded once, entry stored |
| Subsequent hit | Call same key before TTL | No source load, value matches scope |
| Different tenants, same ID | Two tenants with product ID 982 | Distinct keys, no cross-tenant data leak |
| Parameters affecting value | Different locale/permission/projection | No semantic reuse of wrong value |
| NotFound | Repository returns `Optional.empty` | Not confused with error; negative cached per policy if enabled |
| DB timeout/500 | Repository throws exception | Not cached as NotFound/Found |
| TTL just before threshold | Fake ticker at TTL minus one tick | Still hits if contract specifies |
| TTL at threshold | Fake ticker reaches TTL | Entry not returned as fresh |
| Expired unread keys | Write many keys, do not access | Proves demo TTL lacks physical cleanup |
| Size eviction | LRU capacity=2, insert 3 keys | Least recently accessed entry evicted |
| Hit updates access order | `LinkedHashMap` `accessOrder=true` | Most recently read entry less likely to be evicted |
| 100 requests for same key | Hold loader with barrier | Load coalesced if API supports; all followers complete |
| 100 different keys | Fake source and concurrency | Does not lock whole cache and stall independent keys |
| Invalidation after COMMIT | Cache rev 7, source commits rev 8 | Stale entry ignored per contract |
| Reader writes after invalidation | Barrier between SELECT and cache put | Does not violate revision/stale budget |
| JVM restart | Create new cache instance | Local cache lost, source has warmup plan |
| 30-pod cold start | Multiple worker instances miss together | Source QPS within budget |
| Mutable value | Caller mutates value after hit | No unintended shared state change |
| Revoked permission | Stale cached value, permission changed | Cache never bypasses authorization |

### 18.2. Testing TTL Without Sleep

With `LearningTtlCache` in Section 7, inject a fake ticker to control time:

~~~java
// JUnit-style test idea, assuming assertEquals is imported.
java.util.concurrent.atomic.AtomicLong ticker =
        new java.util.concurrent.atomic.AtomicLong(1_000_000L);
java.util.concurrent.atomic.AtomicInteger loads =
        new java.util.concurrent.atomic.AtomicInteger();

LearningTtlCache<String, String> cache =
        new LearningTtlCache<>(
                Duration.ofSeconds(10), ticker::get);

java.util.function.Function<String, String> loader = key -> {
    loads.incrementAndGet();
    return "value-" + loads.get();
};

assertEquals("value-1", cache.getOrLoad("K", loader));
assertEquals("value-1", cache.getOrLoad("K", loader));
assertEquals(1, loads.get());

ticker.addAndGet(Duration.ofSeconds(10).toNanos());
assertEquals("value-2", cache.getOrLoad("K", loader));
assertEquals(2, loads.get());
~~~

This test intentionally **does not rely on `Thread.sleep`**, making it fast and low-flake. It verifies expiry logic upon access, **not** that memory is reclaimed after TTL.

### 18.3. Testing Concurrency with Barriers

To reproduce duplicate loads, coordinate multiple requests seeing a miss before the repository returns:

~~~text
Create CountDownLatch start = 1 and CountDownLatch allowLoad = 1.
Have N workers wait on start; when start opens, all call cache.getOrLoad(K).
Fake loader increments AtomicInteger loads and awaits allowLoad.
Once followers are waiting, open allowLoad; await N futures.
Verify:
 - No deadlocks or hung threads.
 - With per-key coalescing and non-null values,
   the number of loaders per flight matches the contract (e.g., 1).
 - With naive get-then-load-then-put, there can be >1 loader.
~~~

**Do not rely on a single random run** to conclude there is no race. For invalidation, add barriers at `DB SELECT → COMMIT → cache.remove → cache.put` to force a stale-write race schedule. For multi-instance assumptions, test across multiple JVMs/pods rather than only testing `ConcurrentHashMap` in one process.

## 19. Practical Scenarios

### Scenario A — A HashMap Works Locally but Fails on the Server

During development, only a single thread hits the product read API; cache hits work fine. When deployed to Spring Boot with concurrent requests, duplicate loads, inconsistent results, and rising memory occur.

**Analysis:** `HashMap` does not guarantee safe concurrent modifying access. Switching to a concurrent structure fixes only **one** issue; `get–load–put`, TTL, eviction, memory bounds, and invalidation remain. Start with Caffeine with explicit size/TTL, then measure cache misses, source QPS, p99, and concurrency errors.

### Scenario B — Map Holds Stale Data After Product Edit

An admin updates the product name in the DB to revision 8. JVM A still holds revision 7 in its `HashMap`, with no expiry or deletion event.

**Analysis:** The Map knows nothing about DB commits. If up to 60 seconds of staleness is acceptable, pick a matching TTL, post-commit invalidation, and monitoring; if stronger guarantees are needed, check revision/epoch or hit the source at decision points. A single `remove` is insufficient to eliminate stale-write races if an old loader is still running.

### Scenario C — HashMap “Remembers” 3 Million One-Off Results

The API generates many distinct query combinations, each requested once yet inserted into the Map. After a few hours, heap usage and GC pauses spike.

**Analysis:** No capacity bound or admission control. High key cardinality makes the cache low-value while retaining objects long-term. Validate inputs/keys, set `maximumSize`/`weight`, TTL/eviction, and consider not caching rare queries. Measure memory/GC, not just hit rate.

### Scenario D — LRU Keeps a Hot Key Alive Forever Even After DB Changes

The team implements `LinkedHashMap(accessOrder=true)` with LRU capacity=100. One key is read every second and is rarely evicted. The DB changes that key, yet the application has no TTL/invalidation.

**Analysis:** **LRU is a space-pressure victim selection mechanism**, not a freshness policy. TTL and revision-based invalidation are needed; being hot does not imply being valid. Conversely, TTL expiry does not replace a size bound either.

### Scenario E — computeIfAbsent Hits a DB Timeout

100 requests arrive for the same empty key. One loader runs `repository.loadCard` inside `ConcurrentHashMap.computeIfAbsent`, and the DB hangs briefly. Many callers wait, then the DB recovers and requests retry simultaneously.

**Analysis:** Coalescing reduces duplicate loads, but a slow leader can hold many waiters, affecting timeouts and bin contention. Cap loader timeouts, follower deadlines, source concurrency, and retry budgets. When asynchronous loading/cancellation is needed, prefer a single-flight library/architecture with explicit lifecycle over a hand-rolled mapping function.

### Scenario F — Caching NotFound as null

The application checks `map.get(key)==null` and concludes 404. A Redis/DB timeout catches an exception and turns it into null, which is then cached as 404, making an existing entity inaccessible.

**Analysis:** Cache miss, authoritative NotFound, and source error must be three distinct states. Use a typed `Found/Missing` result when the source confirms non-existence, with a short negative TTL and invalidation after CREATE. For permissions, never cache a masked 403 as a 404 under a shared key.

### Scenario G — Pod A Clears Cache While Pod B Serves Old Copy

The service has two pods, each with Caffeine/Map L1. A writer on pod A commits to the DB and calls `cache.invalidate(key)` on A. The next GET lands on B and still returns the previous revision.

**Analysis:** Two independent heaps. Local invalidation does not propagate to B; events, a hard TTL bound, revision checks, or an appropriate source read path are needed. Adding Redis L2 for value sharing does not automatically invalidate L1 on B. Test and measure commit-to-visible latency **across all instances**.

### Scenario H — Lowering TTL from 10 Minutes to 1 Second

Seeing excessive staleness, the team drops TTL to 1 second. Cache hits plummet, DB QPS jumps 30x, p99 degrades, and the connection pool saturates when keys expire together.

**Analysis:** Shorter TTLs reduce snapshot age but increase misses and cache stampedes. Check the actual stale contract, invalidation/revision guards, Caffeine coalescing, TTL jitter across keys, and source concurrency. Measure both freshness and performance rather than blindly shrinking TTL until “fresh enough”.

### Scenario I — Two Tenants Share a Mutable ProductCard

The service caches `product:982` and returns a mutable object. A request from tenant B reads the same ID and receives tenant A's info; another method mutates a field of the cached object.

**Analysis:** Properly scoped keys, per-request authorization, and immutable/defensive DTOs are required. A thread-safe map does not prevent wrong key logic or value mutation. With sensitive data, returning the wrong tenant is a security bug, not ordinary staleness.

## 20. Checklist Before Using a Map as a Cache

- [ ] Use a demo `HashMap` only when **there is no concurrent modifying access**, or when properly synchronized; in web services, prefer a cache library.
- [ ] Identified the source of truth, data owner, and which results are allowed to be cached.
- [ ] Keys include tenant, projection, locale, permission/visibility, and all value-affecting parameters, with stable `equals/hashCode`.
- [ ] Input validation is in place and key cardinality cannot grow unboundedly via request IDs/timestamps.
- [ ] Distinguished `cache miss`, `authoritative NotFound`, and `source error`; never turn 403/500 into `Missing`.
- [ ] Never cache mutable/session/request-reference objects or closeable resources in an unsafe shared manner.
- [ ] Expiry/TTL aligns with business needs, recognizing that TTL alone neither frees memory immediately nor guarantees the latest source revision.
- [ ] Size/weight bounds, eviction/admission, and memory/GC monitoring are in place so the Map cannot grow endlessly.
- [ ] For concurrent misses, evaluated `get → load → put` and the need for single-flight and source timeouts/bulkheads.
- [ ] When writers update the source, post-commit invalidation is present and reader/writer stale-write races are accounted for.
- [ ] With multiple JVMs, accounted for multi-pod L1 invalidation and per-pod hit/miss tracking.
- [ ] Never use cached snapshots to decide final prices, inventory, balances, or critical permissions when current source state is required.
- [ ] When using Caffeine, configured `maximumSize/maximumWeight`, `expireAfterWrite`, `recordStats`, and loader/negative-cache policies.
- [ ] When using Spring Cache, verified proxy/self-invocation, provider, TTL, key, `sync`, and advice ordering relative to transactions.
- [ ] If adding Redis L2, defined serializer/key schema, TTL/eviction, failure fallback, version/invalidation, and network metrics.
- [ ] Instrumented hit/miss/load errors, source QPS, API p95/p99, GC pauses, stale violations, and memory metrics.
- [ ] Tested with fake tickers, barrier concurrency, rollback/invalidation, source timeouts, multiple tenants, multiple JVMs, and cold starts.
- [ ] When caching provides no net benefit or causes data errors, a business-safe bypass/rollback path exists.

**Remember:** `Map<K,V>` is a good model for understanding **key → value, hit → miss → load → put**. Yet it only solves *storing a copy in memory*. A real cache must also answer **how long to keep it, how much to keep, when to delete it, who may read it, how multiple threads/pods access it concurrently, how concurrent misses impact the source, and how to measure that data remains accurate**. Caffeine, Redis, and Spring Cache provide useful tools for these problems, but do not replace the application's responsibility for defining consistency and operational contracts.
