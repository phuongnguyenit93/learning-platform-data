# Distinguishing Logical Expiration from Memory Reclamation Time

> **Chapter:** TTL and Expiration  
> **Module:** `DATA_CACHING`

## 1. Does a Key Past Its TTL Still Occupy RAM?

Suppose the catalog service stores products in cache with a 30-second **time to live (TTL)**. After the 30th second, the application reads the key again and gets a **cache miss**. Can you conclude that the cache immediately freed that entry's memory?

**Not necessarily.** Two events must be distinguished:

1. **Logical expiration:** under the TTL policy, the entry is no longer valid to serve a normal read.
2. **Physical removal / memory reclamation:** the cache structure actually removes the entry, freeing references or memory regions for reuse. This process can occur after the logical expiration time.

On the JVM there is another layer: once Caffeine removes an entry, the Java object can only **be collected by the garbage collector** if no other references remain. Even when GC frees objects, the JVM does not necessarily return RAM to the OS immediately. In Redis, key memory is freed back to the allocator when an entry is deleted, yet process RSS may drop more slowly because the allocator retains memory pages for reuse.

In the **DATA_CACHING** module, the problem is reducing latency and source load while controlling correctness, freshness, and capacity. When practicing cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, Caffeine, Redis, and Spring Cache, we must clearly understand that **TTL governs data validity, whereas actual footprint depends on cleanup schedules, key count, entry size, and provider memory management**.

### Learning Objectives

After this lesson, you can:

- Identify the exact differences between **expiration**, **entry removal**, **eviction**, and **actual RAM returned**.
- Explain Redis passive/active expiration and Caffeine maintenance mechanisms.
- Predict the impact of expired entries on hit rate, latency, source load, memory, and GC time.
- Configure TTL, capacity limits, and cleanup plans appropriately instead of treating TTL as an absolute memory cap.
- Design experiments to distinguish "reading does not see the key" from "the cache has reclaimed most of the memory."

## 2. Four Distinct Milestones in an Entry's Lifecycle

Consider an entry loaded at time `t0` with a 30-second TTL.

| Milestone | Meaning | What the Application Must Understand |
| --- | --- | --- |
| **T0 – Cache write** | Provider receives key, value, and expiration policy | Entry can begin serving hits |
| **T1 – Logical expiration** | Provider's clock/policy indicates the entry is no longer valid | Normal reads must treat as miss; do not assume memory was deleted |
| **T2 – Entry removed from cache structure** | Provider executes passive, active, or maintenance cleanup | Key and value stop occupying slots in the cache structure |
| **T3 – Memory reused or returned to OS** | JVM GC/allocator and OS handle resources | Memory usage per metric may change at a different time than T2 |

Milestones **T1, T2, and T3 do not have to coincide**. The gap varies by provider, version, load, configuration, and system state.

```mermaid
flowchart LR
    A[T0: Load key] --> B[T1: Logical expiration]
    B --> C[T2: Clean entry from cache]
    C --> D[T3: Memory may be reused or returned to OS]
    B --> E[Normal read: cache miss]
```

**Illustrative example, not a fixed cleanup schedule:**

```text
12:00:00  Cache stores product:P42 with 30s TTL
12:00:20  Read key: hit if entry has not been removed for other reasons
12:00:30  Key reaches logical expiration
12:00:31  Read key: miss; a provider may opportunistically delete the key
12:00:35  Background cleanup/maintenance may remove unread expired entries
12:00:40+ JVM/allocator/OS may still retain memory regions for reuse
```

Note: an entry can also be **evicted before T1** when the cache exceeds capacity, or **invalidated before T1** because source data changed. Thus, a missing key does not mean it hit its TTL.

## 3. Distinguishing Expiration, Eviction, Invalidation, and Memory Reclamation

