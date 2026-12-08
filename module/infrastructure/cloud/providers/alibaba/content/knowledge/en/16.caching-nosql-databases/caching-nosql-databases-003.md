# TTL, Eviction Policies, and Cache Capacity Control

## 1. The Problem: Fast Cache, Finite Memory

A Spring Boot e-commerce application runs on Alibaba Cloud ACK. Canonical data such as products, orders, and inventory is stored in **ApsaraDB RDS**; the app uses **Tair (Redis OSS-compatible)** to cache catalogs and session info, cutting latency and database query load. During a promotional campaign, the deployment team hits three phenomena:

1. Certain product keys **vanish before their configured TTL** expires.
2. The instance reports **Out Of Memory (OOM)** or write errors even though the cluster-wide dashboard still shows average memory headroom.
3. Thousands of cache keys expire at the same instant, causing requests to RDS to spike and driving up application CPU and latency.

These three phenomena have distinct causes: **expiration (time-based expiry), eviction (removal under memory pressure)**, and **cache avalanche (massive simultaneous key misses)**. Fixing them properly requires understanding how the cache allocates memory, which policies are supported by the running Tair tier, and how the application behaves on cache misses.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners explore building, integrating, and operating applications on Alibaba Cloud from RAM/VPC, ECS/ACK, OSS, and RDS to containers, serverless, and events, targeting security, scalability, monitoring, and cost control. This lesson belongs to the **Caching and NoSQL Databases** chapter, focusing on **TTL, eviction policies, and cache capacity control** for Tair (Redis OSS-compatible) and Java/Spring Boot workloads.

After this lesson, learners can:

- Distinguish **key TTL**, **passive/active expiration**, **eviction by `maxmemory-policy`**, and explicit deletion `DEL/UNLINK`.
- Use `EXPIRE`, `PEXPIRE`, `EXPIREAT`, `TTL`, `PTTL`, `PERSIST`, `SET EX`, and `KEEPTTL` with exact semantics.
- Choose between **`allkeys-lru`, `allkeys-lfu`, `volatile-lru`, `volatile-lfu`, `volatile-ttl`, random**, and **`noeviction`** by data class.
- Differentiate policies across Tair DRAM, persistent-memory, and ESSD/SSD-based series; understand why `maxmemory` in managed services differs from self-hosted Redis.
- Build a **memory budget**, calculate metadata overhead, set headroom, and control **big keys/hot keys/data skew** per shard.
- Design **cache-aside**, TTL jitter, negative caching, stampede protection, and post-write invalidation in Spring Boot.
- Read `used_memory`, `mem_fragmentation_ratio`, `evicted_keys`, `expired_keys`, `keyspace_hits/misses` metrics and OOM alerts.
- Execute labs, safely test memory pressure, handle failures, and evaluate cost trade-offs.

> **Scope:** Alibaba Cloud now names its Redis OSS-compatible offering **Tair (Redis OSS-compatible)**. Console/doc pages may still mention ApsaraDB for Redis / Redis Open-Source Edition. Command support, `maxmemory-policy`, TTL, and quotas depend on **edition, storage medium (DRAM/persistent memory/disk), architecture, engine minor version, and region**. Examples use test resources only; never run delete or config-change commands in production.

## 2. Where Does the Cache Sit in the System?

```mermaid
flowchart TB
    C["Web/mobile client"]
    APP["Spring Boot on ECS / ACK"]
    CACHE["Tair (Redis OSS-compatible)<br/>Hot values + TTL + eviction"]
    DB["ApsaraDB RDS<br/>Authoritative data source"]
    OBS["CloudMonitor / CloudDBA / App metrics"]
    C --> APP
    APP -->|"GET cached value"| CACHE
    CACHE -. "Cache miss" .-> APP
    APP -->|"SELECT from source"| DB
    DB -->|"Return data + version"| APP
    APP -->|"SET value EX TTL"| CACHE
    CACHE -. "Metrics / alerts" .-> OBS
    APP -. "Latency / hit ratio" .-> OBS
```

A **cache** holds copies rebuildable from an authoritative source (source of truth). When the cache is lost, the system may run **slower** yet still retain a path to recover/read the DB within load limits. Conversely, Redis/Tair can also serve as a **data store** for counters, locks, session state, or queues; in that role, automatic eviction equals **business data loss**, not just a cache miss.

| Role of Tair/Redis | Allowed to Evict Data for Space? | Appropriate Design |
|---|---|---|
| Catalog cache, recomputable search results | Yes, within allowed SLO | TTL + `allkeys-lru`/`allkeys-lfu` + cache-aside |
| Session cache with TTL and re-login flow | Conditionally | Proper TTL, monitor evictions, clear session semantics |
| Rate-limit counters | Must not drop mid-window | Set TTL, consider `noeviction`/separate pool; define fail policy |
| Distributed locks | **Must not** be evicted before lease expires | Separate store/instance, correct lock configuration and protocol |
| Unprocessed queue/jobs | **No** | Suitable queue service or Tair designed as durable store, `noeviction` |
| Rebuildable leaderboards | Conditionally | Rebuildable design, TTL, bounded ZSET size |
| Orders and financial ledgers | Never treat cache as source of truth | Transactional RDS/DB with backups; cache is read-copy only |

**Key design takeaway:** If one instance holds both **evictable keys** and **non-evictable keys**, choosing `allkeys-lru` risks dropping critical keys, while choosing `noeviction` fails all cache writes when full. Separate **instances/workloads or independently budgeted namespaces** whenever eviction requirements diverge; simple prefixes or logical DB indexes do not enforce hard RAM isolation on the same instance.

## 3. What Is TTL and How Does Redis Understand "Expiration"?

**TTL (Time To Live)** is the remaining duration before a **key** is no longer considered valid. This is **time-based expiration**, distinct from removing keys **prematurely** upon hitting a memory ceiling.

```mermaid
stateDiagram-v2
    [*] --> ExistingNoTTL: SET key value
    [*] --> ExistingWithTTL: SET key value EX n
    ExistingNoTTL --> ExistingWithTTL: EXPIRE key n
    ExistingWithTTL --> ExistingNoTTL: PERSIST key
    ExistingWithTTL --> Expired: Deadline passed
    ExistingWithTTL --> Evicted: Memory pressure + policy selects key
    ExistingNoTTL --> Evicted: allkeys-* under memory pressure
    Expired --> [*]: Passive/active cleanup
    Evicted --> [*]: Removed to free RAM
```

### 3.1. Basic Commands

```redis
# Create a key with a 120-second TTL.
SET demo:catalog:sku-42 '{"id":42,"price":100}' EX 120

# Check TTL in seconds and milliseconds.
TTL demo:catalog:sku-42
PTTL demo:catalog:sku-42

# Extend to 300 seconds from command execution time.
EXPIRE demo:catalog:sku-42 300

# Set lifetime to 1500 milliseconds.
PEXPIRE demo:catalog:sku-42 1500

# Remove expiration so key persists until deleted/evicted.
PERSIST demo:catalog:sku-42

# Read key.
GET demo:catalog:sku-42
```

**Note:** `redis` blocks show illustrative Redis CLI commands, not directly runnable shell scripts. Example keys use `demo:` prefixes to avoid colliding with other data.

### 3.2. TTL Return Values

| Result of `TTL key` / `PTTL key` | Meaning | How to Interpret in Code |
|---|---|---|
| Non-negative integer | Remaining lifetime in seconds/milliseconds | Key has an expiration |
| `-1` | Key exists **without a TTL** | Potential memory leak if key was meant to expire |
| `-2` | Key does not exist (including already expired) | Cache miss or key was deleted/evicted |

Because `TTL` uses one-second resolution, `0` can appear when under one second remains; for sub-second precision use `PTTL`. Never conclude eviction caused a missing key solely from `TTL == -2`: **expiration, `DEL`, eviction, failover, flush, or a wrong key prefix** all yield the same non-existent state.

### 3.3. Relative vs. Absolute Deadlines

| Command | How Deadline Is Determined | Example |
|---|---|---|
| `EXPIRE key 60` | 60 seconds from execution time | Cached search results |
| `PEXPIRE key 1500` | 1,500 ms from execution time | Short-lived request cache |
| `EXPIREAT key epochSeconds` | Unix timestamp in seconds | Token expiring at 00:00 UTC |
| `PEXPIREAT key epochMilliseconds` | Unix timestamp in milliseconds | Window needing tighter deadline precision |
| `SET key value EX 60` | Writes value and TTL **atomically** in one command | Simple cache-aside |
| `SET key value PX 1500` | Writes value and TTL in ms | Rate-limit sliding window per logic |

When using `EXPIREAT`, distinguish displayed local timezones from **Unix timestamps**. Clock skew on clients can generate past deadlines that expire keys immediately; relative expirations depend far less on client clocks.

## 4. Pitfalls When Overwriting Values and Updating TTLs

### 4.1. Plain `SET` Can Wipe Out Existing TTLs

```redis
SET demo:session:abc "v1" EX 600
TTL demo:session:abc

# Overwrite with default SET: old TTL is stripped.
SET demo:session:abc "v2"
TTL demo:session:abc
# Expected -1: key lives indefinitely unless evicted.
```

This is a classic **key leak** bug when code updates a session or cached value and forgets to re-apply the TTL. If the engine/version supports it, `SET ... KEEPTTL` preserves the existing expiration:

```redis
SET demo:session:abc "v3" EX 600
SET demo:session:abc "v4" KEEPTTL
TTL demo:session:abc
```

**`KEEPTTL` does not auto-renew the TTL.** It keeps the old deadline. For **sliding session expiration** (extending on each interaction), design conditional `EXPIRE` or an equivalent atomic operation. Do not refresh-on-every-read indiscriminately, or hot keys may live forever and prevent capacity reclamation.

### 4.2. Two Commands (`SET` Then `EXPIRE`) Create a Failure Window

