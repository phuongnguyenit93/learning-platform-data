# Allocating CPU, RAM, Disk, and Headroom Budgets for Redis

Redis is a key-value data system that primarily processes data in memory. When deploying Redis, resource allocation decisions directly impact query latency, persistence capability, operational cost, and failure recovery. A configuration that runs smoothly under normal conditions can still be terminated by the operating system for running out of RAM when Redis creates an RDB snapshot, rewrites its AOF, or resynchronizes a replica. Therefore, you must budget for **active serving data**, **background tasks**, and **abnormal conditions**.

This lesson belongs to the **Deployment** chapter of the Redis module. The principles apply to caches, temporary data stores, systems using Redis for durable data storage, as well as architectures with replication or Redis Cluster. The numbers in this lesson are **illustrative calculation examples** and must be calibrated with measurements from the actual application.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Gather the data needed to estimate resources for a single Redis instance, a single shard, and an entire cluster.
2. Distinguish between dataset size, Redis-managed memory, actual resident memory, and machine/container RAM limits.
3. Estimate CPU by command type, traffic, latency, and persistence tasks; recognize the limits of a hot shard.
4. Calculate required disk capacity and I/O performance for RDB, AOF, rewrite processes, and backups.
5. Allocate headroom budgets for growth, load spikes, fork/copy-on-write, replication, and single-node failures.
6. Set limits, observe metrics, run load tests, and adjust periodically.

## 2. Defining Resource Boundaries Before Calculating

Redis can appear in multiple deployment models. Resources must be determined **per instance** before summing across the cluster.

| Model | Data and resources to calculate | Notes |
| --- | --- | --- |
| Standalone | One copy of data on one Redis instance | Cannot automatically switch roles when the instance fails |
| Primary + replica | Each replica holds a copy of the primary's data | RAM for copies is a real cost; replicas can also be promoted during failover |
| Redis Cluster | Data distributed across master shards; replicas hold copies per shard | Dataset capacity is distributed, but hot shards and slot distribution must be checked |
| Redis in container/Kubernetes | Each container has RAM/CPU limits; volumes serve persistent data | Must account for cgroup limits, physical node demand, and scheduler-reserved resources |

**The first two questions** are: Is Redis being used as a reconstructible cache or a data store that must be kept safe? And if one primary or host fails, how much load must the remaining instances absorb? Answering these two questions determines eviction policies, persistence types, replica counts, and headroom levels.

In this document, *machine RAM* means the OS resource assignable to the Redis process and related processes; *dataset size* is the memory needed to represent keys and values; *disk capacity* is the filesystem capacity holding RDB/AOF data. Do not conflate these three figures.

## 3. Input Data for Sizing

Before choosing vCPU counts or machine sizes, build a measurement and forecast table:

| Input | What to collect | Why it matters |
| --- | --- | --- |
| Key count and data types | String, Hash, Set, Sorted Set, Stream; field/member/entry sizes; expiring keys | The same number of keys can have vastly different RAM costs |
| Measured sizes | Sample `MEMORY USAGE`, total `used_memory`, `used_memory_dataset` | Redis stores metadata, data structures, and allocator overhead beyond the payload |
| Growth rate | New keys/day, overwrite rate, deletes, TTL, data retention | Forecasts capacity at 3, 6, and 12-month milestones |
| Access patterns | Average/peak QPS, read/write ratio, request/response sizes, common commands | Estimates CPU, network, and client buffers |
| Expensive commands | Lua/functions, large pipelines, large collection operations, scans, batch operations | Can bottleneck a shard even at low QPS |
| Persistence | None, RDB, AOF, or combined; acceptable data loss requirements | Governs disk capacity, fsync, fork, and I/O |
| HA | Master count, replicas/shard, failure domains, failover behavior | Governs number of data copies and fault tolerance |
| Performance commitments | p95/p99 latency, recovery time, acceptable latency thresholds | Criteria to conclude a configuration has sufficient resources |

