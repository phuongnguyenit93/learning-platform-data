# Eviction, Memory Limits, and How They Differ from Deleting Source Data

In a high-traffic NoSQL system, a **cache** is often placed in front of the primary database to reduce latency, cut read trips, lower query costs, and prevent overloading hot data partitions. The cache may be `Caffeine` inside the Java application, external Redis/Memcached, proxy memory, a client-side near-cache, or multiple tiers combined.

However, RAM is finite. When data exceeds the memory budget, the cache must choose what to keep and what to discard. Removing an entry this way is called **eviction**. A developer might observe key `product:SKU-42` vanish from Redis and assume the product was deleted from MongoDB or DynamoDB; in reality, if Redis holds only a regenerable copy, a cache miss simply causes the application to re-read from the source. Conversely, if **Redis itself holds authoritative data**, allowing an eviction policy to drop keys can cause real business data loss.

Consider a product read flow:

~~~text
Client
  |
  v
Java ProductService
  | 1. GET product:tenant-A:SKU-42
  v
Redis Cache  -- key evicted due to memory pressure --> MISS
  |
  | 2. A cache miss does not mean the product was deleted.
  v
NoSQL Source of Truth (Product Collection)
  | 3. Read authoritative Product.
  v
Java Service -- 4. Populate cache -- return result
~~~

In this model, eviction removes the **speedup benefit** and can increase database load, yet **never issues a delete command against the source product**. However, if a product is deleted in the database while the cache still holds an old copy, the application may keep displaying a deleted product. Therefore, distinguishing eviction, expiration, invalidation, and **deletion at the authoritative source** is foundational to sound design.

This lesson belongs to the **Data Caching** chapter of the **Database No SQL** module and analyzes entry retention/eviction policies, practical implications of memory limits, Redis and Java scenarios, cache-aside, write-through, write-behind, TTLs, invalidation, concurrency, sizing, monitoring, incidents, and testing.

> **Guiding principle:** Before configuring eviction, answer: **"If this cache is wiped completely, where can it be rebuilt from, and under what conditions?"** Without a safe answer, that storage tier may not be a pure cache.

## 1. Terminology Map: Eviction, Expiry, Invalidation, Delete

Phrases like "lost key," "clear cache," "expired," and "delete record" are often used interchangeably despite distinct semantics:

| Term | Trigger | Target affected | Does it delete source data? |
|---|---|---|---|
| **Eviction** | Memory pressure or admission/capacity policy | Cache entry | **No**, if source resides outside cache |
| **Expiration/expiry** | TTL, idle timeout, or validity rules | Cache entry or record depending on store | Depends on where TTL applies |
| **Invalidation** | App, event, version, or policy recognizes cached data is invalid | Cache entry, namespace, or tag | Usually does not delete source data |
| **Explicit cache deletion** | `DEL cache-key`, `cache.invalidate(key)` | Entry in cache | No, if operation only targets cache |
| **Source deletion** | Business action deletes original record | Authoritative database | **Yes** |
| **Logical deletion** | Update `deleted=true` or write tombstone | State at source | Alters record semantics |
| **Storage TTL deletion** | TTL feature of the source database itself | Record in source, per product semantics | **Potentially yes**, not cache eviction |
| **Process GC/OS reclaim** | JVM GC, OS memory pressure | Object memory or process | Not directly source deletion |

### 1.1. Same Verb "Delete," Two Different Targets

~~~text
cache.delete("product:SKU-42")
    => removes the acceleration copy.

productRepository.deleteById("SKU-42")
    => executes a business deletion at the source.
~~~

Two commands must never be treated as equivalent merely because both contain the word `delete`.

### 1.2. TTL Is Also a Per-Tier Contract

`SET cache-key value EX 300` sets a deadline inside the cache. It does **not** instruct the NoSQL source to delete the document after five minutes. If the source database has its own TTL field/index, that is a **separate mechanism** and can genuinely expire the source record.

### 1.3. A Cache Entry Can Be Dropped Even with Plenty of TTL Remaining

A key with a one-hour TTL can still be evicted after seconds due to memory pressure. **TTL sets a validity time bound, not a RAM residency guarantee.**

### 1.4. Reaching TTL Expiry Does Not Mean Immediate RAM Reclamation

Many systems use lazy/active expiration or async cleanup. An expired key may be treated as invalid on the read path before physical memory is fully reclaimed. Monitoring must separate logical expired entries from physical memory reclamation.

## 2. What Is "Source Data" and Who Is the Authority?

A typical architecture:

~~~mermaid
flowchart LR
    APP["Java Application"] --> LC["L1 In-process Cache"]
    LC --> RC["L2 Redis Cache"]
    RC --> ORIG["NoSQL Source of Truth"]
    ORIG --> CHANGE["CDC / Outbox Events"]
    CHANGE --> INVALIDATE["Invalidation / Refresh"]
    INVALIDATE --> RC
    INVALIDATE --> LC
~~~

The **source of truth** is where the application determines the official state of an entity and enforces business invariants. A cache usually holds a **regenerable copy** or derived computation from the source.

### 2.1. Role Is an Architectural Decision, Not a Property of the Product Name

- MongoDB can be the source of truth for products.
- Redis can be purely a cache for MongoDB.
- Redis can also serve as the authoritative source for a specific state if the application designs matching durability and failover.
- Memcached is typically an ephemeral cache, yet you must verify whether the system relies on it for non-reconstructible state.
- An in-process JVM cache vanishes on service restart; it should never be the sole holder of critical transactions.

Never apply "eviction never loses data" to a Redis deployment acting as the **sole holder of sessions, quotas, queues, or ledgers**.

### 2.2. Questions to Test Whether a Cache Is Disposable

1. If `FLUSHDB` or a JVM restart wipes every entry, can the system recover completely from the source?
2. Before warm-up completes, does the application serve accurate results or appropriate errors?
3. Do any entries hold write results not yet persisted to the source?
4. Is there non-recomputable state like payment tokens, one-time nonces, reservations, or quotas?
5. Does deduplication/idempotency metadata live solely in the cache?
6. If TTL/eviction drops an entry, does it forfeit proof confirming a committed transaction?

Any "cannot be rebuilt" answer warns that the cache holds **authoritative data or state needing a durable workflow**, requiring re-evaluation of memory limits and eviction policies.

### 2.3. Rebuildable Does Not Mean Cheap to Rebuild

A cached report computed from the database can be rebuilt accurately, yet recomputation cost may be huge. Aggressive eviction drives up CPU/DB load and worsens p99 latency. Correctness and economics both matter, though they are distinct questions.

### 2.4. Can Cache-Aside Serve When the Source Is Temporarily Unavailable?

On a Redis hit, stale data may be returned per policy; on a miss when the source is down, authoritative state cannot be "invented." Returning a stale cached view, another fallback, or `503` is a **deliberate per-use-case decision**, especially for inventory and access permissions.

## 3. Lifecycle of a Cache Entry

~~~mermaid
stateDiagram-v2
    [*] --> Absent
    Absent --> Present: Fill / write cache
    Present --> Present: Hit / refresh / update metadata
    Present --> Expired: TTL or idle timeout
    Present --> Evicted: Memory pressure / capacity policy
    Present --> Invalidated: Source changed / explicit invalidate
    Present --> Removed: Explicit cache delete
    Expired --> Absent
    Evicted --> Absent
    Invalidated --> Absent
    Removed --> Absent
    Absent --> Present: Future cache fill
~~~

In this diagram, **Absent** only means the cache currently holds no usable entry; it says nothing about the state of the source database.

### 3.1. Cache Hit

The application finds an entry matching the key and freshness policy. Technically, a cache hit does not prove the data is **fresh enough for the business** if invalidation lagged or TTL was too long.

### 3.2. Cache Miss

The application finds no usable entry. Possible causes:

- The key was never cached.
- Eviction.
- Expiry.
- Invalidation.
- Key changed due to schema/version/tenant.
- Cache node failover, restart, or flush.
- Misrouting, data migration, cold memory.

Never use a `miss` counter to infer **whether the source record exists**.

### 3.3. Cache Fill / Admission

After a miss, the app fetches from the source and decides whether to cache. **Not every read result should be cached**: a one-off scan can push hot entries out of memory.

### 3.4. A Newly Filled Entry Can Still Be Evicted Early

If the hot dataset exceeds capacity or an item is oversized, the cache thrashes continuously. A long TTL will not protect it.

## 4. Why Are Memory Limits Needed?

Cache RAM competes with many consumers:

- Stored values and keys themselves.
- Object headers, hash tables, TTL/LRU/LFU metadata.
- JVM heap, native/off-heap buffers, thread stacks, and GC overhead.
- Connection buffers, network output buffers, replication/persistence buffers.
- Allocator fragmentation, internal bookkeeping, temporary objects.
- OS and other processes on the same host/pod.

Running without limits risks **out-of-memory** errors, process kills, heavy swapping/paging, latency spikes, and availability failures.

### 4.1. Entry-Count Limits Differ from Byte Limits

`maximumSize(100_000)` bounds entry count per policy; it does not keep total memory small if individual values range from 1 KiB to 10 MiB.

`maximumWeight(...)` with a proper weigher reflects relative size, yet still does not necessarily match total heap RSS or native memory.

### 4.2. Memory Hard Limits Differ from Eviction Thresholds

A container has a 4 GiB RAM limit, yet Redis or a Java cache should use only **a fraction** of it. Leave headroom for peak memory, background operations, buffers, fragmentation, and co-located processes.

### 4.3. Rapid Cache Fills Can Destabilize the System