```redis
# Suboptimal when a TTL is strictly required:
SET demo:product:42 "..."
EXPIRE demo:product:42 300
```

If the process or network fails after `SET` and before `EXPIRE`, the key remains without a TTL. Use **`SET key value EX seconds`** or a version-supported atomic operation. For structured types (`HSET`/`SADD`/`ZADD`), TTL normally applies to the **entire container key**, not individual fields/members in standard Redis versions; any field-level expiration capabilities must be verified per engine/version.

### 4.3. Conditional TTL Options

In supported Redis versions, `EXPIRE` accepts flags:

| Flag | Condition to Apply Expiration | Example Use |
|---|---|---|
| `NX` | Set only if the key has no expiration | Avoid overwriting a fresh session's TTL |
| `XX` | Set only if the key already has an expiration | Extend TTL-managed keys |
| `GT` | Set only if new deadline is greater than current deadline | Avoid accidentally shortening lifetimes |
| `LT` | Set only if new deadline is less than current deadline | Tighten expiration for tokens/policies |

`GT/LT/NX/XX` across `EXPIRE` and `SET` have specific semantics. Do not copy Redis 7.x self-hosted commands onto older Tair engines without verifying **Supported commands**. If a key holds a third-party session token with an external expiry, never let "Redis TTL extension" outlive the upstream token's validity.

## 5. How Is Expiration Executed?

**Reaching a TTL deadline** does not mean Redis/Tair physically reclaims every byte **at that exact millisecond**. The service uses:

- **Passive/lazy expiration:** when a client reads or touches an already expired key, the server detects and deletes it.
- **Active expiration:** a periodic background task samples TTL-bearing keys, deletes expired ones, and frees memory on schedule.
- **Forcible eviction:** handles memory pressure per `maxmemory-policy`; this is **not** expired-key cleanup even though both reduce key counts.

```mermaid
flowchart TB
    DEADLINE["Key passes TTL timestamp"]
    HIT{"Client accesses key?"}
    LAZY["Passive expiration<br/>deleted on access"]
    ACTIVE["Periodic active scan<br/>deletes sampled expired keys"]
    MEMORY["Memory freed gradually"]
    DEADLINE --> HIT
    HIT -- "Yes" --> LAZY --> MEMORY
    HIT -- "No" --> ACTIVE --> MEMORY
```

Alibaba Cloud documents this active/passive mechanism alongside the fact that **expired keys can continue occupying RAM temporarily** until background cleanup runs. Massive simultaneous expirations can raise CPU, spike latency, and trigger cache-miss storms onto RDS.

### 5.1. `expired_keys` Differs from `evicted_keys`

| Redis `INFO stats` Metric | Meaning | Increases When |
|---|---|---|
| `expired_keys` | Keys removed due to TTL expiry (cumulative counter) | TTL elapses and cleanup runs |
| `evicted_keys` | Keys removed due to memory eviction (cumulative counter) | Memory hits limit and policy reclaims space |
| `keyspace_hits` | Lookups finding a key | Cache hits occur |
| `keyspace_misses` | Lookups not finding a key | TTL expiry, eviction, or uncached key |

To observe rates, compute **deltas over a time interval**; a cumulative count of 1,000,000 over 30 days **proves nothing** about a current eviction storm. Counters reset upon restart/failover, and proxy/cluster aggregates differ from per-node stats.

### 5.2. Should You Force Immediate Cleanup of Expired Keys?

For managed Tair, Alibaba Cloud provides **Purge Data** or **CloudOps Orchestration Service (OOS) + FlushExpireKeys API** to scan and reclaim expired keys. However:

- Broad scanning consumes CPU and can impact live workloads.
- It removes **expired** keys only—it does not fix missing TTLs or oversized keys.
- It requires RAM permissions, change windows, alerts, and load estimation.
- Never run `FLUSHALL` or `FLUSHDB` to "clean expired keys"; they wipe unexpired data too.

Docs also allow tuning `hz` to adjust background task frequency on supported versions. **Raising `hz` increases CPU**; test and monitor carefully rather than assuming `hz=100` is universally "optimal."

## 6. What Is Eviction and Why Are Keys with TTLs Deleted Early?

When data usage approaches or exceeds `maxmemory`, Redis/Tair must take one of two actions:

1. **Evict** selected keys per `maxmemory-policy` to make space for memory-allocating commands.
2. **Reject** memory-growing write commands with an OOM error if the policy is `noeviction` or no eligible keys can be evicted.

Eviction **does not wait for TTL to hit 0**. For example, `catalog:sku-42` might have 50 minutes of TTL left, yet `volatile-lru` can evict it immediately if it is selected as an LRU candidate when hitting the limit.

```mermaid
flowchart TD
    WRITE["SET/HSET... needs more RAM"]
    LIMIT{"Projected to exceed maxmemory?"}
    POLICY{"maxmemory-policy?"}
    CAND{"Eligible keys to evict?"}
    EVICT["Evict selected keys, retry allocation"]
    OOM["Write error / OOM"]
    OK["Complete operation"]
    WRITE --> LIMIT
    LIMIT -- "No" --> OK
    LIMIT -- "Yes" --> POLICY
    POLICY -- "noeviction" --> OOM
    POLICY -- "allkeys/volatile" --> CAND
    CAND -- "Yes" --> EVICT --> OK
    CAND -- "No" --> OOM
```

This diagram simplifies the logic and does not replace engine-specific memory internals. Some commands allocate no extra RAM or have special semantics; the core message is that **eviction and OOM are driven by memory limits**, not proof that a key's TTL expired.

## 7. Redis/Tair Eviction Policies

| Policy | Key Set Considered | Selection Criterion | Best When |
|---|---|---|---|
| `noeviction` | None removed automatically | Writes needing RAM are rejected | Redis acts as a data store/lock/queue where keys cannot be lost |
| `allkeys-lru` | **All** keys | Approximate Least Recently Used | Pure rebuildable cache with temporal locality |
| `allkeys-lfu` | **All** keys | Approximate Least Frequently Used | Cache with a stable frequency-based hot set |
| `allkeys-random` | **All** keys | Random | Keys of uniform value, verified by workload testing |
| `volatile-lru` | **Only keys with TTL** | Approximate LRU | Mixed keys where only TTL-bearing entries may be dropped |
| `volatile-lfu` | **Only keys with TTL** | Approximate LFU | TTL-bearing keys with frequency-skewed access |
| `volatile-random` | **Only keys with TTL** | Random | Roughly uniform TTL-bearing keys |
| `volatile-ttl` | **Only keys with TTL** | Approximate shortest remaining TTL | Prefer evicting keys closest to expiring first |

**Selection boundaries:**

- `allkeys-*` can remove **keys without TTLs**. Use it only when **every key is safe to lose**.
- `volatile-*` **never** selects keys without TTLs. If most RAM is held by **no-TTL keys**, the instance can still **OOM** despite having an eviction policy.
- `volatile-ttl` **does not wait** for keys to expire; it just prioritizes keys **closest** to expiring.
- LRU, LFU, and TTL-based eviction use **approximated sampling algorithms**, not an exact global scan across the entire keyspace.
- Random does not mean balanced cache retention; skewed traffic can tank hit rates.

### 7.1. Defaults Across Alibaba Cloud Tair Types

Per Alibaba Cloud documentation updated **28/03/2026**:

| Instance Type | Default Eviction Policy |
|---|---|
| Tair **DRAM-based/memory-optimized** | `volatile-lru` |
| Redis **Open-Source Edition** | `volatile-lru` |
| Tair **persistent memory-optimized** | `noeviction` |
| Tair **ESSD/SSD-based (disk-based)** | **Does not support data eviction** |

These are **product defaults**, not guarantees every live instance remains at default: operators may have altered the setting. Check **Parameter Settings** or effective parameters on the **actual instance**. Never assume `allkeys-lru` is Alibaba Cloud Tair's default just because generic Redis guides recommend it for caches.

### 7.2. Choosing `volatile-lru` or `allkeys-lru`?

**`volatile-lru`** helps when some keys **must not be evicted** and evictable entries are distinguished by TTL. However, it easily hits a trap where 80% of RAM sits in no-TTL keys, forcing the remaining 20% TTL cache into constant eviction thrashing and eventual OOM. It does not isolate critical data stores from shared memory pressure.

**`allkeys-lru`** fits a **dedicated instance holding only rebuildable cache**, including keys accidentally written without a TTL. It keeps good hit rates for recency-skewed workloads; however, if even one key means "must never be lost," this policy is unsafe.

### 7.3. LRU vs. LFU: Recency Differs from Frequency

Suppose:

```text
Key A: GET 10,000 times over a week, but not in the past hour.
Key B: GET 2 times in the past 5 minutes.

LRU: tends to keep B over A due to recent access.
LFU: tends to keep A over B if its frequency counter still reflects long-term value.
```

In Redis, LFU uses **probabilistic counter increments and time decay**, not permanent raw GET totals. The better policy depends on **real traffic patterns**, not algorithm names alone.

## 8. Guidelines for Choosing TTL and Eviction by Cache Class

| Data | Starting Reference TTL | Candidate Policy/Instance | Correctness Notes |
|---|---|---|---|
| Low-churn product catalog | 5–30 min + jitter | Dedicated cache + `allkeys-lru/lfu` | Invalidate on price/stock changes if needed |
| Trending product lists | 30–120 s + jitter | Hot-read cache, LFU if hotset stable | Protect against stampedes on hot-key expiry |
| Search results | 30–300 s | Rebuildable cache | Include query/filter/page in key; guard cardinality explosion |
| Negative cache "product not found" | 5–30 s | Separate negative-data prefix/TTL | Avoid serving stale 404s long after product creation |
| Feature flags | Short TTL or event invalidation | Read-heavy cache | Propagate critical permission/config flips quickly |
| User sessions | Matches real session/token expiry | Isolate sensitive workloads | Never auto-extend past auth privileges/expiry |
| Rate-limit windows | Equals window + logic margin | Separate store with safe policy | Premature eviction enables limit bypass |
| Distributed locks | Short lease, with fencing if needed | **Do not** allow arbitrary eviction | TTL is a lease only, not absolute lock exclusivity |
| Unacked job queues | Per queue semantics, not TTL alone | Do not use cache eviction as cleanup | Losing a key = losing work |
| Order balances | Cache as copy only; strict reads to DB | Primary/consistency-aware | Never replace transactions/authorization with TTL |

