# Sizing Memory by Working Set and Headroom

A cache can achieve a 99% hit rate in testing and then suffer constant evictions in production, even when total key count barely changes. The root cause is rarely a slightly mis-tuned TTL; rather, memory was sized around the **entire dataset**, a **naive average size**, or a **quiet-hour key count**, instead of the **dataset actually needed in memory to serve traffic** plus **headroom for variance and failures**.

For instance, a catalog service holds 10 million products in PostgreSQL, yet users repeatedly read only a few hundred thousand products during peak hours. Putting all 10 million products into Redis is unnecessary. Conversely, if 500,000 hot keys have a heavy size tail, key count alone cannot tell you how many GiB are required. When Redis reshards, fails over a primary, or fresh application JVMs boot Caffeine, memory and load demand can spike even when daily averages look low.

This lesson belongs to the **Performance and Cost** chapter of the **DATA_CACHING** module. You will learn to measure the **working set**, budget **Caffeine L1 / Redis L2**, account for replicas in distributed caches, reserve headroom for **eviction, fragmentation, replication, fork/copy-on-write, failover, scale-out, old key versions, and growth**, and validate via hit-rate curves, canaries, and stress tests. The goal is **reducing latency and origin load** while controlling **correctness, freshness, and capacity**, never optimizing memory at the expense of untrustworthy data.

## 1. Why "How Many Keys?" Is Not a Capacity Answer

Compare three scenarios:

```text
A. 1,000,000 keys × 300 bytes/value
B. 1,000,000 keys × 10 KiB/value
C.   100,000 keys × 500 KiB/value
```

Raw payload alone is roughly:

- A: ~**286 MiB**, before keys and overhead.
- B: ~**9.54 GiB**, before keys and overhead.
- C: ~**47.68 GiB**, before keys and overhead.

The same one million keys can vary in memory cost by orders of magnitude. Even 100,000 keys can be far costlier.

Beyond size, ask **how many keys are actually re-read before expiring or evicting**. A 20 MiB report loaded once may not belong in Redis, whereas a 2 KiB config read thousands of times per second clearly earns its spot.

Three starting questions:

1. **Which dataset must reside in cache concurrently to meet target hit rate and latency?**
2. **How many bytes does each key consume in that specific cache tier?**
3. **Beyond steady-state working memory, what spikes and variances require headroom?**

Answering the third question is what most teams miss when picking Redis `maxmemory` or Caffeine `maximumWeight`.

## 2. Defining the Working Set by Re-Access Behavior

The **working set** is the subset of data accessed frequently and closely enough in time to warrant retention in a cache tier for a **defined time window and performance target**.

It is **not synonymous** with:

- Total rows in the database.
- Total keys ever created in Redis.
- Unique keys touched by users over an entire month.
- Entries present right after cache warm-up.
- The **cluster-wide** hottest keys when budgeting **L1 for a single JVM**.

The working set depends on **observation window, TTL, reuse rate, access patterns, admission policy, and eviction policy**.

### Two Different Working Sets for L1 and L2

Suppose 20 API instances receive 10,000 GET/s total:

```text
L1 Caffeine:
  needs keys re-read on the SAME JVM before expiration

L2 Redis:
  needs keys re-read across the ENTIRE cluster, even from other JVMs
```

A key receiving 20 GETs/minute cluster-wide where each GET lands on a different JVM gains **little from L1**, whereas Redis L2 still prevents repeated DB queries.

**Never take the cluster-wide working set and blindly multiply it as every JVM's L1 working set.** Measure per-instance locality to see how many L1 copies actually pay off.

## 3. Choose the Measurement Window and Target Hit Rate

Peak-hour working sets look vastly different from 3 a.m. traffic. Your measurement window should capture:

- The interval within which users typically **re-access the same key**.
- Expected TTL/refresh cycles and invalidation cadence.
- Daily/weekly traffic cycles, flash sales, and batch jobs.
- Instance count changes from autoscaling.
- Cold starts after deployments or failovers.

For example:

| Measurement Window | What Usually Surfaces | Significance |
| --- | --- | --- |
| 1 minute | Hot keys and micro-bursts | Evaluates peak load, cache stampedes |
| 15 minutes | Keys re-accessed within a short session | Estimates locality for many endpoints |
| 1 hour | Activity cycles and longer TTLs | Evaluates retention/hit rate |
| 24 hours | Daily cycles, reports, multi-timezone users | Identifies growth/load skew |
| 7 days | Weekday vs. weekend swings | Informs reserves and capacity reviews |

**Counting unique keys over 15 minutes does not equal the keys held concurrently in cache.** With a 30-second TTL, keys touched early in the window expired long ago. Better yet, replay *read traces* through a cache simulator with real TTL/admission/eviction, or measure the **resident working set** over sliding intervals matching target retention.

### Measurable Targets

Instead of "as many keys as possible," define:

> The `productSummary` region must achieve at least 95% valid cache hits at peak while Redis stays within its memory budget, DB QPS stays below the safe threshold, and product updates appear within the published freshness SLA.

A cache hit that is expired or cross-tenant **does not count as a business success**. Memory sizing must serve **valid cache hits**, not raw `GET` hits.

## 4. Measure Working Set from Access Traces Instead of Guessing

A minimal input trace can look like:

```text
timestamp | region | key-id-hashed | tenant-tier | instance | result-bytes
---------------------------------------------------------------------------
10:00:00  | summary| h001          | standard    | app-1    | 1,024
10:00:01  | summary| h002          | standard    | app-2    | 4,096
10:00:02  | summary| h001          | standard    | app-1    | 1,024
10:00:03  | detail | h777          | enterprise  | app-4    | 98,304
```

In production, **you do not need to log raw keys or PII**. Sample hashed key identities under security review, recording cache region, size, and frequency.

A practical workflow:

1. Capture representative traffic covering normal and peak hours.
2. Log timestamp, region, safe key identity, instance, value size, and update/expiry events.
3. Replay against multiple hypothetical capacities: 256 MiB, 512 MiB, 1 GiB, 2 GiB...
4. Simulate admission/eviction/TTL matching the target cache tier.
5. Plot **hit rate vs. capacity** and **DB/source load vs. capacity**.
6. Pick the "diminishing marginal return" knee—only if freshness and latency SLOs are satisfied.