To measure on a running system, start with these commands in an environment with authorized access:

~~~bash
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO persistence
redis-cli INFO replication
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli MEMORY USAGE some:representative:key
~~~

`MEMORY USAGE` reports Redis's estimated memory for **a single key**, including associated storage overhead; it does not reflect the full process RSS or the RAM the OS needs. Sample across data structure groups and size ranges, compute percentiles, and cross-check with `INFO memory`. When scanning keys to sample, use rate-limited `SCAN`; avoid massive scans or `KEYS *` in production environments.

A measurement is only valuable when recorded alongside timestamp, traffic peak, Redis version, persistence config, client count, replica count, and background save/rewrite status. Those factors strongly fluctuate resource usage.

## 4. RAM Allocation: The Budget That Must Be Calculated Carefully

### 4.1. Understanding Memory Layers

| Metric or component | Practical meaning |
| --- | --- |
| `used_memory` | Bytes Redis has allocated through its allocator; includes various Redis overheads |
| `used_memory_dataset` | Portion Redis estimates is dedicated to data, after subtracting some internal overhead |
| `used_memory_peak` | Peak memory usage recorded by Redis |
| `used_memory_rss` | Resident set size (RSS) of the process as reported by the operating system |
| `mem_fragmentation_ratio` | Ratio giving an initial view of RSS relative to Redis-managed memory; inspect alongside other allocator/RSS metrics to determine cause |
| `mem_not_counted_for_evict` | Certain buffer regions excluded from eviction threshold checks; can cause RSS to keep rising even when `maxmemory` is reached |
| Copy-on-write (COW) | Additional memory pages duplicated when parent and child processes diverge pages during snapshot/rewrite |
| OS, page cache, and other processes | RAM used outside Redis's allocator; especially important during heavy disk activity |

`maxmemory` is Redis's memory control mechanism under its own rules; **it is not an RSS limit or a total machine RAM limit**. Under `noeviction`, writes needing memory allocation can be rejected when hitting the threshold. Under eviction policies, Redis attempts to evict eligible keys to keep accepting writes, yet you must still leave RAM for uncounted regions, fragmentation, and background tasks.

### 4.2. Per-Instance Budgeting Formula

Start with a conservative budget:

\[
R_{\text{required}} \approx
M_{\text{budget}} +
M_{\text{RSS-extra}} +
M_{\text{buffers-extra}} +
M_{\text{COW-peak}} +
M_{\text{OS}} +
M_{\text{reserve}}
\]

Where:

- \(M_{\text{budget}}\): Redis memory budget, usually tied to the `maxmemory` threshold; data, metadata, and overhead **already included in this budget must not be double-counted**.
- \(M_{\text{RSS-extra}}\): excess RSS over Redis-managed memory, e.g., due to fragmentation or pages retained by the allocator.
- \(M_{\text{buffers-extra}}\): buffer/overhead costs excluded from the budgeted threshold. Check to avoid double-counting buffers already reflected in `used_memory`.
- \(M_{\text{COW-peak}}\): RAM spike during fork for RDB, AOF rewrite, or replica full sync.
- \(M_{\text{OS}}\): kernel, necessary page cache, monitoring agents, and other services on the same host.
- \(M_{\text{reserve}}\): unallocated margin to absorb measurement inaccuracies and load spikes.

**Per-instance RAM budget example:** a host has 16 GiB RAM, Redis is capped around 9 GiB; reserve 1 GiB for RSS overhead above budget, 0.5 GiB for extra buffers, 2 GiB for COW during heavy writes, 1 GiB for the OS, and 2 GiB active reserve. Total is 15.5 GiB, leaving about 0.5 GiB unused in the model. This breakdown is **illustrative**. If measured COW reaches 4 GiB or many other processes share the host, this configuration is no longer safe.

In particular, never try to derive COW from RDB size using a fixed ratio: the overhead depends on how many memory pages are modified while the child process runs, write rate, disk write duration, and workload structure. Monitor `rdb_last_cow_size` and `aof_last_cow_size` if provided by your version, as well as peak RSS during backup/rewrite.

