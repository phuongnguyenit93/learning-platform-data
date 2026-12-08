# Memory Components: Data, Structures, and Buffers in Redis

## 1. Why Does 100 MB of Data Not Necessarily Cost Only 100 MB of RAM?

Redis serves data primarily from memory, but **the size of values sent by Java** does not equal the amount of RAM consumed by the Redis process. In addition to the bytes of a String, Hash, List, Set, Sorted Set, or Stream, Redis needs internal objects, hash tables, metadata, TTL, network buffers, replication state, and regions managed by the allocator.

For example, a learning system stores 1 million keys of the form `course:42:status -> "on"`. The total bytes of the `"on"` values is only about 2 MB, but the Redis process needs much more to hold **key names**, key/value objects, dictionary table entries, pointers, allocator bookkeeping, and spare capacity. If replicas, Pub/Sub, Streams, or AOF are also enabled, each type incurs its own cost.

```text
                             REDIS PROCESS MEMORY
  +----------------------------------------------------------------+
  | Dataset: key + value + metadata + internal representation      |
  |   Strings / Hashes / Lists / Sets / Sorted Sets / Streams      |
  +----------------------------------------------------------------+
  | Runtime overhead: hash tables, expires dict, client metadata   |
  +----------------------------------------------------------------+
  | Buffers: client input/output, Pub/Sub, replica, backlog, AOF   |
  +----------------------------------------------------------------+
  | Lua/Functions, module allocations, server management structures|
  +----------------------------------------------------------------+
  | Allocator: unused pages, fragmentation, resident allocations   |
  +----------------------------------------------------------------+
  | Fork/COW during RDB/AOF rewrite; stack, mappings, OS-level RSS |
  +----------------------------------------------------------------+

     Payload bytes != MEMORY USAGE(key) != used_memory != RSS
```

**Learning objectives:**

1. Separate payload, data structure overhead, key/TTL metadata, and connection buffers.
2. Recognize internal encodings (*encodings*) that cause two datasets with the same number of elements to consume different amounts of RAM.
3. Understand the differences between `used_memory`, `used_memory_rss`, dataset memory, allocator fragmentation, and copy-on-write (COW).
4. Know how to measure using `INFO memory`, `MEMORY STATS`, `MEMORY USAGE`, `OBJECT ENCODING`, and `CLIENT LIST`.
5. Distinguish maxmemory eviction from expiration and from missing data after failover.
6. Design keys, data structures, and buffer limits suitable for production Redis/Java.

The scope of this lesson is part of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module; the examples were written in Vietnamese and only operate on keys prefixed with `lab:` in a test environment. Specific values/encodings depend on the Redis version, build, 32/64-bit architecture, allocator, and data size. Do not treat illustrative thresholds as RAM guarantees.

## 2. Three Size Perspectives: Payload, Logical Allocation, and RSS

One thing needs to be clarified right from the start:

| Concept | What does it measure? | What is it used for? |
| --- | --- | --- |
| **Payload bytes** | The number of bytes of a string/field/value or business content before Redis wraps it. | Estimating raw data volume; usually lower than actual RAM. |
| **Per-key memory usage** | Estimated bytes associated with a key and value according to how Redis calculates it. | Comparing schemas and encodings for a single key. |
| **`used_memory`** | Bytes Redis has allocated through the memory allocator to serve data and runtime structures as measured by Redis. | Monitoring Redis budget and the `maxmemory` mechanism (with exceptions). |
| **`used_memory_rss`** | Resident Set Size of the process, recorded by the OS as being in RAM. | Monitoring actual RAM from the operating system's perspective. |
| **`used_memory_peak`** | The highest `used_memory` value recorded by Redis since the process started. | Detecting peak RAM usage, not current state. |
| **Allocator active/resident** | Allocator page regions that are active or resident. | Analyzing internal fragmentation and RAM regions retained by the allocator. |
| **Fork/COW** | Pages copied when Redis writes data while a child process is snapshotting/rewriting. | Estimating headroom for RDB/AOF rewrite. |

Do not immediately conclude a **memory leak** if `used_memory_rss > used_memory`. The allocator may retain pages that have already been freed in Redis logic; fragmentation and OS characteristics also make RSS higher. Conversely, there are special situations where RSS is close to/smaller than used allocation due to swapping/mapping, which must be cross-checked with OS/container metrics.

### A Useful Comparison

```text
Payload String:      20 bytes
Key name:            30 bytes
Per-key structure:    ... bytes
Allocator overhead:   ... bytes
Other runtime:        ... bytes
RSS/OS pages:         ... bytes
```

The lines with `...` are not fixed numbers. They depend on encoding, Redis version, and many other factors. Therefore, **measure on actual keys/schemas** rather than applying a blanket "Redis always costs 2×" multiplier to every application.

## 3. Layered Memory Cost Map

Redis RAM can be divided into five groups for investigation:

1. **Data and internal representations:** key names, value bytes, listpack/hashtable/skiplist/radix tree, object metadata.
2. **Management metadata:** keyspace dictionary, expires structures, internal tracking, replication state, client state.
3. **Dynamic buffers:** input/output of clients, Pub/Sub/slow consumers, replica output/backlog, AOF buffer.
4. **Server-side code and modules:** Lua/Functions, script/function libraries, product-specific module allocations/indices.
5. **Allocation discrepancies and OS:** allocator fragmentation, RSS overhead, copy-on-write, memory of child processes during snapshot/rewrite.

**Some groups overlap in metrics.** For example, output buffers may already be counted in `used_memory` and represented again in `MEMORY STATS` statistics. Do not manually add `used_memory + clients.normal + overhead.total` and call that total RAM: you will **double-count**.

### Common Scenarios

| Symptom | Area to suspect first |
| --- | --- |
| Millions of short keys, 1–3 character values | Overhead of keys/entries/hash tables and allocator |
| Hash with thousands of tiny fields | Encoding, conversion thresholds, and field/value length |
| Slow Pub/Sub subscriber | Client output buffer and unread backlog |
| A replica disconnecting continuously | Replication buffer, backlog, and resync |
| RSS RAM increases after deleting data | Fragmentation, allocator pages not returned to OS |
| RSS spikes sharply during `BGSAVE` | Fork/copy-on-write or disk/IO causing child to live long |
| Long Stream with many pending entries | Stream entries and consumer group/PEL metadata |
| RedisJSON/Search module enabled | Module indexes, parser/cache, and module data |

To diagnose accurately, measure **before and after a controlled change** under the same workload.

## 4. Key/Value Objects in Redis: Why Keys Also Cost RAM

Redis stores data in a keyspace dictionary. A key typically requires:

- **Key name:** a byte sequence such as `app:course:42:title`, stored using an internal string representation.
- **Entry in the dictionary:** a structure mapping from key to value, pointers, and hash table buckets.
- **Value object or internal representation:** may be an optimized integer, raw String, hashtable, listpack, quicklist, skiplist, or another structure.
- **Information attached to the key:** such as TTL in the expires system, object management metadata, and allocator metadata.
- **Spare capacity when the dictionary grows:** when the table is resized/rehashed, additional temporary memory may be incurred.