| Concept | Trigger/Policy | Question Answered | Consequence for Read Path |
| --- | --- | --- | --- |
| **Expiration** | TTL, expire-after-write/access, or time-based policy | Is the data still valid in terms of time? | Once expired, normal lookups must miss or go through a separate stale policy |
| **Eviction** | Size/weight/memory limits and replacement algorithm | Does the cache need to make room for another entry? | Can miss even while entry is fresh and TTL remains |
| **Invalidation** | Delete command, data change event, data version | Should the old copy stop being used immediately because source changed? | Next lookup must reload or follow the designed read path |
| **Physical removal** | Cleanup on access, background task, maintenance, or direct deletion | Is the entry still in the cache structure? | Can reduce stored entry count and free memory regions used by the entry |
| **Memory reclamation** | GC, allocator, runtime/OS | Has RAM been reused or returned to the OS? | Not synonymous with lookups still seeing the entry |

Example: `product:P42` has a 10-minute TTL, yet Caffeine hits `maximumSize` and removes it after 20 seconds. That is **eviction**, not expiration. Conversely, Redis may still hold a key past its TTL in its storage structure until cleaned up; lookups still must not return the old value under normal TTL semantics. The two situations have different metrics and remedies.

### 3.1. Logical Expiration Does Not Mean Freshness

A record can be **stale long before TTL ends**. For instance, the cache loads price 100,000 VND at 12:00:00, and the DB updates price to 120,000 VND at 12:00:01 without invalidation. The cache continues returning 100,000 VND until the entry expires or is proactively deleted.

Therefore:

- **TTL** controls how long a cached copy may exist under policy.
- **Freshness** measures how well responses reflect the latest source version.
- **Consistency/correctness** determines whether an old copy is usable for a specific purpose.

For a product viewing page, a copy lagging by a few seconds may be acceptable; for transaction checkout, price or inventory usually must be verified at the authoritative source.

## 4. Redis: Passive Expiration and Active Expiration

Redis stores a key's expiration timestamp. Once that time passes, the key is considered invalid under the expiration policy. However, Redis **does not necessarily maintain a separate per-key timer to physically delete it at the exact second of expiration**.

### 4.1. Passive Expiration: Cleanup on Access

When a command accesses a key with expiration info, Redis can detect that the key is expired, delete it, and treat it as non-existent. Example:

```redis
SET catalog:P42 "{\"price\":100000}" EX 30
GET catalog:P42
TTL catalog:P42
```

If unexpired, `GET` returns the value and `TTL` returns approximate remaining seconds. Past TTL, `GET` must not return the old value; this operation may simultaneously cause Redis to delete the expired entry from its storage structure.

**Important scenario:** a key past its TTL that is never accessed again might not be removed via the passive path. Do not expect memory for all expired keys to drop the moment the clock crosses TTL.

### 4.2. Active Expiration: Redis Background Cleanup

Redis also runs an active expiration mechanism to check and delete expired keys even when the application does not access them. This background work runs periodically with a processing budget to balance memory reclamation against command-serving latency.

- When few keys expire or the system has ample cleanup time, most expired keys can be deleted fairly quickly.
- When the volume of expired keys is huge or load is high, cleanup can span multiple cycles; memory may not drop immediately.
- Do not predict an exact `T2 = T1 + 1 second` or assume a fixed delay across all Redis versions and workloads.

**Redis enforces expiration semantics on normal access paths, yet the moment memory for all expired keys is freed is not a hard deadline set by TTL.**

```mermaid
flowchart TD
    A[Key reaches logical expiration time] --> B{Is key accessed?}
    B -- Yes --> C[Redis detects expiration and deletes passively]
    B -- Not yet --> D[Key may remain in storage structure]
    D --> E[Active expiration cycle scans and deletes]
    C --> F[Entry memory is freed back to allocator]
    E --> F
    F --> G[RSS may still hold memory pages for reuse]
```

### 4.3. Reading `TTL` and `PTTL` Correctly

Try in a development environment:

```redis
SET lesson:ttl "demo" EX 15
TTL lesson:ttl
PTTL lesson:ttl
GET lesson:ttl
```

Meaning of common outputs:

| Output | Interpretation |
| --- | --- |
| `TTL key = n` with `n ≥ 0` | Key has roughly `n` seconds remaining |
| `PTTL key = n` with `n ≥ 0` | Key has roughly `n` milliseconds remaining |
| `TTL key = -1` | Key exists but has **no expiration** |
| `TTL key = -2` | Key **does not exist per lookup result**, including when expired |

A `-2` result **does not prove** the entry was physically deleted at the exact moment TTL ended. The inspection command itself can trigger the passive cleanup path, so experiments measuring "key expired but not yet cleaned" should not rely on repeatedly calling `GET`/`TTL` on the same key.

### 4.4. Redis Does Not Extend TTL on Normal `GET`

`SET key value EX 30` sets an expiration on the key. A normal `GET` does not automatically extend TTL. If sliding expiration is desired, the application must design a renewal mechanism, such as using `GETEX` with an option to reset expiration on supported Redis versions, or equivalent properly synchronized commands.

Note that rewriting a key can change or clear the old TTL depending on command type and options. For instance, overwriting with a standard `SET` removes the existing expiration unless an appropriate TTL-preserving option is used. When some keys lose their TTL due to write-path code, memory can grow long-term even when the team believes "every record auto-expires."

### 4.5. Redis `expired_keys` Is Not the Same as `evicted_keys`

In `INFO stats`, the count of deleted expired keys and the count of keys removed due to capacity limits are **two distinct phenomena**:

- `expired_keys` reflects deletion of expired keys; it is neither the count of keys awaiting cleanup nor the number of misses seen by the application.
- `evicted_keys` reflects keys evicted as Redis handles memory pressure under `maxmemory-policy`.

A system can have many expired entries awaiting cleanup while evicted keys remain low. Conversely, high evictions despite long TTLs signal that the working set exceeds capacity or key distribution is inappropriate.

## 5. Caffeine: Expired Entries May Wait for Maintenance Cycles

Caffeine is an **in-memory cache per JVM**. Common time policies:

- `expireAfterWrite(Duration)`: expiration counted from the most recent creation or write/replacement of the entry; read hits do not auto-extend.
- `expireAfterAccess(Duration)`: expiration counted from the most recent access under provider semantics; frequently accessed data may be retained longer.
- `expireAfter(Expiry)`: dynamic TTL by key/value and entry lifecycle if finer customization is needed.

Once an entry is evaluated as expired, it is **not returned as a valid hit** through normal cache read operations. However, Caffeine can perform physical removal during maintenance passes: writes, certain reads, `cleanUp()`, or scheduled tasks when a `Scheduler` is configured.

Expiration and maintenance are coordinated to avoid excessive per-request overhead. Thus, when an entry logically expires and when the cache structure decreases its entry count may differ.

### 5.1. Caffeine Configuration Example

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Scheduler;

import java.time.Duration;

Cache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .scheduler(Scheduler.systemScheduler())
    .recordStats()
    .build();
