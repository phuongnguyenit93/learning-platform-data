# Race Between Source Loading and Cache Invalidation

## 1. The Problem: Cache Deleted Successfully, Yet Stale Data Comes Back

Caches are commonly used to reduce latency and load on databases. Under the *cache-aside* pattern, on a *cache miss*, the application reads from the source, writes the result into the cache, and returns it. When source data changes, the application can *invalidate* the corresponding key so the next read fetches the fresh value.

However, **loading data from the source** and **invalidating the cache** can happen concurrently. A request that already read an old value from the database before an update completed may still be in flight. If that request writes the old value back after the cache has been deleted, **stale** data gets reintroduced into the cache. This phenomenon is commonly called **stale cache fill**, **stale repopulation**, or a *load-versus-invalidate* race.

This topic belongs to the **Data Consistency** chapter of the **DATA_CACHING** module. The module's goal is designing caches to reduce latency and origin load while still controlling correctness, freshness, and capacity. A system with a very high hit rate can still return wrong prices, inventory, or access permissions if this race goes uncontrolled.

After this lesson, you should be able to identify:

1. The event ordering leading to bugs even when both source reads and invalidations succeed individually.
2. Why **post-commit invalidation** is a useful rule yet insufficient to eliminate every *stale fill*.
3. The role and limits of **versions**, **generation/epoch**, **compare-and-set** operations, *fencing*, and per-key synchronization.
4. Suitable designs for local Caffeine caches, shared Redis caches, and the Spring Cache layer.
5. Tests and metrics to detect stale data reappearing after invalidation.

## 2. Normal Cache-Aside Flow

Consider key `product:SKU-42`, where the database is the *source of truth*, and the cache holds only a copy.

```mermaid
flowchart TD
    A["GET product:SKU-42"] --> B{"Valid cache entry exists?"}
    B -->|Hit| C["Return cached data"]
    B -->|Miss| D["Read product from database"]
    D --> E["Put result into cache"]
    E --> F["Return data"]
    W["Update product"] --> X["Write and commit database"]
    X --> Y["Invalidate cache by key"]
```

In a system without concurrency, this flow is straightforward:

- First read misses, loads `V1` from source, and stores `K → V1`.
- Subsequent reads hit and return `V1`.
- When writing `V2` to the database, the application deletes `K` from the cache.
- Next read misses, loads `V2`, and stores `K → V2`.

Remember that the three operations—**reading the source**, **committing new data**, and **writing back to the cache**—do not necessarily execute inside one atomic transaction. They can come from different requests, threads, processes, or servers.

## 3. Illustrating the Most Dangerous Race

Suppose the database initially holds `V1`, and the cache does not have `K`. There are two actors:

- **Reader R:** handles a read request, sees a cache miss, and loads `V1` from the source.
- **Writer W:** updates the product to `V2`, commits, and invalidates the cache.

### 3.1. Failure Timeline

| Time | Reader R | Writer W | Key state to note |
| --- | --- | --- | --- |
| `t0` | GET cache `K` → miss | | Cache does not have `K` |
| `t1` | SELECT database → receives `V1`, has not PUT cache yet | | Reader holds stale snapshot |
| `t2` | | UPDATE database to `V2`, COMMIT | Primary source is now `V2` |
| `t3` | | Invalidate `K` succeeds | Cache still lacks `K` |
| `t4` | PUT `K → V1` | | **Old value is written back** |
| `t5` | Another request GET `K` → hits `V1` | | Cache hit yet inconsistent with source |

```mermaid
sequenceDiagram
    participant R as Reader R
    participant C as Cache
    participant DB as Database
    participant W as Writer W
    R->>C: GET K
    C-->>R: MISS
    R->>DB: SELECT K
    DB-->>R: V1
    Note over R: Holds V1 before PUT
    W->>DB: UPDATE K = V2
    DB-->>W: COMMIT succeeded
    W->>C: INVALIDATE K
    C-->>W: Deleted / entry absent
    R->>C: PUT K = V1
    Note over C: V1 reappears after invalidation
    R->>R: May still return V1
```

