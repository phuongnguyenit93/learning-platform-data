# MEMORY USAGE, MEMORY STATS, and INFO MEMORY

When Redis grows from a few hundred MB to many GB of RAM, the question "how much memory is Redis using?" actually has **at least three scopes**: how many bytes a **specific key** occupies, how much **components inside a Redis instance** consume, and how much physical memory the **operating system/container** is allocating to Redis. Looking at a single number on a dashboard is usually not enough to distinguish large data, too many small keys, network buffers, allocator fragmentation, or copy-on-write from an RDB/AOF save.

Redis provides three main tools for this problem:

- `MEMORY USAGE key [SAMPLES count]`: estimates the memory dedicated to **a key and its value**, including part of the overhead.
- `MEMORY STATS`: reports **memory usage structure at the server scope**, from dataset/overhead to replication, clients, and allocator.
- `INFO memory`: returns **key:value fields suitable for feeding into monitoring systems**, such as `used_memory`, `used_memory_rss`, `used_memory_peak`, `allocator_frag_ratio`, and `mem_not_counted_for_evict`.

This lesson belongs to the **Memory Management and Eviction** chapter of the Redis module within the infrastructure, key-value database, and Java application operations learning system. The focus is on **reading metrics accurately, investigating root causes, designing experiments, and applying them to capacity planning**, rather than simply memorizing three command syntaxes. Eviction, TTL, replication, persistence, and Redis Cluster are included to explain the memory metrics, not to replace dedicated lessons on each topic.

> **Version scope:** The `MEMORY USAGE` and `MEMORY STATS` commands appeared in **Redis 4.0**. Metric names/fields can change across Redis 6/7/8 and modules/allocators. Redis 7.0+ added several metrics for Functions, replication buffers, and Cluster; Redis 8.10+ also includes statistics for compact hash templates. Do not assume an illustrative `INFO` snippet contains every field of every version.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a Redis key has overhead even with an empty value and why `STRLEN` does not equal `MEMORY USAGE`.
2. Use default `MEMORY USAGE`, `SAMPLES 0`, and recognize **sampling error** on large aggregates.
3. Distinguish `MEMORY USAGE` from `TYPE`, `OBJECT ENCODING`, `TTL`, `HLEN`, `LLEN`, `SCARD`, and `ZCARD`.
4. Read `dataset.bytes`, `overhead.total`, `keys.count`, and `keys.bytes-per-key` components from `MEMORY STATS`.
5. Interpret `total.allocated`, `allocator.allocated`, `allocator.active`, `allocator.resident`, and overhead groups.
6. Read `INFO memory` and understand how **allocator memory**, **RSS**, **fragmentation**, and **maxmemory** differ.
7. Distinguish `used_memory_dataset_perc` in `INFO` from `dataset.percentage` in `MEMORY STATS`.
8. Explain why `mem_not_counted_for_evict` and buffers should not be ignored when setting RAM thresholds.
9. Connect `evicted_keys`, `expired_keys`, `maxmemory_policy`, AOF/replication, and cgroup memory.
10. Design a way to find large keys using **controlled `SCAN`**, avoiding `KEYS *` or `MEMORY USAGE ... SAMPLES 0` across all keys during peak traffic.
11. Write a Java Jedis probe with null checking, byte units, and command error differentiation.
12. Complete a runbook for measuring, hypothesizing, verifying, mitigating, and monitoring after changes.

## 2. Three Different Memory Observation Layers

```mermaid
flowchart TD
    A["A single Redis key"] -->|"MEMORY USAGE key"| B["Key + value + related overhead bytes"]
    C["Entire Redis instance"] -->|"MEMORY STATS"| D["Dataset + keyspace overhead + clients + replication + allocator"]
    C -->|"INFO memory"| E["used_memory, RSS, peak, fragmentation, maxmemory"]
    E -->|"Cross-check"| F["Host / container: RSS, cgroup, page cache, COW"]
    B -.->|"Cannot be arbitrarily summed"| E
```

| Question | First command to use | What the result **does not** prove |
| --- | --- | --- |
| How much RAM does `user:42:profile` cost? | `MEMORY USAGE user:42:profile` | Total RAM of the Redis server |
| How much dataset/overhead does the system hold? | `MEMORY STATS` | Exact process RSS and OS memory |
| How much higher is RSS than the allocator? | `INFO memory` | A single specific root cause |
| Why was the pod OOMKilled? | `INFO memory` + OS/cgroup metrics | `used_memory < maxmemory` means it will never OOM |
| Are keys being evicted due to full memory? | `INFO memory` + `INFO stats` | `evicted_keys` is the count of TTL-expired keys |
| Why does Redis still have high RSS after `DEL`? | `INFO memory` + `MEMORY STATS` | The dataset was not deleted |

To diagnose properly, record **measurement timestamp, Redis version, node/role, workload, maxmemory configuration, and environment RAM limit**. If a report only says "Redis uses 7 GB" without stating whether that is `used_memory` or `used_memory_rss`, the report is insufficient for scaling decisions.

## 3. MEMORY USAGE: Measuring Key Memory in Bytes

### 3.1. Syntax

```redis
MEMORY USAGE key [SAMPLES count]
```

`key` is the Redis key name to measure. The command returns:

- **Integer**: estimated number of bytes required to store the key/value and related overhead if the key exists.
- **Null/nil**: if the key does not exist.

Example on a test Redis instance:

```redis
SET demo:mem:hello "hello"
MEMORY USAGE demo:mem:hello
STRLEN demo:mem:hello
TYPE demo:mem:hello
```

`STRLEN` returns **5 bytes** for this ASCII string, while `MEMORY USAGE` can be **tens of bytes** due to the key name, Redis object, SDS, allocator, and metadata. The exact value **depends on version, 32/64-bit architecture, encoding, allocator, and runtime state**; do not hardcode "definitely 56 bytes" in cross-environment tests.

### 3.2. Why Does an Empty Value Still Cost RAM?

```redis
SET demo:mem:empty ""
STRLEN demo:mem:empty
MEMORY USAGE demo:mem:empty
```

`STRLEN` returns `0`, yet Redis still needs to store:

- The key name.
- Metadata in the dictionary/keyspace.
- Object/value representation.
- Memory allocated by the allocator in specific size classes.
- Some management structures appropriate for the type/encoding.

One million small keys do not simply equal the sum of payload bytes; per-key cost can become the majority of the dataset.

### 3.3. MEMORY USAGE Is Not Redis Key Length

Comparison:

| Command | What does it measure? |
| --- | --- |
| `STRLEN key` | Number of bytes in the String value |
| `HLEN key` | Number of fields in the Hash |
| `LLEN key` | Number of elements in the List |
| `SCARD key` | Number of members in the Set |
| `ZCARD key` | Number of members in the Sorted Set |
| `XLEN key` | Number of entries currently in the Stream |
| **`MEMORY USAGE key`** | Estimated **bytes of memory** for key + value + overhead |

Two Hashes both having 1,000 fields but different field/value sizes or different internal encodings can consume vastly different amounts of RAM.

### 3.4. Missing Keys Must Handle Null

```redis
DEL demo:mem:missing
MEMORY USAGE demo:mem:missing
```

The result is null/nil, **not 0 bytes of an existing key**. In Java, you must check `Long == null`; unboxing directly to `long` without checking can cause a `NullPointerException`.

### 3.5. Not Guaranteed to Equal Size on RDB/AOF or Network

`MEMORY USAGE` measures from the **RAM inside Redis** perspective; it does not measure:

- Compressed RDB file bytes on disk.
- AOF bytes or change logs.
- Payload size in the RESP protocol.
- Java object size in the JVM.
- Combined RSS of Redis parent and child during `BGSAVE`.

The same key can have a small RDB file size yet cost a lot of RAM, or vice versa. Do not use `MEMORY USAGE` to forecast disk backups using a fixed multiplier.

## 4. SAMPLES: Trading Off Speed and Accuracy

For aggregate/nested types like Hash, Set, List, Sorted Set, and Stream, Redis can use **sampling** to estimate the size of internal elements.

```redis
MEMORY USAGE demo:mem:hash
MEMORY USAGE demo:mem:hash SAMPLES 5
MEMORY USAGE demo:mem:hash SAMPLES 25
MEMORY USAGE demo:mem:hash SAMPLES 0
```

According to Redis documentation:

- **Default is `SAMPLES 5`**.
- `SAMPLES 0`: inspects **all nested values** instead of sampling.
- `SAMPLES N` with positive N: samples a number of elements to estimate, suitable for large datasets.
- Complexity is documented as **O(N)** where N is the number of samples traversed; using `0` on very large aggregates can significantly increase processing time.

### 4.1. Example of a Hash with Non-Uniform Data