### 4.3. Choosing `maxmemory` and Eviction Policy

The decision depends on Redis's role:

| Scenario | Target configuration | Consequences to evaluate |
| --- | --- | --- |
| Reconstructible cache, tolerating old key loss | `maxmemory` + policies like `allkeys-lru` or `allkeys-lfu` | When RAM fills, cache hits drop; downstream data sources must withstand the shifted load |
| Critical data, automatic key removal forbidden | `noeviction` + early alerts + scaling before full | New writes may fail with OOM errors; app must handle errors and have a capacity expansion plan |
| Only evict keys with TTL | `volatile-*` policies with TTL controls | If too few keys have TTLs, Redis may fail to free enough memory |

Redis's LRU/LFU policies are approximations and do not strictly preserve an ideal order. Set cache TTLs according to business needs, avoid expiring large numbers of keys at the exact same timestamp, and monitor eviction rates and keyspace hit/miss ratios. For replicas, verify memory-limit and eviction behavior in the **exact version/configuration in use**; do not assume all replicas handle `maxmemory` identically to the primary.

Operational risks to address before production:

- **Swap:** when Redis swaps, latency can spike severely. Monitor swap-in/swap-out and prevent Redis processes from relying on swap.
- **Fork and Linux memory overcommit:** Linux platforms often need `vm.overcommit_memory` configured appropriately (Redis typically recommends `1`) so fork is not rejected based on allocation estimates. This does not create physical RAM; you must still provision sufficient COW budget.
- **Transparent Huge Pages (THP):** check guidance for your Redis/OS version; THP can increase latency and COW cost for Redis workloads.
- **Container OOM:** container memory limits must exceed peak RSS demand plus auxiliary overhead; `maxmemory` does not stop the kernel/cgroup OOM killer.

## 5. CPU Allocation: Watch Out for Hot Shards and Latency

Redis executes most command logic on its main processing thread; certain I/O and background work may use other threads or processes depending on version, configuration, and features. Therefore, more vCPUs help with network/TLS, background tasks, and OS work, but **do not make a single heavy command automatically scale across cores**. A shard whose single command-processing thread is saturated can still spike p99 latency even when overall machine CPU looks low.

### 5.1. Estimate by Workload, Not by Key Count

Different load profiles behave differently:

| Task | Impact on CPU |
| --- | --- |
| Small-value GET/SET, independent key access | Usually scales well across instances, bounded by single-shard processing speed and network |
| Large collections, sorting, set math, scripts/functions | Can occupy the main thread for long periods, delaying other commands |
| Sending/receiving large payloads, many connections, or TLS | Increases data copying, encryption, networking, and client buffer overhead |
| RDB snapshot, AOF rewrite, compression, or replication sync | Increases background CPU and competes for resources with the serving thread |
| Mass key expirations or heavy eviction | Increases background work and causes latency jitter |

An order-of-magnitude check, **strictly for risk detection**, is:

\[
\text{CPU-seconds per second} \approx
\text{commands/second} \times
\text{average CPU-seconds per command}
\]

If a command group averages 20 µs of CPU time and runs at 50,000 commands/second, that alone consumes roughly 1 CPU-second per second. This is **not** an exact throughput prediction formula: pipelining, command distribution, CPU caches, networking, contention, and background execution alter the outcome. To know if an instance meets its SLO, you must measure empirically.

### 5.2. Process for Selecting vCPU

1. Run benchmarks with keysets, read/write ratios, value size distributions, and concurrency similar to production. Use `redis-benchmark` for baseline checks or load generators representative of the application.
2. Ramp traffic gradually, recording p50/p95/p99 latency, throughput, per-core CPU, Redis process CPU, context switches, and timeout rates.
3. Check specifically during fork, RDB save, AOF rewrite, and replica full sync; vCPU count must cover these periods as well.
4. Choose a CPU utilization level with headroom for load spikes and failover. Never assume every workload needs a fixed 2, 4, or 8 vCPUs.
5. If the bottleneck is a hot shard, review key distribution, hash tags, heavy commands, or add shards; merely adding vCPUs to one machine may not clear the bottleneck.

