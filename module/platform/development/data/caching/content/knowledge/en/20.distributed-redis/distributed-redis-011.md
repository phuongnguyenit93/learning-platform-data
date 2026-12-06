# Detecting Hot Keys, Big Keys, and Shard / Memory Fragmentation Imbalance

> **Module:** DATA_CACHING · **Chapter:** Distributed Redis

A Redis Cluster has four primaries, each owning roughly one quarter of the 16,384 hash slots. On dashboards, slot counts look evenly split and overall hit ratio remains high. Yet primary A constantly pegs CPU, p99 latency climbs, primary C shows unusually high RSS, while the remaining nodes sit idle. Adding another Redis node may not fix it: a **hot key** still belongs to one slot owner, a **big key** can still reside intact on one node, and **memory fragmentation** does not vanish merely by moving slots.

Three distinct phenomena are often lumped together as "Redis imbalance," though their mechanics differ sharply:

- **Hot key:** a key receiving more commands or bytes per second than its owning node can handle smoothly.
- **Big key:** a key whose value is oversized in bytes, element count, or read/write/delete cost; it may be accessed rarely.
- **Shard imbalance and memory fragmentation:** skew across nodes in key counts, bytes, QPS, slots, evictions, or allocator overhead. **Shard skew** and **allocator fragmentation** must be measured separately.

In the **DATA_CACHING** module, the goal is cutting latency and origin load while controlling correctness, freshness, and capacity. This lesson covers **detecting, classifying, safely measuring in production, and remediating** hot keys, big keys, skewed distributions, and memory fragmentation in distributed Redis—tying into cache keys, TTL, eviction, invalidation, cache stampedes, Caffeine L1, Redis L2, Spring Cache, and operational efficiency.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **traffic skew**, **key-size skew**, **slot/shard skew**, and **memory fragmentation** from real metrics.
2. Detect hot keys via application/proxy metrics and safe sampling, understanding the limits of `OBJECT FREQ`, `redis-cli --hotkeys`, and `SLOWLOG`.
3. Detect big keys via `redis-cli --bigkeys`, `SCAN`, `MEMORY USAGE`, `STRLEN`, `HLEN`, `SCARD`, `ZCARD`, and checks that avoid pulling full values to clients.
4. Read `INFO MEMORY`, `MEMORY STATS`, and allocator/RSS ratios to spot **RAM retention diverging from live data**.
5. Evaluate Redis Cluster: slot ownership, per-primary bytes/QPS/latency, and why hash tags create **hot slots**.
6. Design diagnostic workflows **without reckless `KEYS *` or `MONITOR` in production**, using sampling, rate limits, stop conditions, and access controls.
7. Choose mitigations: Caffeine local caching, coalescing, data splitting, cardinality caps, suitable codecs, controlled `UNLINK`, rebalancing, or memory tuning after benchmarking.
8. Test impacts on TTLs, `sourceVersion`, invalidation, read replica lag, authorization, p95/p99, and DB QPS when changing key layouts.

## 2. A Slot-Balanced Cluster Can Still Be Severely Unbalanced

Redis Cluster maps keys into **16,384 hash slots** (0–16,383), normally using CRC16 and hash tags if valid tags exist. One slot belongs to one primary at a time. Redis never rebalances QPS or bytes based on per-key hotness merely because slot counts look equal.

~~~mermaid
flowchart TD
    Apps["Spring Boot API instances"] --> Router["Redis Cluster-aware client"]
    Router --> A["Primary A: 4096 slots, hot key"]
    Router --> B["Primary B: 4096 slots"]
    Router --> C["Primary C: 4096 slots, big key / high RSS"]
    Router --> D["Primary D: 4096 slots"]
    A --> RA["Replica A"]
    B --> RB["Replica B"]
    C --> RC["Replica C"]
    D --> RD["Replica D"]
~~~

Slot counts in the diagram illustrate an even four-way primary split. Replicas are not four extra shards of the keyspace; they hold copies per replication topology. Never assume slot count multiplies bandwidth/CPU for **a single key**.

### 2.1. Four Independent Axes to Measure

| Axis | Suggested Units | Question |
| --- | --- | --- |
| **Logical distribution** | Slots, key count/shard | Where do keys live? |
| **Access demand** | Commands/s, bytes/s, p99/shard | Which node serves disproportionate requests? |
| **Data volume** | Used memory, bytes/key, evictions | Which node stores huge objects or too many items? |
| **Allocated memory** | RSS, allocator active/resident, fragmentation | Why does OS RAM exceed Redis's reported live data? |

A node with many keys yet low QPS may run fine; a node with few keys yet one key at 30,000 GET/s becomes a bottleneck. Likewise, high RSS alone does not prove a **big key**: allocator page retention after deletions can also keep RSS elevated.

### 2.2. Do Not Lump Every Imbalance Under "Fragmentation"

In practice, people sometimes use the same word for **keyspace sharding** and **memory fragmentation**. This lesson separates:

- **Shard skew / placement imbalance:** uneven load or data across Redis primaries.
- **Allocator memory fragmentation:** allocator holds/allocates more memory than Redis live data actually needs, creating gaps between allocated, active, and resident bytes.
- **RSS overhead / OS effects:** RSS gaps from pages, allocator residency, buffers, fork/COW, lazy freeing, or OS/build factors.

These three demand different diagnostics. Moving slots fixes placement skew; it **does not automatically fix allocator fragmentation**. Enabling active defrag may trim fragmentation where supported; it **never splits load for a hot key**.

## 3. What Is a Hot Key and Why Is It Dangerous?

A **hot key** receives enough workload to materially impact its owning node, network, or application. No single cutoff like "over 1,000 GET/s is hot" fits all systems: a 100-byte value and a 1 MiB value cost completely different resources.

Suppose:

~~~text
Key: course-public:v3:tenant=17:locale=vi:id=735
GET rate: 25,000/s
Value size: 1 KiB
Redis owner: primary A
~~~

Payload read throughput for that key alone is roughly `25,000 KiB/s ≈ 24.4 MiB/s`, before protocol/TLS, replication, other keys, and network overhead. If the value is 64 KiB, the same 25,000 GET/s equals roughly **1,562.5 MiB/s of payload**, easily saturating the network despite identical command rates.

### 3.1. Bottleneck Mechanics of a Hot Key

~~~mermaid
flowchart LR
    R1["API instance A"] --> K["Hot key K -> Redis primary P"]
    R2["API instance B"] --> K
    R3["API instance C"] --> K
    R4["API instance D"] --> K
    K --> CPU["Redis CPU / network / command latency"]
    CPU --> Tail["p95/p99 climbs for all other keys on the same node"]
~~~

A key belongs to one slot served by one primary per topology. Under heavy load, **other keys on that same primary** suffer too because they share resources. Before fixing, distinguish whether the hot key is **read-heavy**, **write-heavy**, or **hot with large payloads**—remediations differ.

### 3.2. Forms a Hot Key Can Take

| Form | Manifestation | Example |
| --- | --- | --- |
| Hot read | High GET/hits, high bytes out or CPU | Popular course metadata |
| Hot write | Constant SET/HSET/INCR; strains replicas/AOF | Single-key shared counter |
| Hot miss | Hot key expires, triggering concurrent reloads | Cache stampede to DB |
| Hot delete/refresh | Frequent overwrites/deletes of huge structures | Partially mutated aggregate hash |
| Hot slot | Many keys sharing one hash tag/slot | All carts tagged `{all-users}` |

**Never mistake a 99% hit ratio for zero hot-key issues.** A node can return 100% cache hits yet overload on 30,000 commands/s to a single key.

## 4. Detecting Hot Keys: Start in the Application, Never Sweep Redis Blindly

