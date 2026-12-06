# Sharing a Cache Across Threads Within a Single Process

> **Chapter:** Caching in the JVM  
> **Module:** DATA_CACHING  
> **Focus:** Organizing a cache shared safely among multiple threads of **one JVM**, covering cache instance identity, the Java Memory Model, atomic loading, coalescing duplicate loads, immutable data, TTL/eviction, and integration with Caffeine, Spring Cache, and Redis.

## Learning Objectives

After this lesson, you can:

1. Explain why multiple threads inside one JVM can share a single cache instance while separate JVMs, processes, and application instances **do not automatically share memory**.
2. Distinguish a **thread-safe cache container** from **thread-safe cached values**; describe *visibility*, *happens-before*, and *safe publication* requirements in the Java Memory Model.
3. Spot the race in `getIfPresent → load → put` and properly scope atomic loading APIs like `Caffeine Cache.get(key, mappingFunction)`.
4. Design immutable cached values or controlled copies so one request mutating an object cannot corrupt reads for another request.
5. Control blocking loaders, thread pools, async refreshes, cancellation, timeouts, and concurrent load volume when many keys miss.
6. Combine Caffeine, Spring Cache, TTL, eviction, and invalidation without confusing thread safety with source data consistency.
7. Write deterministic concurrency tests and instrument metrics for hits/misses, coalescing, latency, heap, GC, and source loads.

## 1. What Does “Sharing Within One Process” Mean?

A Spring Boot service may run inside **a single JVM** while handling hundreds of concurrent requests. Requests run on HTTP worker threads, executors, schedulers, or async tasks. If they all hold **a reference to the same cache object**, they read and write the same data structure inside that JVM's heap.

```mermaid
flowchart TD
    R1["HTTP thread 1"] --> C["One Caffeine Cache instance"]
    R2["HTTP thread 2"] --> C
    R3["Worker thread 3"] --> C
    R4["Scheduled thread 4"] --> C
    C --> S["Repository / DB / Redis on miss"]
```

Key distinctions:

- **Same JVM, same cache object:** threads see shared entries when accessing through thread-safe APIs.
- **Same JVM, distinct cache objects:** entries are not shared, even if cache names match.
- **Multiple JVMs/containers/pods:** each JVM has its own heap; a Caffeine cache does not auto-sync between them.
- **Redis:** an out-of-process service accessible by multiple JVMs over the network, which still does not turn Caffeine heaps into shared memory.
- **Same database:** threads read the same source, which does not mean they share already-loaded results.

**First design question:** **where, how many times, and by whom** is the cache object created and referenced?

## 2. How Is a Cache Object Shared?

Example of a singleton service holding one Caffeine instance:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class ProductCacheService {
    private final Cache<ProductKey, ProductSnapshot> cache =
        Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats()
            .build();

    public ProductSnapshot findCached(ProductKey key) {
        return cache.getIfPresent(key);
    }

    public void put(ProductKey key, ProductSnapshot value) {
        cache.put(key, value);
    }
}
```

`ProductKey` and `ProductSnapshot` are application-defined types. When Spring manages `ProductCacheService` as a singleton in one application context and multiple threads call **the same bean**, they share the `cache` field.

### Ways Multiple Caches Are Created Accidentally

```java
// Wrong scope: every request builds a brand-new cache.
public ProductSnapshot getProduct(ProductKey key) {
    var cache = Caffeine.newBuilder()
        .maximumSize(1_000)
        .build();

    return cache.get(key, this::loadProduct);
}
```

Here every call constructs a new cache object. Other threads never see loaded entries; after the request finishes, the cache becomes unreferenced and reuse disappears.

Another anti-pattern is placing a cache in a **request-scoped bean** or `ThreadLocal` while expecting all workers to see shared data. `ThreadLocal` gives each thread private state, not a shared cache.

### Static Fields

A `static ConcurrentHashMap` can be shared across instances within the same classloader, with drawbacks:

- Lifecycle is tied to the classloader, complicating tests and hot reloads.
- Harder to configure TTL, eviction, metrics, and dependency injection.
- Can retain unintended long-lived references.
- Still not shared across separate processes or classloaders.

**Recommendation:** prefer a managed cache bean with an explicit lifecycle and dependencies over `static` fields as a default sharing mechanism.

## 3. Thread-Safe Container vs. Cached Data

Caffeine and `ConcurrentHashMap` support concurrent access to the map structure. Yet they do not turn **objects stored inside** into immutable or mutation-safe instances.

Separate two questions:

1. **Is the cache structure safe for concurrent `get`/`put`/`invalidate`?** That is the cache container/API's job.
2. **Is the retrieved value safe when multiple threads read or modify it?** That is the responsibility of application value design and synchronization.

Example:

```java
final class MutableProduct {
    String name;
    java.util.List<String> tags = new java.util.ArrayList<>();
}

Cache<String, MutableProduct> cache = Caffeine.newBuilder().build();

// Two threads obtain a reference to the same object.
MutableProduct product = cache.getIfPresent("t42:p17");
if (product != null) {
    product.tags.add("promotion"); // Not thread-safe!
}
```

Even though `cache.getIfPresent` is thread-safe, one thread appending to `ArrayList` while another iterates it causes data races, inconsistent reads, or runtime exceptions. Caffeine only manages the `key → reference` mapping, not the `tags` field.

**Core principle:** sharing a **cache structure** safely and sharing **cached values** safely are two independent problems.

## 4. Java Memory Model: Visibility and Happens-Before

In Java, threads interact with CPU caches, compiler/JIT optimizations, and execution ordering modeled by the **Java Memory Model (JMM)**. A thread writing a field cannot assume another thread immediately sees the new value without an appropriate synchronization edge.

Key concepts:

- **Visibility:** can one thread see writes performed by another thread?
- **Atomicity:** can a logical operation be interleaved?
- **Ordering:** in what order may operations be observed?
- **Safe publication:** making a fully constructed object visible to other threads via an appropriate guarantee.
- **Happens-before:** a JMM relation constraining how actions in one thread are observed by another.

Concurrent collections and thread-safe cache APIs establish synchronization boundaries for **map operations**. For instance, via `ConcurrentHashMap` semantics, actions performed before putting a value properly relate to another thread retrieving that value per the API contract.

That **does not** cover mutating the object **after** it has already been stored.

### Example: Publishing an Object Before Finishing Construction

```java
MutableProduct p = new MutableProduct();
cache.put("t42:p17", p);
p.name = "Office Desk";   // Mutated after publication.
p.tags.add("office");     // Mutated after publication.
```

Another thread can `get` the object while incomplete. Returned data may lack fields or tags even though the cache structure itself is intact.

Better pattern: finish constructing the snapshot completely, then put an **immutable reference** into the cache.

## 5. Choosing Immutable Snapshots for Sharing

Example of an appropriately immutable value:

```java
import java.math.BigDecimal;
import java.util.List;

