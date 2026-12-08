# Memory Budgeting for Replication, Persistence, and Traffic Spikes in Redis

Redis processes data primarily in RAM. Therefore, when designing a cache, counter store, Redis Streams queue, or shared key–value store for Java services, the question is not just **"how many GiB does the dataset occupy?"** but also **"how much memory must be reserved so Redis keeps running during replica sync, AOF rewrite, RDB snapshots, or traffic spikes?"**

Configuring `maxmemory 12gb` on a machine with 12 GiB of RAM is **not** a safe setup. Redis also needs connection buffers, replication backlog, replica/client output buffers, memory during fork and copy-on-write (COW), allocator overhead, memory managed by the OS, and a reserve margin for abnormal loads. Relying solely on `maxmemory`, the application can suffer rising latency, rejected writes, replica disconnects, or process termination by the **OOM killer** right when Redis supposedly looked "not yet full".

This lesson belongs to the **Memory Management and Eviction** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, connecting replication, AOF/RDB, Redis Cluster, TTL, eviction, Java clients, and performance monitoring. The goal is designing an **evidence-based memory budget**, separating data limits from physical RAM limits, estimating baseline costs, defining alert conditions, and testing safely on a Redis lab.

**Principle:** `maxmemory` is **a threshold governing Redis's memory management/eviction policies**, not a hard shield guaranteeing RSS, host RAM, or cgroup memory will never exceed that number.

## 1. Four Memory Layers Commonly Conflated

```mermaid
flowchart TD
    A["Redis key/value and data structures"] --> U["used_memory: Redis allocator accounting"]
    B["Metadata, client/replication buffers, internal state"] --> U
    U --> R["used_memory_rss: resident RAM of the process"]
    F["Fragmentation / allocator pages"] --> R
    R --> H["Host RAM or memory cgroup"]
    C["Fork child + copy-on-write during BGSAVE/BGREWRITEAOF"] --> H
    D["OS/kernel + filesystem page cache + other services"] --> H
```

Each layer answers a different question:

| Layer | Meaning | Example metrics |
| --- | --- | --- |
| **Application data** | Strings/Hashes/Sets/ZSETs/Streams and key metadata | `used_memory_dataset`, sampled key `MEMORY USAGE` |
| **Redis-managed memory** | Data, overhead, internal buffers recorded by Redis allocator | `used_memory`, `used_memory_overhead`, `mem_not_counted_for_evict` |
| **Process resident** | Resident RAM pages of Redis, potentially including fragmentation | `used_memory_rss`, `mem_fragmentation_ratio` |
| **OS/container limit** | RAM allocated to Redis and related OS/cgroup components | Docker/Kubernetes memory limit, RSS/cgroup usage |

**Do not blindly sum fields in `INFO memory`.** Many fields are **sub-components** of `used_memory` or different views of the same allocations. For example, do not add `used_memory_dataset + used_memory_overhead + used_memory` as a total, as you will double-count.

### Why Does Dataset Limit Not Equal Process Limit?

Suppose Redis holds 9 GiB of keys/values while also using replication buffers, allocator metadata, connection buffers, and resident regions not yet returned to the OS. Process RAM can exceed 9 GiB. If a child process is simultaneously writing an RDB/AOF base, the OS must also maintain **copy-on-write** pages copied while Redis continues serving writes.

A system can hit **cgroup OOM** even when the eviction policy is working properly on eligible keys.

## 2. What Does maxmemory Control?

Illustrative configuration:

```conf
maxmemory 9gb
maxmemory-policy allkeys-lru
```

`maxmemory` sets a threshold for Redis to apply eviction policies or reject operations needing additional memory. `maxmemory-policy` determines which keys Redis may delete when needing to free eviction-accounted memory.

Common policies:

| Policy | Keys eligible for selection | Characteristics |
| --- | --- | --- |
| `noeviction` | Does not auto-evict keys for `maxmemory` | Memory-increasing operations may return OOM errors |
| `allkeys-lru` | All keys | Estimates least recently used keys |
| `allkeys-lfu` | All keys | Estimates least frequently used keys |
| `allkeys-random` | All keys | Selects randomly |
| `volatile-lru` | Only keys with TTL | Based on recency within TTL keys |
| `volatile-lfu` | Only keys with TTL | Based on frequency within TTL keys |
| `volatile-ttl` | Only keys with TTL | Prioritizes keys with imminent expiration |
| `volatile-random` | Only keys with TTL | Selects randomly within TTL keys |

If a `volatile-*` policy is used yet **not enough keys have TTLs**, Redis may fail to find eligible victims and certain memory-needing writes will return OOM-style errors. This is not a bug in the eviction algorithm.

### Important Pitfalls

- **Eviction is not a backup.** Evicted keys leave Redis, causing cache misses or state loss if Redis is treated as a source of truth.
- Redis can **temporarily overshoot** the threshold due to large commands, internal costs, or measurement mechanics; `maxmemory` does not block every single allocated byte.
- Eviction may free allocator memory for reuse while **RSS does not drop immediately**, due to allocator/fragmentation.
- `noeviction` does not guarantee data preservation if the OS OOM-kills Redis.
- Do not turn on `allkeys-lru` over non-losable business keys just to silence application error logs.

## 3. mem_not_counted_for_evict: Portion to Budget Beyond the Threshold

Redis reports `mem_not_counted_for_evict` in `INFO memory`. This field shows **an amount of memory excluded from the calculation triggering eviction**. This prevents a harmful feedback loop: Redis evicts keys to cut RAM, deletions generate replication/AOF traffic, buffers grow, triggering further eviction.

