# Lazy Freeing, UNLINK, and Freeing Large Objects in Redis

Redis holds most working data in RAM to serve commands very quickly. However, **deleting a key is not merely removing a key name from a lookup table**: Redis also must free memory regions allocated for values, fields, members, data structure nodes, and related metadata. For a small String, that cost is usually negligible; for a Hash with millions of fields, a huge Set, or a Stream containing many entries, freeing can noticeably stall the command-processing thread if performed synchronously.

Redis supports **lazy freeing** to offload part of memory reclamation off the main command path. The flagship command is **`UNLINK`**: detaching the key from the keyspace immediately so subsequent reads no longer find it, while expensive object freeing can be delegated to a background thread. This is a vital tool for cache refreshes, per-tenant deletion, namespace cleanup, and curbing p99 latency. Yet using `UNLINK` does not make physical RAM drop instantly, does not remove `maxmemory` limits, and does not create an atomic distributed delete across Redis Cluster shards.

This lesson belongs to the **Memory Management and Eviction** chapter in the Redis module. It ties together String/Hash/Set/Sorted Set/Stream models, TTL, eviction, RDB/AOF, replication, clustering, Java Lettuce, and performance monitoring. The goal is knowing **when to use `DEL`, when to use `UNLINK`, how to configure lazy freeing, and which metrics verify reclamation**.

> **Operational note:** All delete examples, `CONFIG SET` changes, and large data creation must run only on an isolated lab Redis. Never execute `FLUSHALL`, `FLUSHDB`, or bulk scan/delete routines on production Redis or shared environments without approval. Default config values can change by Redis version or managed Redis provider; always inspect live `CONFIG GET`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **key disappearing from the keyspace** from **objects in RAM being freed** and **OS RSS dropping**.
2. Explain why `DEL` can take significant time on large objects, whereas `UNLINK` prioritizes separating deletion handling from expensive memory freeing.
3. Describe the role of work queues and `BIO_LAZY_FREE` background threads, and understand lazy freeing is **not free in CPU/RAM**.
4. Use `UNLINK`, `EXISTS`, `MEMORY USAGE`, and `INFO memory` to verify observed behavior.
5. Understand configs `lazyfree-lazy-user-del`, `lazyfree-lazy-server-del`, `lazyfree-lazy-expire`, `lazyfree-lazy-eviction`, `lazyfree-lazy-user-flush`, and `replica-lazy-flush`.
6. Distinguish application deletion, TTL expiration, `maxmemory` eviction, overwrite, and whole-keyspace flushing.
7. Combine `SCAN` with bounded-batch `UNLINK` instead of `KEYS *` and oversized deletion waves.
8. Read `lazyfree_pending_objects`, `used_memory`, `used_memory_rss`, fragmentation, and eviction metrics in context.
9. Recognize cases where lazy freeing temporarily raises memory or saturates background CPU.
10. Design large-data deletion in Redis Cluster, replication, and persistence-enabled environments.
11. Write Java Lettuce code deleting keys with `UNLINK` and monitoring state rather than waiting for RSS to drop instantly.
12. Build a test plan with clear latency, peak RAM, and stop criteria.

## 2. Why Can Deleting One Key Be Expensive?

A Redis key consists of at least the **key name**, **value**, and metadata required to manage objects, TTLs, data types, memory encodings, and internal structures.

For a small String:

```text
demo:lazy:greeting  ->  "hello"
```

Redis frees the allocations very quickly upon deletion. Yet a large Hash can hold many individually allocated fields and values; a large Sorted Set has lookup and ordering structures; a Stream has many nodes and entries. **Freeing cost depends not only on byte count**, but also on **the number of allocations and internal data structures**.

### 2.1. Examples of Widely Varying Keys

| Key | Data type | Content | Notes on freeing |
| --- | --- | --- | --- |
| `cache:flag:42` | String | `"1"` | Usually minimal work |
| `cache:profile:42` | Hash | 8 small fields | Relatively light |
| `analytics:daily:2026-11-29` | Hash | Hundreds of thousands of fields | Potentially many allocations |
| `followers:user42` | Set | Millions of members | Can consume heavy CPU when freed |
| `rank:global` | Sorted Set | Millions of members/scores | Complex structure |
| `events:tenant42` | Stream | Many segments/entries | Must free Stream structure |

**There is no universal "keys over 1 MB make DEL definitely slow" rule** across every type. A large String stored in a handful of allocations differs drastically from a Hash of the same byte size with millions of fields.

### 2.2. Latency Cost vs. Resource Cost

With `DEL`, heavy freeing work can run right on the command execution path, stretching how long other clients wait. With `UNLINK`, part of that work shifts to the background; **total CPU consumed does not vanish**—it is deferred to another thread and time.

This optimizes **latency and work scheduling**, not data compression or RAM capacity.

## 3. Two Phases to Separate: Keyspace Unlink and Object Freeing

Imagine a Redis node holding a huge Hash:

```mermaid
flowchart TD
    Client["Client sends UNLINK bigHash"] --> Main["Redis command thread"]
    Main --> Lookup["Look up key in keyspace"]
    Lookup --> Remove["Remove key from dictionary / TTL metadata"]
    Remove --> Cost{"Significant object free cost?"}
    Cost -->|"No"| Inline["Free quickly inline"]
    Cost -->|"Yes"| Queue["Enqueue object into lazyfree queue"]
    Queue --> BIO["BIO_LAZY_FREE thread"]
    BIO --> Free["Free allocations"]
    Remove --> Reply["Client receives deleted key count"]
    Inline --> Reply
```

From the application's view:

- **Logical deletion:** the key is removed from the node's keyspace; `GET`/`HGETALL`/`EXISTS` can no longer read that old data.
- **Physical object reclamation:** memory regions for the object are freed by the allocator, possibly running after `UNLINK` replies.
- **Process RSS:** physical memory pages attached to the Redis process per the OS; does not necessarily drop at the same instant the allocator marks memory free.

### 3.1. A Key Cannot Be Read Once UNLINK Removes It

```bash
redis-cli SET demo:lazy:single value
redis-cli UNLINK demo:lazy:single
redis-cli EXISTS demo:lazy:single
```

Expected output:

```text
SET      -> OK
UNLINK   -> (integer) 1
EXISTS   -> (integer) 0
```

**`UNLINK` does not mean "the key still exists until the background thread finishes"**. The key is gone from the keyspace; what can be deferred is the cost of freeing the object.

### 3.2. Small Objects May Be Freed Synchronously

Not every `UNLINK` spawns a background job. Redis can synchronously free very cheap objects, avoiding unnecessary scheduling/background thread overhead. This decision uses internal cost estimates depending on object type, encoding, allocation count, and Redis version.

**Do not use a single key/byte count to assert with certainty that a given `UNLINK` will run freeing in the background.**

## 4. DEL and UNLINK: Identical Logic, Different Freeing Paths

Both commands delete keys from the keyspace, and both return **the number of existing keys actually removed**.

```bash
redis-cli SET demo:lazy:a A
redis-cli SET demo:lazy:b B

redis-cli DEL demo:lazy:a demo:lazy:missing
redis-cli UNLINK demo:lazy:b demo:lazy:missing
```

Expected result:

```text
DEL    -> 1
UNLINK -> 1
```

| Criterion | `DEL` | `UNLINK` |
| --- | --- | --- |
| Immediately removes key from keyspace | Yes | Yes |
| Returns count of removed keys | Yes | Yes |
| Waits for all heavy freeing work inline | Potentially | Usually reduced via background free |
| Object freeing complexity | Scales with size/structure | Heavy work can move to background |
| Reply implies RSS dropped | **No** | **No** |
| Can delete multiple keys in one command | Yes | Yes |
| Guarantees replicas/client caches immediately lose copies | No | No |
| Retains records for recovery | No | No |

### 4.1. Computational Complexity

Per Redis semantics:

- `DEL` can require work proportional to the freed object's structure, e.g., element counts of List/Set/Hash/Sorted Set, with details depending on encoding.
- `UNLINK` detaches each key from the keyspace with short command-path cost, while expensive freeing can execute asynchronously.
- Total time to clear RAM still depends on how many allocations/objects Redis must free; you cannot claim the total cost of `UNLINK` is always O(1).

**Separate command latency from total CPU needed to free memory.** That distinction is crucial when benchmarking.

### 4.2. Cases Where DEL Still Makes Sense

`DEL` is neither a "wrong" nor an obsolete command. It fits when:

- Keys are small with few allocations and negligible freeing cost.
- You want simple behavior and measurements show `DEL` does not hurt tail latency.
- Running a version/configuration where `UNLINK`'s freeing path yields no meaningful gain.
- Workflows are already validated with `DEL` and have no need to change.

Conversely, for large keys risking latency spikes, **`UNLINK` is usually the preferred candidate to test**.

## 5. Why Is UNLINK Not Instantaneous RAM Liberation?

Suppose an app holds a Hash occupying substantial RAM. After `UNLINK`:

```text
T0   UNLINK demo:lazy:large-hash returns 1
T1   EXISTS demo:lazy:large-hash returns 0
T2   lazyfree_pending_objects may still be > 0
T3   Background thread completes freeing
T4   used_memory may decrease
T5   used_memory_rss may not drop yet as allocator retains pages
```

This timeline is conceptual. Exact memory-accounting updates and job batching depend on the Redis implementation; never build systems relying on exact timing across T2–T5.

### 5.1. used_memory and RSS Reflect Different Layers

- **`used_memory`:** memory reported by the Redis allocator as in use per Redis accounting.
- **`used_memory_rss`:** resident memory of the Redis process from the OS.
- **`mem_fragmentation_ratio`:** fragmentation/divergence estimate, easily affected by overhead and allocator state.
- **`allocator_allocated`, `allocator_active`, `allocator_resident`:** allocator tiers exposed depending on build/version.
- **`lazyfree_pending_objects`:** number of objects remaining in the lazy-freeing backlog at measurement time.

Once objects are freed, the Redis allocator can keep memory pages for reuse. Therefore **RSS failing to drop immediately does not prove `UNLINK` failed**.

### 5.2. MEMORY USAGE After the Key Vanishes

```bash
redis-cli MEMORY USAGE demo:lazy:large-hash
```

If the key no longer exists, the reply is null. This tells you **the key is gone from the keyspace**, not that all process or OS memory has been returned.

### 5.3. Do Not Equate Redis Freeing with Disk Deletion

`UNLINK` does not immediately delete `dump.rdb` or rewrite the AOF. Persistence follows its own lifecycle; existing RDB/AOF files can still hold prior snapshot/log data until the persistence lifecycle rotates them.

If compliance requires purging sensitive data from every copy/backup, **deleting keys on the primary does not complete the entire data retention/purge workflow**.

## 6. BIO_LAZY_FREE and Background Threads

Redis uses **background I/O workers** for tasks outside the main command loop. Lazy freeing has a dedicated background pipeline, often called **BIO_LAZY_FREE**, to free expensive objects without stalling the main thread waiting for full deallocation.

```mermaid
sequenceDiagram
    participant App as Java client
    participant Main as Redis command thread
    participant Queue as Lazyfree queue
    participant BIO as BIO_LAZY_FREE
    App->>Main: UNLINK key:large
    Main->>Main: Detach key from keyspace
    Main->>Queue: Enqueue object to free
    Main-->>App: (integer) 1
    App->>Main: EXISTS key:large
    Main-->>App: (integer) 0
    Queue->>BIO: Dispatch job
    BIO->>BIO: Free allocations
    Note over BIO: Allocator RAM/RSS may drop later
```

### 6.1. Practical Benefits

- Reduces risk that deleting one huge object spikes **p99 latency** for other commands.
- Useful for per-tenant caches, multi-field session data, large batch outputs, Streams/Sorted Sets, or batch ingest/cleanup data.
- Decouples heavy freeing work from the delete command's response time.

### 6.2. Limitations to Understand

- Background threads also consume **CPU** and contend with the main thread for cache/memory bandwidth.
- A large lazyfree queue can hold many pending objects, causing **actual RAM to rise temporarily**.
- A key with a massive object can take time to free even after the main thread replied.
- Thread count, scheduling policies, and Redis's free-effort estimation vary by version; never base SLAs on fixed internal thread counts.
- Does **not** replace limits, TTLs, eviction, data modeling, or capacity planning.

### 6.3. Not Everything Is "Async"

`UNLINK` **does not** offload key lookup, dictionary entry removal, and related metadata work completely to the background. Part of the work remains on the command path; hence batching many keys or flooding huge `UNLINK` volumes can still spike latency.

## 7. How Does Redis Estimate Which Objects Need Lazy Freeing?

Redis can inspect **estimated allocation counts** or freeing effort of a value and decide:

- Free inline because the object is small.
- Defer to background because the object/structure is large and expensive.

Some implementations have an internal threshold to avoid thread scheduling overhead when only a few allocations exist. **This is not a public application contract guaranteed stable across versions.** To know whether a specific data type benefits, measure on your deployed Redis version.

### 7.1. Member Count Does Not Always Equal Allocation Count

A compactly encoded Hash, a `quicklist` List, and Sets of different structures have different allocation ratios. Hence:

```text
50,000 fields in a Hash
≠ 50,000 allocations necessarily needing freeing
```

Likewise, one huge String laid out in a single allocation differs from a Set of many tiny members. Never hardcode a blanket rule like "use `UNLINK` when `HLEN > 1000`, `DEL` below" without benchmarking.

### 7.2. Use Empirical Measurement Over Guesswork

A valid experiment holds constant:

- Same data type and encoding.
- Same element counts and value sizes.
- Same Redis version and allocator.
- Same background load.
- Same measurements of command latency, server CPU, peak RAM, and pending lazyfree.

Merely timing a faster round-trip for `UNLINK` than `DEL` **has not measured** the total cost of freeing.

## 8. Lazy Freeing Configuration: Multiple Deletion Sources

The `lazyfree-*` options tell Redis when to prefer the lazy-freeing path for **specific deletion sources**.