public record ProductKey(
    String tenantId,
    String productId,
    String locale,
    String projectionVersion
) {}

public record ProductSnapshot(
    long revision,
    String name,
    BigDecimal price,
    List<String> tags
) {
    public ProductSnapshot {
        tags = List.copyOf(tags);
    }
}
```

In this example:

- `record` makes fields `final` per record semantics.
- `String` and `BigDecimal` are immutable types.
- `List.copyOf(tags)` yields a list that cannot be mutated via the list API, assuming `String` elements are immutable.
- All data is finalized **before `put`** into the cache.
- On updates, construct a **new snapshot** with a new revision instead of mutating an in-use object.

```java
ProductSnapshot current = cache.getIfPresent(key);
if (current != null) {
    // Use current as a read-only snapshot.
    render(current.name(), current.tags());
}
```

**Beware of “shallow immutability”:** a record holding a `List<MutableItem>` still permits mutating individual items. If cached values hold byte arrays, maps, or nested mutable objects, copy/freeze deeper or never expose internal references.

**Never cache Hibernate-managed live JPA entities** carrying lazy collections, mutable state, or persistence context ties. Use DTOs/snapshots detached from transactions and sessions.

## 6. Keys Must Also Be Immutable with Proper Equality

A shared cache breaks if a key mutates after insertion:

```java
final class BadKey {
    String tenant;
    String id;

    @Override
    public int hashCode() {
        return java.util.Objects.hash(tenant, id);
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof BadKey k)) return false;
        return java.util.Objects.equals(tenant, k.tenant)
            && java.util.Objects.equals(id, k.id);
    }
}
```

If code mutates `key.id` after inserting the key, its hash and equality no longer match where it was stored. Lookups can fail or leave phantom/duplicate mappings.

Use immutable keys like `record ProductKey(...)` and ensure:

1. Every parameter affecting the result participates in key identity: tenant, locale, `projectionVersion`, `rulesVersion`, and permission scope when applicable.
2. `equals/hashCode` stay invariant throughout the key's cache lifetime.
3. Unnecessary sensitive information is kept out of keys and logs.
4. One key never serves two different value schemas during rolling deployments.
5. Mutable request objects are never placed into cache keys without canonicalization.

**A wrong key can leak data across tenants**, not merely hurt hit rate. Thread safety cannot fix broken key identity.

## 7. Why Is HashMap Usually Insufficient?

A plain `HashMap` is unsafe when multiple threads concurrently read and write without proper external synchronization.

```java
// Do not use as a concurrently updated shared cache.
Map<ProductKey, ProductSnapshot> shared =
    new java.util.HashMap<>();
```

Two threads interleaving `put`, `get`, and `remove` can observe invalid state or behavior outside API guarantees.

`ConcurrentHashMap` supports concurrent operations:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<ProductKey, ProductSnapshot> shared =
    new ConcurrentHashMap<>();

shared.put(key, snapshot);
ProductSnapshot result = shared.get(key);
```

Yet `ConcurrentHashMap` is a **concurrent map**, not a complete production cache: it lacks TTL, eviction, admission, refresh policies, dedicated cache metrics, and memory caps.

**Caffeine** fits when you need an in-process cache with capacity, expiry, stats, and concurrent access. Even so, business invariants like revisions and source freshness remain the application's responsibility.

## 8. The `get → load → put` Race

A common pattern:

```java
ProductSnapshot value = cache.getIfPresent(key);

if (value == null) {
    value = repository.load(key);
    cache.put(key, value);
}

return value;
```

With two threads A and B:

```mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant C as Shared cache
    participant DB as DB
    A->>C: getIfPresent(K)
    C-->>A: MISS
    B->>C: getIfPresent(K)
    C-->>B: MISS
    A->>DB: load(K)
    B->>DB: load(K)
    DB-->>A: revision 10
    DB-->>B: revision 10
    A->>C: put(K, v10)
    B->>C: put(K, v10)
```

**Both `get` and `put` may be individually thread-safe, yet the “check-then-act” sequence is not atomic.** The result is two redundant DB loads for one cold key. With 200 concurrent requests for the same key, the source can be hit repeatedly for no reason.

If the DB also commits a newer revision in between, two loaders can return different versions and the slower one overwrites the faster one.

Distinguish:

- **Thread safety:** the cache structure stays uncorrupted.
- **Request coalescing:** running only one load for the same key and state while already in progress.
- **Data consistency:** never returning/storing versions violating the source contract.

A mechanism can solve the first without solving the other two.

## 9. Atomic Loading with Caffeine `Cache.get`

Caffeine provides an API to load a missing key's value:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();