Without full traces, combine sampling, cardinality stats, top-K hot keys, memory snapshots, and canary tests. Always state uncertainty bounds rather than pretending to know the working set exactly.

### Popularity Distributions Are Usually Heavily Skewed

```text
Top 1% keys:       65% of GETs
Next 9% keys:      25% of GETs
Remaining 90%:     10% of GETs
```

These are **hypothetical numbers**, not a fixed law. Under skewed access, a cache big enough for the hot subset handles most requests; admitting cold data can evict hot keys and hurt efficiency.

Still, do not pin only last week's top-K. Popularity shifts during flash sales, new releases, and new users; use adaptive admission/eviction and reserve headroom for **hot-set migration**.

## 5. Estimating Entry Size: Payload Is Not Resident Memory

A Redis key occupies several memory components:

```text
Key name bytes
+ Value bytes and encoding representation (string/hash/list/...)
+ Redis object/dictionary/expiry metadata
+ Allocator overhead, fragmentation, and internal structures
+ Operational costs tied to replication/AOF/persistence
```

A Java DTO in Caffeine differs:

```text
Java object headers, references, Strings, Collections
+ Key object and cache node/metadata
+ Retained heap object graph
+ Temporary allocations during load/deserialize/refresh
+ JVM GC/headroom
```

Accordingly:

- Measure **serialized value bytes** with the actual Redis serializer.
- Measure/estimate **key bytes**, encoding, and Redis data structures.
- Sample `MEMORY USAGE` in Redis across key groups to estimate **resident footprint**, rather than equating it with JSON string length.
- For Caffeine, use profilers/heap dumps or calibrated estimators in test environments to tune **`weigher`**.
- Inspect **p50/p95/p99/max**, not just means; size distributions often have long tails.
- Account for **replica count** across Caffeine JVMs and Redis replicas.

**A "+30% overhead" rule is not a Redis or Caffeine constant.** It can serve only as a planning assumption calibrated from a similar workload; always verify with real measurements.

## 6. Quantitative Working-Set Capacity Model

Suppose the working set required for target hit rate splits into groups with relatively stable sizes.

For group \(i\):

- \(N_i\): number of keys held concurrently.
- \(\overline{S}_{i,\text{value}}\): average serialized value bytes.
- \(\overline{O}_{i,\text{entry}}\): measured/estimated average key + structure + metadata bytes.

Approximate resident working memory:

\[
B_{\text{working}}
\approx\sum_i N_i
\left(\overline{S}_{i,\text{value}}+\overline{O}_{i,\text{entry}}\right)
\]

Use a **weighted average by retained entry count**, never an unweighted average across value types as if they occurred equally.

When size tails are heavy, bucket by region or size tier instead of one global average.

### Other Key Ratios

\[
\text{HeadroomRatio}
=\frac{B_{\text{budget}}-B_{\text{used}}}{B_{\text{budget}}}
\]

\[
\text{Utilization}
=\frac{B_{\text{used}}}{B_{\text{budget}}}
\]

Specify **which budget** `B_budget` refers to: Redis `maxmemory`, host/container RAM, or Caffeine weight budget. These **are not interchangeable**.

Targeting peak working occupancy of at most \(u\) of the cache budget gives an initial estimate:

\[
B_{\text{budget}}\gtrsim\frac{B_{\text{working,peak}}}{u}
\]

For instance, \(u=0.80\) leaves ~20% headroom **inside the cache budget** for fluctuations. It **does not automatically reserve OS RAM** for Redis fork/copy-on-write or non-cache JVM heap.

## 7. Complete Example: Sizing Working Set from a Size Distribution

Suppose **trace simulation** indicates **Redis L2** needs ~**1,000,000 concurrent keys** to hit target hit rate, composed of:

| Group | Keys \(N_i\) | Mean Value | Payload |
| --- | ---: | ---: | ---: |
| A — small summaries | 400,000 | 0.5 KiB | 195.31 MiB |
| B — medium details | 500,000 | 2 KiB | 976.56 MiB |
| C — larger views | 100,000 | 8 KiB | 781.25 MiB |
| **Total** | **1,000,000** | — | **1,953.12 MiB** |

Payload calculation before keys and overhead:

\[
B_{\text{payload}}=
400,000\times512+
500,000\times2,048+
100,000\times8,192
\]

\[
B_{\text{payload}}=2,048,000,000\ \text{bytes}
\approx1,953.12\ \text{MiB}\approx1.91\ \text{GiB}
\]

Suppose sampling/benchmarking on this workload suggests ~**200 bytes/entry** on average for keys and resident overhead:

\[
B_{\text{entry overhead}}
=1,000,000\times200
=200,000,000\ \text{bytes}
\approx190.73\ \text{MiB}
\]

\[
B_{\text{working}}\approx
1,953.12+190.73
=2,143.85\ \text{MiB}
\approx2.09\ \text{GiB}
\]

**All overhead numbers and distributions here are hypothetical illustrative measurements for one workload**, not default Redis specs.

### Reserving 25% Working-Set Growth

If the working set is forecast to grow 25% before the next scaling cycle:

\[
B_{\text{growth}}
=2.09\times1.25
\approx2.62\ \text{GiB}
\]

With **two Redis primaries**, an ideal even split gives half per primary:

\[
B_{\text{even per primary}}\approx2.62/2=1.31\ \text{GiB}
\]

Yet key sizes and slot assignments skew. If simulation shows the **hottest primary holds 1.4x the even share**:

\[
B_{\text{hottest primary}}\approx1.31\times1.4
=1.83\ \text{GiB}
\]

To keep the post-growth working set at **at most ~80% of the hottest primary's cache budget**:

\[
B_{\text{cache budget, hottest}}
\gtrsim1.83/0.8
\approx2.29\ \text{GiB}
\]

You can **trial** roughly **2.3 GiB of cache budget per primary** in this design, then validate under real load and slot skew. Note this is still only the **logical cache budget**, not yet safe host/container RAM.

### Budget Summary Table