```redis
INFO memory
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Mental model:

```text
                       used_memory (Redis allocator)
                         /                 \
    Counted for eviction             Excluded from eviction
    per Redis mechanics              (mem_not_counted_for_evict)

    maxmemory does not automatically cap the second part,
    nor OS RSS/COW/file cache.
```

**Do not interpret `mem_not_counted_for_evict` as total memory needing reservation.** It is merely a metric Redis exposes for components excluded from eviction math under the current version and buffer architecture. It **does not automatically include all RSS fragmentation, child-process COW, or OS page cache**.

### Interpretation Example, Not an Absolute Accounting Formula

```text
maxmemory                 = 9 GiB
used_memory               = 9.5 GiB
mem_not_counted_for_evict = 0.8 GiB

Some memory is excluded from eviction accounting.
used_memory > maxmemory does not by itself prove Redis
is ignoring configuration or leaking memory.
```

To conclude, inspect **all related fields**, timestamps, eviction policy, RSS, cgroup, and background tasks. Never deploy a context-free alert saying "`used_memory > maxmemory` = memory leak".

## 4. Replication Needs RAM Even When the Dataset Stops Growing

Redis replication needs more than memory for keys on primaries/replicas. It also needs buffers and state to transmit and maintain the replication stream.

```mermaid
flowchart LR
    P["Primary: data + stream"] --> B["Replication backlog"]
    B --> R1["Replica 1"]
    B --> R2["Replica 2"]
    P --> O["Connection/output buffers"]
    O --> R1
    O --> R2
```

Major load sources:

1. **Replication backlog:** holds recent stream history so disconnected replicas can catch up via partial resync.
2. **Replica client/output buffers:** when a replica lags on reading or the network stalls, unsent data accumulates.
3. **Full resynchronization:** when the backlog is insufficient, primary/replica must transfer a snapshot plus ongoing mutations.
4. **Replica data memory:** dedicated replica nodes also need memory for the replicated dataset, overhead, and sync work.
5. **Failover:** a replica promoted to primary will serve read/write traffic and new buffers, not merely hold a passive copy.

**Do not calculate replica memory by dividing primary dataset by replica count.** A full replica needs capacity for the data it replicates; adding replicas raises **system-wide RAM cost**, even though each individual node does not hold other shards' data.

### INFO replication and INFO memory

```redis
INFO replication
INFO memory
```

In `INFO memory`, relevant fields can include `mem_replication_backlog`, `mem_total_replication_buffers`, `mem_clients_slaves`, or equivalent names by version. Redis 7+ changed how certain replication buffers are shared/managed; **do not blindly sum all these fields together** to estimate RAM, as overlaps may exist.

## 5. Estimating Replication Backlog from Write Stream Rate

The backlog holds replication stream bytes, **not** a fixed key count. It can be estimated as:

\[
\text{needed backlog} \approx
\text{replication bytes/s rate}
\times \text{maximum replica outage duration to tolerate}
\]

For example, if the primary produces an average **4 MiB/s** replication stream and you want a replica disconnected for **30 seconds** to still attempt partial resync:

\[
4\ \text{MiB/s}\times 30\ \text{s}=120\ \text{MiB}
\]

If write traffic occasionally triples, a 120 MiB backlog may fall short. Add a safety multiplier after measuring **actual peaks**, not averages alone.

```redis
CONFIG GET repl-backlog-size
CONFIG GET repl-backlog-ttl
INFO replication
```

| Metric | Interpretation |
| --- | --- |
| `repl_backlog_size` | Configured buffer capacity |
| `repl_backlog_histlen` | History bytes currently retained |
| `repl_backlog_first_byte_offset` | Earliest byte offset still in backlog |
| `sync_partial_ok` / `sync_full` in `INFO stats` | Track partial/full resyncs over time |

A **larger backlog** reduces full resync frequency during brief network blips, yet **consumes more RAM**. Never raise it by several GiBs on a primary hugging memory limits just to cut full syncs; budget it explicitly and measure the payoff.

### Backlog Cannot Fix an Overly Slow Replica

If a replica processes slower than the primary produces stream bytes over an extended period, the offset gap widens; buffers can hit limits or the replica reconnects. Raising the backlog only **extends replayable history**, never boosting the replica's CPU or network.

## 6. Output Buffers When Replicas or Clients Read Slowly

A Redis primary can produce thousands of replies per second while a client or replica drains its socket slowly. Pending replies and replication data **waiting to be sent** grow buffers.

```text
Primary generates data fast
      |
      v
Output / replication buffers grow
      |
      +--> Replica keeps up: buffer drains
      |
      +--> Replica slow or network congested:
            buffer can hit limit, connection closed
```

Related configuration:

```redis
CONFIG GET client-output-buffer-limit
INFO clients
INFO memory
CLIENT LIST
```

`CLIENT LIST` can identify connections with abnormal output buffers; field names and meanings vary by Redis version. **Use only with administrative authorization**, as it can expose client addresses and sensitive operational metadata.

Do not rush to raise `client-output-buffer-limit` sky-high to "prevent disconnects". Doing so can trade replica reconnects for **primary OOM**. Fix root causes such as network, disk, CPU, long pauses, or slow reply consumers.

### Hot Key Reads Also Impact Output Buffers

A single `GET` returning a 10 MiB payload or `HGETALL` returning hundreds of thousands of fields pushes massive memory/bandwidth across the connection. Low-CPU commands with **giant replies** still create pressure; bound payloads, paginate, and query selectively.

## 7. Full Resync Can Trigger RAM Peaks

When a new replica joins or lacks backlog for partial resync, the primary may have to create/stream a snapshot for full resynchronization.

```mermaid
sequenceDiagram
    participant P as Primary
    participant R as Replica
    R->>P: Connect / PSYNC
    P-->>R: FULLRESYNC if partial unavailable
    Note over P: May fork to generate RDB snapshot
    P-->>R: Stream snapshot / baseline data
    Note over P: Writes continue, must buffer new mutations
    R->>R: Load snapshot and apply stream
    R-->>P: ACK offset
