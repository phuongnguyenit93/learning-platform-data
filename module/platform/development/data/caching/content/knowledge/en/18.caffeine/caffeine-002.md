# Cache Initialization and get, put, invalidate Operations

> **Module:** DATA_CACHING · **Chapter:** Caffeine
>
> **Caffeine** is an in-memory caching library for the JVM. The three most important operation groups to start with are **get** (look up or load a value), **put** (insert a value into the cache), and **invalidate** (remove one or more entries). Mastering these operations helps build a **cache-aside** path to reduce latency and database/upstream API calls. However, a cache is only a copy: key selection, TTL, capacity, eviction timing, and concurrency handling still determine application correctness and freshness.

## 1. Learning Objectives

After this lesson, you can:

1. Initialize a `Cache<K,V>` using `Caffeine.newBuilder()` and configure `maximumSize`, `expireAfterWrite`, and `recordStats`.
2. Distinguish `getIfPresent(key)`, `get(key, mappingFunction)`, `getAllPresent(keys)`, and when to use `LoadingCache`.
3. Explain the effects of `put(key, value)` and how to handle improperly scoped keys or outdated value versions.
4. Use `invalidate(key)`, `invalidateAll(keys)`, and `invalidateAll()` deliberately; understand the difference between clearing a local cache and modifying the database.
5. Build a simple Java cache-aside flow controlling NotFound, source errors, permissions/tenants, concurrent same-key loading, TTL, and eviction.
6. Integrate Caffeine into Spring Cache at a foundational level and recognize proxy/invalidation limits.
7. Write tests for hit/miss, put/overwrite, invalidate, TTL, concurrency, and the case where a reader writes stale data after a writer commits.
8. Monitor hit rate, load count, evictions, API latency, DB QPS, and stale reads before judging cache effectiveness.

## 2. Where Does Caffeine Sit in the Cache Architecture?

A request reading a `ProductCard` can pass through Caffeine on the serving pod:

~~~mermaid
flowchart TD
    A["GET /products/982"] --> B["Authenticate, check permissions, normalize key"]
    B --> C{"Does Caffeine cache have valid data?"}
    C -->|"Hit"| D["Return ProductCard"]
    C -->|"Miss"| E["Read source DB/API"]
    E --> F{"Found?"}
    F -->|"Yes"| G["put / atomic get loader"]
    G --> D
    F -->|"NotFound"| H["Return NotFound per contract"]
    F -->|"Error"| I["Return controlled error/fallback"]
~~~

Caffeine stores **keys and values in the JVM heap** of **a single application/process**. Pod A having an entry does not mean Pod B has it. On JVM restart, the local cache is typically lost; Caffeine is neither durable storage nor distributed Redis.

| Component | Role |
| --- | --- |
| Source DB/API | Determines current data and business validity |
| Caffeine L1 | Holds hot copies inside one JVM to avoid I/O on cache hits |
| Cache key | Stable identity for a result with the right tenant/locale/projection |
| TTL | Policy-based lifetime bound; does not guarantee no source updates occurred |
| Eviction | Capacity bound prioritizing retention of useful entries |
| Invalidation | Discards a copy once known to no longer be safe to serve |

Caffeine fits well when hit latency must be very low and per-pod memory usage is acceptable. If values need to be shared across pods, Redis L2 can be used; even so, **updating Redis does not automatically clear Caffeine L1**.

## 3. Adding the Library and Creating a Cache

Examples use Java 17 with Caffeine 3.x. In a real project, pick a dependency version compatible with your Java/Spring versions and update policy; these snippets illustrate the API and were not compiled during lesson authoring.

### 3.1. Reference Dependencies

With Maven:

~~~xml
<dependency>
    <groupId>com.github.ben-manes.caffeine</groupId>
    <artifactId>caffeine</artifactId>
    <version>MANAGED_CAFFEINE_VERSION</version>
</dependency>
~~~

Or Gradle:

~~~groovy
implementation("com.github.ben-manes.caffeine:caffeine:" + caffeineVersion)
~~~

`MANAGED_CAFFEINE_VERSION` and `caffeineVersion` are placeholders for your project's compatible version, **not literal strings to copy verbatim**. Under Spring Boot dependency management, you can use the version managed by the compatible BOM.

### 3.2. Creating a Cache with TTL and Entry Count Limit

~~~java
// LocalProductCache.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class LocalProductCache {
    private final Cache<ProductKey, ProductCard> cache =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofMinutes(2))
                    .recordStats()
                    .build();

    public ProductCard getIfPresent(ProductKey key) {
        return cache.getIfPresent(key);
    }

    public void put(ProductKey key, ProductCard card) {
        cache.put(key, card);
    }

    public void invalidate(ProductKey key) {
        cache.invalidate(key);
    }
}
~~~

~~~java
// ProductKey.java
public record ProductKey(long tenantId, long productId, String locale) {}

// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        String locale,
        long dataRevision,
        String displayName
) {}
~~~

Each `public` type in the example must reside in its own appropriately named file when compiled. `ProductKey` is an immutable record providing stable `equals`/`hashCode`; `ProductCard` retains the source revision to support freshness checks.

**Reading the configuration:**

- `maximumSize(10_000)` is an approximate limit on **entry count**, not 10,000 bytes; eviction may happen during maintenance operations.
- `expireAfterWrite(2 minutes)` expires an entry after a duration from write/load and is not extended merely because the key is read frequently.
- `recordStats()` enables cache statistics collection; without it, `stats()` cannot be treated as complete observability.
- `build()` creates a **manual** cache: the application decides how to load from the source. Caffeine has no awareness of repositories or databases unless you pass a loader.

### 3.3. What Scope Does the Cache Live In?

If `LocalProductCache` is re-instantiated on **every HTTP request**, the cache provides virtually zero reuse. In Spring, a singleton bean typically lets multiple requests on a JVM share the same cache instance. Never share a cache across request-scoped mutable state or mis-scoped keys.

## 4. getIfPresent: Lookup Only, Does Not Call the Source

~~~java
ProductKey key = new ProductKey(42, 982, "vi");