| Step | Approximate Result | What Is Included? |
| --- | ---: | --- |
| Serialized payload | 1.91 GiB | Values for 1M keys |
| Payload + 200 B/key overhead | 2.09 GiB | Initial working set |
| Working set after 25% growth | 2.62 GiB | Assumed key count/size growth |
| Even split across 2 primaries | 1.31 GiB/primary | Assumed uniform split |
| 1.4x skewed primary | 1.83 GiB | Node holding larger working set |
| Budget at 80% target utilization | 2.29 GiB | Headroom **inside cache region** |
| Host/container RAM | **Not yet sized** | Must add RSS, fork, buffers, OS, failover |

**Never double-count the same reserve.** Here 25% covers working-set growth, 1.4x covers primary skew, and 20% leaves slack inside the cache budget. They address **distinct risks**; if factors were measured off the same peak already reflecting growth/skew, multiplying them again inflates forecasts.

## 8. Redis: Distinguishing `used_memory`, `maxmemory`, and Actual RAM

Redis reports multiple memory figures; calling all of them "Redis RAM" causes mis-sizing.

| Metric / Term | Practical Meaning | Do Not Confuse With |
| --- | --- | --- |
| `used_memory` | Memory Redis tracks via its allocator for managed structures/objects | Entire process/host RAM |
| `used_memory_rss` | Resident set size reported by the OS | Sum of raw value bytes alone |
| `maxmemory` | Redis policy threshold governing eviction/write limits | A hard cap on RSS or host RAM |
| `mem_fragmentation_ratio` | Indicator relating RSS and allocator-managed memory per Redis definition | An exact multiplier for arbitrary payloads |
| `mem_not_counted_for_evict` | Memory Redis excludes from eviction accounting under current mechanics | Still needs real RAM reserved if present |
| `used_memory_peak` | Peak `used_memory` since stats tracking started | Guaranteed ceiling for future spikes |
| `evicted_keys` | Count of keys evicted per stats | Does not reveal **which important hot keys** were evicted |
| `expired_keys` | Count of keys expired by TTL | Not eviction from memory shortage |

Inspect these groups with appropriate Redis commands:

```redis
INFO memory
INFO stats
INFO persistence
MEMORY STATS
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

On managed Redis services, commands like `CONFIG GET` or `MEMORY STATS` may be restricted, renamed, or disabled. Use provider and client telemetry instead.

### Sampling Key Sizes

```redis
MEMORY USAGE catalog:product:v3:t:A:id:p-42
MEMORY USAGE catalog:category:v2:t:A:id:bags SAMPLES 5
```

`MEMORY USAGE` returns Redis's estimated resident bytes for a key, using sampling for complex data structures. **Never run `MEMORY USAGE` millions of times in production inside an unbounded loop.** Sample deliberately by value group and off-peak when needed.

A controlled scan uses bounded `SCAN` batches, yet **`SCAN` itself adds load** and does not return a point-in-time snapshot; keys can be added/deleted mid-scan. Never run `KEYS *` on large production clusters just to "count quickly."

## 9. `maxmemory` Is Not Remaining Free Host RAM

Suppose a Redis node runs on a machine/container with a **4 GiB** RAM limit. Setting `maxmemory=4 GiB` is dangerous when the process also needs room for:

- Redis binary and allocator overhead.
- Client, replication, and AOF buffers.
- Fragmentation and allocations outside normal eviction accounting.
- Copy-on-write memory during forks for RDB snapshots or AOF rewrites.
- OS, TLS, monitoring, and co-located sidecars on the same host.
- Sudden spikes from workload bursts, large commands, and new objects.

### Two Distinct Budgets

```text
Redis cache data budget (tied to maxmemory)
            +
Room for runtime/buffers/RSS/fork/background tasks
            <=
Node/container RAM budget at operational peak
```

**There is no universal fixed ratio** like "always set maxmemory=75% of RAM" for all Redis deployments. A write-heavy Redis with AOF rewrites, large payloads, and deep client buffers behaves completely differently from a read-heavy small-string cache. Measure **peak RSS / peak working set** and test operational events that spike memory.

### Post-Incident Peak Matters More Than Steady Average

A node sitting comfortably at `used_memory=2 GiB` and `RSS=2.6 GiB` on a 3 GiB host is unsafe if forks/rewrites and heavy writes push RSS to 3.5 GiB.

Validate **host** headroom via:

- Peak RSS during benchmarks with realistic write load.
- Persistence/rewrite/compaction if enabled.
- Client buffer growth during slow networks/replicas.
- Node failovers and migrations.
- Container/cgroup limits and real OOM-kill behavior.

If the cache is ephemeral with persistence disabled, fork headroom differs—yet buffers and fragmentation still remain. Never assume disabling persistence eliminates memory peaks.

## 10. Reserving Headroom for Fork, Copy-on-Write, and Background Work

In some Redis setups, RDB snapshots or AOF rewrites use **`fork`**. Right after forking, parent and child initially share memory pages. As the parent mutates pages while the child runs, **copy-on-write (COW)** allocates additional physical pages.

```mermaid
flowchart TD
    A[Normal Redis operation] --> B[Start RDB/AOF rewrite via fork]
    B --> C[Parent continues handling writes]
    C --> D[Modified memory pages trigger copy-on-write]
    D --> E[Peak RSS/cgroup usage can climb]
    E --> F{Sufficient host headroom?}
    F -->|Yes| G[Background task completes]
    F -->|No| H[Risk of OOM or disruption]