```

Concurrent costs that can arise together:

- **Fork/COW on primary:** memory peak while building snapshot and accepting new writes.
- **Replication buffers:** holding mutations generated during synchronization.
- **Replica RAM:** must load the dataset and allocate extra memory during sync.
- **Network and disk:** transferring data images, raising latency.

**Diskless replication** changes how the RDB is created/streamed (avoiding writing an intermediate snapshot file on disk), yet **does not mean zero fork or zero COW memory**. Check config, version, and the actual full-sync method.

### Planning When Adding Replicas

Do not attach multiple replicas simultaneously at peak hours while sizing solely from idle memory. Budget for **the initial full sync**, concurrent write traffic during sync, and per-node peak memory. In Redis Cluster, adding replicas to a shard adds load to **that shard's primary**.

## 8. RDB BGSAVE: Fork and Copy-on-Write Are Real Costs

When Redis builds an RDB snapshot with `BGSAVE` on an OS supporting `fork`, a child process sees a point-in-time memory image. Initially many pages are shared between parent and child. Yet as the parent modifies data, **copy-on-write** copies modified memory pages.

```text
Before BGSAVE:
  Redis parent -> RAM pages A, B, C, D

After fork:
  Parent + Child both reference shared pages

While child writes snapshot:
  Parent modifies page B -> OS creates copy B'
  Parent modifies page C -> OS creates copy C'

Extra RAM ~ COW pages, not just new keys.
```

Influencing factors:

1. Write rate and number of memory pages modified while snapshot runs.
2. Duration of snapshot creation.
3. Dataset size, allocator, and OS page management.
4. Disk/volume speed and I/O contention.
5. Transparent Huge Pages (THP) policy and host memory settings.
6. Timing when multiple background tasks overlap across **multiple nodes on the same machine**.

**COW does not equal "dataset doubles on every BGSAVE".** With light writes, many pages remain shared; with heavy writes or slow snapshots, peak memory can surge. Measure on your real workload.

### Measuring Inside Redis

```redis
INFO persistence
INFO memory
```

Useful fields by version: `rdb_bgsave_in_progress`, `rdb_last_cow_size`, `current_cow_size`, `current_cow_peak`, and fork duration. Post-task metrics are **history of the last completed task**, not a guarantee future runs stay identical.

## 9. AOF Rewrite Also Requires COW Headroom

AOF helps Redis recover data after restarts per durability policy. Yet the AOF file grows over time; `BGREWRITEAOF` produces a more compact representation of current state.

```redis
CONFIG GET appendonly
CONFIG GET appendfsync
INFO persistence
BGREWRITEAOF
```

**Only run `BGREWRITEAOF` here in a lab**, never arbitrarily in production. Rewrites can fork a child process and incur COW just like snapshots. It also introduces:

- I/O writing base AOF and incremental AOF.
- AOF/replication buffering per Redis version management.
- CPU, allocator, and copy-on-write load as the parent keeps serving writes.
- Temporary disk space/AOF component overhead during rewrite.

Redis 7+ typically uses **multi-part AOF** with base, incremental, and manifest files. Never manually delete files upon seeing multiple AOF files, and never assume a successful rewrite automatically shrinks process RAM.

### Why Can Persistence and Replication Peaks Coincide?

```text
12:00  Workload spikes sharply
12:01  Replica drops link, then reconnects
12:02  Full resync triggers on primary
12:03  AOF rewrite or snapshot triggers/runs

Needed RAM includes dataset + replication state + COW + buffers + margin.
```

Redis has scheduling rules for background jobs; **never assume all fork tasks run concurrently**. Still, memory and I/O demand across **consecutive or overlapping phases in the same incident window**, plus other host processes, can push the system to its limit.

## 10. Distinguishing used_memory, used_memory_rss, and Fragmentation

```redis
INFO memory
MEMORY STATS
```

Commonly used fields:

| Field | Accurate reading |
| --- | --- |
| `used_memory` | Memory accounted by Redis's allocator |
| `used_memory_human` | Same value in human-readable form |
| `used_memory_peak` | Peak memory ever recorded by Redis allocator |
| `used_memory_dataset` | Estimated portion dedicated to data |
| `used_memory_overhead` | Redis overhead as classified by the version |
| `used_memory_rss` | Resident memory of the Redis process |
| `mem_fragmentation_ratio` | Diagnostic ratio related to fragmentation/RSS |
| `mem_fragmentation_bytes` | Fragmentation-related gap per Redis's definition |
| `allocator_frag_ratio` / `allocator_rss_ratio` | Allocator fragmentation/residency details if exposed |
| `mem_not_counted_for_evict` | Memory Redis excludes from part of eviction math |
| `maxmemory` | Configured memory management threshold |
| `maxmemory_policy` | Active eviction policy |

Do not take a high `mem_fragmentation_ratio` on a tiny instance as proof of a "200% RAM leak". Fixed overhead skews ratios when datasets are tiny. Also never assume RSS always drops immediately upon `DEL` or `UNLINK`: the allocator may hold pages for reuse, alongside OS page cache/fragmentation.

### Approach When Suspecting a Memory Leak

1. Inspect **trends over time**, not one snapshot.
2. Separate `used_memory_dataset` growth from valid keys vs. overhead/buffer growth.
3. Check whether `used_memory_rss` and cgroup usage climb together.
4. Check client counts, replication lag, output buffers, AOF rewrites, and full syncs.
5. Check keys missing TTL, untrimmed Streams, giant Hashes/ZSETs, and unbounded key creation.
6. Call it a "memory leak" only after ruling out valid data growth, retained pages, and transient buffers.

## 11. Traffic Spikes: New Keys, New Requests, and New Buffers

A course enrollment opening can hit Redis with **multiple simultaneous RAM drivers**:

```text
Learner traffic surges
       |
       +--> Many new cache keys SET
       +--> Hot counters INCR'd
       +--> Enrollment Streams XADD'd
       +--> Large GET/HGETALL responses
       +--> Java pools open extra connections
       +--> Replicas must receive faster replication stream
       +--> Synchronized TTL expirations push misses to source