```redis
HSET demo:mem:profile name "An" city "Da Nang" role "student"
HSET demo:mem:profile bio "Mot chuoi mo ta dai hon"
MEMORY USAGE demo:mem:profile SAMPLES 5
MEMORY USAGE demo:mem:profile SAMPLES 0
```

If there are many small fields and a few fields containing large JSON/text, a sample of 5 elements may not represent the entire Hash. `SAMPLES 0` computes the result over all elements according to Redis's implementation, at the cost of increased execution time.

### 4.2. Why Are Two SAMPLES Runs Not Necessarily Identical?

Discrepancies can come from:

1. Different elements selected in the sample.
2. Key being updated/expired.
3. Encoding/layout and allocator changing during runtime.
4. Different Redis versions or builds.

In a test environment, if comparing data design versions, keep a **fixed dataset** and measure multiple times; do not use a single `SAMPLES 5` run as proof that a 1–2% difference is a definite optimization.

### 4.3. SAMPLES 0 Does Not Mean "Absolute Total RSS"

Even when sampling the full contents of a key:

- The result is still an **estimate/calculation of memory usage for the key** per Redis's implementation.
- Shared allocator regions, process RSS, server-wide dictionaries, buffers, fragmentation, and COW cannot be perfectly attributed to individual keys via this command.
- Summing `MEMORY USAGE key SAMPLES 0` across all keys is not guaranteed to equal `used_memory` or `used_memory_rss`.

### 4.4. Samples Must Stay Small in Production

Do not call:

```redis
MEMORY USAGE giant:stream SAMPLES 0
```

inside a latency-sensitive API request when `giant:stream` has millions of entries. Instead, use the default/bounded sample count and only run full measurements **in a test environment or during a controlled monitoring campaign**.

## 5. Size of String, Hash, Set, Sorted Set, List, and Stream

`MEMORY USAGE` works on many Redis types, yet **different internal structures** mean results cannot be inferred directly from element count.

| Redis type | Characteristics affecting RAM | Cross-check commands |
| --- | --- | --- |
| String | Key name, SDS string, `int`/`embstr`/`raw` encoding | `STRLEN`, `OBJECT ENCODING` |
| Hash | Field count, name/value length, `listpack`/`hashtable` or newer encoding | `HLEN`, `OBJECT ENCODING` |
| Set | Cardinality, integer elements, `intset`/`listpack`/`hashtable` | `SCARD`, `OBJECT ENCODING` |
| Sorted Set | Member + score, `listpack` or `skiplist` and hash table | `ZCARD`, `OBJECT ENCODING` |
| List | `quicklist`, listpacks, node and element size | `LLEN`, `OBJECT ENCODING` |
| Stream | Radix tree/listpacks, IDs, entry fields, pending metadata (related to consumer groups) | `XLEN`, `XINFO STREAM` |

### 5.1. Example: Same Payload, Different Representations

```redis
SET demo:mem:string:a "red"
HSET demo:mem:hash:a color "red"
SADD demo:mem:set:a "red"
ZADD demo:mem:zset:a 1 "red"

MEMORY USAGE demo:mem:string:a
MEMORY USAGE demo:mem:hash:a
MEMORY USAGE demo:mem:set:a
MEMORY USAGE demo:mem:zset:a
```

**Do not assume** any Set/Hash/ZSet is always the smallest: encoding, key name, element count, and field/value size determine the actual result. Having four separate keys also creates overhead for **four key names**.

### 5.2. OBJECT ENCODING Explains Memory Jumps

```redis
OBJECT ENCODING demo:mem:hash:a
OBJECT ENCODING demo:mem:zset:a
```

Redis can use a compact encoding for small aggregates, then automatically convert to a general-purpose structure when element count or element size crosses a threshold. A small increase in field count can trigger a **memory usage jump** disproportionate to the payload bytes just added.

For example, Redis 7 uses `listpack` for many small aggregates; Redis 6.x may use `ziplist`. Do not write code expecting a fixed encoding name across every version.

### 5.3. Redis 8.10+ Has Shared Compact Hash Templates

Modern Redis also introduces new encoding/metadata optimizations. For instance, `MEMORY USAGE` documentation notes from **Redis 8.10**: for Hashes using compact hash encoding, the result can include **the allocated share of a shared compact hash template** for the key. `MEMORY STATS` and `INFO memory` include additional template fields depending on version.

Consequence: when comparing memory usage between Redis 7.x and Redis 8.x, the difference may come from **how Redis represents/accounts for memory**, not just application content.

## 6. TTL, Expiration, and Key Growth

Keys with a TTL carry extra expiration metadata in the expiration management dictionary. `MEMORY USAGE` can change as data design and key state change, yet **one should not assume every TTL key always increases by an exact fixed number of bytes**.

```redis
SET demo:mem:session "abc"
MEMORY USAGE demo:mem:session
EXPIRE demo:mem:session 3600
TTL demo:mem:session
MEMORY USAGE demo:mem:session
```

To evaluate TTL cost across millions of sessions:

- Measure before/after on a representative dataset.
- Check `MEMORY STATS` to see expiry dictionary overhead at the database scope.
- Keep Redis version/allocator and key count constant when comparing.
- Distinguish **`expired_keys`** and **`evicted_keys`**; TTL expiration is not `maxmemory` eviction.

### 6.1. Millions of Small Keys

Suppose a system has 2,000,000 session keys. If average metadata/value per key costs about 100 bytes in a test model, logical dataset and related overhead might occupy around 200 MB before counting many other components.

This is an **illustrative multiplication**, not a Redis benchmark quota. Measure in practice: a longer session payload, long key names, or encoding changes can cause memory to grow very quickly.

### 6.2. Is One Hash for Many Fields Always Optimal?

Consolidating many fields into one Hash can save the overhead of many key names. However, the trade-offs are:

- TTL is typically per **key**, not per field on older versions (some newer Redis versions support field expiration).
- Updating/reading fields differs from a separate-key model.
- Eviction of the whole Hash removes all fields at once.
- A large Hash can be expensive to measure with `SAMPLES 0` and inconvenient for hot-key/sharding.

**Do not apply a "always group into a Hash" rule to every problem.** Measure memory usage and business requirements together.

## 7. MEMORY STATS: Allocation Map Across the Entire Redis Instance

Syntax:

```redis
MEMORY STATS
```

`MEMORY STATS` returns groups of metrics and values for the entire Redis server. With **RESP2**, the structure is a **nested array of metric/value lists**; with **RESP3**, clients can receive a **map**. CLIs/client libraries may format this differently; code must handle the return type of the library in use properly.

The command has existed since Redis 4.0 and is documented as **O(1)** for overall stats, yet frequent polling across hundreds/thousands of connections/metrics still requires considering permissions, frequency, and monitoring cost.

### 7.1. Important Metric Groups

| `MEMORY STATS` | Brief meaning | Relation to `INFO memory` |
| --- | --- | --- |
| `total.allocated` | Total bytes allocated by Redis via the allocator | `used_memory` |
| `peak.allocated` | Peak allocation via the allocator | `used_memory_peak` |
| `startup.allocated` | Memory at Redis startup | `used_memory_startup` |
| `overhead.total` | Overhead managing keyspace and server | `used_memory_overhead` |
| `dataset.bytes` | `total.allocated - overhead.total` | `used_memory_dataset` |
| `dataset.percentage` | Dataset proportion of total allocated | Similar, but **different denominator** than `used_memory_dataset_perc` |
| `keys.count` | Key count across DBs on the server | Not equivalent to key count in just one DB |
| `keys.bytes-per-key` | `dataset.bytes / keys.count` | Not the exact average memory usage of one key |
| `replication.backlog` | Replication backlog overhead | `mem_replication_backlog` |
| `clients.normal` | Memory used for normal clients | `mem_clients_normal` |
| `clients.slaves` | Memory/overhead for replica clients; historical field name | `mem_clients_slaves` |
| `aof.buffer` | AOF buffers | `mem_aof_buffer` |
| `cluster.links` | Cluster bus connection memory | `mem_cluster_links` (Redis 7+) |
| `lua.caches`, `functions.caches` | Lua and Functions caches overhead | Lua/Functions memory fields depending on version |

### 7.2. Simplified Example Output

**The following figures are hypothetical to learn the calculation, not real Redis output:**

```text
total.allocated       = 3,221,225,472 bytes
overhead.total        =   268,435,456 bytes
dataset.bytes         = 2,952,790,016 bytes
keys.count            = 1,500,000
keys.bytes-per-key    ~= 1,968.5 bytes
```

Cross-check:

\[
3{,}221{,}225{,}472 - 268{,}435{,}456
= 2{,}952{,}790{,}016\text{ bytes}
\]

Dataset ratio over total allocated:

\[
\text{dataset.percentage}
= \frac{\text{dataset.bytes}}{\text{total.allocated}}\times100\%
\]

Do not use this calculation to infer the RSS ratio: all variables here belong to **Redis allocated memory**, not yet accurately accounting for total OS RSS.