In Kubernetes, inspect **CPU requests**, **CPU limits**, and throttling charts. A Redis container running near its CPU quota can get throttled and spike p99 even when the physical node has idle CPU. CPU provisioned for a replica after promotion must be sized for **primary** load, not merely what the replica consumes while syncing.

## 6. Disk Allocation: Capacity and I/O Speed

Redis keeps its dataset in RAM, yet persistence requirements completely change disk needs:

| Mode | Main files/activities | Consequences |
| --- | --- | --- |
| RAM-only, no persistence | No RDB/AOF needed for Redis data | Suitable when data is reconstructible; losing the instance loses data |
| RDB | Point-in-time dataset snapshots written to disk, usually via child process | Needs space for snapshot and temp files; snapshot duration depends on dataset and I/O |
| AOF | Log of write operations; fsync per config; requires rewrites | Needs space for current AOF, files generated during rewrite, and new writes during rewrite |
| RDB + AOF | Both snapshots and write log | Must calculate peak disk usage when both file types coexist |

Modern Redis versions can use multi-part AOF files (base/incremental/manifest); directory structure and rewrite behavior depend on the version. Do not assume there is always a single `appendonly.aof` file. `appendfsync everysec` is commonly used to balance speed with durability, though a window of lost writes still exists near crashes. `always` increases disk sync frequency and can hurt latency; `no` leaves most flush decisions to the OS. Choose based on RPO/SLO and actual testing.

### 6.1. Calculate Peak Disk Usage, Not Just Current File Size

Disk capacity should be budgeted as:

\[
D_{\text{required}} \ge
D_{\text{live}} +
D_{\text{temporary-peak}} +
D_{\text{logs/other}} +
D_{\text{free-reserve}}
\]

Where:

- \(D_{\text{live}}\): total RDB/AOF files actively kept on the volume, sized for data at the end of the forecast cycle.
- \(D_{\text{temporary-peak}}\): temporary files during bgsave/rewrite, incremental AOF parts generated during rewrite, and files existing prior to cleanup. Not necessarily equal to RAM dataset size.
- \(D_{\text{logs/other}}\): logs, manifests, metadata, or other components if sharing the volume.
- \(D_{\text{free-reserve}}\): free margin to absorb growth, delayed cleanup, prolonged snapshots, or I/O issues.

Example measured at target scale for **one instance**: active AOF files take 4 GiB, retained RDB takes 3 GiB; during rewrite an extra ~4 GiB of temporary/incremental files may appear, plus 1 GiB for other files/logs. Estimated peak is **12 GiB**. To leave roughly 25% free space on the volume, choose a volume of **at least 16 GiB** via 12 / 0.75; in practice, choose a higher tier such as 20–25 GiB after testing rewrites and growth. The 4/3/4/1 GiB figures are hypothetical measurements; replace them with measurements from your exact Redis version and config.

**Capacity does not replace performance:** SSDs with consistent fsync latency are usually much better suited than devices with erratic write latency. Monitor throughput, IOPS, queue depth, disk p99 latency, `aof_delayed_fsync` (when supported), bgsave duration, and bgrewrite duration. A volume with ample space but throttled throughput/IOPS can still drag out rewrites, inflate COW in RAM, and trigger persistence errors.

When using volumes in Kubernetes, check the storage class, volume-size-based IOPS/throughput limits, volume durability, write permissions, and behavior when pods reschedule across hosts. For Redis needing persistence, a filesystem residing solely in a container's ephemeral layer cannot satisfy recovery needs after pod deletion or node migration.

### 6.2. Disk and Backup Are Two Separate Problems