If 10,000 requests miss together and each loads a 2 MiB value, memory allocations can spike before eviction catches up. Use admission control, concurrency caps, bounded result sizes, and request coalescing.

### 4.4. RSS Differs from Logical Cache Size

After keys are removed, allocators may not immediately return all pages to the OS; `used_memory` and RSS do not shrink in lockstep. Never assume eviction "isn't working" from an RSS graph alone.

## 5. How Eviction Differs from Expiration, Invalidation, and Source Deletion

Trace a lifecycle:

~~~text
T0: Product SKU-A exists in the NoSQL source.
T1: Product is cached in Redis, TTL=1 hour.
T2: Redis runs low on RAM and evicts SKU-A after 5 minutes.
T3: GET SKU-A hits cache MISS, reads source again.
T4: Product is populated into Redis again.
T5: Admin deletes Product at source as a business action.
T6: Invalidation event removes SKU-A from Redis.
T7: GET SKU-A reads source and returns NOT_FOUND.
~~~

Both T2 and T5 can produce `GET redis-key -> nil`, yet only **T5** alters the underlying business state.

### 5.1. Eviction Is Not a Business Delete Event

When Redis evicts a key under LRU due to RAM pressure, it must **not** emit `ProductDeleted` to consumers. If consumers need product-deletion events, they must listen to source CDC/outbox or authoritative domain events.

### 5.2. Expired Cache Does Not Mean Expired Source

A token/session with TTLs in both cache and source needs a clear contract. Cache expiration may simply mean "recheck the source," whereas source expiration ends true validity. Do not merge the two deadlines just because fields share similar names.

### 5.3. Invalidation Is Not Record Deletion

After Product changes price, the app invalidates `product:SKU-A` so the next request fetches the new price. Nobody asked to delete Product from the database.

### 5.4. Source Deletion Does Not Automatically Clear All Caches

Deleting in the database while an invalidation event is lost leaves stale items in cache. For deletions to take effect reliably for users, design propagation and freshness guarantees rather than merely calling `DELETE source`.

## 6. Families of Eviction Policies

| Policy | Victim selection criterion | Pros | Risks / trade-offs |
|---|---|---|---|
| **LRU** (Least Recently Used) | Least recently accessed | Effective for temporal locality | Single scan can evict hot keys; metadata/cost |
| **LFU** (Least Frequently Used) | Lowest access frequency | Retains long-term popular keys | Historically popular items can linger without decay |
| **FIFO** | Oldest inserted evicted first | Easy to explain/implement | Ignores actual hotness |
| **Random** | Random selection | Simple overhead | Poor hit rate under high skew |
| **TTL-priority** | Prioritizes keys nearest expiration | Leverages expiration metadata | Short TTL does not always mean unimportant |
| **Cost-/weight-aware** | Weighs size, rebuild cost, benefit | Can optimize RAM per workload | Requires accurate cost estimation/tuning |
| **Admission + eviction** | Decides what is worth admitting, then picks victim | Better resistance to scan pollution | More complex than plain LRU |

### 6.1. Eviction Policies Are Heuristics

No single algorithm is optimal for every workload. Access patterns shift by time of day, tenant, query shape, and backfill jobs.

### 6.2. LRU vs. LFU: Example

~~~text
Key A is read 1,000 times daily, though not in the last 10 minutes.
Key B was just read once.
~~~

LRU may favor B for recency; LFU may favor A for frequency. For consistently best-selling items, LFU fits; for rapidly shifting trending data, use decay and admission strategies.

### 6.3. FIFO Is Vulnerable to Scan Pollution

A job scanning 1 million keys once can push previously cached hot keys out of memory; afterward, the application must warm up again. TTL and capacity alone do not cure missing admission control.

### 6.4. Measure "Good" by Miss Cost, Not Only Hit Ratio

A cache retaining 100 tiny, cheap keys can boast a high hit ratio while evicting one ultra-expensive query causes major latency and DB load spikes. Measure byte hit rate, origin requests, and **miss penalty** alongside hit ratio.

## 7. Redis `maxmemory` and Eviction Policies

Redis configures memory budgets via `maxmemory` and selects behavior via `maxmemory-policy`. Illustrative config:

~~~conf
maxmemory 2gb
maxmemory-policy allkeys-lfu
~~~

Or during operations on authorized instances:

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
~~~

> Exact configs, metric names, algorithmic details, and runtime mutability must be verified against your **specific Redis version, Redis-compatible implementation, managed service, and topology**. Do not assume example settings are defaults across every Redis service.

### 7.1. The `allkeys-*` Family

`allkeys-*` policies can select any key in Redis memory per algorithm, **including keys without a TTL**, depending on implementation. Suitable when Redis is dedicated to caching and every entry is safely expendable.

### 7.2. The `volatile-*` Family

`volatile-*` policies typically consider only keys with a TTL/expiry set. Keys without TTLs may be ineligible for eviction under policy. This is not absolute durability for non-TTL data: if only ineligible keys exist when hitting the memory limit, writes needing additional memory may be rejected.

### 7.3. `noeviction`

`noeviction` does not proactively evict keys to free memory above the limit; memory-allocating commands may return errors per Redis/API/version. It **does not turn Redis into lossless storage**: process crashes, failovers, persistence settings, external OOM kills, and operational errors still apply.

### 7.4. Memory Limits Are Throttling Boundaries, Not Always Total Physical RAM

Redis accounts for buffers and overhead differently when evaluating eviction. RSS can exceed `maxmemory` due to fragmentation and overhead. Leave headroom for the container/host and measure actual metrics.

## 8. Common Redis Policy Matrix

| `maxmemory-policy` | Eligible keys | Criterion |
|---|---|---|
| `noeviction` | Evicts no keys to make room | Rejects/fails memory-growing commands at limit |
| `allkeys-lru` | All keys | Prefers evicting least recently used keys |
| `allkeys-lfu` | All keys | Prefers evicting least frequently accessed keys via frequency tracking |
| `allkeys-random` | All keys | Random choice |
| `volatile-lru` | Keys with TTL | LRU among eligible set |
| `volatile-lfu` | Keys with TTL | LFU among eligible set |
| `volatile-random` | Keys with TTL | Random among eligible set |
| `volatile-ttl` | Keys with TTL | Prefers keys closest to expiration |

### 8.1. LRU/LFU in Redis Can Be Approximated

Do not assume Redis maintains an exact global LRU list across all keys. Many Redis versions use sampling/approximated metadata to bound overhead; check exact behavior and knobs per version.

### 8.2. LFU Includes Decay/Tuning

A key that was hot months ago should not stay pinned forever when no longer accessed. Redis LFU uses counters and decay per implementation; observe real workloads rather than treating raw counts as absolute truth.

### 8.3. `volatile-ttl` Does Not Mean Keys Are Dropped Only at TTL=0

Under memory pressure, a key with **positive remaining TTL** can still be evicted if chosen as victim. Having 15 minutes left on TTL does not guarantee 15 minutes of cache residency.

### 8.4. All `volatile-*` Policies Need Eligible Keys

If most keys lack TTLs or too few TTL keys exist under pressure, eviction cannot reclaim enough memory. Applications may see OOM-related command failures even when plenty of keys appear present.

### 8.5. Why Not Simply Pick `allkeys-lru` Everywhere?

If Redis stores both rebuildable caches and critical non-rebuildable state, `allkeys-lru` can evict the latter. **Mixing data classes with different durability requirements in one eviction domain** is an architectural hazard. Separate instances/roles or move durable state to an appropriate storage authority.

## 9. Eviction Must Never Act as a Source Deletion Mechanism

Suppose a Product backend uses MongoDB or DynamoDB as source and Redis as cache:

~~~text
DELETE cache key
    -> delete local cached copy
    -> no database mutation

DELETE product in source
    -> business state changes
    -> outbox/CDC invalidation propagates to caches
~~~

### 9.1. Never Emit Business Delete Events from Redis Key Eviction

Redis dropping a key under RAM pressure does not prove a product was deleted. Using eviction notifications to drive **business deletion** violates authority boundaries.

### 9.2. Keyspace Notifications Are Not a Durable Business Log

Redis offers keyspace/keyevent notifications depending on config and version, yet these must not be treated as a durable or exactly-once CDC log. If business deletion events are needed, emit them from the source/outbox.

### 9.3. A Full Cache Flush Is Not a Data Reset

`FLUSHDB`/`FLUSHALL` on a cache can cause a miss storm, yet must never erase source records. Never run these commands where Redis serves as a source of truth without understanding consequences and authorization.

### 9.4. Redis Can Be the Source

If an API creates session state solely in Redis with no other store, evicting a session key is **real state loss**, even with no MongoDB document to delete. Calling a variable "cache" does not protect data.

## 10. Cache TTL and Database TTL Are Two Distinct Mechanisms

Example:

~~~text
Redis Product cache TTL = 5 minutes.
NoSQL Product source retention = indefinite until business delete.
~~~

After five minutes, Product still exists in the source. Conversely:

~~~text
NoSQL Session source expiresAt = 2026-11-15T00:00:00Z.
Redis cache TTL = 30 minutes.
~~~

If the source expires the session yet the Redis cache still serves cached authorization, the system may accept an expired session.

### 10.1. Source TTL Can Genuinely Delete Data

In some NoSQL databases, source TTL causes records to disappear or be purged on a background schedule. Understand exact semantics: query visibility, purge timing, tombstones, backups, replication, and CDC.

### 10.2. Do Not Rely on TTL Cleanup as the Sole Security Gate

For sessions or tokens, **authentication paths must verify `expiresAt`/revocation policies**, even if a physical TTL daemon hasn't swept the item yet. A short cache TTL does not guarantee instant revocation either.