**TTLs in this table are hypothetical starting points for discussion, not fixed Alibaba Cloud recommendations.** Optimal TTLs depend on **mutation frequency, freshness value, data source, recompute cost, and peak traffic**. A catalog with flash-sale price changes may need event invalidation + short TTLs, whereas static image metadata can stay longer.

## 9. `maxmemory` in Managed Tair Differs from Self-Hosted Redis

In self-hosted Redis, operators typically configure `maxmemory` based on VM RAM. On **Tair (Redis OSS-compatible)**, Alibaba Cloud binds this limit to the **purchased instance specification**; Parameter Support docs note `maxmemory` reflects instance capacity and **cannot be modified directly** as an arbitrary parameter. For example, a 2 GiB instance has a product-defined `maxmemory` budget (check exact units for your instance), not 2 GiB dedicated exclusively to raw client values.

### 9.1. Distinguish Three Limit Layers

```mermaid
flowchart TB
    VM["Purchased Tair instance specification"]
    MAX["maxmemory of each data node / shard"]
    USED["used_memory and overhead"]
    POLICY["maxmemory-policy"]
    SYS["RSS / allocator / OS / replication / client buffers"]
    VM --> MAX
    USED --> MAX
    MAX --> POLICY
    USED -. "Not the entire footprint" .-> SYS
```

| Concept | What It Measures | Common Misconception |
|---|---|---|
| Instance memory specification | Purchased service tier capacity | Not always 100% usable for value payloads |
| `maxmemory` | Threshold where Redis/Tair enforces memory policy | Managed tiers tie this to spec; not freely tunable |
| `used_memory` | Bytes used by Redis allocator (dataset + overhead) | Exceeds sum of app JSON string sizes |
| `used_memory_dataset` | Estimated dataset bytes excluding much overhead | Insufficient alone to forecast total RAM |
| `used_memory_rss` | OS resident memory | Can sit above or below `used_memory` due to allocator/OS |
| `mem_fragmentation_ratio` | Indicator of RSS/allocator ratio per version | High ratio does not guarantee all excess is reclaimable fragmentation |
| Client/output buffers | Data queued for send/receive | Can spike rapidly with slow clients or large replies |
| Replication/AOF overhead | Backlog, persistence, background tasks | Increases memory pressure even when key count is flat |

**Never extrapolate total `used_memory` simply by summing `MEMORY USAGE key` on a few sample keys**: Redis also allocates key/value metadata, expiration dictionaries, allocator alignment, replica backlogs, client buffers, and internal structures.

### 9.2. Managed Settings Must Change via Tair Console/API

Alibaba Cloud explicitly states it **does not support modifying instance parameters directly via Redis `CONFIG SET`**. In some cases, the command returns `OK` for client compatibility while **having no effect on the managed configuration**. Instead:

1. Open **Tair Console → Instances**, select the region and instance.
2. Open **Parameter Settings**.
3. Check the current `maxmemory-policy` and supported values for your **engine version and instance type**.
4. Change to a supported policy; check restart/impact notes and maintenance windows.
5. Verify the running value, modification history, and `evicted_keys`/OOM metrics after applying.

Some parameter changes **trigger restarts** or transient disconnections per docs; never apply them at peak without a rollback plan. To raise `maxmemory`, you must **upgrade the instance specification / scale the cluster** rather than running `CONFIG SET maxmemory ...`.

```text
Do not use as managed Tair admin commands:
  CONFIG SET maxmemory 2684354560
  CONFIG SET maxmemory-policy allkeys-lru

Use instead:
  Tair Console → Parameter Settings → maxmemory-policy
  Tair Console → Change Instance Configuration (when more RAM is needed)
```

In a private self-hosted Redis lab you may experiment with `CONFIG SET` to observe eviction, but **do not rely on that mechanism for Tair production**. Switching policies abruptly alters which keys get dropped; review data classes before moving from `volatile-lru` to `allkeys-lru`.

## 10. Sizing Real Capacity: Data, Key Overhead, and Peaks

### 10.1. Initial Estimation Formula

```text
Average memory per cached entry
  ≈ serialized value bytes
   + key string bytes
   + object/data structure overhead
   + expiration metadata (if present)
   + allocator alignment / fragmentation allowance

Estimated dataset memory
  ≈ number of live entries × average memory per entry
   + large data structures

Planned working memory
  ≈ dataset memory under peak
   + network/client buffers
   + replication/persistence/background overhead
   + operational safety headroom
```

This is a **conceptual model**, not a billing formula or exact calculation of how Tair computes `maxmemory` across every architecture. Instead of using `count × JSON bytes`, load **sample data with real key lengths/types/TTLs** into a test instance and measure `used_memory`/`MEMORY USAGE` before and after.

### 10.2. One Million Product Entries Example

Assuming lab measurements:

```text
Entry count:                     1,000,000
Average actual memory/entry:     1.4 KiB
Dataset working size:
  1,000,000 × 1.4 KiB / 1,048,576
  ≈ 1.335 GiB

Peak multiplier (campaign):      1.5×
Peak dataset ≈ 2.00 GiB

Overhead/buffer/operating margin (assumed): 0.35 GiB
Peak working demand ≈ 2.35 GiB

If targeting max 75% of maxmemory:
  Required maxmemory ≈ 2.35 / 0.75 = 3.13 GiB
  -> Choose spec/shards with actual capacity >= this level,
     while also meeting QPS, bandwidth, and zone redundancy.
```

These numbers are **illustrative**, not a fixed recommendation to buy a 4 GiB plan. Tair reserves engine/system overhead depending on type; in clusters, `maxmemory` applies **per shard**, not only to the aggregate. If 90% of keys hash onto one shard, 4 GiB total capacity can still OOM on the full shard.

### 10.3. How Value/Serialization Choices Affect Memory

| Design | Memory/CPU Consequence |
|---|---|
| Long keys holding JSON with unused fields | Wastes key bytes, value bytes, network, and serialization |
| One million keys with 8-byte values | Metadata/key overhead dominates memory footprint |
| Hash holding many small fields | Can save memory vs. one key per field, depending on encoding/thresholds |
| One giant Hash | Big key, slow scans/deletes, skew, latency, and backup impact |
| Compressed JSON | Saves RAM/bandwidth at the cost of CPU and no per-field querying |
| TTL on every entry | Expiration dictionary overhead, yet prevents unbounded stale retention |
| Unbounded growing versioned key namespaces | Prevents deploy-time staleness, but leaves uncollected keys until expiry |
| Unbounded per-user/per-query keys | Cardinality explosion, cache penetration, and runaway cost |

**Do not optimize by packing everything into one giant Hash.** Saving metadata bytes at the expense of a big key can stall Redis/cluster slots. Measure both memory and p99 latency, CPU, backups, and expiry costs.

## 11. Cluster Architecture: Eviction Happens Per Shard, Not on the Average

Tair/Redis clusters partition keys across hash slots/data shards. Each shard has **independent memory/quotas and state**; a single shard can fill up before the overall instance runs out of RAM.

```mermaid
flowchart TB
    APP["Spring Boot cluster-aware client"]
    PROXY["Tair cluster proxy / slot routing"]
    S1["Shard A: 96% memory<br/>evictions/OOM"]
    S2["Shard B: 40% memory"]
    S3["Shard C: 35% memory"]
    AVG["Instance average ≈ 57%"]
    APP --> PROXY
    PROXY --> S1
    PROXY --> S2
    PROXY --> S3
    S1 -. "Per-shard usage" .-> AVG
    S2 -.-> AVG
    S3 -.-> AVG
```

The percentages are hypothetical; mean = (96+40+35)/3 = **57%**. Yet **Shard A already risks eviction/OOM**, and CloudMonitor may trigger **`ShardingMemoryUsage`** alarms for node A even while the instance-average dashboard looks healthy.

### 11.1. Why Does Data Skew Occur?

- A **big key** concentrates many MB/GB inside one Redis key that cannot split across hash slots.
- **Hash tags** like `{tenant-a}` across many keys force them into the same slot, pulling excessive data onto one shard.
- Traffic generates disproportionate keys for one hot tenant/partition.
- Keys are poorly distributed by design, or scaling/resharding is incomplete.
- One shard has different memory overhead/connection buffers than peer shards.

### 11.2. Misused Hash Tags Break Prefix Distribution

```text
Example:
  cart:{tenant-a}:user-1
  cart:{tenant-a}:user-2
  cart:{tenant-a}:user-3

All three keys share the hash tag {tenant-a} and map to the same slot.

Whereas:
  cart:tenant-a:user-1
  cart:tenant-a:user-2
  cart:tenant-a:user-3

Different key names typically hash to different slots,
barring hash collisions.
```

Hash tags are useful for **multi-key atomic operations** when keys must co-locate in a slot, but group sizes must remain bounded. Never strip hash tags blindly just to spread slots if the app executes Lua/MULTI/MGET requiring same-slot keys; review command semantics and plan migration first.

### 11.3. When to Scale Up, Scale Out, or Redesign Keys?

| Symptom | Direction |
|---|---|
| All shards ~80% RAM, QPS rising evenly | Upgrade spec or add shards per supported architecture |
| One shard at 95%, others at 40% | Hunt big keys, hash tags, hot keys, and slot distribution |
| High CPU with low RAM | Hot keys, expensive commands, network, Lua, client churn |
| High RAM from accumulated expired keys | Monitor expiry cleanup, stagger TTLs, consider controlled purge |
| High RAM from no-TTL keys | Add expiration to lifecycle-bound keys; clean up per inventory |
| High eviction rate with poor hit ratio | Tune TTL/key design/policy or increase capacity |
| OOM under `volatile-*` with many no-TTL keys | Check key eligibility, split workloads—do not blindly swap policy |