ProductSnapshot value = cache.get(
    key,
    k -> repository.loadSnapshot(k)
);
```

`repository` is an application dependency. Semantically, `Cache.get(key, mappingFunction)` performs **atomic lookup-or-load per key**, coordinating concurrent callers for the same key within that cache instance per Caffeine's contract. When multiple threads miss the same K in one JVM without intervening invalidations or unusual updates, a single computation is expected for that contention window.

### Limitations to Understand

1. **Scope is one cache object inside one JVM**. Ten pods with ten Caffeine caches can all call the DB for K.
2. **Does not reduce misses across distinct keys.** If 5,000 distinct keys are cold together, 5,000 loads can still fire.
3. **The loader can block calling threads.** A 300 ms DB query does not become non-blocking just by sitting inside a mapping lambda.
4. **Absent results and exceptions** have distinct cache semantics; design negative caching and retries explicitly.
5. **Invalidation, expiration, or refresh** can reload keys later; never turn “one load per cold wave” into a promise of “loaded once forever”.
6. **Synchronous loading does not guarantee freshness after a DB commit** if the loader reads a stale snapshot.

**Never place irreversible side effects inside a mapping function**, such as sending emails, charging accounts, or mutating business state, assuming “the mapping runs once”. Cache loaders must be safe to re-execute.

## 10. `ConcurrentHashMap.computeIfAbsent` Also Has Limits

This snippet illustrates atomic computation on a concurrent map:

```java
ProductSnapshot snapshot = shared.computeIfAbsent(
    key,
    k -> repository.loadSnapshot(k)
);
```

With `ConcurrentHashMap`, certain concurrent updates can block while the mapping function runs. Mappings should be short, never re-entrantly modify the same map, and avoid long blocking work that makes throughput erratic.

Specifically:

- `computeIfAbsent` computes only when the key is absent; it does not refresh by TTL.
- No automatic heap cap.
- Exceptions from the mapping must be handled per contract.
- `ConcurrentHashMap` forbids null keys/values; returning null creates no negative-cache entry.
- A batch of distinct keys can still load in parallel and overload the source.

**In DATA_CACHING**, using Caffeine is usually preferable to hand-rolling a cache around `ConcurrentHashMap`, semaphores, and cleanup threads unless proven otherwise by specific constraints.

## 11. Per-Key Single-Flight Does Not Replace a Total Load Budget

Suppose a data source safely sustains **400 concurrent loads** system-wide. With 8 JVMs, each allowing 100 concurrent DB loads:

Theoretical total under local config:

\[
8 \times 100 = 800\ \text{loads}
\]

This is **double** the 400 budget; Caffeine's per-key coalescing cannot prevent 800 distinct keys from missing together.

Manage two independent limits:

| Limit | Scope | Goal |
| --- | --- | --- |
| **Per-key single-flight** | One key in one cache instance | Avoid duplicate loads for the same key |
| **Per-JVM in-flight budget** | All keys loading in one JVM | Protect threads, connections, and memory |
| **Per-tenant quota** | Keys/requests of one tenant | Prevent one noisy tenant from starving resources |
| **Global source budget** | All JVMs reading one source | Stay within DB/upstream capacity |
| **Bounded queue** | Tasks awaiting load/refresh | Prevent unbounded accumulation |

With one JVM, a local semaphore/executor may suffice initially. As instance counts scale, adjust per-replica limits and/or add reliable distributed throttling.

A per-key distributed lock in Redis also does not cap total concurrent loads across **different keys**, and a lock lease alone does not make loaded data consistent.

## 12. Protecting Blocking Loaders and Thread Pools

When `cache.get(key, loader)` runs on an HTTP request thread and the loader executes a 300 ms JDBC query:

- That thread is held for the duration of the load.
- Concurrent callers for the same key block waiting for the result.
- If misses spike, the servlet worker pool can exhaust threads.
- DB connection pools or executor queues can bottleneck.
- Callers may time out while underlying load work keeps running without proper cancellation.

**Mitigations:**

1. Configure DB/query/RPC timeouts; outer HTTP timeouts do not replace source timeouts.
2. Enforce a bounded load budget rather than spawning unlimited Futures for cold keys.
3. Size permits based on replica count and safe source thresholds.
4. When permits run out, choose short bounded waits, conditional fallbacks, or fast failures.
5. Separate HTTP request pools from blocking background task pools where architecture demands.
6. Monitor thread pool queues, active threads, DB connection pools, and loader durations.
7. Never hold a **global Java monitor lock** across DB calls.

### Avoid Global `synchronized`

```java
// Anti-pattern: locks every key while loading from source.
public synchronized ProductSnapshot get(ProductKey key) {
    ProductSnapshot v = cache.getIfPresent(key);
    if (v != null) return v;

    v = repository.loadSnapshot(key);
    cache.put(key, v);
    return v;
}
```

Inside one JVM, a request for K1 makes independent requests for K2 wait. One global lock severely spikes p99. Use per-key coordination alongside separate concurrency caps instead.

## 13. Async Loading: Futures Are Shared Data Too

Caffeine provides async APIs storing results as `CompletableFuture`. An async cache lets threads share an in-progress computation instead of starting duplicate work per lookup.

Illustrative example:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class AsyncProducts {
    private final AsyncLoadingCache<ProductKey, ProductSnapshot> cache;

    public AsyncProducts(
            ProductRepository repository,
            Executor boundedLoaderExecutor) {

        cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .executor(boundedLoaderExecutor)
            .buildAsync((key, executor) ->
                CompletableFuture.supplyAsync(
                    () -> repository.loadSnapshot(key),
                    executor
                )
            );
    }

    public CompletableFuture<ProductSnapshot> get(ProductKey key) {
        return cache.get(key);
    }
}
```

This snippet assumes an application-defined `ProductRepository` interface. Verify Caffeine/JDK versions and `boundedLoaderExecutor` capacity before production use.

### Pitfall: Setting Timeouts Directly on a Shared Future

If 20 requests receive **the exact same Future** and one caller calls `orTimeout` directly on it, that **mutates the shared Future's state**, potentially timing out all other callers based on the first caller's deadline.

Good design separates:

- **Shared computation:** lives in the cache with its own loader timeout/budget.
- **Caller view:** a separate dependent Future carrying that caller's deadline.
- **Cancellation:** one caller giving up does not cancel shared work still needed by others.
- **Failure policy:** defines whether failed Futures are evicted or retained and how retries occur.

Conceptual example separating caller views:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

CompletableFuture<ProductSnapshot> shared = asyncCache.get(key);

// Create a dependent stage so caller deadlines do not mutate the shared future.
CompletableFuture<ProductSnapshot> callerView =
    shared.thenApply(Function.identity());

callerView.orTimeout(150, TimeUnit.MILLISECONDS);
```

**Limitations:** this only isolates caller deadline logic. It does not guarantee the underlying DB query is aborted, does not solve oversized queues, and does not replace source timeouts. Cache/executor types are configured by the application.

## 14. Executor Saturation Can Cause Deadlock or Starvation

Suppose a pool has only four workers. Four tasks run simultaneously and each submits a child Future **to the exact same pool**, then calls `join()` waiting on the child Future. No idle workers remain to finish the child tasks.

```text
Worker 1: task A -> join(task A-child)
Worker 2: task B -> join(task B-child)
Worker 3: task C -> join(task C-child)
Worker 4: task D -> join(task D-child)

Tasks A-child..D-child: stuck in queue, zero free threads to run
```

This is a form of **thread pool starvation deadlock**. An async cache does not automatically prevent it.

Solutions:

- Never block/`join` inside a task waiting on work queued onto the same saturated pool.
- Compose non-blocking completion stages when appropriate.
- Isolate blocking I/O pools or use truly async drivers.
- Enforce bounded queues and overload policies.
- Inspect thread dumps, queue depth, and waiting task counts when p99 rises.

**Warning:** making pools huge is no cure-all; thousands of blocking DB tasks can overload the source and pressure the heap.

## 15. Returning Mutable Objects: Bugs Spread Across Requests

Suppose a service caches a `CartSummary` object and each request attaches response-only metadata:

```java
// Anti-pattern.
CartSummary summary = cache.get(key, this::loadSummary);
summary.setRequestId(requestId);
summary.setDiscountForCurrentUser(discount);
return summary;
```

Because `summary` is shared, request A can see `requestId` or `discount` written by request B. This can become a **correctness and privacy bug**.

Safe approach:

```java
CartSnapshot cached = cache.get(key, this::loadSnapshot);

// Map into a per-request response object.
CartResponse response = new CartResponse(
    cached.cartId(),
    cached.items(),
    requestId,
    discountForCurrentUser
);
return response;
```

With an immutable `CartSnapshot` and immutable internal collections, multiple threads read safely in parallel. Per-user/per-request variations belong in a fresh response object, or else inside the cache key with proper scope if genuinely cached.

**Never use a cached object as a “mutable scratchpad”** per request. Request-specific edits must be kept separate from the cached snapshot.

## 16. Thread Safety of Computed Values and Lazy Fields

A cached value may appear immutable while hiding a lazily initialized computed field:

```java
final class CachedDocument {
    private final String text;
    private java.util.List<String> tokens; // lazy, mutable

    CachedDocument(String text) {
        this.text = text;
    }