Replication provides a live copy but **does not replace backups**: accidental deletes, erroneous writes, or corrupted data propagate to replicas. Backup design includes snapshot scheduling, storage outside the Redis cluster's failure domain, retention, access permissions, consistency checks, and restore drills. Backup capacity in separate storage must be added to the infrastructure budget, not hidden inside Redis volume figures.

## 7. Headroom Budgets: Growth, Traffic Spikes, and Node Failures

You should maintain **at least three estimates**: normal operation, peak with background jobs, and degraded state when losing an instance/host or AZ.

| Headroom type | Evaluation question | Action |
| --- | --- | --- |
| Growth | How much will the dataset grow before the next upgrade? | Forecast 3–12 months using write/delete/TTL rates; reserve space for future data |
| Application spikes | How much higher are peak QPS, payloads, and client counts than average? | Benchmark at peak load, measure client output buffers and tail latency |
| Persistence | Can RDB, AOF rewrite, or full sync occur during heavy write load? | Measure RSS/COW, CPU, and I/O during these background phases |
| Failover | Does the replica have enough CPU, RAM, and network to become primary? | Test failover under load, verify roles and SLOs |
| Host/replica replacement | Is there capacity to create a new copy after losing a host? | Leave RAM, CPU, disk, and network headroom or ensure timely scaling |
| Measurement variance | Have rare data, large keys, fragmentation, or new workloads been counted? | Keep safety margins and update the model after significant changes |

With N machines sharing load relatively evenly and capable of redistribution, a rough check for N+1 redundancy is:

\[
\text{Cluster peak load} \le (N-1) \times
\text{safe capacity per machine}
\]

However, Redis Cluster **does not automatically rebalance all keys and load of a hot shard** just because a host failed. That shard's replica may be promoted to primary to keep serving **that exact shard**. Therefore, besides checking cluster totals, you must inspect **each primary–replica pair**, distribution across hosts/AZs, and capacity to rebuild a new replica.

For example, a Redis Cluster has 2 master shards, each with 1 replica: a 6 GiB logical dataset split evenly into ~3 GiB/shard means the cluster holds ~**12 GiB of data copies in Redis** before overheads. If each instance runs on a dedicated host, you must size resources for **four instances**, and replicas must handle primary load after failover. If instances share hosts, check **which shards** are lost when one host fails; never place a master and its replica in the same failure domain.

Do not mechanically sum the dataset and divide across machines if key distribution is skewed, hash tags force many keys into one slot, or commands operate on single huge keys. The metrics of the busiest shard usually dictate scalability.

## 8. Worked Calculation Example from Application Data to Configuration

Suppose you are building a service storing session data and access indexes in Redis, with TTLs, requiring AOF and one replica per master. The operations team samples representative data and establishes these assumptions:

| Parameter | Assumption |
| --- | ---: |
| Current key count | 8,000,000 |
| Average RAM per key, including key metadata from sampled measurements | 600 bytes |
| Projected growth before next upgrade | 50% |
| Number of master shards | 2 |
| Replicas per master | 1 |
| Initial test host resources | 16 GiB RAM and CPU determined via benchmark |

**Step 1 — Estimate data size.**

\[
8{,}000{,}000 \times 600 = 4{,}800{,}000{,}000\ \text{bytes}
\approx 4.47\ \text{GiB}
\]

At 50% growth: roughly \(4.47\times1.5=6.71\) GiB for the logical dataset. Split evenly across 2 shards, each master and each replica holds roughly **3.35 GiB** of data under the sample model. This is not yet peak RSS.

**Step 2 — Memory budget.** Tentatively pick a `maxmemory` threshold around 5 GiB per instance, enough for the projected 3.35 GiB dataset plus some overhead/variance **if empirical testing confirms room remains**. On a 16 GiB host, run write and rewrite load tests to determine additional fragmentation, buffer, COW, and OS costs. If peak RSS + OS cost exceeds the safe threshold, lower `maxmemory` or add RAM. Do not treat 5 GiB and 16 GiB as universal Redis constants.