ProductCard cached = cache.getIfPresent(key);
if (cached != null) {
    return cached;           // Cache hit.
}

// Cache miss: application handles loading explicitly.
ProductCard fromDb = repository.loadCard(key);
return fromDb;
~~~

`getIfPresent` returns the value if a valid entry is present; otherwise it returns `null`. It **does not call the database**, **does not check Redis**, **does not detect NotFound**, and does not reload the value automatically.

Three situations can all return `null`:

1. The key was never cached.
2. The entry expired or was evicted due to capacity limits.
3. The entry was removed via `invalidate`.

Therefore, `cache.getIfPresent(key) == null` is only a **cache miss**, not enough to conclude the record does not exist at the source. In Caffeine, the cache API does not store `null` as a normal value.

### 4.1. When Should You Use getIfPresent?

When the application wants **explicit control over the loading path**: e.g., checking Caffeine L1, then Redis L2, and finally the database; or returning a controlled stale snapshot if the source fails. The load path must include timeouts, freshness guards, and proper cache write-back logic.

### 4.2. When Should You Avoid Naive getIfPresent + put?

~~~java
ProductCard value = cache.getIfPresent(key);
if (value == null) {
    value = repository.loadCard(key);
    cache.put(key, value);
}
return value;
~~~

This snippet illustrates a common pattern that carries two risks: **multiple threads missing together can hit the source concurrently**, and a slow reader can write back an old version **after a writer already invalidated it**. Caffeine's `Cache` is thread-safe, but the three-step `getIfPresent → source.load → put` sequence **is not an atomic transaction with the database**.

## 5. Cache.get(key, mappingFunction): Load on Miss

Instead of manually writing `getIfPresent → repository → put`, a manual Caffeine cache can use `Cache.get(key, mappingFunction)`:

~~~java
ProductCard card = cache.get(key, missingKey ->
        repository.loadCard(missingKey));
~~~

Per Caffeine's API, when a valid entry exists, the loader **is not called**; on a miss, the mapping function computes the value for that key and populates the cache. For concurrent requests **for the same key within one cache instance**, computation is coordinated per key so duplicate loads do not run arbitrarily while one computation is in progress. This helps reduce **local cache stampedes**, though it is not a distributed lock.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Caffeine Cache
    participant D as Repository
    A->>C: get(K, loader)
    C-->>A: Miss; A loads
    B->>C: get(K, loader)
    Note over B,C: B waits on the same computation for K
    A->>D: load(K)
    D-->>A: Card revision 7
    A->>C: Complete value for K
    C-->>A: Card revision 7
    C-->>B: Card revision 7
~~~

### 5.1. When the Loader Returns null, Throws an Error, or Is Slow

| Loader outcome | What happens in the cache | What the application must do |
| --- | --- | --- |
| Returns valid value | Caffeine can store the value subject to key, TTL, and capacity bounds | Verify identity, revision, and scope before using value |
| Returns `null` | Does not store a null value as an entry | Do not confuse null with error/NotFound; consider negative caching |
| Throws exception | Does not store the exception as a successful value | Classify errors, limit retries, and return proper API responses |
| Slow / hanging | Same-key followers may block on loader; request threads held | Enforce DB/HTTP client timeouts, request deadlines, source bulkhead |
| 100 distinct keys miss | Each key can trigger its own load | Cap total concurrent source loads; single-flight does not replace a semaphore |

**Note:** Caffeine `Cache.get(key, loader)` imposes no automatic I/O deadline. A multi-second DB query inside the loader will still hold threads, connections, and block followers; enforce timeouts where I/O happens.

### 5.2. Cache.get Does Not Automatically Record Absent Results

~~~java
ProductCard card = cache.get(key, k ->
        repository.findCard(k).orElse(null));

if (card == null) {
    // Only return 404 if the repository confirmed NotFound.
    // DB exceptions must propagate / be handled separately.
    throw new ProductNotFoundException(key.productId());
}
~~~

This example assumes `repository.findCard` returns `Optional<ProductCard>` and only returns `Optional.empty()` when the source confirms the object does not exist. On source timeouts or 500s, the repository must throw an exception, **not** return `Optional.empty()`. To cache NotFound, use a sentinel/typed wrapper with its own TTL and properly scoped key; Section 11 covers this.

### 5.3. Difference Between Cache.get and LoadingCache.get

~~~java
// Manual Cache: pass mapping function at each call site.
Cache<ProductKey, ProductCard> manual =
        Caffeine.newBuilder().maximumSize(5000).build();
ProductCard a = manual.get(key, repository::loadCard);

// LoadingCache: loader is declared at build time.
com.github.benmanes.caffeine.cache.LoadingCache<ProductKey, ProductCard>
        loading = Caffeine.newBuilder()
                .maximumSize(5000)
                .build(repository::loadCard);
ProductCard b = loading.get(key);
~~~

These are two different structural styles, not meant to be mixed on the same read path. `LoadingCache` fits when **every key shares a fixed loading rule**. Manual `Cache.get(key, function)` fits when loading logic is controlled by a service and may coordinate with L2/fallbacks. Both require controlling scope, exceptions, nulls, TTL, and transaction races.

## 6. put(key, value): Insert or Replace an Entry

`Cache.put(key, value)` explicitly stores a value under a key and can overwrite an existing entry. It **does not update the DB** and **does not imply the source transaction committed**.

~~~java
ProductKey key = new ProductKey(42, 982, "vi");
ProductCard rev7 = new ProductCard(42, 982, "vi", 7, "Product A");
ProductCard rev8 = new ProductCard(42, 982, "vi", 8, "Product B");

cache.put(key, rev7);
assert cache.getIfPresent(key).dataRevision() == 7;

cache.put(key, rev8); // Replaces entry in local cache.
assert cache.getIfPresent(key).dataRevision() == 8;
~~~

### 6.1. When Should You Explicitly Call put?

- **Cache-aside after DB load:** load from source and store so subsequent reads hit.
- **Selective warmup:** preload a small set of hot keys before user reads, with load limits.
- **Caching a verified value:** after DB commit, cache the DTO per consistency rules; never cache values from uncommitted transactions.
- **L1 populated from L2:** Redis L2 returns a snapshot with valid revision/TTL and L1 is populated with a trustworthy `sourceObservedAt` timestamp.