```

COW **does not necessarily duplicate the entire dataset immediately**. Cost depends on how many pages are modified during the background task, fragmentation, and OS behavior. Neither assume "fork always needs an extra 100% of `used_memory`" nor assume COW is near zero on write-heavy workloads.

### Named Reserves to Budget

| Reserve | When It Appears | How to Measure/Verify |
| --- | --- | --- |
| **Fork COW** | RDB save/AOF rewrite with applicable fork mechanics | Peak RSS/cgroup and persistence/COW stats if available |
| **Replication buffers** | Replica lag, reconnects, full sync | Buffer memory and replication backlog |
| **Client buffers** | Many clients or slow consumers | Client count, output buffers, and traffic |
| **Resharding/migration** | Moving slots/keys across nodes | Memory/CPU/network peaks on source and destination |
| **Rolling-deploy key versions** | New key schema coexisting with old | Key counts and bytes across namespaces |
| **Warm-up/refresh bursts** | Many keys loaded or replaced together | Insert rate, memory delta, eviction rate |
| **Fragmentation/allocator state** | Size distribution shifts, heavy overwrites/expiries | `used_memory_rss`, allocator metrics |

Reserves can overlap or occur independently. For critical designs, test **realistic overlapping scenarios** (e.g., refresh bursts during replica reconnects) rather than blindly summing theoretical worst-case peaks.

## 11. Replication: Physical Capacity and Failure Domains

Suppose Redis Cluster has **two primaries**, each with **one replica**:

```text
Primary A  -> Replica A'
Primary B  -> Replica B'
```

The logical working set splits across the two primaries. Each replica must typically store a **full copy of its primary's managed data**, plus replication and operational overhead.

If the cluster-wide initial logical working set is 2.09 GiB, total resident data across primaries is ~2.09 GiB; across the two replicas, another equivalent copy exists in principle. Thus **total physical data footprint nearly doubles**, before specialized overhead and skew.

### Cluster-Wide Footprint Estimate

\[
B_{\text{physical data}}
\approx B_{\text{logical data}}\times(1+R)
\]

where \(R\) is replicas **per primary** under uniform replication. This estimates **data footprint**, not total machine RAM: you still need per-node headroom for buffers, forks, and failovers.

**Never count replica RAM toward storing extra new working-set keys on primaries.** Replicas spend RAM holding redundant copies for availability/policy reads, not to expand independent primary storage without changing topology.

### Failover Scenarios

If Primary A dies, Replica A' can be promoted. Capacity planning must guarantee the promoted node has **adequate RAM and config to handle primary writes, load, and persistence**. Never under-size replicas thinking "they just sit idle."

If replica reads are enabled for read scaling, factor in **replication lag and freshness policy**. Reading replicas does not guarantee post-commit latest versions; stale reads can accidentally be re-cached.

## 12. Redis Cluster: Even Key Distribution Does Not Guarantee Even Byte Distribution

Redis Cluster shards by hash slot, not by value byte weight. Therefore:

- A slot with few keys holding huge values can consume disproportionate memory.
- One hot tenant can concentrate heavy values in specific slots.
- Overly coarse hash tags can pin an entire tenant's dataset to one slot.
- One node can run hot on **QPS** while another runs hot on **memory**.
- Post-resharding distributions shift yet are rarely perfectly balanced.

### Size to the Worst-Case Primary

If post-growth average is 1.31 GiB/primary while the heaviest observed or simulated primary holds 1.83 GiB, **size to the heaviest primary**, not the average.

Measure at minimum:

- Used/peak memory per primary.
- Key counts and bytes by region/slot/tenant tier with proper sampling.
- Hottest-slot memory and hottest-slot QPS, if measurable.
- Duration and bytes migrated during resharding.
- Memory/CPU/network on both source and destination during slot moves.
- Whether replicas keep up with writes and resharding.

**Adding nodes does not split a single hot key.** One key stays in one hash slot; if a 128 KiB key hit 10,000 times/sec is the bottleneck, use Caffeine L1, shrink the payload, add controlled read distribution, or use a CDN—rather than simply adding primaries.

## 13. Caffeine L1: Weight Limits Are Not Heap Limits

Caffeine typically holds Java objects in JVM heap, directly affecting **GC, latency, and API OOM risk**.

Caffeine provides:

- `maximumSize`: approximate cap by entry count, blind to value size differences.
- `maximumWeight` paired with `weigher`: cap by **application-supplied weights**.
- Time-based expiration and library admission/eviction.
- `recordStats()` for hits/misses, evictions, and related stats.

### Weighted Cache Configuration Example

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record LocalValue(
    ProductView payload,
    long sourceRevision,
    java.time.Instant hardExpiresAt,
    long estimatedHeapBytes
) {}

Cache<String, LocalValue> localCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, LocalValue value) -> {
        long weight = value.estimatedHeapBytes() + estimatedKeyBytes(key);
        return (int) Math.max(1L, Math.min(weight, Integer.MAX_VALUE));
    })
    .expireAfterWrite(Duration.ofSeconds(15))
    .recordStats()
    .build();
```

This snippet is an **illustrative skeleton**: `estimatedKeyBytes`, `ProductView`, fields, and wiring must be implemented per project. `weigher` returns an `int`, so guard against overflow and enforce a **per-entry size cap** before inserting oversized entries.

**`maximumWeight=64 MiB` does not mean Caffeine uses exactly 64 MiB of OS/JVM heap.** It only caps the sum of weights used for eviction. Metadata overhead, underestimated object graphs, uncollected garbage, temporary buffers, and non-cache allocations still consume RAM.

### Keep Values Immutable or Manage Weights Properly

If a cache stores a mutable `List` and callers append 10,000 items later without re-inserting, `weigher` will not recompute for the mutated contents. The cache retains a far larger object while its recorded weight stays small.

Prefer:

- Immutable values or snapshot DTOs.
- Measuring representative sizes at creation time.
- Enforcing per-entry caps before `put`.
- Using profilers/heap histograms on realistic workloads to calibrate `estimatedHeapBytes`.
- Tracking p95/p99 GC pauses and heap utilization alongside cache stats.

## 14. Caffeine Working Set Scales by JVM Count

Suppose:

```text
24 API instances
Each instance needs ~12,000 hot local entries
Measured/estimated heap per entry (value + key/overhead): 2.5 KiB
```

Resident estimate per JVM:

\[
12,000\times2.5\ \text{KiB}
=30,000\ \text{KiB}
\approx29.30\ \text{MiB}
\]

Across 24 JVMs:

\[
24\times29.30
\approx703.1\ \text{MiB}
\]

If each JVM sets a 64 MiB weight budget, total theoretical cache budget is:

\[
24\times64=1,536\ \text{MiB}=1.5\ \text{GiB}
\]

**This is a weight budget**, not a promise on total heap consumed. Moreover, autoscaling from 24 to 48 instances doubles total cluster-wide L1 cache budget even if traffic stays constant.

### Locality Changes When Scaling

If one hot key receives 500 reads/sec across 12 JVMs, each JVM sees strong reuse. Scaling to 48 JVMs at constant total traffic reduces per-JVM reads per key, causing some keys to **stop being locally hot**.