### 10.3. Expiration and Eviction Have Different Metrics

A cache shows rising `expired_keys` from short TTLs, while `evicted_keys` rises from capacity pressure. Conflating them leads to misdiagnosing a need for more RAM when TTLs are simply too short.

### 10.4. Expiry Tombstones and Stale Data

When the source uses TTLs/tombstones, lagging replicas or offline clients may hold records past expiration. Sync/repair must respect delete markers instead of resurrecting expired data after a cache miss triggers a read from a lagging replica.

## 11. Cache Invalidation When Source Data Changes

Eviction is an automated memory-policy decision. **Invalidation** is marking or removing a cached value because it no longer matches current source state:

~~~text
Source Product v7: price=100
Cache Product v7: price=100

Update source to v8: price=120
Invalidate cache Product v7
Next read fills Product v8
~~~

### 11.1. Invalidate-After-Commit

A pattern:

~~~text
1. Update authoritative DB successfully.
2. Invalidate affected cache key(s).
3. Future reads reload.
~~~

If invalidation fails, the cache stays stale. Transactional outbox/CDC and idempotent cache consumers improve reliability, yet propagation delay must still be understood.

### 11.2. Invalidate-Before-Write Has a Dangerous Window

Deleting the cache before the source commits allows a concurrent read to refill the old value, which then remains cached after commit. Invalidation ordering and version controls must be designed deliberately.

### 11.3. Cache-Aside Lacks Strong Read Guarantees by Default

Even after invalidation, a slow read can refill old state (see the race section below). For workflows requiring **read-your-writes or linearizable decisions**, bypass the cache or enforce a version-aware protocol.

### 11.4. Source Deletion Must Block Stale Refills

Source Product is deleted, yet an old client reading a lagging replica sees the old Product and refills the cache. Use authoritative reads, causal consistency, tombstones, or version checks when deletions must take effect promptly.

## 12. Cache-Aside: Eviction Is Normally a Recoverable Cache Miss

**Cache-aside / lazy loading**:

~~~mermaid
flowchart TD
    Q["Read Product"] --> C{"Cache hit?"}
    C -->|"Yes, usable"| HIT["Return cached view"]
    C -->|"No"| DB["Read authoritative NoSQL"]
    DB --> E{"Exists and cacheable?"}
    E -->|"Yes"| PUT["Fill cache with bounded TTL"]
    PUT --> RETURN["Return source value"]
    E -->|"No"| MISS["Return not-found / bounded negative cache"]
~~~

### 12.1. Source Data Must Be Independent

Eviction never alters the database. On a cache miss, reading the source must be permitted and sufficiently accurate.

### 12.2. Expensive Cache Misses

Evicting a hot key can unleash 50,000 source reads in seconds. Enforce request coalescing/single-flight, concurrency limits, and admission policies.

### 12.3. Do Not Cache Every Response

Never cache arbitrary errors, PII under public namespaces, or permission-dependent responses without identity/authorization scope.

### 12.4. Do Not Cache `Optional.empty` Without Policy TTLs

If the source returns not-found and the cache keeps that negative result too long, a newly created entity stays "missing" to users. Negative caching needs its own policy.

### 12.5. Do Not Invent Data When the Source Is Unreachable

On a cache miss when the source is unavailable, return `503`, policy-approved stale fallback, or pending—never fabricate a new Product from unverified old fragments.

## 13. Write-Through: Updating Source and Cache Under a Contract

In **write-through**, the app writes through a coordinating tier:

~~~text
Application write
    -> authoritative DB commit
    -> cache write or invalidate
    -> application response
~~~

A variant puts the cache layer as coordinator, yet guarantees depend precisely on where commits and ACKs happen.

### 13.1. Two Independent Writes Do Not Form a Transaction

DB commit succeeds, cache write fails: source is right while cache is stale or absent. Cache writes first, DB commit fails: cache holds unauthoritative state. Define **ordering, retries, and failure outcomes**.

### 13.2. Never Report Business Success Based Solely on Cache SET

When business rules require durable data, a Redis cache ACK does not substitute for a source DB ACK. Return `COMMITTED` only once the source meets its commit contract.

### 13.3. Invalidation Is Often Simpler Than Updating Cache

After a source write, invalidating so subsequent reads fetch fresh state avoids mapping multiple projections. Still, invalidation has races and delivery failures requiring freshness SLOs.

### 13.4. Cache Update Retries Should Be Idempotent

Writing a versioned value with TTL can be retried safely; sending a counter increment without a `commandId` can double-apply. Distinguish side effects from outcomes.

## 14. Write-Behind / Write-Back: Eviction Can Be Hazardous

**Write-behind** writes updates to a cache/queue first and persists to the source **asynchronously**.

~~~text
Application UPDATE
    -> Cache accepts dirty value
    -> App responds
    -> Background flusher writes NoSQL source later
~~~

If a dirty entry is evicted, the process crashes, or the queue is lost before source commit, **the source data never receives that update**.

### 14.1. Dirty vs. Clean Cache Entries

| State | Meaning | Freely evictable? |
|---|---|---|
| Clean | Copy reflects source at a known version | Yes, if source can rebuild it |
| Dirty/unflushed | Holds updates not yet durable at source | **No**, unless backed by a durable log/queue |
| Pending ambiguous | Unknown whether source committed | Needs reconciliation |
| Stale | Source moved ahead, cached value is old | Should invalidate/refresh per policy |

### 14.2. Safe Write-Behind Needs a Durable Buffer or Protocol

If the workload requires durability, use a durable write-ahead log/queue, idempotent command IDs, ordering, replay, backpressure, and crash tests. A Redis key with TTL cannot act as a durable transaction log by itself.

### 14.3. A Write-Behind ACK Does Not Mean Source Committed

APIs should distinguish `ACCEPTED/PENDING` from `COMMITTED` if only a durable queue accepted the write and the source hasn't persisted it yet. Do not disguise outcomes behind a method named `save()`.

### 14.4. Eviction Is Valid Only When Dirty Data Is Protected

A write-back cache may flush-before-evict or use a durable journal; when resources run out, it may **block/throttle writes** instead of dropping dirty entries. Mechanics vary by engine, yet invariants must be documented explicitly.

## 15. Multi-Tier Caches and Distinct Eviction Domains

A Java application may have:

~~~text
L1: Caffeine inside each JVM pod (e.g., ~100 MiB/pod max)
L2: Distributed Redis (e.g., multi-GiB total budget)
L3: CDN/edge cache for public assets
Origin: NoSQL source
~~~

### 15.1. Eviction at L1 Does Not Delete L2

When a JVM pod evicts a key from Caffeine, the next request can still hit Redis. It does not immediately hit the source.

### 15.2. Eviction at L2 Does Not Delete L1

Redis loses a key, yet a pod still holds a stale local copy. If invalidation events update Redis without reaching L1, pods serve inconsistent data.

### 15.3. Cache Memory Multiplies Across Replicas

100 MiB per pod × 20 pods equals up to ~2 GiB of cluster-wide entries/overhead, plus duplication. Local caches do not automatically share one global budget.

### 15.4. Near-Cache Consistency

Near-caches sometimes rely on event-based invalidation. Network partitions or subscriber disconnects leave stale entries behind. Require disconnect policies, versioned invalidations, epochs/resets, and TTL fallbacks.

### 15.5. Caches and Sources Have Different SLAs

Losing a cache node is recoverable from the source; losing source quorum requires stricter handling. Never use "the source is always read through the cache" to mask a source outage.

## 16. Memory Accounting: What Must Be Measured

Suppose:

~~~text
Logical entries:
    key bytes + value bytes

Additional:
    object/hashtable metadata
    expiration metadata
    LRU/LFU bookkeeping
    allocator fragmentation
    per-client/replication/persistence buffers
    framework/JVM overhead
~~~

A cache with 1 million 600-byte JSON strings **never uses just 600 MB of RAM**; keys and overhead add substantially.

### 16.1. Simple Estimation

\[
M_{\text{logical}} \approx \sum_{k=1}^{N}
(S_{\text{key},k}+S_{\text{value},k}+S_{\text{metadata},k}).
\]

For 1,000,000 entries, assuming averages:

~~~text
Key       = 60 bytes
Value     = 600 bytes
Metadata  = 140 bytes (hypothetical sampled estimate)
---------------------------------
Total     = 800 bytes

1,000,000 x 800 = 800,000,000 bytes ≈ 800 MB decimal.
~~~

This is an **illustrative calculation**, not a fixed Redis specification. Actual overhead depends on data structures, allocators, encodings, key distributions, version, and workload.

### 16.2. Replication Overhead

If the same keys live on two replicas, memory is consumed across both nodes. If sharded, each shard holds a subset and replicas duplicate separately; never multiply by an arbitrary factor without knowing the topology.

### 16.3. Fragmentation and RSS

`used_memory_rss` can exceed logical memory due to allocator and OS behavior. Temporary allocations, snapshots, forks, and copy-on-write also need headroom. Never size a cache to 100% of physical/container RAM.

### 16.4. Java Heap vs. Off-Heap

Caffeine typically stores objects on the Java heap, while frameworks, compression, buffers, and Netty/native allocations add off-heap footprint. `maximumSize` does not bound total process memory. Measure heap histograms, GC, RSS, and per-entry bytes.

### 16.5. P95/P99 Entry Sizes Matter

If 99% of entries are 1 KiB while 1% are 5 MiB, a low average hides memory spike risks. Consider capping value sizes and refusing oversized entries.

## 17. Byte Limits vs. Entry-Count Limits

### 17.1. `maximumSize`