### 6.2. Unconditional put Can Regress Versions

~~~text
t0  Reader A reads source revision 7 (still processing)
t1  Writer B commits revision 8
t2  Writer B invalidates or puts revision 8
t3  Reader A puts revision 7
t4  Cache get(K) can now return revision 7
~~~

`put` by itself **is not a compare-and-set on source revisions**. If a slow reader writes back an old snapshot, a newer value can be overwritten. You can add revision/epoch metadata with atomic conditional writes per business protocol, or accept bounded staleness via TTL/invalidation if appropriate. Stronger consistency guarantees must be enforced at the source.

### 6.3. Avoid Storing Values Under Mismatched Keys

~~~java
static void verifyCard(ProductKey key, ProductCard value) {
    if (value.tenantId() != key.tenantId()
            || value.productId() != key.productId()
            || !value.locale().equals(key.locale())) {
        throw new IllegalArgumentException("Mismatched cache value");
    }
}

verifyCard(key, card);
cache.put(key, card);
~~~

If keys omit tenant, locale, projection, or permissions affecting the value, the cache can leak cross-scope data even when `put` works cleanly per the API. Enforce authorization on every read, not just on cache misses.

### 6.4. put After Expiration and estimatedSize

`put` can restart the TTL under `expireAfterWrite`. Expired entries may remain inside internal structures until maintenance runs; thus, `estimatedSize()` **is not an exact nanosecond-accurate count of currently valid entries**. To force maintenance in tests or diagnostics, Caffeine provides `cleanUp()`, though you should not run it after every GET/PUT in production.

## 7. invalidate: Explicitly Removing an Entry from Local Cache

~~~java
ProductKey key = new ProductKey(42, 982, "vi");
cache.put(key, rev7);
cache.invalidate(key);

assert cache.getIfPresent(key) == null;
~~~

`invalidate(key)` removes the mapping **on the cache instance where it is called**. The next read will miss and follow the configured load path. It does not delete database rows, does not automatically send events to Redis, and does not invalidate Caffeine caches on other pods.

### 7.1. Invalidation Variants

~~~java
cache.invalidate(keyA);                 // Delete one key.
cache.invalidateAll(java.util.List.of(
        keyA, keyB, keyC));             // Delete a set of keys.
cache.invalidateAll();                  // Clear all entries in this cache.
~~~

`invalidateAll()` can be very costly in **subsequent cache misses**: clearing 100,000 hot keys at once can hit the source database/API with a large burst. When dependent keys are known, prefer selective invalidation or group versioning/epochs with cold-start protection.

### 7.2. Invalidation After Source Commit

~~~mermaid
sequenceDiagram
    participant W as Write Service
    participant D as DB Primary
    participant C as Caffeine
    participant R as Reader
    W->>D: BEGIN; UPDATE; COMMIT
    D-->>W: Commit OK
    W->>C: invalidate(K)
    R->>C: get(K)
    C-->>R: miss
    R->>D: load(K)
    D-->>R: New revision
~~~

This ordering prevents the cache from holding stale data after a successful commit in simple cases. However, **DB commit and invalidate do not share an atomic transaction**: the process can crash between steps, invalidation events can be lost, or a reader that already read an older revision may call `put` after the deletion. Define a staleness budget, backup TTL, and use outbox/revision fencing when required.

### 7.3. Reads Inside a Transactional Request

Do not use `invalidate` as a data lock or rollback mechanism. If a writer updates an amount and the DB transaction rolls back, a pre-commit `put` has already leaked bad state. If a delete runs before commit, a reader can reload the old snapshot into the cache. A proper contract anchors on **source and commit boundaries**; the cache is a peripheral component.

## 8. A Self-Contained Cache-Aside Service with get, put, invalidate

This section combines the three operations into one class with a clear contract: the repository reads authoritative data, the cache holds a local copy, and NotFound is modeled with `Optional` **without storing null**.

~~~java
// ProductRepository.java
import java.util.Optional;

public interface ProductRepository {
    Optional<ProductCard> findCard(ProductKey key);

    // Returns revision/DTO after successful commit per contract.
    ProductCard updateTitleAndCommit(ProductKey key, String title);
}
~~~

~~~java
// CaffeineProductService.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;

public final class CaffeineProductService {
    private final ProductRepository repository;
    private final Cache<ProductKey, ProductCard> cards;

    public CaffeineProductService(ProductRepository repository) {
        this.repository = repository;
        this.cards = Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats()
                .build();
    }

    public Optional<ProductCard> find(ProductKey key) {
        validateKey(key);
        // Must verify authorization outside this method
        // before returning a cache hit.
        ProductCard value = cards.get(key, k ->
                repository.findCard(k)
                        .map(card -> {
                            verifyIdentity(k, card);
                            return card;
                        })
                        .orElse(null));
        return Optional.ofNullable(value);
    }

    public void warmOne(ProductKey key) {
        validateKey(key);
        repository.findCard(key).ifPresent(value -> {
            verifyIdentity(key, value);
            cards.put(key, value);
        });
    }

    public ProductCard renameAndCommit(ProductKey key, String title) {
        validateKey(key);
        // Repository is responsible for completing the DB commit
        // before returning successfully.
        ProductCard saved = repository.updateTitleAndCommit(key, title);
        cards.invalidate(key); // Local JVM only.
        return saved;
    }

    public void invalidateAllCards() {
        cards.invalidateAll();
    }

    public com.github.benmanes.caffeine.cache.stats.CacheStats stats() {
        return cards.stats();
    }

    private static void validateKey(ProductKey key) {
        if (key == null
                || key.tenantId() <= 0
                || key.productId() <= 0
                || key.locale() == null
                || key.locale().isBlank()) {
            throw new IllegalArgumentException("Invalid product key");
        }
    }

    private static void verifyIdentity(ProductKey key, ProductCard card) {
        if (card.tenantId() != key.tenantId()
                || card.productId() != key.productId()
                || !key.locale().equals(card.locale())) {
            throw new IllegalStateException("Mismatched source identity");
        }
    }
}
~~~