Consequences can include:

- Lower L1 hit rate.
- More instances warming caches concurrently.
- More per-key refreshes if uncoalesced.
- Higher total L1 RAM footprint.
- Higher Redis L2 traffic during warm-up.

**Never use cluster-wide GETs/key alone to decide L1 admission.** Measure per-instance reuse and re-evaluate policies as fleet size scales.

## 15. L1 and L2: Do Not Simply Double-Count Working Sets

A two-tier model:

```text
Client -> Caffeine L1 -> Redis L2 -> PostgreSQL
```

Two distinct questions:

1. **At L1:** what share of **Redis GETs** do you want to avoid, at what heap/JVM cost?
2. **At L2:** what share of **DB misses** remaining after L1 do you want to avoid, at what Redis RAM cost?

Suppose total traffic is 10,000 req/s:

```text
L1 hit rate over all requests = 85%
L2 hit rate over L1 misses = 90%
```

Then:

\[
Q_{L2}=10,000(1-0.85)=1,500\ \text{req/s}
\]

\[
Q_{\text{source}}\approx1,500(1-0.90)=150\ \text{req/s}
\]

Fraction resolved before the origin is \(0.85+0.15\times0.90=98.5\%\).

However, **increasing L1 capacity changes the request pattern reaching L2**, and expanding L2 cuts DB QPS with varying marginal returns. Measure on the same workload instead of assuming hit rates stay independent of capacity.

### Do Not Promote Every L2 Entry into L1

If Redis stores a 1 MiB report accessed a few times an hour, caching it in Caffeine across every JVM triggers GC and evicts small hot keys. L1 should enforce **admission by size, local reuse, and freshness**.

Similarly, if a DB key is cheap to load and read only once, caching it in L2 bloats cardinality and wastes bytes.

**Multi-tier memory budgeting is a marginal-benefit-per-byte problem**, not "each tier mirrors the entire tier below."

## 16. How TTL, Invalidation, and Eviction Alter Resident Working Sets

A theoretical working set never stays resident in cache if TTLs are tiny or invalidations fire constantly.

| Mechanism | Impact on Resident Set | Impact on Origin |
| --- | --- | --- |
| **Short TTL** | Fewer keys stay long; lowers occupancy in some workloads | Can increase misses/loads and stampedes |
| **Long TTL** | More keys remain resident | Cuts misses, raises staleness/memory risk |
| **Expire-after-access** | Hot keys persist indefinitely | Can preserve stale data without invalidation |
| **Memory eviction** | Drops keys prior to TTL | Can raise DB QPS when keys reload |
| **Post-commit invalidation** | Removes affected entries | Can trigger miss bursts on hot keys |
| **Refresh-ahead** | Temporarily raises work and buffers | Cuts user-facing misses if timely |
| **Versioned keys/generations** | Multiple generations coexist until cleanup | Eases transitions, raises rollout memory |

**Never lengthen TTL purely for hit rate if it serves stale data.** For correctness, TTL bounds reuse while invalidation/version guards handle source updates.

### "Shorter TTL Always Saves RAM" Is Operationally Untrue

Shorter TTLs reduce retention duration, yet can:

- Drive heavy cache misses and source loads.
- Accelerate allocate/deallocate churn, worsening fragmentation and GC.
- Increase Redis buffers/commands during refreshes.
- Trigger stampedes when keys expire together.
- Spike p99 latency, triggering autoscaling and expanding total L1 RAM.

Measure **RAM + source load + p99 + freshness** after changing TTL rather than celebrating lower `used_memory` alone.

## 17. Choosing Eviction Policies Without Wrecking Hit Rate

Redis policy families include:

- `noeviction`: refuses to evict keys on certain writes at the limit; commands can return errors.
- `allkeys-lru`: evicts keys based on recency approximations.
- `allkeys-lfu`: favors retaining frequently accessed keys under Redis LFU estimates.
- `volatile-lru`, `volatile-lfu`, `volatile-ttl`: considers only keys with an explicit TTL.
- `allkeys-random` and other options depending on version.

**Policy names describe tendencies, not textbook exact LRU/LFU.** Redis relies on sampling approximations whose internals vary by version.

### Warning on `volatile-*`

With a policy restricted to TTL-bearing keys, if many keys are written **without expirations**, Redis may run out of evictable candidates at `maxmemory`. Writes then start failing even though "eviction was enabled."

**Every cache write path** must apply TTL consistently. A plain `SET key value` without expiry removes an existing TTL; use options like `KEEPTTL` only when explicitly intended.

### Eviction vs. Admission

- **Admission:** should a new entry enter the cache at all?
- **Eviction:** when memory runs out, which key makes room?
- **Expiration:** when does an entry become invalid by age?
- **Invalidation:** when the source mutates, which entries lose validity?

Even with a great eviction policy, a cache suffers **scan pollution** if every one-off query result is admitted. Admission filters for large/cold values ease eviction pressure and shield hot keys.

## 18. Headroom for Cold Starts, Deployments, and Schema Changes

A deployment can disrupt the working set with zero change in API traffic:

- Multiple instances restart → Caffeine L1 empties, Redis L2 sees higher GET volume.
- Value structure changes → `v3` and `v4` keys coexist.
- Fresh Redis cluster created → many keys warm up simultaneously.
- Hot keys shift region → caches must re-learn popularity.
- TTL/eviction policy changes → residency shifts temporarily.
- Broad category invalidation → reload count spikes.

### Parallel Key Versions Coexisting

```text
catalog:product:v3:t:A:id:p-42
catalog:product:v4:t:A:id:p-42
```

During rolling deployments, both v3 and v4 are active. With similar payload sizes, memory for **version-duplicated keys** can nearly double across the cutover window.

Reserve headroom for **peak schema/version overlap**, or plan controlled cleanup/bounded retention. Never delete v3 too early while old instances still read it, nor leave it unbounded after consumers migrate to v4.

### Cache Warming Needs a Budget

Do not preload all 10 million records after deploy just to "guarantee high hits." Warm **top hot keys** with concurrency caps, byte/sec caps, and proper versions/TTLs. Prioritize:

1. Small, hot keys with high miss cost.
2. Keys read from an adequately fresh source.
3. Keys allowed under authorization policies.
4. Values fitting within the chosen memory budget.

Treat warm-up as a **distinct peak load event**, not a quiet-period baseline.

## 19. Version Floors, Tombstones, and Negative Caches Also Consume Memory

A consistency-hardened cache often stores extra metadata:

```text
product:{t-A:p-42}:value -> payload rev=18
product:{t-A:p-42}:floor -> minimumKnownRevision=18
product:{t-A:p-42}:refresh-lock -> temporary owner token
```

Each auxiliary key uses memory, metadata, TTL tracking, and extra commands. Across millions of objects, **unexpiring floors/tombstones** grow cardinality steadily even as payloads evict.

### Budget Metadata Separately

| Object | Why Needed | Memory Risk |
| --- | --- | --- |
| Cache payload | Fast GET serving | Size/TTL/eviction |
| Version floor | Blocks stale fills after invalidation | Unbounded growth if never cleaned up |
| Tombstone | Stops deleted items from resurrecting | Retention and ID reuse |
| Refresh lock | Coalesces loads across instances | Lock leaks or mis-sized TTL |
| Negative entry | Stops repeated DB misses on missing IDs | Millions of random IDs can fill cache |
| Generation pointer | Switches derived cache namespaces | Old/new keys coexist |

**Never "fix" memory by blindly dropping version floors** if they are required for consistency guarantees. Choose storage with matching durability, justifiable retention, and an explicit capacity budget.

For negative caching, apply **short TTLs, admission/cardinality caps**, and separate true `NOT_FOUND` from `FORBIDDEN`, timeouts, or origin failures. Never cache millions of one-off random invalid IDs.

## 20. Headroom for Cache Stampedes and Redis Outages

When Redis evicts heavily or becomes unreachable, source load does not scale merely with missing key count—it scales with **access frequency of lost keys** and **concurrent reloaders**.

Example:

```text
API QPS:                20,000/s
Steady L1 hit rate:     80%
Remaining Redis GETs:    4,000/s
Redis L2 unavailable:   up to ~4,000 lookups/s needing fallback
Safe DB load:              400 lookups/s
```

Letting every Redis failure hit the DB **sends 10x the safe limit to the source**. Never excuse skipping overload protection with "caching is just an optimization."

Safeguards:

- **Per-key single-flight** per instance, plus distributed coordination where truly required.
- **Bulkheads/semaphores** capping active DB loads.
- **Bounded queues** for followers; never wait indefinitely.
- **Overall deadlines**, retries with backoff and jitter.
- **Admission/priority** for hot keys and critical endpoints.
- **Stale fallback** strictly within contract-permitted bounds.
- **Fail-closed/error** when pricing/inventory/permissions require live verification and the source is unavailable.

**Adding Redis RAM only reduces capacity misses**, never replacing cluster-wide fault tolerance or burst protection. Capacity plans need a **source-load budget for degraded cache states**.

## 21. Marginal Benefit: Is Another 1 GiB Worth the Money?

Expanding cache from 4 GiB to 8 GiB might raise hit rate from 95% to 96%; expanding to 16 GiB might add only 0.2 percentage points. Weigh **each extra GiB's marginal return** against infrastructure cost.

Hypothetical example:

| L2 Budget | Observed L2 Hit Rate | Remaining Source Load at 10,000 L2 Arrivals/s |
| --- | ---: | ---: |
| 2 GiB | 80% | ~2,000 loads/s |
| 4 GiB | 92% | ~800 loads/s |
| 8 GiB | 96% | ~400 loads/s |
| 16 GiB | 96.2% | ~380 loads/s |

Loads/sec assume **one miss triggers one load**, excluding single-flight, refreshes, and retries. This illustrates a *hit-rate curve*, not real benchmarks.

**Lesson from the example:** 2 → 4 GiB slashes origin load; 8 → 16 GiB saves only ~20 loads/s, likely not worth the spend. Still, if the origin has extreme latency or low headroom, 20 loads/s might still matter. Decide using **p99, origin QPS, availability, and infrastructure pricing**.

### Directional ROI Formula

\[
\text{NetBenefit}
\approx
\text{SourceCostAvoided}
+\text{LatencyValue}
-\text{CacheInfraCost}
-\text{OperationalRiskCost}
\]

Items like `LatencyValue` and `OperationalRiskCost` are not always easy to price directly; substitute SLOs and operational constraints. Never use fake ROI numbers to compromise freshness or security.

**If adding RAM keeps old data past the freshness SLO, the design is invalid**, regardless of how cheap the hardware is.

## 22. Telemetry: Measurements Needed Before Buying More RAM

| Source | Metrics / Measurements | Question |
| --- | --- | --- |
| **API** | Request QPS by endpoint, p95/p99 | Are there bursts or latency spikes tied to cache misses? |
| **Caffeine L1** | Hit/miss, weighted size, evictions, load time | Does L1 genuinely reduce Redis GETs? |
| **JVM** | Heap used/committed/max, GC pauses, allocation rate | Is caching starving API headroom? |
| **Redis** | `used_memory`, `used_memory_peak` | How close are dataset/allocator bytes to limits? |
| **Redis/OS** | `used_memory_rss`, container/cgroup peak | Is RSS approaching host limits? |
| **Redis** | `mem_fragmentation_ratio` and allocator stats | Is non-data overhead climbing? |
| **Redis** | `mem_not_counted_for_evict` and buffers | Are buffers masking true memory usage? |
| **Redis** | `evicted_keys`, `expired_keys`, key count | Are misses from RAM shortage or TTL? |
| **Redis Cluster** | Memory/QPS per primary, slot distribution | Does the worst node far exceed the average? |
| **Replication** | Replica lag, sync counts, backlog/buffers | Will failover/resync spike memory? |
| **Persistence** | RDB/AOF rewrites, COW/peak RSS if used | Do background tasks breach RAM? |
| **Cache app** | Admitted/rejected bytes, oversized entries | Is admission protecting memory? |
| **Cache app** | Hit rate by size/heat bucket | Does extra RAM serve hot keys or cold junk? |
| **Source DB** | QPS, query p99, connection pool | How much origin load do evictions cause? |
| **Correctness** | Commit-to-visible lag, stale reads, version gaps | Do higher hits mean staler data? |

