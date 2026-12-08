# DEL, UNLINK, and Choosing How to Delete Large Data in Redis

> **Chapter:** Key Design  
> **Scope:** Deleting keys and large datasets in Redis Open Source; relationships between data structures, command latency, memory reclamation, TTL, batch deletion, Redis Cluster, and Java clients.

In Redis, deleting a key is not just removing a name from the keyspace. If a key holds a Hash with millions of fields, a large Set, or a Sorted Set with many members, Redis must also reclaim the memory of that data structure. Choosing the wrong deletion method can increase latency for cache reads, session updates, or queue processing on the same instance.

The two primary commands are **`DEL`** and **`UNLINK`**. Both ensure the key no longer exists for subsequent access commands once the operation completes, but they differ in how Redis handles resource reclamation. This lesson explains when to use each command, when to let TTL expire naturally, and how to organize bulk deletion jobs while keeping system load under control.

After this lesson, you will be able to:

- Distinguish removing a key from the keyspace from reclaiming value memory regions.
- Explain the complexity of `DEL` and `UNLINK` for Strings, Hashes, Lists, Sets, and Sorted Sets.
- Choose cleanup approaches for caches, temporary data, large datasets, and retired namespaces.
- Design a key-scanning workflow with `SCAN` and bounded batch deletion.
- Evaluate impacts on p95/p99 latency, memory, background freeing threads, TTL, and Redis Cluster.
- Use Jedis to perform controlled deletions and identify accidental deletion races with concurrent writes.

## 1. Logical Deletion and Memory Reclamation Are Two Different Steps

Suppose Redis stores:

```text
cache:catalog:v4:product:17  -> String JSON of a few KB
index:tags:shoes             -> Set with 300,000 members
ranking:season:2026          -> Sorted Set with 2,000,000 members
cart:user:17                 -> Hash with 30 fields
```

From the application's perspective, a delete operation must prevent Redis from returning stale data when clients access the key. On the server side, however, Redis must also free the internal structures occupying RAM. Separating these two stages clarifies the difference between `DEL` and `UNLINK`:

```mermaid
flowchart LR
    A[Key exists in keyspace] --> B[Remove key from keyspace]
    B --> C[Key is no longer accessible]
    B --> D[Free data structures]
    D --> E[Memory can be reused]
```

With `DEL`, freeing complex structures typically happens synchronously during command execution. With `UNLINK`, Redis detaches the key from the keyspace immediately inside the command and can offload expensive value deallocation to background tasks. After a successful `UNLINK`, a subsequent `GET`, `EXISTS`, `HGET`, or `ZSCORE` sees that the key does not exist, even though RAM may not yet be fully reclaimed.

**Distinguish three events:**

1. **Key is logically deleted:** subsequent commands cannot read the old value using that key name.
2. **Old object is freed:** data structure memory is returned to Redis's allocator.
3. **Process RSS drops:** the operating system actually reclaims memory pages. This third event may happen later or not immediately because the allocator retains memory for reuse and due to fragmentation.

Therefore, `EXISTS key` returning `0` or `UNLINK` returning `1` cannot be taken as proof that the operating system has reclaimed all RAM.

## 2. `DEL`: Synchronous Key Removal and Value Reclamation

Syntax:

```redis
DEL key [key ...]
```

Example:

```redis
SET lab:delete:flag ready
DEL lab:delete:flag
EXISTS lab:delete:flag
```

The return value of `DEL` is **the number of keys that existed and were removed**. Nonexistent keys are not counted. Thus `DEL lab:delete:missing` returning `0` is a valid result, not a Redis error. Multiple keys can be passed in a single command:

```redis
DEL cache:user:17 cache:user:18 cache:user:19
```

For small keys, `DEL` is usually fast enough and straightforward. Problems arise when values contain many nested structures to free. Redis command documentation describes `DEL` complexity along two dimensions: the number of keys passed and the work required to free each key's value.

| Deleted Data | Commonly Described Algorithmic Cost | Meaning |
| --- | --- | --- |
| One String key | `O(1)` per command docs | Even though a String value can be very large, actual memory cost still matters |
| One Hash key | `O(M)` where `M` is field count | Many elements can require substantial deallocation work |
| One List key | `O(M)` where `M` is element count | Very long lists can cause slowdowns |
| One Set key | `O(M)` where `M` is member count | Can affect response times for other clients |
| One Sorted Set key | `O(M)` where `M` is member count | Must free associated internal structures |
| Multi-key `DEL` | Depends on key count and total freeing cost | A command with 10,000 keys must not be treated as `O(1)` work |