### 7.3. What Does Overhead Include?

`overhead.total` can include:

- Startup memory.
- Dictionary/keyspace/expiry metadata.
- Replication backlog and client buffers.
- AOF buffers.
- Other internal structures classified by Redis as overhead.

It **does not mean all costs "outside Redis key payloads" are accurately measured inside `used_memory_rss`**. Fragmentation, process code, stack, kernel page tables, and COW child cannot be inferred directly from `overhead.total`.

### 7.4. keys.bytes-per-key Is an Aggregate Metric

If a server has a few huge keys and many tiny keys, `keys.bytes-per-key` can give a misleading impression of the distribution. To find **which keys occupy the most RAM**, sample by namespace with `MEMORY USAGE` and compute percentiles/top-N; do not substitute a server-wide average for the key size distribution.

## 8. dbXXX Entries and Keyspace Dictionary Costs

When Redis has multiple logical databases, `MEMORY STATS` often contains groups like:

```text
db.0 / db.1 / ...
  overhead.hashtable.main
  overhead.hashtable.expires
```

Exact formatting depends on RESP and the client. Redis 7.4+ adds metrics for **bucket LUT** and dictionary **rehashing**, while very new Redis versions may have other fields.

### 8.1. Meaning of the Two Hashtables

- `overhead.hashtable.main`: memory for the key lookup structure in the database.
- `overhead.hashtable.expires`: dictionary memory associated with expiration metadata for keys with a TTL.

If a caching application has 10 million short-TTL keys, keyspace overhead can be significant even when each value is tiny. This is why checking `MEMORY USAGE` on a few sample keys is **not enough** to model the entire instance.

### 8.2. When Rehashing Temporarily Increases Memory

Redis dictionaries may need to rehash to expand/shrink. During the transition, multiple data tables exist concurrently, creating temporary overhead.

When observing memory spikes, besides dataset growth, check rehashing metrics (if supported by the Redis version), key add/delete workload, and encoding conversions. Do not conclude every spike of a few tens of MB is a memory leak.

### 8.3. Logical DB Differs from Redis Cluster Shard

Standalone Redis can have DB index 0, 1,…, whereas Redis Cluster typically operates with **database 0** and distributes keys by hash slot. `MEMORY STATS` only reflects **the queried Redis process/node**, not an automatic cluster-wide aggregate.

Do not take `keys.count` from one primary and treat it as total keys across all primaries in the Cluster.

## 9. INFO memory: Key:Value Format Easy to Feed into Metrics

Command:

```redis
INFO memory
```

The response is a multi-line string:

```text
# Memory
used_memory:2684354560
used_memory_human:2.50G
used_memory_rss:3221225472
used_memory_peak:3758096384
used_memory_overhead:201326592
used_memory_dataset:2483027968
maxmemory:4294967296
maxmemory_policy:allkeys-lru
mem_fragmentation_ratio:1.20
...
```

**This entire block is a hypothetical example**, not output measured from a running Redis instance. Some fields change/omit depending on version.

### 9.1. How to Parse

`INFO memory` has a `# Memory` header, blank lines, and `key:value` pairs. When parsing:

1. Skip blank lines/comment headers starting with `#`.
2. Split on **the first colon**.
3. Keep the original key name for clear metric mapping.
4. Use **integer byte values** for calculations; `used_memory_human` is for human reading only.
5. Do not coerce `maxmemory_policy` or `mem_allocator` into numbers.
6. Tolerate fields absent on older Redis versions or when a feature is disabled.

`INFO` generally allows selecting a section, helping avoid sending all server data when only memory metrics are needed.

### 9.2. Basic Metrics Group

| `INFO memory` field | Meaning | When to use? |
| --- | --- | --- |
| `used_memory` | Bytes allocated by Redis via the allocator | Tracking dataset + server overhead level |
| `used_memory_human` | Human-readable form of `used_memory` | Printing in CLI, **do not use as numeric input** |
| `used_memory_peak` | Peak allocated bytes ever recorded by Redis | Detecting peaks and retained RSS |
| `used_memory_startup` | Startup bytes | Separating runtime baseline |
| `used_memory_overhead` | Redis-classified overhead | Examining system structural RAM cost |
| `used_memory_dataset` | Allocated dataset, computed against overhead | Tracking data growth |
| `used_memory_rss` | Resident Set Size of the Redis process per OS | Cross-checking against host/cgroup |
| `total_system_memory` | Host RAM detected by Redis | **Not** the container's memory limit |
| `maxmemory` | Limit configured on Redis | Tracking eviction/rejected writes |
| `maxmemory_policy` | Eviction strategy | Diagnosing misses/OOM |

### 9.3. Redis Is Not the JVM Heap

Redis is a separate process. `used_memory` does not include:

- Java client heap running in another process.
- Memory of sidecars/Prometheus exporters in other processes.
- All page cache, kernel memory, or other processes.
- Additional memory of RDB/AOF child fully reflected in the parent's `used_memory`.

For a Java service connecting to Redis externally, **JVM heap and Redis memory must be monitored independently**. Redis running out of RAM does not mean high Java GC, and vice versa.

## 10. used_memory, RSS, and Memory Fragmentation Are Not the Same

Redis uses a memory allocator (*allocator*) to manage data blocks. The operating system manages **physical memory pages** and process resident memory. These two perspectives create metric layers:

```text
used_memory / allocator_allocated
    ↓ Allocations currently used by Redis
allocator_active
    ↓ Active pages used by allocator, possibly with external fragmentation
allocator_resident
    ↓ Resident pages held by allocator, possibly not yet returned to OS
used_memory_rss
    ↓ RSS of the entire Redis process, including non-allocator components
```

The diagram depicts **conceptual relationships** between measurement layers, not a guarantee that numbers always increase monotonically across every OS/version or can be added/subtracted via an invariant formula.

### 10.1. used_memory Is Not the Container RAM Limit

`used_memory` is what Redis allocated through the allocator. `used_memory_rss` is the resident bytes reported by the operating system for the **Redis process**; it can differ due to allocator fragmentation, memory pages not returned to the OS, code/stack/shared libraries, and non-allocator items.

If `used_memory` is 4 GiB and `used_memory_rss` is 5 GiB, **you cannot immediately conclude 1 GiB is "garbage in the data"**. Decompose by allocator metrics and inspect prior activity.

### 10.2. mem_fragmentation_ratio = RSS/allocated, Not Just "Waste"

Redis provides:

```text
mem_fragmentation_ratio
mem_fragmentation_bytes
```

Typically:

\[
\text{mem\_fragmentation\_ratio}
\approx \frac{\text{used\_memory\_rss}}{\text{used\_memory}}
\]

If RSS is 6 GiB and `used_memory` is 4 GiB, the ratio is roughly 1.5. However, this ratio also includes:

- True allocator fragmentation.
- Non-allocator RSS overhead.
- Memory logically freed but not yet reclaimed by the OS.
- Program code/stack/shared mappings.

**A high ratio when Redis is still very small** may be mostly startup/process overhead. Always check **the absolute byte difference**, dataset scale, and peak history.

### 10.3. Allocator's allocated, active, and resident

Fields in `INFO memory`:

| Field | How to understand |
| --- | --- |
| `allocator_allocated` | Bytes allocated by the allocator; usually close to `used_memory` |
| `allocator_active` | Memory in active pages dedicated by the allocator to allocations |
| `allocator_resident` | Memory kept resident by the allocator; may contain pages eligible to return to OS |
| `allocator_muzzy` | A category of allocator memory freed but not fully returned to OS; allocator-dependent |
| `allocator_frag_bytes` | Approximately `allocator_active - allocator_allocated` |
| `allocator_rss_bytes` | Approximately `allocator_resident - allocator_active` |
| `rss_overhead_bytes` | Approximately `used_memory_rss - allocator_resident` |

This breakdown is more useful than merely taking `RSS / used_memory`.

### 10.4. Three Ratios: Do Not Mix Them Up

| Metric | General formula | Meaning |
| --- | --- | --- |
| `allocator_frag_ratio` | `allocator_active / allocator_allocated` | External fragmentation inside the allocator |
| `allocator_rss_ratio` | `allocator_resident / allocator_active` | Pages retained by the allocator, potentially reclaimable |
| `rss_overhead_ratio` | `used_memory_rss / allocator_resident` | RSS outside the allocator resident portion |

The metrics `allocator-fragmentation.ratio`, `allocator-rss.ratio`, and `rss-overhead.ratio` in `MEMORY STATS` correspond to this group, but the hyphens/dots in field names **differ** from the names used in `INFO memory`.

### 10.5. Example of Breaking Down 6 GiB RSS

Assume a consistent metrics snapshot:

```text
used_memory            = 4.0 GiB
allocator_allocated    = 4.0 GiB
allocator_active       = 4.4 GiB
allocator_resident     = 5.3 GiB
used_memory_rss        = 6.0 GiB
```