**Measure by region, size bucket, instance, and shard**; never create metric labels from raw keys or user/tenant IDs. Use bounded top-K/sampling with data-protection controls to identify hot keys.

### Watch the Whole Picture, Not Just `used_memory`

- Zero Redis evictions while RSS nears host cap → OOM risk outside cache accounting.
- Redis has spare RAM while one shard runs hot → p99 rises from CPU/network, not memory shortage.
- Redis RAM drops via short TTL → DB QPS rises and raises total system cost.
- Caffeine L1 uses lots of RAM without generating hits → wasted GC and cache pollution.
- High hit rate with poor commit-to-visible lag → cache violates correctness.

## 23. Alerts and Thresholds: Watch Trends Rather Than One Number

Configure **multi-dimensional alerts** per risk class:

1. **Cache occupancy staying near target**, especially on the largest-working-set primary.
2. **Peak RSS/cgroup memory** shrinking host headroom below stress-tested margins.
3. **Rising eviction rate** paired with falling hit rate and rising source QPS.
4. **Abnormal memory growth slope** in key counts, floors/tombstones, or versioned namespaces.
5. **L1 weight/heap/GC spikes** after autoscaling or releases.
6. **High replication lag or buffer growth**, threatening failover headroom.
7. **API p95/p99 climbing** alongside misses or GC.
8. **Stale reads/commit-to-visible exceeding SLO** despite healthy-looking hit rates.

Never rely on one blanket rule like "alert when `used_memory=80%` RAM" as your entire capacity plan. **80% of `maxmemory`** differs from **80% of container RSS**; forks, buffers, and fragmentation can leave far less free physical RAM than expected.

### Capacity Runway

When working sets grow steadily, estimate days until threshold via:

\[
\text{RunwayDays}
\approx
\frac{B_{\text{threshold}}-B_{\text{current}}}
{\text{daily net growth}}
\]

This helps only under relatively steady growth; event-driven spikes or flash sales make average slopes misleading. Add **spike scenarios** and action thresholds well ahead of exhaustion.

## 24. Step-by-Step Safe Sizing Process

### Step 1 — Define SLOs and Correctness Boundaries

Specify:

- Target valid hit rates for L1 and L2.
- API p95/p99 latency and max DB QPS.
- Freshness SLO per cache region.
- Rules for sensitive data, tenant scope, and negative caching.
- Behavior when Redis, Caffeine, or the source fails or fails over.

**Never optimize RAM before defining what counts as a valid hit.** Expired or cross-tenant entries are never valid savings.

### Step 2 — Measure Size and Access Distributions

Collect:

- GET frequency per key and reuse per JVM vs. cluster-wide.
- Serialized bytes p50/p95/p99/max.
- Redis resident bytes via sampling/`MEMORY USAGE`.
- Caffeine heap footprints/weights.
- Update/invalidation/expiration rates.
- Key counts by region/tenant tier, avoiding PII.

### Step 3 — Replay Hit-Rate Curves Across Capacities

Run traces or canaries across budgets and realistic eviction/admission rules. Record:

```text
Cache budget -> L1/L2 hits -> Redis/DB QPS -> API p99
             -> evictions -> memory/GC -> freshness
```

Pick the point where extra memory still **meaningfully cuts origin load or latency** without breaking freshness.

### Step 4 — Add Named Headroom Reserves

Forecast:

- Working-set growth.
- Skew across primaries/instances.
- Schema version overlap and warm-up.
- Physical replica copies.
- Redis RSS/fragmentation/buffers/persistence.
- Redis failover/resharding.
- JVM heap/GC and object allocation peaks.

Never substitute a generic "30% headroom" multiplier for named risk budgeting.

### Step 5 — Validate Under Peak Load

Test steady state plus operational events:

- 2–3x forecast peak QPS.
- Cold starts and rolling deployments.
- Key expiry/invalidation bursts.
- Redis primary failovers and resharding.
- Replica reconnects/full syncs.
- Persistence rewrites if used.
- Key size increases from schema evolution.
- One hot tenant or one ultra-hot key.

### Step 6 — Canary and Monitor Live Behavior

Compare against baseline on representative traffic. Never let two app versions write to **the same Redis namespace with incompatible serializers/TTLs** without a migration plan. Track before/after memory, hit rates, QPS, p99, and freshness.

## 25. Runbook When Cache Memory Approaches Limits

When Redis `used_memory` or RSS approaches thresholds, **never blindly raise TTL or run `FLUSHALL`**. Triage the root cause:

| Symptom | Suspected Cause | Action to Consider |
| --- | --- | --- |
| Key count climbs steadily, hits stay flat | Cache pollution, excessive filters/negative keys | Tighten admission, trim TTLs, cap cardinality |
| Payload p99 jumps post-deploy | DTO added fields / serializer changed | Projections, size caps, schema/version check, rollback |
| RSS climbs sharply while `used_memory` barely moves | Buffers/fragmentation/fork/COW | Check OS, persistence, replica/client metrics |
| One primary nearly full, others have slack | Slot/data skew | Analyze slots/tenants, controlled resharding |
| High evictions, rising DB QPS | Working set exceeds budget | Tune admission, add RAM/shards if beneficial |
| L1 heap climbs, GC p99 worsens | Large values or underestimated weights | Lower per-entry cap, tune L1, measure real heap |
| Rising floor/tombstone count | Consistency metadata retained too long | Review justified retention; never strip fencing blindly |
| Multiple key versions coexisting | Rolling deployment/schema migration | Clean up old versions per plan |
| Redis outage spikes DB load | Unbounded fallback | Enable bulkheads/single-flight/rate limits/degrade |
| High hits, failing freshness SLO | TTL/invalidation too slow | Fix consistency rather than tuning RAM alone |

### Safe Remediation Sequence