**A small value does not eliminate the key overhead.** Therefore, 1 million independent keys, each holding one short field, can use more RAM than a consolidated set of Hashes, even though the total number of business field/value pairs is nearly identical.

```text
Design A: one million keys
  profile:1:name -> "A"
  profile:1:city -> "H"
  profile:2:name -> "B"
  ...

Design B: one Hash per profile
  profile:1 -> { name:"A", city:"H" }
  profile:2 -> { name:"B", city:"..." }
```

Design B can reduce key count and overhead, but **is not automatically better in every case**: per-field TTL, load scope, hash slots, concurrent access, and Hash size also affect the choice.

### TTL Adds Extra Cost

Redis stores expiration information at the **key** level; keys with a TTL usually have extra expires metadata/management compared to keys without a TTL. The `EXPIRE` command applies to the entire key (Hash/List/Stream), and does not automatically create an independent TTL for each field or each entry of a List/Stream. Some Redis versions support hash field expiration, but this is a specific capability that needs to be verified—do not assume every Redis has it.

```redis
SET lab:course:42 "active"
MEMORY USAGE lab:course:42
EXPIRE lab:course:42 3600
TTL lab:course:42
MEMORY USAGE lab:course:42
```

On a small dataset, measured differences can be masked by allocator rounding and encoding, so do not take **one sample key** and multiply linearly to conclude the total TTL overhead across the entire system.

## 5. String: Identical Content Can Still Have Different Encodings

Redis String is a flexible type: it can hold UTF-8 strings, binary bytes, or integer values represented as strings. Redis uses internal representations such as:

| Common encoding | Idea | When useful |
| --- | --- | --- |
| `int` | Certain integer values are represented as integers rather than a full string buffer. | Counters and integers meeting internal conditions. |
| `embstr` | Object and short String data reside in an optimized allocation layout. | Short strings, reducing allocator overhead. |
| `raw` | String stored in a separate buffer suitable for larger/mutable content. | Long strings or after certain modification operations. |

Test on a lab Redis instance:

```redis
SET lab:memory:string:int 12345
SET lab:memory:string:short hello
SET lab:memory:string:long "mot-chuoi-co-do-dai-lon-hon-nhieu-so-voi-chuoi-ngan"
OBJECT ENCODING lab:memory:string:int
OBJECT ENCODING lab:memory:string:short
OBJECT ENCODING lab:memory:string:long
MEMORY USAGE lab:memory:string:int
MEMORY USAGE lab:memory:string:short
MEMORY USAGE lab:memory:string:long
```

Do not try to memorize a single `embstr` byte threshold that applies to every Redis version. Encodings can differ when internal optimizations change. For integers, `INCR`/`DECR` operations can preserve the optimized representation, but valid values, overflow, and how Redis handles non-numeric strings must be checked.

**RAM size is not proportional one-to-one with the number of Vietnamese characters**: Strings transmitted over RESP are bytes; UTF-8 characters can be multiple bytes long. The appropriate measure is **byte length**, not just Java's `String.length()` (which counts UTF-16 code units).

## 6. Hash: Small Listpack and Hashtable as It Grows

Redis Hash is suitable for storing multiple fields of an object, for example:

```redis
HSET lab:memory:profile:42 name "An" city "Ha Noi" level "3"
HLEN lab:memory:profile:42
OBJECT ENCODING lab:memory:profile:42
MEMORY USAGE lab:memory:profile:42
```

A small Hash can often use **listpack**, packing fields/values more compactly than a hashtable per field. When a Hash exceeds thresholds on **number of entries** or **field/value length**, Redis can convert to a hashtable to support larger operations and sizes.

Configuration parameters that may exist in applicable versions:

```redis
CONFIG GET hash-max-listpack-entries
CONFIG GET hash-max-listpack-value
```

**Do not arbitrarily change thresholds in production** just because listpack looks compact: a large listpack can make certain scan/modification operations incur higher CPU cost. Converting the encoding to hashtable increases overhead, but is usually more suitable for large field counts or data with long fields/values.

### The 100,000-Attribute Problem

Two ways to store:

- 100,000 String keys: `profile:42:fieldName` for each attribute.
- One large Hash: `profile:42` with 100,000 fields.

The second approach **does not necessarily save as much RAM as multiple small Hashes** because a large Hash may have already converted to hashtable, while also making the key very hot and making deletion/migration harder. Benchmark splitting Hashes by entity/shard and actual access patterns.

### Per-Profile TTL

If using `EXPIRE lab:memory:profile:42 3600`, the TTL applies to **the entire Hash key**. Designing to "bundle every profile of an entire tenant into one Hash" makes different TTL policies across profiles difficult; do not optimize bytes alone while ignoring data lifecycle.

## 7. List: Quicklist and Listpack

Redis List in modern versions is typically based on **quicklist**: a linked list of nodes containing **listpacks** that pack multiple elements. This balances operations at both ends and reduces overhead compared to one node per element.

```redis
RPUSH lab:memory:list job-001 job-002 job-003
LLEN lab:memory:list
OBJECT ENCODING lab:memory:list
MEMORY USAGE lab:memory:list SAMPLES 0
```

**Components that consume RAM:**

- Bytes of each element inside the listpack.
- Headers/metadata of the listpack and quicklist nodes.
- Pointers and bookkeeping of list nodes.
- Spare capacity/allocator rounding; compression if available and configured.

Redis has parameters such as `list-max-listpack-size` and `list-compress-depth` on applicable versions. Internal compression can save RAM for infrequently accessed elements, but consumes CPU and changes latency measurements. **Do not assume compression is always good for a hot queue**.

`LRANGE` returning many elements also has **reply buffer and Java heap costs**, separate from the RAM of the List key itself. A List of 1 million jobs might be fine for server RAM at a given point, but `LRANGE 0 -1` from 100 concurrent clients creates huge buffers/traffic; paginate/limit batches when reading.

## 8. Set: Intset, Listpack, and Hashtable

Set stores unique elements. Common encodings depend on the dataset and Redis version:

- **`intset`** when applicable for integer values and entry count thresholds.
- **`listpack`** for certain small sets depending on capability/version support.
- **`hashtable`** for large sets or sets with elements that cannot be compactly represented.

Try:

```redis
SADD lab:memory:set:ints 1 2 3 4
SADD lab:memory:set:words alpha beta gamma
OBJECT ENCODING lab:memory:set:ints
OBJECT ENCODING lab:memory:set:words
MEMORY USAGE lab:memory:set:ints
MEMORY USAGE lab:memory:set:words
```

Redis may have options `set-max-intset-entries`, `set-max-listpack-entries`, or `set-max-listpack-value` depending on the version. **Check `CONFIG GET` on the actual server** instead of assuming every setting always exists.

### Large Sets Cost More Than Just Member Bytes

