# Impact of Persistence, Fork, Fsync, and Replication on Redis Performance

> **Chapter:** Performance  
> **Service:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Scope:** Redis Open Source, String/Hash/Set/Sorted Set/Streams data types, TTL, caching, replication, clustering, persistence, and Java Jedis. This topic focuses on latency sources from RDB/AOF, `fork()`, copy-on-write, `fsync`, full/partial replication, and data migration. State-mutating commands shown here are strictly for isolated labs or approved operational maintenance.

Redis processes data primarily in RAM, so latency is usually low, yet actual performance depends on more than command complexity. Whenever scheduled RDB runs, a Java service's p99 latency may jump even though `GET` remains O(1). When AOF fsync stalls, writes run into disk contention. When a replica disconnects long enough, Redis transfers the entire dataset in a **full synchronization**, consuming network, CPU, and memory. When Redis Cluster reshards, keys move across primary nodes.

All these activities serve valid goals—**durability, availability, or horizontal scaling**—yet each pays a real resource cost. Sound engineering protects **performance SLOs**, **RPO (acceptable data loss)**, and **RTO (recovery time)** simultaneously, rather than turning off persistence to chase pretty benchmark charts.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish latency impacts of `SAVE`, `BGSAVE`, `BGREWRITEAOF`, and AOF appending.
2. Explain fork pauses and copy-on-write (COW) while the parent keeps serving clients.
3. Understand how `write(2)` differs from `fsync/fdatasync`, and the meaning of `appendfsync always/everysec/no`.
4. Evaluate AOF rewrite performance and Redis 7+ base/incremental AOF files.
5. Spot I/O contention among persistence, backups, and active workloads.
6. Understand partial/full replication, `PSYNC`, backlogs, and diskless replication.
7. Distinguish key copying, slot migration, and replication.
8. Use `INFO`, `LATENCY`, `SLOWLOG`, and OS metrics to diagnose stalls.
9. Isolate network RTT, Jedis pool wait, Java GC, and server delays.
10. Design fair comparative benchmarks measuring percentile latency alongside RPO.
11. Size memory headroom for fork/COW, containers, and Redis Cluster.
12. Handle write timeouts with idempotency rather than retrying into duplicate side effects.
13. Build cause-driven runbooks instead of tweaking configs blindly.

## 2. Map of Cost Sources

```mermaid
flowchart TD
  A["Java client: SET/GET/XADD"] --> B["Redis main event loop"]
  B --> C["In-RAM processing"]
  B --> D["AOF append/fsync"]
  B --> E["Fork for BGSAVE/BGREWRITEAOF"]
  B --> F["Replication stream"]
  E --> G["Child writes RDB/AOF base"]
  E --> H["Copy-on-write: RAM, CPU"]
  F --> I["Replica partial/full sync"]
  I --> J["Network, disk, buffers"]
  G --> K["Disk I/O"]
  D --> K
  K --> L["Latency / throughput / timeouts"]
  H --> L
  J --> L
```

| Activity | Blocks main process? | Costs to measure |
| --- | --- | --- |
| `SAVE` | **Yes**, for entire RDB write duration | All command latency and downtime |
| `BGSAVE` | Fork can pause; child writes in background | `latest_fork_usec`, COW, disk I/O |
| `BGREWRITEAOF` | Fork can pause; child rewrites in background | Fork/COW, file I/O, buffers |
| AOF `appendfsync always` | Fsync per write batch; can raise write latency | Disk sync time, p99, QPS |
| AOF `everysec` | Usually background fsync, yet `write(2)` can still block | `aof_delayed_fsync`, disk await |
| Partial replication | Does not copy full dataset | Network, replica lag, backlog |
| Full replication | Can fork/build/stream RDB then load | RAM/COW, network, replica CPU/disk |
| Redis Cluster resharding | Moves keys/slots | `MOVED`/`ASK`, retries, bandwidth |

A single p99 spike can combine **multiple simultaneous sources**; never assume fork and fsync are the same phenomenon.

## 3. Why Does In-Memory Redis Still Suffer Disk Latency?

Redis manipulates data structures in RAM, yet durability writes to RDB or AOF files. File writes traverse the OS page cache, filesystem, device queues, and physical storage. If storage is busy, the kernel can stall file operations, causing scheduling delays or growing buffer backlogs.

```text
SET -> Redis RAM -> AOF write(2) -> OS page cache
                                      |
                                      v
                               fsync/fdatasync
                                      |
                                      v
                              Storage device
```

A `SET` returning OK under `everysec` persistence does not guarantee those bytes are fsynced on disk. If every write must be durable before replying, other options trade higher latency. **No fsync policy protects completely against accidental deletes, storage failures, full-host loss, or non-idempotent business operations.**

## 4. SAVE and BGSAVE: Two Ways to Create RDB

RDB is a **point-in-time** snapshot of the dataset. Two commands:

```redis
SAVE
BGSAVE
```

- `SAVE` writes synchronously **on the main process**: all other commands block while the snapshot writes. Never use it as a health check or automated backup in production.
- `BGSAVE` tells Redis to **fork a child**; the child writes the snapshot while the parent continues serving requests, aside from the fork pause and resource contention.

```text
t0: BGSAVE requested
t1: Fork child -> freezes snapshot point-in-time state
t2: Child writes RDB; parent keeps accepting writes
t3: Child finishes RDB, Redis atomically replaces target file
```