Redis sees commands and keys, yet rarely exposes **per-key QPS metrics** out of the box. Safer operations combine:

1. **Per-Redis-shard metrics:** ops/s, CPU, network bytes, p95/p99, connected clients.
2. **Application or Redis proxy sampling:** cache operations, key families/hashed keys, bytes, latency, hit/miss, and origin loads.
3. **Targeted checks on suspect keys** rather than scanning or logging every request.
4. **Correlation against traffic sources:** user bursts, batch jobs, warm-ups, cron schedules, and TTL expirations.

### 4.1. Key Metrics Must Bound Cardinality

Never put individual `tenantId`, `courseId`, or full cache keys into Prometheus labels. Millions of keys generate millions of time series, overloading monitoring or leaking sensitive info.

Suggested shape:

~~~text
cache_get_total{cache="coursePublicV3",tier="redis",outcome="hit"}
cache_bytes_out{cache="coursePublicV3",bucket="1-4KiB"}
cache_latency_seconds{cache="coursePublicV3",tier="redis"}
~~~

To find top keys, use **controlled sampling**, short-window top-K/space-saving sketches, or masked/hashed traces with restricted access. Hashing alone does not guarantee anonymity; never embed raw tokens, permissions, or personal info inside cache keys.

### 4.2. OBJECT FREQ: An Indicator, Not Exact QPS

When Redis runs an **LFU**-family eviction policy and supports it, you can inspect:

~~~redis
OBJECT FREQ course-public:v3:tenant=17:locale=vi:id=735
~~~

Redis's LFU counter is a **decaying logarithmic approximation**, not raw GET/s or exact hit counts. A value of 180 does not mean 180 GET/s. Compare values relatively only after understanding LFU decay settings and measurement windows.

**Never flip `maxmemory-policy` to LFU directly in production just to run a diagnostic command.** Changing eviction policies alters working sets and hit ratios and requires separate testing/approval.

### 4.3. redis-cli --hotkeys

Some Redis CLI versions offer hot-key sampling:

~~~bash
redis-cli --hotkeys
~~~

This mode reads **LFU access counters**, so verify Redis version and whether an LFU eviction policy is active. On non-LFU deployments or multi-primary Redis Cluster, never assume it works or covers every shard automatically. `SCAN`-based tools still spend CPU and round-trips; run only within safe windows/throttles.

### 4.4. What Do SLOWLOG and commandstats Reveal?

~~~redis
INFO commandstats
SLOWLOG LEN
SLOWLOG GET 10
~~~

- `INFO commandstats` reports call counts and CPU time **per command type** on that node, not per-key QPS.
- `SLOWLOG` records commands exceeding the server execution-time threshold; it **does not capture full client network/queue delays**.
- Slowlog entries can expose key names and arguments; restrict access and retention.
- A hot key made of ultra-fast GETs may **never appear in slowlog** despite saturating traffic.

Never treat `SLOWLOG` as a complete list of "all hot keys." It complements application/proxy sampling by catching expensive commands.

### 4.5. MONITOR Carries Heavy Production Risk

`MONITOR` streams every command the server receives; on busy Redis, it adds substantial CPU/network overhead while exposing key names and arguments. **Never use `MONITOR` as a first-line production tool** or leave it running long to tally per-key QPS. If genuinely required, get approval, cap duration/load, and prepare an abort trigger; prefer app/proxy instrumentation or test environments.

## 5. Big Keys: Oversized in Multiple Ways

A **big key** is not merely a long Redis String. A Hash with 2 million fields, a List with half a million elements, a massive Sorted Set, or a Stream retaining millions of entries can all be big keys.

~~~text
course-public:735            -> String 150 KiB
course-index:t17:category42  -> Set 2,000,000 members
session-history:t17:735     -> List 500,000 elements
leaderboard:t17             -> ZSET 1,200,000 members
~~~

A big key can trigger:

- Memory skew: one node holds disproportionate bytes.
- Network bursts: fetching whole values via `GET` or full-collection reads.
- CPU/latency spikes: heavy collection operations, serialization/decompression.
- Costly deletes/slot migrations or lazy-free backlogs.
- Cache stampedes / GC pressure when reloaded or copied into Caffeine L1.

### 5.1. Big by Bytes Differs from Big by Cardinality

| Redis Type | Preliminary Size Check | Pitfall |
| --- | --- | --- |
| String | `STRLEN key` and `MEMORY USAGE key` | Huge byte count; full GET saturates network |
| Hash | `HLEN key`, `MEMORY USAGE key` | Many fields/values; `HGETALL` is heavy |
| List | `LLEN key`, `MEMORY USAGE key` | `LRANGE 0 -1` pulls entire collection |
| Set | `SCARD key`, `MEMORY USAGE key` | `SMEMBERS` returns every member |
| Sorted set | `ZCARD key`, `MEMORY USAGE key` | `ZRANGE 0 -1` can be massive |
| Stream | `XLEN key`, `MEMORY USAGE key` | Unbounded streams require retention policies |

`HLEN`/`LLEN`/`SCARD`/`ZCARD`/`XLEN` are cheap cardinality checks compared to dumping elements, yet **element count does not equal byte size**. A Hash with 100 1-MiB fields outweighs a Hash with 100,000 tiny fields.

### 5.2. Big Keys Hidden Inside JSON Values

A 100 KiB JSON String returned by GET looks like "one small key" under `DBSIZE`, yet Redis → API transfers 100 KiB per read and the JVM parses a large object graph. For moderately called, huge responses, bytes/GET matters more than key counts or raw QPS.

## 6. Safely Detecting Big Keys on Redis

### 6.1. redis-cli --bigkeys: A Starting Tool, Not an Exact Memory Ranking

~~~bash
redis-cli --bigkeys
~~~

This scans the keyspace and reports largest keys by type-appropriate metrics like String length or collection cardinality. **Do not assume the output ranks top 100 RAM consumers accurately**; string length/cardinality omits allocator overhead and individual element sizes.

Check before running:

- A single invocation may scan only **one Redis node**, missing other Redis Cluster shards.
- It issues scan/inspection commands across keys, consuming resources; enforce rate/sampling budgets.
- Output prints key names, requiring masking, access controls, and bounded retention.
- Flags, throttling options, and output vary across Redis CLI versions; verify your binary.

### 6.2. Namespace-Scoped SCAN Sampling

~~~redis
SCAN 0 MATCH course-public:v3:tenant=17:* COUNT 100 TYPE string
~~~

Redis returns a new cursor and a key batch. Iterate until the cursor returns `0`; **an empty batch does not mean scanning finished**, `COUNT` is only a hint, and `SCAN` can yield duplicates. Rate-limit SCAN calls/s, cap total sampled keys, and never accumulate all keys in memory.

In Redis Cluster, `SCAN` normally scans only the connected node; organize **per-primary sampling** per live topology/driver and account for resharding. Never assume one `SCAN` on primary A covers the whole cluster.

### 6.3. What Does MEMORY USAGE Mean?

~~~redis
MEMORY USAGE course-public:v3:tenant=17:locale=vi:id=735
MEMORY USAGE course-index:t17:category42 SAMPLES 5
~~~

`MEMORY USAGE key` estimates bytes used by the key/value and internal overhead per Redis implementation. For large collections, `SAMPLES` controls how many elements get sampled; `SAMPLES 0` inspects deeply and **is expensive on huge collections**, so avoid blanket use in production.

Never infer:

~~~text
MEMORY USAGE key = 100 KiB
=> Deleting the key immediately shrinks process RSS by 100 KiB
~~~