A local cache capped at 50,000 entries works if values are similarly sized; if sizes vary widely, counts do not reflect memory pressure.

### 17.2. `maximumWeight`

Libraries like Caffeine can use a weigher to estimate entry cost. For example, a 1 KiB entry weighs 1, and a 1 MiB entry weighs 1024. Define consistent units and caps.

### 17.3. Estimated Weight Is Not Real-Time Heap Accounting

Weighers are typically evaluated on insert/update; if a mutable collection value grows afterward unnoticed by the cache, weights become inaccurate. Use immutable values or re-put entries to keep weights accurate.

### 17.4. Don't Let One Item Dominate the Cache

A 100 MiB report in a 128 MiB cache can evict nearly every hot key. Admission policies or max cacheable entry sizes stop one-off workloads from polluting the cache.

### 17.5. Admission and Eviction Are Two Distinct Decisions

**Admission:** should a new item enter the cache? **Eviction:** if space is needed, which item leaves? TinyLFU/Window TinyLFU and similar admission models protect the working set from scan pollution, yet must be tested on real workloads.

## 18. LRU, LFU, and TinyLFU from a Workload Perspective

### 18.1. LRU Fits When Recent Use Predicts Near-Future Use

A user opening product details may reopen them soon; LRU captures temporal locality. However, a sequential batch scan makes one-time items appear newer than long-standing hot keys.

### 18.2. LFU Fits Clear Long-Term Popularity

A catalog has a core set of best-selling SKUs. LFU retains them despite occasional rare queries. Decay is essential so stale history does not lock memory forever.

### 18.3. TinyLFU Focuses on Frequency Estimation for Admission

Idea: estimate a candidate's access frequency against the eviction victim's to decide whether the candidate deserves space. Exact structures vary by implementation; **do not equate TinyLFU with a simple LRU list**.

### 18.4. TTL Is a Freshness Policy, Not a Popularity Policy

A perpetually hot config item with TTL=10s continuously expires and refills; adding memory will not reduce TTL-driven origin reads. Conversely, a long TTL does not shield an unused key from eviction.

### 18.5. Choose Policies via Replay/Simulation

With recorded access traces, replay different policies and capacities to estimate hit ratio, byte hit ratio, miss cost, and tail latency. "LFU always beats LRU" is not a law.

## 19. Cache Thrashing and the Working Set

The **working set** is the data accessed frequently enough within a meaningful time window. If the working set exceeds the memory budget, the cache continuously loads and evicts the same entries.

Example:

~~~text
Hot working set: 5 GiB.
Usable cache capacity: 2 GiB.

Requests shift across many hot keys.
=> repeated misses, origin reads, eviction spikes.
~~~

### 19.1. Signs of Thrashing

- `evicted_keys` climbs rapidly.
- Miss rate and origin QPS rise together.
- p95/p99 latency degrades even while cache memory stays full.
- Source database CPU and network usage climb.
- Warm-up/recovery drags out after failovers.

### 19.2. Adding RAM Is Not Always Enough

If a single job reads 100 million keys once and never again, adding RAM may only make the scan polluter bigger. Use admission control, cache bypass for batch jobs, or separate cache pools per workload.

### 19.3. Isolate Hot and Cold Workloads

An analytics exporter can ruin an online API's LRU. Use separate cache namespaces/pools or isolated memory budgets and policies for online reads vs. analytics.

### 19.4. Define Cacheability per Query

Queries with unstable filters/sorts and huge results may not be worth caching. Caches should serve patterns with clear locality and reuse, not dump arbitrary responses.

## 20. Cache Stampedes After Eviction or Expiry

A very hot product is evicted at T0. 5,000 requests arrive in the next second:

~~~text
All requests see MISS.
All requests query NoSQL source.
Origin overloads.
Timeouts trigger retries.
More requests pile up.
~~~

Evicting one small key can trigger a **source dependency outage** if unprotected.

### 20.1. Single-Flight / Request Coalescing

Within a single process, only one caller loads a key from the source while others wait for its result (with timeouts/budgets). Across multiple pods, local coalescing does not stop concurrent fills per pod; bounded distributed locks/leases or staggered TTLs may be needed.

### 20.2. Jitter TTL

If millions of keys are written together with TTL=300s, they can expire together. Add jitter within allowed freshness bounds to spread misses out.

### 20.3. Stale-While-Revalidate

For data permitting staleness, return the cached copy within the stale window and refresh asynchronously. Never use for permissions, balances, or business state requiring authoritative reads unless explicitly allowed by contract.

### 20.4. Rate Limit Origin Loads

Cap concurrent cache misses hitting the database to protect the source. Beyond budget, fall back, serve allowed stale, or return 503 per policy—never build an unbounded queue inside the JVM.

### 20.5. Selective Prewarming

Preloading hot keys after deploy/failover cuts cold starts, yet can also cause thundering herds and evict other keys. Prewarm top-K selectively under concurrency and cost budgets.

## 21. Negative Caching and Source Deletion

A negative cache stores **not found** results, e.g.:

~~~text
product:T1:SKU-NEW -> NOT_FOUND, TTL 10 seconds
~~~

This reduces load from requests probing non-existent IDs.

### 21.1. Why Negative Caches Need Shorter/Distinct TTLs

A new Product may be created right after a negative result is cached. Keeping `NOT_FOUND` for an hour hides the new product even after source commit. Short TTLs and on-create invalidation reduce that risk.

### 21.2. Negative Caches Need Authorization Scope

`NOT_FOUND` may be returned to hide the existence of another tenant's resource. Never reuse a negative cached result across principals or tenants when security/visibility policies differ.

### 21.3. Never Cache Network Errors as `NOT_FOUND`

If NoSQL times out, the application does not know whether the Product exists. Caching `NOT_FOUND` when the source is `UNAVAILABLE` turns a transient infra blip into persistent wrong data.

### 21.4. Deleted vs. Temporarily Absent

After source deletion, negative caching may fit, yet restoring/recreating the same ID needs a generation/version to distinguish old and new entities. A 404 from an eventual index does not prove the source deleted the record.

## 22. Race Condition: Stale Data Refilled After Invalidation

A common cache-aside bug:

~~~text
T1: Reader R hits cache miss.
T2: R reads database Product version 7.
T3: Writer W updates Product to version 8.
T4: W invalidates cache key.
T5: R (running slow) SETs cache = version 7.
T6: Subsequent readers hit version 7.
~~~

This is a **stale repopulation race**. Saying "write DB then delete cache" **does not guarantee** all subsequent reads see v8.

### 22.1. TTL Bounds Staleness Duration, Not the Race

If cached v7 has a 30-second TTL, it can linger up to nearly that window per policy. Acceptable for catalogs, unacceptable for balances or permissions requiring immediate effect.

### 22.2. Version-Aware Fills

Attach a revision/source version to every cached value. Allow fills only if they do not overwrite a higher version or newer marker per protocol. Note that if the cache can evict the **version marker** itself, monotonicity guarantees relying solely on the cache collapse.

### 22.3. Versioned / Generation Keys

Pattern:

~~~text
product:T1:SKU-A:v8 -> cached value v8
~~~

When the source version increments, the read route needs the current authoritative version or a trusted generation token to select the key; if the "latest pointer" is itself cached eventually, stale pointers still happen. Versioned keys do not automatically solve every strong-consistency requirement.

### 22.4. Bypass Cache for Strong Decisions When Necessary

To confirm inventory, update payments, or check authorization, the source/transaction authority must enforce invariants. Cache can supply UI hints, never final proof.

### 22.5. Invalidation Event Ordering

CDC events `v7`, `v8` can arrive out of order in some pipelines. Applying `v7` after `v8` downgrades the cache. Preserve sequences/revisions, idempotent handlers, and ordering scopes per source protocol.

## 23. Cached Data Model with Version and Timestamps

An envelope:

~~~json
{
  "entity": {
    "tenantId": "T1",
    "sku": "SKU-A",
    "name": "Notebook",
    "displayPriceMinor": 125000
  },
  "sourceVersion": 42,
  "cachedAt": "2026-11-14T10:00:00Z",
  "expiresAt": "2026-11-14T10:05:00Z",
  "schemaVersion": 3
}
~~~

### 23.1. Source Version Differs from Cache TTL

Version identifies state/ordering; TTL defines freshness/residency bounds. Version 42 can be evicted before expiration; version 41 can remain unexpired yet stale.

### 23.2. `cachedAt` Does Not Prove the Latest Source Version

A lagging follower can return version 41 at 10:01 even though the leader committed 42 at 10:00. `cachedAt=10:01` does not make payload 41 newer.

### 23.3. `schemaVersion` Does Not Replace `entityVersion`

`schemaVersion=3` describes the cache entry encoding; `sourceVersion=42` identifies state revision. They serve two distinct purposes.

### 23.4. Payloads Must Be Validated

Never let user-controlled fields inside cached JSON bypass validation or authorization. Cached data can be corrupted, schema-outdated, or stale relative to current permissions.

### 23.5. Cache Encoding During Multi-Version Java Rollouts

During rolling deployments, older pods may fail to decode values written by newer pods. Use schema versions, compatible serializers, or versioned cache key namespaces to avoid corruption and retry storms.

## 24. Java with Caffeine: Local Cache Bounded by Entries and TTL

An illustrative Java example using Caffeine (requires compatible dependency and version):

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

import java.time.Duration;
import java.util.Optional;

public record ProductView(
    String tenantId,
    String sku,
    String name,
    long priceMinor,
    long sourceVersion
) {}

public interface ProductSource {
    Optional<ProductView> findAuthoritative(
        String tenantId, String sku
    );
}