`BGSAVE` returning "Background saving started/scheduled" does not mean the file has finished writing. Verify `INFO persistence`, `rdb_last_bgsave_status`, `rdb_bgsave_in_progress`, and `LASTSAVE`.

**Common mistake:** an RDB completing at 10:05 represents data from the fork point at 10:03. Writes after t1 are **not** included in that snapshot.

## 5. Fork Briefly Halts Processing

To create the child process, the OS sets up the address space and page tables. `fork()` does not copy the entire dataset immediately, yet it still briefly pauses the Redis parent process.

```redis
INFO stats
```

Field:

```text
latest_fork_usec:24000
```

means the most recent fork took ~**24 milliseconds**, since the unit is microseconds. This is not total `BGSAVE` duration; the child may spend tens of seconds writing RDB afterward.

Fork speed depends on RSS/address space, OS, page-table layout, CPU, hypervisor, and memory pressure. Never rely on a rule of thumb like "fork always takes N ms per GiB" without measuring on real infrastructure.

### 5.1. Why Is p99 Heavily Impacted?

If Redis serves 25,000 requests/s, a 40 ms pause hits while roughly 1,000 requests arrive. Not all 1,000 time out, yet queueing surges and **tail latency** degrades sharply while the overall average still looks fine.

### 5.2. Fork Failure

Fork can fail due to memory/OS limits or container constraints. Inspect Redis logs, memory limits, OOM events, `rdb_last_bgsave_status`, and OS configs per runbook. Never tweak kernel/sysctl values in production just to experiment.

## 6. Copy-on-Write Raises RAM While the Child Runs

Right after fork, parent and child share memory pages. Whenever the parent modifies a page belonging to the child's snapshot, the OS copies that page:

```text
Before update:
Parent ----+---> Page A (shared)
Child  ----+

After parent update:
Parent --------> Page A' (new)
Child  --------> Page A  (old)
```

Because COW operates on **memory pages**, updating one small value can copy an entire page. Overhead depends on modified page count, memory layout, write intensity, child lifetime, and OS.

| Workload | Typical COW impact |
| --- | --- |
| Mostly `GET`, very few writes | Few pages dirtied |
| Continuous `HSET`/`SET`/`XADD` | Many pages copied |
| Bulk expiration/eviction | Heavy allocation/freeing churn |
| Active defrag while child exists | Can increase memory churn depending on Redis version/behavior |

Never naively add **parent RSS + child RSS** to claim double physical RAM usage: shared pages get counted twice. Check host/cgroup metrics, COW bytes, and peak memory.

## 7. Container Memory Limit Differs from maxmemory

`maxmemory` governs Redis memory accounting/eviction, **not a hard cap on RSS or cgroup usage**.

Example:

| Hypothetical metric | Value |
| --- | ---: |
| `used_memory` | 7.0 GiB |
| `used_memory_rss` | 8.4 GiB |
| Container memory limit | 9 GiB |
| BGSAVE child/COW/buffers | Needs extra headroom |

Here Redis has not hit `maxmemory`, yet the cgroup is close to OOMKill. Monitor `allocator_frag_bytes`, `used_memory_rss`, replication buffers, client buffers, COW, and Kubernetes limits.

**Never** treat swap as "free extra RAM": page faults when Redis swaps cause severe latency spikes.

## 8. AOF: Append and Fsync Are Two Distinct Stages

AOF logs data-mutating commands for replay on restart. AOF appending typically writes via `write(2)` into the OS page cache; `fsync/fdatasync` asks the OS to flush down to storage per filesystem semantics.

Three policies:

| `appendfsync` | Behavior | Tradeoff |
| --- | --- | --- |
| `always` | Fsyncs frequently per write batch before replying per Redis contract | Safer against crashes; higher write latency |
| `everysec` | Fsyncs roughly every second, typically on a background thread | Balances latency and durability; loses un-fsynced writes on crash |
| `no` | Redis does not trigger periodic fsyncs | Relies on OS flush timing; loss window can be long |

`appendfsync no` **is not** `appendonly no`: the former still writes AOF to the file descriptor, merely skipping periodic fsync calls.

### 8.1. everysec Is Not a Hard RPO Guarantee

Normally `everysec` is described as risking roughly one second of writes. Yet storage stalls, OS overload, or storage faults can stretch how long data sits un-fsynced. Never guarantee "at most strictly 1 second lost" across all failure modes.

### 8.2. always Does Not Necessarily Fsync Every Single Command Separately

Redis can group commands from concurrent clients into a batch before syncing. Measure actual fsyncs/sec empirically rather than assuming it equals raw command count.

## 9. Background Fsync Can Still Stall the Main Event Loop

Even with `appendfsync everysec`, a background thread runs fsync, yet `write(2)` from the main Redis process can still stall due to:
- Full disk queues, writeback storms, or IOPS throttling.
- Ongoing fsync on the same file slowing kernel writes.
- Storage/network volume jitter.
- Backups, AOF rewrites, or sibling containers contending for disk.
- Filesystem error recovery or nearly full disks.

```text
Background fsync waiting on disk
          |
          v
Redis keeps receiving SET/HSET
          |
          v
AOF append/write hits contention
          |
          v
p99 rises, some clients time out
```

Always correlate **AOF metrics + disk await/queue depth + p99 on the same timeline** rather than assuming `everysec` makes disk I/O harmless.

## 10. AOF Metrics to Monitor