## 12. Big Keys and Hot Keys: Two Distinct Risks

A **big key** has a huge payload or too many members, consuming memory/CPU/network. A **hot key** is accessed very frequently, even if tiny; it spikes QPS and saturates one shard/node. A key can be both big and hot.

### 12.1. Identification

| Signal | Could Be a Big Key | Could Be a Hot Key |
|---|---|---|
| Excessively large `MEMORY USAGE` | **Yes** | Not necessarily |
| Very high `HLEN/SCARD/ZCARD/LLEN` | Possibly | Not necessarily |
| Single shard memory skew | **Yes** | Could pull buffers along |
| Single shard CPU/QPS skew | Possibly | **Yes** |
| Spiking network egress | On GET of large payload | On continuous GETs of hot key |
| Slow commands/latency spikes | `HGETALL`/`SMEMBERS`/`DEL` on large key | Traffic bursts/pipelining |
| Slow eviction/expiration cycles | Freeing large structures | Not by default |

Alibaba Cloud offers **CloudDBA Real-time Key Statistics / Top Key Statistics** and **Offline Key Analysis** to inspect keys by size, element count, and frequency. Real-time statistics generally track **keys recently accessed by clients**, so **cold but huge keys** may not appear. Offline key analysis parses snapshot/RDB files, is not real-time, and is unavailable on some disk-based editions.

### 12.2. Controlled Inspection Commands

```redis
# Only on TEST Tair and specific known keys, if supported by engine.
TYPE demo:cart:user-1001
MEMORY USAGE demo:cart:user-1001
TTL demo:cart:user-1001
HLEN demo:cart:user-1001
LLEN demo:recent-events
ZCARD demo:leaderboard
```

**Avoid** running `HGETALL`/`SMEMBERS` or `LRANGE 0 -1` on a production big key "just to inspect it"; those commands ship the entire payload over the network and stall server/clients. Use bounded pagination/`HSCAN`/`SSCAN`/`ZSCAN` subject to safety and permissions.

### 12.3. Mitigations

- Split oversized Hashes/ZSETs/Lists by **tenant + time bucket + bounded page**.
- Never return entire unbounded collections; enforce page sizes and search limits.
- Use compact serialization and cap maximum value bytes.
- For genuine hot keys, consider short-lived **application-local L1 cache**, CDN, or client-side caching with proper invalidation/freshness.
- Shield canonical sources with singleflight/circuit breakers on hot-key misses.
- Avoid assigning identical TTLs to millions of keys created in one batch.
- When deleting big keys actively, `UNLINK` reduces main-thread blocking if supported by the edition/command, while still measuring actual latency and memory release.

## 13. Redis INFO and Reading Memory Usage Correctly

### 13.1. Diagnostic Commands to Start With

```redis
# Read-only, subject to instance permissions and command support.
INFO memory
INFO stats
INFO keyspace
INFO clients
INFO commandstats
DBSIZE
```

**`DBSIZE` returns key count**, not bytes. On clusters, proxy/client handling of `DBSIZE` varies; to spot shard skew, inspect metrics **per data node**. `INFO` exposes operational internals—never expose it on public app endpoints.

### 13.2. Key Metrics

| Metric | Type | Meaning and Action |
|---|---|---|
| `used_memory` | Gauge (bytes) | Memory allocated by Redis allocator; compare against `maxmemory` |
| `maxmemory` | Gauge (bytes) | Policy enforcement ceiling; tied to spec in managed Tair |
| `used_memory_rss` | Gauge (bytes) | OS resident memory; review alongside fragmentation/OS usage |
| `used_memory_dataset` | Gauge (bytes) | Approximate dataset footprint excluding buffers |
| `used_memory_peak` | Peak (bytes) | High-water mark over process lifetime |
| `mem_fragmentation_ratio` | Ratio | Indicates RSS vs. allocator gap; needs context |
| `evicted_keys` | Counter | Cumulative evictions; compute `delta/s` |
| `expired_keys` | Counter | Cumulative TTL expirations; compute `delta/s` |
| `keyspace_hits`/`keyspace_misses` | Counters | Compute hit ratio over a time window, not raw cumulative totals |
| `connected_clients` | Gauge | Detect connection leaks/churn |
| `blocked_clients` | Gauge | Clients waiting on blocking commands |
| `instantaneous_ops_per_sec` | Near-real-time rate | Short-term throughput estimate |
| `rejected_connections` | Counter | Connection overload or quota exhaustion |

### 13.3. Hit Ratio Must Be Computed Over the Same Window

```text
Over a 5-minute window:
  delta(keyspace_hits)   = 880,000
  delta(keyspace_misses) = 120,000

  Hit ratio = 880,000 / (880,000 + 120,000)
            = 0.88 = 88%
```

**Do not** judge an 88% hit ratio as good or bad without knowing the key mix: 12% misses on a **hot catalog** can overload RDS, whereas 50% misses on diverse, rarely repeated search queries may be normal. App-level hit ratios can differ from `keyspace_hits/misses` due to HTTP caches, local caches, Lua scripts, pipelining, and non-GET commands.

### 13.4. Memory Fragmentation Needs Context

A high `mem_fragmentation_ratio` can stem from allocator fragmentation, unreturned RSS pages, or RSS overhead, especially after mass key deletions. Yet a **standalone ratio never justifies restarting an instance**. On managed services, restarts disrupt HA/latency and risk data loss depending on persistence; analyze `used_memory`, RSS, allocator stats, peaks, key counts, client buffers, commands, and maintenance policies first.

## 14. Metrics and Alerts on Alibaba Cloud

Alibaba Cloud CloudMonitor collects **memory usage, hit rate, evicted keys/s, commands/s, client connections, and instance status**; clusters include **per-shard metrics** such as `ShardingMemoryUsage`. CloudDBA/DAS provides **Top Key Statistics**, offline key analysis, and diagnostic tools depending on edition.

| Monitoring Goal | Metric / Screen | Suggested Alert (Example, Not an SLA) |
|---|---|---|
| Prevent RAM exhaustion | Instance MemoryUsage **and max shard memory** | 75% early warning, 85% actionable alert |
| Unwanted evictions | `evicted_keys` delta / `evicted_s` | >0 sustained when workload forbids eviction |
| Expired-key cleanup | `expired_keys` delta / `ExpireCycle` latency | Synchronized spike raising CPU/latency |
| Cache effectiveness | `keyspace_hits/misses` by prefix/app | Sudden hit-ratio drop vs. baseline |
| OOM/write failures | "used memory > maxmemory" error rate | Immediate alert on occurrence |
| Per-shard skew | `ShardingMemoryUsage`, per-node CPU/QPS | Persistent imbalance, one shard >90% |
| Big/hot keys | CloudDBA Top Key / Offline Analysis | Rapidly growing key, bandwidth-saturated shard |
| Network and clients | Connection usage, read/write bandwidth | Approaching quota or sudden surge |
| User latency | Spring Boot API p95/p99, Redis command p99 | SLO breach coinciding with evictions/misses |
| DB load from misses | RDS QPS/CPU/connections | Spikes aligned with TTL batches |
| Cost | Tair spec, proxy, EIP, metrics/log charges | Spend exceeding budget post-scale |

**Thresholds like 75/85/90% are examples only**; production alerts must reflect memory growth rate, time required to scale, warm-up duration, and data criticality. A cache experiencing 10-minute write bursts needs earlier alerts than a steady cache.

### 14.1. Alert Based on Time-to-Full Rate

```text
Assume:
  maxmemory:             8 GiB
  current used_memory:   6 GiB
  net growth rate:       0.3 GiB/hour

Remaining headroom:      8 - 6 = 2 GiB
Estimated time-to-full:  2 / 0.3 ≈ 6.7 hours

If approval/sizing/scaling takes 8 hours:
  Alert IMMEDIATELY, even though used_memory is only 75%.
```

**Do not forecast linearly once** eviction starts (`used_memory` may plateau near the ceiling while `evicted_keys` climbs), when TTL expirations drop cyclically, or during rapid traffic bursts. Combine **time-to-full, eviction rate, RDS fallback load, and per-shard occupancy**.

### 14.2. Is Counter Growth During Cache Warming an Incident?

`expired_keys` rising as scheduled TTLs elapse is normal. `evicted_keys` rising can be expected in a pure `allkeys-lru` cache, yet sustained evictions paired with falling hit ratios and rising DB QPS signal suboptimal capacity/TTL/policy. Conversely, for session stores or queues, even a single eviction can represent a correctness bug.

## 15. Cache-Aside in Spring Boot: Read, Write, and Key Refresh

**Cache-aside** is the standard pattern for apps using RDS as source of truth and Redis/Tair as a read copy:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Spring Boot
    participant R as Tair/Redis
    participant D as RDS
    C->>A: GET /products/42
    A->>R: GET catalog:product:42
    alt Cache hit
        R-->>A: Cached JSON
        A-->>C: 200 Product
    else Cache miss
        R-->>A: nil
        A->>D: SELECT product WHERE id=42
        D-->>A: Product + version
        A->>R: SET ... EX 300 (+ jitter)
        A-->>C: 200 Product
    end
```

**A single cache miss is not an incident.** Watch miss volume, DB load duration, rebuildability, and concurrent requests for the same key.

### 15.1. Spring Boot Dependencies and Connection

Spring Boot 3.x example using **Spring Data Redis** and starter-managed Lettuce. Maven:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
</dependencies>
```

Sample config:

```yaml
spring:
  data:
    redis:
      host: <TAIR_PRIVATE_ENDPOINT>
      port: 6379
      username: <ACL_USER_IF_REQUIRED>
      password: <FROM_SECRET_MANAGER_AT_RUNTIME>
      timeout: 2s
      connect-timeout: 2s
```

These are **placeholders**, containing no real credentials and not ready for production as-is. In production, inject passwords from KMS Secrets Manager/approved CI secret injection, enable **TLS when supported and required by policy**, verify certificates, use VPC/private endpoints, and size timeouts, pools, and cluster topology properly. If the Redis client uses Cluster API against a single endpoint, verify proxy/cluster discovery support from Alibaba Cloud. Do not mix `spring.redis.*` and `spring.data.redis.*` across Spring Boot versions without checking.

### 15.2. Java Cache-Aside Example with TTL Jitter

```java
// PSEUDOCODE with syntax close to Spring Boot Java.
// Product, ProductRepository, ObjectMapper, lock service, and
// exception handling must be fully defined in a real application.
@Service
public class ProductCacheService {
    private final StringRedisTemplate redis;
    private final ProductRepository repository;
    private final ObjectMapper mapper;

    public ProductCacheService(
            StringRedisTemplate redis,
            ProductRepository repository,
            ObjectMapper mapper) {
        this.redis = redis;
        this.repository = repository;
        this.mapper = mapper;
    }

    public Product getProduct(long id) {
        String key = "catalog:product:v2:" + id;
        String cached = redis.opsForValue().get(key);
        if (cached != null) {
            return mapper.readValue(cached, Product.class);
        }

        // RDS is the authoritative source; query needs sufficient timeout.
        Product product = repository.findById(id).orElseThrow();

        // Base TTL 300s, jitter 0..59s reduces synchronized expiry.
        long ttlSeconds = 300 + ThreadLocalRandom.current().nextLong(60);
        redis.opsForValue().set(
            key,
            mapper.writeValueAsString(product),
            Duration.ofSeconds(ttlSeconds));

        return product;
    }
}
```

In real Java, `mapper.readValue` and `writeValueAsString` throw checked exceptions; handle errors and validate serializable schemas. This pseudocode intentionally focuses on cache logic rather than complete compilable code. **Sensitive data** must be classified; never cache user profiles/permissions without scoped keys and security review.

### 15.3. Jitter to Prevent Synchronized Expiration

If 100,000 keys are created at 12:00 with `TTL=300`, they can all expire at **12:05**:

```text
Fixed TTL:
  expire_at = created_at + 300 s

TTL with jitter:
  expire_at = created_at + 300 s + random(0..60 s)
```

Jitter spreads misses and expiration cleanup over time, though it **does not protect** a single hot key from stampeding. For keys with strict legal/authorization deadlines, **never extend TTL past the deadline** just to spread load; subtract jitter within allowed freshness bounds or use explicit invalidation.

### 15.4. Cache-Aside Write Path and Correctness

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Spring Boot service
    participant DB as RDS transaction
    participant CACHE as Tair cache
    C->>S: PUT /products/42
    S->>DB: UPDATE product; COMMIT
    DB-->>S: Commit OK
    S->>CACHE: DEL catalog:product:v2:42
    CACHE-->>S: Key removed
    S-->>C: 200 updated
```

**Invalidate after commit**—do not delete the cache before a DB transaction that could roll back. Deleting pre-commit causes unnecessary misses on rollback, or worse, lets a concurrent reader/writer repopulate stale data.

However, **DB commit → DEL cache** also has a failure window: if the DB commits yet the network call to Tair fails, stale cache survives until TTL. For operations needing strict correctness:

- Read critical state from **primary RDS**, never trusting cache as the sole source.
- Use a transactional outbox to emit **post-commit invalidation events** with idempotent retries.
- Embed **entity version** in cached values and reject older versions.
- Use bounded TTLs and alert on invalidation failures.
- Never write new cache values **before** DB commit, as a rollback leaves uncommitted data in cache.

### 15.5. Race Condition Despite Delete-After-Commit

A dangerous sequence:

```text
T1: GET request misses cache, begins reading stale row from DB.
T2: PUT request updates DB, COMMITs, DELs cache.
T3: GET from T1 receives stale SELECT result and SETs cache back.
T4: Cache now holds stale version until TTL expires.
```

Mitigations require **version checks, write-side invalidation + retries, read consistency, and cache update protocols**. Never claim "`DEL` after commit" solves every race condition. Transactional paths needing strong reads should bypass cache or verify versions.

## 16. Cache Avalanche, Breakdown, and Penetration

Three terms often conflated yet needing different defenses:

| Phenomenon | Cause | Symptom | Mitigation |
|---|---|---|---|
| **Cache avalanche** | Massive keys expire/evict simultaneously or Tair outage | Cache miss rate + DB QPS surge across keys | TTL jitter, warm-up, circuit breaker, DB quotas |
| **Cache breakdown/stampede** | **One hot key** expires, many clients recompute concurrently | Single key drives heavy query spike | Singleflight/mutex, stale-while-revalidate, prewarm |
| **Cache penetration** | Queries for **nonexistent keys** repeatedly bypass cache | DB hit by massive 404 lookups | Short negative caching TTL, input validation, Bloom filter if suitable |

### 16.1. Why Short TTLs Alone Aren't Automatically Better

A 1-second TTL on a 10,000 QPS key creates high odds of concurrent misses every second. If each miss runs a 200 ms RDS query without stampede protection, hundreds of identical queries execute together. Longer TTLs raise hit ratios at the risk of staleness; pair **event invalidation** with **singleflight** to decouple both concerns.

### 16.2. Singleflight Across Multiple Pods

Spring Cache's `@Cacheable(sync=true)` can coalesce concurrent loads **within the local cache/CacheManager implementation**, but it is not a default guarantee of **distributed locking across all ACK Pods**. Across multiple instances, use a separately tested coordination mechanism:

```mermaid
flowchart TD
    MISS["Multiple requests miss hot key"]
    LOCK{"Acquire short refill lock?"}
    WIN["Winner queries RDS and SETs cache"]
    WAIT["Others back off briefly, re-read cache"]
    RET{"Cache populated?"}
    FALL["Bounded fallback / controlled stale return"]
    MISS --> LOCK
    LOCK -- "Yes" --> WIN
    LOCK -- "No" --> WAIT --> RET
    RET -- "Yes" --> WIN
    RET -- "No" --> FALL
```

A short-lived mutex via `SET key token NX PX milliseconds` can bound refills. Yet locks have **failure cases**: worker exceeds lease mid-load, lock gets evicted, clock/network delays, and cleanup races. For critical data, use proper locking protocols or reliable coordination systems.

### 16.3. Lock Release Must Check Token

```lua
-- Illustrative script unlocking only if our own token still matches.
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
```

Never run an unconditional `DEL refill:lock`: a stalled worker can delete a lock **already acquired by another worker** after the original lease expired. In Redis Cluster, Lua keys must follow slot rules; verify engine version and scripting limits on managed services.

### 16.4. Stale-While-Revalidate

If the product allows returning catalog data up to 10–30 seconds stale, store a **soft TTL** (when to refresh) inside the value and a **hard TTL** (cut-off for serving stale) in Redis:

```json
{
  "sku": 42,
  "price": 100,
  "version": 73,
  "refreshAfterEpochMs": 1790000000000,
  "validUntilEpochMs": 1790000030000
}
```

Past soft TTL but within hard TTL, the app can serve stale data while one background task refreshes it. **Never use stale-while-revalidate for permissions, payments, or strict inventory.** Enforce hard TTL in code if strict limits apply; premature eviction still drops the key immediately.

### 16.5. Negative Caching Must Distinguish "Absent" from "Source Error"

Caching `NOT_FOUND` for a nonexistent SKU for 10 seconds blocks crawlers/attackers from overloading RDS. However, **an RDS timeout must never be cached as "not found"**: a brief blip would turn into minutes of fake 404s. Keep negative TTLs short, normalize keys, and bound size/cardinality to avoid storing millions of negative keys.

## 17. Cache Stampede and Controlling Load on RDS

Controlling misses requires **backpressure** alongside cache policies:

1. Cap concurrent DB loaders via semaphores/bulkheads.
2. Bound retries with exponential backoff so Pods never retry in lockstep.
3. Separate circuit breakers for cache and RDS: when cache fails, shield the DB from traffic floods.
4. Prewarm hot keys before flash sales without unnecessarily warming the whole keyspace.
5. Add a short-TTL L1 cache tier + invalidation for hot keys if business allows.
6. Offload heavy reports to queues/async computation rather than synchronous GETs.

```text
Suppose:
  Client peak:          20,000 requests/s
  Cache hit ratio:          95%
  Miss requests:         1,000/s

When hit ratio drops to 70%:
  Miss requests:         6,000/s
  Backend source load can jump roughly 6×,
  before request coalescing/rate limits.