| Config | Primary scenario | Meaning |
| --- | --- | --- |
| `lazyfree-lazy-user-del` | Client-sent `DEL` commands | Allows `DEL` to follow an asynchronous free path like `UNLINK` when eligible |
| `lazyfree-lazy-server-del` | Implicit deletion of old objects by Redis, e.g., overwrites | Reduces freeing cost on server-side implicit deletions |
| `lazyfree-lazy-expire` | Keys expiring by TTL | Can offload freeing expired objects to background |
| `lazyfree-lazy-eviction` | Keys evicted by `maxmemory` | Can offload freeing evicted objects to background |
| `lazyfree-lazy-user-flush` | `FLUSHDB`/`FLUSHALL` without explicit `SYNC`/`ASYNC` | Controls default behavior of user-triggered flushes |
| `replica-lazy-flush` | Replica discarding old dataset during full sync | Can use background freeing in supported cases |

**This is not a single toggle "enabling lazyfree for everything".** Commands like `UNLINK` and `FLUSHDB ASYNC` carry explicit intent, while these options govern implicit deletion sources or specific defaults.

### 8.1. Checking Active Configuration

```bash
redis-cli CONFIG GET lazyfree-lazy-user-del
redis-cli CONFIG GET lazyfree-lazy-server-del
redis-cli CONFIG GET lazyfree-lazy-expire
redis-cli CONFIG GET lazyfree-lazy-eviction
redis-cli CONFIG GET lazyfree-lazy-user-flush
redis-cli CONFIG GET replica-lazy-flush
```

These configs can be blocked on managed Redis or via ACLs. A Redis version or service not supporting a listed option may return an error; **check version** rather than assuming every option exists everywhere.

### 8.2. When to Use `CONFIG SET`?

Only execute in a lab or an approved change window:

```bash
redis-cli CONFIG SET lazyfree-lazy-user-del yes
redis-cli CONFIG GET lazyfree-lazy-user-del
```

When enabled, clients can still send `DEL`, yet Redis can apply configured lazy deletion for eligible objects. Do not claim every `DEL` necessarily spawns a background job.

**Difference from `UNLINK`:** `UNLINK` explicitly expresses asynchronous-freeing intent; enabling `lazyfree-lazy-user-del` changes default behavior when **applications are sending `DEL`**.

### 8.3. Runtime Configs May Not Survive Restarts

`CONFIG SET` modifies running state. Depending on how Redis is deployed, changes may need to be persisted via declarative config, container management, ConfigMaps, or equivalent mechanisms.

Never flip an option once in production and assume restarts/rolling deployments keep it. Likewise, `CONFIG REWRITE` should only be used when config files and write permissions are properly managed, and is unnecessary for lab exercises.

## 9. Implicit Deletion on Overwrite: lazyfree-lazy-server-del

A write operation can **replace** an old object with a new object. For example:

```bash
redis-cli HSET demo:lazy:profile:42 name Linh tier gold
redis-cli SET demo:lazy:profile:42 "replaced"
```

If Redis allows overwriting the key with a new type/value, the old Hash object must be freed. `lazyfree-lazy-server-del` affects the freeing path in supported **server-side implicit deletion** cases.

Key distinctions:

- `UNLINK`: application explicitly requests deleting a key.
- `DEL`: application explicitly requests deleting a key, potentially governed by `lazyfree-lazy-user-del`.
- **Overwrite**: Redis must dispose of the old object even though the app did not call `DEL`/`UNLINK`.
- `EXPIRE`: key expires by time, not overwrite.
- **Eviction**: Redis chooses keys to remove per memory policy.

### 9.1. Do Not Assume Every Field Update Deletes the Whole Object

`HSET` on one Hash field usually updates a field/value inside the existing object; `SET` on a Hash key replacing the whole key is different. Each command has its own allocation/deallocation logic and does not necessarily obey every lazyfree config identically.

**Do not** deliberately overwrite whole keys under the same name every time just to trigger lazyfree; that can cause memory peaks, invalidation bugs, and unintended TTL changes.

## 10. TTL Expiration and lazyfree-lazy-expire

Redis removes expired keys via expiration mechanisms, including access-time checks and active expiration scanning. When a **large key** expires, freeing it synchronously can cause latency spikes.

`lazyfree-lazy-expire yes` allows Redis to use the lazy-freeing path for objects deleted due to expiration, when appropriate.

### 10.1. TTL Still Governs When a Key Stops Being Valid

```bash
redis-cli SET demo:lazy:session "token" EX 10
redis-cli TTL demo:lazy:session
```

Once TTL expires, the key is no longer returned as valid. Yet that does not mean Redis has always returned every RSS page of the key at the exact millisecond `TTL = 0`.

### 10.2. Distinguish Three Points in Time

1. **TTL deadline** per key metadata.
2. **When Redis detects/removes the key** via passive or active expiration.
3. **When allocations are freed and allocator/RSS reflect the change**.

Enabling lazyfree only affects deferrable freeing work; it **does not turn expiration into a millisecond-accurate scheduler**.

### 10.3. Do Not Substitute Background Deletion for TTL Modeling

If large caches expire together simultaneously, the system can face:

- Many simultaneous cache misses.
- Rebuild load crashing into the database.
- Many objects needing freeing.
- Many new keys allocated while old objects still await freeing.

Lazyfree cuts part of the command-thread freeing cost, yet **does not solve cache stampedes or source overload**. You need TTL jitter, proper single-flight/locking, and concurrency caps.

## 11. Eviction and lazyfree-lazy-eviction

**Eviction** is Redis proactively removing keys to obey `maxmemory` per `maxmemory-policy`. Not every TTL deletion is eviction, and not every `UNLINK` is eviction.

Lab check example:

```bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
```

Common policy groups:

- `noeviction`: when memory limit is reached, operations needing extra memory can be rejected.
- `allkeys-lru`, `allkeys-lfu`, `allkeys-random`: select keys across the entire keyspace per respective estimation/strategy.
- `volatile-lru`, `volatile-lfu`, `volatile-random`, `volatile-ttl`: consider only keys with TTL per policy.
- Policies trade off hit rate and stability differently; no single policy fits all workloads.

### 11.1. When lazyfree-lazy-eviction Is Enabled

`lazyfree-lazy-eviction yes` can offload freeing evicted objects to the background, curbing the main-thread impact of evicting large objects.

However, **eviction happens because Redis needs memory**. If keys leave the keyspace while bytes still sit awaiting freeing, memory can remain high or temporarily overshoot target while the background thread catches up.

Possible consequences:

- `evicted_keys` rises, yet `used_memory` does not fall proportionally right away.
- `lazyfree_pending_objects` rises.
- Memory/allocator/RSS pressure stays high, especially under rapid writes.
- Commands needing more RAM can still fail or suffer high latency depending on policy and actual state.

### 11.2. Do Not Use Lazy Eviction to Fix an Undersized maxmemory

If the normal working dataset exceeds available RAM, lazyfree does not invent new memory. You must adjust:

- Data size/TTL/key format.
- Cache policy and data-pruning strategy.
- Shard/hot-key distribution in Redis Cluster.
- `maxmemory` relative to OS RAM and replication/persistence overhead.
- Resource headroom for fork, COW, buffers, and background freeing.

**Merely raising `maxmemory` or enabling lazyfree** without budgeting physical headroom can invite the OOM-killer to terminate the process.

## 12. FLUSHDB/FLUSHALL ASYNC: Two-Layer Whole-Keyspace Deletion