Here `M` is the number of elements **inside a single key**, distinct from the number of keys passed to the command. You cannot assume a `DEL` is cheap merely because the command names only one key.

### 2.1. Why Can `DEL` Spike Latency?

Redis processes the logic of most commands on the main execution thread. If a synchronous command must traverse and free a huge number of elements, other requests on the same Redis node may have to wait. For example, a service calls `DEL huge:hash` while applications are continuously issuing `GET cache:session:*`; one large cleanup operation can stretch response times for normally fast commands.

The critical metric is **p95/p99 latency**: a few large deletions per minute may barely move the average while still causing noticeable slow-request spikes. Big-O complexity helps spot risk; actual duration depends on element count, internal representation, allocator, CPU, and Redis load.

### 2.2. When Is `DEL` Appropriate?

`DEL` is usually the clear choice if:

- Keys are small, such as a flag, a short string, or a Hash with a few fields.
- Few keys need deletion and each value's size has been evaluated.
- Simplicity is preferred, reclamation work is negligible, and execution time can be observed and controlled.
- The application needs immediate key removal and does not require separate background cleanup for large data.

`DEL` is not wrong for every large key. However, for high-cardinality collections or bulk deletions during peak hours, consider `UNLINK` and deletion rate control.

## 3. `UNLINK`: Fast Key Removal with Potentially Asynchronous Memory Freeing

Syntax:

```redis
UNLINK key [key ...]
```

`UNLINK` has been available since Redis 4.0. It removes keys from the keyspace during command processing, while freeing costly objects can be handed off to **lazy freeing** on background threads. Per the command documentation, detaching a key from the keyspace is roughly `O(1)` per key, while the actual background freeing work still scales with object size.

```mermaid
sequenceDiagram
    participant Client as Application
    participant Redis as Redis Command Handler
    participant Worker as Lazyfree Worker
    Client->>Redis: UNLINK huge:hash
    Redis->>Redis: Remove key from keyspace
    Redis-->>Client: 1 (key removed)
    Redis->>Worker: Offload large value cleanup if eligible
    Worker->>Worker: Free memory of old structure
    Note over Client,Worker: Success response can arrive before memory is fully reclaimed
```

**Not every object is guaranteed to be offloaded to the background.** Redis may free cheap values directly inline, while complex objects are scheduled for background cleanup depending on thresholds and Redis version. Still, for very large collections, `UNLINK` is typically worth considering to reduce synchronous blocking time.

Example:

```redis
UNLINK index:tags:shoes
EXISTS index:tags:shoes
```

After a successful `UNLINK`, `EXISTS` returns `0` even though `used_memory_rss` may not have dropped yet. The return value of `UNLINK` is also **the number of keys removed**, not the count of freed fields/members or reclaimed RAM bytes.

### 3.1. `UNLINK` Does Not Make the Work Free

Deleting a Set with millions of members still requires freeing those objects eventually. `UNLINK` mainly shifts *when* and *where* the heavy work happens to avoid blocking the main command thread. If an application continuously `UNLINK`s many giant keys, the background cleanup queue can grow, increasing CPU load, temporarily retained memory, resource contention, and RAM reclamation lag.

Especially when Redis approaches `maxmemory`, logically deleting many keys and waiting on background freeing may mean actual memory does not drop immediately. Do not assume `UNLINK` instantly resolves out-of-memory risk. Monitor load, eviction behavior, memory headroom, and whether background workers are keeping up.

### 3.2. Direct Comparison of `DEL` and `UNLINK`

| Criterion | `DEL` | `UNLINK` |
| --- | --- | --- |
| Key disappears from keyspace | During command execution | During command execution |
| When command returns success | Key is deleted; synchronous reclamation along `DEL`'s execution path is complete | Key is detached from keyspace; large-value freeing may continue in the background |
| Return value | Number of keys deleted | Number of keys removed from keyspace |
| Small String/value keys | Usually fast | Usually fast too; async benefit may be negligible |
| Very large Hash/Set/ZSet/List | Can hold the command thread for a long time | Typically reduces synchronous time of large deallocations |
| Background resource impact | Executed primarily inline during command | Can generate lazyfree background work |
| When run in bulk | Must cap key count and per-key cost | Still requires batching, rate limiting, and backlog monitoring |
| Transaction semantics across deletes | Each call is one Redis command; separate batches do not form one transaction | Same; a batch of `UNLINK` calls does not make the whole cleanup program atomic |