A Set with 1 million String UUIDs can require hashtable entries, buckets, and internal allocations. Total RAM does not equal `1,000,000 × 36 bytes`. If a set is extremely large and accessed across different shards, consider key partitioning to balance hot keys and eviction/TTL policies; however, partitioning also complicates `SINTER`/`SUNION` and same-slot requirements in Redis Cluster.

## 9. Sorted Set: Score, Member, and Index Structures

Sorted Set holds unique members with a score for ranking. For small sets, Redis may use listpack; for large sets, a common representation includes **a skiplist and a dictionary** to support member/range lookups.

```redis
ZADD lab:memory:leaderboard 100 alice 120 bob 150 carol
ZCARD lab:memory:leaderboard
OBJECT ENCODING lab:memory:leaderboard
MEMORY USAGE lab:memory:leaderboard
```

Costs include:

1. Member bytes and score.
2. Skiplist nodes/levels or the corresponding compact encoding.
3. Dictionary for looking up members.
4. Key metadata, allocator overhead, and buffers when returning ranges.

Encoding-related thresholds often include `zset-max-listpack-entries` and `zset-max-listpack-value` on supported Redis versions.

**Do not use a Sorted Set just because you need to store an unordered set.** If the application never requires scores/ordering/ranks, Set may be more appropriate and generally avoids ranking index overhead. However, benchmark with actual structures and queries.

`ZRANGE ... WITHSCORES` on a very long leaderboard can cause large buffers/latency; retrieve top-N or bounded pages of results instead.

## 10. Streams: Entries and Consumer Group Metadata

Redis Stream typically uses a **radix tree** combined with **listpacks** to organize entries with ordered IDs. When consumer groups are used, Redis also stores group metadata, consumers, and a **Pending Entries List (PEL)** to manage messages delivered but not yet ACKed.

```redis
XADD lab:memory:events * type order.created id 42
XADD lab:memory:events * type order.paid id 42
XLEN lab:memory:events
XINFO STREAM lab:memory:events
MEMORY USAGE lab:memory:events SAMPLES 0
```

If creating a test group:

```redis
XGROUP CREATE lab:memory:events group:demo 0
XREADGROUP GROUP group:demo worker-a COUNT 2 STREAMS lab:memory:events >
XPENDING lab:memory:events group:demo
MEMORY USAGE lab:memory:events SAMPLES 0
```

**Measuring before and after** can show the added consumer-group/PEL metadata cost. However, actual memory usage content depends on the version and how Redis accounts for nested allocations; do not assume a single measurement sample can isolate exact PEL bytes.

### Retention Changes Both Memory and Recoverability

```redis
XTRIM lab:memory:events MAXLEN ~ 1000
```

Trimming reduces the number of retained entries, but **does not mean** all consumer groups have finished processing. If entries that are still pending are deleted, workers may lose payloads needed for recovery; retention must be designed around the slowest consumer and pending/ACK handling policies.

**The TTL of a Stream key** when using `EXPIRE` is the TTL of **the entire key**, not an automatic per-message TTL. When Redis Streams serve as a critical task queue, memory, retention, persistence, and RPO/RTO form a single unified problem.

## 11. Overhead of Many Small Keys and Namespace Design

Suppose we need to store 1 million boolean states:

```text
Design A: 1 million String keys
  feature:user:000001 -> "1"
  feature:user:000002 -> "0"
  ...

Design B: grouped into Hashes
  feature:bucket:000 -> {000001: "1", 000002:"0", ...}

Design C: Bitmap on String
  feature:bitmap:000 -> bit offset per user
```

Design C can be very economical with dense IDs and simple booleans, but **is not always right**: sparse IDs can push bit offsets very far, creating huge Strings; per-user TTL is harder, and offset mappings need stability.

| Design | RAM saving potential | Trade-off |
| --- | --- | --- |
| Many String keys | Minimal structure decoding | High per-key overhead, many TTL entries |
| Hash by bucket/entity | Fewer keys, compact encoding available | Bucket/key-level TTL, hot keys, field lookup/encoding |
| Bitmap | Very compact for dense IDs and a single bit | Cannot arbitrarily support per-element data/TTL |
| Set | Easy membership lookup | Hashtable overhead if set is large, no field/value storage |
| Sorted Set | Supports rank/score | Ordering index costs more RAM in many workloads |

**Keep key names short yet still meaningful.** Longer key names can add significant RAM overhead across large key counts; however, shortening to the point where operations/tracing become impossible or tenant isolation is lost is usually counterproductive.

Redis Cluster has 16,384 hash slots. Grouping too many keys under one shared hash tag can cause a **hot slot/hot shard**; optimizing key count must not break load distribution and multi-key policies.

## 12. TTL, Expiration, and Memory Lifecycle

Setting a TTL typically increases expiration tracking metadata, but helps Redis remove data that is no longer valuable, such as sessions or temporary caches:

```redis
SET lab:memory:session:42 token-placeholder EX 120
TTL lab:memory:session:42
PTTL lab:memory:session:42
```

Redis uses a combination of **passive expiration** (detecting an expired key when accessed) and **active expiration** (proactively scanning/allocating work to delete expired keys). Therefore, a key that has reached its deadline may still occupy physical resources briefly if not yet reclaimed, depending on load and Redis mechanisms.

When a key is deleted/expired:

- The value is removed at the logical keyspace level.
- The allocator may keep pages in its pool for reuse; `used_memory` usually drops, but `used_memory_rss` does not necessarily drop immediately.
- Deleting large objects can cause latency if freed synchronously; lazyfree commands/configurations can offload part of the freeing work to a background thread.

### DEL and UNLINK

```redis
DEL lab:memory:string:short
UNLINK lab:memory:set:words
```

`DEL` deletes a key with memory freeing according to the command's semantics; `UNLINK` detaches the key from the keyspace immediately and allows actual memory reclamation **asynchronously** for eligible objects. `UNLINK` is often helpful for keys with large structures, but **is not** a deletion method that makes RSS drop instantaneously.

Options like `lazyfree-lazy-eviction`, `lazyfree-lazy-expire`, and `lazyfree-lazy-server-del` must be evaluated by Redis version/workload. They change **when and on which thread freeing runs**, without making business data inherently more durable.

## 13. Memory Allocator, Internal Fragmentation, and RSS

Redis typically uses an allocator such as **jemalloc** in many distributions, though the actual `mem_allocator` must be checked. When Redis allocates and then frees memory, the allocator may keep used pages for reuse.

```text
Redis used_memory
     |
     +-- logical allocations currently used by Redis
     |
Allocator active/resident
     |
     +-- chunks/pages currently remaining in allocator
     +-- gaps not yet returnable to OS (fragmentation)
     |
OS RSS
     |
     +-- resident pages of allocator, process mappings, stack, ...
```

Signs to distinguish:

- **`used_memory` increases and key count increases:** likely due to dataset growth.
- **`used_memory` is stable but `used_memory_rss` increases:** may be due to fragmentation, buffers/other RSS, fork/COW, or OS memory accounting.
- **`used_memory` drops sharply after deletion but RSS does not drop:** the allocator may be retaining pages; do not conclude Redis "did not delete keys".
- **`used_memory_peak` is higher than current:** only indicates that more memory was used in the past, not a memory leak.