public final class ProductLocalCache {
    private final ProductSource source;

    private final Cache<String, Optional<ProductView>> cache =
        Caffeine.newBuilder()
            .maximumSize(50_000)
            .expireAfterWrite(Duration.ofMinutes(3))
            .recordStats()
            .build();

    public ProductLocalCache(ProductSource source) {
        this.source = source;
    }

    public Optional<ProductView> get(String tenantId, String sku) {
        String key = tenantId + "|" + sku;
        return cache.get(
            key,
            ignored -> source.findAuthoritative(tenantId, sku)
        );
    }

    public void invalidate(String tenantId, String sku) {
        cache.invalidate(tenantId + "|" + sku);
    }

    public String metrics() {
        return cache.stats().toString();
    }
}
~~~

### 24.1. What This Example Guarantees

Caffeine holds a set of entries bounded by `maximumSize`; entries use `expireAfterWrite` and can be evicted by capacity. After eviction, `get` invokes `source.findAuthoritative` again.

### 24.2. What This Example Does Not Yet Guarantee

- Does not authenticate/authorize the tenant from a trusted context.
- Does not completely prevent stale refill/invalidation races.
- Negative result `Optional.empty()` is cached with the same 3-minute TTL, which may be too long.
- No per-key deadlines, circuit breakers, or backpressure.
- `maximumSize` does not bound actual bytes.
- No invalidation broadcast across JVM pods.

### 24.3. Avoid Mutable Shared Objects

If a cached object is mutable and callers modify it directly, concurrent requests observe each other's changes. A `record` with immutable fields is a good start; for nested lists/maps, use immutable copies or deep copies where needed.

### 24.4. Do Not Infer Permanent Absence from `Optional.empty()`

Here, negative results need proper TTLs and invalidations. Production designs may use a separate short-TTL cache for misses, or skip caching misses when entities are created frequently.

## 25. Java Caffeine: Bounding by Weight

An application caches report results of varying sizes. Use `maximumWeight` and a `weigher` to estimate entry cost:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public record CachedBytes(byte[] data) {
    public CachedBytes {
        data = data.clone();
    }
    @Override public byte[] data() {
        return data.clone();
    }
    public int estimatedSize() { return data.length; }
}

Cache<String, CachedBytes> byteCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, CachedBytes value) -> {
        // Weight units approximated as bytes; clamp to valid int.
        long estimated = 64L + 2L * key.length()
            + value.estimatedSize();
        return (int) Math.min(Integer.MAX_VALUE, estimated);
    })
    .expireAfterAccess(Duration.ofMinutes(10))
    .recordStats()
    .build();
~~~

### 25.1. Weight Is Only an Estimate

64 bytes overhead plus 2 bytes/char here is an illustrative formula; it does not mirror every JVM encoding or object layout. Real testing needs heap/RSS sampling.

### 25.2. Never Leave Values Mutable Outside the Cache

`CachedBytes` clones arrays on construction and read so callers cannot grow or mutate data after weight evaluation. Apply similar immutability rules to nested objects.

### 25.3. `expireAfterAccess` Differs from `expireAfterWrite`

Expire-after-access extends lifetime on reads, fitting session-like caches with valid policies. Expire-after-write does not extend on hits, fitting caches needing periodic source re-verification.

### 25.4. Size and TTL Apply Together

Entries can expire from idle timeouts or be evicted for exceeding weight. Use metrics to separate the two causes; never assume a timeout replaces capacity bounds.

### 25.5. Heap Headroom Is Still Required

`maximumWeight=64 MiB` under this estimate does not fully capture Java object/metadata/internal overhead. Never set it equal to the container memory limit.

## 26. Java Redis Cache-Aside: Decoupling the Cache Client from the Source

Keep repositories independent of the Redis SDK:

~~~java
import java.time.Duration;
import java.util.Optional;

public interface CacheClient {
    Optional<String> get(String key);
    void set(String key, String json, Duration ttl);
    void delete(String key);
}

public interface ProductRepository {
    Optional<ProductView> getFromSource(
        String tenantId, String sku
    );
}

public interface ProductJsonCodec {
    String encode(ProductView view);
    ProductView decode(String json);
}

public final class RedisBackedProductRead {
    private final CacheClient cache;
    private final ProductRepository source;
    private final ProductJsonCodec codec;
    private final Duration ttl = Duration.ofMinutes(2);

    public RedisBackedProductRead(
        CacheClient cache,
        ProductRepository source,
        ProductJsonCodec codec
    ) {
        this.cache = cache;
        this.source = source;
        this.codec = codec;
    }

    public Optional<ProductView> read(String tenantId, String sku) {
        String key = "product:" + tenantId + ":" + sku;
        Optional<String> cached = cache.get(key);
        if (cached.isPresent()) {
            return Optional.of(codec.decode(cached.get()));
        }

        Optional<ProductView> fromSource =
            source.getFromSource(tenantId, sku);
        fromSource.ifPresent(product ->
            cache.set(key, codec.encode(product), ttl)
        );
        return fromSource;
    }
}
~~~

### 26.1. Do Not Treat This Example as Production-Complete

This snippet omits cache-unavailable handling, stampedes, stale repopulation races, authentication/authorization, negative caching, tenant key escaping, dual writes, timeouts, and version-aware cache fills.

### 26.2. Cache Failures Must Not Default to Source Deletion

If `cache.get` times out, the service can bypass the cache and read the source per policy; never return `NOT_FOUND`. If `cache.set` fails after a source read, return the source data without treating the record as lost.

### 26.3. Secure Key Encoding

In the example, direct string concatenation is only for readability. Production requires collision-free/delimiter-safe encoding of `tenantId`/`SKU`, tenant verification, and protection of sensitive data.

### 26.4. Codec Schema Versioning

Cache entries should carry versioned encodings when multiple Java releases share Redis. Never let an old deserializer misread a new entry and write it back to the source.

### 26.5. Commands Do Not Belong Inside the Cache Helper

Product edits must go through an authoritative write service enforcing domain validation, versions, and CAS. Post-commit, emit invalidation/update events per policy rather than calling `cache.set` and pretending the source changed.

## 27. Redis CLI: Configuration and Live Observation

The following commands are illustrative for development or authorized environments:

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
DBSIZE
MEMORY STATS
MEMORY USAGE product:T1:SKU-A
TTL product:T1:SKU-A
PTTL product:T1:SKU-A
~~~

### 27.1. `TTL`

Remaining key lifetime in seconds in Redis if an expiry is set. Special negative values indicate missing keys or keys without expiry; check exact Redis version/API semantics. `TTL` does not measure the risk of early eviction.

### 27.2. `MEMORY USAGE`

Estimates bytes used by Redis for key and value per API/encoding; complex objects have sampling/specific behavior. Do not infer this equals total RSS or all instance buffers.

### 27.3. `INFO stats`

Counters like `evicted_keys`, `expired_keys`, `keyspace_hits`, and `keyspace_misses` aid diagnostics. Counters are typically cumulative since instance start/reset; track **rates over time**, not isolated absolute totals.

### 27.4. `INFO memory`

Common metrics include `used_memory`, `used_memory_rss`, `maxmemory`, fragmentation, and version-specific buffers. Read multiple indicators together.

### 27.5. `CONFIG SET` Is an Operational Change

Changing `maxmemory` or eviction policy in production requires reviewing memory headroom, workloads, security permissions, config persistence, and managed-service constraints. Never run `FLUSHALL`, `CONFIG SET`, or stress fills on live data just for learning.

## 28. Why `noeviction` Does Not Mean Durable Storage

An app configures Redis as a store:

~~~text
maxmemory-policy noeviction
append-only persistence configured
replication enabled
~~~

It sounds "lossless," yet:

1. Memory limits can cause writes to fail.
2. Process/host crashes can occur before data is durable under policy.
3. Replica promotion under async replication can drop acknowledged writes depending on config.
4. AOF/RDB persistence retention has concrete failure windows and recovery semantics.
5. Backups, disk space, corruption, human error, and failover require separate planning.

### 28.1. Eviction Policy Differs from Persistence Policy

`allkeys-lru` or `noeviction` governs behavior under memory pressure. AOF/RDB and replication govern aspects of durability and recovery. Neither replaces the other.

### 28.2. `noeviction` Fits When Arbitrary Key Drops Are Unacceptable

Even then, the application must handle memory pressure via backpressure, rejections, or scaling while maintaining backups, replication, and persistence if source data must survive crashes.

### 28.3. TTL on a Source of Truth Is a Deletion Policy

If Redis is the sole source for sessions, using `EXPIRE` to expire sessions is a business decision. It must not be dismissed as "harmless because it's just clearing cache."

### 28.4. When Should State Move to Another Durable Store?

If keys store inventory reservations, monetary ledgers, un-replayed commands, or idempotency records that must outlive cache windows, use a durable database, ledger, or queue with matching transaction/conditional semantics.

## 29. JVM Memory Limits: OOM and GC

An app uses `ConcurrentHashMap<String, Product>` as an unbounded cache:

~~~java
private final java.util.concurrent.ConcurrentHashMap<String, Object>
    unbounded = new java.util.concurrent.ConcurrentHashMap<>();
~~~

As keys accumulate, the heap expands until GC thrashes or throws `OutOfMemoryError`.

### 29.1. Do Not Call an Unbounded `HashMap` a Safe Cache

A "temporary" map lacking TTL or `maximumSize` becomes an operational memory leak.

### 29.2. `WeakReference` Does Not Replace Eviction Policies

Weak references follow GC reachability, offering poor control over hit rates or stable capacity. They do not substitute for admission, eviction, and freshness policies.