```

Impacts:

- Dataset grows and hits `maxmemory`.
- Rising eviction causes **cache miss amplification** and extra database load.
- Untrimmed Streams/Lists or giant Hashes/ZSETs consume heavy RAM.
- Replication backlog wraps faster, making recently disconnected replicas fail partial resync.
- Client/replica output buffers climb.
- Forks during high write rates drive large COW peaks.
- Request timeouts can cause retry storms, duplicating side effects if `INCR`/`XADD` retries are non-idempotent.

**Do not budget solely for new key counts.** A read surge returning huge responses can pressure buffers/network even when key count stays flat.

## 12. Capacity Planning Formula: A Budget, Not Mechanical Addition

A conservative planning model:

\[
\begin{aligned}
M_{\text{limit}} \gtrsim\;&
M_{\text{Redis counted}}
+ M_{\text{extra buffers}}\\
&+ M_{\text{peak COW}}
+ M_{\text{OS/cache/overhead}}
+ M_{\text{burst margin}}
\end{aligned}
\]

Where:

- `M_limit`: actual memory budget dedicated to Redis in host/cgroup.
- `M_Redis counted`: portion governed near `maxmemory` by Redis mechanics, not just key payloads.
- `M_extra buffers`: portion excluded from baseline eviction/memory budget math.
- `M_peak COW`: reserve for snapshot/rewrite/full-sync forks under ongoing writes.
- `M_OS/cache/overhead`: process and related OS/cgroup costs not counted in prior lines.
- `M_burst margin`: safety cushion for abnormal variance, calibrated against observed peaks.

**This is a budgeting formula with non-overlapping line items**, not a recipe to sum raw `INFO` fields directly. On Linux, Docker, and Kubernetes, RSS, allocator, and cgroup file cache metrics can **overlap**; pick one consistent reference frame to prevent double counting.

### Example Redis Machine with a 16 GiB Budget

Assume numbers are **hypothetical design estimates for discussion**, not universal recommended configs:

| Budget line item | Planned |
| --- | ---: |
| Portion controlled by Redis near `maxmemory` | 9 GiB |
| Additional buffers/overhead not in line above | 1 GiB |
| Peak COW during fork under test workload | 2 GiB |
| OS/cgroup/cache share not in other items | 1 GiB |
| Safety margin for bursts and variance | 3 GiB |
| **Total budget** | **16 GiB** |

Choosing `maxmemory` = 9 GiB does not mean Redis "only uses 9 GiB". During incidents, room is needed for the remaining lines. If live measurements reveal larger buffers or COW than assumed, **lower `maxmemory`, add RAM, or adjust workload/topology**.

### Do Not Use One Fixed Multiplier for Every Workload

A "always leave exactly 20%" rule is unreliable across all Redis deployments:

- Mostly read-only dataset without frequent rewrites: COW can be tiny.
- Heavy-update workload during `BGSAVE`: COW can be huge.
- Primary with multiple slow replicas: buffer pressure can be high.
- Node mid-restore/full-sync: resident memory and disk/network need different headroom.
- Redis sharing host with other containers: total cgroup/host can hit limits before Redis.

**Measure under peak workloads**, capture high percentiles/background-task peaks, and pick margins per business risk rather than sizing from a quiet morning for Black Friday.

## 13. Docker, Kubernetes, OOM Killer, and Container Limits

Compare at least three scopes:

```text
Redis maxmemory
       !=
Redis process RSS
       !=
cgroup or pod memory usage / limit
       !=
Total usable host RAM
```

A container with `--memory 512m` while Redis has `--maxmemory 512mb` is risky: beyond keys/values there are buffers, allocator overhead, page cache, and COW. The cgroup can hit its limit and the kernel can kill the process **regardless of eviction policy**.

In Kubernetes, inspect:

- Memory **requests** for scheduler placement.
- Memory **limits** and OOM-kill behavior when exceeded.
- Number of Redis processes per pod, sidecars, or other services sharing the budget.
- `OOMKilled`/restart counts, probes, and persistence recovery readiness.
- Node pressure and anti-affinity so primary/replica avoid landing on the same host/zone.

**Avoid overly aggressive liveness probes while Redis is forking/full-syncing**, which can trigger restart loops that worsen the state. Probes should distinguish transient latency from truly dead processes.

### Linux fork, Overcommit, and THP

Redis provides Linux operational guidance on `vm.overcommit_memory` and Transparent Huge Pages (THP). These settings affect fork success and COW. However, **never change sysctl/THP on shared hosts just for a lab**: they affect the whole system and require proper ops privileges/procedures.

If Redis logs fork failures or abnormal COW spikes, inspect RAM/cgroup, kernel settings, THP, storage, and platform policies before adjusting.

## 14. Redis Cluster: Each Primary/Replica Needs Its Own Headroom

Redis Cluster partitions 16,384 slots across primaries. When capacity planning, **do not simply divide total keys evenly across primaries**. One primary holding a hot slot, giant Stream, or huge Hash can consume far more RAM/CPU than others.

```mermaid
flowchart LR
    A["Primary A: many hot keys"] --> R1["Replica A"]
    B["Primary B: average"] --> R2["Replica B"]
    C["Primary C: light load"] --> R3["Replica C"]
    D["Shard migration / failover"] -.-> A
    D -.-> B
    D -.-> C