Redis supports `FLUSHDB` and `FLUSHALL` with options such as `SYNC` and `ASYNC` on supported versions.

```redis
FLUSHDB ASYNC
FLUSHDB SYNC
FLUSHALL ASYNC
FLUSHALL SYNC
```

**These are data-destructive commands.** Never execute them on shared environments just to test lazy freeing.

### 12.1. `FLUSHDB ASYNC` Works at the Logical Keyspace Level

When starting an async flush, Redis can detach the old keyspace structures so those keys **are no longer accessible from the database**, and then a background thread frees the old data. Thus clients can start using the fresh database while old allocations still await freeing.

An important property Redis documents for asynchronous flushing: **new keys created after the flush starts are not deleted by that earlier flush**.

### 12.2. FLUSHDB Differs from FLUSHALL

- `FLUSHDB`: clears the selected database.
- `FLUSHALL`: clears every database on the instance.
- Redis Cluster uses only database 0, and running `FLUSHDB` on one node **is not a globally transactional "flush entire cluster" operation**.
- These commands **do not replace retention/backup/compliance workflows**.

### 12.3. `lazyfree-lazy-user-flush`

This configuration controls the default behavior of `FLUSHDB`/`FLUSHALL` **when neither `ASYNC` nor `SYNC` is specified**. Never rely on assumed defaults from another version or managed service:

```bash
redis-cli CONFIG GET lazyfree-lazy-user-flush
```

In real automation, explicitly specify sync/async if supported by the Redis version and approved for deletion, preventing semantic shifts across differently configured environments.

## 13. Replicas and replica-lazy-flush During Full Synchronization

When a replica must perform a **full synchronization** from the primary, it may need to discard its prior dataset before loading a new RDB snapshot. On large datasets, freeing old objects can incur substantial cost.

The `replica-lazy-flush` setting (Redis config name) governs how replicas free old data during supported full synchronization paths.

### 13.1. Do Not Confuse with Replication Backlog

- **Replication backlog:** holds recent replication stream history on the primary to enable partial resync after outages.
- **`replica-lazy-flush`:** governs how old datasets are freed when a replica full-syncs.
- **`UNLINK`:** application command explicitly deleting one or more keys.
- **`FLUSHDB ASYNC`:** clears the logical keyspace of one Redis database on one instance.

A tiny backlog pushes replicas into full syncs; `replica-lazy-flush` can change the cost of dropping old datasets **when a full sync happens**, yet never fixes an undersized backlog.

### 13.2. Memory Peak During Full Sync

A replica loading a new RDB may need memory for the incoming snapshot while old objects remain queued for lazy freeing. Thus reserve headroom for:

- Old dataset awaiting freeing.
- Newly loaded data/snapshot.
- Replication buffers.
- Keyspace management structures.
- Unreturned RSS/allocator pages.
- AOF/RDB/persistence, if configured with added pressure.

Never turn on `replica-lazy-flush` on a replica already hugging its RAM limit assuming it uses less memory at all times.

## 14. Namespace Cleanup: SCAN Plus UNLINK, Never KEYS *

A common operational request is: "Delete all caches prefixed `demo:lazy:report:`." The obvious wrong approach:

```redis
KEYS demo:lazy:report:*
```

`KEYS` traverses the keyspace in a way that can cause severe impact on large keysets and return the entire key list to the client. It is unsuitable for production cleanup.

### 14.1. Using SCAN in Batches

```bash
redis-cli SCAN 0 MATCH 'demo:lazy:report:*' COUNT 100
```

Returns a **new cursor** and a batch of keys, with no guarantee of exactly 100 keys. Raising `COUNT` is only a work hint, not a strict page size.

Iterate with the cursor until receiving cursor `0` again. Applications must understand:

- A full `SCAN` pass can return the same key multiple times.
- Keys added/deleted mid-scan create specific consistency quirks; `SCAN` is not a point-in-time snapshot.
- Patterns can match newly created keys after cleanup began, requiring a generation/prefix-swap strategy to clean only "old data batches".
- Never load all keys into a giant Java list before deleting.

### 14.2. Cleaning Specific Keys with UNLINK

```bash
redis-cli UNLINK \
  demo:lazy:report:2026-11-25 \
  demo:lazy:report:2026-11-26 \
  demo:lazy:report:2026-11-27
```

This only shows explicit key names. To automate a large namespace:

1. `SCAN` a small batch of keys (e.g., up to a few hundred candidates).
2. Validate prefix or metadata to avoid accidental deletion.
3. `UNLINK` that batch within count and estimated byte caps.
4. Monitor latency, pending free, memory, and errors.
5. Throttle if Redis/Java experiences high load.
6. Continue until cursor exhausts; optionally run a verification pass.
7. With concurrent writers, use generation-tagged namespaces or coordination to avoid deleting freshly created new-generation data.

Never pass arbitrary user-supplied patterns into deletion commands without validating permissions/tenants.

### 14.3. A Java SCAN Worker Must Manage Cursors

If writing a Java worker, use scan APIs returning cursors and maintain per-node loops. Never repeatedly call `SCAN 0` without updating the cursor; that endlessly re-scans the first page.

For Redis Cluster, **SCAN each primary** or use Cluster clients/tools capable of iterating relevant nodes. Scanning one node does not cover keys on all shards.

## 15. Is Bulk Deletion Safe When Using UNLINK?

`UNLINK` cuts freeing time on the command path, yet **one command naming hundreds of thousands of keys** still must:

- Parse the command and look up every key.
- Detach entries from the keyspace.
- Handle replication/AOF/notifications accordingly.
- Return the command reply.
- Push objects needing freeing onto the job queue.

So "using `UNLINK`" does not mean "unlimited deletions have zero latency impact".

### 15.1. Bounding Batches by Count and Bytes

Suggested operational thresholds to benchmark:

```text
maxKeysPerBatch
maxEstimatedBytesToDelete
maxConcurrentBatches
maxLazyfreePendingObjects
maxP99Latency
maxAllowedRSS
```

If pending free or RSS climbs quickly, throttle the producer so background workers can catch up. There is no universal batch size across all encodings and key types.

### 15.2. Do Not Enqueue Frees Faster Than Background Processing

If every second an application creates huge objects and then `UNLINK`s them, Redis can burn CPU on both allocation and freeing. Background threads only shift when freeing happens, never erasing the cost.

Reduce data **churn**, design sensible TTLs, use incremental updates, or reuse parts of structures where business rules allow.

## 16. Observation: INFO memory, MEMORY STATS, and Latency

On a lab Redis:

```bash
redis-cli INFO memory
redis-cli INFO stats
redis-cli MEMORY STATS
redis-cli MEMORY DOCTOR
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

### 16.1. Key Metrics to Record

| Metric / group | Meaning | What cannot be inferred |
| --- | --- | --- |
| `used_memory` | Memory currently counted by Redis allocator | Total RSS immediately equals this |
| `used_memory_rss` | Process resident memory | Every byte belongs to accessible keys |
| `lazyfree_pending_objects` | Lazyfree object jobs waiting at sample time | Exact bytes left to free |
| `used_memory_dataset` | Dataset portion per Redis accounting | Total app network payload bytes |
| `used_memory_overhead` | Metadata/structure overhead | All OS memory outside Redis |
| `mem_fragmentation_ratio` | Fragmentation/discrepancy hint | Memory leak bug from a single sample |
| `allocator_active`/`allocator_resident` | Allocator details when exposed | RSS drops right as objects free |
| `evicted_keys` | Total evicted keys per stats | How many keys were just `UNLINK`ed |
| `expired_keys` | Total keys expired by TTL | Keys waiting to be freed |
| `keyspace_hits` / `keyspace_misses` | Redis-level cache lookup stats | All Java local cache hits/misses |
| `total_error_replies` | Error reply count depending on version | Definitely caused by memory pressure |

`lazyfree_pending_objects` can change rapidly; reading `0` at one instant **does not prove Redis never queued background freeing**. Sample over time alongside `used_memory`, CPU, and latency.

### 16.2. SLOWLOG Does Not Show Total Background Freeing Cost

`SLOWLOG` records commands exceeding configured Redis processing thresholds, not full network round-trips. For `UNLINK`, the command can return fast while the background thread is still freeing the object.

Therefore also track:

- Command latency from both Java and Redis.
- Pending lazyfree counts.
- System/process CPU.
- `used_memory` and RSS.
- Application p95/p99.
- GC, network, or client timeouts if any.

### 16.3. Real Timeline and Memory Path

```mermaid
flowchart LR
    Delete["UNLINK removes logical key"] --> Pending["Pending lazyfree rises<br/>if background job queued"]
    Pending --> Freed["Allocator freeing completes"]
    Freed --> Reuse["Pages may be reused by Redis"]
    Reuse --> RSS["RSS may drop or stay high"]
```

If Redis retains memory pages for future allocations, `used_memory_rss` may stay flat. Distinguish **true memory leaks**, **allocator fragmentation**, and **resident pages retained for reuse**.

## 17. MEMORY USAGE and Big Keys: Pinpointing Objects to Optimize

To locate objects causing high memory/latency, combine:

```bash
redis-cli TYPE demo:lazy:large-hash
redis-cli HLEN demo:lazy:large-hash
redis-cli MEMORY USAGE demo:lazy:large-hash
redis-cli OBJECT ENCODING demo:lazy:large-hash
```

For Set/List/Sorted Set/Stream, use `SCARD`, `LLEN`, `ZCARD`, `XLEN` to inspect element counts; element count does **not** translate directly to bytes.

### 17.1. `MEMORY USAGE` Can Sample

For aggregate types, Redis can sample nested structures to estimate memory usage; a `SAMPLES` option exists by version:

```bash
redis-cli MEMORY USAGE demo:lazy:large-hash SAMPLES 0
```

`SAMPLES 0` can trigger a full traversal per Redis semantics, making the command costly on giant keys. **Do not run it indiscriminately in production**. When investigating, limit keys and accept the cost, or rely on default sampling to minimize impact.

### 17.2. Controlled Big-Key Scanning

`redis-cli --bigkeys` helps survey large keys via `SCAN`, yet still drives keyspace traversal and inspection commands on the node. In Cluster, respect topology and scan each primary appropriately. Run during maintenance windows or load-controlled lab environments.

One distinction to keep clear: **big keys** still hurt reads/serialization (e.g., giant `HGETALL`), even if deleting them with `UNLINK` is fast. `UNLINK` does not make other commands on big keys any lighter.

## 18. Docker Lab: Comparing DEL and UNLINK with Exact Semantics

This lab uses an isolated Redis container with `redis:7.4` as an example. Persistence is off for easy cleanup; measured results depend on machine/Redis version.

### Step 1. Run an Isolated Lab Redis

```bash
docker run -d --name redis-lazy-lab \
  -p 127.0.0.1:6391:6379 \
  redis:7.4 redis-server --save "" --appendonly no
```

On Windows, run the equivalent Docker command in an appropriate terminal; multiline `\` syntax illustrates Bash.

### Step 2. Prepare a Small Key

```bash
docker exec redis-lazy-lab redis-cli SET demo:lazy:small hello
docker exec redis-lazy-lab redis-cli DEL demo:lazy:small
docker exec redis-lazy-lab redis-cli EXISTS demo:lazy:small
```

Expect `DEL` to return 1 and `EXISTS` to return 0.

### Step 3. Create a Moderately Large Hash in the Lab

Without extra files, a **finite, 5,000-field-only** Lua script on lab Redis can build one:

```bash
docker exec redis-lazy-lab redis-cli EVAL \
  "for i=1,5000 do redis.call('HSET',KEYS[1],'field:'..i,'value:'..i) end; return redis.call('HLEN',KEYS[1])" \
  1 demo:lazy:large-hash
```

Expect `HLEN` = 5000. The script executes 5,000 `HSET` calls on Redis's thread, so **run only in the lab container**, never to build production datasets with long Lua loops.

### Step 4. Measure Memory Before Deletion

```bash
docker exec redis-lazy-lab redis-cli MEMORY USAGE demo:lazy:large-hash
docker exec redis-lazy-lab redis-cli INFO memory
docker exec redis-lazy-lab redis-cli HLEN demo:lazy:large-hash
```

Record `used_memory`, `used_memory_rss`, and `lazyfree_pending_objects`. For a 5,000-field object on a fast machine, pending can drop to 0 before you read it; **do not treat `pending = 0` as proof lazyfree did not run**.

### Step 5. Use UNLINK

```bash
docker exec redis-lazy-lab redis-cli UNLINK demo:lazy:large-hash
docker exec redis-lazy-lab redis-cli EXISTS demo:lazy:large-hash
docker exec redis-lazy-lab redis-cli INFO memory
```

Expect `UNLINK` = 1, `EXISTS` = 0. `used_memory` may drop once background freeing finishes; RSS may drop slowly or stay virtually unchanged.

### Step 6. Compare with DEL

Recreate an identical Hash:

```bash
docker exec redis-lazy-lab redis-cli EVAL \
  "for i=1,5000 do redis.call('HSET',KEYS[1],'field:'..i,'value:'..i) end; return redis.call('HLEN',KEYS[1])" \
  1 demo:lazy:large-hash