```

`ProductView` is an application data type. `Scheduler.systemScheduler()` uses an appropriate scheduler mechanism on supported JDKs (typically JDK 9+) to help Caffeine schedule expiration maintenance **more promptly**. This improves cleanup timeliness, **not a guarantee of deletion at the exact TTL nanosecond, nor does it force the JVM to return heap to the OS**.

Without a scheduler, Caffeine still processes expiration during normal maintenance. Do not evaluate the provider under the assumption that "without a scheduler, the cache will return expired entries."

### 5.2. `getIfPresent()` and `estimatedSize()` Answer Two Different Questions

Suppose an entry has a 5-second TTL and the application does not access it for 10 seconds:

```java
ProductView product = products.getIfPresent("P42");
long entries = products.estimatedSize();
```

- `getIfPresent("P42")` reflects the ability to **return a valid entry**; if expired, the result is a cache miss.
- `estimatedSize()` is an estimate of entries currently held in the structure, which may include expired entries not yet removed by maintenance and can vary due to concurrent activity.

Therefore, do not take `estimatedSize()` and infer "all entries are still fresh," or take a miss and conclude Caffeine has reclaimed all memory of that object.

### 5.3. `cleanUp()`, GC, and Process Memory

`cache.cleanUp()` requests the cache to run pending maintenance tasks, including cleaning up expired entries. This is useful in tests and specialized operational flows, but **should not be called after every request to force RAM release** because it adds unnecessary CPU/synchronization overhead.

After an entry is removed from Caffeine:

1. The cache stops holding direct references to that entry's key/value.
2. If another service, thread, queue, or static variable still references the object, it stays alive.
3. With no strong references left, the object becomes **eligible for GC**, not "collected immediately."
4. The JVM may retain committed heap for reuse, keeping RSS from dropping proportionally.

Evaluation should combine `estimatedSize`, allocation rate, live heap after GC in test environments, GC pauses, and RSS; each metric measures a different part of the pipeline.

## 6. Spring Cache Does Not Mandate a Single Memory-Cleanup Mechanism

In Spring, annotations `@Cacheable` and `@CacheEvict` express method-level cache operations. **TTL and memory reclamation are determined by the cache provider/CacheManager.**

```java
@Cacheable(cacheNames = "catalogProducts", key = "#productId")
public ProductView loadProduct(String productId) {
    return repository.readProduct(productId);
}
```

With `CaffeineCacheManager`, `catalogProducts` can use `expireAfterWrite` or `expireAfterAccess`; maintenance and GC happen inside the JVM. With `RedisCacheManager`, TTL is typically applied to Redis keys, and physical cleanup follows Redis passive/active expiration.

Consequences:

- The same `@Cacheable` has **different hit latency, expiration rules, footprint, and eviction** between Caffeine and Redis.
- `@CacheEvict` proactively invalidates a key or cache region per configuration; it is not a certification that RSS memory has decreased.
- Across multiple instances using local Caffeine, each JVM keeps its own entries and maintenance schedule; an entry logically expired on instance A does not mean instance B physically removed it or holds the same version.
- A two-tier design (Caffeine L1 + Redis L2) has **two expirations and two reclamation mechanisms**; both must be measured.

Do not write a requirement stating "using Spring Cache with TTL guarantees RAM is returned after 30 seconds" because the abstraction carries no such guarantee.

## 7. Capacity Estimation: TTL Is Not a Memory Limit

A simple estimate for a workload generating new keys fairly steadily without re-accesses:

```text
Expected unexpired entries ≈ new key creation rate × TTL
Expected payload size      ≈ unexpired entries × payload size per entry
```

This is only a rough model: it omits keys, metadata, provider overhead, expired entries not yet deleted, eviction, replicas, GC, and size variance.

**Illustrative example:** the system ingests 500 distinct keys per second with a 60-second TTL, each entry occupying an average measured 2 KB in the cache structure:

```text
Unexpired entries (estimate): 500 × 60 = 30,000 entries
Entry footprint: 30,000 × 2 KB ≈ 60 MB
```

60 MB **is not the peak RAM to provision**. Under bursts, expired entries awaiting cleanup, allocator memory, and concurrent work, actual usage can be higher. If the system caches the same data across four Caffeine JVMs, footprint scales across instances; Redis also has its own overhead and may require replication/persistence resources.

### 7.1. Both TTL and Capacity Limits Are Needed

| Tool | Capacity Limit | Relationship with TTL |
| --- | --- | --- |
| Caffeine | `maximumSize` or `maximumWeight` + `weigher` | Unexpired entries can still be evicted if capacity fills |
| Redis | `maxmemory` and `maxmemory-policy` | Upon hitting the threshold, Redis may evict eligible keys or reject writes depending on policy |
| Spring Cache | Depends on provider | Annotations do not inherently enforce byte/entry caps for every implementation |

Caffeine's `maximumWeight` applies **weights provided by the `weigher`**, not actual heap bytes by default. Redis's `maxmemory` also does not equate to "all physical RAM safe to use"; headroom is needed for client buffers, replication, fragmentation, the OS, and other processes.

A cache using a 10-minute TTL without cardinality limits can create millions of keys before the first entry expires. Conversely, a cache with a tiny limit may evict continuously, raising misses and source load even when TTL is set very long.

### 7.2. Why Do Redis `used_memory` and RSS Differ?

When Redis deletes keys and frees objects back to the allocator, `used_memory` can drop. However, the allocator may keep memory pages to allocate for new keys; thus `used_memory_rss` or process RSS does not necessarily decrease at the same time. The gap is also affected by fragmentation and memory outside key payloads.

Do not conclude Redis "isn't deleting expired keys" just because the RSS graph stays flat after an expiration wave. Cross-check key/allocator/process-level metrics and a controlled experiment. Similarly, after GC in a JVM, RSS may remain high even though live heap fell.

## 8. When Expiration Causes Cache Misses: Latency and Source Impact

Logical expiration stops an entry from serving normal hits. If that key is accessed again, the application must follow the cache-aside/read-through strategy to load from the source. **Physical cleanup time does not determine the number of source reads**: an entry past its TTL must already miss even if its bytes have not been freed.

For example, an API receives 2,000 requests/second at a steady 95% hit rate, with each miss reading the DB once:

```text
Normal-state source:
Origin QPS ≈ 2,000 × (1 − 0.95) = 100