```

Budget **per shard**:

| Component | Why it must be budgeted |
| --- | --- |
| Each shard's primary | Real dataset and write traffic |
| Each shard's replica | Equivalent dataset, sync/full resync, and promotion |
| Hot hash slots | Uneven RAM/CPU distribution |
| Resharding | `MIGRATE` key/slot, buffers, network, and latency |
| Failover | Replica takes primary load; new nodes may resync |
| Rebalancing | Headroom required on the **target** node before migrating |

If a node sits at 90% RAM and needs to absorb slots from another node, `cluster_state:ok` does not prove the rebalance has enough memory.

### Reduce Skew Before Adding RAM

- Offload hot reads with a Java L1 cache using TTL/invalidation.
- Avoid overly broad hash tags dumping an entire tenant into one slot.
- Partition Streams/leaderboards if semantics allow.
- Tune TTLs and retention, trimming Streams appropriately.
- Redesign keys when one key/slot cannot be split by resharding alone.

## 15. Choosing Eviction Policies by Data Class and Loss Impact

Redis often holds diverse data types in one system:

| Key type | Eviction allowed? | Risk if deleted |
| --- | --- | --- |
| Metadata cache rebuildable from DB | Usually yes | Cache misses raise DB load |
| Query results / HTML fragments | Usually yes | Extra rendering time |
| Redis-only login sessions | Contract-dependent | Users get logged out/sessions lost |
| Distributed locks | Must not be arbitrarily evicted | Breaks synchronization semantics |
| Business counters | If source of truth: no | Data loss |
| Redis Streams with unprocessed events | Must not be treated as disposable cache | Lost events and processing state |
| Permission/token revocation data | Requires strict policy | Wrong authorization if lost/stale |

**No single eviction policy works cleanly for an instance mixing disposable cache and non-losable state.** In many systems, **separate Redis cache** from **Redis state/queues** into instances/clusters with distinct budgets, persistence, and alerts.

For critical stores, `noeviction` fails memory-requiring commands rather than dropping keys; yet that requires the application to **handle write errors/shed load**, never treating write rejections as harmless.

## 16. Java Clients: Avoid Compounding Pressure When Redis Lacks RAM

In Java, retries, pipelines, connection pools, and cache-aside can amplify incidents:

```text
Redis runs out of headroom
   |
   +--> SET returns OOM / timeout
   +--> Java retries 10 times immediately
   +--> QPS spikes, connection buffers swell
   +--> P99 degrades, upstream overloads too
```

A well-behaved client layer should:

1. Cap **max connections**, pending requests, and total wait time.
2. Enforce timeouts, backoff + jitter, and retry budgets; **never retry infinitely**.
3. Classify Redis OOM errors, unknown-outcome timeouts, `READONLY`/failover, and network errors.
4. **Never blindly retry `INCR`, `XADD`, or side-effecting ops** when execution outcome is uncertain.
5. Use L1 caches and bounded batching/pipelining to cut requests without **pushing giant batches** that bloat output buffers.
6. Apply circuit breakers/rate limits at the API or producer when Redis is under stress.
7. Log request IDs and metrics, never full sensitive payloads/keys.
8. When Redis caches evict heavily, throttle cache misses to protect the database from stampedes.

### Java Jedis Reading Metrics Without Altering Config

```java
import redis.clients.jedis.Jedis;
import java.util.HashMap;
import java.util.Map;