**Step 3 — CPU.** Benchmark at peak QPS and project replica load up to post-failover primary load. If a shard hits its main-thread limit before meeting SLOs, consider resharding, key distribution, or command optimization. From 8 million keys alone, **you cannot deduce the right vCPU count**.

**Step 4 — Disk.** Measure AOF, RDB, and temporary files at target data scale; apply the formula from Section 6. If each instance needs 12 GiB at peak, a 20–25 GiB volume is a reasonable test size in this example, followed by checking throughput/IOPS and rewrite times.

**Step 5 — Whole cluster.** Requires 2 masters + 2 replicas = **4 instances**. The logical dataset is ~6.71 GiB, yet RAM for the separate master/replica copies already totals ~13.42 GiB before overhead. If each instance runs on a dedicated 16 GiB host, total allocated RAM across 4 hosts is 64 GiB; most of that budgets for system operations, background work, and redundancy, not 64 GiB of useful data. Host density can be optimized after load patterns, failure domains, and recovery are verified.

The sample Redis config below illustrates the **concept**, not a configuration to paste verbatim into every environment:

~~~conf
# This value must be chosen based on measured instance RSS/COW.
maxmemory 5gb

# For data that must not be evicted automatically when memory is full.
maxmemory-policy noeviction

# AOF and disk sync settings must match the application's RPO.
appendonly yes
appendfsync everysec

# If using RDB, design snapshot schedules per recovery requirements.
save 900 1

# Path must be mounted to a suitable persistent volume.
dir /data
~~~

`maxmemory` units are interpreted by Redis according to the version's memory syntax rules; cross-check the actual byte value returned by `CONFIG GET maxmemory`. When using an evictable cache, the eviction choice will differ from the example above. Persistence parameters on primary and replicas must also align with the designed recovery strategy.

## 9. Post-Deployment Observability and Verification

A sizing exercise is only complete when there are mechanisms to detect impending resource exhaustion:

| Observation | Suggested metrics/tools | Signals requiring action |
| --- | --- | --- |
| Redis RAM | `used_memory`, `used_memory_peak`, `used_memory_rss`, `maxmemory` | Memory climbing steadily near budget; RSS far exceeding used memory; no room left for COW |
| Eviction/OOM | `evicted_keys`, `rejected_connections`, client OOM write errors | Unexpectedly rising evictions or write rejections |
| CPU | `INFO cpu`, per-core CPU, cgroup throttling | Main processing thread near saturation, p99 rising alongside CPU/throttling |
| Command latency | Client-side latency, `SLOWLOG GET`, `LATENCY DOCTOR` | p95/p99 breaching SLO, slow blocking commands, or fork spikes |
| Persistence | `INFO persistence`, last save/rewrite status, duration, COW | Save/rewrite failing, taking too long, or causing sharp RAM/I/O spikes |
| Disk/I/O | Free space, inodes, disk latency, IOPS, throughput | Volume nearly full; slow fsync; continuous prolonged rewrites |
| Replication/failover | `INFO replication`, replication lag, full resync duration | Replicas lagging behind, frequent resyncs, failing role-switch requirements |
| Network/client | Bytes in/out, client count, output buffers, timeouts | Saturated network, growing buffers, or clients falling behind on reads |

Example quick checks:

~~~bash
redis-cli INFO memory
redis-cli INFO persistence
redis-cli INFO replication
redis-cli INFO stats
redis-cli SLOWLOG GET 10
redis-cli LATENCY DOCTOR
~~~

Metrics and `INFO` field names can vary across versions; only configure alerts on fields actually exported. Monitor metrics from **hosts/containers, filesystems, and clients** as well, because internal Redis metrics do not show all CPU throttling, OOM kills, volume errors, or network latency.

Alert thresholds should derive from calculated headroom and test results—for example, alerting when RSS headroom drops below observed COW, when free disk falls below peak rewrite size, or when latency breaches SLO. Fixed rules like "80% RAM" are merely starting hints; real thresholds must reflect each service's risk.

