# Memory Fragmentation, Allocators, and Active Defragmentation in Redis

> **Chapter:** Memory Management and Eviction  
> **Service:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Topic:** Memory fragmentation, allocators (especially jemalloc), `used_memory` vs. RSS analysis, `INFO memory`, `MEMORY STATS`, active defragmentation, `MEMORY PURGE`, threshold/CPU configuration, and latency trade-offs.  
> **Context:** Redis is an in-memory key–value system for Strings, Hashes, Sets, Sorted Sets, Streams, TTL, and caches, with persistence, replication, clustering, and Java clients. When applications continuously add/delete/update keys, Redis's **statistically reported used memory** can drop while **OS-visible RAM** stays high.

A Java service uses Redis to cache products. During peak hours, Redis allocates around 8 GiB across many keys and Hashes. At midnight, the application deletes or lets most keys expire; `used_memory` drops to 3 GiB, yet monitoring tools still report the Redis process holding nearly 7 GiB of RAM (RSS). Is there a "memory leak"? Should you call `FLUSHALL`, raise `maxmemory`, restart Redis, or enable active defragmentation?

**Not yet possible to conclude.** Redis allocates through a **memory allocator**. When keys are deleted, Redis returns regions to the allocator; the allocator may **retain** pages for reuse because live objects still sit on those pages or returning pages to the OS is not yet favorable. This can be **memory fragmentation**, **unpurged free memory inside the allocator**, or **other overhead**, rather than necessarily a leak.

To handle this properly, answer sequentially:

1. How much data/overhead is Redis actually holding per `used_memory`?
2. How many **active pages** exceed what the allocator currently grants to objects?
3. How many allocator pages remain resident yet could be returned to the OS?
4. How much RSS belongs to stack, program code, libraries, buffers, or non-allocator components?
5. Are RDB/AOF forks, copy-on-write, replication backlog, client buffers, or container memory pressure occurring?
6. If it truly is **external fragmentation**, does the Redis build support **active defragmentation**; will enabling it improve RAM without hurting p99 latency?

This lesson dives into how to observe and decide, without assuming every high RSS/`used_memory` ratio needs "memory compaction".

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish logical data, allocations, resident memory, and OS RAM limits.
2. Explain **internal** and **external fragmentation** in Redis's allocator.
3. State the roles of jemalloc, size classes, arenas, pages, and allocator caches at an operational level.
4. Read `used_memory`, `used_memory_rss`, `used_memory_peak`, `mem_allocator`, and `maxmemory`.
5. Interpret `allocator_allocated`, `allocator_active`, and `allocator_resident` along with the three ratio/byte groups.
6. Know why `mem_fragmentation_ratio` is **not** the sole direct measure of allocator fragmentation.
7. Use `MEMORY STATS`, `MEMORY DOCTOR`, `MEMORY USAGE`, and `MEMORY MALLOC-STATS` appropriately.
8. Distinguish **active defragmentation** from `MEMORY PURGE` and eviction.
9. Verify whether a Redis build supports active defrag and understand its threshold/CPU configs.
10. Design a rollout to toggle `activedefrag` with observability and rollback thresholds.
11. Understand relationships among key deletion, TTL, lazy freeing, RDB/AOF forks, and copy-on-write.
12. Estimate headroom for containers, Linux hosts, and Redis Cluster/replicas.
13. Use Java Jedis to read memory metrics and classify rather than reacting to a single ratio.
14. Run safe labs without using production-destructive commands to induce fragmentation.
15. Write checklists for monitoring, incidents, and pre-optimization checks.

## 2. The Big Picture: Data, Allocator, RSS, and Machine Limits

Redis manages multiple layers of memory:

```mermaid
flowchart TB
    A["Application: keys, values, TTL, client buffers"] --> B["Redis objects and data structures"]
    B --> C["Allocator allocations: allocated bytes"]
    C --> D["Allocator active pages"]
    D --> E["Allocator resident pages"]
    E --> F["Process RSS seen by the OS"]
    F --> G["Host/container RAM and headroom"]
    H["RDB/AOF fork, COW, system buffers, code/stack"] --> G
```

These quantities do not mean the same thing:

| Layer | Question | Example metrics |
| --- | --- | --- |
| Payload/keyspace | How many keys and data structures exist? | `DBSIZE`, `INFO keyspace` |
| Redis allocator demand | How many bytes is Redis allocating? | `used_memory`, `allocator_allocated` |
| Allocator active pages | How many active pages does the allocator keep for current allocations? | `allocator_active` |
| Allocator resident pages | How much allocator memory remains resident? | `allocator_resident` |
| Whole Redis process resident | How much resident RAM does the OS see the Redis process using? | `used_memory_rss` |
| Redis logical limit | Eviction/OOM threshold on Redis memory accounting | `maxmemory`, `maxmemory_policy` |
| Physical limit | RAM/cgroup limit enforced by the OS | Host/container memory metrics |

**Important:** `maxmemory` is not a hard cap on **RSS of the entire process/host**, especially with fragmentation, client/replication buffers, or RDB/AOF child processes. Set `maxmemory` **significantly below** the physical memory limit based on workload and observed overheads.

### 2.1. Why Does Memory Not Drop Right After DEL?

Suppose an allocator page contains objects A, B, C, and D. Redis deletes B, while A/C/D remain alive. The allocator can reuse B's slot for future allocations, yet **cannot return the whole page** to the OS just because B vanished.

```text
RAM page before delete:
+--------------------------+
|  A  |  B  |   C   |  D   |
+--------------------------+

RAM page after deleting B:
+--------------------------+
|  A  |free |   C   |  D   |
+--------------------------+

=> Redis no longer uses B; allocator has space to reuse.
=> Page still holds A/C/D, so RSS may not drop.
```

This is normal memory management behavior, not proof of a leak by itself.

## 3. What Is Memory Fragmentation?

Fragmentation happens when allocation layouts cause physical memory needed to exceed the memory the application can actively utilize.

### 3.1. Internal Fragmentation: Waste Inside a Block

Allocators typically group allocation sizes into **size classes**. An object needing 70 bytes may be placed into a slightly larger block depending on the allocator and alignment; the difference is **internal fragmentation**.

Example:

```text
Object needs 70 B
Allocator grants 80 B block
Waste inside block = 10 B (illustrative)
```

This is purely explanatory, **not a claim that jemalloc always allocates 80 B for a 70 B request**. Size classes vary by build/architecture. `allocator_allocated` may already incorporate internal waste at the allocator level; do not take the RSS/`used_memory` ratio to isolate per-block internals.

### 3.2. External Fragmentation: Gaps Between Live Allocations

When keys of varying sizes are deleted/modified continuously, active pages accumulate free holes interspersed with live objects. Those holes may not coalesce into full pages returnable to the OS.

```text
Page 1: [LIVE] [free] [LIVE] [free]
Page 2: [free] [LIVE] [free] [LIVE]
Page 3: [LIVE] [free] [LIVE] [free]

Total free bytes can be quite large,
yet no whole page is easily returnable to the OS.
```

**`allocator_frag_ratio` and `allocator_frag_bytes`** measure **external fragmentation** much more closely than the broad `mem_fragmentation_ratio`.

### 3.3. Churn Increases Fragmentation Risk

Workloads prone to churn:

- Creating and deleting many small keys within the same minute.
- String values frequently changing size.
- Hashes/Sets/Sorted Sets having uneven-sized elements added and deleted.
- Streams with continuous retention/trimming.
- Short-TTL sessions with waves of expiration and recreation.
- LRU/LFU caches with heavy evictions.
- Keys switching between compact encodings and large structures.
- Traffic spiking sharply and then dropping steeply after peak.

**Not** all churn creates severe fragmentation; allocators often reuse chunks efficiently, and actual workload characteristics determine the outcome.

## 4. Allocators: jemalloc, libc malloc, and Deployment Environments

Redis allocates memory through an allocator such as **jemalloc**, **libc malloc**, or another allocator chosen at build time.

`jemalloc` is commonly used by Redis on Linux for its allocation management and detailed statistics. Redis also features **active defragmentation** leveraging APIs/capabilities specific to **jemalloc bundled/built with Redis**.