Ratios such as `mem_fragmentation_ratio`, `allocator_frag_ratio`, `allocator_rss_ratio`, or `rss_overhead_ratio` help with analysis, but **should not be interpreted using a single threshold** while ignoring dataset size, OS, and allocator. For very small Redis instances, baseline overhead makes ratios look high even when the byte difference is negligible.

### Active Defragmentation

Some Redis versions allow active defragmentation (depending on allocator/build) to reduce fragmentation during operation, but it consumes CPU and can affect p99. Check settings before enabling:

```redis
CONFIG GET activedefrag
INFO memory
```

Do not configure active defrag just because you see `mem_fragmentation_ratio > 1` in one sample; monitor byte trends, workload, and OS.

## 14. Client Buffers: One Slow Connection Can Cost a Lot of RAM

Redis must receive commands from clients and hold replies waiting to be sent over the network. Therefore, a client connection incurs costs:

- Input/query buffer to hold unparsed/pending commands.
- Output/reply buffer to hold returned data that the client has not read yet.
- Connection metadata, Pub/Sub state, tracking, transaction, ACL, and other information.
- Specific buffers by client type and workload.

```text
Java A (normal reading) --- GET small key ---> Redis
                                |
                                +-- small reply --> returned quickly

Java B (slow network) --- LRANGE 0 -1 -------> Redis
                                |
                                +-- very large output buffer
                                +-- reply not yet read by Java
                                +-- pressure on used_memory / disconnect limits
```

On a lab Redis instance:

```redis
CLIENT LIST
INFO clients
INFO memory
CONFIG GET client-output-buffer-limit
```

In `CLIENT LIST`, fields such as `qbuf` (query buffer), `obl`/`oll` (output buffer state), or `omem` (output buffer memory) help identify which client is creating pressure; names/semantics may vary by version. Do not expose full client information in public logs, as it may contain sensitive metadata and endpoints.

### Pub/Sub and Slow Consumers

A Pub/Sub subscriber can continuously receive messages while stuck on network/GC on the Java side. If sending outpaces reading, the output buffer grows; Redis has different limits for **normal**, **pubsub**, and **replica** client types depending on configuration/version.

```redis
CONFIG GET client-output-buffer-limit
```

When exceeding the corresponding hard/soft limit, Redis may **disconnect the client** to protect memory. Because Pub/Sub does not store history for offline subscribers, a disconnect can cause **missed notifications for that subscriber**. Consider Streams if messages must be re-read, while still bounding batches/bytes.

### Java Also Has Its Own Buffers

Redis `INFO memory` **does not measure the JVM heap**. An application calling `MGET`/`LRANGE` returning several hundred MB can cause Redis output buffers and network traffic to spike, as well as Java allocations/GC. Design pagination, batching, payload limits, backpressure, and timeouts on **both sides**.

## 15. Replication Backlog and Buffers for Replicas

In Redis replication, the primary streams changes to replicas. Memory related to replication includes:

1. **Replication backlog**: a circular buffer (circular backlog) enabling a replica to perform **partial resynchronization** after a brief disconnect, provided the history still fits within the backlog.
2. **Replica connection output state/buffers**: when a replica is slow, the primary may need to hold unsent data.
3. **Connection state, offset, and replication metadata**.
4. **Full synchronization cost**: when partial resync is not possible, preparing/loading a snapshot and transferring the dataset can increase I/O, CPU, COW, and network buffers.

```text
Primary Redis
  |
  +-- replication backlog (history of recent replication stream)
  |
  +-- output to Replica A (healthy)
  |
  +-- output to Replica B (slow network / reconnect)
          |
          +-- buffer pressure / risk of disconnect
```

Reference configuration (names vary by version):

```redis
CONFIG GET repl-backlog-size
CONFIG GET client-output-buffer-limit
INFO replication
INFO memory
```

A large backlog can reduce the frequency of full syncs during brief replica network drops, **but always consumes RAM budget**. Too small a backlog easily causes replicas to lose their resume point and require frequent full syncs; too large a backlog wastes RAM on small workloads.

Modern Redis versions may share/allocate replication buffers using different optimizations. Do not use "replica count × repl-backlog-size" as an exact total across all versions; use `INFO memory`/`MEMORY STATS` on the real server.

### Can One Slow Replica OOM the Primary?

It can cause memory, disk/network pressure and increase reconnect/resync frequency. Redis uses output buffer limits for replica connections to prevent unbounded retention. Disconnecting a replica due to buffer limits does not mean the primary loses its dataset; however, the system may lose failover readiness and increase RPO when the replica lags far behind.

With Redis Cluster, each primary has its own replicas/backlog. A hot shard may consume much more replication RAM than other shards, so measure **per node** rather than only looking at the Cluster average.

## 16. AOF Buffers and Persistence-Related Memory Blocks

Redis can enable AOF to log changes and use RDB snapshots for recovery. These mechanisms affect RAM even though the final files reside on **disk**.

### AOF Buffer and Rewrite

```text
Write request -> Redis dataset in RAM
                     |
                     +-- AOF buffering / pending disk write
                     |
                     +-- disk file / fsync
                     |
                     +-- AOF rewrite: fork child + COW risk
```

When AOF is enabled, Redis maintains buffers to collect/transfer writes to the AOF write path. Slow fsyncs or rewrites can create RAM and latency pressure. Useful metrics in `INFO memory` and `INFO persistence` may include `mem_aof_buffer`, `aof_pending_bio_fsync`, or `aof_delayed_fsync` depending on version.

```redis
INFO memory
INFO persistence
CONFIG GET appendonly
CONFIG GET appendfsync
```

**The AOF buffer is not the same thing as the AOF file on disk.** A 20 GB AOF file does not mean Redis is using 20 GB of RAM solely for the AOF buffer. Conversely, a small AOF file does not guarantee there will be no buffer spike if the disk is very slow.

### Buffers Not Counted Toward the Eviction Threshold

Redis may report:

```text
mem_not_counted_for_evict:<bytes>
```

This metric reflects **a portion of memory not counted toward the eviction threshold when compared against maxmemory** (typically related to replication/AOF buffers depending on implementation/version). The reason is to avoid a feedback loop: eviction generates more writes/replication/AOF, increasing buffers, which triggers further eviction.

**Operational consequence:** the process/container may need **more RAM than maxmemory**. Do not set `maxmemory=100% container memory limit` and expect all buffers/allocator/COW to fit. Headroom is required based on actual measured workload figures.

## 17. Fork, Copy-on-Write (COW), and Memory Peak

When Redis performs certain background tasks such as `BGSAVE` or AOF rewrite, on supported environments Redis can spawn a child process via `fork()`. The parent continues serving requests while the child handles the snapshot/rewrite.