## 10. Pre-Production Testing Process

1. **Load representative data:** match String/Hash/Set/Sorted Set/Streams ratios, TTLs, size distributions, and large keys; avoid benchmarking only tiny few-byte keys/values.
2. **Measure steady state:** key count, RAM, RSS, per-core CPU, p95/p99, request/response bytes, cache hit/miss, IOPS, and disk latency.
3. **Push to peak load:** add clients, concurrent writes, heavy commands, and large payloads; find hot shards and where SLOs start breaking.
4. **Induce background load:** trigger snapshots/rewrites in the test environment, observing COW/RSS, completion times, I/O, and latency impact.
5. **Test HA:** simulate primary or host failure, measuring role-switch time, load on the promoted replica, and ability to provision a new replica.
6. **Test hitting limits:** for caches, verify eviction does not collapse the primary database; for `noeviction`, verify the app handles write errors and alerts fire before filling up.
7. **Restore from backup:** test actual backup files in an isolated environment, measure restore time, and verify data integrity.
8. **Finalize budget and review schedule:** document baseline measurements, projected growth, Redis version/config, headroom, and scaling triggers.

## 11. Common Sizing Mistakes and How to Fix Them

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Redis OOM-killed even before `maxmemory` is reached | COW, RSS fragmentation, buffers, OS, or cgroup ran out of RAM | Measure peak RSS during snapshot/rewrite; lower threshold or allocate more RAM |
| Host has many vCPUs yet p99 stays high | Hot shard, expensive commands, CPU quota, or I/O latency | Inspect per-core CPU, slowlog, key distribution, and throttling |
| AOF rewrite fails while volume still has a little free space | Lacks space for temporary and old files coexisting | Calculate peak disk, expand volume, or adjust rewrite schedule |
| Frequent replica full syncs spike RAM and network | Replica disconnects, undersized backlog, or recovery struggles | Check replication backlog, connectivity, bandwidth, COW, and failure domains |
| Cache remains fast while origin DB overloads when RAM fills | Rising evictions, sudden drop in cache hits | Increase capacity or adjust TTL/eviction, protect downstream with rate limits |
| System is slow after failover despite having replicas | Replica was previously provisioned only for sync load | Size replicas for the primary role they may assume after failover |

## 12. Applied Exercises

**Exercise 1 — RAM for cache.** A Redis cache has `used_memory` of 7 GiB, RSS of 8 GiB, measured peak COW of 2 GiB, OS and agents using 1 GiB, and needs 2 GiB operational reserve. Calculate minimum RAM using the additive budget model. **Hint:** roughly 13 GiB; provisioning a 16 GiB host leaves room to verify under peak load. Before summing, confirm whether COW is already reflected in measured RSS or occurred as a separate peak at another time to avoid double-counting.

**Exercise 2 — Per-shard CPU.** A Cluster has 4 masters, but one shard receives 65% of QPS because the app attaches the same hash tag to many keys. Will adding 4 vCPUs to each host definitely fix high p99? **Hint:** no; you must measure main-thread saturation on that shard, slot/key distribution, and fix hash tagging if business logic permits.

**Exercise 3 — Disk and HA.** A primary has a current AOF of 8 GiB and RDB of 5 GiB; peak rewrite adds 7 GiB and 25% of volume capacity must stay free. The primary's replica is placed on the same host. Calculate minimum disk capacity and identify the HA risk. **Hint:** 8 + 5 + 7 = 20 GiB; keeping 25% free requires at least ~26.7 GiB, so pick a higher storage tier. Placing the replica on the same host fails to survive whole-host loss.

When recording results into operational documentation, include **measurement evidence** (metrics and charts during peak hours), **verified configurations**, and **scaling triggers**. This provides the basis to provision CPU, RAM, and disk according to Redis's true needs while preserving adequate headroom for persistence and recovery.