**This is an educational template, not a complete production service.** Both `find` and `warmOne` verify identity before caching Found values. You still must add per-request authorization, repository transaction boundaries, exception handling, value-specific TTLs, source load limits, and multi-pod invalidation.

### 8.1. Why Invalidate Instead of Putting the Updated Value?

After commit, you have two choices:

- **Invalidate:** delete the old value so the next read reloads a fresh snapshot from the source. Simpler when DTO/cache projections depend on other fields or tables.
- **Put the committed value:** avoids a cache miss right after write if the committed DTO is truly complete, properly scoped, and has the latest revision. Still has a race: another request could `put` an older snapshot afterward.

For infrequently changing data with clean projections, either works per contract. Never treat post-commit `put` as providing linearizable reads across all readers.

### 8.2. What About Multiple Locales or Projections?

`renameAndCommit` in the example only invalidates **a single key for the input locale**. Yet a title change might affect all locales or derived caches such as search results/catalog summaries. Real applications must enumerate affected derived keys, invalidate by group/version, or use short TTLs rather than assuming deleting one key suffices.

### 8.3. Errors When Writing to Cache

Database writes are the source operation, while caching is an optimization. In real systems, if the DB commit succeeds and a subsequent cache invalidate/put fails, do not report that the DB transaction rolled back when it actually committed. Separate business responses, record metrics, use retries/outbox, and check consistency. The sample above operates solely on local Caffeine and cannot recover from a crash between the two steps.

## 9. getAllPresent and Basic Bulk Operations

When a request needs 20 products, calling `getIfPresent` 20 times in the JVM is still cheap, though a dedicated API retrieves present entries in bulk:

~~~java
java.util.List<ProductKey> keys = java.util.List.of(keyA, keyB, keyC);
java.util.Map<ProductKey, ProductCard> present =
        cache.getAllPresent(keys);

for (ProductKey key : keys) {
    ProductCard card = present.get(key);
    if (card == null) {
        // This key missed; load from source in batch/fallback as appropriate.
    }
}
~~~

`getAllPresent` **does not call the repository** to load absent keys. If the input contains duplicate keys, define how results map back to the original list and preserve output order by iterating over the input. The returned map contains only keys found, not automatically an entry for every input key.

### 9.1. putAll and invalidateAll(keys)

~~~java
java.util.Map<ProductKey, ProductCard> fresh = java.util.Map.of(
        keyA, cardA,
        keyB, cardB);
cache.putAll(fresh);

cache.invalidateAll(java.util.List.of(keyA, keyB));
~~~

Before `putAll`, still verify that all values belong to the right tenant/scope and are sufficiently fresh. Multi-key operations on Caffeine **do not turn multiple DB reads/commits into a consistent transaction**; concurrent reads may still observe entries at different revisions.

### 9.2. Do Not Let Bulk Source Misses Cause N+1 Queries

If 100 keys in a batch miss and each key runs a separate SQL query, the database gets 100 queries. When the repository supports bulk loading, group by tenant/scope, query the source in bounded batches, match results by ID, and `putAll` valid values. Never align DB rows positionally against an `IN` clause, as the source does not guarantee input ordering.

## 10. TTL, Eviction, and Capacity When Initializing a Cache

Caffeine's builder has several policies that `get`, `put`, and `invalidate` must obey:

| API/config | Meaning | Common misconception |
| --- | --- | --- |
| `maximumSize(N)` | Approximate entry count cap, evicted by cache policy | Assuming `N` is heap bytes |
| `maximumWeight(W)` + `weigher` | Cap on total logical weight | Assuming weight equals exact heap bytes |
| `expireAfterWrite(Duration)` | Entry expires after write/update | Assuming every read extends it |
| `expireAfterAccess(Duration)` | Expiry based on access per provider | Hot data can stay alive very long even if source changed |
| `refreshAfterWrite(Duration)` | For eligible loading caches, marks entries eligible for refresh on access | Assuming refresh runs at exact time even with no requests |
| `recordStats()` | Enables statistics collection | Assuming stats exist when not enabled |
| `invalidate(key)` | Removes existing entry in this cache instance | Assuming it deleted DB rows or all pods |
| `cleanUp()` | Executes pending maintenance work per API | Calling it after every request to speed up the cache |

### 10.1. Choosing maximumSize vs. maximumWeight

~~~java
Cache<ProductKey, ProductCard> sized =
        Caffeine.newBuilder()
                .maximumSize(20_000)
                .build();
~~~

If values vary greatly in size, use `maximumWeight` with a weigher:

~~~java
Cache<ProductKey, ProductCard> weighted =
        Caffeine.newBuilder()
                .maximumWeight(1_000_000)
                .weigher((ProductKey k, ProductCard v) ->
                        Math.max(1, v.displayName().length()))
                .build();
~~~

The weight in this example is based on **`displayName` string length**, not memory bytes. `maximumWeight(1_000_000)` is a logical unit budget for `weigher`; actual heap includes keys, values, metadata, object headers, and other fields. Do not combine `maximumSize` and `maximumWeight` on the same policy if disallowed by the API; pick one appropriate capacity bound.

### 10.2. TTL Does Not Automatically Keep Data Fresh

~~~text
09:00  DB rev 7; cache.put(K, rev 7), TTL 120s
09:01  Writer commits DB rev 8
09:01  Cache can still return rev 7 if not invalidated
09:02  Entry expires per policy; next request can load fresh data
~~~

TTL bounds **entry age** when no new writes occur, but if the loader reads a lagging replica or writer invalidation fails, reloading can still return an old revision. Sensitive data needs revision/fencing or reading an appropriately consistent source.

### 10.3. Eviction Before TTL Is Normal

The cache may drop entries early when capacity is exceeded; `getIfPresent` then returns a miss even before `expireAfterWrite` elapses. This is normal behavior. A workload with millions of rarely read keys can continuously evict hot entries (cache pollution). Measure per-cache-name hit ratio, eviction/expiration rates, working set, and heap/GC to choose capacity rather than endlessly increasing TTL.