When deleting a single small Hash, `DEL` is usually fine. When deleting a Sorted Set of several million members to rotate a season, `UNLINK` is typically better suited because Redis can continue serving normal commands while cleaning up the old data.

## 4. Rules for Choosing Commands by Business Goal

| Scenario | Suggested Approach | Rationale and What to Check |
| --- | --- | --- |
| Delete one small String cache key | `DEL` or `UNLINK` | Minimal cost; follow system convention |
| Delete a very high-cardinality Hash/Set/Sorted Set | Prefer evaluating `UNLINK` | Reduces risk of long synchronous deallocation |
| Delete 500,000 small keys | `SCAN` + bounded-batch deletion | Total key count is still huge; must throttle bandwidth/commands |
| Auto-expiring session or cache data | Set TTL on write | Reduces need for manual scan jobs; still evaluate expiration rate |
| Retire an entire cache/index version | Switch app to a new versioned namespace, then clean up old version in a controlled way | Avoids accidentally deleting newly recreated data |
| Clear a completely dedicated test database | Consider `FLUSHDB ASYNC` if exact target and authorized | Deletes **the entire DB**; unsuitable for prefix cleanup in a shared DB |
| Redis Cluster with keys spread across nodes | Iterate/delete per node or use cluster-aware APIs | `SCAN` is local per node; cross-slot multi-key calls must be handled properly |
| Memory is near limit | Watch `INFO memory`, lazyfree rate, and maxmemory policy before/after | `UNLINK` does not guarantee immediate RSS reduction |

Simple decision flow:

```mermaid
flowchart TD
    A[Need to delete data] --> B{Does data have a natural TTL?}
    B -->|Yes| C[Set TTL at creation time]
    B -->|No / need immediate delete| D{Single key or many keys?}
    D -->|Single key| E{Very large value / many elements?}
    E -->|No| F[DEL or UNLINK]
    E -->|Yes| G[Prefer UNLINK and monitor memory]
    D -->|Many keys| H[SCAN right scope + delete in batches]
    H --> I{Can keys be rewritten while scanning?}
    I -->|Yes| J[Versioned namespace or lifecycle coordination]
    I -->|No| K[Rate-limit and measure latency]
```

TTL and active deletion are not complete substitutes for one another. If data must vanish immediately due to an application event, it must be logically deleted immediately. If cache entries only need to expire after an interval, configuring a TTL is usually simpler and requires less management than running a `SCAN` job every minute.

## 5. TTL, Expiration, and Other Deletion Paths

### 5.1. Finite-Lifetime Data: Set TTL at Write Time

Redis supports per-key TTLs. For example, setting a String cache to live at most 300 seconds:

```redis
SET cache:article:17 "{...}" EX 300
TTL cache:article:17
```

TTL is a property of the **key**, not arbitrarily applicable to individual Hash fields across all Redis versions. Newer Redis releases offer separate field-expiration features, so verify your version and data model; never assume all Hashes share the same field-level TTL API.

Redis checks expiration both on key access and via active background sampling. Thus a logically expired key might not be physically freed at the exact millisecond of expiration, especially under load or when many keys expire simultaneously. Server lazyfree settings for expiration can also affect reclamation cost.

### 5.2. `EXPIRE key 0` and `DEL` Are Not Like Waiting for TTL

Example:

```redis
EXPIRE cache:article:17 0
```

With a non-positive timeout, Redis deletes the key immediately under instant-expiration semantics. This is not a way to spread cleanup load into the future. Deletion behavior may depend on server lazyfree settings per version; when the goal is controlled deletion of a large collection, calling `UNLINK` explicitly communicates intent more clearly.

Setting many keys to expire at the exact same timestamp can also trigger a heavy spike of expiration work. For large caches, consider adding controlled TTL jitter to reduce simultaneous expirations, provided business requirements allow it.

### 5.3. Eviction Is Not a Data Cleanup Plan

If `maxmemory` is configured, Redis can apply an eviction policy when reaching the threshold. Eviction depends on policy configuration, such as `allkeys-lru` or another variant. It is a memory-protection mechanism for suitable workloads, **not a substitute** for lifecycle management or namespace cleanup. Do not expect Redis to choose the exact right business keys to remove when RAM hits its limit.