docker exec redis-lazy-lab redis-cli DEL demo:lazy:large-hash
docker exec redis-lazy-lab redis-cli INFO memory
```

**Do not draw conclusions from two CLI latency timings**. To benchmark properly, repeat across multiple rounds with equivalent datasets, controlled background load, and measure p50/p95/p99 alongside peak RSS/pending objects. `EVAL` data creation also adds load, so separate setup/stabilization from deletion measurement.

### Step 7. Clean Up the Lab

```bash
docker rm -f redis-lazy-lab
```

Only remove the lab container you created; avoid deleting another container with the same name if used by another service.

## 19. Extended Experiment: Changing lazyfree Configs in the Lab

With the lab container running, you can test:

```bash
docker exec redis-lazy-lab redis-cli CONFIG GET lazyfree-lazy-user-del
docker exec redis-lazy-lab redis-cli CONFIG SET lazyfree-lazy-user-del yes
docker exec redis-lazy-lab redis-cli CONFIG GET lazyfree-lazy-user-del
```

Then create an equivalent Hash and use `DEL` instead of `UNLINK`. Measure:

1. Command response time.
2. `lazyfree_pending_objects` across consecutive samples.
3. `used_memory` after all freeing completes.
4. Peak RSS, CPU, and latency of concurrent `PING`/`GET` commands.
5. Total duration from deletion start until memory stabilizes.

**Important:** setting `lazyfree-lazy-user-del yes` does not alter keyspace deletion correctness, yet changes how Redis schedules freeing for eligible objects. Results will differ drastically if using small Strings instead of large Hashes/Sets.

To view other options in the lab:

```bash
docker exec redis-lazy-lab redis-cli CONFIG GET 'lazyfree-*'
docker exec redis-lazy-lab redis-cli CONFIG GET replica-lazy-flush
```

Do not flip all options on together just to "look faster". To analyze effects, **change one variable at a time**, record measurements, and compare against baseline.

## 20. Java Lettuce: Deleting Large Caches Safely and Reading State

Java 17/Lettuce example (standalone Redis API) demonstrating that `UNLINK` returns **the number of removed keys**, not freed bytes. The program uses a standard connection without Redis-specific scripts.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisLazyFreeExample {
    public static void main(String[] args) {
        RedisClient client =
                RedisClient.create("redis://127.0.0.1:6391");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "demo:lazy:java:large-profile";

            // Only use this app's demo key; never delete foreign namespaces.
            redis.hset(key, "name", "Linh");
            redis.hset(key, "tier", "gold");

            Long removed = redis.unlink(key);
            System.out.println("Keys logically removed = " + removed);

            Long exists = redis.exists(key);
            System.out.println("Key still exists = " + exists);

            // Inspect server memory; never use RSS to judge
            // whether UNLINK finished logical key deletion.
            String memoryInfo = redis.info("memory");
            System.out.println(memoryInfo);
        } finally {
            client.shutdown();
        }
    }
}
```

**Points to remember:**

- `redis.unlink(key)` issues Redis `UNLINK`, while `redis.del(key)` issues `DEL`.
- `removed` is **the count of keys actually deleted**, not pending objects.
- `exists(key) == 0` proves the key is no longer accessible on the queried node at measurement time.
- `INFO memory` can contain many metric/version-specific fields; in production parse defensively and use centralized metric pipelines.
- For Redis Cluster, use `RedisClusterClient` for slot routing, never a fixed standalone endpoint expecting cluster-wide deletion.
- If a request times out after `UNLINK`, the key may already be deleted; retrying deletion on the same key is generally idempotent regarding non-existence, **yet another writer may have recreated the key** under the same name.

### 20.1. Handling Many Keys in Java

Looping millions of synchronous single-key `redis.unlink` calls incurs massive round-trips. You can:

- Batch multiple keys **within the same slot constraint** if using Redis Cluster.
- Use async/pipelining for independent `UNLINK` commands while managing backpressure.
- `SCAN` by cursor to fetch keys, avoiding loading all keys into JVM RAM.
- Bound key counts/estimated bytes and watch pending frees after each batch.
- Never blindly retry a namespace cleanup pass when writers are creating new data.

**Do not confuse Lettuce async APIs with server lazyfree:** non-blocking Java dispatch only frees **the Java thread**, whereas `UNLINK`/`DEL` and `lazyfree-*` determine which path Redis uses to free objects.

## 21. Redis Cluster, Replication, and Correctness During UNLINK

### 21.1. Multiple Keys Across Different Hash Slots

A raw `UNLINK key1 key2` sent to Redis Cluster must obey same-slot multi-key rules, just like other multi-key commands.

Example keys sharing a hash tag:

```text
cache:{user42}:profile
cache:{user42}:permissions
```

These two share a slot, so one `UNLINK` command can delete both on the slot-owning primary (while topology is stable). However:

```text
cache:{user42}:profile
cache:{user99}:profile
```

typically map to different slots; a multi-key command across Cluster can hit `CROSSSLOT`. Use a Cluster-aware client to dispatch **separate commands** per key/slot rather than putting everything under a global hash tag.

### 21.2. UNLINK on Primary Does Not Mean Replica Reads Have Converged

Redis replication is typically asynchronous. Right after the primary deletes a key and replies, a replica may not yet have received/applied the mutation.

If the application immediately reads from a replica, it may **briefly see stale keys**. Route strong-consistency operations to the primary or use versioning/`WAIT`/appropriate read routing, rather than relying on `UNLINK` vs. `DEL`.

### 21.3. UNLINK Does Not Bypass ACLs or Tenant Scope

A client should only be permitted to delete keys in its own namespace. Redis ACLs can restrict commands/key patterns per deployment; the application layer must still validate tenant and user authorization.

Never let end users pass an arbitrary pattern to trigger `SCAN + UNLINK` across all primaries; a namespace bug can wipe another tenant's data.

## 22. Race Condition: Deleting Cache While Another Writer Recreates It

Suppose thread A cleans old caches while thread B builds a new cache:

```mermaid
sequenceDiagram
    participant A as Cleanup
    participant R as Redis
    participant B as Cache writer
    A->>R: SCAN finds cache:report:42
    B->>R: SET cache:report:42 new-value
    A->>R: UNLINK cache:report:42
    R-->>A: 1
    Note over R: New value is also deleted, even though key name was scanned earlier
```

`UNLINK` does not know a key was recreated since `SCAN` returned its name. Deleting by key name deletes **the current object under that name**, not "the specific object version seen during scan".

### 22.1. Generation-Tagged Namespaces

A design pattern:

```text
cache:report:v41:...
cache:report:v42:...
```

The app switches reads/writes to `v42`, then cleanup scans and `UNLINK`s only `v41`. This prevents old cleanup from deleting new-generation keys, provided versions/generations are strictly managed.

### 22.2. Conditional Deletion by Version

If business logic requires "delete only if version is still 41", **standalone `UNLINK` has no compare-and-delete option**. You can use a Lua/Redis Function or transaction with optimistic check on the same key/slot, weighing freeing and retries.

Illustrative example:

```lua
local value = redis.call('GET', KEYS[1])

if value == ARGV[1] then
    -- Redis may allow UNLINK inside scripts on supported versions.
    return redis.call('UNLINK', KEYS[1])
end

return 0
```

This script compares the **entire String value**, which is unsuitable by default for Hashes/JSON or large objects needing dedicated versions. Use a version field or separate metadata key conditionally within the same slot when scaling.

**Another race:** a client read an old copy before `UNLINK` and later wrote the stale value back. Preventing stale cache repopulation requires generation/version/fencing on the write path, not just fast key deletion.

## 23. COW, Persistence, and Limits of Lazy Freeing

When Redis writes an RDB or performs an AOF rewrite via a child process, the OS may use **copy-on-write (COW)**. Parent writes/deletes/reallocations can increase copied pages, producing temporary high RSS peaks.

### 23.1. Large Deletions Do Not Automatically Rescue RAM Before Fork

A flawed plan:

```text
UNLINK 10 GiB cache
immediately run BGSAVE
assume RSS already dropped by 10 GiB
```

In reality, objects may still be awaiting freeing, the allocator may keep resident pages, and fork/COW can drive memory even higher. Monitor `lazyfree_pending_objects`, RSS, COW metrics, and background-freeing duration before launching the next memory-intensive task.