Estimates:

\[
\begin{aligned}
\text{allocator fragmentation bytes}&\approx 4.4-4.0=0.4\ \mathrm{GiB}\\
\text{allocator RSS bytes}&\approx 5.3-4.4=0.9\ \mathrm{GiB}\\
\text{non-allocator RSS overhead}&\approx 6.0-5.3=0.7\ \mathrm{GiB}
\end{aligned}
\]

The total RSS/used gap of about 2 GiB splits into **three distinct groups**. Do not apply a single action like "delete a few keys" or "restart immediately" to cure all three.

### 10.6. RSS Lower Than used_memory May Indicate Swapping

If `used_memory` is much higher than `used_memory_rss`, part of the memory managed by Redis may not be resident and has been swapped/reclaimed by OS mechanisms. Redis memory accesses can suffer severe latency when pages must be read back in.

Do not conclude the exact swapped byte count from these two numbers alone; check `vmstat`, `/proc/<pid>/smaps_rollup`, `/proc/meminfo`, and host/container metrics.

## 11. used_memory_peak and Why RSS Does Not Drop After DEL

Example:

```redis
INFO memory
DEL demo:mem:large
INFO memory
```

After `DEL`:

- `used_memory` **may drop** as Redis frees data structures.
- `used_memory_rss` **may not drop yet** because the allocator keeps pages for reuse.
- `used_memory_peak` still reflects the recorded peak and does not automatically reset to a lower value.

```mermaid
flowchart LR
    A["Create many keys: allocator allocates pages"] --> B["RSS and used_memory increase"]
    B --> C["DEL/UNLINK keys"]
    C --> D["used_memory drops"]
    C --> E["Allocator retains reusable pages"]
    E --> F["RSS may remain high"]
    F --> G["New allocations reuse pages"]
```

### 11.1. Using Peak to Understand High Fragmentation

Suppose:

```text
used_memory_peak = 9 GiB
used_memory      = 4 GiB
used_memory_rss  = 7 GiB
```

A plausible explanation is that Redis previously allocated a lot of memory and then returned allocations to the allocator, while physical pages have not been returned to the OS. Check `allocator_rss_bytes`, `allocator_frag_bytes`, and actual load before asserting a memory leak.

### 11.2. DEL and UNLINK Have Different Freeing Timings

`DEL` can free data synchronously; `UNLINK` removes the key from the keyspace and can perform the expensive freeing **asynchronously**.

Useful fields:

```text
lazyfree_pending_objects
lazyfreed_objects
```

If `lazyfree_pending_objects` is high, background freeing work may still remain. Do not conclude "UNLINK is not working" just because `used_memory` or RSS does not drop instantaneously.

### 11.3. MEMORY PURGE Is Only a Request to the Allocator

Redis has the command:

```redis
MEMORY PURGE
```

This command asks the allocator to try to return reclaimable memory pages to the OS. According to Redis docs, the functionality is effectively implemented for **jemalloc**; with other allocators it may be a no-op.

It is **not** a key-deletion command, does not guarantee RSS will drop, does not solve every form of fragmentation, and can take time. Use it only under an authorized runbook, after measuring and considering latency impact.

### 11.4. Active Defragmentation Differs from Purge

Redis has an **active defragmentation** mechanism depending on build/config, which can reduce external fragmentation by moving allocations during runtime. `active_defrag_running` in `INFO memory` helps monitor this activity when supported.

Do not arbitrarily enable `activedefrag yes` in production just because `mem_fragmentation_ratio > 1`; measure `allocator_frag_bytes`, CPU budget, latency, and workload. On some builds/allocators, the feature may not be available.

## 12. Distinguishing the Two Dataset Percentages

`MEMORY STATS` has:

```text
dataset.percentage
```

Whereas `INFO memory` has:

```text
used_memory_dataset_perc
```

They **do not use the same denominator**.

### 12.1. Dataset Percentage in MEMORY STATS

According to Redis:

\[
\text{dataset.percentage}
=100\times\frac{\text{dataset.bytes}}{\text{total.allocated}}
\]

### 12.2. Dataset Percentage in INFO

`used_memory_dataset_perc` is computed over memory **after subtracting startup**:

\[
\text{used\_memory\_dataset\_perc}
=100\times\frac{\text{used\_memory\_dataset}}
{\text{used\_memory}-\text{used\_memory\_startup}}
\]

Do not treat the two metrics as buggy when they are not equal. The `INFO` denominator excludes startup memory; the `MEMORY STATS` denominator is `total.allocated`.

### 12.3. Concrete Numerical Example

Assume:

```text
used_memory          = 1,000 MiB
used_memory_startup  =   100 MiB
used_memory_overhead =   300 MiB
used_memory_dataset  =   700 MiB
```

Then:

\[
\text{dataset.percentage}=700/1000\times100\%=70\%
\]

\[
\text{used\_memory\_dataset\_perc}=700/(1000-100)\times100\%
\approx77.78\%
\]

**Both values are valid** under the assumptions above. On dashboards, display the exact metric name and formula so operators do not mistake the difference for an attack or a Redis bug.

## 13. maxmemory and mem_not_counted_for_evict

`INFO memory` provides:

```text
maxmemory
maxmemory_policy
mem_not_counted_for_evict
```

When `maxmemory` is set, Redis tries to keep memory counted under eviction rules around the allowed limit, yet certain **transient replica/AOF buffers** are not counted in the memory amount used to decide eviction, to avoid a harmful feedback loop where eviction generates more replication/AOF logs/buffers.

### 13.1. Do Not Use used_memory Alone to Measure "Eviction Headroom"

An approximation consistent with Redis documentation:

\[
\text{memory considered for eviction}
\approx \text{used\_memory}-\text{mem\_not\_counted\_for\_evict}
\]

This is an observational model for common configurations, **not a formula guaranteeing exact byte counts across every Redis version and subcommand**. Eviction decisions also depend on policy, command type, allocator, data changes, and operational limits.

### 13.2. Example of Buffers Growing During a Slow Replica

```text
used_memory             = 6.0 GiB
mem_not_counted_for_evict = 0.7 GiB
maxmemory               = 5.5 GiB
```

Memory roughly counted for eviction is around `5.3 GiB`, which may be below maxmemory even though `used_memory` is 6 GiB. However, **RSS/cgroup can still be near 6 GiB or higher**. Do not conclude the host is safe simply because Redis has not started evicting.

### 13.3. Why Redis Needs Headroom

The `maxmemory` limit does not fully include:

- Allocator RSS retention and external fragmentation.
- Portions of transient buffers.
- RDB/AOF fork child and copy-on-write.
- Kernel memory and page cache.
- Memory of other processes on the same host.

When running in a container, `total_system_memory` may reflect host RAM rather than **cgroup memory.max**. All real operational limits must be based on container/host metrics.

### 13.4. Sizing Example

A pod has a memory limit of `8 GiB`, baseline Redis parent RSS of `5.5 GiB`, COW peak during save of `1.3 GiB`, other buffers and overhead of `0.6 GiB`, and a safety margin of `0.6 GiB`:

\[
5.5+1.3+0.6+0.6=8.0\text{ GiB}
\]

This threshold **barely touches the limit** under the illustrative model, leaving zero margin if the workload degrades worse than assumed. Review dataset size, save schedule, buffers, and memory limit to avoid OOMKilled.

Do not apply a ratio like "`maxmemory = 80% RAM`" as an immutable law. Headroom must be measured from **peak RSS/COW/buffers and actual limits**.

## 14. INFO stats: Pairing Memory with Eviction and Expiration

To understand why memory decreased, also check:

```redis
INFO stats
INFO keyspace
CONFIG GET maxmemory-policy
```

Fields:

| Metric | Meaning | When worth attention? |
| --- | --- | --- |
| `evicted_keys` | Number of keys removed by Redis via eviction | Increases when maxmemory policy has to free space |
| `expired_keys` | Number of expired keys deleted | Increases by TTL, not memory-pressure eviction |
| `keyspace_hits` | Number of key lookups found | Combined to compute hit rate |
| `keyspace_misses` | Number of key lookups not found | High misses may indicate cache churn |
| `dbN:keys` | Number of keys per logical DB in `INFO keyspace` | Detecting growth |
| `dbN:expires` | Number of keys with TTL in DB | Tracking expiry density |
| `dbN:avg_ttl` | Average TTL measured by Redis's mechanism | Not per-key exact TTL |

### 14.1. Counter vs. Gauge

`evicted_keys` and `expired_keys` are **cumulative counters** counted since the process began tracking stats/started or stats were reset; to find the eviction rate, take the difference between samples over time and handle counter resets.

`used_memory` and `used_memory_rss` are **gauges** at the moment of measurement. Do not interpret `evicted_keys=1,000,000` as "one million keys were evicted in the last second".

### 14.2. Hit Rate Does Not Replace Memory Observability