If an expiration wave drops hit rate to 60%:
Origin QPS ≈ 2,000 × (1 − 0.60) = 800
```

In this simple model, source load rises from 100 to 800 QPS—an **8x jump**—while data "validly expired." If many requests miss the same hot key together, load can surge further by the concurrent request count unless loader coalescing is present.

### 8.1. Expiration and Cache Stampede

Identical TTLs for many keys loaded at once can cause keys to expire in clusters. Mitigate stampedes with:

- **TTL jitter:** spread expiration times across different keys, though this does not protect a single ultra-hot key from concurrent misses.
- **Single-flight/request coalescing:** one loader for waiting requests on the same key; scope must be right (single JVM or multi-instance).
- **Refresh-ahead:** refresh hot keys before expiration within a background QPS cap.
- **Concurrency limits and source timeouts:** stop thousands of misses from exhausting connection pools.
- **Bounded stale:** serve old copies only if the business contract allows, with soft/hard TTLs and clear stale indicators.

Do not raise TTL merely to hide latency spikes while ignoring freshness requirements. A long TTL may cut misses, yet keeps stale values alive longer and enlarges the working set.

### 8.2. Difference Between "Expired" and Stale-While-Revalidate

Standard expiration behavior in Redis/Caffeine does not mean "automatically return the old copy after TTL." To achieve **stale-while-revalidate** or **stale-if-error**, the application must retain the stale copy in its data structure/allowed window and define explicitly:

1. **Soft TTL:** threshold when refresh should start.
2. **Hard TTL:** absolute boundary beyond which stale copies must no longer be served.
3. **Loader/refresh worker:** who is responsible for fetching the new version and preventing duplicate refreshes.
4. **Read contract:** which endpoints accept stale data and which must read the authoritative source.

If Redis has physically deleted a key due to TTL, `GET` cannot be expected to retrieve the old copy. If Caffeine has expired an entry, `getIfPresent` also does not return stale by default. Separate retention design or appropriate refresh mechanisms are required.

## 9. Measuring and Testing: Ask the Right Question for Each Metric

### 9.1. Operational Metrics to Place Side by Side

| Question | Redis | Caffeine/JVM | Meaning |
| --- | --- | --- | --- |
| How many requests hit/miss? | Client/app metrics or appropriate `INFO stats` | `cache.stats()` after `recordStats()` | Read-path effectiveness; does not directly measure reclaimed RAM |
| How many keys expired? | `INFO stats` → `expired_keys` | Observe removal listener with cause `EXPIRED` or custom metric | Entries actually deleted due to expiry, not total currently expired keys |
| Are there evictions due to capacity? | `evicted_keys` | `evictionCount` / removal causes | Evaluates memory/weight limits and working set |
| How much data is the cache holding? | `INFO memory` → `used_memory` and related memory metrics | `estimatedSize`, weigher, heap metrics | Provider-level footprint; not total physical system RAM |
| What is process RAM usage? | `used_memory_rss`/RSS, fragmentation | JVM live/committed heap, GC, process RSS | Can differ from entry footprint due to allocator/runtime |
| After expiration, are reloads costly? | Origin QPS, client miss, latency | Loader count, load time p95/p99 | Impact on source and latency |

**Measurement caution:** `GET`, `TTL`, or `MEMORY USAGE` on a key can touch the expiration-check path and alter the subject being measured. Do not infer from querying a key's state after TTL that Redis had already cleaned it **before** the query was sent.

### 9.2. Redis Experiment: Separating "Not Found" from "RAM Drop"

On a **dedicated** test Redis, never production:

1. Write a group of short-TTL keys and a control group of non-expiring keys; record entry count, sizes, and write rate.
2. Measure `INFO memory` and `INFO stats` before keys expire.
3. Stop accessing the test keys; monitor aggregate metrics across several timestamps after TTL, avoiding per-key `GET`s when observing background cleanup.
4. Afterward, access a sample of keys to confirm they are no longer returned as hits; note the effect of access commands on passive cleanup.
5. Compare `expired_keys`, `used_memory`, and RSS/fragmentation over time. Repeat a few times across different load levels.

Expected **semantic** result: expired keys are not returned as valid data; `used_memory` and RSS reductions may be asynchronous. There is no single fixed reclamation time across all workloads.

### 9.3. Caffeine Experiment with a Test Clock

To avoid long `Thread.sleep` calls and create deterministic tests, supply a simulated `Ticker`:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Ticker;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong timeNanos = new AtomicLong();
Ticker ticker = timeNanos::get;

Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfterWrite(Duration.ofSeconds(5))
    .maximumSize(100)
    .build();

cache.put("k", "v");
assert "v".equals(cache.getIfPresent("k"));

// Simulate time passing beyond TTL without waiting on the real clock.
timeNanos.addAndGet(TimeUnit.SECONDS.toNanos(6));
assert cache.getIfPresent("k") == null;  // Logical expiration: miss.

cache.cleanUp();                         // Request maintenance.
assert cache.estimatedSize() == 0;       // Inspect structure after cleanup.
```