    java.util.List<String> tokens() {
        if (tokens == null) {
            tokens = tokenize(text);
        }
        return tokens;
    }
}
```

Two threads can run `tokenize` concurrently, observe an unsafely published field, or mutate the returned list. Fix by:

- Precomputing immutable tokens before caching.
- Using proper thread-safe lazy initialization (e.g., `volatile` + synchronization/holder idiom) when necessary.
- Ensuring the list and its elements cannot be mutated after publication.
- Testing concurrent reads on the same cached value and verifying unchanged outputs.

In latency-sensitive caches, precomputing may increase initial load cost slightly while keeping the hit path simple, measurable, and race-free.

## 17. TTL and Eviction Also Happen Concurrently with Get/Put

Cache operations do not execute in a neat single-request order. While one thread reads, another can `put` or `invalidate`, or an entry can expire or be evicted.

A timeline:

```text
t0  Thread A: get(K) -> receives reference to value v1
t1  Thread B: invalidate(K)
t2  Thread A: still processing v1
```

**Invalidate removes the mapping from the cache; it does not revoke the reference Thread A already received.** Thread A can continue using the old snapshot unless read policies also validate revision or deadline.

Similarly:

- TTL expiry does not force threads already holding an object to stop using it immediately.
- Eviction can occur before TTL when `maximumSize`/`maximumWeight` is reached.
- Background maintenance cleanup and when an entry stops looking fresh on lookup are two separate things.
- One thread can reload a key right after invalidation while another still holds an older reference.
- During refresh, readers may observe the retained copy until refresh completes per provider semantics.

**Never treat TTL as a thread synchronization mechanism.** It provides neither transactions, snapshot consistency, nor source revision fences.

## 18. Race Loading Stale Data After Source Commit

A race spanning DB and cache:

1. Thread A misses cache and starts loading revision 10 from DB.
2. Thread B commits transaction revision 11.
3. B invalidates key K so future reads fetch fresh data.
4. A finishes loading revision 10 **after invalidation**.
5. A puts revision 10 into the cache with a fresh TTL.
6. Thread C hits the cache and gets revision 10 even though the source holds revision 11.

```mermaid
sequenceDiagram
    participant A as Thread A (loader)
    participant B as Thread B (writer)
    participant DB as Database
    participant C as Shared Caffeine
    A->>C: get(K) -> MISS
    A->>DB: load revision 10
    B->>DB: COMMIT revision 11
    B->>C: invalidate(K)
    DB-->>A: revision 10 arrives late
    A->>C: put(K, revision 10)
    Note over C: Stale copy is restored with a fresh TTL
```

**Thread-safe Caffeine does not prevent this logic race** when write and loader paths lack business coordination. Replacing operations with `synchronized` still will not make DB commits atomic with the cache.

### Protection Mechanisms

- Data carrying a **monotonically increasing revision** issued by the source.
- A **generation/fencing token** that does not disappear simply because an entry was evicted/invalidated.
- Conditional publication accepting only snapshots meeting the active generation or minimum revision.
- Encoding version in the key, with readers resolving current version from a trusted source.
- For read-your-writes, requests carry a minimum revision and skip cache if the cached entry is older.
- For decisions requiring strong consistency, read/verify at the authoritative source.

Comparing `newRevision >= cachedRevision` alone **is not always enough**: once a key is invalidated and the slot is empty, a stale loader can put revision 10 into the empty slot. You need a persistent **revision floor** or active generation tracked outside the deleted mapping.

## 19. Distinguishing Atomic Cache Operations from Business Transactions

Different operations have different boundaries:

| Operation | Typical Guarantee | Does Not Guarantee |
| --- | --- | --- |
| Caffeine `get(key, loader)` | Coordinates per-key load/mapping within one cache instance | Read-after-write with DB |
| `ConcurrentHashMap.computeIfAbsent` | Atomic per-key mapping per map contract | TTL, eviction, global source limits |
| Caffeine `put(K,V)` | Thread-safe cache structure update | That `V` is newer than current source |
| Caffeine `invalidate(K)` | Removes entry from local cache | Revoking references already returned to threads |
| Java `synchronized`/Lock | Enforces critical section within one JVM | Atomicity with DB/Redis in external processes |
| DB transaction | Atomicity within DB/transaction scope | Joint commit with Caffeine heap |
| Redis atomic command/script | Atomicity within Redis command/script scope | Instant sync of all L1s across JVMs |
| TTL/eviction | Manages entry lifecycle per cache policy | Guaranteeing source won't change after fill |

**A DB update and a Caffeine invalidation are two separate state systems**, even in the same process. If a crash occurs between them, the cache can retain v1. TTL provides a bounded safety net, not a guarantee of read-your-writes or bounded staleness in every failure scenario.

## 20. Multiple Writers, Out-of-Order Events, and Cache Revisions

Suppose a hot key has two updates:

```text
Writer A: DB COMMIT revision 20
Writer B: DB COMMIT revision 21
Event B: arrives at cache first, publishes rev21
Event A: arrives at cache second, publishes rev20
```

If the cache consumer blindly calls `put`, rev20 overwrites rev21. **Event arrival order at the cache does not automatically match DB commit order.**

A revision-aware policy:

- Accept snapshots with newer or equal revisions per defined version rules.
- Reject lower revisions.
- Make compare-and-publish atomic within cache scope.
- Distinguish aggregate revision from schema/value version.
- Handle `DELETE` using tombstones/generations when needed.
- When an entry is missing due to TTL/eviction, do not assume any arbitrary revision is safe to put.

### Caffeine `asMap().compute`

A local technique for an existing mapping:

```java
cache.asMap().compute(key, (k, current) -> {
    if (current == null) {
        // Still must verify generation/revision floor here
        // if an old snapshot could fill an empty slot.
        return candidate;
    }
    return candidate.revision() >= current.revision()
        ? candidate
        : current;
});
```

This is **atomic for the key mapping operation** in the local cache, without making the DB and JVM atomically synchronized. `candidate` must be an immutable snapshot; avoid DB calls or re-entrant operations on the same key inside the mapping function.

If business logic requires “never serve a revision lower than X”, the read path must also enforce `minimumRevision`; an internal write guard alone is not enough.

## 21. Spring Boot: Sharing Cache via Bean Configuration

Illustrative bean configuration:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ProductLocalCacheConfig {
    @Bean
    public Cache<ProductKey, ProductSnapshot> productLocalCache() {
        return Caffeine.newBuilder()
            .maximumSize(25_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build();
    }
}
```

Service injecting that exact bean:

```java
import com.github.benmanes.caffeine.cache.Cache;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {
    private final Cache<ProductKey, ProductSnapshot> localCache;
    private final ProductRepository repository;

    public ProductQueryService(
            Cache<ProductKey, ProductSnapshot> localCache,
            ProductRepository repository) {
        this.localCache = localCache;
        this.repository = repository;
    }

    public ProductSnapshot read(ProductKey key) {
        return localCache.get(key, repository::loadSnapshot);
    }
}
```