## 11. Null, NotFound, and Negative Caching

A source saying "product does not exist" is not the same as the cache not having an entry. Caffeine `Cache<K,V>` is designed for non-null keys and values; `cache.getIfPresent(key) == null` is a **cache miss**, and a loader in `get(key, mapping)` returning `null` creates no positive entry.

For nonexistent IDs queried repeatedly, a system may need **negative caching**. A clean way is storing a typed status:

~~~java
// LookupResult.java
public sealed interface LookupResult<T>
        permits LookupResult.Found, LookupResult.Missing {
    record Found<T>(T value) implements LookupResult<T> {}
    record Missing<T>() implements LookupResult<T> {}
}
~~~

~~~java
Cache<ProductKey, LookupResult<ProductCard>> lookupCache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                // Shared TTL in example, covering both Found and Missing.
                .expireAfterWrite(Duration.ofSeconds(15))
                .build();

LookupResult<ProductCard> result = lookupCache.get(key, k ->
        repository.findCard(k)
                .<LookupResult<ProductCard>>map(LookupResult.Found::new)
                .orElseGet(LookupResult.Missing::new));
~~~

**Critical condition:** `repository.findCard` must return `Optional.empty()` only when an **authoritative source confirms** the key does not exist. On DB timeout, 500, connection failure, or lagging replica reads, it must throw/signal unknown status, **never converting to Missing**.

The snippet above applies a **15-second TTL to both positive and negative results** for simplicity; production typically wants a **shorter** negative TTL than positive TTL because an ID might be CREATED right after being queried. You can use two separate caches or a per-value expiry policy where supported. On successful CREATE, invalidate the negative entry so clients do not continue getting stale 404s.

### 11.1. Invalid Requests Should Not Be Negative-Cached Unboundedly

If a bot sends millions of random, syntactically valid but nonexistent IDs, storing a `Missing` entry for each ID can fill the cache with entries **never queried a second time**. Add input validation, rate limiting, capacity bounds, admission policies, and monitor negative hit ratio. Reject malformed inputs before touching cache/DB rather than caching arbitrary strings.

### 11.2. Avoid Caching Permission Denials as Shared NotFound

APIs sometimes return 404 instead of 403 to hide resource existence. Never cache `Missing` under a shared key across principals for that reason: authorized users could erroneously receive 404, or conversely caching Found could leak data. Verify authorization on every request, scope cache keys properly, and for sensitive resources consider not caching permission decisions.

## 12. Concurrency: Caffeine Protects the Map, Not Every Transaction

Caffeine safely manages internal cache structures across concurrent calls. However, **cache coherence with the DB** is a separate problem.

### 12.1. Stampede with getIfPresent + put

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Caffeine
    participant D as DB
    A->>C: getIfPresent(K)
    C-->>A: miss
    B->>C: getIfPresent(K)
    C-->>B: miss
    A->>D: SELECT K
    B->>D: SELECT K
    D-->>A: rev 7
    D-->>B: rev 7
    A->>C: put(K, rev 7)
    B->>C: put(K, rev 7)
~~~

For a hot key, DB load count can spike sharply if many requests arrive during the miss window. `cache.get(key, loader)` coordinates same-key loads within one JVM, but across 50 pods, **each pod still has its own cache/leader**. If the source cannot handle that, add source bulkheads, TTL jitter across keys, and distributed hot-key coordination when measurements show it helps.

### 12.2. Invalidate Is Not a Fence Against Stale Writes

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant D as DB
    participant W as Writer
    participant C as Caffeine
    R->>C: getIfPresent(K) -> miss
    R->>D: SELECT K
    D-->>R: rev 7
    W->>D: COMMIT rev 8
    W->>C: invalidate(K)
    R->>C: put(K, rev 7)
    Note over C: Cache gets repopulated with stale snapshot
~~~

You can mitigate this risk using source revisions, epoch/versioned keys, or atomic conditional writes matching known metadata. For instance, `cache.asMap().compute(key, ...)` supports atomic operations **on the local map** to compare against an existing value; however, if a writer just deleted the key, no newer revision remains in the map to stop an old loader from putting rev 7 back. Stronger guarantees require a **fence/current revision** that is not wiped with the data key, or checking directly at the authoritative source.

### 12.3. Cache.get(key, loader) Does Not Replace Timeouts

When a loader is slow, followers can wait together. Caffeine does not enforce SQL/HTTP timeouts even if TTL is 30 seconds. TTL bounds the entry **after loading**, not a hanging network call. You need DB query timeouts, HTTP client timeouts, API deadlines, max concurrent load caps, and circuit breakers where needed.

### 12.4. Each Pod Invalidates Only Its Own Cache

~~~text
Pod A: Caffeine[K] = revision 8
Pod B: Caffeine[K] = revision 7
DB:    source[K]   = revision 8
~~~

`podA.cache.invalidate(K)` does not affect `podB.cache`. To converge, broadcast invalidation/epoch events to pods, use short TTLs with hard age caps, or validate revisions on the read path. If post-commit events are lost, even a fresh Redis L2 does not automatically update Pod B's L1. Monitor commit-to-visible lag and have a recovery plan.

## 13. Spring Cache: Using Caffeine as Provider

Spring Cache offers the `@Cacheable`/`@CacheEvict`/`@CachePut` abstractions. When configured with the Caffeine provider, these operations use the local cache; TTL and size policies remain owned by `CacheManager`.

### 13.1. Configuring CaffeineCacheManager

~~~java
// LocalCachingConfiguration.java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class LocalCachingConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("productCards");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats());
        return manager;
    }
}
~~~

This creates one cache named `productCards`, still solely local Caffeine inside one JVM. If the application also has a `RedisCacheManager`, clearly define which manager owns which cache and do not expect a single annotation to conjure a multi-level cache.

### 13.2. Reading with @Cacheable

~~~java
// CatalogQueryService.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogQueryService {
    private final ProductRepository repository;

    public CatalogQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()",
        sync = true
    )
    public ProductCard read(ProductKey key) {
        // Caller authenticates/authorizes before calling this method.
        return repository.findCard(key).orElse(null);
    }
}
~~~