Observation command:

```redis
INFO memory
```

Look for the field:

```text
mem_allocator:jemalloc-...
```

Exact values depend on binary, version, and environment. Do not assert "every Linux Redis uses jemalloc" — custom builds or Redis-compatible servers may differ.

### 4.1. Why Does the Allocator Usually Not Return All RAM?

Allocators want to quickly reuse recently freed blocks; returning pages to the OS has overhead, and not every page can be returned while live objects remain.

This produces three distinct phenomena:
1. **Free chunks inside active pages:** external fragmentation.
2. **Pages kept resident by the allocator yet inactive:** memory that can potentially be purged/returned.
3. **RSS outside the allocator:** code, libraries, stacks, and process components.

Each requires different diagnostics and remedies.

### 4.2. Is jemalloc a Redis-Patched Version?

For self-built Redis Open Source, active defrag requires Redis to be compiled with a **jemalloc supported by Redis for defragmentation** (per Redis config docs). Seeing `mem_allocator:jemalloc...` is a useful hint, yet still verify config commands on the exact binary; do not assume every jemalloc/binary build is compatible.

### 4.3. The Allocator Does Not Alter Database Semantics

Active defrag only relocates/reallocates memory regions to cut waste; by contract, it **does not change keys/values, TTLs, data types, or Stream contents**. If native scripts/modules hold raw pointers into Redis internal structures improperly, modules must follow Redis API/ABI rules and never rely on immutable object addresses.

## 5. INFO memory: Fields to Read Before Deciding

```redis
INFO memory
```

Commonly useful fields:

| Field | Meaning | Common misinterpretation |
| --- | --- | --- |
| `used_memory` | Bytes allocated by Redis via the allocator | Not the real RAM needed by the OS |
| `used_memory_human` | Human-readable form of `used_memory` | Rounded; do not use for exact calculations |
| `used_memory_rss` | Resident set size of the Redis process per OS | Not purely fragmentation |
| `used_memory_peak` | Peak allocated memory of the process | Not necessarily exact container RSS peak |
| `used_memory_overhead` | Redis data/structure management overhead | Not all RSS overhead |
| `used_memory_dataset` | Dataset share as calculated by Redis | Not RDB disk size |
| `maxmemory` | Memory accounting limit for eviction/OOM | Not cgroup memory limit |
| `maxmemory_policy` | Eviction policy or `noeviction` | Does not reduce allocator fragmentation directly |
| `mem_allocator` | Allocator built with Redis | Does not prove active defrag is enabled |
| `mem_fragmentation_ratio` | `used_memory_rss / used_memory` | Not a true external-fragmentation ratio |
| `mem_fragmentation_bytes` | Difference `used_memory_rss − used_memory` | Includes non-allocator overhead |
| `allocator_allocated` | Bytes allocated by the allocator | Usually close to `used_memory` |
| `allocator_active` | Allocator's active pages | Can exceed `allocated` due to external frag |
| `allocator_resident` | Allocator pages still resident | Can exceed `active` due to unpurged pages |
| `allocator_frag_ratio` | `active / allocated` | Closer measure of external fragmentation |
| `allocator_frag_bytes` | `active − allocated` | Must inspect absolute amount |
| `allocator_rss_ratio` | `resident / active` | Often reflects pages returnable to the OS |
| `allocator_rss_bytes` | `resident − active` | Not necessarily all purgeable immediately |
| `rss_overhead_ratio` | `process RSS / allocator resident` | Not necessarily caused by the allocator |
| `rss_overhead_bytes` | `process RSS − allocator resident` | Program code, stacks, libraries... |
| `active_defrag_running` | CPU effort level active defrag is attempting | Does not automatically equal actual process CPU% |
| `mem_not_counted_for_evict` | Certain buffer memory excluded from eviction | Cannot be omitted from RAM sizing |

**Some Redis versions/allocators/managed editions may omit certain fields.** Monitoring parsers must tolerate missing fields and explicitly record missing data instead of defaulting to 0 and drawing false conclusions.

## 6. Splitting RSS into Three Gaps

Three useful allocator tiers:

```text
allocator_allocated
        |
        | + allocator_frag_bytes
        v
allocator_active
        |
        | + allocator_rss_bytes
        v
allocator_resident
        |
        | + rss_overhead_bytes
        v
used_memory_rss
```

In typical cases, approximate relationships hold:

```text
allocator_frag_ratio = allocator_active / allocator_allocated
allocator_frag_bytes = allocator_active - allocator_allocated

allocator_rss_ratio  = allocator_resident / allocator_active
allocator_rss_bytes  = allocator_resident - allocator_active

rss_overhead_ratio   = used_memory_rss / allocator_resident
rss_overhead_bytes   = used_memory_rss - allocator_resident

mem_fragmentation_ratio = used_memory_rss / used_memory
mem_fragmentation_bytes = used_memory_rss - used_memory
```

Because `allocator_allocated` is usually close to `used_memory`, the sum of the three gaps (frag, allocator RSS, RSS overhead) typically **accounts for most** of the RSS/`used_memory` difference. Do not force exact equality across every allocator, version, sampling instant, or unusual swap/OS accounting case.

### 6.1. "Allocator frag" vs. "Allocator RSS"

- `allocator_frag_bytes`: gap between **active** pages and **in-use** allocations. This is the primary target of active defrag.
- `allocator_rss_bytes`: gap between **resident** pages and **active** pages. This is where purging pages back to the OS can help.
- `rss_overhead_bytes`: **process** resident regions not covered by allocator stats.

If the issue is mainly `allocator_rss_bytes`, enabling active defrag alone may miss the target. If the issue is mainly `rss_overhead_bytes`, definitely do not call it jemalloc external fragmentation.

## 7. Numerical Examples: Same High RSS, Different Causes

Values below are **illustrative**, not measurements from a real Redis instance.

### 7.1. Case A: Prominent External Fragmentation

| Metric | Value |
| --- | ---: |
| `used_memory` | 4.0 GiB |
| `allocator_allocated` | 4.0 GiB |
| `allocator_active` | 5.4 GiB |
| `allocator_resident` | 5.6 GiB |
| `used_memory_rss` | 5.8 GiB |

Inferred:
- `allocator_frag_ratio = 5.4 / 4.0 = 1.35`, **1.4 GiB** excess in active pages.
- `allocator_rss_ratio = 5.6 / 5.4 ≈ 1.037`, retained pages outside active are small.
- `mem_fragmentation_ratio = 5.8 / 4.0 = 1.45`.

Here **active defragmentation may be worth trying** if the build supports it and CPU/p99 budgets allow. That does not mean "enabling it guarantees reclaiming 1.4 GiB", because allocation layouts and workload continue evolving.

### 7.2. Case B: Pages Not Yet Returned to OS

| Metric | Value |
| --- | ---: |
| `used_memory` | 4.0 GiB |
| `allocator_allocated` | 4.0 GiB |
| `allocator_active` | 4.2 GiB |
| `allocator_resident` | 6.1 GiB |
| `used_memory_rss` | 6.3 GiB |

Ratios:
- `allocator_frag_ratio = 4.2 / 4.0 = 1.05`: external fragmentation is low.
- `allocator_rss_ratio = 6.1 / 4.2 ≈ 1.45`: retained allocator RSS is substantial.
- `mem_fragmentation_ratio = 6.3 / 4.0 = 1.575`: looks very high.

This is **not a good reason to immediately turn on active defrag**; examine jemalloc purge/background reclaim, peak history, memory reuse potential, and `MEMORY PURGE` in a lab/appropriate maintenance window.

### 7.3. Case C: Very Small Dataset

Redis uses 8 MiB, RSS is 25 MiB, so `mem_fragmentation_ratio≈3.125`. The gap of just 17 MiB can come mainly from process startup, code, stacks, or libraries. Flagging "critical fragmentation" just because ratio > 3 creates false alerts.

### 7.4. Lesson from the Three Examples

**Look at both bytes and ratios**, together with baseline size, peak, and trends across samples. Never set a rigid threshold like `mem_fragmentation_ratio > 1.5` for all Redis instances.