```redis
INFO persistence
CONFIG GET appendonly
CONFIG GET appendfsync
```

| Metric | Purpose |
| --- | --- |
| `aof_enabled` | Is AOF enabled? |
| `aof_delayed_fsync` | Detects delayed fsync events per Redis logic |
| `aof_pending_bio_fsync` | Pending background fsync jobs, where field exists |
| `aof_last_write_status` | Status of last AOF write |
| `aof_rewrite_in_progress` | Is a rewrite child active? |
| `aof_rewrite_scheduled` | Is a rewrite queued? |
| `aof_last_bgrewrite_status` | Outcome of previous rewrite |
| `aof_last_cow_size` | COW memory from latest rewrite |
| `aof_current_size` | Current AOF size per Redis |

**Never** read `aof_delayed_fsync=125` as "125 requests just failed this second": it can be a cumulative counter. Compute deltas over 1–5 minute windows and align with latency spike timestamps. Field availability varies by version.

## 11. BGREWRITEAOF and Log Compaction Cost

AOF grows quickly when keys are repeatedly overwritten. `BGREWRITEAOF` creates a compacted representation sufficient to rebuild current state, usually via a **forked child**.

```redis
BGREWRITEAOF
```

This is an admin command—**never run it in production** just to "check if Redis is fast".

In Redis 7+, AOF uses **multi-part AOF** with base/incremental files and a manifest; do not apply legacy single-`appendonly.aof` assumptions to every version.

### 11.1. Cost Sources

1. Fork pause spawning the child.
2. COW as parent keeps serving writes.
3. Child writing the base AOF, competing for I/O.
4. Parent writing incremental AOF.
5. Manifest/file switching upon rewrite completion.
6. Temporary disk space and crash recovery handling.

### 11.2. Avoid Overlapping Heavy Background Jobs

Redis coordinates `BGSAVE` and `BGREWRITEAOF` to avoid running two heavy persistence children simultaneously in certain cases. A command may be **rejected or scheduled**, not immediately executed.

```redis
INFO persistence
CONFIG GET auto-aof-rewrite-percentage
CONFIG GET auto-aof-rewrite-min-size
```

Check whether auto-rewrites fall during peak hours or collide with backup copies.

## 12. no-appendfsync-on-rewrite: An Optimization with a Price

```conf
no-appendfsync-on-rewrite yes
```

On supporting Redis versions, this avoids AOF fsync on the parent while a background save/rewrite runs. It reduces disk contention, **yet weakens durability** during the background window by relying on OS flushes.

Before changing this policy, verify:
- Business-approved RPO.
- Fsync/disk/p99 evidence proving the bottleneck.
- Staging tests, monitoring, rollback, and restore drills.
- Explicit sign-off from the system owner.

**Never treat this as a "free 30% throughput boost".**

## 13. RDB and AOF Serve Different Goals

| Criterion | RDB | AOF |
| --- | --- | --- |
| Representation | Dataset state at snapshot point | Write log with rewrites |
| Write-path impact | Concentrated around fork/BGSAVE | Continuous append, fsync per policy |
| Memory overhead | Fork/COW, child snapshot | Fork/COW on rewrite, AOF buffers |
| Recovery | Load snapshot | Replay log / base+incremental per version |
| Write-loss risk | Writes after snapshot | Un-fsynced writes per policy |
| Backups | Easy to copy single RDB file | Must handle AOF file set/manifest |
| Purpose | Snapshots / fast restore | Log-based durability, recovery |

When **both RDB and AOF** are enabled, Redis normally loads AOF on startup because it reflects more recent data. Never drop a newer RDB into an AOF-enabled directory expecting Redis to load that RDB automatically.

### 13.1. Enabling/Disabling AOF Is Not a Casual Hotfix

Migrating from RDB to AOF must follow a formal procedure—not merely editing `appendonly yes` and restarting. Data loss can occur if an AOF is not generated properly prior to switching.

## 14. Latency Monitor and SLOWLOG Answer Different Questions

```redis
CONFIG GET latency-monitor-threshold
LATENCY LATEST
LATENCY DOCTOR
SLOWLOG GET 10
```

- **LATENCY:** records latency event types exceeding a configured threshold, e.g., fork or AOF latency depending on version.
- **SLOWLOG:** records Redis command execution duration, not network RTT or client pool wait.
- **INFO:** point-in-time counters/status.
- **Java metrics:** total connection borrow, send/receive, serialization, and API overhead.

Many Redis OSS instances default to `latency-monitor-threshold=0` (**monitoring off**). Then an empty `LATENCY LATEST` **does not prove** there were no latency spikes.

### 14.1. Enable Monitoring in an Authorized Lab

```redis
CONFIG SET latency-monitor-threshold 5
LATENCY LATEST
LATENCY HISTORY fork
```

`5` is in milliseconds. This is a **runtime change**—do not run in production without authorization. Event names vary by version; check `LATENCY LATEST` before querying history for an event.

## 15. Measuring Client RTT and Host Intrinsic Latency

In a Redis lab, you can run:

```bash
redis-cli -h 127.0.0.1 -p 6379 --latency
redis-cli -h 127.0.0.1 -p 6379 --latency-history
```

This measures **RTT observed from where the CLI runs**: network, server, and scheduling. Do not confuse it with full Java HTTP request p99.

```bash
redis-cli --intrinsic-latency 10
```