With providers supporting synchronized loading, `sync=true` reduces duplicate loaders for the same key **within one cache instance**. It does not lock the source across JVMs/Redis. Check how your Spring and provider versions handle `null`/`Optional`/`sync`, and do not assume `null` is negative-cached.

### 13.3. Evicting After Source Changes

~~~java
// Example handler invoked only once the source write has COMMITted.
@org.springframework.cache.annotation.CacheEvict(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
)
public void evictProduct(ProductKey key) {
    // With proxy-based caching, call this method via the Spring proxy.
}
~~~

This pattern **does not automatically guarantee post-commit execution** just by annotating the method. When combining `@Transactional` in the same call chain, inspect interceptor ordering and transaction boundaries; for strict requirements, use transaction-aware cache setups, post-commit events, and outbox/reconciliation. `@CacheEvict` also only clears the cache manager on the pod handling the event unless fanned out to all pods.

### 13.4. Self-Invocation Pitfall

In default proxy caching mode, a method within the same bean directly calling another `@Cacheable` or `@CacheEvict` method on `this` typically **bypasses the caching advice**. For predictable behavior, structure bean boundaries cleanly or use the `Cache` API directly and write tests. Check tenant/authorization **before returning cache hits**, rather than only inside a method body skipped on hits.

## 14. Observing Effectiveness with Stats, Latency, and Source Load

Caffeine provides `recordStats()` to collect per-cache statistics. Example:

~~~java
Cache<ProductKey, ProductCard> cards = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build();

ProductCard hit = cards.getIfPresent(key);
var stats = cards.stats();

System.out.println("hitRate=" + stats.hitRate());
System.out.println("missCount=" + stats.missCount());
System.out.println("loadSuccess=" + stats.loadSuccessCount());
System.out.println("loadFailure=" + stats.loadFailureCount());
System.out.println("evictions=" + stats.evictionCount());
System.out.println("estimatedSize=" + cards.estimatedSize());
~~~

`stats()` is a statistical snapshot from the cache, not a measurement of the whole DB or all instances. `loadSuccessCount` reflects loads directly coordinated by the cache; if your code calls the repository directly and calls `put`, those source calls **are not automatically counted** as cache loader calls the way `Cache.get(key, loader)` does. Instrument the source independently.

| Group | Metrics to monitor | Rationale |
| --- | --- | --- |
| Cache hit/miss | Hit/miss counts, hit rate by cache name and pod | Know the real reuse rate |
| Load | Actual source reads, cache load success/failure, duration | Verify DB QPS dropped and duplicate loaders are avoided |
| Lifecycle | Eviction count, expired/size removals, entry count | Spot capacity churn and unsuitable TTLs |
| Memory | Live heap, allocation rate, GC pauses, OOM headroom | Local cache uses heap and scales memory per pod |
| API | p50/p95/p99 latency, error/timeout rate, concurrency | Is the cache helping users or hurting p99? |
| Consistency | Stale reads, revision gaps, invalidation lag, read-your-writes violations | High hit rate must not come at the cost of wrong data |
| System events | Cold-start misses, deploy/scale events, hot key ratios | Assess multi-JVM restart impact |

### 14.1. Denominator When Computing Hit Rate

~~~text
hitRate = hits / (hits + misses)

sourceReadRatio = sourceReads / applicationRequests

If 1,000 requests -> 800 hit Caffeine -> 200 miss:
    local hit rate = 80%
    source reads are not necessarily 200:
       with single-flight: several misses share 1 load
       with Redis L2: some misses hit Redis without calling DB
       with retries/errors: 1 request may generate multiple source attempts
~~~

In a Caffeine L1 + Redis L2 architecture, Redis hit rate usually has **requests reaching L2** as its denominator, not total API requests. Never add the two percentage hit rates together directly.

### 14.2. Warning on Metric Label Cardinality

Do not put raw cache keys, productIds, userIds, unbounded tenant IDs, or tokens into Prometheus/Micrometer labels. Tag by cache name, cache layer, operation, outcome, and error class. To investigate individual hot keys, use sampled tracing with anonymization/access controls instead of logging every ID as a metric label.

### 14.3. Do Not Measure Effectiveness via a Single Local Call

Benchmarking one `cache.getIfPresent` inside the JVM always looks tiny, but does not represent the whole system. Run workloads matching production hit/miss ratios, key counts, concurrency, payloads, and source behavior; watch p99, memory, and freshness together. Near capacity, eviction and GC also affect latency.

## 15. Testing get, put, invalidate, and TTL

A caching lesson requires behavioral tests, not just reading code. The following examples use JUnit 5, Caffeine, and Java 17; place them in your test source set once dependencies are configured.

### 15.1. Basic Test: miss, put, overwrite, invalidate

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;

class CacheBasicsTest {
    @Test
    void putAndInvalidateAreVisibleToGet() {
        Cache<String, String> cache = Caffeine.newBuilder()
                .maximumSize(100)
                .build();

        assertNull(cache.getIfPresent("k"));
        cache.put("k", "rev7");
        assertEquals("rev7", cache.getIfPresent("k"));

        cache.put("k", "rev8");
        assertEquals("rev8", cache.getIfPresent("k"));

        cache.invalidate("k");
        assertNull(cache.getIfPresent("k"));
    }
}
~~~

This test verifies operations **within a single cache instance**. It does not verify DB transactions or multi-pod invalidation.

### 15.2. Testing That get with Loader Does Not Re-Run on Hit

~~~java
@Test
void getLoadsOnlyOnMiss() {
    java.util.concurrent.atomic.AtomicInteger loads =
            new java.util.concurrent.atomic.AtomicInteger();
    Cache<String, String> cache = Caffeine.newBuilder().build();

    String first = cache.get("k", k -> {
        loads.incrementAndGet();
        return "value";
    });
    String second = cache.get("k", k -> {
        loads.incrementAndGet();
        return "unexpected";
    });

    assertEquals("value", first);
    assertEquals("value", second);
    assertEquals(1, loads.get());
}
~~~