Allocators retain pages for reuse, lazy freeing takes time, and Redis carries other overhead. `MEMORY USAGE` is a useful **per-key** metric, not an exact slice of total RSS.

### 6.4. Avoid Commands Pulling Full Values to Clients

Never run `HGETALL`, `SMEMBERS`, `LRANGE key 0 -1`, `ZRANGE key 0 -1`, or massive String `GET`s **just to measure size** when `MEMORY USAGE`/cardinality exist. When inspecting elements:

- Hash: bounded `HSCAN`, without expecting an atomic snapshot.
- Set: bounded `SSCAN`.
- Sorted set: bounded `ZSCAN`.
- List: `LRANGE` over a small explicit index slice.
- Stream: `XRANGE`/`XREVRANGE` with bounded `COUNT`.

Cap every sampling operation by **command count, returned bytes, and time**; giant objects can still spike resources on one GET/serialization.

## 7. Why Do Big Keys Slow Down Normal Operations?

Some Redis commands scale with **element count or payload size**, not just call count. `HGETALL` traverses all fields, `SMEMBERS` dumps all members, and deleting huge collections strains memory reclamation.

~~~mermaid
flowchart LR
    A["One huge Redis key"] --> B["GET / HGETALL / full collection"]
    B --> C["Response bytes + Redis CPU"]
    C --> D["Network + JVM decode / allocation"]
    D --> E["GC / API p99 climbs"]
    A --> F["DEL / UNLINK / reshard"]
    F --> G["Memory reclaim / migration overhead"]
~~~

### 7.1. Example: 80 MiB Over the Network

With an 80 MiB raw value and ~100 MiB/s effective throughput from Redis → API, transferring payload alone takes **roughly 0.8 seconds** simply by division:

~~~text
80 MiB / (100 MiB/s) = 0.8 s
~~~

That excludes RTT, Redis processing, TLS, client decoding, GC, contention, and HTTP output serialization. Hence even a rarely read big key creates **latency outliers**.

### 7.2. Big Keys and Burst Memory

Reading an 80 MiB value can simultaneously occupy Redis read buffers, socket buffers, client `byte[]`, deserialized Java objects, response buffers, and logging/metrics copies. Instantaneous total memory **is far above 80 MiB**. Concurrent requests reading a big key spike both heap and network violently.

### 7.3. Deleting Big Keys: DEL vs. UNLINK

~~~redis
UNLINK obsolete:huge:hash
~~~

`UNLINK` unlinks the key from the keyspace immediately and offloads heavy memory freeing to background threads where applicable. `DEL` can perform heavier synchronous reclamation. Still, **UNLINK is not harmless**: the key vanishes instantly, cache misses surge, and lazy-free backlogs can grow.

Never fire unbounded `UNLINK` across millions of big keys expecting instant RAM drops; batch, rate-limit, enforce origin load budgets, and monitor Redis memory and background reclamation.

## 8. Memory Fragmentation: Separating Allocated RAM from Live Data

Redis uses a memory allocator that can hold onto freed memory blocks for reuse. After deleting many large keys, live data drops fast while process RSS falls slowly, or fragmented pages cannot immediately return to the OS.

### 8.1. Key Indicators to Inspect

~~~redis
INFO MEMORY
MEMORY STATS
MEMORY DOCTOR
~~~

Commonly important fields in `INFO MEMORY`:

| Field | Operational Meaning | Caution |
| --- | --- | --- |
| `used_memory` | Bytes Redis allocates per Redis's allocator accounting | Not total RSS |
| `used_memory_rss` | OS resident RAM reported for the process | Includes multiple overhead sources |
| `used_memory_peak` | Recent/tracked peak memory usage | Can vastly exceed current usage |
| `used_memory_dataset` | Estimated bytes used by dataset | Separate from Redis internal overhead |
| `mem_fragmentation_ratio` | Relative RSS vs. Redis-reported memory | **Not pure allocator fragmentation** |
| `allocator_frag_ratio` | Allocator active vs. allocated gap where available | Better indicator for allocator fragmentation |
| `allocator_rss_ratio` | Allocator resident vs. active gap where available | Reflects pages retained by allocator |
| `rss_overhead_ratio` | RSS beyond allocator resident where available | Can stem from non-allocator components |
| `lazyfree_pending_objects` | Objects queued for async reclaim where available | Monitor backlog after UNLINK/expiry |

Exact fields vary by **Redis version, OS, allocator, and build**. Never hardcode "missing field = 0"; record **unavailable** and pick supported metrics.

### 8.2. RSS/Used-Memory Ratio Is Only a Screening Signal

Hypothetical example:

~~~text
used_memory     = 4 GiB
used_memory_rss = 7 GiB
ratio            = 7 / 4 = 1.75
~~~

A ratio of 1.75 shows Redis retains more resident RAM than `used_memory`, yet **does not prove all 3 GiB is reclaimable fragmentation**. Inspect `allocator_frag_ratio`, `allocator_rss_ratio`, `rss_overhead_ratio`, peak history, fork/COW/persistence, lazy free, and workloads.

### 8.3. High Ratios on Small Datasets Mislead

If `used_memory` = 20 MiB and RSS = 50 MiB, ratio 2.5 looks alarming yet differs by only 30 MiB. A 100 GiB node at ratio 1.5 is far more serious. **Always inspect absolute bytes, trends, memory limits, and latency**, never alert on a bare ratio alone.

### 8.4. Unchanging RSS After Deletions Can Be Normal

~~~text
T0: Redis holds 6 GiB data, RSS 7 GiB.
T1: Cleanup UNLINKs 2 GiB data.
T2: used_memory drops to 4 GiB.
T3: RSS stays near 6.5 GiB due to allocator/background reclaim.
~~~

Do not repeat cleanups just because RSS hasn't dropped proportionally; check lazy-free backlogs, allocator metrics, and available RAM. In some hosts, retained pages serve future allocations harmlessly; under tight container limits, RSS remains an operational risk to manage.

## 9. Fragmentation Imbalance Across Primaries and Other Causes

Two primaries with similar `used_memory` can exhibit very different RSS and fragmentation metrics:

| Node | used_memory | RSS | RSS / used_memory | Preliminary Diagnosis |
| --- | ---: | ---: | ---: | --- |
| A | 4 GiB | 4.8 GiB | 1.20 | Relatively low overhead |
| B | 4 GiB | 7.2 GiB | 1.80 | Inspect allocator/peak/reclaim |
| C | 2 GiB | 3.6 GiB | 1.80 | Inspect absolute bytes and memory headroom |
| D | 5 GiB | 5.8 GiB | 1.16 | Larger dataset; possibly nearing maxmemory |

Never "balance fragmentation ratios" by randomly migrating hash slots; that adds bytes, network traffic, and misses while RSS barely budges right away. Instead ask:

1. Did Node B recently delete a huge set/hash?
2. Did `UNLINK`, evictions, TTL expirations, or migrations cause heavy alloc/free churn?
3. Are `allocator_frag_ratio` or `allocator_rss_ratio` actually high, or is `rss_overhead_ratio` the culprit?
4. Did background saves/AOF rewrites or fork/COW skew memory patterns?
5. Does the node have CPU headroom for active defrag if supported by the Redis build?

### 9.1. Active Defragmentation Is Not a One-Click "Fix"

Redis supports **active defragmentation** on compatible builds/allocators/versions; it spends CPU compacting allocations to reduce fragmentation over time. Never enable or crank it up directly while a cluster is CPU-bound from hot keys.

Safe process:

- Verify Redis build/allocator support and real fragmentation indicators.
- Benchmark in a representative environment, watching CPU and p99 latency.
- Roll out with approval, single-node canary, and rollback plans.
- Track reclaimed bytes, CPU spent, RSS, and allocator ratios across multiple cycles.