**Assumptions:** the cache bean is a default singleton in the application context, `ProductRepository` and domain types are defined, and the load method adheres to business policies. This demonstrates dependency wiring without fencing/revisions, security, or source load budgets.

### Multiple Beans of the Same Type

If an application defines multiple `Cache<ProductKey, ProductSnapshot>` beans with qualifiers or different cache names, each bean owns separate storage. Identify explicitly which bean is injected into read/write flows rather than assuming two methods share an instance just by looking at similar names.

A Spring singleton bean does not mean all **methods** on that bean are thread-safe. Any mutable state on the service outside the cache still requires synchronization or avoidance of shared mutable state.

## 22. `@Cacheable(sync = true)`: Meaning and Limitations

Spring Cache lets you ask the provider to synchronize concurrent loads for the same key:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final CatalogRepository repository;

    public CatalogService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "product-details",
        key = "#tenantId + ':' + #productId + ':' + #locale",
        sync = true
    )
    public ProductSnapshot read(
            String tenantId, String productId, String locale) {
        return repository.load(tenantId, productId, locale);
    }
}
```

**Understand accurately:**

- `sync=true` requests per-key load synchronization using the **actual Cache provider's capabilities**.
- With a local Caffeine cache in Spring, it can leverage the adapter/provider's per-key atomic loading.
- It does not create a distributed lock across JVMs or synchronize across Redis instances.
- It does not reduce loads when **many distinct keys** miss concurrently.
- It does not provide TTL jitter, global DB QPS budgets, revision fencing, or post-commit invalidation.
- Verify serializer, cache name, key format, `CacheManager`, and behavior when methods return null or throw exceptions.

**Self-invocation:** under standard Spring proxy mode, calling `this.read(...)` from another method in the same bean bypasses caching advice. Tests should invoke through the actual Spring proxy bean rather than direct class instantiation.

**Scope:** one Spring application context can host multiple cache managers and named caches. Using identical `cacheNames` in separate contexts does not create a shared cache across JVMs.

## 23. Local Synchronization Cannot Synchronize Multiple Instances

Suppose an app runs on three pods:

```text
Pod A / JVM A: Caffeine L1(A), threads A1...A100
Pod B / JVM B: Caffeine L1(B), threads B1...B100
Pod C / JVM C: Caffeine L1(C), threads C1...C100
                       |
                  Redis L2
                       |
                     DB
```

Inside each JVM:

- One Caffeine bean is shared by threads in that JVM.
- Local single-flight can coalesce misses for the same key within that JVM.
- There is no direct memory visibility into another JVM's heap.

Across JVMs:

- Redis can act as a shared L2.
- Invalidation/version events can notify L1s.
- An offline pod can miss non-durable notifications.
- A source write can leave different pods seeing different revisions.

**Therefore:** “thread-safe cache” does not mean “distributedly consistent cache”. Cross-pod coordination requires mechanisms **outside the shared heap**.

When scaling from one JVM to many JVMs, revisit earlier assumptions of “one load per key”: a cold key can be loaded independently by every L1.

## 24. Caffeine L1 Paired with Redis L2: A Thread's Read Path

A request might flow as:

```text
Thread T on JVM A
  1. Lookup Caffeine L1(A)
       Valid HIT -> return immediately
       MISS      -> continue
  2. Lookup Redis L2
       Valid HIT -> optionally populate L1(A)
       MISS      -> continue
  3. Read DB within global source budget
  4. Publish to Redis L2 and Caffeine L1(A) with version guard
  5. Return valid snapshot
```

**Two kinds of contention to distinguish:**

1. Multiple threads in JVM A miss L1 while L2 hits: they can hit Redis concurrently unless the read coordinator coalesces.
2. Multiple JVMs miss L1 and L2 for a hot key together: they can query the DB concurrently; local single-flight does not coordinate across the cluster.

### Multi-Tier TTLs

```text
t=0  Redis L2 stores rev10, TTL 30s
t=29 JVM A L1 misses, reads rev10 from Redis
     If L1 assigns a fresh 30s TTL, rev10 stays in L1 until t=59