### 23.2. Async Freeing Shifts Cost Timing, Not RPO

`UNLINK` is a **logical key deletion** participating in Redis's persistence/replication paths, yet it does not guarantee the deletion is durably fsynced to disk when the reply returns.

A crash/failover before processes converge can affect state per persistence/replication policies. Never confuse **background memory freeing** with **durability of deletion**.

### 23.3. Does Not Erase Data from Backups

Deleting with `UNLINK` on the primary does not purge data from old RDB backups, cloud provider snapshots, off-site archives, or application logs. Retention compliance workflows must separately handle backup lifecycles, access logs, and other data stores.

## 24. Common Failures and Troubleshooting

| Symptom | Possible cause | Verification/mitigation |
| --- | --- | --- |
| `UNLINK` returns 1 yet `used_memory_rss` stays flat | Background free unfinished or allocator keeps pages | Track pending/`used_memory`/allocator stats over time |
| `UNLINK` returns 0 | Key did not exist at execution time | `EXISTS`/correct key path; check TTL/races |
| `DEL` on large Hash spikes latency | Freeing many allocations inline | Compare `DEL` vs. `UNLINK`, check encoding/`HLEN` |
| `UNLINK` still drives high CPU | Background freeing consumes CPU | Monitor CPU, cut churn/batch size |
| Pending objects climb continuously | Producers generate jobs faster than background frees | Throttle, bound queues, adjust workload |
| Evictions rise yet memory stays high | Lazyfree eviction plus high write rate | Check `maxmemory`, `used_memory`, RSS, evictions/rejects |
| `maxmemory-policy=noeviction` fails writes | Insufficient memory for operation | Capacity, TTL, intentional eviction config |
| RSS stays flat hours after `used_memory` drops | Allocator fragmentation/resident pages | `MEMORY STATS`, workload, appropriate defrag/purge procedure |
| TTL keys expired yet memory doesn't drop immediately | Expiration and freeing occur at different times | `INFO memory`, latency/`expired_keys`, TTL jitter |
| Multi-key `UNLINK` errors `CROSSSLOT` | Keys belong to different slots | Split by slot or delete individually via Cluster client |
| App reading replica still sees key | Replication lag or wrong-node routing | Check primary/replica offsets, read routing |
| `FLUSHDB ASYNC` doesn't clear whole Cluster | Only acts on called node/database | Understand per-node scope; never flush indiscriminately |
| `SCAN`-based cleanup deletes new keys | Key name reused between scan and delete | Namespace generations/versioning/fencing |
| `CONFIG SET` changes vanish on restart | Runtime config not persisted declaratively | Check config management |
| Scanning keys with `KEYS *` stalls Redis | Synchronous full-keyspace traversal | Cursor `SCAN` + rate limits |
| `MEMORY USAGE` returns null, RSS stays high | Key logically deleted yet allocator holds pages | Never infer memory leak from one metric |
| Large String `UNLINK` produces little pending work | Few allocations/low free effort | Measure type/encoding, not value size alone |
| Java async delete is fast yet server p99 spikes | Client async doesn't change `DEL` semantics | Use `UNLINK`/lazyfree appropriately and measure server |

## 25. Case Study: Cleaning Tenant Cache Before Peak Hours

A Redis reporting service stores each tenant under keys:

```text
report:{tenant42}:summary
report:{tenant42}:events
report:{tenant42}:ranking
report:{tenant42}:metadata
```

Where:

- `summary` is a small String.
- `events` is a large Stream.
- `ranking` is a Sorted Set with hundreds of thousands of members.
- `metadata` is a Hash with dozens of fields.

When a tenant refreshes reports, the app must clear old caches without letting a `DEL` of Stream/ranking spike p99 latency.

### 25.1. Naive, Risky Approach

```text
SCAN report:{tenant42}:*
DEL all keys in one giant batch
immediately start regenerating data
```

Risks:

- `DEL` of large objects stalls the main thread.
- `SCAN` and deletion race with cache refills.
- Rebuilding allocates new memory before old memory is necessarily returned.
- Across many concurrent tenants, CPU/RAM/network spike.

### 25.2. Controlled Approach

1. **Switch namespace to a new version** or use versioned keys so new requests do not recreate old-generation keys.
2. Scan old-version keys via bounded cursors/batches.
3. Prefer `UNLINK` for large objects or benchmarked `lazyfree-lazy-user-del`.
4. Bound concurrent batches and estimated bytes to free.
5. Watch `lazyfree_pending_objects`, `used_memory`, RSS, and p99.
6. If queues/p99/CPU exceed limits, throttle cleanup and defer rebuilds.
7. Post-cleanup, verify old keys disappeared per app logic.
8. Keep metrics/alerts to catch prolonged background-freeing backlogs.

### 25.3. What Results to Report

Never report merely "deleted 100,000 keys." Report:

- Actual deleted key counts and data types.
- Total batches, max batch size, duration.
- Peak command p99 and application p99.
- Peak pending lazyfree.
- `used_memory`/RSS before, during, and after.
- Counts of `TIMEOUT`, `OOM`, `CROSSSLOT` errors.
- Time until new cache is ready and stale/error rates.
- Rollback/retry actions if cleanup is interrupted.

**Takeaway:** Lazy freeing governs when objects are freed, while **correctness of cache generation swaps** requires versioning and writer/reader coordination.

## 26. Applied Questions with Answers

**Question 1.** `UNLINK largeKey` returns 1; right afterward `EXISTS largeKey` returns 0. Can you conclude all RAM of the key has been returned to the OS?

**Answer:** No. The key is gone from the keyspace, yet the object may await background freeing; the allocator may also retain pages in RSS.

**Question 2.** Is `DEL` always slower than `UNLINK`?

**Answer:** No. For small objects, freeing cost is low and `DEL` can be very fast; `UNLINK` also carries its own overhead. Benchmark on identical data types and workloads.

**Question 3.** Why can freeing a 100,000-field Hash behave differently from freeing a String of identical byte size?

**Answer:** Freeing cost depends on structure/encoding and allocation count, not just bytes. A Hash can hold many field/value-related allocations.

**Question 4.** Does `lazyfree-lazy-user-del yes` turn every `DEL` into a background job?

**Answer:** Not guaranteed. Redis can still free small objects inline; the setting enables the lazyfree path for client deletions when appropriate.

**Question 5.** Does enabling `lazyfree-lazy-eviction yes` increase physical RAM capacity?

**Answer:** No. It can offload eviction freeing work to the background, without creating RAM. If freeing lags behind writes, memory pressure persists.

**Question 6.** `FLUSHDB ASYNC` returned success, and a client creates a new key right afterward. Will that old flush wipe the new key?

**Answer:** No, per Redis's asynchronous flush semantics: keys created **after** the flush started do not belong to the flushed old dataset.

**Question 7.** Does `repl-backlog-size` solve high `lazyfree_pending_objects`?

**Answer:** No. Replication backlog keeps stream history for partial resyncs; lazyfree pending tracks object-freeing work. They are separate mechanisms.

**Question 8.** When deleting millions of keys, why is `SCAN` better than `KEYS *`?