### 9.2. MEMORY PURGE Is Not a Guarantee

Some builds/allocators offer `MEMORY PURGE` to **ask the allocator to release pages**. Effectiveness depends on allocator and memory state; it may barely reduce RSS, costs CPU, and never fixes big/hot key root causes. Never automate infinite "fragmentation-cure" purge loops.

### 9.3. Separate JVM Heap from Redis RAM

Caffeine L1 has its own heap/GC inside each JVM, while Redis has its own allocator and RSS. If Java heap grows after GETting a big key, do not blame Redis fragmentation. Measure **Redis memory**, **JVM allocated bytes**, **GC pauses**, network, and DTO sizes separately.

## 10. Redis Cluster: Detecting Shard Skew and Hot Slots

Redis hashes keys to slots and assigns slots to primaries. Adding nodes/resharding transfers **slot ownership**, never splitting **a single key** across multiple primaries.

~~~text
key K -> hash slot 8452 -> primary A
All GET/SET for K -> current owner of slot 8452 per active topology
~~~

### 10.1. Inspecting Topology and Slots

~~~redis
CLUSTER INFO
CLUSTER SHARDS
CLUSTER KEYSLOT course-public:v3:tenant=17:locale=vi:id=735
~~~

`CLUSTER SHARDS` is available on supporting Redis Cluster versions; older setups use `CLUSTER SLOTS`. Distinguish:

- **Slots per primary:** shows logical hash-space split.
- **Keys per slot:** can vary wildly across slots.
- **Bytes and QPS per slot:** cannot be inferred from slot counts or key counts.
- **Per-shard latency:** can spike from hot keys, big commands, network, or unrelated CPU load.

`CLUSTER COUNTKEYSINSLOT slot` inspects key count in one slot on the owning node, yet never iterate all 16,384 slots rapidly in production assuming it is harmless. Throttle and sample deliberately.

### 10.2. Hash Tags Causing Slot Concentration

Example:

~~~text
cart:{user-991}:summary
cart:{user-991}:items
~~~

Sharing tag `user-991` puts both in one hash slot, useful for same-slot multi-key ops. However:

~~~text
cart:{all-users}:user-991
cart:{all-users}:user-992
cart:{all-users}:user-993
~~~

forces everyone under tag `all-users`, dumping huge key volumes into **one slot** and potentially one hot shard. Audit key naming/hash tags before adding nodes or moving slots.

### 10.3. Balanced Slot Counts Yet Skewed Bytes/QPS

Suppose all primaries hold 4,096 slots, while node A holds slots containing hot/large keys. **Targeted slot migration** can reduce inter-node skew if those slots hold **many independent keys** that can be spread out.

If one slot contains **one overwhelming hot key**, moving that slot merely moves the bottleneck from A to B. Cutting load requires mitigating the hot key in the application, valid read replicas, or **consistency-safe** distributed key designs.

## 11. Diagnostic Workflow: From Symptom to Root Cause

When Redis p99 rises or one node hits memory pressure, do not start by scanning millions of keys. Follow a decision tree:

~~~mermaid
flowchart TD
    Start["Abnormal Redis p99 / CPU / memory"] --> First["Compare primaries: QPS, bytes, CPU, used_memory, RSS"]
    First --> Q{"Skewed QPS / bytes out?"}
    Q -->|"Yes"| Hot["Sample top keys / hot slots / API callsites"]
    Q -->|"No"| M{"Skewed used_memory / evictions?"}
    M -->|"Yes"| Big["Sample big keys, cardinality, TTL, slot mapping"]
    M -->|"No"| F{"RSS >> used_memory?"}
    F -->|"Yes"| Frag["Check allocator ratios, lazyfree, peak, persistence"]
    F -->|"No"| Other["Check network, pools, persistence, commands, origin"]
    Hot --> Decision["Pick root-cause remediation"]
    Big --> Decision
    Frag --> Decision
    Other --> Decision
~~~

One node can simultaneously exhibit **hot keys + big keys + fragmentation**. This tree orders narrowing steps, not mutually exclusive categories.

### 11.1. Step 1: Cluster Dashboard First

Collect per primary:

~~~text
time_window, primary_id, role, slot_count,
commands_per_second, read_ops, write_ops,
network_in_bytes_per_second, network_out_bytes_per_second,
cpu_user/system, p95/p99,
used_memory, used_memory_rss, used_memory_peak,
mem_fragmentation_ratio, allocator_frag_ratio,
evictions, expired_keys, keyspace_hits, keyspace_misses,
lazyfree_pending_objects, replication_lag
~~~

Not every metric exists under these exact names in `INFO`. Use proper exporters/driver instrumentation, verifying field meanings and delta-rate calculations on cumulative counters. Cumulative counters are not instantaneous commands/s without differentiating over time.

### 11.2. Step 2: Pick the Right Diagnostic Question

- **High QPS, normal memory:** look for hot reads/writes, command mix, hot slots, client bursts.
- **High memory, normal QPS:** look for big keys, high key counts, overly long TTLs, eviction/config issues.
- **High RSS, falling used_memory:** look for allocator fragmentation, lazy-free backlogs, peaks/forks.
- **Skewed key counts across primaries:** inspect slot distribution, hash tags, tenant/keyspace skew.
- **High p99 with flat QPS:** inspect big commands, persistence/CPU, networks, client pools, GC.

### 11.3. Step 3: Sample Keys Strictly Within Scope

Set budgets:

~~~text
scope          = 1 cache namespace or 1 suspect primary
SCAN calls/s   = measured/approved cap
sample keys    = planned maximum
per-key checks = MEMORY USAGE / TYPE / cardinality as needed
time budget    = short, with cancel trigger
output         = stats + masked IDs, never full sensitive values
~~~

Never start with `KEYS *`, `HGETALL` on big hashes, or prolonged `MONITOR`. If diagnostics degrade Redis latency, stop immediately and sample from the application side.

## 12. Formulas and Capacity Estimates

### 12.1. QPS Skew

To quantify imbalance:

~~~text
QPS_skew = max(primary_QPS) / mean(primary_QPS)
~~~

For four nodes with QPS 45,000, 14,000, 11,000, 10,000:

~~~text
mean = (45,000 + 14,000 + 11,000 + 10,000) / 4 = 20,000/s
QPS_skew = 45,000 / 20,000 = 2.25
~~~

A ratio of 2.25 shows the hottest node handles 2.25x average load; it does not prove Redis is overloaded by itself. Compare against **CPU, bytes, p99, and capacity limits** of that specific node.

### 12.2. Memory Skew

~~~text
memory_skew = max(used_memory_primary) / mean(used_memory_primary)
~~~

If primary A holds 5 GiB while others hold 2/2/3 GiB, mean = 3 GiB, skew ≈ 1.67. Yet if A intentionally has double B's RAM by design, **skew may be intentional**; compare usage against per-node capacity and target weights.

### 12.3. Cost of One Hot Key

~~~text
hot_key_read_bytes_per_s ≈ GET_per_s * average_response_bytes
~~~

At 25,000 GET/s and 1 KiB/GET: ~24.4 MiB/s payload. At 64 KiB/GET: 1,562.5 MiB/s. Both say "25,000 ops/s" while posing vastly different bottlenecks.

### 12.4. Miss Cost When Splitting/Deleting a Hot Key

If a key sees 20,000 req/s and origin loading takes 80 ms:

~~~text
20,000 requests/s × 0.080 s = ~1,600 requests
~~~

This estimates requests arriving inside the **miss window** at average arrival rate, not necessarily "Redis will run 1,600 DB queries." With **single-flight**, actual loads drop; across 8 independent JVMs when Redis L2 also misses, multiple cross-JVM loaders can still fire.