t=30 Redis L2 expires rev10
```

To bound copy age relative to Redis, preserve **remaining TTL/deadline** when populating L1. Still, do not infer that remaining Redis TTL proves the DB has not changed; source updates require revision/invalidation and independent freshness checks.

A fast L1 hit can return an old copy; when that is acceptable is a **data contract**, not a property of thread safety.

## 25. TTL, `refreshAfterWrite`, and Concurrent Readers

Caffeine supports strategies such as:

- `expireAfterWrite(Duration)`: entry expires after elapsed time since write/update.
- `expireAfterAccess(Duration)`: entry expires after idle duration without access.
- `refreshAfterWrite(Duration)` on a loading cache: entry becomes eligible for refresh after an age threshold; an eligible access can trigger a reload.

**Do not confuse `refreshAfterWrite` with a scheduled refresh of the whole cache.** The refresh threshold does not run a background cron over unread entries.

### During Refresh

Depending on API/provider, readers can keep receiving the existing value while a refresh runs. That helps latency for stale-tolerant display data, yet is unsafe for authorization, transactional inventory, or read-your-writes.

Every refresh setup needs:

1. Source timeouts and worker deadlines.
2. Concurrency/executor queue caps.
3. Policies for loader errors, nulls, or not-found results.
4. Revision/generation guards to prevent publishing old data.
5. Policies on whether to retain or drop stale values past deadlines.
6. Monitoring of refresh lag and refresh failures.

Reading an entry repeatedly does not refresh data from the source. `expireAfterAccess` only extends idle timeouts; hot keys can stay alive indefinitely even after DB updates unless invalidation or another age bound applies.

## 26. Eviction, Memory Pressure, and Sharing

A shared in-JVM cache **avoids duplication within the same process** compared to per-request caches. Yet total objects can still grow large, especially across many keys or versions.

Example:

- 30,000 entries.
- Estimated average 2.5 KiB footprint per entry including key, value graph, and overhead.
- One JVM maintains one shared cache.

\[
M_{\text{cache,rough}}\approx30{,}000\times2.5\ \text{KiB}
\approx73.24\ \text{MiB}
\]

Across 12 JVMs with similar working sets, total L1 copies can approach:

\[
12\times73.24\ \text{MiB}\approx878.9\ \text{MiB}
\]

This is an illustrative estimate, not an exact Caffeine or JVM memory measurement. Actual footprint depends on JDK layout, object graphs, key sizes, GC, serializers, entry weights, and shared objects.

### `maximumSize` vs. `maximumWeight`

- `maximumSize`: caps entry count per eviction policy.
- `maximumWeight`: caps total application-defined weight via a `weigher`.
- One entry can dwarf others, so counting entries alone does not guarantee an exact memory cap.
- Weight is an **estimate**, not a live reflection of real heap bytes or post-put mutations of mutable values.

In production, measure heap/JFR, GC pauses, allocation rate, object histograms, and cache evictions. Do not merely glance at `Runtime.freeMemory()` once and guess cache footprint.

## 27. Why Can Sharing Objects Decrease or Increase Cost?

### Benefits of Sharing

- A hot key is loaded once within the JVM's coalescing scope instead of once per request.
- Multiple threads read the same immutable object, avoiding redundant deserialization and copying.
- Heap working set is reused across requests.
- Lowers p50 latency and source QPS.

### Costs and Risks

- High concurrency creates contention on hot keys and cache internals.
- Mutating a shared mutable value spreads corruption across all requests.
- Big objects and high entry counts increase allocation and GC pressure.
- A slow loader blocks many callers waiting on the same Future or critical section.
- Retaining multiple data versions increases memory usage.
- Missing eviction leads to OOM even when every operation is thread-safe.
- If requests hold references after mapping eviction, objects live longer than expected.

**Optimization does not mean retaining as much as possible.** Caffeine admission and eviction focus memory on the working set most likely to be read again.

## 28. Measuring Effectiveness Within One JVM

Suppose an endpoint handles 5,000 requests/s in one JVM (illustrative example), with 90% hitting cache and 10% loading from source.

\[
Q_{\text{load}}\approx5{,}000\times(1-0.90)=500/\text{s}
\]

If each source load averages 100 ms without bursts, average concurrent loads via Little's Law are roughly:

\[
L\approx \lambda W =500/\text{s}\times0.1\text{s}=50
\]

**This is only a steady-state average.** Under traffic spikes, uncacheable keys, slow DB queries, or retries, peak concurrency can be substantially higher.

### Hit Rate Does Not Prove Correctness

A cache with a 99% hit rate serving stale revisions is fast and wrong. Measure:

- Cache hits/misses and load time.
- Actual source QPS (after single-flight).
- Loader retries or overload rejections.
- Evicted/expired entry counts.
- Requests served stale and revision mismatches against an authoritative reference.
- JVM heap/GC and thread pool utilization.
- p50/p95/p99 API latency.

Only when latency, source load, memory, and freshness are all balanced can a shared cache claim operational success.

## 29. Observing a Multithreaded Cache: Scope Metrics Accurately

| Recommended Metric | Meaning | Scope |
| --- | --- | --- |
| `cache_hits_total` | Lookups finding a valid entry per policy | JVM/cache |
| `cache_misses_total` | Lookups finding no valid entry | JVM/cache |
| `cache_load_success_total` | Mapping loads completed successfully | JVM/cache |
| `cache_load_failure_total` | Failed loads | JVM/cache |
| `cache_load_duration_seconds` | Source load/compute duration | JVM/cache |
| `cache_inflight_loads` | Loads currently executing | JVM and cluster-wide |
| `cache_load_waiters_total` | Callers coalesced onto an active load | App instrumentation |
| `cache_evictions_total` | Entries evicted due to capacity policy | JVM/cache |
| `cache_entries_estimated` | Estimated mapping count | JVM/cache |
| `cache_refresh_errors_total` | Errors during proactive or read-triggered refresh | JVM/cache |
| `cache_revision_rejected_total` | Stale publishes blocked | Application |
| `cache_stale_served_total` | Requests actually served stale data per authoritative check | App/source |
| `jvm_heap_used_bytes` | Heap currently in use | JVM |
| `jvm_gc_pause_seconds` | GC latency impact | JVM |
| `loader_executor_queue_depth` | Tasks queued for load or refresh | Executor |
| `db_pool_active / db_query_latency` | Source pressure | DB/client |
| `api_latency_p95/p99` | End-to-end user experience | API |

Some metrics come from Caffeine `recordStats()` and Micrometer if integrated; metrics like waiters, stale-served, and revision rejections require service-level instrumentation. Never assume every provider exposes identical metrics.

**Avoid metric labels with raw cache keys, `productId`, `userId`, or `requestId`.** High cardinality wastes observability memory and risks leaking sensitive info.

## 30. Multithreaded Testing: Proving One Load per Key

Concurrency tests must **coordinate threads to start together**, never relying on random timing.

JUnit 5 example with Caffeine:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class SharedCacheConcurrencyTest {
    @Test
    void concurrentCallersShareOneLoadForSameKey() throws Exception {
        Cache<String, String> cache = Caffeine.newBuilder().build();
        AtomicInteger loadCount = new AtomicInteger();
        int callers = 20;

        ExecutorService pool = Executors.newFixedThreadPool(callers);
        CountDownLatch ready = new CountDownLatch(callers);
        CountDownLatch start = new CountDownLatch(1);

        try {
            List<Future<String>> results = new ArrayList<>();

            for (int i = 0; i < callers; i++) {
                results.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("start timeout");
                    }
                    return cache.get("K", key -> {
                        loadCount.incrementAndGet();
                        return "VALUE";
                    });
                }));
            }

            if (!ready.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("workers not ready");
            }
            start.countDown();

            for (Future<String> result : results) {
                assertEquals("VALUE", result.get(5, TimeUnit.SECONDS));
            }
            assertEquals(1, loadCount.get());
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
```

### Limitations of This Test

- It verifies one concurrent miss wave **for the same key in one cache object** with a succeeding loader.
- It does not prove only one load occurs when keys are invalidated, expired, or fail and retry.
- It does not test multiple JVMs; proving distributed coalescing requires multi-process/pod tests.
- It does not prove DB consistency since the loader returns a constant string.
- Uses latches/barriers instead of `Thread.sleep` for determinism; timeouts exist only to prevent hung CI runs.

### Why Avoid Manual Locks Around `cache.get`?

Adding `synchronized (cache)` around every `get` call can accidentally serialize all keys into a single critical section. Tests should verify both **same-key** and **different-key** concurrency.

## 31. Testing Mutable Objects and Safe Publication

Creating a cached value with a mutable list and letting 50 threads grab the reference and mutate fields can fail in production, yet random-timing tests **do not reliably reproduce the race**.

Safer design tests:

1. Use immutable snapshots and assert collection mutations throw `UnsupportedOperationException` where expected.
2. Verify requests receive new response DTOs without mutating cached values.
3. Use latches to simulate one thread building a snapshot while another reads; publish only once complete.
4. Test nested mutable objects with deep-copy/immutable data contracts.
5. For updates, verify revision increments while earlier readers retain intact older snapshots.

### Testing Snapshot Immutability After Put

```java
List<String> originalTags =
    new java.util.ArrayList<>(List.of("A", "B"));

ProductSnapshot snapshot = new ProductSnapshot(
    7L,
    "Product",
    new java.math.BigDecimal("10.00"),
    originalTags
);

cache.put(key, snapshot);

// Mutate source collection after constructing snapshot.
originalTags.add("C");

// Cached snapshot still holds only [A, B].
assertEquals(List.of("A", "B"), cache.getIfPresent(key).tags());
```