Initially, the OS can allow parent/child to **share memory pages**; when a parent write modifies a shared page, the **copy-on-write** mechanism can create a page copy. Therefore, during snapshot time, a peak RAM consumption exceeding the dataset bytes can appear.

```text
Before BGSAVE:
  Parent page P --------> shared dataset

After fork:
  Parent page P -----+
                     +---- same physical page
  Child page P ------+

Parent modifies page P while child is still using it:
  Parent page P' ----> new physical copy
  Child page P  -----> original snapshot page

=> Temporary extra RAM even though logical key count is nearly unchanged.
```

### Factors That Increase COW

- Heavy write workload while the child process exists.
- Large dataset with continuously modified structures.
- Slow snapshot/rewrite due to disk I/O.
- Many allocations/allocator pages or memory layouts causing frequent page copies.
- Infrastructure and kernel configurations affecting fork/page accounting.

Observe on an authorized Redis instance:

```redis
INFO persistence
INFO memory
```

Fields such as `current_cow_size`, `rdb_last_cow_size`, `aof_last_cow_size`, or equivalent statistics may exist depending on the Redis version/edition.

**Important limitation:** `maxmemory` is a Redis memory management mechanism, **not an absolute RSS ceiling** covering all COW and kernel pages. An OS/container memory limit lower than the RSS/COW peak can cause the process to be OOM-killed even if Redis thinks the dataset is below maxmemory.

Do not plan capacity using only idle `used_memory`; you must also measure **peaks** during snapshot/rewrite, failover, and heavy writes.

## 18. Lua, Redis Functions, and Module Indexes Also Use RAM

Redis can run Lua scripts or Functions, and Redis distributions can load modules such as RedisJSON/Search. They create:

- Source code/function libraries, Lua/runtime state, or script cache.
- Data and structures managed by modules.
- Search indexes/inverted indexes/vector indexes if corresponding features are enabled.
- Temporary regions for parsing, querying, or computation.

```redis
INFO memory
MEMORY STATS
FUNCTION LIST
```

`FUNCTION LIST` is a Functions management command (Redis 7+) and is not a dedicated per-function memory usage report. Do not count functions and multiply by a fixed "bytes per function" number.

A RedisJSON document or Search index can use **much different** RAM compared to a String holding the same JSON bytes, because of parsing/indexing structures for queries. Do not equate JSON text size with Redis module RAM.

**Note:** module features, Redis Stack, and memory statistics fields depend on version/product. This lesson does not assume every Redis server has RedisJSON/FT.*.

## 19. INFO memory: Fields to Know First

On a test Redis instance:

```redis
INFO memory
```

Commonly encountered fields:

| Field | Practical meaning |
| --- | --- |
| `used_memory` | Total allocation currently recorded by Redis. |
| `used_memory_human` | Human-readable display format; do not use for exact byte calculations in parsers. |
| `used_memory_rss` | Resident memory of the process according to the OS. |
| `used_memory_peak` | Peak allocation observed for the Redis process. |
| `used_memory_overhead` | Portion of memory overhead classified by Redis, not total RSS overhead. |
| `used_memory_dataset` | Dataset portion calculated by Redis after subtracting certain overheads, depending on version. |
| `mem_fragmentation_ratio` | Overall ratio between RSS and allocated memory, insufficient for standalone diagnosis. |
| `allocator_frag_ratio` | Fragmentation level at the allocator according to available metrics. |
| `allocator_rss_ratio` | Allocator resident pages relative to active pages. |
| `rss_overhead_ratio` | Difference between process RSS and allocator resident, depending on runtime. |
| `mem_clients_normal` | Memory for normal clients as measured by Redis. |
| `mem_clients_slaves` or equivalent metric | Memory related to replica clients depending on version. |
| `mem_replication_backlog` | Recorded replication backlog memory. |
| `mem_aof_buffer` | AOF buffer memory depending on version. |
| `mem_not_counted_for_evict` | Portion not counted toward the eviction threshold. |
| `maxmemory` | Configured Redis maxmemory limit (bytes). |
| `maxmemory_policy` | Policy applied when reaching the threshold. |
| `mem_allocator` | Type of allocator Redis is using. |

**Not all fields appear on every Redis version.** Java parsers should ignore unsupported fields, collect versions, and avoid turning missing fields into a fake `0`.

### Diagnostic Examples by Metric Pairs

```text
Case A:
  used_memory      = 2.0 GiB
  used_memory_rss  = 2.4 GiB
  => Investigate fragmentation/allocator/OS overhead of about 0.4 GiB

Case B:
  used_memory      = 2.0 GiB
  used_memory_rss  = 3.8 GiB
  => Check fragmentation, COW, buffers, allocation/OS
     and workload history; DO NOT automatically conclude a memory leak

Case C:
  used_memory      = 3.0 GiB
  maxmemory        = 3.0 GiB
  mem_not_counted_for_evict = 100 MiB
  => Do not assume a 3.0 GiB container will be enough to run
```

The numbers above are **hypothetical**, not standard thresholds. One GiB equals 2^30 bytes; keep MB/MiB/GB/GiB units consistent when capacity planning.

## 20. MEMORY STATS: Breaking Down Dataset, Overhead, and Buffers

```redis
MEMORY STATS
```

The command returns a key/value statistics structure, which may include groups such as:

- `total.allocated`, `peak.allocated`, `startup.allocated`.
- `overhead.total`, `dataset.bytes`, `dataset.percentage`.
- `replication.backlog`, `clients.normal`, `clients.slaves`, `aof.buffer`, or corresponding names.
- Per-database statistics such as key count, expires count, bytes per key.
- `allocator.allocated`, `allocator.active`, `allocator.resident`, and fragmentation/RSS ratios.

**Do not equate `dataset.bytes` = sum of individual String payloads**: this is Redis's accounting of "dataset after subtracting defined overheads", which may still include related metadata/structures. Use it to track proportions across versions, not pure serialization bytes.

**Do not directly sum all numbers in MEMORY STATS**: `total.allocated` already encompasses many groups. Sub-structures may be breakdowns or overlap according to statistical logic; avoid double-counting.

### MEMORY DOCTOR

```redis
MEMORY DOCTOR
```

The command provides heuristic suggestions based on current memory status. Useful for initial direction, but **does not replace profiling, historical metrics, or benchmarking**. On a freshly started Redis, a tiny dataset, or a state far different from production workload, its advice may lack sufficient basis.

### MEMORY MALLOC-STATS

```redis
MEMORY MALLOC-STATS
```

The command returns detailed allocator information on supported versions/builds. Output can be long, requires permissions, and incurs observation cost; do not collect it continuously during normal HTTP requests.

## 21. MEMORY USAGE and OBJECT ENCODING: Measuring a Key Properly

Two direct commands:

```redis
MEMORY USAGE lab:memory:profile:42
OBJECT ENCODING lab:memory:profile:42
```

`MEMORY USAGE` returns the bytes Redis estimates are associated with the key/value and its internal allocations. It **cannot be mechanically summed to replace total process memory**, because there are other allocator overheads, server runtime, and buffers.