## 8. MEMORY STATS: Analyzing Structure by Tier

```redis
MEMORY STATS
```

The command returns extensive details (in RESP2 usually a name–value list, in RESP3 possibly a map) such as:

- `peak.allocated`: Redis's peak allocation.
- `total.allocated`: current bytes.
- `startup.allocated`: initial overhead.
- `overhead.total`: management/keyspace/buffer overhead.
- `dataset.bytes` and `dataset.percentage`.
- `keys.count` and `keys.bytes-per-key`.
- `allocator.allocated` / `allocator.active` / `allocator.resident`.
- `allocator-fragmentation.ratio` and `allocator-fragmentation.bytes`.
- `allocator-rss.ratio` / `allocator-rss.bytes`.
- `rss-overhead.ratio` / `rss-overhead.bytes`.
- `fragmentation` / `fragmentation.bytes`.

This is a finer-grained snapshot than `INFO memory`, not a table telling you "which key caused how much external fragmentation".

### 8.1. Do Not Compare Differently Named Fields as Identical

For example:
- `dataset.bytes` does not equal `used_memory_rss`.
- `keys.bytes-per-key` is a dataset average, not what every small String costs.
- `allocator-fragmentation.bytes` does not equal `fragmentation.bytes`.
- `peak.allocated` does not equal host-wide RSS peak.

If a metric is absent on your current version, avoid substituting baseless guesses.

## 9. MEMORY USAGE, DOCTOR, MALLOC-STATS: Picking the Right Tool

```redis
MEMORY USAGE lab:memory:008:product
MEMORY STATS
MEMORY DOCTOR
MEMORY MALLOC-STATS
```

| Command | Question answered | Cost/notes |
| --- | --- | --- |
| `MEMORY USAGE key` | How many bytes do key/value and allocation overhead use? | Uses sampling on aggregates; not per-key RSS |
| `MEMORY USAGE key SAMPLES 0` | Estimate all nested elements | Can be expensive on very large Hashes/Sets/ZSets |
| `MEMORY STATS` | Instance-wide Redis allocation/overhead/allocator fragments | Field set varies by version |
| `MEMORY DOCTOR` | Heuristic report on memory issues | Does not replace measurements or diagnosis |
| `MEMORY MALLOC-STATS` | Detailed allocator statistics (jemalloc build) | Long output, can be slow, restricted in production |
| `MEMORY PURGE` | Requests allocator to return free pages to OS | Can be slow; does not defrag live objects |

### 9.1. MEMORY USAGE Cannot Pinpoint "Keys Causing Fragmentation"

`MEMORY USAGE` reports memory needed by the key per Redis allocations, including overhead, not "where RAM pages are shared with other keys". Deleting a large key does not guarantee returning that many bytes to the OS immediately.

The command accepts `SAMPLES`: defaults to sampling 5 nested values for aggregates; `SAMPLES 0` traverses all elements for a full estimate. **Do not run `SAMPLES 0` on multi-million-element structures during peak hours** just to find a few bytes of discrepancy.

### 9.2. MEMORY DOCTOR Is a Hint

`MEMORY DOCTOR` outputs heuristic diagnostics. It can warn about abnormal ratios, allocator peaks, or suggest actions. You still must check `INFO`, OS memory, COW, container limits, and workload to confirm root cause.

### 9.3. Managed Redis May Restrict Commands

Redis Cloud/Software have their own compatibility policies; do not assume `MEMORY STATS`, `MEMORY DOCTOR`, `MEMORY PURGE`, or `CONFIG SET activedefrag` are all allowed like self-managed Redis Open Source. Use provider metrics/control planes and guidance when commands are restricted.

## 10. What Is Active Defragmentation?

Redis supports **active defragmentation** (online defrag) starting in Redis Open Source 4.0 on builds with compatible jemalloc support. It is a mechanism allowing Redis to **move certain live allocations to better locations**, letting old pages become empty so the allocator can reclaim/reuse them more effectively.

```text
Before active defrag:
Page A: [LIVE1][free  ][LIVE2][free  ]
Page B: [free ][LIVE3][free ][LIVE4]

During process:
Redis inspects allocations and may relocate eligible objects
into regions that gradually free old pages from retention.

Once eligible:
Page A: [free ][free ][free ][free ] -> allocator can return to OS
Page B: [LIVE1][LIVE2][LIVE3][LIVE4]
```

This diagram is conceptual; the real algorithm depends on jemalloc APIs, size classes, pages/bins, and Redis data structures. There is no guarantee every key packs into a single ideal page.

### 10.1. "Active" Does Not Mean Zero-CPU Background Worker

Redis performs defrag work **incrementally with bounded effort** within server logic. This work uses CPU and can compete with command processing, raising p95/p99 latency if too aggressive. It is not a completely free operation or a separate Java garbage collector.

### 10.2. Defrag Preserves Data Logic, Yet Has Temporary Cost

The goal is **preserving data values** while relocating allocations. During moves/reallocations there is still CPU overhead, memory operations, and impacts on cache hierarchy/COW. RAM savings are not fixed and can shift as workload churn continues.

### 10.3. Does Not Automatically Run on Every Free Byte

Active defrag uses **waste thresholds in both bytes and percentage**, plus a CPU budget. A small-RAM instance or negligible fragmentation may never trigger it even with `activedefrag yes`.

## 11. Prerequisites for Enabling Active Defragmentation

Before considering enabling it, verify:

1. The Redis build is **Redis Open Source** or a documented product supporting the feature.
2. Compatible allocator, usually jemalloc supported by the Redis build.
3. Version/config provides `activedefrag` and accompanying parameters.
4. `allocator_frag_bytes` and `allocator_frag_ratio` show genuinely significant external fragmentation.
5. CPU and p99/latency budgets can spare effort for defrag.
6. Memory headroom is sufficient for background tasks, replication, and RDB/AOF.
7. A rollback plan exists if p99 climbs, CPU saturates, or memory fails to improve.

**Read-only** checks:

```redis
INFO server
INFO memory
CONFIG GET activedefrag
CONFIG GET active-defrag-*
```

`CONFIG GET active-defrag-*` is the pattern for Redis Open Source when ACL allows. If a version/edition omits an option, do not guess its default from another version's docs.

### 11.1. When Redis Lacks Required jemalloc Support

Running `CONFIG SET activedefrag yes` on an unsupported binary may return an error stating active defragmentation requires Redis compiled with a compatible **jemalloc**. Do not try to force it via arbitrary OS flags; options are using a supported build or optimizing workload/capacity and node replacement procedures.

### 11.2. Defaults Vary by Distribution

In official `redis.conf` files of some Redis OSS lines, `activedefrag no` is commented as **disabled by default**. However, across Redis Software/Cloud, custom builds, and different releases, never assert one universal default. **Always read the running config** and product release notes.

## 12. Directives Controlling Active Defrag

Example directives in supported Redis Open Source:

```conf
# Illustrative only — DO NOT apply these numbers to production config
activedefrag no
active-defrag-ignore-bytes 100mb
active-defrag-threshold-lower 10
active-defrag-threshold-upper 100
active-defrag-cycle-min 1
active-defrag-cycle-max 25
active-defrag-max-scan-fields 1000
```

| Parameter | Meaning | Trade-off |
| --- | --- | --- |
| `activedefrag` | Enable/disable active defragmentation | Raises CPU while running; can reduce external frag |
| `active-defrag-ignore-bytes` | Minimum wasted fragmentation before starting | Avoids running for a few negligible MiB |
| `active-defrag-threshold-lower` | External frag % threshold to start effort | Too low can trigger unnecessary activity |
| `active-defrag-threshold-upper` | External frag % mark using maximum effort | Should exceed lower |
| `active-defrag-cycle-min` | Minimum CPU effort when starting | Affects p99 even right at threshold |
| `active-defrag-cycle-max` | Maximum CPU effort when fragmentation is high | Too high can increase latency |
| `active-defrag-max-scan-fields` | Max large-structure elements processed per scan | Smooths defrag pauses/progress |