This verifies that `List.copyOf` in the earlier record shields against source list mutations. It does not prove deep immutability if list elements themselves are mutable.

## 32. Testing TTL and Eviction Under Concurrent Access

With Caffeine, use a **fake Ticker** to advance time without sleeping. Test skeleton:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong nanos = new AtomicLong();

Cache<String, String> cache = Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofSeconds(10))
    .ticker(nanos::get)
    .build();

cache.put("K", "V");

// While age < TTL, entry remains valid under expire-after-write.
nanos.set(Duration.ofSeconds(9).toNanos());
assertEquals("V", cache.getIfPresent("K"));

// At TTL boundary, lookup no longer returns V as valid.
nanos.set(Duration.ofSeconds(10).toNanos());
org.junit.jupiter.api.Assertions.assertNull(cache.getIfPresent("K"));
```

**Additional checks to test:**

- Thread A obtained a reference before TTL expiry; it keeps that reference after expiry.
- Thread B invalidates while loader A is running; loader A must not publish stale data against policy.
- Capacity eviction occurs prior to TTL expiry.
- `expireAfterAccess` does not act as a source refresh.
- Failed refreshes must not extend staleness endlessly if freshness limits are strict.

**Do not assume physical cleanup happens instantaneously.** Lookup validity and memory reclamation timing are distinct states.

## 33. Testing Races with DB Commits and Invalidation

To catch the most critical bugs, sequence execution deterministically with latches:

```text
1. Thread A starts loader(K), reads snapshot revision 10.
2. Test pauses A right before publication.
3. Thread B commits revision 11 in fake repository / test DB.
4. B sends invalidation / generation bump.
5. Test releases A to attempt publishing revision 10.
6. Read path must refuse revision 10 per contract.
7. Subsequent requests must observe at least revision 11 or proper fallback.
```

Repeat for:

- Loader A starts before invalidation and completes afterward.
- Two writers publish revisions 12 and 13 out of order.
- Cache entry is evicted between revision check and `put`.
- `DELETE` followed by late `UPDATE` event.
- Negative cache `NOT_FOUND` right before `CREATE`.
- Refresh task holding an old generation after version pointer shifts.
- Redis L2 is fresh while one Caffeine L1 stays stale.
- Timeout occurs on one caller awaiting a shared async Future.

**Goal:** test business invariants, not merely whether `cache.put` itself is thread-safe.

## 34. Performance: Contention and Hot Keys

A hot key receiving 2,000 requests/s gets mostly very fast hits. Yet when the key expires or is invalidated, the entire miss burst waits on the loader; users experience a **latency spike** even though the DB performs just one load.

Example:

- Hot-key DB load takes 300 ms.
- 500 concurrent requests miss.
- Coalescing limits the DB to a single load.
- Still, nearly 500 callers wait ~300 ms unless stale-while-revalidate or proactive refresh is enabled with matching deadlines.

Mitigations:

- Scheduled or access-triggered refresh for hot keys under clear freshness policies.
- Stale-while-revalidate when business rules allow.
- Request deadlines and safe response fallbacks.
- Local L1 + Redis L2 reducing cluster-wide DB misses.
- Monitor `coalesced_waiters` and p99, not just source load counts.
- Cache admission and eviction protecting the hot working set.

**Never serve stale data for financial or authorization decisions solely to reduce latency.** Critical checks must hit an authoritative source or fail closed when unverifiable.

## 35. ThreadLocal and Request Context Are Not Cache Scopes

These constructs have distinct scopes:

| Construct | Scope | Suitable for Shared Cache? |
| --- | --- | --- |
| Local method variable | One invocation | No, if reuse across requests is needed |
| `ThreadLocal` | One thread; can outlive requests in thread pools | Not a shared cache; risks context leaks |
| Request-scoped bean | One request per Spring scope | Not for JVM-wide shared cache |
| Singleton bean | One bean per application context | Can hold a shared Caffeine instance |
| `static` field | Class/classloader in JVM | Shared within classloader, harder lifecycle management |
| Caffeine singleton cache | One object in JVM heap | Suitable for shared L1 |
| Redis | Out-of-JVM service | Suitable for cross-process shared cache |

With thread pools, `ThreadLocal` requires cleanup so subsequent requests do not inherit stale context or leak memory. Never use `ThreadLocal<Map<...>>` as “lock-free synchronization”; it intentionally **does not share** data.

A singleton bean is invoked by many threads concurrently, so mutable fields outside the cache (e.g., `currentTenantId` or `lastRequestId`) must never hold per-request state.

## 36. Runbook When a Shared Cache Causes Incidents

When p99 spikes or DB QPS surges:

1. **Verify cache instance identity:** is there one singleton or a cache rebuilt per request? How many beans/cache names exist?
2. **Inspect hot keys and miss bursts:** is one key stampeding or are many keys expiring/evicting together?
3. **Check thread dumps and pools:** which threads are stuck waiting on loaders? Any global locks or blocked `Future.join` calls?
4. **Inspect the source:** DB connection pools, query latency, timeouts, and retry amplification.
5. **Measure heap/GC:** `maximumSize`, object graphs, allocation rate, old-gen pressure, and memory leaks.
6. **Separate cache bugs from data bugs:** fast hits returning stale data vs. legitimate misses?
7. **Check invalidation:** after DB commits, are events lost or are old loaders putting stale copies back?
8. **Limit load:** apply configured source budgets, queue bounds, backpressure, or load shedding.
9. **Avoid panic-clearing the cache:** calling `invalidateAll()` can trigger an avalanche that overwhelms the DB.
10. **Recover gradually:** warm hot keys carefully, watch source QPS/p99, throttle concurrency if the source is fragile.
11. **Document root cause:** wrong scope, mutable values, missing revisions, synchronized TTLs, or over-capacity.
12. **Add regression tests:** pre/post-invalidation races, shared Future timeouts, or concurrent same-key misses.

Never blindly increase heap or thread counts: that can mask symptoms while lengthening GC pauses or driving even more load into the DB.

## 37. Practice Exercise: In-JVM Product Cache

A Spring Boot service has:

- 16 HTTP worker threads calling a singleton `ProductQueryService`.
- A Caffeine cache for products: `maximumSize = 20,000`, TTL 60 seconds.
- Shared Redis L2 across pods, TTL 120 seconds.
- Authoritative database; source load takes 200 ms.
- Each request requires key `(tenantId, productId, locale, projectionVersion)`.
- At peak, 500 requests hit one hot key immediately after L1 eviction.
- A DB event can bump the revision while L1/L2 are loading.
- The app scales from 1 pod to 8 pods.

### Questions

1. If the cache is created via `new Caffeine...build()` inside every request, what happens to hit rate and memory?
2. Within one pod, does a singleton Caffeine cache let all 16 threads see a put snapshot? What condition applies to cached values?
3. Why are plain `HashMap` and `get → DB load → put` unsuitable under concurrent misses?
4. To what extent can `Cache.get(key, loader)` reduce 500 source calls for the same key during one cold miss wave in a single JVM?
5. When scaling to 8 pods, does a Caffeine cache automatically coalesce cold loads for the same key across all 8 JVMs?
6. If the cache returns an object holding a mutable `ArrayList` and request A modifies it, what can happen to request B?
7. If the DB commits revision 32 and invalidates, yet a rev31 loader finishes late, what mechanism is needed?
8. If Redis TTL has 1 second left while Caffeine L1 grants a fresh 60 seconds to the stale value, what risk arises?
9. With 8 pods each allowing 100 concurrent source loads, what is the theoretical maximum? If the DB budget is 300, what must change?
10. Choose concrete metrics and tests proving the design is both thread-safe and compliant with freshness SLOs.

### Reference Hints

**1. Per-request cache:** virtually zero cross-request reuse, heavy cache-object allocations, and high source load; wrong scope even though each cache object has thread-safe APIs.

**2. Shared singleton:** yes. Threads share the reference to the cache object and use safe APIs. Cached values should be immutable snapshots or tightly synchronized; fully constructed before `put`.

**3. HashMap and check-then-act:** `HashMap` does not support safe concurrent modification; `getIfPresent → load → put` races, letting multiple threads miss, load redundantly, and overwrite each other.

**4. Per-key coalescing:** in simple conditions, concurrent callers missing one key share one computation. Not “one load forever” if the key is invalidated/expired, loaders fail, or source updates race.

**5. Multiple pods:** no. Each JVM has its own heap; you need Redis L2 or distributed coordination plus a global source budget.

**6. Mutable values:** thread A mutates the shared list, exposing A's edits, inconsistent state, or concurrent traversal failures to thread B. Use immutable DTOs, defensive copies, and separate response objects.

**7. Revision race:** revision/generation fencing on publication, outbox/invalidation to propagate source updates, and minimum accepted revision for read-your-writes. Comparing against the current entry alone fails when the slot is empty.

**8. Multi-tier TTLs:** L1 can keep the value alive up to 60 seconds after refill even though L2 only had 1 second left; never infer source staleness limits from one tier's TTL. Propagate remaining TTL/deadlines and enforce invalidation/versions.

**9. Total load:** `8 × 100 = 800` loads, exceeding the 300 DB budget. Lower per-pod caps with headroom or use global coordination/rate limits; never divide blindly to 37.5 while ignoring bursts or other DB workloads.

**10. Measurement/testing:** Caffeine hits/misses/load times, duplicate waiters, source QPS, cache revision rejections, stale-served count, API p95/p99, heap/GC, and executor queues. Test with latches across 16 threads on one key, 5,000 distinct keys, late loaders after invalidation, mutable values, and multiple pods.

## 38. Advanced Design Exercise

Implement a `ProductReadCoordinator` featuring:

1. Singleton Caffeine L1, Redis L2, and repository.
2. Immutable keys with tenant, ID, locale, and `projectionVersion`.
3. Immutable cached values with revision.
4. Lookup outcomes distinguishing `VALID_HIT`, `MISS`, `NEGATIVE_HIT`, `STALE`, and `ERROR`.
5. Per-key single-flight within one JVM plus a global source budget.
6. L2-to-L1 promotion only when TTL/admission permits.
7. Never publishing a snapshot older than the post-commit minimum revision.
8. Protecting objects returned to callers from mutation.
9. Metrics for each L1/L2/source branch.
10. Deterministic tests reproducing pre- and post-invalidation races.

### Design Decisions to Explain

- When Redis times out, why should it not be treated as a normal cache miss sending all requests straight to the DB?
- After a user updates revision 40, how do you ensure subsequent GETs do not receive revision 39 from L1?
- If two requests with different deadlines share one Future, how do you isolate timeouts and cancellation?
- If only a single key is read frequently, should you consider proactive refresh or simply waiting for TTL expiry?
- If a hot key payload is a mutable graph, do you keep the raw reference or convert it into an immutable snapshot?

A complete design must explain **each guarantee's scope**: in-JVM thread safety, per-key coalescing, cluster-wide source limits, and consistency relative to DB commits are distinct goals.

## 39. Checklist for Deploying a Thread-Shared Cache

- [ ] Cache has an explicit lifecycle; one instance is shared by threads in the same JVM.
- [ ] No per-request cache creation and no confusing `ThreadLocal` with a shared cache.
- [ ] Keys are immutable, have stable `equals/hashCode`, and include tenant/version/locale.
- [ ] Values are immutable or strictly synchronized; callers cannot mutate shared objects.
- [ ] Managed/lazy mutable ORM entities are never cached directly as safe snapshots.
- [ ] Caffeine/concurrent APIs replace unprotected concurrent `HashMap` writes.
- [ ] `get → load → put` is not relied on as an atomic step under concurrent misses.
- [ ] Per-key single-flight is enabled per provider capabilities, and actual loader counts are measured.
- [ ] Global/per-JVM/per-tenant source budgets exist for concurrent distinct-key misses.
- [ ] Blocking loaders have timeouts, bounded executors/queues, and overload policies.
- [ ] Async Futures isolate caller-specific deadlines and cancellations from shared Futures.
- [ ] Thread pools never block waiting on child tasks submitted to the same saturated pool.
- [ ] TTL/eviction and refresh semantics are verified and never treated as thread locks.
- [ ] Source updates/invalidations/refreshes/loaders enforce revision or generation fencing where needed.
- [ ] A cache hit within TTL is never assumed to reflect the latest DB commit.
- [ ] Per-JVM Caffeine L1s are distinguished from shared Redis L2.
- [ ] L2-to-L1 promotion honors remaining TTL, schema, and valid revisions.
- [ ] Spring `CacheManager`, `@Cacheable(sync=true)`, proxies, and self-invocation are tested.
- [ ] Memory budgets, `maximumSize`/`maximumWeight`, and GC monitoring are in place.
- [ ] Metrics cover hits/misses, load waits, source QPS, stale-served, heap/GC, and p95/p99.
- [ ] Concurrency tests use latches and fake tickers instead of hoping for random races.
- [ ] Runbooks exist for eviction storms, cache stampedes, Redis outages, and stale publishes.

## Conclusion

**Multiple threads within the same JVM can safely share a single cache instance, but only when both the cache container and cached value usage are designed properly.** Caffeine handles container concurrency and coordinates same-key loads within one process; it does not make mutable objects immutable, does not cap aggregate load across many keys, and does not turn separate JVMs into shared memory.

A solid DATA_CACHING architecture requires **explicitly scoped singleton caches, immutable keys/values, atomic per-key loading, bounded source work, budgeted TTL/eviction, revision/invalidation guards against stale resurrection, and end-to-end operational metrics**. Paired properly with Spring Cache and Redis, in-JVM caching substantially lowers latency and source load while safeguarding correctness, freshness, and capacity.