## 6. Deleting Many Keys: Why Not `KEYS` Followed by One Big `DEL`?

An intuitive approach is:

```redis
KEYS cache:old:*
```

and then deleting the entire returned list at once. The problem is that `KEYS` scans the keyspace in **a single execution** and can return a huge payload, degrading latency for other clients. Switching to `SCAN` spreads traversal across multiple calls:

```redis
SCAN 0 MATCH cache:old:* COUNT 200
```

Redis returns a **new cursor** and a list of discovered keys. The client keeps calling `SCAN` with the new cursor until `0` is returned. `COUNT 200` is only a work hint for Redis per step; it does not guarantee exactly 200 keys. With `MATCH`, an iteration may return zero keys even while the cursor is not yet `0`.

Overall complexity to traverse the entire keyspace remains proportional to the keys inspected, roughly `O(N)` for a full scan pass. The benefit is that you can **chunk, observe, pause, and throttle** instead of forcing Redis to do everything in one long command.

### 6.1. Example Scan-and-Batch-Delete Workflow

Suppose a service has stopped writing to the `cache:old-v4:*` namespace and wants to reclaim old keys:

```text
cursor = 0
repeat:
    (nextCursor, keys) = SCAN cursor MATCH cache:old-v4:* COUNT 200
    for each chunk of keys with bounded size:
        UNLINK chunk
    record metrics; optionally pause / rate-limit
    cursor = nextCursor
until cursor == 0
```

This is **algorithmic pseudocode**, not syntax to paste straight into `redis-cli`.

Conditions to keep the job safe and controllable:

1. **Verify the exact database/node and prefix;** dry-run by reading only a few batches before enabling deletion.
2. **Bound the key count per `UNLINK`**, starting with a small batch size and measuring rather than passing hundreds of thousands of keys in one command.
3. **Cap batches/second or bytes/second** to preserve headroom for production traffic.
4. **Tolerate duplicate keys from `SCAN`**: `UNLINK` on an already-deleted key returns `0`; count actually deleted keys from command results rather than scanned key counts.
5. **Do not treat SCAN as a snapshot**: keys added, modified, or deleted during the scan can affect results.
6. **Support stop/resume, auditing, and monitoring**: keys discovered, keys deleted, per-batch duration, Redis latency, and memory.

### 6.2. Racing with Writes: Risk of Deleting New Data by Mistake

`SCAN` only reports key names as observed at that moment. Between when the scan sees `cache:product:17` and when the job executes `UNLINK cache:product:17`, another request may **overwrite that key with fresh data**. The subsequent delete then wipes out the new value as well.

```mermaid
sequenceDiagram
    participant Cleanup as Cleanup worker
    participant App as Application
    participant Redis as Redis
    Cleanup->>Redis: SCAN finds cache:product:17
    Redis-->>Cleanup: cache:product:17
    App->>Redis: SET cache:product:17 new-value
    Redis-->>App: OK
    Cleanup->>Redis: UNLINK cache:product:17
    Redis-->>Cleanup: 1
    Note over App,Redis: The newly written value was deleted too
```

`UNLINK` addresses memory freeing cost, **not race conditions**. For critical data or hot caches experiencing concurrent writes, use lifecycle-level solutions:

- Use **versioned namespaces**, such as `cache:v4:*` and `cache:v5:*`; upgrade the application to `v5`, stop all writers to `v4`, and only then scan and delete `v4`.
- Mark the old dataset as retired and apply an appropriate TTL so it expires naturally after the transition window.
- When you must delete a key only if its value/version still matches, use an atomic compare-and-delete via script/function or an appropriate conditional mechanism; exact handling requires checking permissions, schema, and complexity.

Never treat a shared prefix like `cache:*` as safe to wipe if multiple services write into it. **Key naming design and namespace ownership determine cleanup safety.**

### 6.3. Why Is Batching Still Needed with `UNLINK`?

A single `UNLINK` command can take many keys, and detaching from the keyspace still has per-key cost. Passing hundreds of thousands of keys in one command remains heavy work, adding protocol/input parsing overhead, metadata handling, and background queue pressure. Bounded batches give Redis room to serve other clients between steps; cleanup speed is tuned according to observed p99 latency and memory.

## 7. Redis Cluster, Keyspace, and Deletion Scope