## 13. Mitigating Hot Read Keys: From Lowest Risk to Most Complex

### 13.1. Caffeine L1 to Absorb Reads

A public key reads 20,000 req/s across 8 JVMs. If each instance gets 95% Caffeine L1 hit rate on that key:

~~~text
Total requests    = 20,000/s
L1 misses         = 5% => 1,000 Redis GET/s
Saved Redis GETs  ≈ 19,000/s vs. no L1
~~~

This is an idealized model; actual hit rates depend on access skew, key TTLs, restarts, evictions, warm-up, and invalidations. L1 cuts Redis QPS while adding heap/GC overhead and **multi-instance freshness** challenges.

Java example:

~~~java
Cache<String, CourseView> l1 = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(10))
    .recordStats()
    .build();

CourseView view = l1.get(
    canonicalKey,
    key -> redisOrSourceLoader.load(key));
~~~

`Cache.get(key, mappingFunction)` coalesces concurrent loads **within one JVM**, not as a distributed lock. For sensitive hot keys, a 10-second TTL **does not enforce immediate permission revocations**; use events/version checks or stronger origin paths.

### 13.2. Eliminate Redundant Commands

Check whether the application calls:

~~~text
GET K
TTL K
EXISTS K
GET K again
~~~

for a single request. Every extra command burns CPU/RTT. Bundle required metadata inside envelopes, drop duplicate checks, or pipeline safely **without altering semantics**. Never issue separate GET+TTL expecting an atomic snapshot if writers can mutate the key between commands.

### 13.3. Read Replicas: Benefits and Limits

Some Redis clients/topologies support reading from replicas. That distributes reads, yet **standard replication is asynchronous** and replicas can lag. Classify data carefully:

- Eventual-consistency public metadata: replica reads acceptable within freshness budgets.
- Read-your-writes, permissions, checkout: verify `sourceVersion`/commit watermarks or use stronger read paths.
- Write-heavy hot keys: replication also consumes network/CPU; never treat replicas as free throughput.

### 13.4. Conditional Hot-Key Replication Across Multiple Keys

Some teams create:

~~~text
course-hot:v3:735:copy0
course-hot:v3:735:copy1
course-hot:v3:735:copy2
~~~

to scatter reads across slots. This **heavily complicates consistency**:

1. Every copy must share `sourceVersion`/tenant/permission scope.
2. Writers must update or invalidate **all copies** promptly.
3. Readers must never pick a random copy below required freshness.
4. TTL/refresh/cold starts can multiply origin load.
5. Redis Cluster slot mapping and hash tags might accidentally collapse all copies into the **same slot**.

Use only after proving L1/read replicas insufficient and accepting synchronization/fencing costs. Never recommend "just add a random suffix" unconditionally.

### 13.5. Hot Write Keys

If one key runs tens of thousands of `INCR`s/sec, L1 read caching helps little. Techniques like sharded counters, batch aggregation, or message streams **change accuracy contracts and update latency**. Never shard critical financial/scoring counters if business rules demand real-time atomic global totals.

## 14. Mitigating Big Keys: Changing Layouts and Access Paths

### 14.1. Split Oversized Values into Bounded Pages/Chunks

Instead of caching 2 million course IDs in one giant Set:

~~~text
course-index:t17:category42:all -> 2,000,000 IDs
~~~

design:

~~~text
category-page:v3:t17:c42:filterA:sortLatest:p0:size50
category-page:v3:t17:c42:filterA:sortLatest:p1:size50
category-count:v3:t17:c42:filterA
~~~

Benefits: requests load only needed pages, values stay small, and keys scatter across slots. Trade-off: **complex invalidation dependencies** when adding/removing courses alters membership/order/counts; use group generations, TTLs, post-commit events, and proper versioning.

### 14.2. Cap Collections via Retention Policies

If a Stream/List grows via appends, enforce element/age bounds or archiving per business policy. A cache should never become an unbounded event log merely because nobody configured retention.

- `XTRIM` bounds streams per policy, minding approximate vs. exact trimming and active readers.
- Lists/sorted sets can be trimmed to ranges matching workflows.
- Overly wide hashes can split by owner/category/page.

Never apply trimming commands to authoritative source data or queues with unread consumers; this lesson addresses **rebuildable caches**, not purging business records.

### 14.3. When Does Compression Pay Off?

A repetitive 200 KiB JSON payload can shrink dramatically with an appropriate codec at the cost of compression/decompression CPU and schema overhead. Measure separately:

~~~text
raw_bytes -> compressed_bytes -> Redis bytes
Redis GET -> decompress CPU -> deserialize -> DTO
~~~

When Caffeine L1 stores DTOs, decode cost hits only L1 misses/L2 hits. For small or already-compressed payloads, compression can actually bloat sizes. Optimize beyond compression ratio: watch API p95/p99, Redis/network bytes, JVM CPU/GC, and origin QPS.

### 14.4. Never Delete Big Keys Without Accounting for Misses

`UNLINK bigKey` frees keyspace fast, yet subsequent requests reload the huge value from the DB or an expensive API. If the entry stays in demand, deleting to "free RAM" triggers a loop of **load → memory spike → evict → load**. Fix representation, admission rules, or key splitting before purging.

## 15. Mitigating Memory Fragmentation and RSS Skew

### 15.1. Classify Root Causes Before Intervening

| Observation | Likely Cause | Priority Action |
| --- | --- | --- |
| High `used_memory` matching RSS | Actually large dataset/overhead | Big keys, TTLs, namespaces, memory budget |
| `used_memory` dropped, RSS stays high | Allocator retained pages, lazy freeing, COW | Check ratios, pending objects, peaks, persistence |
| High `allocator_frag_ratio` | Allocator active vs. allocated mismatch | Benchmark defrag and size patterns |
| High `rss_overhead_ratio` | RSS outside allocator residency | Inspect OS/process, forks, buffers, build |
| Evictions rising near `maxmemory` | Working set exceeds capacity | Admission, TTLs, scale/reshard |
| High CPU, low fragmentation ratio | Not primarily fragmentation | Check hot keys/commands, network |

These are diagnostic leads, not rigid rules matching every symptom. Inspect trends over time, absolute bytes, and recent deploys/reshards/cleanups.

### 15.2. Active Defrag, Memory Purge, Rolling Restarts

- **Active defrag:** consider when supported by allocator/build and fragmentation measurably hurts. Cap CPU usage, canary first, and track p99.
- **MEMORY PURGE:** asking the allocator to release pages can help in suitable cases, does not guarantee RSS drops, costs overhead, and requires approval.
- **Rolling restarts/failovers:** reset RSS state yet cause cold caches, replica/failover risks, and DB stampedes. Never reboot a cluster solely to improve a ratio without recovery plans.
- **Fix root churn:** if applications keep allocating/freeing huge values identically, one defrag run won't stop recurrence.

### 15.3. Container Memory Limits Are a Separate Axis

Redis `maxmemory` drives eviction from Redis's memory accounting, distinct from **cgroup/container RSS limits**. If RSS climbs despite moderate `used_memory`, tight container limits still OOM-kill the process. Budget headroom for RSS and fork/persistence peaks, not `maxmemory` alone.

## 16. Slot Rebalancing: When It Helps and When It Doesn't

Suppose all 4 primaries hold 4,096 slots, yet:

~~~text
Primary A: 5.4 GiB used_memory, 45,000 ops/s
Primary B: 2.1 GiB used_memory, 14,000 ops/s
Primary C: 2.5 GiB used_memory, 11,000 ops/s
Primary D: 2.8 GiB used_memory, 10,000 ops/s
~~~