For example, a high hit rate while `used_memory_rss` is right against the cgroup limit still carries OOM risk on fork. Conversely, a low hit rate can result from too-short cache TTLs or poor key design even while `used_memory` is low.

When configuring eviction policies such as `allkeys-lru`, `allkeys-lfu`, `volatile-ttl`, or `noeviction`, inspect:

- Miss rate and impact on the source database.
- Key size/capacity.
- Number of evicted keys per time interval.
- How many eligible keys exist (for instance, `volatile-*` policies require keys with expiration).
- Write errors when Redis cannot free enough memory.

### 14.3. Eviction and Expiration Do Not Share the Same Business Meaning

- **Expiration:** a key reaches its TTL deadline and is deleted by Redis via expiration.
- **Eviction:** Redis actively drops keys per policy when needing to free memory.
- **Deletion:** the application calls `DEL`/`UNLINK`, neither of the two mechanisms above.

Only by distinguishing these three sources can operations know whether to increase maxmemory, adjust TTLs, or fix key creation logic.

## 15. MEMORY STATS for Tracing Buffers, Replication, and Scripting

A `MEMORY STATS` output contains many groups beyond the dataset. Analyze by symptoms:

| Increasing symptom | What to inspect |
| --- | --- |
| `clients.normal` | Many clients, slow-reading clients, output buffers |
| `clients.slaves` / `replication.backlog` | Slow replica, backlog, and replication |
| `aof.buffer` | AOF append/rewrite, disk I/O |
| `cluster.links` | Cluster connections, topology/migration |
| `lua.caches` / `functions.caches` | Registered EVAL/Functions, cache, and script management |
| `dbXXX.overhead.hashtable.expires` | High proportion of keys with TTL |
| `dbXXX.overhead.hashtable.main` | Key count, dictionary capacity |
| `overhead.db.hashtable.rehashing` | Temporary increase from rehashing (supported versions) |
| `hash.templates` | Shared compact hash templates (supported newer Redis) |

### 15.1. Clients Holding Large Buffers

If a client receives very large results yet reads slowly, Redis may have to retain substantial data in the output buffer.

Cross-check:

```redis
INFO clients
CLIENT LIST
MEMORY STATS
```

**Security note:** `CLIENT LIST` can expose IP addresses, client names, and connection details; proper administrative privileges are required and logs must not be leaked. Do not blindly run `CLIENT KILL` in production just because buffers look high: identify the client, business impact, and root cause first.

### 15.2. Replication Backlog Does Not Mean Memory Leak

The primary keeps a backlog so replicas can partially resync. If the backlog is large, that may be an **intentional configuration to reduce full syncs**, not a bug. Shrinking the backlog to save RAM can force replicas to full resync more often, increasing network/I/O/fork load and disruption risk.

Evaluate alongside:

```redis
INFO replication
INFO persistence
```

### 15.3. Script VM Memory and Functions

Redis 7+ includes fields distinguishing script VM memory and overhead counted in `used_memory`. Do not assume all Lua/Functions memory sits inside `used_memory_dataset`; consult version-accurate docs when seeing `used_memory_vm_eval`, `used_memory_vm_functions`, or `used_memory_scripts`.

If a service reloads many scripts/functions without control, overhead can climb, yet you must verify with metrics and script/library counts before deciding on `SCRIPT FLUSH`/`FUNCTION FLUSH` — both commands can affect multiple applications.

## 16. Do Not Sum MEMORY USAGE of Every Key to Find RSS

A common mistake:

```text
SumKeyUsage = Σ MEMORY USAGE(key)
Assume SumKeyUsage == INFO used_memory_rss
```

This is incorrect because:

1. `MEMORY USAGE` estimates/accounts for allocations associated with a key; sampling may be incomplete.
2. `MEMORY STATS` also includes startup, clients, replication, AOF, and keyspace dictionary overhead.
3. Some shared components or allocator structures cannot be divided evenly per key accurately.
4. RSS also includes page retention, fragmentation, and process resident overhead.
5. Keys can change/expire while iterating.
6. Redis Cluster has multiple servers: `MEMORY USAGE` must query the node holding the key, while each `INFO memory` belongs to a single node.

### 16.1. What Can Be Safely Calculated?

You can use the sum of `MEMORY USAGE` over a **representative sampled set of keys** to make **relative comparisons** between two data designs under the same Redis version and measurement conditions.

For example:

- Measure 10,000 keys in the `session:*` namespace after a controlled change.
- Compute median, P95, P99, and top-N.
- Compare cohorts before/after schema changes.
- Cross-check total growth of `dataset.bytes` and `used_memory`.

Do not claim to have "audited every byte of Redis RAM accurately" by scanning key by key, especially on a continuously changing dataset.

### 16.2. Measurement Cost Must Be Lower Than Benefit

To measure large keys on production Redis:

- Limit the number of keys per run.
- Sample by namespace; prioritize suspicious cohorts.
- Enforce rate limits and maximum duration.
- Do not log full key names containing personal data.
- Coordinate with DBA/SRE when running off-peak.
- Abort if latency/CPU exceeds thresholds.

Memory diagnosis must never become the cause of a new outage.

## 17. SCAN + MEMORY USAGE: Finding Large Keys Without KEYS *

When hunting for keys driving memory growth, do not run `KEYS *` on a large Redis instance. `KEYS` scans the keyspace and can block the Redis main thread for a significant time.

`SCAN` supports cursor-based iteration:

```redis
SCAN 0 MATCH demo:mem:* COUNT 100
```

Redis returns:

1. A **new** cursor.
2. A list of keys found in that iteration.

The client continues using the new cursor until the cursor returns `0`. `COUNT` is only a **hint for work amount**, not a guarantee that exactly 100 keys are returned.

### 17.1. Safe Procedure for Finding Large Keys

```mermaid
flowchart TD
    A["Choose namespace and sample budget"] --> B["SCAN cursor MATCH prefix:* COUNT 100"]
    B --> C["Limit keys processed per batch"]
    C --> D["MEMORY USAGE key SAMPLES 5"]
    D --> E["Record memory bytes, TYPE, TTL, time"]
    E --> F{"Budget exhausted or cursor=0?"}
    F -- "No" --> B
    F -- "Yes" --> G["Analyze top-N, percentiles, growth"]
```

### 17.2. SCAN Can Encounter Duplicates/Drift While the Dataset Changes

`SCAN` is not a consistent snapshot of the entire keyspace. As keys are added/deleted between iterations:

- A key may be seen multiple times.
- Some ongoing changes may not be seen.
- A key may expire after `SCAN` returns it but before `MEMORY USAGE`.
- In Cluster, **each relevant primary** must be scanned; do not assume one `SCAN` against one node covers every slot.

Therefore, deduplicate by key if counting totals and accept point-in-time approximation. When checking keys that vanished, handle null without treating it as a batch-wide exception.

### 17.3. Do Not Blindly Use SAMPLES 0 When Scanning

If measuring 100,000 aggregate keys, repeatedly calling `MEMORY USAGE key SAMPLES 0` can consume heavy CPU. Instead:

- Use the default 5 for the broad pass.
- Pick top candidates and measure further with `SAMPLES 50` or `0` in a test environment.
- Record the sample count so comparisons remain reproducible.
- Prefer bounded pipelining if supported by the client, avoiding hundreds of thousands of round-trips.

### 17.4. Data Security

Redis key names can contain user IDs, tokens, or sensitive data if poorly structured. A scanner must not print raw key names and values to public logs. Use namespaces/hashed identifiers or group labels when generating reports.

## 18. Java Jedis: Measuring Keys, Reading MEMORY STATS, and Parsing INFO

In a Java learning system, the Redis client can read metrics to aid key design testing or export telemetry. The example below uses **Jedis 7.5.x-style API** and a local test Redis instance; verify against your project's exact Jedis version.