### SAMPLES with Nested Structures

```redis
MEMORY USAGE lab:memory:events SAMPLES 0
```

For many data types containing nested structures, the `SAMPLES` parameter controls how many elements are sampled when estimating memory usage. A value of `0` requests inspecting all relevant elements, yielding a closer estimate, but **can be CPU-intensive on very large structures**. Only use in a lab, or choose a finite sample count in production under a controlled procedure.

### Common Interpretation Mistakes

- `MEMORY USAGE missing:key` returns nil/null — not 0 bytes of an existing key.
- `OBJECT ENCODING` indicates the **current** internal representation, which can change when fields/members are added or after certain operations.
- The length of a String value is not the key's `MEMORY USAGE`.
- Keys may be expiring/evicting/rehashing during sampling, so two commands do not produce a simultaneous snapshot.
- `MEMORY USAGE` of one key does not reflect the Java heap holding responses or accumulated network buffers.
- Do not read/scan the entire production keyspace during peak hours to list per-key memory usage.

### Controlled Measurement Methodology

On a lab Redis instance with the same version/build:

1. Record `INFO memory` before loading data.
2. Load the same number of records across multiple schemas/encodings.
3. Wait for an appropriate steady state, measure `MEMORY STATS` and per-key samples.
4. Measure p95/p99 of business commands, not just RAM.
5. Delete exact lab keys with `UNLINK` if appropriate, wait for background freeing.
6. Re-measure `used_memory`, RSS, and fragmentation; record differences.
7. Repeat enough times, excluding startup/allocator warm-up effects when comparing.

## 22. Memory Measurement Example: String Keys vs. Hash

Suppose we store 10,000 profiles, each with 3 short fields. Two models:

**A — 30,000 String keys**

```text
lab:profile:1:name -> "An"
lab:profile:1:city -> "HN"
lab:profile:1:level -> "3"
lab:profile:2:name -> "Binh"
...
```

**B — 10,000 Hash keys**

```text
lab:profile:1 -> {name:"An",city:"HN",level:"3"}
lab:profile:2 -> {...}
...
```

Potential advantage of B: reduces key names/dictionary entries, and if the Hash stays in a compact encoding, memory usage is lower. However:

- B has a TTL for **the whole profile** instead of individual per-field TTLs as in model A.
- A large Hash or long fields/values may convert to hashtable, changing memory/CPU.
- If splitting profiles differently on Redis Cluster, key design/slot distribution may change.
- 30,000 String keys may have different cache miss patterns and concurrency than 10,000 Hash keys.
- When updating a field, you must check TTL policy, read/write semantics, and Java code.

**Do not claim B saves exactly 50% without measuring.** Benchmark with the same dataset, version, and workload.

### Simple Estimation for Budgeting

Suppose an actual lab test shows 100,000 keys consume an extra 18 MiB of `used_memory` over baseline, and we want to estimate 1 million keys with the **exact same** schema:

```text
Observed allocation per key (average) =
  18 MiB / 100,000 = 188.7 bytes/key (approx)

Initial linear estimate for 1,000,000 keys =
  180 MiB
```

That is only an **initial linear interpolation**, not yet accounting for hash table resizing at scale, value size distribution, fragmentation, clients, replicas, AOF buffers, COW, and peak memory. Run a larger test before committing capacity.

## 23. maxmemory and Eviction: What Is Actually Limited?

Redis can be configured with `maxmemory`, and when memory counted toward eviction reaches the threshold, Redis applies `maxmemory-policy` to decide whether to keep/delete keys or reject certain writes.

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
```

**`maxmemory` is not a hard RSS/container limit.** Some buffers (reflected via `mem_not_counted_for_evict`) are not counted toward the threshold; allocator fragmentation, COW, and OS overhead are additional factors.

### Common Eviction Policies

| Policy | Candidate key set | General behavior |
| --- | --- | --- |
| `noeviction` | Does not automatically evict keys to make room. | When out of budget, commands that may increase RAM may be rejected/return errors. |
| `allkeys-lru` | Any key can be selected. | Prioritizes removing keys least recently used via approximate LRU. |
| `allkeys-lfu` | Any key can be selected. | Based on estimated access frequency via LFU. |
| `allkeys-random` | Any key can be selected. | Selects keys randomly according to Redis's mechanism. |
| `volatile-lru` | Only keys with a TTL. | Approximate LRU within the group with expiration. |
| `volatile-lfu` | Only keys with a TTL. | Approximate LFU within the group with expiration. |
| `volatile-random` | Only keys with a TTL. | Randomly selects within the group of keys with TTL. |
| `volatile-ttl` | Only keys with a TTL. | Prioritizes keys with shorter remaining TTL according to Redis's selection method. |

Redis uses sampling/estimation and internal optimizations; **LRU/LFU is not always an exact global ordering across the entire keyspace**.

### volatile Does Not Mean Every Key Can Be Evicted

If `volatile-lru` is selected but **there are no eligible keys (none have a TTL)**, Redis cannot find keys to evict and rejects operations requiring allocation—producing the same consequence as `noeviction` for this situation. Therefore, volatile policies fit when the application intentionally attaches TTLs to the cache group allowed to be evicted.

### When Should You Not Use allkeys-lru?

If the same Redis instance holds both **evictable cache** and **non-evictable job queues/Streams**, `allkeys-lru` may evict queue keys when RAM runs low. This is a **business data loss** risk, not merely a lower hit rate.

A safer architecture typically separates **evictable cache** and **must-keep state/jobs** onto separate Redis instances/clusters, with appropriate maxmemory/persistence/ACLs. If not separated, the policy must be reviewed very carefully against RPO requirements.

### Effect of noeviction on Java

Clients calling `SET` or memory-increasing commands can receive errors when Redis cannot perform the needed allocation. Do not solve this with infinite retries: a retry storm increases load and can block recovery. Java must classify OOM/noeviction errors, alert on capacity, and fail-fast or fall back according to the business contract.

## 24. Expiration, Eviction, and Freeing Memory Are Three Different Events

| Event | What triggers it? | Consequence |
| --- | --- | --- |
| **Expiration** | Key TTL reaches its deadline. | Key is removed by expiration rules, not forced by maxmemory. |
| **Eviction** | Memory pressure + maxmemory policy. | Redis actively selects eligible keys to free up space. |
| **Explicit deletion** | `DEL`, `UNLINK`, key replacement, `FLUSHDB` per permissions. | Key is intentionally deleted. |
| **Background free** | Lazyfree, releasing allocations after deletion/eviction/expiration. | Actual memory may be returned to the allocator later. |
| **Allocator reclaim** | Allocator/OS may reuse or return pages. | RSS may drop with a delay, not necessarily when the key disappears. |

Overview monitoring:

```redis
INFO stats
INFO memory
```

Common counters include `expired_keys`, `evicted_keys`, and lazyfree metrics in supported versions. **Do not use `evicted_keys` to infer naturally expired keys**, because expiration and eviction are two separate flows.

### Major Issue with Cache and Redis Cluster

`maxmemory`/eviction policy applies per **Redis node/instance**, not as a "unified RAM pool" across all primaries. One hot shard can hit maxmemory even while other shards are idle. Keys with a hash tag concentrating all workload into one slot can unbalance both memory and CPU.

## 25. Java Jedis: Measuring a Key and Observing RAM Usage

The Java example below uses Jedis and a **standalone Redis lab**. It assumes a Jedis version with the `memoryUsage(String)` API; cross-check the Javadoc against your project's locked dependency.

```java
import redis.clients.jedis.Jedis;