```

**1 cache miss does not always equal 1 RDS query:** apps may have L1 caches, pagination, shared refills, or multi-table queries. This math simply illustrates the load-amplification risk when cache efficiency drops.

## 18. Designing TTL and Retention per Business Data Class

### 18.1. TTL Can Drift from the Event Source

TTL enforces limits **at the cache**, not on the authoritative source. If an OAuth token expires at 09:00 while Redis stores the session with `EX 3600` at 08:30, the token is still **invalid at 09:00**. Never let cache TTL exceed the **source's hard expiration** for authentication/authorization.

### 18.2. Fixed Window, Sliding Window, and Absolute Deadline

| Type | Mechanism | Suitable For |
|---|---|---|
| Fixed TTL | Measured from creation; reads do not extend | Catalog cache, query results |
| Sliding TTL | Valid activity extends expiry | Session idle timeout (paired with absolute max) |
| Absolute TTL | Fixed deadline regardless of reads/writes | Tokens, voucher expiry, max session duration |
| Soft/Hard TTL | Refresh early, bounded stale serving | Non-critical catalogs |
| Version/invalidation | Event-driven data updates | Product prices/feature flags needing fast updates |

A session can combine a **15-minute idle TTL** with an **8-hour absolute expiry**. Refreshing Redis TTL on every GET alone allows an active session to live forever. Store the absolute deadline and refuse extensions past it.

### 18.3. TTL and Data Deletion Protocols

Setting a TTL on sensitive data limits how long it stays in cache, but **does not guarantee immediate erasure from backups, replicas, or logs**, nor does it replace compliance retention policies. When users request data deletion, purge from the source of truth, caches, indexes, and replicas per design and legal requirements.

### 18.4. Never Store Secrets or Sensitive Data Indefinitely

Never cache raw passwords, permanent AccessKeys, unencrypted session tokens, or sensitive payment data merely because Redis sits behind a private endpoint. Enforce RAM/VPC/ACL, TLS, secret rotation, encryption/storage policies, and least-privilege clients; never run `KEYS *`/`MONITOR` in production where user values leak into logs.

## 19. Securing Tair Cache and Alibaba Cloud Permissions

| Layer | Control | Relation to Memory/TTL |
|---|---|---|
| Network | Private VPC endpoint, SG/whitelist, TLS if supported | Blocks unwanted traffic from causing cache churn |
| Identity | Tair/Redis ACL user and password via KMS Secrets Manager | Restricts `FLUSHALL`/admin execution |
| Cloud IAM | Least-privilege RAM for console/API, separate admin roles | Prevents apps from altering `maxmemory-policy` |
| Client command scope | Restrict commands via ACL | Apps do not need `CONFIG`/`FLUSHALL` |
| Data classification | Exclude unnecessary sensitive data | Eviction may not wipe all persisted copies |
| Resource isolation | Separate cache instances for differing SLAs | Stops low-priority workloads from consuming session/queue RAM |
| Audit | ActionTrail/config history, access logs per feature | Tracks who changed eviction policies/specs |
| Operations | Change windows and rollbacks | Policy changes can trigger evictions or restarts |

**Redis DB indexes and key prefixes are not strong security boundaries by default.** Any client with read access to the instance can read other prefixes if ACLs don't restrict them. Isolate dev/test/prod environments, data owners, and access rights. CloudDBA/Offline Key Analysis also requires IAM governance because it exposes **key names** that may contain sensitive identifiers.

## 20. Monitoring Cache Costs and Right-Sizing Scale

Managed Tair bills by **instance specification (RAM/CPU/architecture/replicas)**, plus potential network, proxy, connection, monitoring/logging, backup, and miss-driven RDS costs. A cheap cache with a poor hit rate can raise total spend by forcing RDS scale-ups and hurting latency.

### 20.1. Workload-Based TCO

```text
Total monthly architecture cost (conceptual)
  = Tair instance/replicas/shards/proxy
  + Network/VPC/NAT/traffic depending on architecture
  + Monitoring/logging/backup
  + RDS queries/compute incurred by cache misses
  + App CPU/connection usage/engineering overhead
```

No fixed unit prices are cited because pricing varies by region/edition, plan, and time. For pure caches, evaluate `allkeys-lru`/`allkeys-lfu` and scale up on sustained evictions; for non-lossy workloads, enforce `noeviction` with headroom/alerts and proper HA/backups instead of cutting RAM at all costs.

### 20.2. Comparing Three Approaches

| Approach | Advantage | Hidden Risk/Cost |
|---|---|---|
| One large instance holding all key types | Simple management, possible unit cost savings | Conflicting TTL/policies, wide OOM blast radius |
| Separate instances for sessions/counters vs. pure cache | Clean policies, protects correctness | Extra instances, connections, monitoring |
| Cluster sharding for large caches | Scales data/QPS across shards | Skew, per-shard OOM, client/resharding complexity |

**Isolating data clearly by domain is often worth more than shaving a few percent off RAM** if it prevents evictions from wiping sessions, locks, or critical counters. When optimizing, weigh total downtime and UX costs, not just the Tair invoice.

### 20.3. Scaling Is Neither Instant Nor Risk-Free

Upgrading specs, adding shards, or migrating can cause failovers, connection resets, cold caches, endpoint changes, and require capacity planning. Some Tair architectures do not support in-place storage-type switches. Read **Change instance configurations**, version/edition support, maintenance impacts, and rollbacks beforehand—never wait until 1% RAM remains during peak hours to open a scaling request.

## 21. Production Process for Designing TTL and Eviction Policies

Good design starts by **defining what can be lost** and **what can be rebuilt**, not by picking `allkeys-lru` just because tutorials mention it often.

### Step 1 — Inventory Data Classes and Owners

| Attribute | Question to Answer | Outcome |
|---|---|---|
| Domain | Catalog/session/rate limit/job/leaderboard? | Business owner and SLO |
| Source of truth | Is Tair a cache or the sole store? | Whether eviction is allowed |
| TTL semantics | Fixed, sliding, absolute, invalidation? | TTL and refresh method |
| Payload size | What are p50/p95/p99 bytes and key counts? | Memory budget / large-key guardrails |
| Traffic | Read/write ratio, hot keys, peak QPS? | LRU/LFU/capacity |
| Failure policy | What if Tair hits OOM or loses a shard? | DB fallback, error handling |
| Security | TTL, PII, permissions, and retention? | ACL, KMS, network, audits |
| Cost | Tair RAM, RDS miss load, SLA cost? | Spec and budget |

**Recommendation:** Separate rebuildable caches from non-lossy state onto **instances with distinct eviction policies** when budget permits. If immediate separation is impossible, document the key-loss risk and migration path—never assume `volatile-lru` is automatically safe.

### Step 2 — Set TTLs by Freshness Budget

- For catalogs, base TTL on data churn and RDS cost trade-offs; add **jitter**.
- For sessions, align TTL with idle timeouts and absolute session expiry.
- For rate-limit/lock keys, tie TTL to the **algorithm/lease**, never random numbers.
- For negative caching, set short TTLs and bound cardinality.
- For special no-TTL keys, require **explicit justification** and an owner responsible for cleanup.

### Step 3 — Choose Eviction Policy

```mermaid
flowchart TD
    A["Evaluate every key in instance"]
    B{"Are all keys rebuildable?"}
    C{"Only TTL keys evictable?"}
    D["Consider allkeys-lru / allkeys-lfu"]
    E["Consider volatile-lru / volatile-lfu / volatile-ttl"]
    F["Split workloads or use noeviction with capacity guardrails"]
    G["Verify instance edition supports eviction?"]
    H["Test memory pressure, miss behavior, OOM"]
    A --> B
    B -- "Yes" --> D --> G
    B -- "No" --> C
    C -- "Yes, with sufficient eligible RAM" --> E --> G
    C -- "No" --> F --> G
    G --> H
```

Never pick `volatile-*` just because "important" keys lack TTLs if those important keys grow unboundedly. That pushes **TTL-bearing caches into constant eviction churn**, followed by OOM once eligible keys run out.

### Step 4 — Size and Allocate Headroom per Shard

1. Load a representative dataset into a **test instance matching the target edition/architecture**.
2. Measure `used_memory`, per-key `MEMORY USAGE`, size histograms, command latencies, client buffers, and fragmentation.
3. Estimate peak keys/values, net growth, cache warming, and failover traffic.
4. Compute memory budgets **per shard** in clusters; avoid hash-tag skew.
5. Configure alerts with **enough lead time to scale**, not static percentage cutoffs alone.
6. Verify the instance/edition supports the policy, HA, node specs, and change procedure.

### Step 5 — Canaries and Rollback

- Apply settings in test/sandbox under peak-like load.
- Compare hit ratios, evictions/s, expired/s, OOM errors, RDS QPS, p95/p99, and CPU.
- Canary traffic narrowly where architecture permits; never mutate a shared production instance just to test for one tenant.
- Record baseline policies, windows, and approvers; verify how to revert **Parameter Settings** and backup/config history.
- Post-rollout, monitor **both averages and per-shard metrics**; never judge solely from aggregate dashboards.

## 22. Runbook: Resolving Tair High Memory / OOM / Evictions

### 22.1. Priority Sequence

1. **Classify the error:** `OOM command not allowed when used memory > maxmemory`, TTL-expiry misses, quota/network timeouts, or business serialization bugs?
2. **Pinpoint node/shard:** check CloudMonitor `MemoryUsage` and `ShardingMemoryUsage`, node CPU/QPS, logs/alerts; is there skew?
3. **Measure delta counters:** `expired_keys`, `evicted_keys`, `keyspace_hits/misses`, connections, bandwidth.
4. **Verify policy/spec:** check `maxmemory-policy`, `maxmemory`, DRAM/persistent/disk edition, and parameter change history.
5. **Find growth drivers:** big keys, hotkeys, missing TTLs, client output buffers, hash tags/skew, batch imports/serialization.
6. **Relieve immediate pressure:** rate-limit cache fills, throttle background jobs, pause non-critical reporting/warming, enable DB backpressure, preserve critical services.
7. **Adjust safely:** fix key design/TTLs, pick appropriate policies, scale instance/shards, or purge expired data during a maintenance window if truly warranted.
8. **Verify:** OOM/error rates drop; per-shard usage returns to safe levels; hit ratio and RDS load recover without losing critical keys.

```mermaid
flowchart TD
    A["OOM or evictions/s rising"]
    B{"Only one shard full?"}
    C["Check big keys, hash tags, skew"]
    D{"expired_keys surging?"}
    E["Check synchronized TTLs, active cleanup"]
    F{"evicted_keys rising?"}
    G["Check maxmemory-policy + eligible keys"]
    H["Check no-TTL keys, buffers, memory growth"]
    I["Capacity plan / scale / fix key design"]
    A --> B
    B -- "Yes" --> C --> I
    B -- "No" --> D
    D -- "Yes" --> E --> I
    D -- "No" --> F
    F -- "Yes" --> G --> I
    F -- "No" --> H --> I