`--intrinsic-latency` measures host jitter/scheduler delays when run **directly on the target host**, without connecting to Redis, and can consume CPU. Avoid stress measurements on overloaded production hosts.

### 15.1. Java p99 Is Not Redis Server p99

```text
API latency = connection pool wait + network RTT
            + Redis processing/queueing + response transfer
            + serialization + JVM GC/application overhead
```

If Redis LATENCY shows no events while Java pool wait climbs, check queueing/pool saturation before changing `appendfsync`.

## 16. INFO stats, memory, and persistence: Read Together

```redis
INFO stats
INFO memory
INFO persistence
INFO cpu
```

| Field | Operational meaning |
| --- | --- |
| `latest_fork_usec` | Microseconds of most recent fork |
| `used_memory` | Redis allocator accounting |
| `used_memory_rss` | OS resident bytes of Redis process |
| `allocator_frag_bytes` | External fragmentation, when exposed |
| `rdb_bgsave_in_progress` | Whether BGSAVE child is running |
| `rdb_last_bgsave_time_sec` | Duration of last completed BGSAVE |
| `rdb_last_cow_size` | COW bytes from latest BGSAVE |
| `rdb_last_bgsave_status` | Outcome of previous BGSAVE |
| `aof_rewrite_in_progress` | Whether AOF rewrite child is running |
| `aof_last_cow_size` | COW from latest AOF rewrite |
| `instantaneous_ops_per_sec` | Recent command rate |
| `used_cpu_user`/`used_cpu_sys` | Cumulative CPU; must compute deltas |

**Distinguish:** `latest_fork_usec` is the child-creation pause, while `rdb_last_bgsave_time_sec` is how long the child worked. One being small does not negate the other being large.

## 17. Asynchronous Replication: Continuous Stream Copying

A Redis primary typically ACKs writes before replicas are guaranteed to have received and applied them. Then the primary streams replication updates to replicas.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R as Replica
    C->>P: SET k v2
    P->>P: Update RAM
    P-->>C: OK
    P-->>R: Replication stream
    R->>R: Apply v2
    R-->>P: ACK replication offset
```

Normal costs:
- Primary encoding/sending replication traffic.
- Network bandwidth and buffers.
- Replica applying writes using its own CPU/RAM.
- Lag when network or replica overloads.

Replica reads can be **stale**. Large replica lag is not merely a performance issue: promoting a lagging replica during failover can lose writes already ACKed on the old primary.

## 18. PSYNC, Backlog, and Avoiding Unnecessary Full Copies

When a replica reconnects, Redis attempts `PSYNC` with replication ID/offset to stream **only missing data** if the primary still holds enough history in the replication backlog.

```mermaid
flowchart TD
 A["Replica reconnects"] --> B{"replid/history and backlog sufficient?"}
 B -->|Yes| C["Partial PSYNC: stream missing delta"]
 B -->|No| D["Full sync: build/stream RDB"]
 D --> E["Replica loads dataset and applies buffered writes"]
 C --> F["Replica catches up"]
 E --> F