The invalidate command at `t3` **did not fail**: it deleted or confirmed the entry was absent at that moment. The bug lies in the `PUT` arriving **after** invalidation. The cache cannot tell on its own whether the `V1` Reader brought back was loaded before or after the source change without version metadata or extra synchronization rules.

### 3.2. Why Doesn't TTL Solve the Root Cause?

If Reader writes `V1` with a 10-minute TTL at `t4`, reads during that period can repeatedly receive stale data. TTL only **limits entry lifetime under an expiration policy**; it does not prove that a value written after invalidation is the newest one.

With sliding TTL (*expire after access*), hits can even extend the lifetime of `V1`. Hence even a relatively short TTL may fail to give an absolute staleness bound without a hard deadline or another refresh/invalidation mechanism.

## 4. Other Variations of the Same Problem

### 4.1. Invalidating Before Database Commit

A problematic ordering is **deleting cache first, then updating the database**:

```text
W: INVALIDATE K
R: cache MISS
R: database SELECT K => V1 (source has not committed V2 yet)
R: cache PUT K = V1
W: database COMMIT K = V2
```

If W does not invalidate again after commit, the cache keeps `V1` while the source is already `V2`. Hence in cache-aside, you usually order **source commit first, then invalidation**. However, Section 3 proved that this ordering **is still not enough** when a loader already read `V1` beforehand.

### 4.2. Two Loaders Returning Results in Reverse Order

```text
R1: cache MISS, starts loading V1 (slow)
W:  database COMMIT V2 and INVALIDATE cache
R2: cache MISS, loads V2 (fast), PUT K = V2
R1: finishes loading V1, PUT K = V1 (overwrites V2)
```

If the cache uses **last write wins** by command arrival time, the value **PUT last** can be the **older** value. Request completion order is not data version order.

### 4.3. Multiple Processes or Multiple Cache Tiers

```text
App A (L1 Caffeine) ---+
                      +--- Redis L2 --- Database
App B (L1 Caffeine) ---+
```

If W only deletes Redis L2, L1 in App A or B can still return `V1`. If W broadcasts invalidation events, events may arrive late or be lost when an instance disconnects. Even when both L1 and L2 are cleared, an in-flight loader in App A can still write `V1` back into a tier without version fencing.

**The scope of consistency guarantees must be stated explicitly:** single thread, single process, cache region, multiple replicas, or all geographic regions.

### 4.4. Cache Deletion Fails After Source Commit

```text
W: UPDATE database V1 -> V2
W: COMMIT succeeded
W: sends invalidation command to Redis
   -> timeout / network error / lost event
```

This is an **invalidation delivery** failure, distinct from the *stale fill* race. Both can exist in the same system. Controlled retries or durable events are needed for missed invalidations; at the same time, mechanisms preventing old loaders from writing back are still needed if business rules require them.

## 5. Define Consistency Requirements Before Choosing a Solution

"The cache must be consistent" can mean several things. Clarify the guarantee the business needs:

| Goal | What the application wants guaranteed | Design implication |
| --- | --- | --- |
| **Eventual consistency** | Stale values may appear temporarily but eventually converge to source | TTL, invalidation retries, staleness monitoring, and repair mechanisms |
| **Read-your-writes** | User who just wrote `V2` can read back `V2` within an interactive session | May use source reads, versioned reads/writes, or session handling |
| **Monotonic reads** | Once a user has seen a newer version, they do not see an older version | Attach versions to results and guard subsequent reads |
| **No stale fills after invalidation** | Loaders started before invalidation must not create valid entries in the subsequent generation | Needs generation/fencing, checked atomically with cache writes |
| **Global strong/linearizable reads** | After an update completes, every read started afterward sees a compliant version | Requires tight consistency protocols across DB, cache, and processes; simple cache-aside is insufficient |