These values are **common examples from `redis.conf`**, not guaranteed defaults across every version/managed deployment. `active-defrag-threshold-lower 10` means **10%**, not a 10x ratio. `active-defrag-ignore-bytes 100mb` means roughly 100 MB of wasted fragmented memory, not "Redis only runs when total RAM > 100 MB".

### 12.1. Trigger Condition Combines Ratio and Absolute Bytes

Illustrative case:
- `allocator_frag_ratio` around `1.20` → external fragmentation ~20%.
- `allocator_frag_bytes` only 8 MiB.
- `active-defrag-ignore-bytes=100mb`.

Even though ratio > lower=10%, waste of 8 MiB misses the byte threshold; defrag may **not run**. This is intentional to avoid CPU overhead when the payoff is tiny.

### 12.2. Effort Scales with Fragmentation

When fragmentation sits near `threshold-lower`, Redis uses effort near `cycle-min`. As it climbs toward `threshold-upper`, effort can ramp up to `cycle-max`. This is a **target CPU budget/effort** for Redis internals, **not a cap on total container CPU** and not a guaranteed linear relationship with freed bytes.

### 12.3. Do Not Tune All Parameters at Once

If p99 degrades after enabling:
1. Check `active_defrag_running` and host CPU.
2. Check whether fragmentation actually decreased.
3. Lower effort or disable `activedefrag` per rollback.
4. Change only one main variable per phase to isolate cause and effect.
5. Re-evaluate during peak and off-peak hours.

## 13. What Do INFO stats and active_defrag_running Measure?

Per Redis `INFO`, related fields include:

```redis
INFO memory
INFO stats
```

| Field | How to read | Note |
| --- | --- | --- |
| `active_defrag_running` | CPU effort percentage Redis is targeting for active defrag, 0 when inactive | Not equal to exact process CPU |
| `active_defrag_hits` | Value reallocations performed by active defrag | May depend on version |
| `active_defrag_misses` | Reallocations skipped/unsuccessful | Not automatically a data error |
| `active_defrag_key_hits` | Keys defragmented | Not total keys in DB |
| `active_defrag_key_misses` | Keys skipped during processing | Does not mean "lost keys" |
| `total_active_defrag_time` | Cumulative time spent under triggered fragmentation conditions | Redis version dependent |
| `current_active_defrag_time` | Time elapsed since fragmentation last crossed threshold | Not remaining time |
| `allocator_frag_bytes` | External frag bytes | Target metric for checking effectiveness |
| `used_memory_rss` | Process resident bytes | Final target, lags behind OS reclaim |

Do not use `active_defrag_hits` rising as sole proof defrag is effective; inspect **RSS/allocator bytes, CPU, p99, and eviction rate** before and after.

### 13.1. Defrag Does Not Run Continuously at All Times

`activedefrag=yes` with `active_defrag_running=0` can be completely normal: fragmentation hasn't reached thresholds, no relocatable objects need moving, or the feature was idle at sampling time.

### 13.2. Slow Memory Reduction Does Not Mean a Bug

Even when `allocator_frag_bytes` drops, `used_memory_rss` may not drop right away due to unpurged allocator resident pages, system accounting, or other task pressure. Track trends over minutes/hours across metric layers.

## 14. MEMORY PURGE: Returning Free Pages, Not Compacting Live Objects

```redis
MEMORY PURGE
```

Redis describes this command as **asking the allocator to try to return reclaimable dirty pages**. It is usefully implemented when using **jemalloc**; on other allocators it can be a **no-op returning OK**.

### 14.1. Differences Between PURGE and Active Defrag

| Aspect | Active defrag | `MEMORY PURGE` |
| --- | --- | --- |
| Goal | Compact live allocations to reduce **external frag** | Return already-free pages in the allocator to the OS |
| Closest target metric | `allocator_frag_bytes` | `allocator_rss_bytes` / process RSS |
| Requirement | Redis build supporting jemalloc defrag | jemalloc purge implementation |
| Nature | Can run incrementally by threshold | Explicit command, can take time |
| Mutates keys? | Does not change data logic | No |
| Guarantees RSS drops by N bytes? | No | No |
| Replaces eviction? | No | No |

### 14.2. Why Can PURGE Return OK While RSS Does Not Change?

- No free pages eligible for reclaim exist.
- Pages still contain live objects.
- Allocator executes a no-op because build is not jemalloc.
- OS/allocator reclaims on its own schedule or metrics lag.
- High RSS sits outside the allocator and is not purgeable.

`MEMORY PURGE` **cannot reclaim RAM from keys in use**, does not fix application/Redis module leaks, and does not replace memory sizing.

### 14.3. Do Not Call PURGE from Request Paths

Time complexity scales with allocator memory and can be slow; this is an **administrative command**. Never call it from HTTP requests, cron jobs every few seconds, or whenever `mem_fragmentation_ratio > 1.2`.

If required on self-managed Redis OSS, run it in **lab/staging or an approved maintenance window**, measure command duration and p99, and keep a rollback strategy if latency spikes.

## 15. maxmemory and Eviction Are Completely Different from Fragmentation

Redis allows configuring:
- `maxmemory`: logical threshold used for admission/eviction/OOM.
- `maxmemory-policy`: picks keys to evict (such as `allkeys-lru`, `allkeys-lfu`, `volatile-ttl`) or `noeviction`.

**Eviction removes data from the keyspace** so Redis can keep allocating for writes within limits. **Active defrag changes memory placement of surviving objects**. The two goals are different.

### 15.1. Example: "Low used_memory Yet Host OOM"

```text
maxmemory = 6 GiB
used_memory = 5.2 GiB
used_memory_rss = 7.5 GiB
container limit = 7 GiB
```

Redis may **not have hit `maxmemory`**, yet the container is out of RAM and risks OOMKill under RSS/cgroup accounting. Enabling `allkeys-lru` won't necessarily fix it immediately because:
- Eviction triggers per applicable memory accounting, not total process RSS.
- Deleting keys can leave free chunks without returning pages to the OS.
- RDB/AOF forks, buffers, and OS overhead still remain.

Fixing it requires identifying the memory layer, adding headroom, bounding workload, and monitoring allocator/OS.

### 15.2. mem_not_counted_for_evict

Redis reports `mem_not_counted_for_evict` for areas like replication/AOF buffers excluded from eviction decisions, avoiding self-amplifying loops. **Never treat this region as costing zero physical RAM.**

### 15.3. Why Raising maxmemory Does Not Fix Fragmentation

Raising `maxmemory` lets Redis hold **more logical allocations**, yet does not coalesce fragmented allocator pages. When RSS is already near physical RAM, raising `maxmemory` can push the process into OOMKill.

## 16. DEL, UNLINK, TTL, and Lazy Freeing

`DEL` deletes keys and returns allocations to Redis/the allocator, where large structures can keep the main thread busy freeing memory. `UNLINK` detaches keys from the keyspace fast and lets most memory reclamation happen **asynchronously**.

```redis
DEL lab:memory:008:small
UNLINK lab:memory:008:large
INFO memory
```

### 16.1. UNLINK Does Not Lower RSS Immediately

There are two delays:
1. **Lazy free:** the worker thread has not finished freeing the object yet.
2. **Allocator/OS:** even after logical memory is freed, resident pages are not returned to the OS yet.

You can monitor:

```redis
INFO memory
INFO stats
```

Fields `lazyfree_pending_objects` and `lazyfreed_objects` help observe lazyfree. When pending is high, do not jump to conclude Redis "is not releasing RAM" while asynchronous cleanup is still running.

### 16.2. TTL Expiration and Eviction Also Create Churn

When many short-TTL keys expire simultaneously, Redis can free batches of differently sized allocations. That can generate external fragmentation, especially when live keys sit interleaved with deleted keys.

Spreading TTLs out can smooth workloads in some cache designs, though do not alter session/auth TTLs solely to reduce fragmentation if doing so breaks business semantics.

### 16.3. Do Not Delete Real Data to "Make Space"

Never run `FLUSHDB`, `FLUSHALL`, or mass-delete keys in production just to lower a ratio. It destroys data and can create even more churn while RSS still fails to drop right away.

## 17. Data Types and Encodings Affect Allocation Patterns