```

Example: write stream changes at 30 MiB/s and the replica disconnects for 10 seconds: ~**300 MiB** of stream accumulated during the outage, assuming steady rate. If the backlog is only 64 MiB, partial PSYNC lacks the needed history.

```redis
CONFIG GET repl-backlog-size
INFO replication
INFO stats
```

Monitor `repl_backlog_size`, `repl_backlog_histlen`, `sync_full`, `sync_partial_ok`, and `sync_partial_err`. **Backlog consumes RAM**, does not grow infinitely, and is not a durable business event log.

## 19. Full Synchronization Stacks Multiple Costs Simultaneously

A full sync occurs when:
- A newly provisioned replica lacks the dataset.
- A replica disconnected too long and outran the backlog.
- Replication ID/history no longer match.
- Network flaps or replicas restart repeatedly.

Commonly, the primary creates/streams an RDB snapshot, buffers new writes, and the replica loads the snapshot before applying buffered changes.

| Component | Cost |
| --- | --- |
| Primary | Fork/COW, CPU, network, and replication buffers |
| Child/RDB | Disk I/O or streaming depending on mode |
| Replica | Receive huge dataset, load into RAM, catch up on buffered writes |
| Network | Transfer dataset size plus incoming delta |
| Java client | May experience higher primary p99 and stale/unavailable replica reads |

A reconnecting replica can trigger a fork pause on a primary **actively serving normal app traffic**. Never treat full sync as something "affecting only the replica".

## 20. Diskless Replication: Saves Disk, Keeps Fork

With `repl-diskless-sync` enabled on supporting Redis OSS releases, the child streams RDB over the network straight to replicas rather than writing an intermediate RDB file to the primary's disk.

```redis
CONFIG GET repl-diskless-sync
CONFIG GET repl-diskless-sync-delay
```

**Useful when disks are slow**, yet still incurs:
- `fork()` and COW.
- Sending the full dataset over the network.
- CPU/memory buffers.
- Replica loading and catching up on writes.
- Waiting for replicas during `repl-diskless-sync-delay` if configured.

Never claim "diskless sync is always faster"; measure disk latency, network throughput, and actual recovery time.

## 21. Replication Buffers and Memory Pressure Risks

A slow replica forces the primary to hold unsent data in output buffers. Redis enforces client/replica buffer limits; excessive pending bytes force disconnects, triggering repeated full syncs.

```redis
CONFIG GET client-output-buffer-limit
INFO clients
INFO replication
```

Raising buffer limits reduces disconnects yet **consumes more RAM**. Setting them too low causes sync flapping. Size based on write throughput, network quality, backlog size, memory headroom, and replication lag.

### 21.1. WAIT and WAITAOF Intentionally Trade Latency

`WAIT numreplicas timeout` waits for replica ACKs for prior writes **on the same connection**. `WAITAOF numlocal numreplicas timeout` (Redis 7.2+) waits for AOF fsync confirmation per contract. Both raise latency to achieve stronger protection in certain failure modes; **neither** guarantees strong consistency or absolute zero data loss across all failovers.

Do not assume `WAIT` returning 0 "rolled back the SET". Redis may have already written to the primary.

## 22. Redis Cluster Resharding Is Another Form of Data Copying

Redis Cluster has 16,384 hash slots. During resharding, operators migrate keys/slots from a source primary to a target primary, incurring:

- Serialization, transfer, and deserialization of large keys.
- CPU/memory allocations on source and destination.
- Network bandwidth and per-shard replication traffic.
- `MOVED`, `ASK` redirects, and `TRYAGAIN` retries.
- Client slot-map refreshes and extra RTT.

```text
Before: slot 4200 -> Primary P1
Moving: P1 (migrating), P2 (importing), keys gradually transferred
After:  slot 4200 -> Primary P2
```

**Never** run `MIGRATE`/`CLUSTER SETSLOT` in production just to test performance. Resharding requires staging validation, rate limiting, p99 monitoring, and rollback plans.

### 22.1. COPY Differs from Replication/Full Sync

`COPY source destination [REPLACE]` duplicates a key within a Redis instance per command semantics, distinct from:
- `MIGRATE`: moves data between instances.
- Primary→replica replication: continuous change streaming.
- Full sync: full dataset transfer.
- RDB backup: snapshot saved to storage.

Similar words, totally different impacts and correctness contracts.

## 23. Pipelining and Batching: Cut RTT, Not Persistence I/O

Pipelining batches multiple commands before reading replies:

```text
Unpipelined: SET -> RTT -> SET -> RTT -> SET -> RTT
Pipelined:   SET, SET, SET -> send -> receive reply stream
```

Pipelining raises throughput and cuts network RTT overhead. Still:
- BGSAVE still forks.
- AOF still logs mutations.
- Replication still streams updates.
- Large pipelines grow command queues/output buffers, potentially hurting other clients' p99.
- Pipelining **is not a transaction** and does not grant idempotency.

When benchmarking, tune batch sizes against error budgets, memory, and percentiles—not peak QPS alone.

## 24. Java Jedis: Reading Metrics Safely

Java example with `JedisPool` strictly **reading INFO**, without altering persistence:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisPerfProbe {
    private final JedisPool pool;

    public RedisPerfProbe(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public Snapshot sample() {
        long started = System.nanoTime();
        try (Jedis jedis = pool.getResource()) {
            long borrowed = System.nanoTime();

            Map<String, String> persistence = parse(jedis.info("persistence"));
            Map<String, String> stats = parse(jedis.info("stats"));
            Map<String, String> memory = parse(jedis.info("memory"));

            return new Snapshot(
                (borrowed - started) / 1_000_000.0,
                (System.nanoTime() - borrowed) / 1_000_000.0,
                persistence, stats, memory
            );
        }
    }

    private static Map<String, String> parse(String info) {
        Map<String, String> result = new HashMap<>();
        if (info == null) return result;
        for (String line : info.split("\\r?\\n")) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            int colon = line.indexOf(':');
            if (colon < 0) continue;
            result.put(line.substring(0, colon).trim(),
                       line.substring(colon + 1).trim());
        }
        return result;
    }

    public record Snapshot(double borrowMs, double infoMs,
                           Map<String, String> persistence,
                           Map<String, String> stats,
                           Map<String, String> memory) {
        public Snapshot {
            Objects.requireNonNull(persistence);
            Objects.requireNonNull(stats);
            Objects.requireNonNull(memory);
        }
    }
}
```

`record` requires Java 16+; Java 8/11 can use a class. Exact APIs vary by Jedis version. This is a **probe**, not an end-user p99 benchmark: it uses multiple INFO round trips and isolates pool borrow from INFO read time.

### 24.1. Redis Cluster Metrics Must Be Collected Per Node

One `INFO persistence` from a seed node does not represent the entire Cluster. Collect per primary/replica with node ID and slot ownership.

## 25. Timeout After Write: Beware Duplicate Side Effects

Suppose Java sends:

```redis
DECRBY stock:{sku17} 1
```

Redis may execute the command while the client times out due to a fork pause, network blip, or failover. Retrying immediately can **decrement stock twice**.

Safe workflow:
1. Give every write a stable `operationId`.
2. Enforce deduplication/idempotency in an authoritative database or suitable atomic design.
3. On timeout, record state as **UNKNOWN** rather than assuming FAILED.
4. Reconcile outcome before retrying side-effecting operations.
5. Bound retries with deadlines, exponential backoff, and concurrency caps.
6. When using `WAIT`, keep the write and `WAIT` on the exact same physical connection to the primary.

Never turn a persistence stall into a **retry storm** that piles more load onto an already struggling Redis.

## 26. Fair Benchmark Design