A likely holds heavy data or hot slots. Before migrating slots:

1. Measure **bytes, ops/s, and p99** of candidate slots/key families, not slot counts.
2. Confirm receiving primaries have **memory/network/CPU headroom**.
3. Budget key migration overhead, `MOVED`/`ASK` redirects, and temporary traffic spikes.
4. Run rebalancing/canary in approved windows, watching origin misses and replication.
5. Abort if p99, Redis CPU, memory, or DB QPS exceed budgets.

### 16.1. Moving Slots Does Not Split a Hot Key

If A holds one key taking 25,000 ops/s, moving its slot to B **relocates the hot node** rather than splitting the key across 4 primaries. For single-key overload, cut Redis requests (L1), distribute reads consistency-safely, or redesign the data layout.

### 16.2. Moving Slots with Big Keys Is Expensive

A slot packed with big values drives heavy network/CPU cost and latency spikes during migration. Sample sizes upfront, plan bandwidth, and verify cluster-aware clients. Never combine resharding with full namespace purges or key-format migrations without testing the combined load.

### 16.3. Never Treat Equal Slot Counts as the Sole Goal

In heterogeneous hardware clusters, slot counts per primary **need not be equal**. Nodes with larger RAM/CPU can intentionally hold more slots. Aim for SLOs and capacity budgets, not "symmetrical" slot charts.

## 17. Cache-Aside, Invalidation, and Freshness After Layout Changes

Adding Caffeine L1, paging big keys, or changing hash tags alters **key counts and invalidation dependencies**. Without updating invalidation, performance tuning causes data bugs.

### 17.1. New Cache Keys Need Full Scope Contracts

~~~text
course-public:v4:tenant=17:locale=vi:id=735
category-page:v4:tenant=17:category=42:g20:sort=latest:p0:size=50
~~~

Keys must encode tenant, locale, projection, filter, schema, and sensitive scopes; never share `course:735` across public DTOs and student entitlements. Placing new keys in a fresh namespace lets legacy entries expire naturally without immediate bulk purges.

### 17.2. Race Between Origin Updates and Late Loaders

~~~mermaid
sequenceDiagram
    participant R as Cache loader R
    participant DB as Origin DB
    participant W as Writer W
    participant Redis
    R->>DB: Read v41 from replica
    DB-->>R: v41
    W->>DB: Commit primary v42
    W->>Redis: Invalidate or bump generation
    R->>Redis: SET cache v41 with fresh TTL
    Note over Redis: Stale fill without fencing
~~~

Hot-key mitigations don't stop this race. Read adequately fresh origins when `minSourceVersion` applies, compare versions/generations on publish, and enforce atomic conditional writes on authoritative stores. `SET NX` alone is insufficient: keys left empty after invalidation still accept stale v41.

### 17.3. Copying Redis L2 to Caffeine L1

If a Redis value has lived 110 seconds inside a 120-second hard budget, loading it into L1 must never grant another independent 60 seconds. Use `loadedAt`/`hardExpiresAt` or remaining allowed TTL so **source age never extends** across tiers.

### 17.4. Hot Keys and Access Permissions

A cached "user may access course" grant that gets revoked must update/invalidate within security SLOs. Never serve stale copies from read replicas or Caffeine L1 just to trim Redis QPS. For sensitive permissions, prefer fail-closed/guaranteed origin paths over random replica reads.

## 18. Cache Stampedes After Fixing Big/Hot Keys

Unlinking a big key or shifting hash slots triggers **cold misses**. If 8 JVMs miss L1 and Redis L2 misses too, each JVM can launch a loader, especially for hot keys:

~~~text
Redis key K UNLINKed
  -> multiple API L1 misses or L1 TTL expiry
  -> concurrent GETs hit Redis
  -> on Redis miss, query DB/service
  -> publish new value; enforce version/freshness checks
~~~

Coordinated mitigations:

- Caffeine `get(key, loader)` or `AsyncLoadingCache` for local single-flight.
- Service-wide DB/origin concurrency caps (bulkheads, bounded queues, timeouts).
- Prewarm hot keys/new pages if the origin has headroom and snapshots are fresh.
- TTL jitter so keys don't expire simultaneously.
- When cross-JVM coalescing is truly required, use tokened distributed leases with **fencing**; never `SET lock NX PX` followed by unconditional `DEL`.
- Monitor origin QPS after rollouts; never assume "balanced Redis means happy DB."

### 18.1. Negative Caching Does Not Cure Origin Failures

A nonexistent hot key can flood DB SELECTs. Use negative caching only when the origin **confirmed nonexistence**, with short TTLs and invalidation on CREATE. Never turn Redis timeouts or lagging replicas missing a CREATE into long-lived negative entries.

## 19. Minimal Diagnostic Dashboard

Group by **primary/shard, cache namespace, request type, and payload bucket**; never put full keys in labels.

| Logical Metric | Role | Question |
| --- | --- | --- |
| `redis_commands_per_second` | Throughput/node | Which node receives skewed command load? |
| `redis_network_bytes_out_per_second` | Bandwidth/node | Are hot large-value GETs running? |
| `redis_cpu_usage` | CPU/node | Are commands or background tasks heating CPU? |
| `redis_command_latency_seconds` | p50/p95/p99 | Is load hurting user traffic? |
| `redis_used_memory_bytes` | Node usage | Is dataset skewed across shards? |
| `redis_used_memory_rss_bytes` | OS RSS | Is resident RAM abnormally high? |
| `redis_allocator_frag_ratio` | Allocator | Signs of fragmentation? |
| `redis_lazyfree_pending_objects` | Background reclaim | Backlog from UNLINK/expiries? |
| `redis_evicted_keys_total` | Capacity | Which nodes lack memory headroom? |
| `redis_expired_keys_total` | TTL | Are masses of keys expiring together? |
| `cache_get_total` | L1/L2, hit/miss | Is L1 absorbing hot Redis traffic? |
| `cache_payload_bytes` | Size/type buckets | Any big keys or size drift? |
| `cache_big_key_candidates_total` | Keys exceeding threshold | Are big keys multiplying? |
| `cache_hot_key_sampled_rate` | Top-K sampling | Any hyper-hot key family? |
| `redis_cluster_slot_owner` | Slot→primary | Topology skew or active migration? |
| `db_source_reads_total` | Reads/s | Do evictions/rebalances cause stampedes? |
| `cache_stale_fill_rejected_total` | Version fencing | Are old loaders showing up? |
| `api_request_duration_seconds` | p95/p99 | Did user experience improve? |

These are **suggested metric names**, not guaranteed out-of-the-box exporter fields. Metrics like top-K per key, payload histograms, and stale-fill rejects require app/proxy instrumentation. Compute rates from cumulative counters properly, noting restarts/failovers to avoid false spikes.

### 19.1. Never Look Only at Averages

A cluster with 0.5 ms p50 Redis latency yet 120 ms p99 from occasional big-key commands still times out APIs. Inspect **p95/p99 per node, command type, and endpoint**; with two tiers L1/L2, track which requests actually hit Redis.

### 19.2. Alert on Measured Thresholds

Illustrative guidance:

~~~text
ALERT if:
  - a primary's Redis p99 breaches SLO continuously
  - memory headroom drops low while evictions climb
  - QPS_skew jumps alongside hot-node CPU
  - absolute allocator fragmentation bytes exceed budget
  - DB origin QPS spikes after migrations/cleanups
  - stale/authorization errors follow cache key changes
~~~

No single numeric threshold fits every cluster. A 2-vCPU node and a 16-vCPU node have vastly different ceilings; tune thresholds to hardware, traffic, and data criticality.