This snippet illustrates a test run with assertions enabled, or it should be converted to `assertEquals`/`assertNull` in an actual test framework. `Ticker` controls Caffeine's logical time, not the JVM's GC clock or RSS. Do not use `System.gc()` as proof an entry was cleaned up; GC has no deadline and can skew measurements.

### 9.4. Minimum Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Entry before TTL | Lookup returns hit; source is not called when data is valid |
| Entry just past TTL | Lookup does not return old entry via normal path; misses/loads per contract |
| Key unread after expiration | Observe cleanup metrics; do not assume RAM drops immediately |
| Just past TTL yet evicted earlier | Distinguish removal cause so every miss isn't blamed on TTL |
| Many keys expiring at the same time | Measure p95/p99, source QPS, concurrent loaders, and cleanup CPU |
| Caffeine L1 and Redis L2 with different TTLs | Confirm L1 miss and L2 hit/miss behave right; prevent L1 from returning copies beyond freshness budget |
| Provider/instance restart | Check cold cache, prewarming, and origin bursts |
| Cache memory full | Verify size/weight/`maxmemory` limits and eviction policy |
| Post-write invalidation present | Keys expire/delete accurately upon source changes, not relying on TTL alone |

## 10. Common Mistakes

**Mistake 1: "A 30-second TTL means RAM will be returned at exactly 30 seconds."** TTL sets a logical milestone; cleanup and GC/allocators follow separate schedules. Limiting memory requires `maximumSize`/`maximumWeight` or `maxmemory` with headroom and metrics.