public class RedisMemorySnapshot {
    static Map<String, Long> parseNumericInfo(String info) {
        Map<String, Long> result = new HashMap<>();
        for (String line : info.split("\\r?\\n")) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            int separator = line.indexOf(':');
            if (separator <= 0) continue;
            String key = line.substring(0, separator);
            String value = line.substring(separator + 1).trim();
            try {
                result.put(key, Long.parseLong(value));
            } catch (NumberFormatException ignored) {
                // Skip non-numeric fields such as maxmemory_human.
            }
        }
        return result;
    }

    public static void main(String[] args) {
        // Endpoint is illustrative. Configure TLS/ACL/timeouts in practice.
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            Map<String, Long> m = parseNumericInfo(jedis.info("memory"));
            for (String name : new String[] {
                    "used_memory", "used_memory_rss", "maxmemory",
                    "mem_not_counted_for_evict", "used_memory_peak"
            }) {
                if (m.containsKey(name)) {
                    System.out.println(name + "=" + m.get(name));
                } else {
                    System.out.println(name + "=UNKNOWN");
                }
            }
        }
    }
}
```

Illustrative Jedis example; connection, auth, TLS, module, and dependency setups vary by version. **Never default missing fields to 0**: there is a critical difference between "Redis did not expose this metric" and "metric equals 0". For Redis Cluster, collect metrics **from each node/shard**, not only a single entry node.

## 17. Monitoring: Alert Thresholds Grounded in Real Headroom

Dashboards need multiple layers:

| Group | Suggested metrics | Signals to watch |
| --- | --- | --- |
| Dataset | `used_memory_dataset`, keyspace | Unexpected data growth |
| Eviction | `evicted_keys` in `INFO stats` | Rising evictions, rising cache misses |
| Eviction budget | `maxmemory`, `maxmemory_policy`, `mem_not_counted_for_evict` | Data nearing limit, uncounted buffers |
| Process RSS | `used_memory_rss` and cgroup memory | Approaching OOM limit |
| Fragmentation | `mem_fragmentation_ratio` and allocator stats | High RSS despite stable data |
| Replication | `INFO replication`, backlog, replica lag | Full syncs and output pressure |
| Persistence | `INFO persistence`, COW, rewrite/snapshot | Memory peaks during fork |
| Clients | `connected_clients`, output buffers | Connection growth or slow readers |
| Latency | Redis/Java p95/p99, `LATENCY LATEST` | Tail latency under memory/disk load |
| OS | RAM/cgroup usage, OOMKilled, swap, page cache | Imminent OS process kill |
| Workload | QPS, read/write ratio, top keys, payloads | True root cause of pressure |

**Never rely solely on `used_memory / maxmemory` for alerts.** It misses uncounted eviction memory, RSS, COW, and OS memory. A system with relatively low `used_memory` can still die from RSS/cgroup exhaustion or fork failures.

### Starter Alert Suite to Calibrate

- **Warning** when cgroup memory usage climbs steadily and remaining margin to limit nears previously observed COW peaks.
- **Warning** when `mem_not_counted_for_evict`/replication buffers grow abnormally.
- **Warning** when `evicted_keys` spikes alongside cache misses and DB load.
- **Warning** when `aof_rewrite_in_progress` or `rdb_bgsave_in_progress` runs longer than baseline with high COW peaks.
- **Critical** upon `OOMKilled`/restarts, Redis write OOMs, or repeated persistence/fork failures.
- **Critical** when replicas lag behind and continuous full syncs threaten primary OOM.

Exact percentage thresholds must come from benchmarks, peak write traffic, memory limits, SLOs, and your system's margins. Never declare "80% is safe for every Redis"—20% of 512 MiB and 20% of 64 GiB are vastly different amounts of headroom.

## 18. Runbook When RAM Spikes Suddenly

Before changing configs or restarting, capture **timestamp, scope, and all metric layers**:

```redis
INFO memory
INFO stats
INFO clients
INFO replication
INFO persistence
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET repl-backlog-size
CONFIG GET client-output-buffer-limit
```

A controlled mitigation sequence:

1. **Identify pressure source:** dataset, replication buffers, client output, COW, fragmentation, or other cgroup consumers.
2. **Shed load safely:** rate-limit producers/clients, shrink oversized responses, curb cache stampedes; preserve business correctness first.
3. **Check persistence:** AOF write/rewrite, RDB snapshots, disk space, fork failures; never disable AOF blindly.
4. **Check replication:** links, output buffers, full syncs, backlog; never simply raise buffer limits to mask slow replicas.
5. **Assess eviction:** allowed key loss, `maxmemory-policy`, eviction rate, write OOMs.
6. **Add headroom or separate workloads** if capacity is genuinely insufficient.
7. **Monitor recovery:** RSS/cgroup, p99, replica links, AOF, read/write latency, business data integrity.
8. **Capture lessons:** update memory budgets and test scenarios for the next peak.

**Never reflexively run `FLUSHALL`/`FLUSHDB`, restart, or weaken security policies just to lower RAM.** Those actions destroy data or trigger a stampede that re-populates caches and overloads the system again.

## 19. Docker Lab: Testing maxmemory, Eviction, and Headroom

This lab uses **two dedicated Redis containers** with memory limits and no ports published to the host. Commands below are **hands-on instructions**, not pre-captured output.

### Step A — Create Network, Primary, and Replica

On a host with Docker:

```bash
docker pull redis:7.4
docker network create redis-memory-lab-net

docker run --name redis-memory-primary-lab --rm \
  --network redis-memory-lab-net --memory 512m \
  -d redis:7.4 redis-server \
  --maxmemory 192mb --maxmemory-policy allkeys-lru \
  --repl-backlog-size 16mb \
  --appendonly yes --appendfsync everysec --save "" \
  --protected-mode no

docker run --name redis-memory-replica-lab --rm \
  --network redis-memory-lab-net --memory 512m \
  -d redis:7.4 redis-server \
  --replicaof redis-memory-primary-lab 6379 \
  --maxmemory 192mb --maxmemory-policy allkeys-lru \
  --appendonly yes --appendfsync everysec --save "" \
  --protected-mode no
```

**Safety:** `--protected-mode no` is acceptable solely inside an **isolated lab Docker network with no published ports and no untrusted network exposure**. Never use this in production or expose Redis to the Internet. Verify combined 512 MiB limits fit your host/Docker memory before running; never run stress tests on low-RAM machines.

`--maxmemory 192mb` is intentionally lower than `--memory 512m` to **reserve headroom**. That 320 MiB gap does not guarantee safety under arbitrary workloads; it is simply a lab setup for observation.

### Step B — Read Both Redis and cgroup Baselines

```bash
docker exec redis-memory-primary-lab redis-cli PING
docker exec redis-memory-replica-lab redis-cli PING

docker exec redis-memory-primary-lab redis-cli CONFIG GET maxmemory
docker exec redis-memory-primary-lab redis-cli CONFIG GET maxmemory-policy
docker exec redis-memory-primary-lab redis-cli INFO memory
docker exec redis-memory-primary-lab redis-cli INFO replication
docker exec redis-memory-primary-lab redis-cli INFO persistence
docker exec redis-memory-replica-lab redis-cli INFO replication