Redis optimizes memory through multiple encodings/representations. For example:
- Small Strings, integers, and large Strings allocate differently.
- Small Hashes can use compact encodings; large Hashes switch to hash tables.
- Sets, Sorted Sets, Lists, and Streams have internal structures with node/field metadata.
- Redis Streams with many entries/trims exhibit different churn than simple String caches.

When small data is stored as many individual keys, dictionary and key metadata overhead can exceed storing fields inside an appropriate Hash. However, do not cram everything into one giant Hash just to cut overhead:
- Overly large Hashes degrade update costs and operations.
- Key-level TTL does not directly equate to per-field TTL across all versions.
- One hot key can become a bottleneck.
- Encoding migration can temporarily spike memory/CPU.

### 17.1. MEMORY USAGE Measures Keys, OBJECT ENCODING Measures Representation

In a **lab**:

```redis
SET lab:memory:008:counter 12345
HSET lab:memory:008:profile a 1 b 2 c 3
MEMORY USAGE lab:memory:008:counter
MEMORY USAGE lab:memory:008:profile
OBJECT ENCODING lab:memory:008:profile
```

Byte counts/encodings vary by Redis version/build/architecture and config thresholds. Never hardcode one machine's measurements as a standard across all servers.

### 17.2. Splitting vs. Grouping Keys Is a Business Decision

Optimizing key design can shrink `used_memory` and overhead, yet **does not necessarily lower `allocator_frag_ratio` directly**. Evaluate update patterns, TTLs, required atomic commands, Redis Cluster hash slots, and Java access patterns together.

## 18. RDB/AOF Fork, Copy-on-Write, and Memory Fragmentation

Redis persistence `BGSAVE` and `BGREWRITEAOF` typically involve spawning a child process via `fork()`. After fork, parent and child can share memory pages until writes occur; **copy-on-write (COW)** preserves the old page version for the child.

```text
Before fork:
Parent -> Page A

After fork:
Parent ---+
          +--> Page A (shared)
Child  ---+

Parent modifies data on Page A:
Parent ------> Page A' (COW)
Child  ------> Page A  (for writing snapshot/rewrite)
```

### 18.1. Fragmentation and COW Are Two Different Overheads

- **External fragmentation:** waste inside allocator active pages.
- **COW:** memory pages copied due to parent writes while child uses the old image.
- **Parent RSS vs. Child RSS:** both processes can map the same physical pages, so **never naively sum both RSS values** as real RAM; use host/cgroup metrics, PSS/USS if needed.
- **Container memory:** needs headroom for child, buffers, and memory pressure.

COW is not a "memory leak". Active defrag can generate extra memory writes/reallocations and interact with forks; Redis version policies may throttle defrag activity while a child is running. Do not assume "enabling `activedefrag` guarantees `BGSAVE` runs concurrently as normal without extra RAM".

### 18.2. Metrics to Combine

```redis
INFO memory
INFO persistence
INFO stats
```

Monitor:
- `rdb_bgsave_in_progress`, `aof_rewrite_in_progress`.
- `rdb_last_cow_size`, `aof_last_cow_size` when supported by version.
- `latest_fork_usec` (fork duration).
- Redis/container peak RSS and OOM events.
- `allocator_frag_bytes`, `allocator_rss_bytes` before/after fork.
- p99 latency while the child process is active.

### 18.3. Transparent Huge Pages and Swapping

Per Redis Linux operational guides, Transparent Huge Pages (THP) can worsen latency/COW after fork. Swapping also causes latency spikes. When seeing high RSS or poor p99, check OS-level THP, page faults/swap I/O, and memory pressure before blaming only the allocator.

**Do not execute kernel sysctl/THP changes on production** based solely on this lesson; infrastructure changes must be validated by SREs on the exact OS/container.

## 19. Containers and Kubernetes: maxmemory Is Not the cgroup Limit

In Kubernetes, suppose the container memory limit is 8 GiB while Redis `maxmemory=7.8 GiB`. This config usually **lacks headroom** if Redis also has:
- allocator fragmentation/retained pages,
- server code/stack,
- replication backlog and client output buffers,
- AOF/RDB child/COW,
- transient operations and module memory.

If the cgroup hits its limit, the container can be **OOMKilled** even if Redis has not returned `OOM command not allowed` to clients.

### 19.1. Recommended Metric Stack to Monitor

| Layer | Metrics |
| --- | --- |
| Redis logical | `used_memory`, `maxmemory`, `used_memory_peak` |
| Allocator | `allocator_frag_bytes`, `allocator_rss_bytes` |
| Process | `used_memory_rss`, CPU, and page faults |
| Pod/container | Memory working set/usage, OOMKilled, limits/requests |
| Host | Free RAM, swap, page cache, THP/fork events |
| Persistence | COW bytes, child process duration |
| Application | Redis command latency, connection errors, cache hit/eviction |

### 19.2. Do Not Set Thresholds by a Fixed Percentage

Reasonable headroom depends on dataset, write churn, RDB/AOF strategy, replicas, client count, cgroup, and overhead. A safer strategy is to **measure real peaks** during load tests/chaos drills and set `maxmemory` so the host/container still has space for other RSS and COW.

### 19.3. When the Node Looks Fine Yet the Pod Gets OOMKilled

The host may still have free RAM while the container hits **its own cgroup limit**. Read cgroup metrics and Pod events, not just host `free -m`. Redis active defrag cannot fix all container OOM causes when workload/commands spike too quickly.

## 20. Replication and Redis Cluster: Managing Memory Per Node

In Redis Cluster, each primary/replica is a Redis process with its own:
- shard dataset,
- allocator,
- RSS/fragmentation,
- memory limit and eviction policy,
- client/replication buffers.

Do not sum `mem_fragmentation_ratio` across nodes and divide by node count to measure cluster fragmentation. For an overall picture, use **byte-weighted** totals, inspect each shard, and watch hot nodes especially.

### 20.1. Replicas Can Fragment Too

Replicas apply write streams, delete keys, and allocate memory; thus they develop their own fragmentation and allocator resident overhead. A primary with `allocator_frag_ratio=1.03` does not guarantee its replica is also 1.03.

### 20.2. Resharding Changes Memory Unevenly

During slot migration, source and destination temporarily both incur memory overhead for migration, buffers, and key movement. After slots leave the source, `used_memory` may drop while RSS does not drop right away. Do not conclude "resharding failed" just because source RSS stays high for a few minutes.

### 20.3. Failover and Role Changes

After promotion, a former replica becomes primary and its read/write workload shifts. Connections/TTL/eviction patterns also change, so per-node fragmentation can shift. Alert by **role and node identity**, not a single hardcoded address.

## 21. Java Jedis: Collecting Metrics Without Interfering with Redis