In Redis Cluster, keys are distributed by **hash slot** across multiple nodes. Running `SCAN` on a connection to one node only traverses that node's key range; you cannot scan the entire cluster with a single `SCAN` loop against one arbitrary endpoint.

When deleting keys across multiple slots, multi-key commands like `DEL key1 key2` or `UNLINK key1 key2` can be rejected with a `CROSSSLOT` error if the keys do not share a slot, depending on routing and cluster protocol. Cluster-aware applications should group keys by node/slot or issue per-key deletes through a properly routing client. Do not take single-command multi-key syntax from standalone Redis and assume it works across every cluster setup.

Example of two keys with the same **hash tag**:

```text
cache:{tenant17}:profile:1
cache:{tenant17}:profile:2
```

They hash to the same slot, allowing certain multi-key commands across that group. However, intentionally forcing **all keys** under one hash tag just to simplify deletion creates hot slots and defeats load distribution. Shard/slot design must balance multi-key access needs, memory distribution, and cleanup strategy.

During resharding or failover, the set of keys on each node can change. A cluster scan job needs topology-change detection, re-scanning of missed ranges, and idempotent deletion. If absolute completeness is required, a `SCAN` pass running concurrently with migrations and writes will not guarantee it on its own.

## 8. Broad-Scope Deletion Commands: `FLUSHDB` and `FLUSHALL`

Redis supports:

```redis
FLUSHDB ASYNC
FLUSHALL ASYNC
```

`FLUSHDB` removes every key in the **currently selected database** on that instance; `FLUSHALL` removes data across **every database** on the instance. The `ASYNC` option allows asynchronous memory reclamation for data present when the command starts. The `SYNC` option requests synchronous cleanup; the default also depends on the Redis version's lazyfree configuration.

These two commands have broad blast radii and are unsuitable for deleting a cache prefix in a shared database. Redis Cluster only supports the default logical database, and running on one node does not automatically flush every node in the cluster. Even `FLUSHDB ASYNC` is not a solution for deleting a business-filtered subset of keys.

Choose `FLUSHDB`/`FLUSHALL` only when **the entire scope of data** is genuinely authorized for wiping under an approved operational procedure; never put them in periodic cleanup scripts simply because they are fast. In the practice lab at the end, do not use these commands.

## 9. Lazyfree Configuration and Impact on Overwrites/Expirations

Beyond `UNLINK`, Redis offers lazy freeing options for several automatic or indirect deletion paths. Common parameters:

| Parameter | Typical Effect | Notes |
| --- | --- | --- |
| `lazyfree-lazy-user-del` | Lets user-issued `DEL` commands use lazy deletion where applicable | Version-dependent; do not assume `DEL` is always synchronous if enabled |
| `lazyfree-lazy-expire` | Frees expired key values lazily | Does not change when a key becomes logically expired |
| `lazyfree-lazy-eviction` | Frees evicted key values lazily | Still governed by `maxmemory` policy and RAM pressure |
| `lazyfree-lazy-server-del` | Uses lazy freeing for certain implicit server deletes/overwrites | Measure when workloads overwrite large values |
| `lazyfree-lazy-user-flush` | Affects default behavior of flush commands without explicit `ASYNC`/`SYNC` | Version and configuration determine actual behavior |

To inspect active settings (with an administrative account):