| Phase in lab/staging | Config / goal | Must measure |
| --- | --- | --- |
| A | Read/write baseline, no background jobs | QPS, p50/p95/p99/p999 |
| B | AOF `everysec` | p99, fsync/disk queue, RPO |
| C | AOF `always` | Write latency and durability |
| D | BGSAVE under read-heavy load | fork µs, child time, COW |
| E | BGSAVE under write-heavy load | Peak COW/RSS, p99 |
| F | Partial PSYNC reconnect | Gap/backlog, network bytes |
| G | Full sync/diskless | Disk, network, memory, sync time |
| H | Cluster resharding | MOVED/ASK, retries, p99 |

**Hold constant** Redis version, dataset, key sizes, read/write ratio, pipelining, RTT, CPU/RAM/IOPS, JVM/GC, connection count, and load-generator placement. Report errors/timeouts, not just successful QPS.

Never declare "disabling AOF got higher QPS" a victory if the required RPO stays unchanged. Two configurations with different durability contracts **cannot be judged on speed alone**.

### 26.1. Warmup and Repeated Runs

Let caches/allocators/JVM stabilize, run multiple repetitions with identical workloads, and track background jobs. Never blend samples during RDB saves with idle samples into one average that hides p99 spikes.

## 27. Case Study A: Fork Pause and p99

**Strictly illustrative numbers**:

- 40,000 requests/second.
- BGSAVE fork takes 50 ms.
- Normal p99 is 2 ms, yet during fork samples hit 60 ms.

Estimated requests arriving during the pause:

\[
40{,}000 \times 0.050 = 2{,}000\;\text{requests}
\]

This does **not** mean strictly 2,000 requests time out; actual impact depends on queues, client deadlines, and pools. It shows how even a brief pause noticeably inflates tail latency under high QPS.

### 27.1. Investigation

```redis
INFO stats
INFO persistence
LATENCY LATEST
```

Align `latest_fork_usec` and `fork` event timestamps with p99; monitor COW/RSS and disk. If fork pauses dominate, review dataset size, CPU/VM, memory layout, and sharding/scaling.

## 28. Case Study B: AOF Fsync Slows Down During Backups

AOF `everysec` runs smoothly until a cron job copies files off the same storage volume. Once copying starts, disk queues grow, `aof_delayed_fsync` climbs, and write p99 degrades.

Checks:
1. Volume fsync latency/IOPS; competing disk tasks.
2. Delta of `aof_delayed_fsync`.
3. `aof_rewrite_in_progress` and BGSAVE schedule.
4. Container I/O throttling and free disk space.
5. Can backups move off-peak, copy from a replica, or use faster storage?

**Do not drop `appendfsync` to `no` immediately**; that alters durability and requires RPO owner approval.

## 29. Case Study C: Repeated Replica Full Syncs

A replica drops connections repeatedly. Because the backlog is too small for the write stream, every reconnect forces a full sync. The primary repeatedly forks/streams RDB, causing memory peaks and network surges.

Mitigations:
- Check logs and `sync_full`/`sync_partial_err` deltas.
- Fix network instability and replica restarts first.
- Size `repl-backlog-size` for peak update stream times expected outage duration.
- Inspect output buffers and RAM.
- Benchmark diskless sync if disk is clearly the bottleneck.
- Any topology changes belong in maintenance windows.

**Growing the backlog will not fix disconnects caused by TLS/ACL errors or replica OOM**; find the true cause.

## 30. Runbook When Redis Times Out En Masse

1. Identify node/shard, time window, affected request types, and breached SLOs.
2. Compare Java pool wait/RTT/GC against Redis p99 and host CPU.
3. Inspect `INFO persistence`, `INFO stats`, `INFO memory`, `INFO replication`.
4. Check `LATENCY LATEST`, `SLOWLOG GET 10`, and monitor settings.
5. If aligned with fork, separate **fork pause** from **child I/O/COW**.
6. If AOF counters climb, investigate disk, filesystem, and backup/rewrite contention.
7. If sync counters climb, check backlog, replica link, and network.
8. If Cluster is resharding, track `MOVED`/`ASK` and retries.
9. Check container OOM, full disk/inodes, network volume, and OS errors.
10. Never lower fsync, disable persistence, or swap roles in production without evaluating RPO.
11. Make one controlled change with rollback ready and re-measure p99/error rate.
12. Post-incident, reconcile write outcomes and run a backup/restore drill if durability was at risk.

## 31. Safe Read-Only Metrics Lab

**Prerequisites:** an isolated Redis OSS lab or authorized read-only endpoint. Never stress shared Redis, run `FLUSHALL`, kill primaries, swap roles, or disable AOF.

### 31.1. Collect Baseline

```redis
PING
INFO server
INFO stats
INFO memory
INFO persistence
INFO replication
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET save
CONFIG GET repl-backlog-size
CONFIG GET latency-monitor-threshold
```

Record Redis version, policies, `latest_fork_usec`, COW, AOF counters, sync counters, memory, and replica links. If `CONFIG GET` is restricted, use authorized telemetry rather than opening ACLs carelessly.

### 31.2. Read Latency Events

```redis
LATENCY LATEST
LATENCY DOCTOR
SLOWLOG GET 10
```

No events when threshold=0 means monitoring is disabled, not "Redis never stalls". In an authorized lab you can run:

```redis
CONFIG SET latency-monitor-threshold 5
```

This is an **optional** runtime change, unnecessary for a strictly read-only lab.

### 31.3. Tiny Illustrative Data