```java
import java.util.HashMap;
import java.util.Map;
import redis.clients.jedis.Jedis;

public final class RedisMemoryProbe {

    private static Map<String, String> parseInfo(String raw) {
        Map<String, String> output = new HashMap<>();
        for (String line : raw.split("\\r?\\n")) {
            if (line.isBlank() || line.startsWith("#")) {
                continue;
            }
            int separator = line.indexOf(':');
            if (separator <= 0) {
                continue;
            }
            output.put(
                line.substring(0, separator),
                line.substring(separator + 1)
            );
        }
        return output;
    }

    private static long requiredLong(
            Map<String, String> info, String field) {
        String value = info.get(field);
        if (value == null) {
            throw new IllegalStateException(
                "Missing Redis INFO field: " + field);
        }
        return Long.parseLong(value);
    }

    public static void main(String[] args) {
        String key = "demo:mem:java:profile";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Only use test keys. Do not scan production autonomously.
            jedis.hset(key, Map.of(
                "name", "An",
                "role", "student",
                "city", "Da Nang"
            ));

            Long bytesEstimated = jedis.memoryUsage(key);
            Long bytesFullSample = jedis.memoryUsage(key, 0);

            if (bytesEstimated == null || bytesFullSample == null) {
                throw new IllegalStateException(
                    "Key vanished while measuring");
            }
            System.out.println(
                "Key estimated bytes = " + bytesEstimated);
            System.out.println(
                "Key all samples bytes = " + bytesFullSample);

            // MEMORY STATS: RESP/driver may map nested stats.
            Map<String, Object> stats = jedis.memoryStats();
            Object totalAllocated = stats.get("total.allocated");
            Object datasetBytes = stats.get("dataset.bytes");
            System.out.println("total.allocated = " + totalAllocated);
            System.out.println("dataset.bytes = " + datasetBytes);

            String rawInfo = jedis.info("memory");
            Map<String, String> memory = parseInfo(rawInfo);

            long usedMemory = requiredLong(memory, "used_memory");
            long resident = requiredLong(memory, "used_memory_rss");
            long maxmemory = requiredLong(memory, "maxmemory");

            System.out.println("used_memory = " + usedMemory);
            System.out.println("used_memory_rss = " + resident);
            System.out.println("maxmemory = " + maxmemory);
            System.out.println(
                "maxmemory_policy = "
                + memory.getOrDefault("maxmemory_policy", "unknown"));
        }
    }
}
```

### 18.1. Points to Verify in the Code

- `memoryUsage(key)` returns `Long`, which can be `null` if the key disappears.
- `memoryUsage(key, 0)` corresponds to `MEMORY USAGE key SAMPLES 0`; only suitable for small test aggregates in examples.
- `memoryStats()` returns a map structure depending on Jedis version; do not cast the entire map to `Map<String, Long>` because it contains nested structures, floating-point numbers, and version-dependent components.
- `info("memory")` returns INFO-formatted text and requires a parser that skips comments.
- If an important field is missing—for example on **very old Redis or different managed environments**—reporting a "missing field" error is better than silently filling in `0`.
- Production uses TLS/auth/ACL, connection pooling, and appropriate sampling frequencies; unauthenticated localhost demo code is for lab use only.

### 18.2. Do Not Use INFO Inside Every HTTP Request

Anti-pattern example:

```java
// Anti-pattern: fetching Redis server info on every API request.
// public Response getProfile(...) {
//     String metrics = jedis.info("memory");
//     ...
// }
```

Delegate metric collection to an exporter/monitor running periodically, such as one sample every few tens of seconds depending on budget. Do not have hundreds of Java instances concurrently querying `MEMORY STATS` excessively often.

### 18.3. Distinguish Diagnostic Data from Secrets

Applications should not dump entire `INFO all` outputs into user-facing logs; `INFO` contains system metadata and topology beyond memory. If only memory is needed, call `INFO memory` using a monitor account with appropriate permissions.

## 19. MEMORY DOCTOR and MEMORY MALLOC-STATS: Supporting Tools

Two supplementary commands:

```redis
MEMORY DOCTOR
MEMORY MALLOC-STATS
```

### 19.1. MEMORY DOCTOR

`MEMORY DOCTOR` returns a **text report** suggesting memory-related issues Redis recognizes from available metrics. It is helpful as an **initial diagnostic suggestion**, not complete root-cause proof.

Example:

```redis
MEMORY DOCTOR
```

If Redis just started, has few keys, and lacks history, the report may not identify significant issues. Do not conclude the entire system is healthy solely from a single DOCTOR response.

### 19.2. MEMORY MALLOC-STATS

`MEMORY MALLOC-STATS` returns deep allocator statistics when supported by the deployment. Output can be very long and depends on jemalloc/allocator version.

Use only in targeted SRE/DBA operations:

- Inspect allocator structures, arenas, bins, and extents when needed.
- Cross-check with `allocator_frag_bytes` and `allocator_rss_bytes`.
- Do not scrape full text output at high frequency.
- Do not treat allocator field names of one Redis build as a stable API contract across all platforms.

### 19.3. MEMORY PURGE Is Not the Default Solution

When the allocator holds lots of memory not yet reclaimed by the OS, operators may consider `MEMORY PURGE`. However:

1. The command does not reduce the dataset size used by Redis.
2. It is neither Java's garbage collector nor Redis key eviction.
3. It can incur processing cost and may not achieve the expected RSS drop.
4. Behavior depends on allocator/build.

Prioritize **measuring and identifying the root cause** before issuing memory-tuning commands or altering configuration.

## 20. Reproducible Test Suite on Test Redis

The examples below are for an **isolated** Redis instance; avoid running on production/shared Redis. Specific memory usage values must be measured by the learner at runtime; do not force byte counts to match tables in documentation.

### 20.1. Scenario A — Empty Key Cost

```redis
SET demo:mem:test:empty ""
STRLEN demo:mem:test:empty
MEMORY USAGE demo:mem:test:empty
```

Expected: `STRLEN=0`, yet `MEMORY USAGE` is **greater than 0**.

### 20.2. Scenario B — Long Key Name

```redis
SET demo:mem:test:s "x"
SET demo:mem:test:some-very-long-key-name-for-size "x"
MEMORY USAGE demo:mem:test:s
MEMORY USAGE demo:mem:test:some-very-long-key-name-for-size
```

Expected: the key with the longer name may cost more RAM; exact numbers depend on allocator size classes and Redis encoding. It does not strictly increase byte-for-byte per character.

### 20.3. Scenario C — Multi-Field Hash

```redis
HSET demo:mem:test:hash f1 "a" f2 "b" f3 "c" f4 "dddddd"
HLEN demo:mem:test:hash
OBJECT ENCODING demo:mem:test:hash
MEMORY USAGE demo:mem:test:hash
MEMORY USAGE demo:mem:test:hash SAMPLES 0
```

Expected: see corresponding Hash encoding and memory usage; do not treat `HLEN=4` as byte size.

### 20.4. Scenario D — Encoding Conversion

On test Redis:

1. Create a small Hash with a few short fields, measure `OBJECT ENCODING` and `MEMORY USAGE`.
2. Gradually add fields or a value long enough to exceed the configured threshold.
3. Re-measure encoding/memory usage.
4. Check `CONFIG GET hash-max-listpack-*` per the version used.

Expected: observe an encoding conversion accompanied by a memory jump. Do not alter thresholds in production just to reproduce this effect.

### 20.5. Scenario E — SAMPLES 5 vs. SAMPLES 0

Create a sufficiently large aggregate with elements of varying sizes. Compare:

```redis
MEMORY USAGE demo:mem:test:aggregate SAMPLES 5
MEMORY USAGE demo:mem:test:aggregate SAMPLES 0
```

Expected: results **may differ** due to sampling. If identical, it does not mean sampling is disabled: data may be uniform or the sample happened to be representative.

### 20.6. Scenario F — TTL Overhead

```redis
SET demo:mem:test:ttl "x"
MEMORY USAGE demo:mem:test:ttl
EXPIRE demo:mem:test:ttl 3600
TTL demo:mem:test:ttl
MEMORY USAGE demo:mem:test:ttl
MEMORY STATS
```

Goal: compare key usage and observe expires dictionary overhead; do not expect each TTL key to increase by exactly 16 bytes.

### 20.7. Scenario G — DEL and RSS

1. Record `INFO memory` before creating many test keys.
2. Create representative data, record `used_memory_peak` and `used_memory_rss`.
3. Delete the test keys using authorized commands.
4. Re-measure `used_memory`, `used_memory_rss`, and `allocator_rss_bytes`.

Expected: `used_memory` may drop before RSS. Do not restart the server or run `MEMORY PURGE` just to run this test unless in an isolated environment.

### 20.8. Scenario H — INFO vs. MEMORY STATS

```redis
INFO memory
MEMORY STATS
```

Check the pairs:

```text
INFO used_memory           ≈ STATS total.allocated
INFO used_memory_peak      ≈ STATS peak.allocated
INFO used_memory_overhead  ≈ STATS overhead.total
INFO used_memory_dataset   ≈ STATS dataset.bytes
```

When running **two sequential commands**, Redis may experience writes/expiries/allocator changes in between. Thus results need not be byte-for-byte identical under an active workload.

### 20.9. Scenario I — Redis maxmemory and Eviction