## 20. Low-Risk Production Investigation Procedure

### Phase A — Confirm Symptoms

1. Note start time, Redis topology/roles, per-shard CPU/memory/network, and API errors/p99.
2. Compare against pre-incident baselines; check deploys, TTL expiries, reshards, restarts, large cleanups, or compression/serializer changes.
3. Separate hot Redis primaries from slow DBs, networks, or Java GC.

### Phase B — Narrow Scope

1. Isolate **one anomalous primary**, cache name, or suspect key family.
2. Collect `INFO MEMORY`, `INFO commandstats`, and `MEMORY STATS` under safe rates and permissions.
3. Sample from apps/proxies first; if needed, run bounded `SCAN`s to spot big keys.
4. Inspect hash tags, slot maps, and per-slot concentration in small batches.

### Phase C — Confirm via Bounded Experiments

1. Reproduce in staging or via traffic replay if feasible.
2. Measure authorized sample keys: `MEMORY USAGE`, `TYPE`, cardinality.
3. Canary reducing Redis GETs via L1 or changing layout for **one cache name**.
4. Measure Redis p99, JVM heap/GC, origin QPS, hit ratios, `sourceVersion`, and new costs.

### Phase D — Rollout and Rollback

- Run **dry-runs** ahead of destructive operations.
- Enforce scope allowlists, owner approvals, rate/CPU/DB budgets, deadlines, and kill switches.
- Version every key-schema change with bounded legacy TTLs and migration/rollback plans.
- Halt if p99, memory headroom, DB QPS, or data correctness breaches limits.

**Never** combine `KEYS *`, long `MONITOR`, `HGETALL` on big hashes, `MEMORY USAGE ... SAMPLES 0` across all keys, unthrottled `UNLINK`, or heavy slot resharding during peak hours.

## 21. Scoped Diagnostic Commands

Examples are **for reference**, to run only on authorized instances/test namespaces; production needs explicit budgets and operational approval.

### 21.1. Overview of One Redis Node

~~~bash
redis-cli INFO MEMORY
redis-cli INFO commandstats
redis-cli INFO stats
redis-cli MEMORY STATS
~~~

In Redis Cluster, `INFO`-style commands report **the single connected node**, not cluster-wide primary totals. Aggregate explicitly across topology, separating primaries from replicas so copies aren't double-counted as unique dataset capacity.

### 21.2. Sampling a Specific Key

~~~bash
redis-cli TYPE 'demo:course:v3:735'
redis-cli MEMORY USAGE 'demo:course:v3:735'
redis-cli PTTL 'demo:course:v3:735'
redis-cli STRLEN 'demo:course:v3:735'
~~~

`STRLEN` applies only to Redis Strings; use `HLEN`/`LLEN`/`SCARD` for Hashes/Lists/Sets. A key expiring or deleting mid-commands can make `TYPE`/`MEMORY USAGE`/`PTTL` inconsistent: **these are not transactional snapshots**.

### 21.3. Verifying Hot Slots

~~~bash
redis-cli CLUSTER KEYSLOT 'demo:course:v3:735'
redis-cli CLUSTER INFO
~~~

To learn the owner node, check topology via cluster-aware clients or `CLUSTER SHARDS`. Never judge a slot hot solely from its slot number; rely on per-key QPS/bytes or gateway sampling.

### 21.4. Commands That Are Not Default Sweep Tools

~~~text
KEYS *                        # scans huge keyspaces in a single command
MONITOR                       # streams every command, heavy data/load
HGETALL very-big-hash         # returns entire hash
SMEMBERS very-big-set         # returns entire set
DEL a-huge-collection         # can cause heavy synchronous reclaim
FLUSHDB / FLUSHALL            # wipes broadly, never a diagnostic tool
~~~

These commands have valid niche uses, yet **never serve as first-step incident diagnostics in production Redis**.

## 22. Testing and Experiment Matrix

| Case | Setup | What Must Be Proven |
| --- | --- | --- |
| Read-heavy hot key | One key gets most GETs | Per-shard QPS/bytes/p99 climb; key family identified |
| Low-read big key | Huge String with low QPS | Caught by MEMORY USAGE/STRLEN, not labeled hot |
| Multi-field Hash | Many HSET fields in one key | Checked via HLEN/cardinality and bytes; no unbounded HGETALL |
| Wrong slot hash tag | Many keys sharing `{all}` | Hot slot caught despite balanced slot counts |
| QPS skew vs. memory skew | Hot primary with few bytes | Not misdiagnosed as fragmentation |
| Post-delete fragmentation | UNLINK many big values in test | `used_memory` falls, RSS may lag |
| Huge ratio, tiny bytes | Used=20MiB, RSS=50MiB | Does not page solely on bare ratio |
| Redis replica reads | Replica lags origin/version | Never serves stale auth/requiredMinVersion |
| Redis Cluster reshard | Move slot between two primaries | Client handles MOVED/ASK; bytes/ops and p99 measured |
| Hot-key slot migration | Move slot holding hot key | Relocates bottleneck, never splits key |
| Caffeine L1 hot key | Raise L1 hit for public key | Redis GET/s drops; heap/GC measured |
| Caffeine invalidation | Writer commits, L1 across JVMs | Stale entries never outlive SLO |
| Big JSON compression | Raw vs. compressed values | Compare size/CPU/p99, not ratio alone |
| Split big collection | All-in-one → paged keys | Smaller values; category/count invalidation stays accurate |
| Mass TTL expiry | Hot keys expire together | Single-flight/bulkheads shield DB |
| Redis outage | L2 stops responding | Origin concurrency caps and timeouts hold |
| SCAN duplicates/empty batches | Cursor test returns duplicates, empty | Tool keeps advancing cursor cleanly without crashing |
| Cluster SCAN | Keys across multiple primaries | Sampling covers authorized nodes cleanly |
| LFU diagnostics unavailable | Non-LFU policy | Never relies on `OBJECT FREQ`/`--hotkeys` |
| MONITOR disabled | Production-like traffic | Tooling still finds hot keys via safe sampling |
| SourceVersion race | Loader v41 arrives after v42 commit | Version/generation fencing blocks stale fill |
| Negative cache vs. timeout | Origin returns 0 rows or times out | Never caches timeouts as NOT_FOUND |
| Executor/GC stress | L1 reloads many big DTOs | JVM heap, GC, p99 stay in budget |
| Schema rollback | New namespace v4 hits errors | Readers have consistent rollback path |

### 22.1. Barrier Test Catching Stale Fills

~~~text
T0: Origin primary course K = v41.
T1: Loader A reads v41 from replica, pauses before cache SET.
T2: Writer commits v42 to primary, invalidates Redis/L1 or bumps generation.
T3: Loader B reads sufficiently fresh v42 and publishes v42.
T4: Resume A slowly.
ASSERT:
    - Never return/publish v41 for requests needing minVersion=42.
    - TTL/hardExpiresAt never reset by late stale values.
    - JVM L1s never serve revoked permissions past consistency policy.
    - Redis/DB QPS and API p99 stay within budgets.
~~~

This tests **correctness across layout and routing changes**, not just hit ratios. Use integration environments or simulated barriers rather than inducing outages in production.

## 23. Case Study Exercise: A Redis Cluster with Three Simultaneous Problems

An online learning platform runs:

- Four-primary Redis Cluster; each primary owns **4,096 hash slots**.
- 8 Spring Boot JVMs with per-JVM Caffeine L1 and shared Redis L2.
- 8 million cached keys across the cluster; origin is PostgreSQL primary + read replica.
- Total traffic 80,000 Redis ops/s split by primary: **A=45,000**, B=14,000, C=11,000, D=10,000.
- Before adding L1 for this key, API receives **25,000 GET/s** for `course-public:v3:tenant=17:locale=vi:id=735`, all hitting primary A; average value **1 KiB**.
- C holds a giant Set `category-index:{all-users}:all-courses`; other keys also use hash tag `{all-users}`.
- B recently deleted massive keys; `used_memory` dropped from 4 GiB to 2 GiB while RSS fell only from 5 GiB to 3.6 GiB.
- An earlier refresh made thousands of keys expire together; DB QPS spiked afterward.
- Read replicas sometimes lag commit watermarks by ~2 seconds; some APIs require read-your-writes.

The team proposes "fixing everything" by:

1. Randomly resharding slots so all primaries keep equal slot counts.
2. Leaving `MONITOR` running on all nodes to tally keys.
3. Pulling every suspect collection via `HGETALL`/`SMEMBERS` into an admin tool.
4. Running `MEMORY PURGE` repeatedly on B until RSS equals `used_memory`.
5. Immediately deleting hot and big keys to lighten Redis.
6. Routing all requests to read replicas, including freshness-critical access checks.

**Questions:**

1. Compute `QPS_skew` across 45k/14k/11k/10k ops/s.
2. With 25,000 GET/s × 1 KiB, estimate hot-key payload traffic/s and state limitations of the calculation.
3. Why didn't 4,096 slots per primary balance CPU/bytes?
4. Distinguish the problems on A, C, and B. Can all three be called "fragmentation"?
5. Which commands check cardinality/bytes of a giant Set without returning all members?
6. Why is tag `{all-users}` dangerous, and what invalidation concerns arise when changing key layouts?
7. Why doesn't migrating a hot key's slot spread its QPS?
8. If L1 achieves 96% hits for that key, roughly how many Redis GET/s remain?
9. Why isn't B's RSS/`used_memory` ratio sufficient reason to run `MEMORY PURGE` endlessly?
10. If deleting a hot key when origin loading takes 80 ms, roughly how many requests arrive during the miss window?
11. Propose an investigation workflow with scope, sampling, rate limits, SLOs, and kill switches.
12. Propose at least eight metrics and six test cases before rolling out fixes.

### 23.1. Solution Hints

**1.** Mean QPS = `(45,000+14,000+11,000+10,000)/4 = 20,000`. Skew = `45,000/20,000 = 2.25`.

**2.** `25,000 KiB/s ≈ 24.4 MiB/s` payload, excluding protocol, TLS, value size variance, hot-key writes, output responses, or extra round-trips.

**3.** Slot counts only balance logical ownership; one hot key or large keys can concentrate in one slot/primary. Measure QPS/bytes independently.

**4.** A has hot key/traffic skew; C has a big key and a hash tag causing a hot slot; B has `RSS/used_memory = 3.6/2 = 1.8`, requiring inspection of allocator fragmentation, RSS overhead, peaks, and lazy-free. Do not call all three memory fragmentation.

**5.** Use `TYPE`, `SCARD`, and `MEMORY USAGE` on the key; use bounded `SSCAN` if inspecting a subset of members. Never run `SMEMBERS` on a huge Set just to "measure."

**6.** All keys sharing a hash tag land in one slot; changing tags improves distribution yet demands key versioning, migration/TTLs, and tenant/permission/query/page dependency invalidation.

**7.** Moving a slot changes its owner, yet the key keeps one logical owner; the bottleneck merely shifts nodes.

**8.** Since the scenario specifies 25,000 GET/s at the application tier **before adding L1**, 96% L1 hits leaves Redis GET ≈ `25,000 × (1-0.96) = 1,000/s`. If 25,000/s had been measured **at Redis after L1**, you would not apply that reduction again; always clarify metric tiers.

**9.** Ratio 1.8 does not show whether the gap is allocator fragmentation or external RSS overhead, nor how much RAM can actually be freed; `MEMORY PURGE` depends on the allocator, carries overhead, and fails to fix root causes.

**10.** `25,000 × 0.08 ≈ 2,000 requests` in the miss window under assumed arrival rate. Never assume 2,000 DB queries if coalescing and Redis/L1 hits intervene.

**11.** Start with per-primary dashboards; sample app/proxy top-K, run bounded per-node `SCAN` for big keys, verify source versions, canary one cache namespace, watch CPU/RSS/p99/DB QPS; enforce approvals and kill switches instead of full-time `MONITOR`.

**12.** Metrics: per-primary ops/s, bytes in/out, CPU, command p99, `used_memory`, RSS, allocator frag ratios, lazyfree pending, evictions, L1/L2 hits, origin QPS, invalidation lag, stale-fill rejects. Tests: hot reads, big Sets, LFU unavailable, duplicate SCANs, Caffeine L1, cluster reshards, Redis outages, replica lag, version races, and allocator cleanup.

## 24. Checklist Before Remediating Redis Imbalance

~~~text
Is it a hot key, big key, shard skew, or allocator fragmentation?
Did you measure QPS/bytes/CPU/memory/p95/p99 per Redis primary?
Are slot counts and key counts being confused with actual bytes/QPS?
Were hot keys confirmed via app/proxy sampling rather than guesses?
Did you separate hot reads, hot writes, hot misses, and hot slots?
Are per-key metrics sampled safely without high cardinality or data leaks?
Do OBJECT FREQ/--hotkeys require LFU policies the cluster lacks?
Is SLOWLOG understood as server execution time, missing fast hot GETs?
Did you avoid prolonged production MONITOR and KEYS *?
Did you inspect type, STRLEN/HLEN/SCARD/ZCARD/XLEN for big keys?
Does MEMORY USAGE use modest sampling instead of sweeping SAMPLES 0 everywhere?
Did you avoid full HGETALL/SMEMBERS/LRANGE dumps just to measure?
Does Cluster SCAN cover every primary and separate cursors?
Are hash tags unintentionally creating hot slots?
Is slot-count skew actually the cause, or is one hot key responsible?
Was RSS/used_memory decomposed via allocator_frag/rss_overhead?
Were used_memory and RSS evaluated by absolute bytes and trends?
Were lazyfree pending and peak/persistence/fork impacts checked?
Were active defrag/MEMORY PURGE benchmarked and approved?
Is container memory headroom sufficient when RSS drops slowly?
Does Caffeine L1 absorb hot reads while honoring freshness SLOs?
Does splitting big keys into pages/chunks preserve dependency invalidation?
Was compression evaluated for CPU/GC/p99 alongside ratio?
Did resharding budget slot bytes/QPS, bandwidth, and client MOVED/ASK?
Did you avoid expecting slot migration to split a single hot key?
Do Redis replica reads honor sourceVersion/read-your-writes?
Are TTL/generations preserved when changing key layouts or prewarming?
Will deleting hot/big keys spark origin miss storms; are single-flight/bulkheads ready?
Did you test stale fills post-DB commit and Caffeine L1 invalidations?
Are dry-runs, canaries, rate budgets, stop conditions, rollbacks, and audits ready?
Did you measure impacts on DB QPS, cache hits, JVM GC, and API p99?
~~~

**Key takeaway:** **Hot keys** are access-intensity problems, **big keys** are size/operation-cost problems, **shard skew** is data/load-placement imbalance, and **memory fragmentation** is an allocator/RSS issue. They can coexist yet **never share the same cure**. Start from per-primary metrics, confirm key families via controlled sampling, avoid production full-keyspace sweeps/dumps, and apply root-cause fixes: Caffeine L1, key/layout/TTL tuning, hot-slot remediation, bounded migrations, or allocator management. Every change must preserve **scoped cache keys, clean invalidation, fresh `sourceVersion`, bounded DB load, and p95/p99 SLOs**.