For instance, a public news page cache may tolerate tens of seconds of staleness; access permissions or inventory data may require more authoritative verification. Do not trade away business safety merely to raise hit rate.

### Two Goals Often Confused

1. **Preventing cache from holding `V1` after invalidation:** requires controlling late cache write commands.
2. **Preventing a request from returning `V1` after the database moved to `V2`:** even if the PUT is skipped, Reader may **already hold `V1` in memory** and be about to return it to the client.

Solving goal (1) **does not automatically achieve** goal (2). If strong guarantees on responses are needed, the application may need to **reload upon detecting a version change**, or read directly from a source with suitable consistency guarantees.

## 6. Approach 1 — Generation/Epoch as a Fence Against Late Writes

A **generation**, also called an **epoch**, is a logical version number for a key or cache region. On each intentional invalidation, the generation increments. Every loading request remembers the generation at start; it may publish the value only if the generation **has not changed**.

Example:

```text
Initially: epoch(K) = 7, cache lacks K

R: records epoch = 7, starts loading V1
W: commits V2, increments epoch(K) from 7 -> 8, invalidates K
R: finishes loading V1, checks current epoch = 8
R: epoch changed => SKIP PUT V1

New request starting after invalidation:
  reads epoch = 8, loads corresponding data, publishes only into epoch 8
```

### 6.1. Pseudocode for a Local Cache

The following illustrates the **idea** inside a single process, not a complete Java API. `gate(K)` is a synchronization lock shared across all cache/version operations **for the same K**:

```text
read(K):
    lock(gate(K))
    hit = cache.getIfPresent(K)
    if hit exists:
        unlock(gate(K))
        return hit
    observedEpoch = epoch[K]
    unlock(gate(K))

    loaded = database.read(K)

    lock(gate(K))
    if epoch[K] == observedEpoch:
        cache.put(K, loaded)  // epoch check and PUT in the same synchronized block
    else:
        // result may be stale; DO NOT write cache
        markAsDiscarded()
    unlock(gate(K))

    // If fresh responses after invalidation must be guaranteed,
    // retry/verified read is needed instead of blindly returning loaded.

afterSuccessfulDatabaseCommit(K):
    lock(gate(K))
    epoch[K] = epoch[K] + 1
    cache.invalidate(K)
    unlock(gate(K))
```

**Core condition:** checking the epoch and writing the cache must happen in **the same mutual-exclusion block** as incrementing the epoch and invalidating. Doing `if (epoch == observed)` and then `PUT` without synchronization allows an invalidation to interleave between them, reintroducing the original bug (*time-of-check to time-of-use*).

**Example limitations:** the `gate(K)` lock and in-memory counter coordinate only **one process**. If App A and App B keep separate counters, A's generation does not protect a Redis write performed by B. Moreover, between database commit and the epoch-increment execution, a **time gap** still exists during which readers can see old data. Stronger response guarantees after commit require coordinating commit boundaries and versions at the authoritative source.

### 6.2. Using Generation for an Entire Region

Instead of `epoch(K)`, the system can manage `activeGeneration("products")`. Physical keys are structured as:

```text
products:v12:SKU-42
products:v12:SKU-99

After invalidation event:
products:v13:SKU-42
products:v13:SKU-99
```

A reader carrying `v12` writes only into the `v12` namespace. Readers already on `v13` no longer read it. This helps when **an entire result region** changes; however, you must ensure all replicas update their generation on time and plan cleanup of old keys. Having versions live in multiple places (processes, Redis, config) requires synchronization mechanisms, not just string prefix changes.

## 7. Approach 2 — Tag Data Versions and Accept Only Newer Values

Instead of only counting invalidations, each source record can carry a **monotonically increasing version** (e.g., a version number updated in the same database transaction):

```json
{
  "sku": "SKU-42",
  "price": 1690000,
  "version": 42
}
```

The cache stores both `value` and `version`. When a source load completes:

- If the cache holds version `42` and a slow request returns version `41`, do not overwrite with `41`.
- If the cache holds version `41` and a loader has version `42`, replace with the newer data after checking the condition.
- If the cache was just **wiped clean**, seeing "no entry" is **not enough** to conclude a version `41` result is valid. You must know the **minimum acceptable version** or an active invalidation marker (*tombstone/fence*).

This is easy to overlook. **Compare-and-set against the existing entry** blocks V1 from overwriting V2, yet does not block a stale fill when the cache is empty right after invalidation. Blocking both requires one of the mechanisms like Section 6's generation, a separately retained version watermark, or a read procedure verifying the source version.

### 7.1. Atomicity When Comparing and Writing

If two requests do:

```text
GET cache version
if loadedVersion >= cachedVersion:
    SET cache value
```

another request can update the cache **between GET and SET**. The version condition must be checked and updated **atomically within the data scope**—for instance, using `compute` / an appropriate local lock, transactions, conditional commands, or a Redis Lua script.

When using source versions, ensure versions are issued consistently; timestamps from clocks on different machines are not always reliable update orderings.

### 7.2. How Long Should a Tombstone/Fence Live?

If the cache deletes both the value and the version marker, an in-flight old request can repopulate stale data afterward. Markers must live long enough to guard against **loads that may still be in flight**, or versions must be checked with the authoritative source. Setting a 1-second TTL on a fence when loaders occasionally take 10 seconds causes protection to vanish when the fence expires.

With multi-process caches, also account for restarts, lost events, and metadata cleanup so stale versions are never inadvertently allowed back in.

## 8. Approach 3 — Coordinating Load and Invalidate per Key

With a single instance or local cache, operations can be synchronized per key:

- Reader grabs a **token/generation** before loading, then checks the token when preparing to publish.
- Writer updates source data and marks a clear invalidation milestone.
- Sections modifying cache and tokens share synchronization; never let check and PUT be interleaved.
- Readers detecting a change must keep stale results out of the cache and may reload if the consistency contract requires.

**Single-flight** (multiple requests for the same key sharing one load) cuts origin queries on misses, especially when TTLs expire or caches clear in bulk. Yet single-flight **does not protect against invalidation on its own**: that single loader can still return `V1` and write it back after Writer invalidated if generations aren't checked.

**Distributed locks** are not an automatic fix either. If a lock has a *lease* and the lock holder pauses too long, another holder can update data and then the old holder writes late. You need fencing tokens or version checks at write time, depending on the consistency level.

Holding a mutex across a lengthy database query can prevent some intra-process interleavings, yet raises latency, cuts concurrency, and does not scale cleanly across replicas. Usually keep synchronized critical sections **short** around version checks and publishing.

## 9. Approach 4 — Commit First, Emit Reliable Invalidation Afterward

For cache-aside, a helpful rule is **successfully change the data source first, then invalidate the cache**. However, after commit the network can drop or the process can crash before sending the invalidation event.

An operational solution is the **transactional outbox**:

```mermaid
flowchart LR
    A["Update request"] --> B["Database transaction"]
    B --> C["Write record V2"]
    B --> D["Write outbox event K/version"]
    C --> E["COMMIT in same transaction"]
    D --> E
    E --> F["Publisher reads outbox"]
    F --> G["Emit invalidation / generation"]
    G --> H["Caches receive and process event"]
```

Writing the record update and event intent in the **same database transaction** lets the system recover invalidation intent after a sender crash. Consumers must handle duplicate, out-of-order, and delayed events: using **versions or generations** helps discard stale events and block late commands.

Outbox **does not eliminate** the Section 3 stale fill race by itself. It raises the reliability of invalidation delivery, while version/generation fences guard against publishing old data after invalidation has been applied. For strong needs, combine both and define update completion boundaries.

### Is "Delayed Double Delete" Enough?

A trick sometimes mentioned is:

```text
1. Invalidate K
2. Update database and commit V2
3. Wait for some duration
4. Invalidate K a second time
```