Only in test Redis, configure a small `maxmemory` threshold **large enough for Redis to operate stably**, with an evicting policy:

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO stats
INFO memory
```

Then run a size/rate-bounded cache workload and observe `evicted_keys`, `used_memory`, hits/misses, and error count.

Do not issue a blanket `CONFIG SET maxmemory 1mb` command for every Redis test; if below startup overhead, it may immediately reject writes and produce misleading results.

### 20.10. Scenario J — RSS Near cgroup Limit

If Redis runs in a test container, compare:

```text
INFO used_memory
INFO used_memory_rss
INFO mem_not_counted_for_evict
cgroup memory.current / memory.max
```

Expected: the numbers are **not strictly equal** due to different memory accounting models and measurement timings. Do not intentionally induce OOM in a shared environment to "confirm theory".

### 20.11. Scenario K — Key Vanishing Between SCAN and MEMORY USAGE

1. Use `SCAN` to retrieve test-namespace keys.
2. Have a test process delete/expire some keys while the scanner runs.
3. Call `MEMORY USAGE` on the retrieved keys.

Expected: receive **null** for some keys that no longer exist; the scanner handles it gracefully and logs the missing count without crashing the whole batch.

### 20.12. Measurement Worksheet

| Case | Redis version | Type/encoding | Key count | used_memory before/after | RSS before/after | Conclusion |
| --- | --- | --- | ---: | --- | --- | --- |
| A: empty value | … | String | 1 | … | … | … |
| D: encoding | … | Hash | … | … | … | … |
| E: samples | … | Aggregate | … | … | … | … |
| G: DEL/RSS | … | Multiple keys | … | … | … | … |
| I: eviction | … | Cache test | … | … | … | … |

The `…` cells are **fields for the learner to fill in after the experiment**, not pre-benchmarked numbers.

## 21. Runbook for Investigating Abnormal Redis Memory Growth

When a "Redis memory high" alert fires:

### Step 1 — Identify Which Metric Is High

Run/collect:

```redis
INFO memory
MEMORY STATS
INFO stats
INFO persistence
INFO clients
```

Determine: is `used_memory` high, RSS high, or **cgroup memory.current** high? The three cases require different investigation paths.

### Step 2 — Check Dataset Growth

- Are `used_memory_dataset` and `dataset.bytes` growing?
- Are `keys.count` / `INFO keyspace dbN:keys` growing?
- Which namespaces are creating new keys?
- Are there oversized keys or keys missing TTLs?

If both dataset and keys grow together: check key lifecycle, business retention, TTL, and growth from new workloads. If dataset grows while key count barely changes: check **value growth or encoding conversion**.

### Step 3 — Check Overhead

- `clients.normal` increasing → check connection count and output buffers.
- `replication.backlog`, `aof.buffer` increasing → check replica lag/AOF rewrite.
- `dbXXX.overhead.hashtable.expires` large → many TTL keys.
- `overhead.db.hashtable.rehashing` increasing → temporary rehashing (if supported).

Do not conclude a dataset leak when only replication buffers are growing.

### Step 4 — Distinguish Fragmentation from RSS Retention

Compare:

```text
allocator_frag_bytes
allocator_rss_bytes
rss_overhead_bytes
used_memory_peak
used_memory_rss
```

If `used_memory` dropped after deleting keys while RSS has not dropped and `allocator_rss_bytes` is high, allocator retention is likely worth investigating. If `allocator_frag_bytes` is high and continuously climbs under churn, fragmentation may need evaluation.

### Step 5 — Check maxmemory, Eviction, TTL, and Errors

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO stats
```

Evaluate `evicted_keys` rate, `expired_keys` rate, hits/misses, `OOM` errors, keys without TTL, and data retention needs.

### Step 6 — Check Persistence/OS/cgroup

```redis
INFO persistence
```

Check `rdb_bgsave_in_progress`, `aof_rewrite_in_progress`, `current_cow_size`, and `current_cow_peak`. Cross-check host/container memory, page cache, swap, and OOM events.

If cgroup is near its limit due to COW during BGSAVE, **changing the eviction policy is unlikely to solve it**. Additional RAM headroom, I/O/dataset optimization, or adjusting save schedules per RPO may be needed.

### Step 7 — Act Under Control and Re-Measure

Every change requires a specific hypothesis:

| Hypothesis | Verification check | Intervention to consider |
| --- | --- | --- |
| Too many small keys | `keys.count` rising, low median usage, high overhead | Selective data grouping, shorter key names, proper TTL |
| Abnormally large keys/aggregates | Top-N `MEMORY USAGE` and encoding | Payload limits, cap logs/Streams, trim or shard keys |
| Client buffer bloat | `clients.normal` rising, `CLIENT LIST` | Optimize slow reader clients, bound queues/buffers |
| Slow replica | Replication lag, large buffers | Fix network/replica throughput, evaluate backlog |
| Allocator retention | `allocator_rss_bytes` high after peak | Monitor reuse; consider purge per runbook |
| External fragmentation | `allocator_frag_bytes` high | Benchmark active defrag/adjust workload |
| COW during snapshot | `current_cow_peak` high | Shorten save duration or add headroom |
| Heavy eviction | High `evicted_keys` rate, rising cache misses | Tune cache capacity/policy and TTL |

**Do not simultaneously change key structure, change eviction policy, and restart Redis, then claim one of the three fixed the root cause.** Change one factor at a time with baseline and post-change measurements.

## 22. Redis Cluster and Replication: Accounting Memory Per Node

In a Cluster:

- Each primary owns a portion of the hash slots.
- Replicas hold a copy of their corresponding primary's dataset.
- `MEMORY STATS` and `INFO memory` are returned **for the queried node**, not cluster-wide totals.
- `MEMORY USAGE key` must be sent to the node owning the key (via a cluster-aware client) or handle Redis redirects.

### 22.1. Calculating Total Physical Memory of a Topology

Suppose three primaries each have one replica, and every node reports ~4 GiB RSS. The **sum of per-process RSS** may be ~24 GiB, yet that does not mean 24 GiB of unique dataset; replicas duplicate data and each node carries its own overhead.

To capacity plan:

1. Count primaries + replicas per shard.
2. Take **peak RSS** and COW/buffers per node.
3. Account for node roles and promotion capability after failover.
4. Factor in failure domains, pod/host memory limits, and load shifts.
5. Never forecast totals from a single node's `INFO memory`.

### 22.2. Replica Memory Differs from Primary

Even when datasets are synchronized, primaries and replicas can differ in `used_memory_rss`, allocator state, client buffers, and persistence workloads. Having similar `used_memory` does not guarantee identical peak RSS or OOM risk.

During a rolling failover, a promoted replica may receive more client writes and see different buffer/allocator growth. RAM limits should cover **possible failover roles**, not only the current role.

### 22.3. Monitoring by Shard and Namespace

A solid system should have:

- Dashboards by **node ID, role, shard/slot group, region/AZ**.
- Total unique dataset across primaries; total infrastructure RAM across all nodes/processes.
- Key size/top-N by namespace and per primary, not scanned from a single node.
- Separate alerts for instances approaching cgroup limits and replica lag.

Avoid labels containing **individual Redis key names** in Prometheus; key counts can reach millions, causing cardinality explosion.

## 23. Misconceptions to Avoid

| Misconception | Accurate explanation |
| --- | --- |
| "`MEMORY USAGE` is just `STRLEN`" | The command includes key-related metadata/overhead |
| "Empty keys use 0 bytes" | Key names and management structures still cost RAM |
| "`MEMORY USAGE` of a key outputs the same bytes on all Redis versions" | Depends on encoding, allocator, architecture, and version |
| "`SAMPLES 0` means no sampling/skipping" | Means inspecting **all nested values** |
| "`SAMPLES 0` is safe for every aggregate in production" | Can be very slow on large keys |
| "Summing `MEMORY USAGE` of all keys equals RSS" | Excludes server overhead, buffers, fragmentation, process RSS |
| "`MEMORY STATS` reports stats for the last queried key" | It reports statistics for **the entire Redis instance** |
| "`keys.bytes-per-key` is per-key memory usage" | It is **average dataset bytes/key** |
| "`dataset.percentage` always equals `used_memory_dataset_perc`" | Different denominators (total allocated vs. net after startup) |
| "`used_memory` is RSS" | Allocator memory differs from OS-reported RSS |
| "`mem_fragmentation_ratio > 1` definitely means a memory leak" | Can be allocator retention or process overhead |
| "`allocator_frag_ratio` is the same as `allocator_rss_ratio`" | One indicates fragmentation; the other indicates retained resident pages |
| "After `DEL`, RSS must drop immediately" | Allocator may reuse pages not yet returned to OS |
| "`MEMORY PURGE` deletes unneeded keys" | Purge only attempts to reclaim allocator pages |
| "`maxmemory` is the cgroup limit" | Redis policy limit differs from physical container limit |
| "`mem_not_counted_for_evict` costs no real RAM" | Excluded from eviction math, yet still consumes RAM |
| "`evicted_keys` is the count of TTL-expired keys" | Eviction and expiration are two separate mechanisms |
| "`SCAN COUNT 100` always returns 100 keys" | COUNT is only a work hint |
| "`SCAN` provides a consistent snapshot of the whole keyspace" | Keys can change/disappear/duplicate while iterating |
| "`INFO memory` on one Cluster node is the cluster total" | Each node reports only its own metrics |
| "If Redis isn't evicting, it cannot OOM" | RSS, COW, buffers, and cgroup limits can still cause OOM |