This test method uses the same JUnit and Caffeine imports as above. It requires no real source and cleanly verifies the **hits skip loader** contract.

### 15.3. Testing TTL with a Fake Ticker Instead of Sleep

~~~java
@Test
void entryExpiresAfterWrite() {
    java.util.concurrent.atomic.AtomicLong nanos =
            new java.util.concurrent.atomic.AtomicLong();
    Cache<String, String> cache = Caffeine.newBuilder()
            .ticker(nanos::get)
            .expireAfterWrite(Duration.ofSeconds(10))
            .build();

    cache.put("k", "value");
    assertEquals("value", cache.getIfPresent("k"));

    nanos.addAndGet(Duration.ofSeconds(9).toNanos());
    assertEquals("value", cache.getIfPresent("k"));

    nanos.addAndGet(Duration.ofSeconds(1).toNanos());
    assertNull(cache.getIfPresent("k"));
}
~~~

Requires `import java.time.Duration;` along with the previous test imports. The `ticker` **controls elapsed time** without `Thread.sleep`, keeping tests deterministic. Avoid `System.currentTimeMillis` for elapsed TTL checks when wall-clock adjustments can occur.

### 15.4. Testing Concurrent Threads Loading the Same Key

~~~java
@Test
void concurrentGetCoalescesSuccessfulLoad() throws Exception {
    Cache<String, String> cache = Caffeine.newBuilder().build();
    var loads = new java.util.concurrent.atomic.AtomicInteger();
    var start = new java.util.concurrent.CountDownLatch(1);
    var loaderStarted = new java.util.concurrent.CountDownLatch(1);
    var releaseLoader = new java.util.concurrent.CountDownLatch(1);
    var executor = java.util.concurrent.Executors.newFixedThreadPool(8);

    try {
        var futures = new java.util.ArrayList<
                java.util.concurrent.Future<String>>();
        for (int i = 0; i < 8; i++) {
            futures.add(executor.submit(() -> {
                start.await();
                return cache.get("shared-key", k -> {
                    loads.incrementAndGet();
                    loaderStarted.countDown();
                    try {
                        if (!releaseLoader.await(
                                2, java.util.concurrent.TimeUnit.SECONDS)) {
                            throw new IllegalStateException("Loader timeout");
                        }
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(interrupted);
                    }
                    return "loaded";
                });
            }));
        }

        start.countDown();
        assertTrue(loaderStarted.await(
                2, java.util.concurrent.TimeUnit.SECONDS));
        releaseLoader.countDown();
        for (var future : futures) {
            assertEquals("loaded",
                    future.get(3, java.util.concurrent.TimeUnit.SECONDS));
        }
        assertEquals(1, loads.get());
    } finally {
        releaseLoader.countDown();
        executor.shutdownNow();
    }
}
~~~

This test uses `CountDownLatch` to make tasks start together; `loads == 1` is expected for one key and one successful loader in the same cache instance. Also test **loader throwing errors, distinct keys, follower timeouts, and cache invalidation while loading**, since one test does not cover all interleavings.

### 15.5. Testing Invalidation Races with Barriers

~~~text
Reader A: get(K) -> miss, DB SELECT -> revision 7
              [pause before put]
Writer B: UPDATE DB -> COMMIT revision 8
Writer B: invalidate(K) -> succeeds
              [release Reader A]
Reader A: put(K, revision 7)
Reader C: getIfPresent(K) -> may observe revision 7
~~~

If the contract forbids returning stale data after commit, naive cache-aside `put`/`invalidate` **does not satisfy it**. You need version guards, source transactions, or stronger read paths. When bounded staleness is allowed, tests must measure staleness duration and the impact of lost invalidation events.

## 16. API Selection Table and Common Mistakes

| Purpose | Caffeine API | Notes |
| --- | --- | --- |
| Check if cache has key | `getIfPresent(key)` | Miss returns null; does not load, does not mean DB NotFound |
| Load a value on miss | `get(key, loader)` | Per-key load in one instance; source needs timeouts |
| Fixed loader from build time | `LoadingCache.get(key)` | Initialized with `build(loader)` |
| Insert or replace a value | `put(key, value)` | Does not commit DB or compare revisions |
| Store multiple verified values | `putAll(map)` | Does not form a multi-key DB transaction |
| Fetch multiple present entries | `getAllPresent(keys)` | Returns only present keys; load missing ones separately |
| Remove a key | `invalidate(key)` | Local instance only; misses afterward are normal |
| Remove a set of keys | `invalidateAll(keys)` | Select affected keys precisely, avoid miss bursts |
| Clear entire cache | `invalidateAll()` | Beware cold starts and source overload |
| Observe approximate entry count | `estimatedSize()` | May include entries awaiting maintenance |
| Read cache metrics | `stats()` | Enable `recordStats()` and instrument source separately |
| Access concurrent map view | `asMap()` | Supports local atomic operations, not synced with DB transactions |

Mistakes to avoid:

1. **Unbounded capacity:** calling `Caffeine.newBuilder().build()` and caching unique one-off keys until heap/GC breaks.
2. **Misusing null:** treating `getIfPresent()==null` as DB 404, or turning DB exceptions into `null`.
3. **Confusing TTL with consistency:** values can be stale right after a DB commit even with a long TTL remaining.
4. **Confusing invalidate with source deletion:** `invalidate` clears only the local copy, not `DELETE` in the DB.
5. **Conflating same key with same object:** a mutable DTO modified by callers corrupts what Caffeine keeps serving as a hit.
6. **Under-scoped keys:** using only `productId` for multi-tenant or multi-locale data causes wrong responses or leaks.
7. **Skipping auth checks on hits:** putting authorization inside `@Cacheable` and assuming it runs for all requests; hits skip the method body.
8. **Creating a new Cache per request:** eliminates reuse across requests.
9. **Source loaders without timeouts:** TTL does not stop hanging I/O; same-key followers get stuck.
10. **Overusing invalidateAll():** triggers mass cache misses and concurrent source loads, overloading the backend.
11. **Confusing thread-safe with transaction-safe:** Caffeine protects cache state, not atomic consistency with DB/Redis.
12. **Not measuring source and memory:** a pretty hit rate alone does not prove lower cost or correct data.