The second delete can sweep away `V1` that a reader re-populated during the wait, making this a **probabilistic mitigation**. Yet if a reader loads very slowly and PUTs `V1` **after the second delete**, the bug still happens. Fixed wait durations cannot guarantee all old requests have finished, especially under timeouts, retries, GC pauses, or network glitches.

Thus do not treat *delayed double delete* as proof of strong consistency. If used, state the guarantee level explicitly and pair it with version controls where needed.

## 10. Applying to Caffeine

Caffeine is an in-process Java cache with APIs like `getIfPresent`, `get(K, mappingFunction)`, `put`, `invalidate`, and `asMap()`. Illustrative example:

```java
Cache<String, ProductDto> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .build();

String key = "SKU-42";
ProductDto value = products.getIfPresent(key);
if (value == null) {
    ProductDto loaded = repository.findBySku(key);
    products.put(key, loaded);
}

// Another thread may run:
products.invalidate(key);
```

This code is **intentionally simplified to highlight the race**: `repository.findBySku` can finish after `invalidate`. Adding `expireAfterWrite` only bounds how long the cache retains entries, without preventing stale fills.

### When Does `cache.get(key, loader)` Help?

Caffeine provides per-key compute/load mechanisms with certain synchronization guarantees; proper usage reduces multiple threads loading the same key. However, **do not infer from using a loader that the cache is atomically synchronized with database commits** or that every version prevents races with invalidations. Check the API's contract and test behavior under concurrent read/load/invalidate execution.

For a **single process**, you can use key-scoped structures and `asMap().compute(...)` or suitable synchronization to coordinate metadata and value updates; if maintaining two separate structures (a version map and the cache), ensure check + write shares synchronization with increment version + invalidate. **Thread-safe individual operations on `ConcurrentHashMap` are not enough** to make a multi-step sequence atomic.

Across multiple replicas, each Caffeine cache is an independent copy. You need invalidation/version propagation, or must accept a bounded staleness window. Local mutexes in App A do not coordinate requests in App B.

## 11. Applying to Redis

Redis often serves as a shared cache over the network. Under cache-aside:

```redis
# Normal cache read/write commands example:
GET product:SKU-42
SET product:SKU-42 "{\"price\":1590000,\"version\":41}" EX 120

# After database changed:
DEL product:SKU-42
```

Individual Redis commands execute atomically within command scope, yet the **sequence GET → database read → SET** is not an atomic transaction with the database and `DEL`. A slow source-read request can still execute `SET` after `DEL`.

### Using Key Generations with Redis

One idea:

```text
Read:
  epoch0 = Redis.GET(epochKey(K))
  value  = database.read(K)
  Redis.atomicIf(epochKey(K) == epoch0):
      SET cacheValue(K) = value

Invalidate:
  Redis.atomic:
      INCR epochKey(K)
      DEL cacheValue(K)
```

This is **pseudocode for atomicity**, not runnable Redis syntax. Comparing `epochKey` and `SET` must run in a single script/transaction or equivalent mechanism. `INCR` and `DEL` must share the same exclusion boundary. With Redis Cluster, keys involved in an atomic multi-key operation generally must sit in the **same hash slot**; you cannot arbitrarily write cross-shard scripts and assume cluster-wide atomicity.

**Correctness depends on epoch lifecycle:** if `epochKey` is deleted, hits TTL, or gets evicted while an old loader is running, a careless comparison can allow stale data to be written back. Define namespaces, fence lifetimes, restart reset behavior, and access controls—or switch to durable source versions.

### Is `WATCH` Alone Enough?

`WATCH` paired with `MULTI/EXEC` can perform conditional updates based on watched Redis keys changing. Yet the application still must design the **exact watched keys**, retry handling, consistency when keys expire, and the gap while the database is read outside Redis. It does not turn Redis and the database into one distributed transaction.

## 12. Applying to Spring Cache

Spring Cache provides declarative caching via `@Cacheable`, `@CachePut`, and `@CacheEvict`. Example:

```java
@Cacheable(cacheNames = "products", key = "#sku")
public ProductDto getProduct(String sku) {
    return repository.findBySku(sku);
}

@CacheEvict(cacheNames = "products", key = "#sku")
public void invalidateProduct(String sku) {
    // Invoked through the Spring cache interceptor.
}
```

A `getProduct` call follows **miss → execute method to read source → write result to cache**. If an update thread invokes `invalidateProduct` while the method is reading the source, stale data can reappear in cache depending on execution order and provider behavior.

Things to verify:

1. **`@Cacheable(sync = true)`** can ask the provider to synchronize concurrent loads for the same key, if supported. It mainly addresses **duplicate loads on miss**, not ordering against database commits and `@CacheEvict`.
2. **`@CacheEvict(beforeInvocation = false)`** defaults to evicting after the method completes successfully; this does not mean **after database commit** in all transaction configurations.
3. Proxy/interceptor mechanisms can be bypassed by self-invocation within the same bean under standard proxy settings.
4. The same cache region name may back onto **per-JVM Caffeine** or **shared Redis**; invalidation scope is determined by the `CacheManager` and provider.
5. **`@Transactional` and `@CacheEvict` do not automatically create an atomic transaction between database and cache.** If reliable post-commit invalidation is needed, design post-commit/outbox events and appropriate version barriers.

To strictly block stale fills, you may need a dedicated cache service layer managing generations or versions rather than expecting a single annotation to govern all concurrency between source and cache.

## 13. Choosing a Solution by Risk Level

| Scenario | Stale data tolerance | Design approach to consider |
| --- | --- | --- |
| Public catalog content pages | Tolerates tens of seconds stale | Cache-aside, fixed TTL, post-commit invalidation, staleness tracking |
| Displayed selling prices | Should curb stale prices, while source computes checkout | Data versions, reliable invalidation, re-verify price at critical transactions |
| Profile data just edited by user | Requires read-your-writes | Versioned or authoritative read routes, guard late cache fills |
| Access permissions | May require immediate effect | Check at authoritative source or proven consistent protocol; do not rely solely on TTL |
| Multi-tier distributed cache | Risks delayed events at each tier | Shared key generations/versions, recoverable event fan-out, per-tier verification |
| Expensive computation on static data | Reproducible and rarely changing | Single-flight to prevent stampede, TTL/invalidation when inputs change |

When requiring **never returning an older version after an acknowledged commit**, the design must precisely define that milestone, how versions are read from the source, how cross-writes are guarded, and how network partitions are handled. No simple combination of `DEL` and `TTL` provides this guarantee automatically.

## 14. Observing and Testing the Race

Races rarely surface in sequential tests. Deliberately introduce **pause points** in the source-loading flow to reproduce the interleaving:

```text
Setup:
    DB[K] = {value: V1, version: 41}
    cache.invalidate(K)

Thread R:
    cache MISS
    loaded = DB.read(K)       // V1, version 41
    pauseBeforeCachePut()     // pause here

Thread W:
    DB.updateAndCommit(K, V2, version 42)
    invalidateAndAdvanceFence(K)

Thread R:
    resume()
    attemptCachePut(loaded)

Assert:
    No cache entry V1 exists that is considered valid
    in the epoch/version published after the update.
```

If the system must also guarantee **response freshness**, verify Reader does not return `V1` within the committed scope; merely asserting the cache lacks `V1` is insufficient.

Test additional scenarios:

- **Multiple loaders:** R1 loads `V1` slowly, R2 loads `V2` fast; R1 finishes after R2.
- **Lost invalidation:** database commits yet fails to send event; consumer recovers via outbox.
- **Late or out-of-order invalidation:** version 42 arrives before version 41 event.
- **L1/L2:** deleting Redis while a replica's Caffeine cache retains the old version.
- **Timeout/GC pause:** loader holds an old token past fence metadata's TTL.
- **DB replica reads:** a lagging source replica serves an old version after primary commit; versions or read routing must account for replication lag.

### Metrics to Track