docker stats --no-stream redis-memory-primary-lab redis-memory-replica-lab
```

Compare `used_memory`, `used_memory_rss`, `mem_not_counted_for_evict`, `maxmemory`, and Docker stats. **Do not force numbers to sum identically**, as accounting scopes differ.

### Step C — Create Sample Data and Observe

```bash
docker exec redis-memory-primary-lab redis-cli SET lab:memory:course:42 "Redis"
docker exec redis-memory-primary-lab redis-cli HSET lab:memory:stats:42 students 100 completed 23
docker exec redis-memory-primary-lab redis-cli SET lab:memory:temporary "expires" EX 60

docker exec redis-memory-primary-lab redis-cli INFO memory
docker exec redis-memory-replica-lab redis-cli GET lab:memory:course:42
```

The replica may need a moment to synchronize. If `GET` on the replica does not return the value right away, check `master_link_status`/`master_sync_in_progress` instead of assuming data loss.

### Step D — Lab Only: Lower maxmemory to Observe Eviction

**Never lower `maxmemory` in production.** In the lab, alter at runtime:

```bash
docker exec redis-memory-primary-lab redis-cli CONFIG SET maxmemory 6mb
docker exec redis-memory-primary-lab redis-cli CONFIG GET maxmemory
docker exec redis-memory-primary-lab redis-cli INFO stats
```

Generate a **bounded** write load using the container's `redis-benchmark`. This runs ~12,000 `SET` operations with 1 KiB payloads and random keys; unique key count may be lower than total operations:

```bash
docker exec redis-memory-primary-lab redis-benchmark \
  -h 127.0.0.1 -p 6379 -t set \
  -n 12000 -r 20000 -d 1024 -c 4 -q