### 29.3. `SoftReference` Is Not a Memory Management Promise Either

Reclamation depends on JVM/heap/GC heuristics and is unsuitable for guaranteeing residency or lifetimes of business data.

### 29.4. GC Pressure Can Outweigh DB Latency Savings

An oversized heap cache keeps many long-lived objects, increasing pause times and CPU and hurting p99 despite high hit ratios. Monitor GC, heap usage, and allocation rates alongside source QPS.

### 29.5. One Local Cache per Pod

Scaling a service from 5 to 50 pods multiplies total cache memory and can lower per-pod hit ratios as traffic splits. Keep L1 bounded per pod; a shared L2 can cut duplicate warming depending on workload.

## 30. When Memory Runs Out: What Will the System Do?

### 30.1. Cache with Eviction

To admit a new entry, the cache evicts a lower-priority entry. The system stays up while miss ratio and origin load rise.

### 30.2. Cache with `noeviction`

Memory-allocating operations fail. The application must handle errors, backpressure, and SLOs rather than treating failures as `key not found`.

### 30.3. In-Process Cache Sharing App Memory

Before eviction policies catch up, allocation spikes can trigger GC storms or OOM kills. Memory limits and request concurrency controls operate at distinct layers.

### 30.4. Dirty Write-Back Queues

Never free unpersisted dirty state by quietly evicting it. Flush it, spill to a durable queue, or reject incoming writes.

### 30.5. Cache Down While Source Is Up

If the use case allows, bypass the cache and query the origin with rate limits. Prevent all traffic from slamming the source together: prepare circuit breakers, admission controls, and degradation policies.

## 31. Classifying Cache Failures Properly

| Scenario | Meaning | Action |
|---|---|---|
| Cache `MISS` | No usable entry present | Read source if permitted |
| Cache `EXPIRED` | Entry exceeded TTL | Revalidate/refill |
| Cache `EVICTED` | Entry removed due to capacity/policy | Treat as miss; inspect memory pressure |
| Redis `OOM`/write rejected | Cache refuses writes | Skip fill or apply backpressure per role |
| Cache connection timeout | Cache unavailable | Fallback/circuit breaker; do not infer source not-found |
| Source `NOT_FOUND` | Authoritative absence per read contract | Return not-found; bounded negative cache |
| Source `UNAVAILABLE` | Cannot verify source | Return unavailable or policy-approved stale |
| Source version conflict | Conditional write failed | Re-read/evaluate business logic |
| Source commit outcome unknown | ACK lost | Reconcile by stable `commandId`; never blindly retry mutations |

### 31.1. A Cache Miss Is Not a Business Exception

An application treating `cache.get == null` as `ProductNotFound` couples correctness directly to Redis RAM capacity.

### 31.2. Cache Write Rejections Can Be Ignored for Pure Caches

If a source DB read succeeded and cache `SET` failed due to memory, the application can still return the source value while emitting metrics/alerts. When Redis is the source, that same error cannot be ignored.

### 31.3. Scoped Circuit Breakers

Temporarily disabling a flapping cache cuts retries yet raises source load; enforce origin concurrency limits and monitoring.

### 31.4. Retries Do Not Fix Chronic Memory Exhaustion

A Redis instance pinned at `maxmemory` under `noeviction` will not gain RAM because a client retries 100 times. Trim data, adjust policies, scale capacity, or revise the data model.

## 32. Monitoring Hit Ratio Alongside Miss Penalty

For a cache layer:

\[
\text{HitRatio}=\frac{\text{Hits}}{\text{Hits}+\text{Misses}}.
\]

Suppose 100,000 requests yield 92,000 cache hits:

~~~text
Hit ratio = 92%.
Misses = 8,000 source lookups (excluding negative-cache and special paths).
~~~

### 32.1. A High Hit Ratio Can Still Be Bad

The 8% misses may concentrate on ultra-expensive queries, degrading p99 latency and DB load. Track miss cost, origin QPS, byte hit ratio, and per-tenant/query-class cost.

### 32.2. A Low Hit Ratio Is Not Always Useless

If the cache mainly holds a few extremely expensive computations, saving even a handful of recomputations pays off. Evaluate real cost-benefit instead of chasing a vanity percentage.

### 32.3. Measure End-to-End Latency

Cache hit = 1 ms, source = 50 ms; if a miss storm pushes the source to 500 ms, user-facing p99 can be far worse than planned. Track end-to-end SLOs.

### 32.4. Separate L1 and L2

An L1 miss followed by an L2 hit does not trigger an origin read. Never sum misses across every layer and mistake the total for database QPS.

### 32.5. Eviction Counters Do Not Reveal Which Keys Were Evicted

To diagnose thrashing workloads, inspect keyspaces/key sizes, hot keys, top commands, sampled memory usage, and safe per-tenant metrics rather than reading total `evicted_keys` alone.

## 33. Monitoring and Alerting

| Metric group | Examples | What it detects |
|---|---|---|
| Capacity | Used memory, maxmemory, headroom | Approaching thresholds |
| RSS/fragmentation | RSS, allocator fragmentation | Memory pressure beyond logical keys |
| Eviction | Evictions/s, victim patterns | Working set exceeds capacity or poor policy fit |
| Expiration | Expired keys/s, TTL distribution | Overly short TTLs, expiry waves |
| Hits/misses | Hit ratio, origin reads | Cache effectiveness |
| Origin impact | DB QPS, latency, throttling | Miss storms hurting source |
| Value sizes | p50/p95/p99 entry bytes | Outliers consuming RAM |
| Churn | Key inserts/deletes/s | Cache thrashing |
| Contention | In-flight fills, coalescing waiters | Stampedes |
| Read freshness | Stale age, version mismatches | Invalidation lag |
| Memory failures | OOM/write rejections | `noeviction` or full capacity |
| Replication/failover | Replica lag, restarts | Cold caches / memory duplication |
| Java | Heap/RSS, GC pause, allocation rate | In-process cache overhead |
| Business | Missing products vs. source not-found | Semantic errors |

### 33.1. Rates Matter More Than Cumulative Totals

`evicted_keys=1,000,000` since Redis startup does not tell you whether an incident is happening right now. Watch per-minute deltas alongside source QPS and memory usage.

### 33.2. Separate Keyspaces / Tenants

If one large tenant causes 90% of cache churn, a global alert hides the culprit. Use tenant/tier-group metrics with bounded cardinality. Never attach raw PII or all entity IDs as time-series labels.

### 33.3. Alert on User Impact

Rising evictions with healthy p99 and spare origin capacity may be normal cache behavior. Evictions paired with origin throttling, 5xx errors, and pending queries are urgent signals.

### 33.4. Cache Health Is Not Data Health

Redis being healthy while the source deleted a Product yet the cache keeps returning the stale Product is a correctness failure. Test and measure version/freshness, not just cache uptime.

## 34. Case Study: Product Catalog Prices Changing at Peak Load

An e-commerce application has:

~~~text
Source: NoSQL Products
Cache: Redis allkeys-lfu, TTL 5 minutes
Use case: Product detail, thousands reads/second
~~~

### 34.1. Eviction of a Hot SKU

An analytics scan pressures cache RAM and `SKU-A` is evicted. Subsequent requests for `SKU-A` miss and reload from the source. **The product was not deleted.**

### 34.2. Price Changes

A writer updates price v7→v8 in the database and emits an outbox invalidation event. If invalidation lags, the cache can return price v7 during the TTL window. Display screens may tolerate bounded staleness, yet checkout prices must verify against the source/pricing authority.

### 34.3. Never Treat Cached Price as a Checkout Contract

Display prices can be estimates; at order placement, compute totals using committed rules/current quotes with valid versions and expiries. Eviction cannot be relied upon to surface new prices.

### 34.4. When to Choose LFU?

Stable popular SKUs benefit from LFU. However, if flash sales rapidly shift the hot set, evaluate decay, TTL, and admission. Never pick policies by intuition without monitoring.

### 34.5. Incident Plan

If Redis restarts cold, rate-limit cache fills, prewarm top products, and allow bounded source fallback. Never let every application pod scan the entire catalog concurrently.

## 35. Case Study: Sessions and Access Permissions

An app stores login sessions in Redis:

~~~text
sessionId -> userId, tenantId, roles, expiresAt
~~~

If this is the **sole source** validating sessions, evicting a key drops the session and logs the user out. If the app treats TTL/key presence as access authorization, document validity rules and recovery behavior explicitly.

### 35.1. Intentional Session Expiration

Session TTL is a business/security rule; do not confuse it with RAM-pressure eviction. Early eviction causes unwanted logouts, though not necessarily privilege escalation.

### 35.2. Permission Caches Carry the Opposite Risk

If the source revoked privileges while cached `ADMIN` isn't invalidated yet, the user retains excess access too long. Memory eviction might happen to drop the entry, yet **you must never rely on eviction to enforce revocations**.

### 35.3. Self-Contained Verifiable Tokens

For some JWTs, verifiers check signatures and expiry without a session store, yet revocation and token rotation still carry separate requirements. Cache or Redis key absence alone does not express full security policy.

### 35.4. Choose Eviction Domains Carefully

Never mix a session store requiring strict retention/expiry with an `allkeys-lru` catalog cache inside one Redis instance if dropping keys causes unacceptable business behavior. Separate roles or design dedicated session storage.

## 36. Case Study: Inventory and Reservations

The NoSQL source holds `Inventory.available=10`, and Redis caches recent counts for UI display.

~~~text
UI displays: Available ~10 (cached estimate).
Checkout reserves 2:
    source executes atomic condition available >= 2
    source decrements and commits receipt
    cache invalidated/updated asynchronously