| Metric | What it reveals |
| --- | --- |
| `cache_stale_fill_rejected_total` | How often old loaders are blocked by fences/versions |
| `cache_version_regression_total` | Did any operation attempt to downgrade cache version? |
| `invalidation_lag_ms` | How long from source commit until caches receive invalidation? |
| `cache_served_stale_total` / `data_age_ms` | Is stale data served beyond business limits? |
| `cache_hit_rate` and `source_qps` | How race-prevention mechanisms affect cache efficiency |
| `cache_loader_inflight` / `load_duration_ms` | Are many slow loaders widening the race window? |
| `invalidation_failures_total` / `outbox_backlog` | Are update events being dropped or delayed? |
| `generation_mismatch_total` | Are replicas or cache tiers running on differing generations? |

**Do not measure only `DEL` success counts.** In this race, deletions can succeed 100% of the time while old values still return. Inspect **the versions stored and returned** after update milestones.

## 15. Misconceptions to Avoid

| Claim | Accurate understanding |
| --- | --- |
| "Invalidate after commit makes stale caches impossible." | A loader that already read `V1` before commit can still PUT after invalidation. |
| "A cache miss always reads the latest version." | Sources have replica lag or in-flight transactions; know your source read guarantees. |
| "A short TTL completely solves the race." | TTL only bounds lifetime per policy; it does not stop an old PUT. |
| "Comparing versions against the existing entry is enough." | If cache is empty after DEL, a fence/watermark or valid source version is needed. |
| "Checking epoch then doing PUT is safe." | Unless atomic with invalidation, an invalidate can slip in between. |
| "Single-flight prevents stale fills." | It coalesces duplicate loaders; the remaining loader can still carry `V1`. |
| "Using Redis means all Java replicas are invalidated." | Redis L2 does not automatically clear separate Caffeine L1s. |
| "Outbox solves every race." | Outbox protects event emission; you still need controls on publishing stale data. |
| "Skipping the stale PUT guarantees a fresh response." | The reader may still hold `V1` and return it to the client. |

## 16. Self-Check

**Question 1.** Reader reads `V1` from database, Writer commits `V2` and deletes cache, then Reader PUTs `V1`. Which operation brought the old value back? Did the invalidate necessarily fail?

**Question 2.** Why does switching from "delete before updating source" to "commit source then delete" still not eliminate all stale fills?

**Question 3.** Given `epoch(K) = 10`, Reader begins loading at epoch 10. Writer then raises epoch to 11. What must Reader do before PUT? If Reader must also return a response satisfying read-your-writes, what else must be considered?

**Question 4.** When the cache was just deleted, is checking `loadedVersion >= cachedVersion` alone enough to stop stale data from being written back? Why?

**Question 5.** Why do `@Cacheable(sync = true)` or a mutex only inside App A not guarantee consistency across all replicas?

**Question 6.** In Redis, can you run `GET epoch` then `SET value` as two separate commands and claim there are no races?

**Question 7.** What problem does outbox protect against, and why might the system still need generations or data versions?

**Suggested answers:**

1. The late PUT `V1` command; the invalidate could have succeeded properly at the time it ran.
2. A loader that read `V1` before commit can finish after invalidation and write it back.
3. It must not PUT into the new generation; if a fresh response is required, verify and potentially reload instead of returning `V1`.
4. Insufficient when there is no entry to compare against; retain a minimum version, tombstone, or another fence.
5. Single-flight or local locks do not control commit/invalidation order in other processes.
6. No; an invalidation can interleave between check and write. Check + write must be atomic within the same scope.
7. Outbox prevents losing post-commit invalidation intent; generation/version blocks old loaders from publishing after changes take effect.

When designing caches for **DATA_CACHING**, clarify **which source version a value came from**, **when invalidation occurs**, and **under what conditions a loader is allowed to write to the cache**. Controlling these three factors prevents deleting cache successfully only for stale data to reappear, while letting you measure and optimize latency, origin load, and capacity on solid ground.