```redis
CONFIG GET lazyfree-*
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

**Do not blindly enable every lazyfree flag.** Offloading to background threads can shorten command execution time while shifting work to background threads and delaying memory reclamation, affecting operations under very large deletion batches. Understand latency targets, memory headroom, background worker throughput, and Redis version before deciding.

### 9.1. Generating Cleanup Work Without Calling `DEL`

An application might repeatedly `SET` the same key with large values, replacing the old value each time. Depending on internal representation and lazyfree settings, freeing the old value can increase command latency or background cleanup backlogs. Therefore, monitor large keys not only around `DEL`, but also during overwrites, TTL expirations, and evictions.

## 10. Java Example with Jedis: Deleting a Key or a Batch

In Java applications using Jedis, `unlink` can be called directly if supported by the library version. This example assumes `JedisPool` was initialized at application startup and Redis endpoints/ACL/TLS are configured elsewhere.

```java
import java.util.List;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public class CacheCleanup {
    private final JedisPool pool;

    public CacheCleanup(JedisPool pool) {
        this.pool = pool;
    }

    public long evictOneLargeKey(String key) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.unlink(key);
        } // Return connection to pool.
    }

    public long evictSmallBatch(List<String> ownedKeys) {
        if (ownedKeys.isEmpty()) {
            return 0L;
        }
        if (ownedKeys.size() > 100) {
            throw new IllegalArgumentException("Only batches up to 100 keys are allowed");
        }
        try (Jedis jedis = pool.getResource()) {
            return jedis.unlink(ownedKeys.toArray(new String[0]));
        }
    }
}
```

This example highlights the need to **enforce batch size limits at the API boundary**. It is illustrative code for standalone Redis without scanning, prefix-ownership validation, retries, or distributed job coordination. In production code, allow only keys within namespaces owned by the service; never pass arbitrary untrusted user input as key names to a delete method.

### 10.1. Scanning and Cleaning an Old Namespace with Jedis on Standalone Redis

The following pattern is useful when writes have **stopped** to an old versioned prefix. It uses `SCAN`, caps batch sizes, and counts deleted keys. Pacing/rate limiting and checkpointing across runs depend on the actual job framework.

```java
import java.util.List;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.params.ScanParams;
import redis.clients.jedis.resps.ScanResult;

public class OldNamespaceCleanup {
    private final JedisPool pool;

    public OldNamespaceCleanup(JedisPool pool) {
        this.pool = pool;
    }