~~~

### 36.1. Evicting the Inventory Cache

Never increments or decrements source stock. The next read reloads current quantity.

### 36.2. Deleting an Inventory Item at Source

A separate domain/data lifecycle action requiring handling of active reservations, soft deletes/tombstones, and authorization. The cache never decides the outcome.

### 36.3. Never Rely on Cached Stock to Protect Invariants

Two clients both see cached `available=10` and reserve 8 concurrently; checking only the cache or doing non-atomic read-then-write risks overselling. The source must enforce atomic conditions/quotas.

### 36.4. Keep Idempotency Metadata Out of Evictable Caches

If `processedCommandId` lives only in an `allkeys-lru` Redis cache, eviction can make the backend forget a completed reservation and double-apply on retry. Dedupe records need durability and retention matching the business horizon.

### 36.5. Unknown Commits and the Cache

After a timeout, cached `available=8` does not prove your reservation command committed—another writer could have updated it. Reconcile by stable `commandId` at the authoritative source.

## 37. When Redis Is Both a Cache and a Store

A single Redis instance holds:

~~~text
cache:product:*      -> rebuildable from Product DB.
session:*            -> login state.
pending-payment:*    -> in-flight command state.
dedupe:*             -> idempotency records.
~~~

With `allkeys-lru`, every key shares one eviction domain and is eligible for removal—including keys the app **cannot afford to lose**.

### 37.1. Logical Key Prefixes Are Not Enough

Prefixes do not create isolated memory quotas when all keys share one global eviction policy. Use separate instances/clusters/roles or technology with true per-namespace quotas.

### 37.2. Rebuildable Group

Catalog/display/search projections can tolerate eviction as long as the source and fallback controls exist.

### 37.3. Group Requiring Durability

Unflushed writes, payment intents, un-replayed queue messages, idempotency logs, and quota state may require durable databases, queues, or transaction logs—never random removal by a cache policy.

### 37.4. Choosing `noeviction` Does Not Provide Infinite Memory

If using Redis as a source, enforce explicit sizing, rejection/backpressure, persistence/replication, backups, and failure recovery. `noeviction` does not replace any of those requirements.

### 37.5. Data Classification Precedes Configuration

For each key family, answer: who owns it, can it be lost, is TTL business or freshness driven, where does recovery come from, how long must idempotency survive, does it hold PII, and does it have regional residency rules?

## 38. Testing Eviction, Expiry, and Deletion

Do not rely solely on unit tests mocking `cache.get()` returning null. Test realistic scenarios:

| Test | Action in test environment | Expected outcome |
|---|---|---|
| Capacity eviction | Insert entries beyond memory budget | Cache misses rise, source records remain intact |
| TTL expiry | Wait / advance test clock appropriately | Cache entry expires, source is not deleted |
| Source deletion | Delete record via domain authority | Post-propagation reads stop returning old data |
| Cache unavailable | Block cache connections | Source fallback / 503 per contract; never fake `NOT_FOUND` |
| Origin unavailable + cache miss | Block source | Return unavailable or policy-approved stale |
| Hot key eviction | Evict hot key then burst reads | Coalescing/backpressure prevents stampede |
| Negative cache | Read missing then create source | Cache invalidated or TTL short enough |
| Stale refill race | Slow source read, concurrent update | Does not violate freshness contract |
| Redis `noeviction` full | Hit test RAM cap and write more | Errors properly classified |
| `volatile-*` with no eligible keys | Populate non-TTL keys | Never assume cache can always free RAM |
| JVM cache OOM pressure | Insert many large values in test | Bounds/GC/memory controls hold |
| CDC invalidation lag | Delay event delivery | Stale age stays within SLO or fails safe |
| L1 vs. L2 inconsistency | Invalidate L2, keep L1 | Propagation/TTL bounds staleness |
| Dirty write-behind eviction | Unflushed writes under memory pressure | Dirty state without durable copy is never lost |

### 38.1. Test Source Survival After Eviction

1. Seed Product in source with clear ID and version.
2. Fill the cache.
3. Trigger legitimate eviction in an **isolated environment**.
4. Verify the source still holds the Product.
5. Verify the next read reloads Product from the source.

### 38.2. Test Cache TTL vs. Source TTL Separately

Set a short cache TTL; wait for expiry and verify the source document remains intact. For source TTLs, test query semantics and deletion/cleanup contracts separately.

### 38.3. Test That Cache Does Not Resurrect Deleted Source Records

Create a race: a slow read fetches v7, a writer deletes v8 and invalidates, and the slow read attempts to fill v7. Verify the application stops returning deleted data within contract limits or keeps staleness within published bounds.

### 38.4. Test Retries and Idempotency

If the cache holds dedupe hints, force eviction and retry an old `commandId`. The source authority must not double-apply the mutation. Cache-only dedupe on evictable storage is an anti-pattern.

### 38.5. Never Run Destructive Tests Against Production Arbitrarily

Cranking `maxmemory` pressure, running `FLUSHDB`, killing Redis primaries, or blocking networks can cause outages. Use isolated test instances/datasets with approvals, monitoring, and cleanup.

## 39. Runbook When the Cache Evicts Continuously

### 39.1. Step 1 — Confirm the Condition

Collect memory usage, `maxmemory` policy, eviction rate, expiration rate, hit ratio, origin QPS, p95/p99, and error rates. Distinguish **eviction** from **expiration/invalidation**.

### 39.2. Step 2 — Identify Data Roles

Check whether the cache holds non-reconstructible state. If Redis serves as a source or dirty write buffer, treat it as a **data durability incident**, not merely a performance issue.

### 39.3. Step 3 — Analyze the Workload

Check top hot keys and sizes, scan jobs, whale tenants, data churn, TTL distributions, oversized one-off values, and batch fills. Break down by pool/key family to avoid skewed averages.

### 39.4. Step 4 — Protect the Source

If rising misses overload the source DB: rate-limit fills, enable single-flight, trip circuit breakers, allow stale-if-error only where permitted, review query cacheability, and shed low-priority load.

### 39.5. Step 5 — Tune Policy and Capacity

Evaluate adding RAM, scaling shards, adjusting TTLs, admission control, `allkeys-lru`/LFU, value compression/size caps, and splitting workloads. Never change policies without knowing which data classes can be dropped.

### 39.6. Step 6 — Verify Correctness

Cross-check source reads, version/invalidation lag, source deletes, idempotency state, and auth/cache scopes. A recovered hit ratio alone does not prove data correctness.

### 39.7. Step 7 — Recovery and Postmortem

Prewarm top keys under rate limits, curb scan pollution, and verify p99, origin load, and alerts. Document root cause: under-provisioned capacity, TTL waves, dirty state mixed with cache, misrouting, or broken invalidation pipelines.

## 40. Common Misconceptions

### "When Redis evicts a key, the MongoDB document gets deleted too"

False when Redis is purely a cache. Eviction never emits source delete commands.

### "Redis is always just a cache"

False. Some applications use Redis as an authoritative store; eviction then causes real state loss.

### "A key with remaining TTL won't be evicted"

False. Memory pressure can drop keys before expiration.

### "TTL=0 or just-expired means RAM was freed immediately"

Not always true; cleanup, allocators, and RSS operate on different timelines.

### "`volatile-ttl` only evicts already-expired keys"

False; it can evict keys with positive TTL, prioritizing those nearest expiration.

### "`noeviction` guarantees zero data loss"

No. It only alters memory-pressure handling; crashes, replication/persistence gaps, and operational mistakes remain.

### "`allkeys-lru` fits every Redis instance"

No, not if the instance stores state that must not be evicted.

### "LRU is strictly exact in every product"

No. Many implementations approximate it to lower overhead.

### "LFU always beats LRU"

No. Selection depends on access patterns, decay, and miss costs.

### "Setting `maximumSize` caps exact RAM usage"

No. Entry counts differ from bytes; metadata, GC, buffers, and fragmentation add up.

### "Cache miss means the Product doesn't exist"

No. A miss only means the cache lacks a usable entry.

### "Cache hit means the data is always fresh"

No. Invalidation lag and TTL windows can serve stale entries.

### "Deleting a cache key revokes permissions immediately on all nodes"

No, if L1 caches or replicas still retain old state.

### "Write source then delete cache is linearizable"

Not by default, due to stale repopulation races, invalidation failures, and follower reads.

### "An eviction event is a `ProductDeleted` event"

No. `ProductDeleted` must originate from an authoritative business change.

### "Missing cache key means return 404 right away"

No. Fall back to an authoritative read before concluding absence.

### "Cache OOM error means Product not found"

No. That is resource pressure, not a business outcome.

### "Hit ratio alone suffices to evaluate a cache"

No. You also need memory, miss penalty, origin QPS, p99, and correctness metrics.

### "A batch scan should cache every item it reads"

No. It can pollute the working set and evict hot keys.

### "Evicting a dirty write-behind value is harmless too"

No. If the update is not durably saved elsewhere, data is lost.

### "Evicting a `commandId` dedupe record is fine"

Dangerous: a retried command can double-apply the mutation.

### "Adding memory is the only fix for eviction"

No. You may need smaller entry sizes, admission control, separate pools, or bounded scans.

### "Cache TTL can replace business TTL"

No. Cache freshness and session/business expiry play distinct roles.

### "Rebuildable caches remove the need for source backups"

False. Caches never replace backups and recovery for the authoritative source.

## 41. Eviction and Memory-Limit Design Checklist