A Java service can read `INFO memory` and `INFO stats` from Redis. Example using `JedisPool` and standard Jedis APIs:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisMemoryProbe {
    private final JedisPool pool;

    public RedisMemoryProbe(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public Map<String, String> getMemoryInfo() {
        try (Jedis jedis = pool.getResource()) {
            return parseInfo(jedis.info("memory"));
        }
    }

    public Map<String, String> getDefragStats() {
        try (Jedis jedis = pool.getResource()) {
            return parseInfo(jedis.info("stats"));
        }
    }

    public static Map<String, String> parseInfo(String content) {
        Map<String, String> result = new HashMap<>();
        if (content == null) return result;
        for (String line : content.split("\\r?\\n")) {
            if (line.isEmpty() || line.charAt(0) == '#') continue;
            int pos = line.indexOf(':');
            if (pos < 0) continue;
            result.put(line.substring(0, pos).trim(),
                       line.substring(pos + 1).trim());
        }
        return result;
    }

    public static long requiredLong(Map<String, String> info, String field) {
        String value = info.get(field);
        if (value == null) {
            throw new IllegalStateException("Missing Redis metric: " + field);
        }
        return Long.parseLong(value);
    }
}
```

This code only **reads INFO**, without calling `CONFIG SET` or `MEMORY PURGE`. Depending on Jedis version, clients may have different `RedisClient`/`RedisClusterClient` APIs; verify dependencies in real deployments.

### 21.1. Computing Ratios Properly in Java

```java
var m = probe.getMemoryInfo();
long allocated = RedisMemoryProbe.requiredLong(m, "allocator_allocated");
long active = RedisMemoryProbe.requiredLong(m, "allocator_active");
long resident = RedisMemoryProbe.requiredLong(m, "allocator_resident");
long rss = RedisMemoryProbe.requiredLong(m, "used_memory_rss");

if (allocated <= 0 || active <= 0 || resident <= 0) {
    throw new IllegalStateException("Invalid allocator measurements");
}

double externalFragRatio = (double) active / allocated;
long externalFragBytes = active - allocated;
double retainedRatio = (double) resident / active;
long retainedBytes = resident - active;
double rssOverheadRatio = (double) rss / resident;

System.out.printf(
    "frag=%.2f, fragBytes=%d, retained=%.2f, retainedBytes=%d, rssOverhead=%.2f%n",
    externalFragRatio, externalFragBytes, retainedRatio, retainedBytes,
    rssOverheadRatio
);
```

**Note:** this snippet analyzes **a single INFO snapshot at one point in time**, not a full monitoring system. Metrics captured while Redis is actively allocating/freeing can fluctuate, so use time series and stable thresholds.

### 21.2. For Redis Cluster

In Cluster, each node has separate memory metrics. Do not call `INFO memory` once on a seed node and treat it as the whole cluster. Collect via connections to each authorized node or a cluster-aware scraping system.

### 21.3. Never Auto-"Fix" with CONFIG SET from an HTTP API

An HTTP API must not decide to run `CONFIG SET activedefrag yes` whenever one metric sample crosses a threshold. That requires administrative privileges, performance testing, and change control. Separate read-only observability accounts from accounts permitted to modify Redis config.

## 22. Safe Hands-On Practice — Observing Memory Only

**Condition:** Redis Open Source **dedicated to lab use** or an endpoint where you hold observation permission. On managed Redis, `MEMORY STATS`/`CONFIG GET` may be restricted; use only metrics permitted by the product.

### 22.1. Capture Baseline

```redis
PING
INFO server
INFO memory
INFO stats
MEMORY STATS
```

Record:
- `mem_allocator`, Redis version.
- `used_memory`, `used_memory_rss`, `used_memory_peak`.
- `allocator_allocated`, `allocator_active`, `allocator_resident`.
- `allocator_frag_bytes`, `allocator_rss_bytes`, `rss_overhead_bytes`.
- `active_defrag_running` and `active_defrag_hits` if present.

### 22.2. View Configuration Without Modifying

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET activedefrag
CONFIG GET active-defrag-*
```

If `NOPERM` is returned, note the permission restriction and stop this step. Do not request broad admin permissions just for lab exercises.

### 22.3. Create Several Small Keys in a Lab Namespace

```redis
SET lab:memory:008:product:1 keyboard
SET lab:memory:008:product:2 mouse
HSET lab:memory:008:profile:1 name demo age 25 role student
SADD lab:memory:008:tags red green blue
ZADD lab:memory:008:scores 10 user1 20 user2
EXPIRE lab:memory:008:product:1 600
```

Measure per key:

```redis
MEMORY USAGE lab:memory:008:product:1
MEMORY USAGE lab:memory:008:profile:1
OBJECT ENCODING lab:memory:008:profile:1
MEMORY STATS
```

Compare bytes per data type and total server memory. **Do not expect five keys to create enough fragmentation to trigger active defrag**; they merely demonstrate reading metrics and understanding allocator overhead.

### 22.4. Delete Only Lab Keys with UNLINK

```redis
UNLINK lab:memory:008:product:1
UNLINK lab:memory:008:product:2
UNLINK lab:memory:008:profile:1
UNLINK lab:memory:008:tags
UNLINK lab:memory:008:scores
```

Observe:

```redis
INFO memory
INFO stats
```

Ask:
- Did `used_memory` drop?
- Did `used_memory_rss` drop immediately?
- Did `allocator_frag_bytes` change?
- Is there any `lazyfree_pending_objects`?

**Note:** differences of a few KiB/MiB on a small Redis process can be dominated by noise and startup overhead; do not draw defrag conclusions from a single reading.

## 23. Extended Practice — Analyzing Churn on an Isolated Machine

Observing clear fragmentation requires a sufficiently large workload, repeated churn, and varied allocation distributions. However, **there is no need to create millions of keys** or push a lab Redis near OOM just to learn.

A bounded simulation on a **completely isolated lab Redis** can use a Bash loop:

```bash
# ONLY on a local LAB Redis; DO NOT run on production/shared instances.
# Limited to 200 small keys, without forcing high RAM usage.
for i in $(seq 1 200); do
  redis-cli -h 127.0.0.1 -p 6379 SET \
    "lab:memory:008:churn:$i" "payload-$i" >/dev/null
done

redis-cli -h 127.0.0.1 -p 6379 INFO memory

# Delete half the keys to create minor churn; fragmentation is not guaranteed to appear.
for i in $(seq 1 2 199); do
  redis-cli -h 127.0.0.1 -p 6379 UNLINK \
    "lab:memory:008:churn:$i" >/dev/null
done

redis-cli -h 127.0.0.1 -p 6379 INFO memory

# Clean up the remaining half.
for i in $(seq 2 2 200); do
  redis-cli -h 127.0.0.1 -p 6379 UNLINK \
    "lab:memory:008:churn:$i" >/dev/null
done
```

### 23.1. Why Might a Small Lab Not Change RSS?

- The Redis process has fixed startup memory.
- The allocator reuses small blocks very efficiently.
- Data may fit comfortably inside a handful of pages.
- `active-defrag-ignore-bytes` usually requires much larger waste.
- OS RSS metrics have fixed granularity/overhead.

Seeing "no significant change" is a **valid** outcome. Do not endlessly crank up key counts or accidentally run in production just to produce a pretty graph.

### 23.2. If a Real Benchmark Is Needed

Use staging with a representative dataset, RAM/cgroup limits, monitoring, deadline-bounded load tests, and rollback. Measure churn over hours; do not expect a few-hundred-key lab to mirror the allocator behavior of a tens-of-GiB service.

## 24. Testing Active Defrag on Staging — Controlled Runbook

This is a **reference operational procedure**, not commands required for the basic lab.

### 24.1. Pre-Change Verification

- Confirmed external fragmentation **via both `allocator_frag_bytes` and `allocator_frag_ratio`**.
- Verified the Redis Open Source build supports jemalloc defrag.
- Captured baselines over at least several workload cycles, including peak/off-peak.
- Established p95/p99 SLOs, CPU, RSS/heap, evictions, and memory headroom.
- Confirmed appropriate snapshots/backups and HA/failover strategy.
- Secured change approval and rollback plan.

### 24.2. Sample Change — Only on Authorized Staging

```redis
CONFIG GET activedefrag
CONFIG GET active-defrag-*
CONFIG SET activedefrag yes
```

If unsupported, Redis may return a jemalloc error; **stop**—never swap binaries/allocators on the fly in production.

After enabling, monitor:

```redis
INFO memory
INFO stats
```

Parameters `active-defrag-cycle-min`/`max` can be tuned **only after measuring**, and runtime changes may not survive restarts unless deployment configuration is updated too.

### 24.3. Rollback Conditions

Disable again on staging/production per change control if:
- Redis/API p99 exceeds budget.
- CPU saturation or timeouts rise.
- Fragmentation bytes fail to drop meaningfully after a sufficient workload duration.
- COW/RDB/AOF overhead rises unacceptably.
- Replica lag, client errors, or Cluster health deteriorate.

Rollback example:

```redis
CONFIG SET activedefrag no
```

Only valid if changed on an authorized instance with initial config logged. If cycle/threshold parameters were also changed, rollback must restore **all prior values** from the change record.

## 25. Collecting Time Series and Evaluating with Metrics

An experiment can have three phases:

| Phase | Configuration | Evidence to collect |
| --- | --- | --- |
| A — baseline | `activedefrag no` | Distribution of `allocator_frag_bytes`, RSS, and p99 under churn |
| B — controlled rollout | `activedefrag yes`, default effort | Fragmentation reduction rate, CPU, p99, RDB COW |
| C — tuning/rollback | Adjust one parameter or disable | Compare under equivalent workload |

### 25.1. KPIs to Avoid Mis-Optimization

1. **Allocator frag bytes/ratio**: did external frag truly improve?
2. **Allocator resident / RSS**: was OS RAM returned or only reused?
3. **Latency p95/p99/p999**: was request serving quality affected?
4. **CPU system/user** and event loop latency.
5. **Evictions/OOM/failed writes**: was real capacity risk reduced?
6. **Replica lag**, `latest_fork_usec`, and COW during BGSAVE.
7. **Cache hit rate** and request throughput: do not slow down the system just for a prettier RSS chart.

### 25.2. Do Not Compare Phases with Different Loads

If phase A ran during peak hours and phase B ran at night with light traffic, lower RSS/latency may come from workload rather than active defrag. Use canary/paired comparisons where possible, run long enough, and record key count, average object size, and write churn.

### 25.3. Alerts Should Not Rely on a Single Ratio

Example combined alert (illustrative):
- `allocator_frag_bytes > 512 MiB` **and** `allocator_frag_ratio > 1.25` for 20 minutes.
- Redis/container memory headroom drops sharply.
- API p99/CPU breaching SLO.

Thresholds **512 MiB, 1.25, and 20 minutes are hypothetical design examples**, not Redis rules. Base thresholds on real data, instance size, page size, churn, and error budgets.

## 26. Diagnostic Flowchart: Choosing the Right Action

```mermaid
flowchart TD
    A["High OS RSS or OOM risk"] --> B["Read INFO memory + MEMORY STATS"]
    B --> C{"used_memory growing with keys/data?"}
    C -->|Yes| D["Check key design, buffers, TTL, maxmemory/policy"]
    C -->|No| E{"allocator_frag_bytes large?"}
    E -->|Yes| F["Verify jemalloc defrag support"]
    F --> G["Test activedefrag on staging; measure CPU/p99/RSS"]
    E -->|No| H{"allocator_rss_bytes large?"}
    H -->|Yes| I["Check allocator purge/peak; controlled MEMORY PURGE"]
    H -->|No| J["Check rss_overhead, host/cgroup, fork/COW, swap"]
    D --> K["Monitor post-change and verify RPO/SLO"]
    G --> K
    I --> K
    J --> K
```

### 26.1. Step 0: Verify Process/Node

In Redis Cluster, a source node after resharding may have high RSS while target nodes already received the keys. Read `INFO memory` on **the affected node**, not on a proxy or random seed.

### 26.2. If Both used_memory and RSS Increase

Likely real data/buffer growth or a memory leak; check:
- Key count and sampled `MEMORY USAGE`.
- Client buffers, replicas, AOF/replication backlog.
- Module allocations or dataset.
- TTL/eviction policy, app rate, and data retention.

**Active defrag does not delete valid data**; if real data demand is growing, it does not replace capacity planning.

### 26.3. If allocator_active ≫ allocated

External frag is the prime suspect, qualifying for evaluating active defrag.

### 26.4. If allocator_resident ≫ active

Free memory remains in the allocator available for return/reuse; check purge/background jemalloc behavior and peaks. Enabling defrag will not necessarily speed up page return.

### 26.5. If RSS ≫ allocator_resident

Do not conclude jemalloc frag. Inspect process overhead, OS mappings, stacks/libraries, regions bypassing the Redis allocator, child/COW, or module bugs and container accounting.

## 27. Real-World Incident Scenarios

### 27.1. After a Sale Campaign, RSS Does Not Drop

- During sale: Redis allocated 12 GiB.
- After sale: Redis allocated dropped to 5 GiB.
- RSS stayed around 10 GiB.
- `allocator_frag_ratio` is only 1.05, `allocator_rss_ratio` is 1.7.

Assessment: active fragmentation is **small**; retained allocator pages after peak are the better explanation. Do not restart production right away. Measure memory reuse potential, consider controlled purge, or adjust capacity cycles.

### 27.2. High RSS with allocator_frag_ratio 1.45

- `allocator_allocated` 8 GiB.
- `allocator_active` 11.6 GiB.
- `allocator_resident` 12 GiB.
- Slow reads/writes during peak hours.

Assessment: substantial external frag; active defrag may be worth testing. Yet because p99 is already elevated, **test canary/staging with low effort** before enabling widely across all shards.

### 27.3. OOMKill Right During BGSAVE

- `used_memory=7 GiB`, `used_memory_rss=8.5 GiB`.
- Container limit 9 GiB.
- BGSAVE fork triggers COW and memory spike.
- Pod gets OOMKilled.

Assessment: insufficient headroom for persistence/fragmentation/churn. Turning on defrag alone after the incident is unlikely to cure the root cause; measure peak COW, memory limit, workload, and persistence configuration.

### 27.4. MEMORY PURGE Returns OK Yet RSS Stays High

If `allocator_frag_bytes` is high and `allocator_rss_bytes` is low, pages are **active** and hold live objects; PURGE cannot relocate objects to empty pages. Active defrag is the more fitting candidate if supported by the build.

### 27.5. Redis Has Ratio 2.8 Yet Only Uses 5 MiB

RSS of 14 MiB with 9 MiB startup overhead can be completely normal. Never escalate a P1 alert on a tiny test Redis process just because the ratio looks large; use byte thresholds and real impact.

## 28. Common Pitfalls

| Pitfall | Consequence | Accurate understanding |
| --- | --- | --- |
| `mem_fragmentation_ratio > 1.5` definitely means fragmentation | False positive on peaks/overhead | Inspect `allocator_frag` + RSS layers |
| RSS larger than `used_memory` is a leak | Pointless restarts/deletions | Allocator keeps pages for reuse |
| `allocator_frag_ratio` is the same metric as `allocator_rss_ratio` | Wrong tuning target | Active pages vs. resident pages |
| `maxmemory` is a hard RSS cap | Container OOMKilled | Headroom is required |
| Raising `maxmemory` cures fragmentation | Increases RAM risk | Reduce frag/retained pages or scale |
| `MEMORY PURGE` compacts all live objects | Fails to resolve external frag | PURGE only affects reclaimable pages |
| `MEMORY PURGE OK` means RAM definitely dropped | Wrong reporting | May be NOOP/no freeable pages |
| `activedefrag yes` is a free background task | p99 degrades | Carries CPU effort and latency trade-offs |
| Enabling defrag when wasted bytes are tiny | Overhead > benefit | Requires both byte and ratio thresholds |
| `active_defrag_running=0` means the feature is broken | False alert | Thresholds may simply not be met |
| Deleting keys drops RSS immediately | Blames Redis for bugs | Look at lazyfree + allocator reuse |
| Running `UNLINK` and reading RSS right away | Unstable measurement | Wait for pending free and inspect time series |
| Running `MEMORY USAGE ... SAMPLES 0` on giant Hashes | Slows main thread | Use controlled sampling |
| Enabling defrag on a `libc malloc` build | Command errors | Verify jemalloc support |
| Summing parent+child RSS after fork as independent RAM | Overestimates RAM | Check cgroup/PSS/COW |
| All Cluster nodes share the same fragmentation | Misses hot shards | Measure per node |
| Comparing one p99 before/after under different loads | False performance conclusions | Benchmark equivalent workloads |
| Redis Cloud always permits `CONFIG SET` | Permission/unsupported errors | Use provider control plane |
| `FLUSHALL` to "reduce fragmentation" | Data loss | Never delete real data to treat frag |
| Adding replicas fixes primary fragmentation | Still wastes RAM | Replicas allocate their own memory |
| THP/swap are purely allocator problems | Misses OS root cause | Inspect kernel/host metrics |

## 29. Self-Check Questions

**Question 1.** Why can `used_memory` drop after `DEL` while `used_memory_rss` remains high?

**Question 2.** How does internal fragmentation differ from external fragmentation?

**Question 3.** What do `allocator_allocated`, `allocator_active`, and `allocator_resident` measure respectively?

**Question 4.** If `allocator_frag_ratio=1.30` while `allocator_rss_ratio=1.02`, what is likely the main issue?

**Question 5.** If `allocator_frag_ratio=1.03` while `allocator_rss_ratio=1.50`, is enabling active defrag the best first choice?

**Question 6.** Is `mem_fragmentation_ratio=2.0` on a Redis using just 10 MiB immediately alarming?

**Question 7.** Does `MEMORY USAGE key` measure a key's exact private physical RSS?

**Question 8.** What can `SAMPLES 0` cause on a very large Hash?

**Question 9.** What does `MEMORY PURGE` do? Does it move live objects onto other pages?

**Question 10.** Why can `MEMORY PURGE` return OK while RSS does not change?

**Question 11.** What kind of allocator/build does active defragmentation require?

**Question 12.** Which two conditions do `active-defrag-ignore-bytes` and `active-defrag-threshold-lower` address?

**Question 13.** Does `active-defrag-cycle-max` mean Redis always uses strictly N% of total container CPU?

**Question 14.** Why can `active_defrag_running=0` even when `activedefrag=yes` be normal?

**Question 15.** How do eviction and active defrag differ in goals and affected data?

**Question 16.** Is Redis `maxmemory=7.8GiB` inside an 8GiB-limited container safe? Why?

**Question 17.** Why can an RDB/AOF fork raise cgroup memory even when `used_memory` barely changes?

**Question 18.** Does `UNLINK` synchronously return all memory to the OS the instant the command returns?

**Question 19.** During Cluster resharding, why might source shard RSS not drop right after keys leave?

**Question 20.** Why should `FLUSHALL`/restarting production not be the default fragmentation fix?

**Question 21.** Why might Redis Cloud/Software not support certain `MEMORY`/`CONFIG SET` commands?

**Question 22.** When choosing to enable active defrag, name at least three metrics/indicators besides frag ratio to monitor.

**Question 23.** If RSS is high with large `rss_overhead_bytes` yet low `allocator_frag_bytes`, where should you investigate?

**Question 24.** Why is creating millions of keys in a lab unnecessary just to observe fragmentation?

### Suggested Answers

1. Redis returns allocations to the allocator, which may retain pages for reuse or cannot return them while live objects remain.
2. Internal is waste inside allocated blocks; external is gaps between live allocations within active pages.
3. Allocated bytes; active pages; pages the allocator still keeps resident.
4. External fragmentation inside active pages is the primary candidate.
5. Not necessarily; retained pages are high—examine purge/allocator lifecycle.
6. No; check absolute bytes, startup overhead, and actual impact.
7. No; it measures estimated Redis allocations for key/value and overhead, not isolated RSS.
8. Traverses many elements, increasing latency.
9. Attempts to return free allocator pages to the OS; does not compact live objects.
10. No reclaimable pages, no-op, or RSS sits outside the allocator.
11. A Redis build with jemalloc supporting active defrag.
12. Minimum wasted byte threshold and external frag percentage threshold.
13. No; it is defrag's effort setting, not a hard cap across total CPU.
14. Thresholds not exceeded or no useful defrag work needed.
15. Eviction removes keys/data; defrag relocates live allocations without changing logical data.
16. Usually lacks headroom for RSS, allocator overhead, buffers, and COW.
17. Copy-on-write, child process, and auxiliary allocations.
18. No; lazyfree runs asynchronously, followed separately by allocator/OS reclamation.
19. Allocator keeps pages for reuse, and migration buffers and overhead may remain.
20. Destroys data/causes downtime, does not guarantee fixing root cause, and violates RPO.
21. Managed products have different ACLs/control planes/implementations and compatibility rules.
22. `allocator_frag_bytes`, process RSS, CPU, p99, COW, latency/errors.
23. Process/OS overhead, thread stacks/libraries, COW/host/container, and modules.
24. Memory/CPU/production risks; small labs suffice for reading metrics, while large benchmarks belong on staging.

## 30. Pre-Optimization Checklist for Production

| Item | Required condition | Evidence |
| --- | --- | --- |
| Right node | Redis node/Cluster shard with high RSS identified | Node ID and `INFO memory` |
| Allocator | Confirmed jemalloc and build supporting defrag | `mem_allocator`, build info |
| Baseline | Data across multiple peak/off-peak cycles | Time-series metrics |
| Root cause split | Separated frag, retained pages, RSS overhead | `MEMORY STATS` |
| Scale | Inspected both ratio **and** bytes | `allocator_frag_bytes` |
| Headroom | RSS/cgroup has margin for buffers and COW | Host/container metrics |
| Policy | `maxmemory`/eviction not confused with RSS cap | Config review |
| Persistence | BGSAVE/BGREWRITEAOF/COW accounted for | `INFO persistence` |
| Performance | p95/p99/CPU baseline and rollback thresholds | Load test |
| Feature support | `activedefrag`/jemalloc compatible with Redis version | Staging config test |
| Tuning | Change only one parameter at a time | Change record |
| Observability | Tracking `active_defrag_running`, hits, frag bytes | Dashboard |
| Memory purge | If needed, run controlled only, never on request path | Change approval |
| Cluster | Measured each primary/replica, including hot shards | Per-node reports |
| Data security | ACL restricts admin commands, no sensitive keys logged | Security review |
| Container | cgroup OOMKill and peak RSS monitored | Kubernetes metrics |
| Recovery | Not relying on restarts as a "quick fix" ignoring RPO | Backup/restore drill |
| Rollback | Able to disable defrag/revert to old config | Tested plan |
| Acceptance | RSS or allocator frag dropped while SLOs still pass | Before/after report |

## References

- [Redis INFO — used_memory, RSS, allocator fragmentation, active defrag fields](https://redis.io/docs/latest/commands/info/)
- [Redis MEMORY STATS — allocator details and dataset breakdown](https://redis.io/docs/latest/commands/memory-stats/)
- [Redis MEMORY USAGE — estimating bytes per key and SAMPLES](https://redis.io/docs/latest/commands/memory-usage/)
- [Redis MEMORY DOCTOR — heuristic diagnostics](https://redis.io/docs/latest/commands/memory-doctor/)
- [Redis MEMORY MALLOC-STATS — allocator statistics](https://redis.io/docs/latest/commands/memory-malloc-stats/)
- [Redis MEMORY PURGE — asking jemalloc to return free pages](https://redis.io/docs/latest/commands/memory-purge/)
- [Redis memory optimization — allocation, fragmentation, and peak RSS](https://redis.io/docs/latest/management/optimization/memory-optimization/)
- [Redis key eviction — maxmemory, eviction policies, and memory budget](https://redis.io/docs/latest/develop/reference/eviction/)
- [Redis CONFIG GET — reading active configuration](https://redis.io/docs/latest/commands/config-get/)
- [Redis CONFIG SET — controlled runtime changes](https://redis.io/docs/latest/commands/config-set/)
- [Redis latency diagnosis — fork, THP, swap, and CPU latency](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [Redis persistence — RDB/AOF, fork, and copy-on-write](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis UNLINK — asynchronous key freeing](https://redis.io/docs/latest/commands/unlink/)
- [Redis OBJECT ENCODING — key representations](https://redis.io/docs/latest/commands/object-encoding/)
- [Redis Cluster specification — sharding and replication](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Jedis — Java client and connection management](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis configuration reference — active defragmentation and jemalloc](https://github.com/redis/redis/blob/unstable/redis.conf)

**Remember:** `used_memory`, `allocator_active`, `allocator_resident`, and `used_memory_rss` describe **different RAM layers**. High `mem_fragmentation_ratio` alone is insufficient to conclude external fragmentation; inspect `allocator_frag_ratio`/`allocator_frag_bytes`, `allocator_rss_bytes`, RSS overhead, peak memory, and container/host metrics. **Active defragmentation** leverages jemalloc to relocate live allocations and reduce external fragmentation, yet consumes CPU and can affect latency. `MEMORY PURGE` only asks to return free allocator pages, while **eviction/key deletion** alters data without forcing the OS to reclaim RAM right away. A sound solution **diagnoses the right layer, evaluates with both bytes and ratios, budgets memory headroom/COW, measures p99, tests on staging with rollback, and manages per Redis node**.