1. **Identify which limit is close:** `maxmemory`, RSS/container cap, or JVM heap?
2. **Locate where bytes live:** payloads, key overhead, replica/persistence buffers, floors/tombstones, or old schemas?
3. **Protect the data source:** prevent eviction/miss storms from knocking over the DB.
4. **Pick the lowest-risk lever:** curb cache pollution, cap large values, scale/reshard, or expand budget per data.
5. **Preserve freshness/authorization:** never cache policy-violating data or serve expired stale entries to dodge misses.
6. **Verify impact:** hit rate, DB QPS, p99, evictions, and commit-to-visible lag.
7. **Update capacity plans:** document root cause and true required headroom.

**Mass-deleting keys** frees RAM fast yet triggers a huge cold-miss wave. Run it only with a runbook, adequate origin capacity, or active load-shedding guardrails.

## 26. Quantitative Exercise: Catalog on Redis Cluster and Caffeine

A hypothetical system has:

```text
API: 24 JVMs
Caffeine L1 budget: 64 MiB weight/JVM
Redis L2: 2 primaries + 1 replica/primary
PostgreSQL: authoritative source

Concurrent Redis working set required (from trace):
  400,000 keys × 0.5 KiB/value
  500,000 keys × 2 KiB/value
  100,000 keys × 8 KiB/value

Average resident overhead from sampling:
  200 bytes/key

Forecasts:
  Working set grows 25%
  Heaviest primary holds 1.4x even-split bytes
  Target cache utilization on hottest primary: 80%

Operations:
  Rolling deployments migrate schema v3 -> v4
  Redis may run persistence/rewrites and replication
  One hot key can receive 10,000 GET/s
  Freshness: displayed prices reflect updates within business limits
```

### Questions

1. Compute serialized value bytes for the three groups in MiB/GiB.
2. Including 200 bytes/key overhead, what is the total Redis L2 working set in GiB?
3. After 25% forecast growth, how many GiB must be retained?
4. Split evenly across two primaries, how many GiB per primary? At 1.4x skew on the hottest primary, how many GiB?
5. At 80% target utilization, roughly how many GiB is the minimum cache budget on the hottest primary?
6. Can you set host RAM equal to Question 5's answer? Name at least four reserves outside the cache budget.
7. With one replica per primary, why is **total physical data footprint** larger than the logical working set? Must replicas have enough RAM to handle promotion?
8. If v3 and v4 coexist during rolling deploys, which choices increase peak memory? How do you control retention?
9. One 8 KiB value read once/day vs. one 1 KiB value read 500 times/sec: which deserves L1 priority? What else must be checked?
10. If Redis is nearly full, can you slash TTL to 1 second to save RAM? What happens to DB QPS and freshness?
11. If a primary is not RAM-full yet GET p99 climbs from a hot key, will adding memory reliably fix it?
12. When `used_memory` is only 70% of `maxmemory` while RSS nears the cgroup limit, what should you investigate?
13. If miss bursts occur after invalidation and the source tolerates only 200 loads/s, what mitigations do not require buying RAM?
14. Which metrics/tests prove the proposed capacity satisfies **performance, cost, and freshness** together?

### Numerical Solution Guide

**Initial working set:**

\[
B_{\text{payload}}\approx1,953.12\ \text{MiB}
\]

\[
B_{\text{overhead}}\approx190.73\ \text{MiB}
\]

\[
B_{\text{working}}\approx2,143.85\ \text{MiB}
\approx2.09\ \text{GiB}
\]

After 25% growth:

\[
B_{\text{growth}}\approx2.62\ \text{GiB}
\]

Evenly across two primaries: ~\(2.62/2=1.31\) GiB per primary. Hottest primary at 1.4x skew: ~\(1.31\times1.4=1.83\) GiB. At 80% target utilization, needed cache budget is ~\(1.83/0.8\approx2.29\) GiB for the hottest node, **not yet host RAM**.

**Replicas** store copies of primary data; with one replica per primary, include nearly a second copy of the working set across replicas plus matching headroom.

**Caffeine L1** chooses by per-JVM reuse, real object size, and heap limits. Hot small keys beat cold large ones. Never multiply full Redis L2 across 24 JVMs.

**Failure handling:** on Redis outages, bound source loads, apply single-flight, timeouts, and policy fallbacks. If a hot key saturates network/CPU, local L1 or smaller payloads can beat adding Redis RAM.

### Implementation Checklist

- [ ] Defined working set by access window, reuse, and SLO; not DB row count.
- [ ] Collected p50/p95/p99/max serialized bytes and estimated per-key overhead.
- [ ] Plotted hit-rate curves across memory budgets and realistic eviction policies.
- [ ] Separated Redis cache budgets from host/container RAM and buffer/persistence reserves.
- [ ] Budgeted reserves for growth, skew, replication, resharding, failover, schema version overlap, and warm-up.
- [ ] Sized to the heaviest Redis primary, not just cluster average.
- [ ] Did not mistake Caffeine `maximumWeight` for a hard heap cap; measured GC.
- [ ] Configured admission for cold/large keys, negative caching, and cardinality bounds.
- [ ] Never sacrificed TTL/invalidation/version guards just to hit hit-rate targets.
- [ ] Added backpressure/single-flight when evictions or outages spike origin load.
- [ ] Rehearsed peak RSS/COW, Redis failover, rolling deploys, and cold starts.
- [ ] Monitored evictions, RSS, buffers, DB QPS, API p99, and commit-to-visible lag.
- [ ] Planned canaries/rollbacks and periodic capacity reviews matching working-set growth.

## Conclusion

**Cache memory sizing must start from the dataset actually re-accessed to satisfy performance goals, not total database rows or an "average RAM" guess.** For every tier, know **concurrent retained entries, value size and key overhead distributions, reuse rates, TTL/eviction dynamics, and miss costs**. Caffeine L1 requires **per-JVM heap and replica budgets**, while Redis L2 requires **per-primary budgets built around real slot and value distributions**, plus replication and RAM outside `maxmemory`.

**Headroom must be explicitly named and stress-tested**: growth, primary skew, schema version overlap, warm-up, fork/copy-on-write, buffers, fragmentation, resharding, and failover. Adding memory only pays off when it cuts **source QPS, latency, or exhaustion risk** enough to justify cost **without compromising freshness or authorization**. Reliable capacity planning is an ongoing loop—**measure working set → simulate hit-rate vs. bytes → set budget → test peaks/faults → re-measure and adjust**—rather than bumping `maxmemory` until charts turn green.