```

### 22.2. Symptom, Cause, and Action Matrix

| Symptom | Possible Cause | Investigation / Action |
|---|---|---|
| Keys vanish before TTL | Eviction from `maxmemory-policy` | Check `evicted_keys` delta, `maxmemory`, policy |
| Keys expire yet RAM doesn't drop right away | Async active/passive cleanup | Check `expired_keys`, CPU, `hz`, and cleanup cycle |
| `TTL` unexpectedly returns `-1` | Overwritten by `SET` dropping TTL, created without expiry | Audit write paths, use `SET EX`/`KEEPTTL` |
| `TTL` returns `-2` | Key absent; exact cause unconfirmed | Cross-check expired/evicted/DEL/key prefixes |
| OOM under `volatile-lru` despite keys present | Most RAM held by no-TTL keys; eligible keys exhausted | Count `TTL == -1` keys, review data classes, isolate workloads |
| OOM despite low average MemoryUsage | **Single data shard full** | Check `ShardingMemoryUsage`, big keys/hash tags |
| `noeviction` fails SETs | Memory ceiling reached | Size, prune data, scale—do not switch to `allkeys` recklessly |
| Disk-based Tair does not evict | Edition lacks eviction support | Size and manage retention per product docs |
| Hit rate falls and DB CPU rises | Avalanche, stampede, or overly aggressive policy | Jitter, locks/coalescing, cache warming, RDS guardrails |
| CPU spikes at midnight | Synchronized TTLs, active expiry, cron cache rebuilds | Stagger TTLs/time buckets and rate-limit cleanup |
| Memory grows despite flat key count | Growing values, buffers, fragmentation | `INFO memory`, big keys, client/replication metrics |
| `CONFIG SET` returns `OK` but policy unchanged | Managed Tair ignores Redis-command config updates | Use Console Parameter Settings / API |
| Deleting big key spikes latency | Main-thread deallocation of huge structure | Use `UNLINK` if supported, split keys, schedule maintenance |
| One hot key drives node CPU to 100% | Hot-key concentration | L1 caching, key redesign, workload-aware replication |
| Post-scale cache still misses heavily | Cold cache, client/TTL/key schema mismatch | Warm-up/canary, versioned traffic, hit metrics |
| Alerts diverge from dashboard | Per-shard alert vs. instance average, aggregation window | Inspect nodeId, data-node metrics, matching window |
| Cache unreachable | TLS/VPC/ACL/endpoint/quota | Client logs, SG/whitelist, DNS, auth; never blindly disable TLS |
| App serves stale permissions post-invalidation | Caching authorization too long or race | Bypass cache on critical paths, version + invalidation |

### 22.3. When to Run Purge Data / FlushExpireKeys?

Only when:

- A **massive backlog of expired keys** consumes significant memory.
- You verified sufficient CPU headroom and an approved maintenance window.
- Permissions/roles, impact caps, and alerts are prepared.
- Post-job verification exists and it is **not** treated as a replacement for TTL policies.

Alibaba Cloud offers **Purge Data** and an OOS scheduled task calling `FlushExpireKeys`. Never run broad scans repeatedly during peak hours, as they degrade latency and CPU. `FLUSHALL` is **never** a valid substitute.

## 23. Hands-On Lab: Safely Measuring TTL, Eviction, and Memory Growth

### 23.1. Objectives

On an **isolated test Tair/Redis instance**:

- Create keys with/without TTLs and verify `TTL/PTTL/PERSIST/SET EX`.
- Distinguish `expired_keys` and `evicted_keys` counters.
- Measure real memory budgets for 1,000–10,000 test entries.
- Test policies supported by your instance type without touching production.
- Simulate low-load cache misses/breakdowns and measure DB fallback.
- Inspect CloudMonitor per-shard stats, CloudDBA large/hot keys, and preliminary costs.

### 23.2. Prerequisites

- **Dedicated** test instance in the right region/edition supporting target policies/commands.
- Least-privilege RAM/ACL; change Parameter Settings only via a test-admin role.
- Active budgets/alerts, time windows, and knowledge of how to release the test instance.
- Never place real customer data or production AccessKeys in sample keys.
- Run eviction tests only if **all data in the instance is disposable**; never shrink limits or load millions of keys onto shared instances.

### 23.3. Observing TTL Commands

```redis
# Inside redis-cli connected to a TEST instance:
SET demo:ttl:with-expiry "hello" EX 30
TTL demo:ttl:with-expiry
PTTL demo:ttl:with-expiry

SET demo:ttl:without-expiry "world"
TTL demo:ttl:without-expiry
# Expect -1 for a key without TTL.

SET demo:ttl:keep "v1" EX 60
SET demo:ttl:keep "v2"
TTL demo:ttl:keep
# Observe TTL stripped after plain SET.

SET demo:ttl:keep "v3" EX 60
SET demo:ttl:keep "v4" KEEPTTL
TTL demo:ttl:keep

PERSIST demo:ttl:with-expiry
TTL demo:ttl:with-expiry

DEL demo:ttl:with-expiry demo:ttl:without-expiry demo:ttl:keep
```

The final `DEL` removes **only the three known demo keys**; never use wildcards or delete non-lab keys. If `KEEPTTL` is unsupported on your test version, document the limitation and explain the `SET EX` alternative.

### 23.4. Observing Memory Before/After Loading Data

```redis
INFO memory
INFO stats
INFO keyspace

SET demo:big:json '{"sku":42,"name":"sample","price":100}' EX 120
MEMORY USAGE demo:big:json