    public long removeOldCache() {
        String cursor = ScanParams.SCAN_POINTER_START;
        ScanParams params = new ScanParams().match("cache:retired-v4:*").count(100);
        long removed = 0;

        try (Jedis jedis = pool.getResource()) {
            do {
                ScanResult<String> page = jedis.scan(cursor, params);
                List<String> keys = page.getResult();

                // COUNT is only a hint: slice into chunks <= 100 even if one page returns more.
                for (int from = 0; from < keys.size(); from += 100) {
                    int to = Math.min(from + 100, keys.size());
                    List<String> chunk = keys.subList(from, to);
                    removed += jedis.unlink(chunk.toArray(new String[0]));
                }

                cursor = page.getCursor();
            } while (!"0".equals(cursor));
        }

        return removed;
    }
}
```

In real deployments, avoid holding a borrowed connection across a multi-hour cleanup job if the pool serves latency-sensitive traffic; consider a dedicated connection/job pool or worker. Add rate limiting, stop flags, metrics, timeouts, bounded retries, and per-instance cursor management. Because `SCAN` is not a consistent snapshot, `removed` is the sum of successful removals, **not an exact inventory count of the namespace at a fixed instant**. For Redis Cluster, this example must be adapted to scan each node and group keys by slot before deleting.

## 11. Measure Impact Rather Than Inferring from Big-O Alone

To verify whether `UNLINK` truly benefits your system, test with production-like data and load on a staging/test Redis instance. Never benchmark by deleting user data or running `KEYS *` on production Redis.

| Question | Useful Command/Metric | Limitation |
| --- | --- | --- |
| What structure is the key? | `TYPE key` | Returns data type only |
| What is the key's cardinality? | `HLEN`, `SCARD`, `ZCARD`, `LLEN`, `XLEN` | Counts elements; does not report exact memory bytes |
| How much memory does a key use? | `MEMORY USAGE key` | Estimated for aggregates with default sampling; `SAMPLES 0` can be expensive |
| How much RAM is Redis using? | `INFO memory` | Distinguish `used_memory` from `used_memory_rss` |
| Is there a lazyfree backlog? | Fields like `lazyfree_pending_objects` in `INFO memory` if supported | Value fluctuates and is only a snapshot |
| Are there slow commands? | `SLOWLOG GET` | Excludes network I/O |
| Latency spike during deletion? | `LATENCY DOCTOR`, client-side p95/p99 | Requires appropriate monitoring enabled and representative workload |
| Is data expiring or being evicted? | `INFO stats` | Cumulative counters; compare across intervals |

Example read-only inspection commands in a test environment:

```redis
TYPE lab:delete:bigset
SCARD lab:delete:bigset
MEMORY USAGE lab:delete:bigset
INFO memory
INFO stats
SLOWLOG GET 10
```

To compare `DEL` and `UNLINK`, create **two equivalent collections** on a test instance with identical type, cardinality, and element sizes. Run concurrent read/write traffic to observe other clients' latency, then delete one collection with `DEL` and the other with `UNLINK` in separate runs. Collect:

1. Delete command response time and p95/p99 latency of the concurrent workload.
2. `used_memory`, `used_memory_rss`, CPU usage, and lazyfree metrics if available.
3. Time until memory reclamation finishes after `UNLINK`, not just command response time.
4. Behavior across multiple deletion batches: whether queues grow persistently or Redis nears `maxmemory`.

Conclusions apply only to the tested Redis version, OS, allocator, and workload; never generalize a single measurement into a fixed speedup ratio for `UNLINK` over `DEL`.

## 12. Short Hands-On Lab on Test Redis

The goal is to observe logical deletion semantics and command outputs, then expand testing to large collections on a dedicated instance if an appropriate environment is available. All keys use the `lab:delete:` prefix.

### 12.1. `DEL` on a Small Key

```redis
SET lab:delete:flag ready
EXISTS lab:delete:flag
DEL lab:delete:flag
EXISTS lab:delete:flag
DEL lab:delete:flag
```

Expected: `EXISTS` before deletion returns `1`; first `DEL` returns `1`; `EXISTS` afterward returns `0`; calling `DEL` again returns `0`.

### 12.2. `UNLINK` on a Sample Collection

```redis
SADD lab:delete:bigset a b c d e f g h i j
SCARD lab:delete:bigset
UNLINK lab:delete:bigset
EXISTS lab:delete:bigset
UNLINK lab:delete:bigset
```

With 10 members, do not expect a noticeable latency difference between `DEL` and `UNLINK`; the example simply confirms identical key-deletion semantics. Background-freeing differences matter primarily for large aggregates.

### 12.3. Observing TTL and SCAN

```redis
SET lab:delete:ttl-item data EX 120
TTL lab:delete:ttl-item
SCAN 0 MATCH lab:delete:* COUNT 10
```

`SCAN` returns a new cursor. Keep iterating with the cursor if needed; one call is not guaranteed to show all keys. Observe `TTL` counting down over time while the key still exists.

### 12.4. Self-Check Questions

- If `UNLINK` returns `1`, is process RSS guaranteed to drop immediately? Why or why not?
- Why can `DEL` on a large Set slow down `GET` on another key?
- Does a single `SCAN MATCH lab:delete:*` pass guarantee returning each key exactly once?
- If the application recreates a key just found by `SCAN`, what can the cleanup job accidentally delete?
- Does setting a TTL replace the requirement to delete a key immediately when requested by a user?

When finished, delete only the remaining lab keys:

```redis
UNLINK lab:delete:flag lab:delete:bigset lab:delete:ttl-item
```

Do not run `FLUSHALL`, `FLUSHDB`, or `KEYS *` to clean up on a shared instance.

## 13. Mistakes to Avoid

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Using `DEL` on a multi-million-field Hash during peak hours | Synchronous command can cause latency spikes | Consider `UNLINK`, test first, and schedule/throttle cleanup |
| Assuming `UNLINK` freed all RAM upon returning `1` | Flawed memory headroom planning | Monitor lazyfree metrics and `INFO memory` over time |
| `KEYS prefix:*` followed by one giant `DEL` | Scanning and freeing run heavily in a few huge commands | Iterate with `SCAN`, batch, and rate-limit |
| Relying solely on `SCAN`'s `COUNT 100` to bound batches | A scan page can still return more than 100 keys | Slice returned results into small chunks yourself |
| Cleaning a cache prefix while writers still write new data | Accidentally deletes newly recreated keys | Use versioned namespaces, stop old writers, or compare conditionally |
| Deleting cross-slot keys in a single command on Redis Cluster | `CROSSSLOT` errors or missing nodes | Scan per node/slot and group commands appropriately |
| Treating `maxmemory` eviction as lifecycle cleanup | Required business keys may be evicted | Design TTLs, key namespaces, quotas, and storage strategy |
| Running `FLUSHALL` to delete a small namespace | Wipes all instance data | Delete only owned prefixes with scope-restricted workflows |
| Running background cleanup without rate limits | CPU/memory pressure, backlogs, poor p99 | Enforce batch, rate, time, and metric limits |

## 14. Safe Operational Workflow for Large Data

1. **Define the data scope:** instance, database, node/cluster, prefix, data type, key owner, and when data becomes obsolete.
2. **Measure before deleting:** use cardinality commands, sample memory usage, and check current load; estimate total key count and potential outlier large collections.
3. **Choose the right semantics:** for immediate removal of one large key, consider `UNLINK`; for natural lifetimes, use TTL expiration; for many keys, use `SCAN` + batching.
4. **Prevent old data from being rewritten:** switch to a versioned prefix, stop old writers, or apply conditional deletion checks.
5. **Bound the workload:** keys per batch, batch frequency, connections/jobs, and deadlines; avoid exhausting connection pools or running bulk cleanup inside an HTTP request.
6. **Monitor during and after deletion:** p95/p99 latency, `INFO memory`, CPU, lazyfree backlog, error rates, `SLOWLOG`, and actual deleted key counts.
7. **Verify business outcome:** old keys are no longer referenced, the app does not recreate the old prefix, new data remains intact; record cleanup audit logs.
8. **Ensure a recovery plan:** critical data must have backups or be reconstructible; never assume Redis provides a single undo operation for a key removed by `DEL`/`UNLINK`.

For caches, safely deleting keys does not automatically mean performance safety: when many keys are deleted simultaneously, requests can suffer simultaneous cache misses and slam the underlying database. Consider warm-up, TTL jitter, rebuild concurrency limits, and gradual rollout when replacing a cache version at scale.

## 15. Self-Check Questions

**Question 1.** How are `DEL` and `UNLINK` similar in keyspace semantics, and how do they differ in data structure reclamation?

**Question 2.** Deleting a small String key and a 2-million-member Sorted Set are both deleting one key. Why can the cost of `DEL` differ dramatically?

**Question 3.** After `UNLINK`, `EXISTS key` returns `0` yet process RSS has not dropped. Is this a contradiction? Name two reasons.

**Question 4.** Why is `SCAN` better than `KEYS` for large keyspace cleanup jobs, yet you still must limit `UNLINK` batch sizes and cannot treat scan results as a snapshot?

**Question 5.** A job `SCAN`s and finds `cache:profile:17`, the application writes a new value to that key, and then the job calls `UNLINK`. What happens, and what namespace design prevents this bug?

**Question 6.** In Redis Cluster, why can a program running `SCAN` on one node and deleting 100 arbitrary keys both miss keys and hit `CROSSSLOT`?

**Question 7.** When should TTL be set at key creation instead of running a cleanup job, and why is `EXPIRE key 0` not a way to spread cleanup load over time?

**Suggested answers:** (1) Both remove the key from the keyspace; `DEL` typically frees synchronously, while `UNLINK` can offload large objects to background freeing. (2) Collection reclamation complexity scales with element count. (3) Background lazyfree work may still be queued, or the allocator retains freed memory so RSS does not drop immediately. (4) `SCAN` splits traversal across calls, still scans overall, may return duplicates, and is not a snapshot; batch deletions need separate limits. (5) The newly written key can be deleted too; use versioned namespaces and stop old writers first. (6) Scan is node-local and multi-key cross-slot operations are restricted. (7) TTL fits finite-lifetime data; `EXPIRE 0` deletes immediately by command semantics.

## References

- [Redis `DEL` — syntax, complexity, and return value](https://redis.io/docs/latest/commands/del/)
- [Redis `UNLINK` — key removal and asynchronous data freeing](https://redis.io/docs/latest/commands/unlink/)
- [Redis `SCAN` — cursor, COUNT, MATCH, and scan guarantees](https://redis.io/docs/latest/commands/scan/)
- [Redis `EXPIRE` — TTL and key deletion upon expiration](https://redis.io/docs/latest/commands/expire/)
- [Redis `FLUSHDB` — ASYNC and SYNC options](https://redis.io/docs/latest/commands/flushdb/)
- [Redis `MEMORY USAGE` — sizing and sampling aggregate structures](https://redis.io/docs/latest/commands/memory-usage/)
- [Redis `INFO` — monitoring memory, CPU, and statistics](https://redis.io/docs/latest/commands/info/)
- [Redis Key eviction — maxmemory and key eviction policies](https://redis.io/docs/latest/develop/reference/eviction/)
- [Redis Cluster specification — hash slots and multi-key constraints](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)

Optimal choices must reflect your **Redis version**, lazyfree configuration, actual data representations, and business requirements. `UNLINK` is often helpful for large collections, but it does not replace proper key namespace design, TTLs, bounded deletion volume, and load testing in a production-like environment.