Lab-only:

```redis
SET lab:perf:008:item demo
HSET lab:perf:008:stats read 3 write 2
SADD lab:perf:008:tags latency durability
EXPIRE lab:perf:008:item 600
GET lab:perf:008:item
```

A tiny lab may **generate zero new fork/latency events**, which is normal. The goal is practicing observation, not causing an outage.

### 31.4. Optional BGSAVE on Isolated Instance

Only when permitted in an admin lab:

```redis
LASTSAVE
BGSAVE
INFO persistence
LASTSAVE
```

Wait for `rdb_bgsave_in_progress` to return to 0, read `rdb_last_bgsave_status`, and separate child duration from `latest_fork_usec`. Never spam `BGSAVE` or run `SAVE` on user-facing Redis.

### 31.5. Clean Up Exact Lab Keys

```redis
UNLINK lab:perf:008:item
UNLINK lab:perf:008:stats
UNLINK lab:perf:008:tags
```

Never run `FLUSHDB` or delete snapshot/AOF files.

## 32. Pitfalls to Avoid

| Misconception | Bad outcome | Right approach |
| --- | --- | --- |
| Redis is in RAM so disk can't affect GET | Ignores contention | Measure fork/fsync/disk and p99 |
| BGSAVE never blocks clients | Misses fork pause | Check `latest_fork_usec` and LATENCY |
| "BGSAVE started" means backup finished | Copies corrupt/incomplete RDB | Check child status + LASTSAVE |
| `SAVE` is fast because it skips fork | Freezes whole instance | Avoid `SAVE` in production |
| COW equals only bytes of modified keys | Under-sizes RAM | COW works at memory-page granularity |
| Parent RSS + child RSS means 2× RAM used | Bad sizing | Inspect shared pages/PSS/cgroup |
| Setting maxmemory equal to cgroup limit is safe | OOMKilled | Leave RSS/COW headroom |
| AOF everysec strictly loses at most 1s | Unverified RPO | Account for failure modes |
| `appendfsync no` means AOF is disabled | Misunderstands durability | AOF still appends without periodic fsync |
| Background fsync cannot slow Redis | Misses disk write contention | Measure I/O and AOF counters |
| `BGREWRITEAOF` does not fork | Lacks RAM/disk budget | Monitor rewrite/COW |
| Redis 7+ always uses one AOF file | Broken backups | Handle multi-part AOF + manifest |
| RDB full sync is an offsite backup | Lacks disaster recovery | Separate backup/restore strategy |
| Diskless replication eliminates fork | Underestimates CPU/COW | Fork/network still happen |
| Backlog is a durable audit log | Lost events | Circular RAM buffer, not a business log |
| Adding replicas always scales QPS | Ignores network/sync buffers | Capacity test |
| `COPY` equals replication | Confuses semantics | Single-key COPY vs. dataset streaming |
| Empty SLOWLOG means no fork spikes | Misses events | Check LATENCY/host/app metrics |
| Any positive INFO counter means an active incident | False alerts | Use windowed deltas |
| Timeout after INCR means nothing wrote | Double effect on retry | Idempotency/reconciliation |
| Disabling AOF for throughput is a free win | Loses durability | Review RPO/SLO |
| Stress/reshard production to learn | Outage/data loss | Use isolated lab/staging |

## 33. Self-Check Questions

**1.** Why can an O(1) `GET` still suffer latency spikes during `BGSAVE`?

**2.** How do `SAVE` and `BGSAVE` differ in blocking and reply timing?

**3.** How many milliseconds is `latest_fork_usec=15000`?

**4.** What is COW, and why do write-heavy workloads face higher COW overhead?

**5.** Why does `maxmemory=8GiB` not guarantee an 8 GiB container can safely run Redis?

**6.** How do `write(2)` and `fsync` differ regarding page cache vs. durable storage?

**7.** Compare AOF `always`, `everysec`, and `no` across performance and durability.

**8.** Does `appendfsync no` turn off AOF?

**9.** Does AOF everysec guarantee at most 1 second of data loss under all storage failures?

**10.** When `aof_delayed_fsync` rises alongside p99, what should you inspect?

**11.** Through which mechanisms does `BGREWRITEAOF` increase CPU/RAM/I/O?

**12.** What components distinguish Redis 7+ multi-part AOF from legacy single-file AOF?

**13.** What does `no-appendfsync-on-rewrite yes` trade off?

**14.** Why does an empty `SLOWLOG` not prove there is no fork/disk latency?

**15.** When the latency monitor is disabled, what does an empty `LATENCY LATEST` mean?

**16.** How does partial `PSYNC` differ from full resynchronization?

**17.** Can the replication backlog replace backups or audit logs?

**18.** Which cost does diskless replication reduce, and which costs remain?

**19.** Can a reconnecting replica worsen primary p99 even when clients only write to the primary?

**20.** How do `MOVED`, `ASK`, and `TRYAGAIN` relate to resharding?

**21.** Does the `COPY` command replicate data across an entire cluster?

**22.** If Jedis times out after `DECRBY`, should you retry immediately?

**23.** Does `WAIT` returning 0 mean the preceding write rolled back?

**24.** Which metrics distinguish fork, fsync, and replica full sync?

**25.** Why should benchmarks comparing AOF off vs. `always` not look only at QPS?

### Suggested Answers