public class RedisMemoryInspectionExample {
    public static void main(String[] args) {
        String key = "lab:memory:java:string";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            jedis.set(key, "hello-from-java");

            Long keyBytes = jedis.memoryUsage(key);
            System.out.println("MEMORY USAGE: " + keyBytes + " bytes");

            String memoryInfo = jedis.info("memory");

            memoryInfo.lines()
                    .filter(line -> line.startsWith("used_memory:")
                            || line.startsWith("used_memory_rss:")
                            || line.startsWith("mem_fragmentation_ratio:")
                            || line.startsWith("maxmemory:"))
                    .forEach(System.out::println);

            // Only delete the exact lab key created by this example.
            jedis.del(key);
        }
    }
}
```

**Explanation:**

- `memoryUsage(key)` returns the estimated memory usage for **one Redis key**, not measuring the Java heap.
- `INFO memory` returns text containing `field:value` pairs; Java only extracts a few fields, avoiding logging all server information indiscriminately.
- `Long keyBytes` can be null if the key does not exist (deleted/expired by another thread in the meantime), so production code must handle missing results.
- Do not call `MEMORY USAGE ... SAMPLES 0` for every key on every production request.
- Redis Cluster requires a **cluster-aware client**, and memory/INFO commands are node-scoped per client capability; do not use a standalone Jedis connected to a seed node and treat it as reporting total Cluster RAM.
- For TLS/ACL, configure the client appropriately; this code snippet is only an illustration on localhost.

### Memory Cost Also Exists on the JVM

Collections such as `List<String>`/`Map<String,String>` in Java, response deserialization, pool buffers, and pending futures **do not appear in Redis's `used_memory`**. If a request fetches 100,000 elements via `LRANGE`/`ZRANGE`, you must measure **both Redis output buffers and Java heap/GC**.

Applications must limit batch sizes, concurrency, pipeline queues, and backpressure to avoid increasing RAM on both sides.

## 26. Investigation Procedure When Redis RAM Spikes Abnormally

A runbook can proceed in order, prioritizing **read-only commands and historical metrics**:

### Step 1 — Identify Which Metric Is Increasing

```redis
INFO memory
INFO stats
INFO keyspace
```

Check:

- Are `used_memory` and `used_memory_dataset` increasing, or only `used_memory_rss`?
- Did `used_memory_peak` increase with a traffic spike?
- Did `expired_keys`/`evicted_keys` increase during cache usage?
- Did total key count and size distribution change after a deployment?

### Step 2 — Separate Dataset from Client/Replication/AOF Buffers

```redis
MEMORY STATS
INFO clients
INFO replication
INFO persistence
CLIENT LIST
```

If buffers are growing, look for slow clients, high-volume Pub/Sub messages, replica lag, or AOF fsync pressure. **Do not** assume the keyspace is growing solely because `used_memory` increases.

### Step 3 — Check Encodings of Representative Keys

```redis
OBJECT ENCODING lab:memory:profile:42
MEMORY USAGE lab:memory:profile:42
MEMORY USAGE lab:memory:events SAMPLES 0
```

Do not scan the entire keyspace during peak hours. Sample keys by known type/size/class from metrics or from the test itself; if large-scale `SCAN` is necessary, enforce rate limits and a runbook.

### Step 4 — Check Fragmentation, COW, and Heap/Headroom

Cross-check Redis `used_memory_rss`, allocator stats, OS/container RSS, snapshot/rewrite timelines, and COW metrics. If `used_memory` recently dropped while RSS remains high, evaluate the allocator and wait time before suspecting a memory leak.

### Step 5 — Distinguish Design Flaws from Physical Limits

- Too many tiny keys: consider Hashes/bucketing.
- Bloated Streams/Lists: set reasonable retention, but **do not delete unprocessed jobs**.
- Very large Sets/Sorted Sets: evaluate indexes, cardinality, expiry, and partitioning.
- High buffers: fix client/backpressure/limits, not just increasing maxmemory.
- High COW: schedule/test snapshots appropriately and increase real headroom.
- Imbalanced Cluster: inspect hash tags, slot distribution, and hot primaries.

### Step 6 — Measure Latency Impact and Correctness

Every optimization of encoding, TTL, eviction, lazyfree, or compression must be accompanied by correctness, p95/p99, and RPO/RTO testing. **Saving RAM while accidentally deleting jobs or causing OOM-kill during BGSAVE is not an improvement**.

## 27. Capacity Planning: RAM Must Exceed Measured Dataset

A pragmatic budgeting approach:

```text
A. Dataset + key/metadata + server overhead (used_memory)
B. Peak client buffers / slow consumers
C. Replication backlog / replica buffers / AOF buffers
D. Allocator fragmentation & OS RSS overhead
E. COW headroom during BGSAVE/AOF rewrite
F. Container/system reserve + safety margin

Provisioned host/container memory >= peak across measured components,
       not just baseline used_memory.