1. **Classify data:** Can entries be rebuilt from an authoritative source?
2. **Identify owners:** Where is the source, and what are its ACK/durability/failover contracts?
3. **Choose caching strategy:** Cache-aside, write-through, read-through, or write-behind.
4. **Never mix dirty state with arbitrary eviction.**
5. **Define key namespaces:** Tenant, resource ID, schema/revision, and authorization scope.
6. **Pick TTLs for freshness,** never treating TTL as a residency guarantee.
7. **Size capacity:** Max entries/bytes and real memory headroom.
8. **Pick eviction policy per workload:** LRU, LFU, random, TTL-priority, or admission.
9. **Check eligible keys:** Especially with Redis `volatile-*`.
10. **Handle `noeviction` errors explicitly:** Never retry in infinite loops.
11. **Keep source deletion separate from cache deletion.**
12. **Design post-commit invalidation** via outbox/CDC where needed.
13. **Prevent stale repopulation races:** CAS/versioned fills or authoritative bypass for strong decisions.
14. **Shield the origin from stampedes:** Single-flight, jitter, rate limits, bounded concurrency.
15. **Use negative caching with dedicated TTLs and invalidation.**
16. **Separate L1/L2 responsibilities** without forgetting local cache invalidation.
17. **Forbid cache-only business authority that cannot be lost.**
18. **Test eviction, expiry, and source deletion independently.**
19. **Monitor evictions/s, expirations/s, hit ratio, memory/RSS, DB load, and p99.**
20. **Manage schema/cache codec versions** when multiple Java versions run concurrently.
21. **Define failure policies:** Cache down vs. source down, per-use-case stale fallback.
22. **Test restarts/failovers/persistence** if Redis acts as a source rather than just a cache.
23. **Check privacy/security:** Ensure PII and permission changes do not stay stale past SLOs.
24. **Maintain a runbook for sustained memory pressure** without destructive actions on live data.

### 41.1. Sample Policy Review

~~~yaml
cacheName: product-detail
role: "disposable read projection"
sourceOfTruth: "authoritative NoSQL product store"

key:
  identity: "(tenantId, sku)"
  schemaVersion: 3
  containsPII: false

freshness:
  ttlSeconds: 120
  invalidation: "source outbox / CDC event"
  staleReadAllowed: "UI only within documented window"
  strongDecisionPath: "bypass cache"

capacity:
  maxMemory: "<measured budget>"
  headroom: "<based on RSS and buffers>"
  evictionPolicy: "<based on workload traces>"
  maximumCacheableValue: "<measured cap>"

failure:
  cacheMiss: "read source"
  cacheUnavailable: "bounded source fallback"
  sourceUnavailable: "return unavailable or policy-approved stale"
  stampede: "single-flight + rate limit"
  negativeCache: "short TTL with create invalidation"

correctness:
  versionAwareFill: "<protocol if required>"
  deletionAuthority: "source only"
  commandDedupe: "durable source, not evictable cache"

validation:
  evictionVsDeleteTest: "required"
  staleFillRaceTest: "required"
  capacityLoadTest: "required"
~~~

Placeholders require measured numbers and verified implementations; this template is not a universal standard configuration for every product.

## 42. Practice Exercises

### Exercise 1 — Eviction vs. Source Delete

Product `SKU-A` exists in MongoDB and Redis. Redis evicts the cache key when RAM fills up. Describe the next read and prove why `ProductDeleted` must not be emitted.

### Exercise 2 — TTL and Eviction

A cache key has a one-hour TTL yet disappears after two minutes. List possible causes and how to distinguish them using metrics and operation logs.

### Exercise 3 — Source TTL

A session has a 5-minute TTL in Redis cache, while the authoritative database holds `expiresAt` at 30 minutes. Analyze business expiration vs. cache refresh policies.

### Exercise 4 — Redis `allkeys-lru`

One Redis instance holds both `cache:product:*` and `dedupe:payment:*`. Explain the risk of picking `allkeys-lru` and propose separating roles and durable deduplication.

### Exercise 5 — Redis `volatile-*`

A cache uses `volatile-lru`, yet 90% of keys have no TTL. When memory fills up, why can writes fail despite many keys existing? Design a policy/TTL/classification fix.

### Exercise 6 — `noeviction`

A system chooses `noeviction` to "never lose data," yet Redis starts rejecting writes at the memory limit. Write a response/backpressure policy for both cache-only and Redis-source cases.

### Exercise 7 — LRU vs. LFU

Given a trace where key A was read 1,000 times yesterday and key B was just read once, analyze choosing LRU vs. LFU and the role of decay.

### Exercise 8 — Scan Pollution

An analytics job scans 10 million items, most read only once. Afterward, the online API's hit ratio drops. Propose admission/cache-bypass rules and pool separation.

### Exercise 9 — Memory Sizing

Estimate RAM for 1 million keys averaging key=60 bytes, value=600 bytes, metadata=140 bytes; list the extra costs excluded from the 800 MB logical calculation.

### Exercise 10 — Large Values

A 64 MiB cache receives a 50 MiB report. Why is entry-count `maximumSize` insufficient? Design `maximumWeight`/admission and value caps.

### Exercise 11 — Java Caffeine

Write a cache with `maximumSize=10_000`, `expireAfterWrite=120s`, and `recordStats`; explain the difference between eviction and expiry in metrics.

### Exercise 12 — Mutable Objects

A cached `List<Order>` has items appended by a caller after being placed in the cache. Analyze correctness/weight risks and propose immutable copies.

### Exercise 13 — Cache-Aside Miss

Redis lacks `SKU-B`, while the source still has the record. Design the proper GET flow, covering source unavailability and serialization errors.

### Exercise 14 — Negative Caching

Cache returns `NOT_FOUND` for a Product created 10 seconds ago. Propose negative TTLs and on-create invalidation; why never cache backend timeouts as `NOT_FOUND`?

### Exercise 15 — Stampede

A hot key is evicted and 5,000 requests miss simultaneously. Design local single-flight, distributed fill budgets, rate limiting, and graceful degradation.

### Exercise 16 — TTL Herd

One million keys are written simultaneously with TTL=300s. Five minutes later, origin QPS spikes. Design TTL jitter and concurrency controls.

### Exercise 17 — Stale Repopulation

A reader fetches Product v7, a writer commits v8 and invalidates, and the reader fills v7. Draw the timeline and propose version-aware fills or authoritative bypasses for strong reads.

### Exercise 18 — Source Delete and Tombstones

A product is deleted at the source while a lagging replica still holds v7; a cache miss causes the app to refill v7. How do delete markers, consistency, and version guards stop resurrection?

### Exercise 19 — Write-Through

DB write succeeds, Redis `SET` fails. What does the API return? How does the cache handle it? If Redis writes before the DB and then the DB fails, what bugs can happen?

### Exercise 20 — Write-Behind

An app ACKs after writing a dirty value to the cache before flushing to the source. The entry gets evicted. Identify the data-loss risk and design a durable log or flush-before-evict.

### Exercise 21 — Redis Persistence

Compare `noeviction`, AOF/RDB, replication, and backups. Why is no single mechanism sufficient on its own to guarantee durability across all fault models?

### Exercise 22 — L1/L2

Caffeine L1 still holds Product v7, Redis L2 has been invalidated, and the source is at v8. Design invalidation propagation and fallback TTLs when events are lost.

### Exercise 23 — Security

Cache holds `ADMIN` permission while the source revoked it. Is eviction a way to guarantee revocation? Pick authoritative checks/versioning and freshness SLOs.

### Exercise 24 — Inventory

Cached inventory shows 10, while two users try to reserve 8 simultaneously. Why can't this rely on the cache? Write a conditional reservation at the source.

### Exercise 25 — Monitoring

A dashboard shows Redis `used_memory` near `maxmemory`, `evicted_keys/s` climbing, hit ratio falling, and source p99 rising. Write a prioritized investigation plan and potential load-shedding steps.

### Exercise 26 — Cache Key Collisions

Two tenants both use `SKU-A`, yet the cache key is only `product:SKU-A`. Explain the data risk and propose tenant-scoped keys plus authorization.

### Exercise 27 — Warm-Up After Restart

A Redis node restart wipes hot keys. Design top-K rate-limited prewarming and source fallbacks without triggering a stampede.

### Exercise 28 — Dirty State Classification

One Redis instance holds catalog caches, payment intents, and command dedupe records. Classify what is evictable vs. what needs durability/retention, then propose physical separation.

### Exercise 29 — Fault Injection

Design an integration test forcing eviction on an isolated instance; assert that the Product source is unchanged, clients reload accurately, and no domain deletion event fires.

### Exercise 30 — Reviewing a Flawed Design

A document proposes: "Set TTL=24h so keys never get evicted; use Redis `allkeys-lru` for both cache and payment state; a Redis miss means the Product was deleted; on source updates, delete only L2; a high hit ratio proves correctness." Critique every assumption and propose a safer design.

---

**Conclusion:** **Eviction** is a policy removing cache entries to stay within a memory budget; **expiration** is reaching validity timeout, **invalidation** is making cached copies unusable when the source changes, and **source deletion** is the actual business removal at the authoritative store. In cache-aside, eviction can raise misses and database load, yet **never deletes the underlying NoSQL document**. Conversely, if Redis or a write-behind buffer holds the **sole copy of unpersisted data**, eviction causes real data loss. Choosing `maxmemory`, LRU/LFU/TTL policies, entry/byte limits, and headroom must follow **each key's role, working set, miss cost, and fault model**, not merely a hit ratio. For safe operations, enforce **a clear source of truth, bounded memory, stampede protection, versioned/consistent invalidation, honest retries/fallbacks, separate testing of eviction vs. deletion, and observability over source impact**.