1. Fork pause, child disk/COW/CPU contention, and queueing.
2. SAVE writes on the main process; BGSAVE forks a child and returns before finishing.
3. 15 ms.
4. When parent mutates a shared page, OS creates a copy; heavy writes dirty more pages.
5. RSS/buffers/COW and memory outside Redis `maxmemory` can exceed cgroup limits.
6. `write` hits page cache without guaranteed durability; `fsync` requests storage flush.
7. `always` is more durable yet slower; `everysec` balances both; `no` relies on OS flushes.
8. No, AOF still appends without periodic fsync calls.
9. No, storage stalls and failure modes can stretch the gap.
10. Disk await, queues, AOF rewrite, OS filesystem, and aligned timestamps.
11. Forking child, writing base AOF, COW on parent writes, disk contention.
12. Base/incremental files and manifest.
13. Cuts disk contention at the cost of higher un-fsynced data-loss risk.
14. SLOWLOG measures command execution time only, not all events/network.
15. No measured event data; does not prove zero latency.
16. Partial sends missing bytes; full transfers snapshot/dataset.
17. No, backlog is a circular RAM buffer.
18. Avoids intermediate primary disk writes; still pays fork/COW/network and replica load.
19. Yes, full sync consumes primary resources.
20. Redirects/retries while slots/keys are migrating.
21. No, COPY is an intra-instance key operation.
22. No, the write may have succeeded; use `operationId`.
23. No, lack of WAIT ACKs does not roll back writes.
24. `latest_fork_usec`/LATENCY fork; `aof_delayed_fsync`/disk; `sync_full`/replication.
25. They have different RPO contracts and must be reported alongside durability targets.

## 34. Operational Checklist

| Item | Confirm | Evidence |
| --- | --- | --- |
| SLO | p95/p99/p999 and error budget | App metrics |
| RPO/RTO | Max acceptable loss and restore speed | Business policy/drills |
| Persistence | Actual RDB/AOF and policies | `INFO`, `CONFIG GET` |
| Fork | Pause duration and frequency | `latest_fork_usec`, LATENCY |
| COW | Peak memory with child running | `rdb_last_cow_size`, `aof_last_cow_size` |
| Disk | IOPS, await, throughput, free space | Host/volume metrics |
| Fsync | Delayed fsync and write status | `INFO persistence` deltas |
| AOF rewrite | Schedule and duration | `aof_rewrite_in_progress` |
| RDB save | Snapshots succeeding? | LASTSAVE/status |
| Replication | Full/partial syncs and replica lag | `INFO replication/stats` |
| Backlog | Covers peak byte rate × outage duration | Stream throughput |
| Diskless | Benchmarked in staging | CPU/network/disk results |
| Cluster | Routing/resharding shifts? | MOVED/ASK counts |
| Memory | Cgroup headroom and OOM | RSS/OS metrics |
| Java | Pool wait, RTT, GC, and retry budget | JVM telemetry |
| Idempotency | Post-write timeouts reconciled? | Operation-ID tests |
| Backups | Independent copies restore-tested? | Backup reports |
| Config | Change approval and rollback ready | Change records |
| Validation | Compared equal workloads and durability contracts | Benchmark reports |

## References

- [Redis persistence — RDB, AOF, fsync, fork, and COW](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis diagnosing latency — fork, AOF, THP, disk, and intrinsic latency](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [Redis replication — partial/full sync, PSYNC, and diskless](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis INFO — stats, persistence, memory, replication](https://redis.io/docs/latest/commands/info/)
- [Redis SAVE](https://redis.io/docs/latest/commands/save/)
- [Redis BGSAVE](https://redis.io/docs/latest/commands/bgsave/)
- [Redis BGREWRITEAOF](https://redis.io/docs/latest/commands/bgrewriteaof/)
- [Redis LASTSAVE](https://redis.io/docs/latest/commands/lastsave/)
- [Redis LATENCY LATEST](https://redis.io/docs/latest/commands/latency-latest/)
- [Redis LATENCY HISTORY](https://redis.io/docs/latest/commands/latency-history/)
- [Redis LATENCY DOCTOR](https://redis.io/docs/latest/commands/latency-doctor/)
- [Redis SLOWLOG](https://redis.io/docs/latest/commands/slowlog/)
- [Redis CONFIG GET](https://redis.io/docs/latest/commands/config-get/)
- [Redis WAIT](https://redis.io/docs/latest/commands/wait/)
- [Redis WAITAOF](https://redis.io/docs/latest/commands/waitaof/)
- [Redis COPY](https://redis.io/docs/latest/commands/copy/)
- [Redis MIGRATE](https://redis.io/docs/latest/commands/migrate/)
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Jedis client](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis Cloud persistence options](https://redis.io/docs/latest/operate/rc/databases/configuration/data-persistence/)

**Key takeaway:** Redis processes data in RAM, yet **persistence and replication still consume real CPU, RAM, disk I/O, and network**. `SAVE` blocks the main process; `BGSAVE` and `BGREWRITEAOF` fork children to cut blocking time yet still introduce **fork pauses, COW, and disk contention**. AOF `fsync` trades **latency against data-loss risk**; never weaken durability solely to chase QPS. Partial PSYNC avoids full dataset copies when the backlog suffices, while full/diskless sync and Cluster resharding carry heavy resource costs. When optimizing, combine **INFO, LATENCY, disk/network/cgroup, Java metrics, p99, RPO/RTO, backups, idempotency, and rollback plans**—never judge from a single counter or average.