**Answer:** `SCAN` iterates incrementally via cursor to spread work; `KEYS` traverses the keyspace in one command that can block long and return huge lists. `SCAN` still needs batch limits and duplicate handling.

**Question 9.** `UNLINK k1 k2` on Redis Cluster hits `CROSSSLOT`. Should you retry the exact command against another node?

**Answer:** No. `CROSSSLOT` means keys do not share a slot. Split commands by slot or delete individual keys through a Cluster-aware client.

**Question 10.** `used_memory` dropped sharply while RSS stayed flat. Is this definitely a memory leak?

**Answer:** No. The allocator may retain pages for reuse; analyze fragmentation, allocator stats, and long-term trends before concluding.

**Question 11.** An app enables `lazyfree-lazy-expire yes`, yet cache stampedes still happen upon TTL expiry. Why?

**Answer:** Lazyfree addresses object-freeing cost, not simultaneous cache-miss floods. You need TTL jitter, single-flight/locking, and controlled rebuilds.

**Question 12.** After deleting via `UNLINK` on the primary and immediately reading a replica, can stale data still appear?

**Answer:** Yes, if replication hasn't converged yet. `UNLINK` does not change asynchronous replication semantics.

**Question 13.** If Java calls async `redis.del`, does server lazy freeing happen automatically?

**Answer:** Cannot be assumed. Java async only avoids blocking client threads; server-side freeing still depends on `DEL` and `lazyfree-lazy-user-del`. Use `UNLINK` when requesting server unlinking semantics.

**Question 14.** While cleanup is `SCAN`ning key name `v41`, another worker writes `v42` under the same name; can `UNLINK` delete `v42`?

**Answer:** Potentially yes. `UNLINK` acts on the current key name without checking the object version seen during scan. Use namespace versioning/generations or compare-and-delete to avoid races.

**Question 15.** While Redis is writing an RDB, should you assume `UNLINK`ing a few GBs immediately rescues headroom for fork/COW?

**Answer:** No. Objects may await freeing, allocator/RSS may keep pages; measure memory/COW and manage load rather than planning on instant RSS drops.

## 27. Production Deployment Checklist

Before choosing `UNLINK` or enabling lazyfree in Redis/Java systems:

1. **Goal:** lower deletion p99 latency, reduce RAM, or clean a namespace? These are three distinct goals.
2. **Data type:** is the key String, Hash, Set, Sorted Set, List, or Stream; what are its encoding and estimated allocations?
3. **Benchmark:** does `DEL` on current object types actually cause latency spikes?
4. **Logical deletion:** do clients distinguish a key gone from the keyspace from objects awaiting freeing?
5. **Metrics:** have you tracked `lazyfree_pending_objects`, `used_memory`, RSS, fragmentation, and server CPU?
6. **Memory limit:** do `maxmemory` and host RAM have headroom for lazyfree backlog, AOF/RDB/fork/COW?
7. **Config:** are `lazyfree-*`/`replica-lazy-flush` options verified on your exact Redis version?
8. **Change scope:** runtime `CONFIG SET` or persistent config change, and how to roll back?
9. **Batching:** capped key counts/bytes, in-flight commands, concurrency, and retries?
10. **SCAN:** does cleanup manage cursors right, filter exact tenant patterns, and handle duplicates/new keys mid-scan?
11. **Race:** do generations/versions prevent accidentally deleting fresh caches?
12. **TTL:** `lazyfree-expire` does not replace stampede protection, TTL jitter, and single-flight.
13. **Eviction:** `lazyfree-eviction` can keep memory temporarily high; are evictions/OOM monitored?
14. **Replica:** read-after-delete can be stale; which APIs require primary reads?
15. **Cluster:** do multi-delete keys share slots? Do you `SCAN` each primary with a Cluster-aware client?
16. **Persistence:** accounted for snapshots/AOF/backups and sensitive data persisting outside Redis?
17. **Security:** does the cleanup runner have scoped keyspace ACLs without risking other tenants?
18. **Latency:** measuring p50/p95/p99 during big-key cleanup, not just `UNLINK` command latency?
19. **Observability:** alerts for sustained pending-free growth, RSS near limits, write errors, or p99 spikes?
20. **Kill switch:** mechanism to stop cleanup producers/shrink batches under Redis stress?
21. **Verification:** post-cleanup checks verifying logical keys are gone and real workloads stay healthy?
22. **Rollback:** deletions do not self-undo; are sources of truth and rebuild/restoration procedures ready?
23. **Documentation:** recorded Redis version, allocator, configs, workload, and benchmarks for post-upgrade comparison?

## 28. Key Takeaways

- **Both `DEL` and `UNLINK` immediately remove keys from the keyspace per command semantics.** The difference is that `UNLINK` can offload freeing large objects to the background.
- **Lazy freeing optimizes work scheduling**, never zeroing total CPU or inventing new RAM.
- **`UNLINK` returns deleted key count**, not freed bytes or completed jobs.
- **Small objects may be freed synchronously** even with `UNLINK`; exact behavior depends on Redis implementation.
- **`lazyfree_pending_objects`** tracks lazyfree backlog, yet must be read alongside `used_memory`, RSS, CPU, and latency.
- **RSS not dropping immediately does not mean `UNLINK` failed.** The allocator may keep pages for future allocations.
- **`lazyfree-lazy-user-del`, `lazyfree-lazy-expire`, `lazyfree-lazy-eviction`, `lazyfree-lazy-server-del`** govern different deletion sources; never enable everything blindly.
- **`maxmemory` eviction is not cured by lazyfree.** Memory pressure can stay very high if freeing lags behind writes.
- **`FLUSHDB ASYNC`/`FLUSHALL ASYNC`** are data-destructive and different in scope from `UNLINK`ing specific keys; never use them carelessly to clear cache.
- **Bounded-batch `SCAN` + `UNLINK`** usually outperforms bulk `KEYS` + `DEL`, yet still needs rate limits and race handling.
- **Redis Cluster requires same hash slot for multi-key commands**; there is no atomic cluster-wide `UNLINK`.
- **Asynchronous replication means replicas can still see stale data** after primary deletion; design read routing/consistency explicitly.
- **Sensitive data can persist in backups/persistence**, so deletion compliance does not end at `UNLINK`.
- **Measure before/after on real data:** p99 latency, memory peaks, pending lazyfree, throughput, and cache rebuild behavior.

Choosing `UNLINK` wisely keeps freeing a giant object from stalling Redis's command loop. Still, a sound operational design monitors **all three layers: keyspace correctness, background freeing progress, and process RAM/CPU pressure**, backed by batch limits, cache policies, and recovery plans.

### Redis References

- [UNLINK command](https://redis.io/docs/latest/commands/unlink/)
- [DEL command](https://redis.io/docs/latest/commands/del/)
- [FLUSHDB command](https://redis.io/docs/latest/commands/flushdb/)
- [Redis eviction and maxmemory](https://redis.io/docs/latest/develop/reference/eviction/)
- [Redis key expiration](https://redis.io/docs/latest/develop/use/keyspace/)
- [INFO command](https://redis.io/docs/latest/commands/info/)
- [MEMORY USAGE command](https://redis.io/docs/latest/commands/memory-usage/)
- [SCAN command](https://redis.io/docs/latest/commands/scan/)