TTL demo:big:json
DEL demo:big:json
```

For larger key counts, use a reviewed test-data loader script in moderate batches without passing raw credentials on the command line. `used_memory` delta after 1 key can fall below allocator noise/resolution; measure **enough entries** repeatedly for stable averages. Never take one JSON string's byte length and declare it Redis's actual memory footprint.

### 23.5. Testing Eviction Safely

1. Snapshot baseline **Parameter Settings** in test.
2. Confirm the test instance is DRAM/Redis Open-Source Edition supporting `allkeys-lru`/`volatile-lru`; skip on unsupported disk-based tiers.
3. Add one group of keys **with TTL** and one group **without TTL**, keeping sizes small and total RAM within the approved test budget.
4. Record `INFO stats` and `INFO memory` before filling; note the active policy.
5. To test memory pressure, use **only** a small isolated instance with strict key/byte/timeout caps and a stop plan. Never run `CONFIG SET maxmemory` on managed Tair.
6. Under an evicting policy, watch `delta(evicted_keys)`; check remaining `TTL` on vanished keys and explain why eviction differs from TTL expiry.
7. Switch to `noeviction` **on the authorized test instance**, attempt additional writes near the tight cap; record OOM errors and **analyze why queues/locks need protection from silent eviction**.
8. Restore initial specs/policies; confirm logs and billing show no lingering load.

**You do not need to force a real OOM** if lacking an isolated test environment; analyzing metrics and calculating impact is a safe alternative.

### 23.6. Testing Jitter and Stampede

In the lab Spring Boot app:

- Populate 1,000 product entries with a **fixed 60-second TTL** and run a moderate concurrent GET burst.
- Measure cache misses, RDS QPS, and p95 as keys expire together.
- Repeat with **jittered TTLs of 60–90 seconds**; observe how miss bursts flatten.
- Pick one hot key and count DB queries on expiry. Enable singleflight and compare query counts.
- Test **negative caching**: nonexistent products return 404, while RDS timeouts are never cached as 404.
- Test updating a product with post-commit invalidation; examine race risks or version mismatches.

Never load-test production RDS/ACK/Redis endpoints, and never push 100,000 QPS if lab quotas do not allow it.

### 23.7. Lab Submission Template

| Item | Values to Report |
|---|---|
| Instance type/engine/version | DRAM/persistent/disk and supported policies |
| TTL semantics | Observed `TTL` = -1/-2/positive and `KEEPTTL` |
| Memory baseline | `used_memory`, `maxmemory`, RSS, dataset |
| Memory sample | Key count, size distribution, per-entry overhead |
| Policy before/after | `volatile-lru`/`allkeys-lru`/`noeviction` in lab |
| Eviction vs. expiration | Delta `evicted_keys` / `expired_keys` |
| Cluster skew | Per-shard MemoryUsage, hot/big keys |
| Cache effectiveness | Hit ratio, miss QPS, RDS QPS, p95/p99 |
| TTL jitter | Peak miss QPS before/after |
| Recovery | How the DB is protected when cache goes down |
| Security | ACL/private endpoint/TLS, no logged secrets |
| Cost | Instance memory spec, headroom, RDS savings |

## 24. Common Mistakes

| Misconception | Accurate Explanation |
|---|---|
| "RAM drops the instant TTL reaches 0." | Expired keys are reclaimed asynchronously via active/passive expiration. |
| "Eviction and expiration are the same." | Expiration is deadline-driven; eviction is memory-pressure and policy-driven. |
| "A key with remaining TTL cannot disappear." | Eviction can drop keys well before TTL hits 0. |
| "`TTL -1` means the key does not exist." | `-1` means the key **exists without a TTL**; `-2` means nonexistent. |
| "Overwriting with `SET` preserves the old TTL." | Plain `SET` strips TTLs; use `SET EX` or `KEEPTTL` where appropriate. |
| "`SET` followed by `EXPIRE` is atomic." | There is a failure window between the two commands. |
| "`volatile-lru` can evict any key." | Only TTL-bearing keys are eligible. |
| "`allkeys-lru` is the default on all Tair instances." | DRAM/Redis Open-Source Edition defaults to `volatile-lru`; persistent memory defaults to `noeviction`. |
| "Disk-based Tair also supports maxmemory eviction." | Docs state eviction is **not** supported on ESSD/SSD-based series. |
| "`noeviction` frees RAM when full." | It **never evicts**; memory-growing writes fail with errors. |
| "`volatile-ttl` deletes only expired keys." | It targets keys with the shortest remaining TTL, evicting **before** expiry. |
| "LRU/LFU always picks the absolute optimal key." | Redis uses sampling/approximation, not an exact full-keyspace scan. |
| "`CONFIG SET` returning OK means managed Tair applied it." | Managed settings use Console/API; commands may return OK solely for compatibility. |
| "`maxmemory` can be tuned like on a self-hosted VM." | Managed `maxmemory` is bound to purchased specs and changed via resizing. |
| "Cluster RAM has 40% free so no shard can OOM." | Eviction/OOM occurs per shard; skew can exhaust one shard. |
| "Prefixes in Redis Cluster always spread evenly." | Hash tags can force keys onto the same slot. |
| "`used_memory` equals the sum of JSON value bytes." | Includes key overhead, expiration metadata, allocator, buffers, and replication memory. |
| "High hit ratio means no extra RAM is needed." | Hot keys/critical misses or a full shard can still trigger outages. |
| "Rising `expired_keys` means the cache is out of RAM." | That counter tracks TTL cleanup, not memory eviction. |
| "One `DBSIZE` check is enough for memory sizing." | `DBSIZE` counts keys; it does not measure bytes or skew. |
| "Run `KEYS *`/`MONITOR` in prod to hunt big keys." | Can block the instance and leak data; prefer CloudDBA/bounded `SCAN`. |
| "Fixed TTL for 1 million keys is harmless." | Triggers simultaneous avalanches and CPU spikes. |
| "`@Cacheable(sync=true)` is an unbeatable distributed lock." | Semantics depend on CacheManager; not a default cross-Pod coordinator. |
| "Acquiring a lock key and blindly `DEL`ing it is safe." | Can delete another worker's newer lock; check the token first. |
| "Deleting cache before DB commit is always right." | Rollbacks/races cause inconsistent caches; prefer after-commit + versioning. |
| "Cache misses can always fall back to RDS safely." | Avalanches can saturate RDS quotas/connection pools. |
| "Rate-limit counters can share eviction with catalog cache." | Early eviction breaks rate limits; separate policies/stores. |
| "Setting a TTL satisfies PII deletion compliance." | TTL does not replace retention/backup/log purges and access controls. |
| "Scaling Redis RAM solves every hot key." | Hot-key QPS, network, and per-shard CPU can still bottleneck. |

## 25. Review Questions

1. Distinguish expiration, eviction, and explicit deletion in Redis/Tair.
2. Why can a key with 30 minutes of TTL left still be removed from Tair?
3. Under what conditions does `TTL` return `-1` vs. `-2`?
4. Why is `SET key value EX seconds` safer than `SET` followed by `EXPIRE` for guaranteeing a TTL?
5. How does `KEEPTTL` differ from extending expiry with `EXPIRE`?
6. How do active and passive expiration differ in when keys are reclaimed?
7. Why can an expired key continue consuming memory until the next cleanup cycle?
8. What distinct causes do `expired_keys` and `evicted_keys` reflect?
9. Compare `volatile-lru` and `allkeys-lru` when 80% of RAM holds no-TTL keys.
10. When should you pick `allkeys-lfu` over `allkeys-lru`?
11. Does `volatile-ttl` wait for TTL to hit 0 before deleting? Why or why not?
12. Why does Tair DRAM's default policy differ from persistent memory's default?
13. Does Tair ESSD/SSD-based support eviction, and how does that affect design?
14. Why shouldn't `CONFIG SET` be used to change policies on managed Tair?
15. Distinguish `used_memory`, `used_memory_dataset`, `used_memory_rss`, and `maxmemory`.
16. Why do one million small keys carry overhead larger than their raw payload bytes?
17. How can one shard at 96% RAM trigger OOM when the instance average is only 57%?
18. How can Redis Cluster hash tags cause skew? When is co-locating slots necessary?
19. How do big keys and hot keys differ in root cause and remediation?
20. Is an 88% hit ratio sufficient to conclude a cache is healthy? What metrics are missing?
21. Why is `ShardingMemoryUsage` more important than instance average on a skewed cluster?
22. How do cache avalanche, stampede, and penetration differ?
23. Why doesn't TTL jitter fully solve stampedes on a single ultra-hot key?
24. How must negative caching distinguish valid 404s from DB timeouts?
25. Why does a singleflight lock need a random owner token and conditional unlock?
26. Why should invalidation happen after DB commit, and what race condition remains?
27. Why doesn't `@Cacheable(sync=true)` guarantee cross-Pod distributed singleflight?
28. Can a 1-second TTL guarantee absolute read-after-write consistency on a Redis cache?
29. When `noeviction` rejects writes, how should the application and capacity planning respond?
30. Outline an OOM investigation checklist covering INFO memory, per-shard metrics, big/hot keys, no-TTL entries, and eviction counts.
31. Given 1,000,000 entries at 1.4 KiB/entry, calculate memory for 1.5× peak and 25% headroom.
32. If Redis evictions drop the hit ratio from 95% to 70%, by what factor can RDS QPS increase under the simple miss model?
33. Why shouldn't session, distributed lock, and rate-limit keys share a policy with catalog cache?
34. Distinguish scale-up, scale-out, and fixing hash-tag/key design on a data-skewed Tair cluster.
35. Draft a runbook when `evicted_keys` climbs steadily, RDS CPU spikes, and API p99 degrades during a flash sale.

## 26. Official Reference Documentation

The Alibaba Cloud/Tair documents below were verified as of **November 2026**; page titles may vary across Tair (Redis OSS-compatible), ApsaraDB for Redis, and instance types.

### Tair, TTL, Expiration, and Eviction

- [Alibaba Cloud — Default memory eviction policies for Tair](https://www.alibabacloud.com/help/en/redis/support/how-does-apsaradb-for-redis-evict-data-by-default)
- [Alibaba Cloud — Clear expired keys in Tair](https://www.alibabacloud.com/help/en/redis/support/how-do-i-clear-expired-keys)
- [Alibaba Cloud — Periodically delete expired keys with OOS](https://www.alibabacloud.com/help/en/redis/use-cases/periodically-delete-expired-keys-of-tair-or-redis-through-oos)
- [Alibaba Cloud — Supported Redis Open-Source Edition parameters](https://www.alibabacloud.com/help/en/redis/user-guide/supported-parameters)
- [Alibaba Cloud — Tair parameter support](https://www.alibabacloud.com/help/en/redis/user-guide/parameter-support)
- [Alibaba Cloud — Set/modify instance parameters](https://www.alibabacloud.com/help/en/redis/user-guide/modify-the-values-of-parameters-for-an-instance)
- [Alibaba Cloud — Redis/Tair limits](https://www.alibabacloud.com/help/en/redis/product-overview/limits)
- [Alibaba Cloud — Key expiration and eviction policies](https://www.alibabacloud.com/help/en/redis/key-expiration-and-eviction-policies)

### Capacity, Large/Hot Keys, and Monitoring

- [Alibaba Cloud — Troubleshoot high memory and OOM](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-the-high-memory-usage-of-an-apsaradb-for-redis-instance)
- [Alibaba Cloud — Why memory alerts differ from instance metrics](https://www.alibabacloud.com/help/en/redis/support/why-the-redis-memory-alert-is-inconsistent-with-the-monitored-memory-usage)
- [Alibaba Cloud — Identify large keys and hotkeys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys)
- [Alibaba Cloud — Top Key Statistics](https://www.alibabacloud.com/help/en/redis/user-guide/use-the-real-time-key-statistics-feature)
- [Alibaba Cloud — Offline Key Analysis](https://www.alibabacloud.com/help/en/redis/user-guide/offline-key-analysis)
- [Alibaba Cloud — Database Autonomy Service key analysis](https://www.alibabacloud.com/help/en/das/user-guide/key-analysis)
- [Alibaba Cloud — Tair observability](https://www.alibabacloud.com/help/en/redis/product-overview/observability)
- [Alibaba Cloud — Common latency events](https://www.alibabacloud.com/help/en/redis/user-guide/suggestions-for-handling-common-latency-events)
- [Alibaba Cloud — CloudMonitor 2.0 Redis metrics](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/integrate-redis)
- [Alibaba Cloud — Tair common connection and OOM errors](https://www.alibabacloud.com/help/en/redis/support/common-errors-and-troubleshooting)
- [Alibaba Cloud — View Tair configuration modification history](https://www.alibabacloud.com/help/en/redis/user-guide/view-the-parameter-modification-history)

### Additional Redis/Java References

- [Redis documentation — EXPIRE](https://redis.io/docs/latest/commands/expire/)
- [Redis documentation — TTL](https://redis.io/docs/latest/commands/ttl/)
- [Redis documentation — SET](https://redis.io/docs/latest/commands/set/)
- [Redis documentation — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/)
- [Redis documentation — MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/)
- [Spring Data Redis — Reference Documentation](https://docs.spring.io/spring-data/redis/reference/)
- [Spring Framework — Cache abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html)

**Implementation note:** Defaults (`volatile-lru`/`noeviction`), eviction policies, `KEEPTTL`, `hz`, CloudDBA statistics, per-shard states, and how `maxmemory-policy` is updated must be verified against your **exact Tair edition, instance architecture, and minor version**. All TTLs, memory headroom figures, alert thresholds, JSON/Java values, and load math here are **learning examples**, not Alibaba Cloud SLAs or pricing quotes.

**Conclusion:** TTL defines **when data becomes invalid**, eviction policy defines **which keys are dropped early under memory pressure**, and capacity planning plus application design determine **whether losing cache causes a business failure**. On Alibaba Cloud Tair, combine **edition-appropriate policies, explicit classification of evictable vs. durable data, consistent TTL/invalidation, per-shard memory monitoring, avalanche/stampede prevention, RDS miss protection, and real cost tracking**. A well-operated cache not only maintains a high hit ratio, but also remains safe under RAM exhaustion, synchronized expirations, and node/zone failures.