```

`redis-benchmark` uses its own sample keys. **Run only inside the isolated lab Redis**, as it writes data and can trigger eviction across the lab database. Do not expect a fixed evicted key count, as overhead, version, and sampling affect outcomes.

Verify:

```bash
docker exec redis-memory-primary-lab redis-cli INFO memory
docker exec redis-memory-primary-lab redis-cli INFO stats
docker exec redis-memory-primary-lab redis-cli INFO replication
docker stats --no-stream redis-memory-primary-lab redis-memory-replica-lab
```

Expect `evicted_keys` to climb upon hitting the limit. **If eviction hasn't started yet**, do not immediately crank load infinitely; first read `used_memory`, `maxmemory`, and how many actual keys were created. RSS may not drop with evicted key count.

### Step E — Observe AOF Rewrite and COW While Lab Has Headroom

Before testing rewrite, **restore a wider `maxmemory` in the lab**:

```bash
docker exec redis-memory-primary-lab redis-cli CONFIG SET maxmemory 192mb
docker exec redis-memory-primary-lab redis-cli BGREWRITEAOF
docker exec redis-memory-primary-lab redis-cli INFO persistence
docker exec redis-memory-primary-lab redis-cli INFO memory
docker stats --no-stream redis-memory-primary-lab redis-memory-replica-lab
```

`BGREWRITEAOF` initiates background work; `INFO persistence` may show the rewrite **in progress**. Conclude success only after final state shows completion. Small lab datasets can produce **very low COW**, so never treat this as a substitute for measuring high-write-rate production.

Never drive unbounded load concurrently to force COW on weak hosts. If rewrite fails due to memory/disk, stop the test and check logs/cgroup rather than retrying repeatedly.

### Step F — Inspect Replica and Clean Up Lab

```bash
docker exec redis-memory-primary-lab redis-cli INFO replication
docker exec redis-memory-replica-lab redis-cli INFO replication
docker exec redis-memory-primary-lab redis-cli INFO memory
docker exec redis-memory-replica-lab redis-cli INFO memory
```

The two nodes can differ in `used_memory`/RSS due to roles and buffers even with replicated datasets. Never assume a replica has **byte-for-byte identical RAM to the primary**.

Clean up strictly the resources created for this exercise:

```bash
docker stop redis-memory-replica-lab
docker stop redis-memory-primary-lab
docker network rm redis-memory-lab-net
```

Both containers use `--rm` with no attached volumes, so lab data discards on stop. **Only stop containers/networks you created.** Never run `FLUSHALL`/`FLUSHDB` on other systems or copy weak Docker security settings to production.

## 20. Real-World Problems and Architectural Choices

### Scenario A — Dataset Uses 70% of maxmemory, RSS Hugs cgroup Limit

Redis `used_memory` hasn't hit `maxmemory`, yet cgroup reports very little free RAM; `mem_not_counted_for_evict` and output buffers are climbing due to a slow replica.

**Mitigation:** inspect replica network/CPU, buffer limits, RSS, and COW; shed load or increase headroom. **Merely raising `maxmemory` can trigger OOM sooner.**

### Scenario B — BGSAVE Causes Redis to Be OOMKilled

Normally the process runs smoothly, yet when `BGSAVE` overlaps heavy writes, COW spikes and the cgroup runs out of memory.

**Mitigation:** inspect `rdb_last_cow_size`, snapshot progress, peak write rate, host cgroup, and disk speed; lower `maxmemory` or add RAM, and adjust snapshot/load schedules with evidence. Never delete RDB/AOF to save RAM.

### Scenario C — Evicted Keys Spike, PostgreSQL Overloads

Redis runs cache-aside, `allkeys-lru` evicts keys nonstop during course registration peaks; Java apps miss cache and flood PostgreSQL concurrently.

**Mitigation:** add appropriate headroom, optimize TTLs, add L1 cache/single-flight, rate-limit refills, and inspect hot keys. Switching eviction policy alone does not cure a cache stampede.

### Scenario D — Untrimmed Streams and noeviction Returns OOM

The system uses Redis Streams as a job queue. Producers continuously `XADD`, consumers lag, and retention is unchecked; `used_memory` hits the limit and writes fail.

**Mitigation:** measure throughput, PEL, and retained entries; apply suitable `XTRIM`/retention policies, add consumers/capacity, and confirm whether business allows deleting processed entries. Never enable `allkeys-lru` to randomly drop unprocessed events.

### Scenario E — Adding a Replica Triggers Full Sync and Latency Spike

The primary sits near RAM limits and ops adds a replica at peak hours. Full resync plus write traffic generates COW/buffers spiking primary latency.

**Mitigation:** reserve memory before adding replicas, measure replication backlog, full syncs, COW, network, and disk; test on staging and schedule carefully. Never assume adding a replica only costs RAM on the replica.

### Scenario F — Balanced Cluster RAM Yet One Shard Repeatedly OOMs

One large tenant shares one hash tag, creating a giant Hash and a Stream; that shard is both RAM-heavy and write-hot.

**Mitigation:** measure per-shard, adjust keys/partitioning by workload, apply retention, and reshard safely. Rebalancing free slots **cannot split a single hot key**.

## 21. Deployment and Operations Checklist

1. Classify whether Redis is **disposable cache** or holds **non-losable business data**; separate instances when needed.
2. Pick `maxmemory` **below** real RAM limits based on measured overhead/buffers/COW rather than a fixed percentage.
3. Read `INFO memory` and distinguish `used_memory`, `used_memory_rss`, and `mem_not_counted_for_evict`.
4. Size replication backlog by **bytes/s and outage duration**, not key count.
5. Monitor output buffers, replica lag, and full resyncs; avoid unbounded buffer limits.
6. Reserve COW headroom for `BGSAVE`/`BGREWRITEAOF` and new replica/backup syncs.
7. Maintain headroom for bursts, synchronized TTL expirations, cache stampedes, and retry storms.
8. Evaluate `maxmemory-policy` by **business impact of key loss**.
9. Monitor both Redis and host/cgroup: RSS, `OOMKilled`, page cache, fragmentation, CPU, disk, and network.
10. In Redis Cluster, budget **per primary and replica**, not just cluster totals.
11. Never treat replication, AOF, and eviction as interchangeable substitutes.
12. Java clients must enforce timeouts, backpressure, pool bounds, and idempotent retries.
13. Test specifically during replica full sync, AOF rewrite, peak writes, and failover.
14. Maintain runbooks for handling OOM/eviction **without blindly deleting data**.
15. Periodically compare observed peaks against budgets and update alert thresholds.

## 22. Self-Check Questions

1. Why is `maxmemory 12gb` on a machine with only 12 GiB of RAM unsafe?
2. Distinguish `used_memory`, `used_memory_rss`, and cgroup memory.
3. Does `mem_not_counted_for_evict` represent all memory outside the Redis dataset?
4. Why can Redis consume RAM above `maxmemory` while the eviction policy still works properly?
5. With `volatile-lru` when most keys have no TTL, what can write commands encounter?
6. Why does `noeviction` not guarantee Redis will not be OOMKilled?
7. Does the replication backlog retain keys or stream bytes? Estimate preliminary backlog for 4 MiB/s and 30 seconds.
8. Why can increasing the backlog cut full resyncs yet raise the memory budget?
9. If a replica reads slowly, what can happen to primary output buffers and connections?
10. What memory pressure can full sync place **on the primary**, beyond replica RAM?
11. Does copy-on-write during `BGSAVE`/`BGREWRITEAOF` always double the dataset? What does it depend on?
12. Why does diskless replication not mean "zero COW needed"?
13. Why might Redis RSS not drop immediately after `DEL` or mass key eviction?
14. Why does directly adding `used_memory + used_memory_dataset + mem_replication_backlog` easily double-count?
15. Which metrics must be gathered before concluding Redis has a memory leak?
16. When cache misses spike due to eviction, why can PostgreSQL overload too?
17. Should a Stream holding unprocessed events use `allkeys-lru` like metadata caches?
18. Why do replicas also need memory headroom when about to be promoted to primary?
19. In Redis Cluster, why does balancing slot counts not guarantee balanced RAM/headroom?
20. Near OOM, what bug can infinite Java `INCR` retries cause?
21. Why is alerting solely on `used_memory/maxmemory` insufficient?
22. Does a lab `docker stop` with AOF-enabled Redis prove resilience to power loss?
23. When memory climbs during an AOF rewrite, which Redis/OS metrics would you compare to find the cause?

**Remember:** Redis needs an **overall RAM budget**, not just `maxmemory`. Replication backlog and output buffers, AOF/RDB, fork/COW, allocator fragmentation, OS/cgroup memory, and traffic bursts can all drive RSS above the data portion governed by eviction. `mem_not_counted_for_evict` exposes part of the buffers outside eviction math yet **never replaces RSS/COW measurements**. Choose eviction policies by allowed data loss, budget headroom for every primary/replica, monitor peak memory, and test full sync/rewrite/bursts in a lab. When Redis stores business state, **adding RAM does not replace backups, persistence, idempotency, or data governance**.

### Official References

- [Redis key eviction and maxmemory](https://redis.io/docs/latest/develop/reference/eviction/).
- [INFO — memory, clients, persistence, stats](https://redis.io/docs/latest/commands/info/).
- [MEMORY STATS — detailed RAM statistics](https://redis.io/docs/latest/commands/memory-stats/).
- [Redis persistence — RDB, AOF, and fork/COW](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
- [Redis replication — backlog and full/partial synchronization](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [BGREWRITEAOF — background AOF rewrite](https://redis.io/docs/latest/commands/bgrewriteaof/).
- [Redis Cluster — shard/replica architecture and scaling](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/).