## 24. Self-Check Exercises

### Exercise 1 — Empty Key

`SET k ""`, `STRLEN k` returns `0`. Does `MEMORY USAGE k` always return `0`?

**Answer:** No. Redis still needs to store the key and associated metadata/allocations.

### Exercise 2 — Missing Key

What does `MEMORY USAGE nonexistent` return?

**Answer:** Null/nil, not 0.

### Exercise 3 — Default SAMPLES

If `SAMPLES` is omitted, how many nested samples does Redis use per the documentation?

**Answer:** Default `5`.

### Exercise 4 — SAMPLES 0

What does `MEMORY USAGE big:hash SAMPLES 0` mean?

**Answer:** Inspect all nested values to calculate, which can be slow on large Hashes.

### Exercise 5 — Key Length Difference

Why can two keys with identical values but different name lengths use different amounts of RAM?

**Answer:** Key names also require memory, and the allocator uses size classes.

### Exercise 6 — Dataset in MEMORY STATS

`total.allocated=1200 MiB`, `overhead.total=300 MiB`. Approximately what is `dataset.bytes`?

**Answer:** `900 MiB`.

### Exercise 7 — dataset.percentage

With the figures from Exercise 6, what is `dataset.percentage`?

**Answer:** `900/1200×100%=75%`.

### Exercise 8 — INFO Dataset Percentage

`used_memory=1000 MiB`, `used_memory_startup=100 MiB`, `used_memory_dataset=700 MiB`. Approximately what is `used_memory_dataset_perc`?

**Answer:** `700/900×100%≈77.78%`, not 70%.

### Exercise 9 — RSS

`used_memory=4 GiB`, `used_memory_rss=6 GiB`. Can you declare the 2 GiB to be pure fragmentation?

**Answer:** No. You must inspect `allocator_frag_bytes`, `allocator_rss_bytes`, and `rss_overhead_bytes`.

### Exercise 10 — External Fragmentation

`allocator_allocated=4 GiB`, `allocator_active=4.5 GiB`. Roughly what is the difference?

**Answer:** About `0.5 GiB` of external fragmentation/active pages overhead under the model.

### Exercise 11 — Allocator RSS Retention

`allocator_active=4 GiB`, `allocator_resident=5 GiB`. Which field helps view this difference?

**Answer:** `allocator_rss_bytes`, about `1 GiB`.

### Exercise 12 — maxmemory

Redis has `maxmemory=5 GiB`, yet process RSS is 6 GiB. Is this necessarily a bug?

**Answer:** No. `maxmemory` differs from OS RSS and does not fully include allocator/OS/COW/buffers.

### Exercise 13 — Not Counted for Eviction

Is `mem_not_counted_for_evict` memory that "doesn't really exist"?

**Answer:** No. It is mainly certain transient buffers that consume real RAM but are excluded from the eviction decision threshold.

### Exercise 14 — Expired vs. Evicted

Does an increase in `expired_keys` prove Redis is evicting due to exceeding maxmemory?

**Answer:** No. Expiration by TTL differs from eviction by memory policy.

### Exercise 15 — After DEL

Why does `used_memory` drop while RSS stays flat?

**Answer:** The allocator may hold pages for reuse without returning them to the OS yet.

### Exercise 16 — MEMORY PURGE

Does `MEMORY PURGE` guarantee an RSS reduction?

**Answer:** No. It depends on the allocator and page state; it does not delete dataset entries.

### Exercise 17 — SCAN

Does `SCAN 0 COUNT 100` guarantee exactly 100 keys? When does it stop?

**Answer:** No; COUNT is a hint. Continue with the returned cursor and stop when the cursor returns to `0`.

### Exercise 18 — Cluster

An application queries `INFO memory` on one primary of a Redis Cluster. Does `used_memory` include the other two primaries?

**Answer:** No. Metrics belong to the queried node.

### Exercise 19 — Java Null

Jedis `memoryUsage("not-exist")` returns null. What happens if assigned directly to `long`?

**Answer:** It can throw a `NullPointerException` due to unboxing; check nullable `Long` first.

### Exercise 20 — COW

During `BGSAVE`, `used_memory` barely changes yet cgroup memory grows by 1 GiB. What might cause this?

**Answer:** Possibly the child process, copy-on-write, or page cache; check `INFO persistence current_cow_size` and host/cgroup metrics.

## 25. Redis Memory Monitoring Implementation Checklist

- [ ] Identified Redis version, node/role, allocator, and host/container memory limits.
- [ ] Monitoring `used_memory`, `used_memory_rss`, `used_memory_peak`, and `maxmemory` in byte units.
- [ ] Monitoring `allocator_frag_bytes`, `allocator_rss_bytes`, and `rss_overhead_bytes`, not just one ratio.
- [ ] Dashboarding `MEMORY STATS total.allocated`, `overhead.total`, `dataset.bytes`, and `keys.count` per node.
- [ ] Understanding that `dataset.percentage` and `used_memory_dataset_perc` have different denominators.
- [ ] Tracking `mem_not_counted_for_evict` when AOF/replication is active.
- [ ] Tracking `maxmemory_policy`, `evicted_keys`, `expired_keys`, cache hits/misses, and write errors.
- [ ] Tracking `current_cow_size`, `rdb_last_cow_size`, and `aof_last_cow_size` if persistence is enabled.
- [ ] Reading OS/container/cgroup memory limits, OOM events, and swap pressure independently.
- [ ] When evaluating key size, measuring with `MEMORY USAGE` and explicitly recording the `SAMPLES` used.
- [ ] Distinguishing non-existent keys (null) from existing keys using minimal RAM.
- [ ] Using `OBJECT ENCODING` to investigate aggregate memory jumps.
- [ ] Using `SAMPLES 0` only on selected keys under safe measurement conditions.
- [ ] Never scanning the whole keyspace with `KEYS *` in production.
- [ ] When using `SCAN`, enforcing rate limits and handling duplicates and keys expiring mid-scan.
- [ ] Never treating the sum of per-key `MEMORY USAGE` as absolute instance RSS.
- [ ] Cross-checking data after `DEL`/`UNLINK` against allocator retention and lazyfree.
- [ ] Not enabling `MEMORY PURGE`/active defrag in production without benchmarks/runbooks.
- [ ] Not changing `maxmemory`/eviction policy just to make dashboards look better.
- [ ] When using Redis Cluster, collecting metrics **per primary/replica**.
- [ ] Controlling ACLs so only authorized monitoring accounts can run introspection commands.
- [ ] Never writing full key names, topology details, or sensitive data into metrics/logs.
- [ ] Having representative workload experiments to compare before/after encoding/TTL/key design optimizations.
- [ ] Having a runbook distinguishing dataset growth, buffers, fragmentation, eviction, and COW.
- [ ] After any change, re-measuring memory, latency, hit rate, replication, and application stability.

**Remember:** `MEMORY USAGE` shows how many bytes **one key** costs; `MEMORY STATS` breaks down **Redis server memory** into dataset, overhead, buffers, and allocator; `INFO memory` brings **allocated, RSS, peak, fragmentation, and maxmemory** metrics into monitoring. To decide between adding RAM or optimizing keys, combine all three, understand sampling and encoding, distinguish fragmentation from allocator retention, and cross-check OS/cgroup and real load. Never use a single ratio or single key size measurement to infer Redis's entire OOM risk.

## References

- [Redis — MEMORY USAGE: SAMPLES parameter, byte units, and nested aggregates](https://redis.io/docs/latest/commands/memory-usage/)
- [Redis — MEMORY STATS: dataset, overhead, allocator, and db metrics structure](https://redis.io/docs/latest/commands/memory-stats/)
- [Redis — INFO: field definitions in the memory and stats sections](https://redis.io/docs/latest/commands/info/)
- [Redis — OBJECT ENCODING and data type encodings](https://redis.io/docs/latest/commands/object-encoding/)
- [Redis — MEMORY DOCTOR: heuristic memory diagnostics](https://redis.io/docs/latest/commands/memory-doctor/)
- [Redis — MEMORY PURGE: requesting the allocator to return reclaimable pages](https://redis.io/docs/latest/commands/memory-purge/)
- [Redis — Key eviction: maxmemory, policies, and uncounted buffers](https://redis.io/docs/latest/reference/eviction/)
- [Redis — Memory optimization: encodings and fragmentation](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/)
- [Redis — Persistence: memory headroom and copy-on-write](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis — SCAN: cursor iteration, COUNT, and traversal properties](https://redis.io/docs/latest/commands/scan/)
- [Jedis 7.5.x — memoryUsage, memoryStats, memoryDoctor Java API](https://javadoc.io/static/redis.clients/jedis/7.5.3/redis/clients/jedis/commands/ControlCommands.html)