**Mistake 2: "Redis `GET` returning nil means the key was already cleaned up earlier."** The read command itself can trigger passive deletion; do not deduce physical deletion time from a single GET.

**Mistake 3: "Caffeine's `estimatedSize` is the count of fresh entries."** That value estimates entries still in the structure and may not reflect immediate cleanup.

**Mistake 4: "Calling `cache.cleanUp()` makes the JVM drop RSS immediately."** Cleanup drops references; GC and committed heap are independent layers.

**Mistake 5: "Unexpired keys disappearing means Redis definitely isn't cleaning."** Redis may evict due to `maxmemory`, the app may delete via `DEL`, or data may be overwritten. Distinguish removal causes.

**Mistake 6: "To get sliding expiration, just read the key."** In Redis, `GET` does not normally extend TTL; an explicit extension operation is required. In Caffeine, `expireAfterAccess` has different semantics from `expireAfterWrite`.

**Mistake 7: "Increasing TTL both reduces source load and frees RAM."** Long TTLs can reduce misses yet typically retain more entries; balance freshness, source load, and memory.

**Mistake 8: "Spring Cache decides when keys are physically deleted."** The provider determines expiration schedules, eviction, and memory management; annotations only coordinate operations.

## 11. Self-Check Questions

**Question 1.** Redis stores 100,000 keys with a 60-second TTL. After exactly 60 seconds, can you assert all keys' memory has been freed?

*Hint:* No. Entries are logically expired; passive and active expiration remove them on access/cleanup schedules, and RSS may retain memory pages after deletion.

**Question 2.** A `Caffeine Cache` has `expireAfterWrite(5s)`. After 7 seconds, `getIfPresent("A")` returns `null`, yet `estimatedSize()` hasn't dropped as expected. Is this a TTL bug?

*Hint:* Not necessarily. Lookup reflects logical expiration; maintenance and `estimatedSize` are different measurement mechanisms. Check `cleanUp()` in tests and compare entry counts after maintenance.

**Question 3.** Redis `TTL product:42` returns `-1`. What is happening?

*Hint:* The key exists without a TTL. Check whether a write path runs a `SET` that drops expiration and check applied capacity limits.

**Question 4.** A product's TTL hasn't expired, yet Caffeine removed it from the cache due to exceeding `maximumSize`. What is the correct name for this phenomenon?

*Hint:* Capacity eviction, not expiration.

**Question 5.** Why shouldn't you monitor only `used_memory_rss` to judge whether Redis cleans expired keys fast or slow?

*Hint:* RSS is also affected by the allocator and fragmentation; cross-reference `used_memory`, `expired_keys`, and `evicted_keys` alongside controlled experiments.

**Question 6.** A 2,000 RPS API sees its hit rate drop from 95% to 60% because many entries expire simultaneously. In a model where each miss queries the DB once, how much does estimated source QPS rise?

*Hint:* From roughly 100 QPS to 800 QPS, an 8x increase before factoring in retries, refreshes, and stampedes.

**Question 7.** Why is calling `cleanUp()` after every request not a sensible way to control RAM in Caffeine?

*Hint:* It increases CPU/synchronization overhead without forcing GC or the OS to return RAM; rely on capacity limits and appropriate maintenance, measured on real workloads.

## Takeaways

**Logical expiration answers "is this entry still allowed to be served?"; memory reclamation answers "have the entry and its memory region been removed or reused?".** These two events can happen at different times. Redis uses passive expiration on access and active background cleanup; Caffeine uses operation-driven maintenance, `cleanUp()`, or a scheduler, after which the JVM manages GC/heap. Spring Cache inherits the provider's semantics. Therefore, combine **TTL with size/memory caps, eviction policies, invalidation, and cache stampede protection**, while separately measuring hits/misses, expired/evicted entries, `used_memory`, RSS, heap/GC, freshness, and source load. Only then can cache design lower latency while preserving correctness and capacity in operations.