## 17. Practical Scenarios

### Scenario A — Cache Hit Skips Loader Breakpoint

You set a breakpoint in `repository.findCard`. The first `cache.get(key, loader)` hits the repository; the second call with the same key returns a value without hitting the breakpoint.

**Explanation:** This is expected `Cache.get` behavior on a hit. When debugging business logic, distinguish bugs in the cached value from loader bugs; to re-trigger the loader in tests, call `invalidate(key)`, never `invalidateAll()` in production when only one key needs clearing.

### Scenario B — Putting a New Value Still Serves Old Data on Another Pod

Pod A calls `put(K, revision 8)`, while Pod B still has `K=revision 7`. Clients hitting both pods see alternating results.

**Explanation:** Each Caffeine cache is local to its JVM. You must design multi-pod invalidation or versioning/TTLs, potentially paired with Redis L2. Calling `put` on A never updates B.

### Scenario C — After Invalidating, Another Request Sees the Old Revision Again

Reader A loads revision 7 from the DB and pauses before `put`. Writer B commits revision 8 and calls `invalidate(K)`. Reader A resumes and runs `put(K, revision 7)`.

**Explanation:** This is stale repopulation; test it using barriers as in Section 15. Never try to "fix" it by calling `invalidate(K)` several times heuristically. Preventing it requires revision/epoch/fencing protocols.

### Scenario D — All Products Expire at Peak Hour

The app warms 5,000 entries at once, each with a 60-second TTL. Exactly one minute later, incoming traffic hammers the DB with a burst.

**Explanation:** Synchronized TTLs across keys create a herd effect. Apply per-key TTL jitter, selective refresh, Caffeine same-key coalescing, and source concurrency limits. Raising `maximumSize` alone does not fix simultaneous expirations.

### Scenario E — Negative Caching Hides Newly Created Products

The API caches `Missing` for ID 982 with a 5-minute TTL. Two seconds later, the product is CREATED without invalidating the negative entry.

**Explanation:** Caffeine serves the cached "absent" marker despite the DB having the entity. Negative TTL must fit allowed staleness; invalidate after CREATE and consider read-your-writes/bypass for newly created records. Never cache NotFound caused by replica lag as absolute proof.

### Scenario F — Record with a Mutable List Still Gets Mutated

A `record` contains `List<String> tags`. The service returns the cached list reference, and a caller modifies `tags`, causing other requests to see the change.

**Explanation:** A record only makes field references final, not the deep object graph immutable. Use `List.copyOf(tags)` in the compact constructor or defensive copies as needed; caches should store truly immutable DTOs.

### Scenario G — Stats Enabled, Yet Source QPS Did Not Drop

Caffeine hit rate climbs, yet the DB still gets hit via an uncached code path, or multiple pods are cold-starting, or source loaders are retrying.

**Explanation:** Instrument actual repository/DB queries, per-endpoint/per-pod cache misses, load counts, and API latency. Never infer from `stats().hitRate()` alone that all traffic bypasses the DB.

### Scenario H — @CacheEvict Does Not Run on Same-Bean Self-Invocation

A bean's `update()` method calls `this.evictProduct()`, which is annotated with `@CacheEvict`. After updates, the cache retains old entries.

**Explanation:** Under proxy-based caching, self-invocation bypasses advice. Extract to another bean, invoke through the Spring proxy, or invalidate directly via the cache API at the right post-commit boundary; always test the actual call chain.

## 18. Pre-Deployment Checklist

- [ ] Caffeine `Cache<K,V>` is initialized in the proper scope (usually singleton per JVM), not per request.
- [ ] Keys are stable, immutable, and include tenant/locale/projection/visibility; auth is never skipped on hits.
- [ ] `getIfPresent` is chosen for lookup-only paths and `get(key, loader)` for atomic per-key loading.
- [ ] Loader distinguishes source Found, NotFound, and errors, with timeouts and total concurrency caps.
- [ ] `put` stores only values verified for key/scope and freshness; uncommitted state is never cached.
- [ ] `invalidate(key)` follows post-commit rules; understood to be local-only, not distributed invalidation.
- [ ] `invalidateAll(keys)`/`invalidateAll()` are used intentionally with post-clear load surges accounted for.
- [ ] TTL fits the staleness budget; expiration and eviction are not mistaken for correctness guarantees.
- [ ] `maximumSize` or `maximumWeight` is set and heap/GC measured; one-off keys are not cached unboundedly.
- [ ] If caching NotFound, typed sentinels with short negative TTLs and post-CREATE invalidation are used.
- [ ] Values/DTOs are thread-safe to share, preferring immutable data and defensive copies.
- [ ] Policies exist for cache misses, DB 500s, Redis L2 failures, and source-capacity-aware fallbacks.
- [ ] Multi-pod deployments have L1 multi-instance update mechanisms or bounded staleness; pod A `put`/`invalidate` is not treated as cluster-wide.
- [ ] Slow-reader `put` after writer commit/invalidate is addressed via revision guards or explicit stale budgets.
- [ ] If using Spring Cache, `@Cacheable`/`@CacheEvict` behavior is tested through proxies, CacheManager, and transaction advice.
- [ ] Metrics track hits/misses, load attempts, evictions, latency, DB QPS, and freshness per cache name.
- [ ] Unit/integration tests cover hit/miss, overwrite, invalidate, TTL via fake ticker, load failures, and concurrency via latches/barriers.
- [ ] Warmup/cold-start and rollback/cache-bypass plans exist if p99 or staleness breaches SLOs.

**Remember:** **`get` reuses or loads a value, `put` places a copy in the JVM, and `invalidate` discards that copy when it is no longer safe to serve.** Caffeine handles local cache mechanics like concurrency, TTL, eviction, and statistics well, but the application must still decide **which keys are shared, what source is authoritative, when data becomes invalid, and how pods converge after commits**. Success is not merely having cache hits, but reducing latency and source load **while preserving correctness, freshness, and capacity**.