```

**Do not blindly add A+B+C** because part of B/C is already included in A. The right way is to use **time series, breakdowns, and peak measurements**, building capacity from observed RSS/OS memory across stress scenarios; components not present in current RSS, such as COW spikes, require buffer/headroom.

Hypothetical example: normal Redis dataset is about 3 GiB allocation, RSS 3.8 GiB; during an AOF rewrite under write load it rises to 5.2 GiB peak RSS, plus sidecars/OS. A 4 GiB container memory limit is clearly risky even with `maxmemory=3 GiB`. Numbers only illustrate the method, not a sizing rule.

### Distinguish Safety Levels by Data Type

| Type | What to do when RAM is full? | What to avoid |
| --- | --- | --- |
| Rebuildable catalog cache | Appropriate eviction policy, miss rate limiting, and warm-up | Cache stampede after mass eviction |
| Session | Clear TTL, size limits, privacy controls | Arbitrary eviction causing mass logouts if unacceptable |
| Streams task queue | Persistence, retention/ACK, and separate headroom | allkeys eviction deleting the queue while entries are pending |
| Ranking Sorted Set | Top-N limit/periodic cleanup, archival design | Returning huge ranges or keeping all historical data forever |
| Replication/AOF buffers | Monitor network/disk, tune backlog/limits | Only increasing maxmemory while RSS is near OOM |

## 28. Controlled Hands-On Exercises

**Run only on a lab Redis instance.** Do not modify `maxmemory`/`maxmemory-policy` on production Redis, and do not create millions of keys or trigger COW/disk pressure on shared clusters.

### Exercise A — Comparing String and Hash

1. Record baseline using `INFO memory` and `MEMORY STATS`.
2. Create 1,000 String keys `lab:demo:user:<id>:name` and measure total memory increase.
3. Delete test keys, wait for workload to stabilize.
4. Create 1,000 Hash keys `lab:demo:user:<id>`, each Hash containing `name`, `city`, `level`.
5. Measure `OBJECT ENCODING` and `MEMORY USAGE` of several representative Hashes.
6. Compare RAM, write/read latency, and TTL flexibility.

**Question:** if a Hash converts from `listpack` to `hashtable` when adding a long field, how might the results differ?

### Exercise B — Difference Between Payload and Key Memory

```redis
SET lab:demo:small 1
MEMORY USAGE lab:demo:small
OBJECT ENCODING lab:demo:small
```

Calculate the ratio between the byte count of payload `"1"` and the `MEMORY USAGE` result; why cannot this ratio be multiplied across all structures and key sizes?

### Exercise C — TTL, DEL, UNLINK, and RSS

1. Create a lab key and set a short TTL.
2. Check `TTL`, `INFO stats`, and `INFO memory`.
3. Compare `used_memory` with `used_memory_rss` before/after expiration.
4. Try creating/deleting a large lab key with `UNLINK` and observe lazyfree/fragmentation.
5. Explain why RSS may still remain high after the key disappears.

### Exercise D — Measuring Stream and Consumer Group Memory

Create a lab Stream with 1,000 small entries, measure `MEMORY USAGE ... SAMPLES 0`; create a consumer group, read 200 entries with worker-a without ACKing yet, and re-measure memory and `XPENDING`. Then ACK properly and measure the changes.

**Question:** why does `XACK` not automatically decrease `XLEN`? When must retention/entry deletion be used, and why should payloads still pending not be trimmed?

### Exercise E — Choosing an Eviction Policy

Given three applications:

1. A cache with TTL and rebuildable data.
2. A Redis Stream storing jobs with no replay source.
3. Sessions requiring avoidance of unplanned logouts.

Propose whether to co-locate or separate instances; for each instance, choose an initial `maxmemory-policy` and define threshold behavior. Explain why `allkeys-lru` is not a safe solution for all three on the same instance.

### Exercise F — Analyzing a Memory Spike

Given **hypothetical** data:

```text
T0: used_memory=2.1 GiB, rss=2.6 GiB
T1: used_memory=2.2 GiB, rss=4.0 GiB, BGSAVE running
T2: used_memory=2.1 GiB, rss=3.0 GiB, BGSAVE finished
Average client output buffer remained small.
```

Formulate a hypothesis (COW/allocator/OS), choose additional metrics to read, explain why you cannot conclude the user dataset grew by 1.4 GiB, and propose headroom before the next snapshot.

### Exercise G — Redis Cluster Memory Imbalance

A three-primary Cluster has `used_memory` of 1.8, 6.0, and 2.0 GiB respectively. Most hot keys share the hash tag `{all}`.

1. Why does one primary hit maxmemory first even though total Cluster RAM is not exhausted?
2. Propose fixing key design/sharding while preserving multi-key same-slot requirements.
3. What needs to be measured before/after re-sharding (slot coverage, key count, p99, eviction, replica lag)?
4. Can you simply increase maxmemory on one node and consider the system balanced?

## 29. Self-Check Questions

1. Do payload bytes equal `MEMORY USAGE key`? Why?
2. How does `used_memory` differ from `used_memory_rss`?
3. Why can two String keys with identical values use different encodings?
4. Which internal structures make small Hashes use less RAM than large Hashes?
5. What goal does Redis List typically use quicklist/listpack to achieve?
6. Which encoding can a Set storing integers use?
7. What costs does a Sorted Set have compared to a regular Set?
8. Does a Stream consumer group create PEL and metadata memory?
9. Does TTL apply to the entire Hash/List/Stream key or automatically to individual elements?
10. Why might deleting keys not immediately reduce RSS?
11. How does `UNLINK` differ from `DEL` in terms of when memory is freed?
12. What pressure does a very slow Pub/Sub subscriber put on Redis?
13. What is the replication backlog used for, and what memory cost does it have?
14. Why is `maxmemory` not the container's RSS ceiling?
15. How can COW during BGSAVE increase the memory peak?
16. What is the operational significance of `mem_not_counted_for_evict`?
17. When should `MEMORY USAGE ... SAMPLES 0` be used?
18. Does `MEMORY STATS dataset.bytes` equal total payload bytes?
19. What does the `volatile-lru` policy do if no keys have a TTL attached?
20. Why is `allkeys-lru` dangerous for a Streams job queue?
21. Does Redis Cluster have a single shared total maxmemory across all primaries?
22. Why cannot `INFO memory` measure the Java heap?
23. Does a high fragmentation ratio always prove a memory leak?
24. When considering compression/compaction, which metrics should be benchmarked?
25. Why must pending Stream entries not be blindly deleted to reduce RAM?

## 30. Conclusion

**Redis RAM does not just hold payload bytes.** Every key requires metadata, dictionary entries, and internal data representations; Hash, List, Set, Sorted Set, and Streams have different encodings, trading off between **RAM optimization** and **CPU/access complexity optimization**. TTLs and consumer groups add management information; an excessively large number of small keys often makes overhead a significant cost.

Beyond the dataset, Redis also consumes **client input/output buffers**, Pub/Sub output, replication backlog, replica buffers, AOF buffers, script/module state, and allocator regions. **RSS**, fragmentation, and **copy-on-write** during RDB/AOF rewrites can make process/container RAM higher than `used_memory` or `maxmemory`.

To operate accurately, use `INFO memory`, `MEMORY STATS`, `MEMORY USAGE`, `OBJECT ENCODING`, and client/replication/persistence metrics; measure against real key schemas and workloads. Choose `maxmemory-policy` according to data characteristics: caches can be evicted, but critical job Streams/sessions need separate protective policies. Combine TTL, key design, bounded buffers, headroom, and p95/p99 monitoring to optimize **memory, correctness, and availability** simultaneously.

### References

- Redis Docs — [Memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/): encodings, overhead, and data design.
- Redis Docs — [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/): maxmemory, eviction policies, and out-of-memory behavior.
- Redis command reference — [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/), [MEMORY STATS](https://redis.io/docs/latest/commands/memory-stats/), [MEMORY DOCTOR](https://redis.io/docs/latest/commands/memory-doctor/).
- Redis command reference — [INFO](https://redis.io/docs/latest/commands/info/), [OBJECT ENCODING](https://redis.io/docs/latest/commands/object-encoding/), [CLIENT LIST](https://redis.io/docs/latest/commands/client-list/).
- Redis Docs — [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/), [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- Redis Docs — [Redis data types](https://redis.io/docs/latest/develop/data-types/): Strings, Hashes, Lists, Sets, Sorted Sets, Streams.
