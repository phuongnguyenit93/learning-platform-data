# Compaction, Garbage Collection, or Background Tasks by Engine

## 1. Introduction: Why Is the Same Query Slow at Different Times?

A Java service uses NoSQL to write user activity events. Each request writes a small document; during the first 20 minutes, the write p99 is only around 12 ms. After running steadily for a while, p99 jumps to 280 ms even though the Java code, incoming traffic, and node count remain unchanged. A few minutes later, latency drops back down on its own.

The causes worth checking are not limited to missing indexes or weak networks. In many NoSQL systems, the engine runs **background tasks** to process the aftermath of writes, deletes, and updates:

- Flushing data from memory to files on disk.
- **Compacting** multiple files or segments into new structures.
- Cleaning up deletion metadata, tombstones, expired documents, or obsolete versions.
- Creating checkpoints, snapshots, backups, or rewriting logs.
- Updating/switching indexes, rebuilding views, or updating materialized projections.
- Repair/anti-entropy, replication catch-up, rebalancing, and shard migration.
- Reclaiming memory in the database, JVM runtime, or cache layer.

These tasks can contend for CPU, disk I/O, network, memory bandwidth, page cache, and connection capacity with user requests. A benchmark that runs too briefly may finish before compaction backlog builds up; a "very fast database" result is therefore not representative of continuous operation.

The topic of this lesson is **"Compaction, Garbage Collection, or Background Tasks by Engine"**, part of the **"Performance and Benchmarking"** chapter of the **NoSQL Database** module.

**Central question:** Which background tasks are consuming resources, when are they triggered, where is the cost paid, and how should we measure so temporary latency spikes are not mistaken for the true limits of the design?

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish LSM compaction, segment merging, storage garbage collection, TTL cleanup, and JVM GC.
2. Explain **write amplification, read amplification, space amplification**, and compaction debt.
3. Understand the lifecycle of memtables, WAL/commit logs, SSTables, flushes, compaction, and tombstones.
4. Compare background task characteristics across Cassandra, RocksDB, MongoDB, Redis, DynamoDB, Elasticsearch, and Couchbase.
5. Identify compaction/GC activity through latency, I/O, disk usage, metrics, and timelines.
6. Design NoSQL benchmarks long enough to span maintenance cycles.
7. Analyze scenarios involving TTL bursts, bulk deletes, backfills, rebalances, and replica recovery.
8. Choose configuration/tuning at the right layer instead of applying one parameter to every engine.
9. Build dashboards, alert thresholds, capacity budgets, and runbooks when maintenance causes bottlenecks.
10. Explain the limits of tuning: you cannot completely eliminate write/delete cost merely by changing the name of a compaction strategy.

---

## 2. What Do "Background Tasks" Mean in NoSQL?

A **foreground** request directly serves operations such as GET, INSERT, UPDATE, DELETE, or QUERY. A **background** task is work the engine or service performs to maintain/transform data and infrastructure, sometimes triggered by foreground work.

~~~mermaid
flowchart TD
    A["Java application: read/write/delete"] --> B["NoSQL foreground path"]
    B --> C["Memory, WAL, page cache"]
    C --> D["On-disk files/segments"]
    D --> E["Background compaction / merge / GC"]
    E --> F["Reclaimed space, new indexes, new files"]
    E -. "CPU, disk I/O, memory, network" .-> B
    G["TTL, replication, index builds, backups"] -. "Maintenance load" .-> E
~~~

Do not assume "background" means **zero impact on foreground work**. Both groups run on finite resources, and sometimes writes may be throttled or stalled when the engine cannot keep up with the backlog.

### 2.1. Background Work Is Not Always Continuous

Some activities run on a timer; others are triggered by thresholds on size, file count, dirty data, or traffic:

- Memtable full → flush.
- Too many SSTables in a level → compaction.
- Sufficient ratio of obsolete entries → segment merge or compaction.
- TTL monitor detects expired documents → cleanup.
- Oplog/stream retention → purge expired history.
- Cluster topology changes → rebalance.
- New index declared → backfill/index build.

### 2.2. An Engine Has Multiple Storage Layers

Several layers may operate simultaneously:

~~~text
Java GC
   +
Driver buffers/pool
   +
Database server memory allocator/GC
   +
Database buffer cache / block cache
   +
OS page cache
   +
SSD internal garbage collection
~~~

When p99 increases, check **which layer has evidence**; do not conclude "it's GC" just because the latency chart looks sawtooth-shaped.

---

## 3. Distinguishing Three Commonly Confused Types of "GC"

| Type | Objects Cleaned Up | Goal | Examples |
|---|---|---|---|
| **JVM garbage collection** | Unreachable Java objects | Reclaim heap in a Java process | G1, ZGC in Java applications or JVM-based servers |
| **Storage garbage collection** | Old versions, tombstones, expired records, obsolete files | Reclaim disk space or reduce read cost | Cassandra compaction, LSM obsolete entries, Lucene merges |
| **SSD/flash garbage collection** | Flash pages/blocks and internal wear leveling | Prepare free blocks for the device | SSD controller/firmware |

They share the term "GC," yet their **metrics, semantics, and remedies differ**.

### 3.1. JVM GC

A Java server or Java client can experience pauses/CPU overhead under heap pressure. You need JFR/GC logs, allocation rate, heap occupancy, and pause distributions.

### 3.2. Storage GC

A DELETE on an LSM store usually leaves a marker, waiting for the corresponding storage components to be processed safely. Reads may have to filter many tombstones; disk usage does not drop immediately.

### 3.3. SSD GC

After many writes/deletes, an SSD may have to relocate valid pages to free erase blocks. Performance can be affected by device wear, TRIM/discard, free space, and write pressure. This is a different layer from database compaction.

**Do not treat a 30% reduction in JVM GC as proof that SSTable compaction has improved.**

---

## 4. Why Does NoSQL Need Compaction?

Many NoSQL systems use an **LSM-tree** architecture or immutable segment structures to increase write efficiency.

A simplified model:

~~~text
Client writes
      |
      v
WAL / Commit log (durability)
      |
      v
Memtable (memory)
      |
      | flush when threshold reached
      v
SSTable #1   SSTable #2   SSTable #3
      \          |          /
       \---------+---------/
                |
           Compaction
                |
           SSTable #4
~~~

When a key is updated, the engine typically does not modify every location of the old version directly inside already-written files. It can append a new version, then clean up/merge versions during compaction.

### 4.1. Fast Writes Up Front, Cost Paid Later

Sequential writes to a WAL/memtable and batched flushes are generally faster than random in-place updates scattered across disk. However, compaction later has to read back, compare, merge, and write new files.

The cost does not disappear; it is **shifted in time**.

### 4.2. Compaction Typically Generates Two-Way I/O

For example, merging 20 GiB of input SSTables requires:

- Reading data from the input files.
- Creating new files.
- Updating metadata/manifest.
- Deleting old files once safe.
- Temporarily holding both input and output files.

Therefore, "compacting 20 GiB" does not mean only writing an extra 20 GiB; depending on the algorithm, there can be multiple read/write passes and file overlaps.

### 4.3. Not Every NoSQL Engine Uses an LSM-Tree

MongoDB WiredTiger generally uses B-tree storage with checkpoints/eviction; Redis in-memory cache does not use SSTable compaction like Cassandra; DynamoDB hides internal service engine details; Elasticsearch uses Lucene segment merging.

The label "NoSQL" **does not mean** they use the same compaction algorithm.

---

## 5. Three Forms of Amplification: Write, Read, and Space

### 5.1. Write Amplification — WA

In a specific measurement model:

\[
WA=\frac{\text{Physical bytes written to storage}}{\text{Logical bytes written by the workload}}.
\]

If the application writes 1 GiB of logical data, but flushing/compaction/indexing causes disk to write 7 GiB, write amplification is approximately 7x.

State the denominator and measurement scope clearly: payload bytes vs. serialized record bytes, single node vs. whole cluster, whether WAL/index/replica writes are included. Different engine docs may use slightly different definitions.

### 5.2. Read Amplification — RA

How many files/levels/versions/Bloom filters must a read inspect, or how much I/O must it perform compared to the ideal? Read amplification rises when there are many overlapping SSTables or insufficient compaction.

Bloom filters/indexes/caches can reduce physical reads, but they consume memory and incur update costs.

### 5.3. Space Amplification — SA

One way to express it:

\[
SA=\frac{\text{Storage bytes occupied}}{\text{Logical live data bytes}}.
\]

Depending on definition, the numerator may include obsolete versions, tombstones, uncollected old files, compaction outputs, indexes/metadata, and snapshots.

### 5.4. Trade-Offs Among the Three Goals

A strategy that reduces the number of files needed on read may produce more rewrites and increase WA. A strategy with fewer rewrites may keep many overlapping files, raising RA. Reclaiming space immediately after bulk deletes may require aggressive compaction, temporarily spiking I/O and disk usage.

**You cannot minimize WA, RA, and SA simultaneously without trade-offs.**

---

## 6. Compaction Debt: Maintenance Backlog Accumulating After Writes

If data ingest is continuously faster than the engine can compact, unfinished work accumulates.

A general model:

\[
D(t+\Delta t)
=
\max\{0,D(t)+W_{\mathrm{new}}-W_{\mathrm{done}}\}.
\]

Where \(D\) is the backlog of work requiring compaction measured in a consistently defined unit, not necessarily total raw SSTable bytes.

### 6.1. Signs of Rising Debt

- Number of SSTables/segments or files per level increases.
- Estimated pending compaction bytes increases.
- Flushes cannot keep up with memtables.
- Compaction queue and disk utilization increase.
- Read latency gradually climbs.
- Write stalls/throttling appear.
- Free disk space shrinks even when logical live data does not grow correspondingly.

### 6.2. Flat Debt Does Not Mean Healthy

If the system is throttling frontend writes so compaction can keep pace with incoming writes, backlog may stay flat while **goodput drops**. You must also measure the **rate of rejected/stalled foreground writes**.

### 6.3. Sawtooth Patterns Can Appear

~~~text
Disk used
   ^
   |         /|        /|
   |        / |       / |
   |       /  |      /  |
   |______/   |_____/   |_____> time
       ingest compaction
~~~

An illustrative example: data and files may grow during ingest, then drop after compaction and removal of obsolete files. Real-world dynamics are not necessarily a uniform sawtooth.

### 6.4. Compaction Debt Can Spill from Disk to Memory

If disk is too slow, flushes are delayed and memtables/immutable memtables pile up. Some engines must pause writes to avoid running out of memory; adding RAM does not replace long-term I/O capacity.

---

## 7. WAL, Memtable, and SSTable Lifecycle

A write typically crosses boundaries with different guarantees:

~~~mermaid
sequenceDiagram
    participant C as Java Client
    participant DB as NoSQL Engine
    participant WAL as WAL/Commit log
    participant M as Memtable
    participant D as SSTables
    C->>DB: Write K=v3
    DB->>WAL: Append change
    DB->>M: Apply in memory
    DB-->>C: ACK per configured durability
    Note over M,D: Memtable fills
    M->>D: Flush immutable SSTable
    Note over D: Compaction later merges versions/files
~~~

### 7.1. Do Not Confuse Flush with fsync

- **Memtable flush**: moving data from internal memory to an SSTable/segment file.
- **WAL flush/fsync**: related to log durability across crashes.
- **Filesystem writeback**: OS page cache down to the storage device.
- **Database checkpoint**: marking a recoverable state.

Command names and ACK ordering differ by engine. Never infer from "memtable flushed" that every prior request is durable under every failure model.

### 7.2. Compaction Is Not Required for Read-After-Write

A newly written record in the memtable can still be read according to the consistency contract. Compaction primarily optimizes the storage/read path, not the "transaction commit" step.

### 7.3. Crashes Mid-Compaction

Mature engines have manifest/checkpoint mechanisms to prevent data loss merely because files are being rewritten. However, disk corruption, out-of-space conditions, and recovery bugs still need testing and proper operations; never manually delete active SSTable files.

---

## 8. Common LSM Compaction Strategies

### 8.1. Size-Tiered Compaction Strategy — STCS

Merges groups of SSTables that are similar in size.

**Common advantages:** favorable write amplification for certain write-heavy workloads, implemented by file-size tiers.

**Trade-offs:** many SSTables may have overlapping key ranges; read amplification and temporary disk headroom requirements can be high.

### 8.2. Leveled Compaction Strategy — LCS

Organizes SSTables into levels with tighter overlap bounds at appropriate levels.

**Advantages:** point reads and the scope of files to search can be more predictable.

**Trade-offs:** data may be rewritten across multiple levels, increasing write amplification in some workloads.

### 8.3. Time-Window Compaction Strategy — TWCS

Groups data by time windows, generally well-suited for time-series workloads with TTL where data is mostly written chronologically.

**Advantages:** when data windows expire together, cleanup cost can drop if the data model and timestamps/TTL fit well.

**Trade-offs:** late/out-of-order writes, mixed TTLs, and long-lived data can degrade results; not every event time-series fits TWCS.

### 8.4. Universal/FIFO/Adaptive Strategies

Some LSM engines like RocksDB offer universal/FIFO/leveled compaction; Cassandra adds strategy choices across versions (such as UCS in supported releases). **Never assume configuration names or parameters are equivalent between two engines.**

### 8.5. Choosing by Workload

| Workload | Initial Consideration | What to Measure |
|---|---|---|
| Write-heavy, few point lookups | Size-tiered or write-optimized | WA, disk, read p99 |
| Heavy point reads, mixed updates | Leveled | Read p99, stalls, WA |
| Time buckets, uniform TTL | Time-window | SSTable expiry, tombstones, late data |
| Cache/ephemeral recent data | FIFO when engine supports it and semantics fit | Data loss policy, retention |
| Large mixed workloads | Engine default or adaptive | Actual resource usage and p99 |

Do not switch strategies just because a short benchmark looks better; evaluate backfill, migration, disk headroom, and retention.

---

## 9. Cassandra: An LSM Engine with Explicit Compaction and Tombstones

Apache Cassandra uses memtables, commit logs, and SSTables; compaction manages versions, on-disk files, and deleted data.

A write can create a new SSTable after flush; updates/deletes in the same partition leave fragments that must be merged/reconciled later.

### 9.1. Key Background Activities

- Memtable flush.
- SSTable compaction.
- Tombstone cleanup under safe conditions.
- Repair/anti-entropy across replicas.
- Hinted handoff replay per configuration.
- Read repair/reconciliation per version semantics.
- Streaming SSTables when bootstrapping/rebuilding nodes.
- Index/SAI maintenance depending on enabled features.
- Cleanup after token ownership changes.
- Snapshots/backups and commit-log recycling.

### 9.2. STCS

Often suitable when write throughput matters and overlapping SSTables are tolerable; however, a read may need to inspect many files, and compaction can require substantial disk headroom.

### 9.3. LCS

Often helpful for read-heavy/mixed workloads needing predictable point reads; in return, rewrite I/O can increase. Validate against partition sizes, TTL workloads, and SSD budget.

### 9.4. TWCS

Appropriate when data arrives in time windows and mostly expires via TTL at the same age. For example, daily IoT events with 30-day retention; windowing gives the engine a chance to drop expired SSTables whole.

However, if an SSTable contains long-lived values or writes hit old partitions, dropping entire SSTables is no longer straightforward. **Do not treat TWCS as magic for every dataset that has a timestamp field.**

### 9.5. Unified Compaction Strategy and Version Differences

Newer Cassandra releases may support different strategies and parameters. Before configuring, confirm **engine version, table options, migration path, and behavior** in your exact deployment. Never copy configs across Cassandra 3.x/4.x/5.x without cross-checking.

---

## 10. Cassandra Tombstones and `gc_grace_seconds`

A deleted row in Cassandra cannot simply vanish on every replica immediately.

~~~text
RF=3: A, B, C hold K=v1
B offline
A and C receive DELETE K with a newer tombstone
B still has the old copy
~~~

The tombstone must persist long enough under the right conditions so a stale replica cannot reintroduce a "zombie" value.

### 10.1. `gc_grace_seconds` Does Not Mean "Guaranteed Deletion After Exactly N Seconds"

This parameter participates in the eligibility condition for garbage-collecting tombstones, but **compaction, overlapping SSTables, repairs, and storage conditions** determine when data can actually be purged.

### 10.2. Setting Grace Too Low Introduces Risk

If B stays offline too long, tombstones on A/C disappear, and B returns with the old value, repair/reconciliation can resurrect the record under certain conditions.

### 10.3. Setting Grace Too High Also Has Costs

Retaining tombstones longer increases storage, compaction, and read overhead, especially with heavy TTL/churn data. Do not pick a huge number solely for "safety" while ignoring capacity.

### 10.4. Repair and GC Must Be Designed Together

Ask:

- What is the maximum time a replica may stay offline before re-seeding?
- Does the full repair schedule keep up?
- Are any ranges frequently skipped?
- Do tombstone-heavy tables have dedicated read SLAs?
- Could backup/restore or bootstrapping an old node reintroduce stale data?

### 10.5. Bulk Deletes/TTL Need Planning

A job deleting millions of rows can cause tombstones to spike, degrading read p99 even before disk shrinks. For time-based retention, consider partition bucketing and grouped deletion models rather than generating millions of uncontrolled individual deletes.

### 10.6. Appropriate Diagnostics

Tools such as `nodetool tablestats`, `compactionstats`, `tpstats`, `netstats`, and SSTable/tombstone/repair metrics can assist investigation, though field names and permissions vary by version.

**Only run read-only diagnostic commands in production unless you have an approved runbook for mutating operations.**

---

## 11. Cassandra: How to Distinguish Compaction Overload from a Poorly Modeled Query

Consider an API query:

~~~sql
SELECT * FROM events_by_user
WHERE tenant_id = ?
  AND user_id = ?
LIMIT 100;
~~~

If a partition holds millions of events and massive tombstones, reading 100 live rows may require scanning far more cells/segments than expected.

### 11.1. Signs of a Data/Model Issue

- P99 spikes on a few partitions/key cohorts rather than all of them.
- Tombstone scan warnings or high tombstones read per query.
- Abnormal partition size growth.
- Queries lack an appropriate clustering range bound.
- SSTables per read increase.

### 11.2. Signs of a Node-Wide Maintenance Issue

- Disk read/write utilization rises across the board.
- Sustained growth in compaction backlog.
- Flush backlog / blocked writes.
- All query classes on the node slow down together.
- P99 spikes align with repair/streaming rounds.

### 11.3. Both Can Coexist

A data model that creates lots of tombstones **causes** compaction pressure, and compaction pressure in turn raises read latency. Tuning threads/I/O only treats the symptom; data model and retention pattern remain the root cause.

### 11.4. Do Not Force Manual Major Compaction to "Clean Up Fast"

Manual major compaction can require large disk headroom, drive heavy I/O, affect tombstone handling, and reshape SSTable layouts. Never run it on large tables under peak traffic without understanding the risks and rollback/backup plan.

---

## 12. RocksDB/LevelDB: LSM Mechanics at the Engine Level

RocksDB is an embedded LSM storage engine used inside many applications and data systems. It has:

- WAL and memtables.
- SST files organized in levels.
- Background flush/compaction threads.
- Block cache, Bloom filters, indexes.
- Leveled/universal/FIFO compaction options.
- Rate limiters and write-stall behavior.
- Snapshot/iterator semantics and obsolete-version retention.

### 12.1. Flush Is Not Compaction

**Flush** turns a memtable into an SST file. **Compaction** later sorts/merges SSTables. When memtables fill faster than flushes can keep up, RocksDB can throttle or stall writes.

### 12.2. Compaction Pending Bytes

A useful metric family is estimated pending compaction bytes reported by the engine. If it climbs continuously under steady workload, compaction capacity may not be keeping pace.

### 12.3. Illustrative Properties/Metrics

RocksDB properties commonly used during investigation (available names vary by version):

~~~text
rocksdb.estimate-pending-compaction-bytes
rocksdb.num-running-compactions
rocksdb.num-immutable-mem-table
rocksdb.cur-size-all-mem-tables
rocksdb.stats
rocksdb.levelstats
rocksdb.num-files-at-level<N>
~~~

Not every property exists in every build. Read version-specific docs and avoid polling heavy statistics too frequently.

### 12.4. Common Tuning Areas

- Background jobs/compaction concurrency.
- SST target file sizes and level sizing.
- Write buffers/memtable budgets.
- Rate limits to preserve foreground I/O.
- Per-level compression.
- Bloom/filter/block cache sizing.
- Subcompactions where supported.
- Periodic compaction or bottommost compaction depending on use case.

Each change carries trade-offs across memory, SSD writes, read latency, and disk space.

### 12.5. Compaction Can Temporarily Need Extra Disk Space

Input SSTables generally cannot be deleted until outputs are written and metadata is atomically swapped. If the volume is nearly full, compaction can fail, trapping the system in a vicious cycle: **needing compaction to free space, yet lacking space to compact**.

### 12.6. Do Not Treat RocksDB Settings as Cassandra Settings

Both engines use LSM trees, but their implementations, thread pools, rate controls, replication, and deployments are different.

---

## 13. MongoDB WiredTiger: Checkpoints, Eviction, and Cleanup Differ from LSM

MongoDB with WiredTiger does not use Cassandra's SSTable compaction cycle. Key background work includes:

- Cache eviction and page reconciliation.
- Checkpoints.
- Journal/durability path.
- TTL monitor/background deletion.
- Index builds.
- Collection compaction when requested and supported.
- Replication/oplog maintenance.
- Sharding balancer/chunk migrations.
- WiredTiger history store and versioned data for transactions/snapshots.
- Backup/restore and oplog window management.

### 13.1. WiredTiger Cache Eviction

WiredTiger holds data/index pages in cache. When memory is under pressure or dirty pages accumulate, eviction must select/reconcile pages to free space, increasing CPU/disk work and producing latency spikes.

### 13.2. Checkpoints

A checkpoint creates a storage recovery boundary in the engine. Checkpoint activity can increase disk write pressure, but must not be equated with an "SSTable merge." Journal and checkpoint play distinct roles in crash recovery.

### 13.3. Deleting Documents Does Not Automatically Shrink Filesystem Files

After many deletes, storage may hold **free internal space for reuse** within its data files. `storageSize` / on-disk file size does not necessarily shrink immediately in proportion to logical document count.

### 13.4. `compact` Is a Separate Operation

MongoDB provides a collection `compact` command/tooling depending on version and deployment; it can help reclaim/reorganize storage under certain conditions, but evaluate:

- Impact on concurrent reads/writes.
- Disk headroom requirements.
- Replica set / sharded deployment behavior.
- Permissions and safe execution procedures.
- Realistic expectations of space returned to the OS.

Never use `compact` as a reflex answer for every p99 spike.

---

## 14. MongoDB: TTL Monitor and Index Builds

### 14.1. TTL Indexes Do Not Delete at an Exact Instant

For example:

~~~javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~

If `expiresAt` marks expiration time, the TTL monitor may delete documents **after** that boundary according to its background schedule and system load.

### 14.2. TTL Bursts Can Generate Heavy I/O

If millions of documents share the same `expiresAt`, TTL deletion can produce a massive wave of deletes in the same window, impacting disk, indexes, oplog/replication, and downstream CDC.

### 14.3. Logical Expiry vs. Physical Cleanup

A session with `expiresAt` in the past should be treated as invalid by application access checks even if the TTL monitor has not physically deleted it yet.

### 14.4. Index Builds/Backfills

Building a large index can read substantial data, consume memory/disk, and cause contention depending on version and index type. An index speeds up reads after rollout, but initial creation is a **background workload that needs a capacity budget**.

### 14.5. Sharding Balancer

Chunk/range migrations copy data and update routing, consuming network/disk and shifting load distribution. Do not blame WiredTiger eviction for every latency spike in a sharded cluster.

### 14.6. Observing with Server Metrics

~~~javascript
db.serverStatus().wiredTiger
db.serverStatus().metrics
db.stats()
db.currentOp()
~~~

Specific stat fields vary across MongoDB versions; many commands require appropriate privileges. Correlate `cache bytes`, dirty/eviction activity, checkpoint timings, TTL deletions, replication lag, index builds, and disk IOPS against p99 timestamps.

---

## 15. Redis: Active Expiry, Eviction, Defragmentation, and Persistence

Redis primarily uses in-memory structures; it does not perform Cassandra-style SSTable compaction. Notable background/automatic tasks include:

- **Lazy expiry:** when a key is accessed, Redis detects that it has expired.
- **Active expiry:** background sampling/scanning to purge expired keys.
- **Maxmemory eviction:** removing keys according to policy under memory pressure.
- **Active defragmentation:** reducing fragmentation in supported configurations/versions.
- **RDB snapshot (`BGSAVE`)**.
- **AOF rewrite**.
- **Replica synchronization**.
- **Lazy free / background freeing** for applicable operations.
- **Redis Cluster failover/rebalance/resharding**.

### 15.1. TTL Expiry Is Not a Precision Timer

A key reaching its TTL does not mean a background thread physically deleted it on that exact microsecond. Access paths must treat expired keys according to Redis semantics.

### 15.2. Eviction Differs from Expiry

- Expiry: the key has passed its valid lifetime.
- Eviction: the engine removes keys due to memory pressure and `maxmemory-policy`.

Do not interpret rising `evicted_keys` as "many sessions expired on schedule."

### 15.3. Persistence Also Affects Latency

RDB snapshots and AOF rewrites can use a background child process (`fork`) and copy-on-write (CoW) behavior. Under heavy write workloads, CoW memory and I/O can surge; you need RAM/disk headroom beyond initial `used_memory`.

### 15.4. Active Defrag Is Not Free

Defragmentation can reduce long-term fragmentation, but it consumes CPU. When latency targets are tight, measure benefit and overhead rather than cranking settings to maximum blindly.

### 15.5. Lazyfree

Some commands/configurations offload freeing large objects to a background thread; this avoids blocking the main path too long in appropriate cases, but does not eliminate the memory-freeing work itself. Latency and completion of memory release still follow their own timing.

---

## 16. Redis: Metrics to Inspect During a Spike

Useful commands/indicators depending on deployment conditions:

~~~text
INFO memory
INFO persistence
INFO stats
INFO replication
LATENCY LATEST
LATENCY DOCTOR
SLOWLOG GET
~~~

Metrics guiding investigation:

- `used_memory`, `used_memory_rss`, fragmentation-related metrics.
- `expired_keys`, `evicted_keys`.
- RDB save status/duration, AOF rewrite state.
- Fork latency and copy-on-write memory where reported.
- Command execution latency.
- Replication lag.
- Memory allocator / active defrag state.

### 16.1. `SLOWLOG` Does Not Reflect Full End-to-End Latency

Redis slow log focuses on server command execution time per Redis semantics; it does not fully capture network wait, client pool queuing, or all client-side blocking. Measure both Java and Redis.

### 16.2. Rising RSS Is Not Automatically a Memory Leak

RSS differs from logical used memory due to fragmentation, allocator behavior, shared memory/CoW, and OS behavior. Compare multiple signals and steady-state behavior after traffic subsides before concluding.

### 16.3. `BGSAVE` and AOF Rewrite Can Collide with Peak Traffic

On servers running close to RAM/disk limits, persistence maintenance can cause I/O spikes or persistence failures. Schedule backups/rewrites with actual load in mind.

### 16.4. Redis Is Not Always Safe for Every Critical Business State

Losing persistence/replicas when the cache holds sessions, locks, or idempotency keys has very different consequences from losing a derived cache. Maintenance performance and durability must be designed within the same failure model.

---

## 17. DynamoDB: Managed Background Tasks Still Exist

AWS DynamoDB is a managed service. Users do not tune SSTable levels or compaction threads as in self-hosted RocksDB. Background/online maintenance may still include:

- TTL item deletion.
- Global Secondary Index (GSI) backfill upon creation.
- Service-managed index/storage management.
- Global table replication per configured mode.
- On-demand/provisioned capacity adaptation and partition-level resource management.
- Exports/PITR/backups depending on enabled features.

### 17.1. TTL Deletion Is Asynchronous

An item with `expiresAt` is not guaranteed to be physically deleted at the exact expiration timestamp. Enforce `expiresAt > now` in application read/conditional workflows when business logic requires exact expiration, rather than relying solely on TTL cleanup.

### 17.2. GSI Creation/Backfill

Creating a GSI on a populated table may require backfilling historical data, consuming write capacity/index resources and causing throttling if capacity is undersized.

Before rollout:

- Validate index access patterns.
- Check billing/capacity and potential write impact.
- Monitor index creation/backfill status.
- Do not switch the application to the GSI until the index is ready per contract.
- Test rollback/retry in staging.

### 17.3. GSI Consistency Differs from Base Table Reads

GSIs are typically eventually consistent; index replication lag can produce stale reads. Do not conclude "TTL didn't run" solely because a GSI query still returns an item; distinguish base item freshness from index lag.

### 17.4. Managed Does Not Mean Every Latency Spike Is "AWS Compaction"

When p99 rises, also check:

- Hot partition keys.
- Throttled requests.
- Read/write capacity.
- GSI capacity.
- Client retry/backoff.
- Network/SDK connection handling.
- Item sizes.
- Transaction contention.
- Traffic spikes.

Without metrics proving internal compaction, do not blame an internal process that customers cannot directly observe.

### 17.5. Useful Metrics

From CloudWatch/service metrics and SDKs:

~~~text
ConsumedReadCapacityUnits
ConsumedWriteCapacityUnits
ReadThrottleEvents / WriteThrottleEvents
SuccessfulRequestLatency
SystemErrors / UserErrors
GSI-related capacity and throttling metrics
TimeToLiveDeletedItemCount (when available)
~~~

Exact names/semantics can differ by dimension and API version; consult official service documentation for your deployment.

---

## 18. Elasticsearch/OpenSearch: Lucene Segment Merges

Elasticsearch/OpenSearch is built on Lucene segments. Writes create document versions and segments; updates/deletes mark documents inactive, and segments are later merged to reclaim space and optimize reads.

~~~text
Indexing:
  new docs / updates / deletes
       |
       v
  Segment A / Segment B / Segment C
       |
       v
  Background segment merge
       |
       v
  Segment D (live docs compacted)
~~~

### 18.1. Refresh, Flush, and Merge Are Distinct

- **Refresh** makes changes searchable under the near-real-time model.
- **Flush/translog management** handles persistence/recovery bookkeeping.
- **Merge** combines segments and can reclaim deleted-document storage.

A deleted document may disappear from search after refresh, yet its physical bytes are not reclaimed until appropriate merge cycles complete.

### 18.2. Bulk Indexing Creates Merge Pressure

Ingesting millions of documents rapidly increases segment count and merge I/O; search p99 can degrade while merges run. Bulk batch size, index refresh interval, and shard count all matter.

### 18.3. Force Merge Requires the Right Phase

Force merge may be appropriate for **read-only** indexes or after rollover in certain workflows, but it is extremely I/O- and disk-heavy and should not be run broadly on write-heavy indexes.

### 18.4. Shard Relocation and Recovery

Shard movement/recovery consumes network and disk; it can overlap with merges. Do not blame a latency spike solely on segment merges if the cluster is actively rebalancing shards.

### 18.5. Observability

~~~text
GET /_nodes/stats/indices/merges
GET /_stats/merge
GET /_cat/segments?v
GET /_cluster/health
~~~

Also collect node CPU, disk watermarks, JVM GC, indexing/search p99, thread-pool rejections, and recovery progress. Exact endpoints/fields depend on Elasticsearch/OpenSearch version.

---

## 19. Couchbase and Document Stores with Disk Compaction

Couchbase has a data service, indexes, DCP/replication streams, and operations such as auto-compaction depending on configuration/service. Beyond document expiry/deletion, disk fragmentation and index maintenance also occur.

### 19.1. Data Compaction vs. Index/View Compaction

Depending on version and index type, the data store and index store may require separate maintenance. Purging data in a bucket does not mean secondary indexes reclaim space simultaneously.

### 19.2. Auto-Compaction Windows

Thresholds/schedules can be configured on supported versions/deployments. Monitor foreground KV read/write impact and disk I/O—not merely whether the "compaction job finished."

### 19.3. DCP, Replicas, and XDCR

Replication/catch-up/streaming across nodes or regions creates background network and disk load. Completing a compaction job does not guarantee remote replicas or views have applied all mutations.

### 19.4. TTL, Tombstones, and Purge Intervals

In systems with metadata purge intervals, evaluate offline replica/consumer windows, backup/restore, and replay horizons to avoid resurrecting stale copies or losing deletion events.

### 19.5. Do Not Copy Cassandra Settings to Couchbase

The word "compaction" is shared, but data structures, configuration units, auto-compaction mechanics, and metrics differ significantly. Rely on metrics and official settings for your actual release.

---

## 20. Neo4j and Graph Databases: Different Maintenance Shapes

Graph databases may perform:

- Page cache eviction.
- Transaction-log checkpointing/rotation.
- Index population/rebuild.
- Store compaction / space reuse depending on engine.
- Background statistics/maintenance.
- Cluster replication/catch-up.
- JVM GC if the server runs on the JVM.

### 20.1. Slow Graph Traversals Are Not Necessarily GC

A traversal whose neighbors/hops fan out explosively can be expensive even with zero background maintenance. Inspect query plans and cardinality before blaming background activity.

### 20.2. Index Population

Building an index over a large graph can consume substantial resources. Measure progress, memory, page-cache hits, and impact on query latency.

### 20.3. Transaction Logs and Checkpoints

When managing log retention/backups, distinguish files needed for recovery from prunable files. Never manually delete transaction logs just because a volume is filling up.

### 20.4. General Lesson

Even when people say "GC," underlying storage optimization mechanics differ; identify the **actual point of resource contention** instead of looking for a universal "compact now" button across all databases.

---

## 21. Quick Comparison by System

| System | Notable Background Work | Common Symptoms | Intervention Paths to Check |
|---|---|---|---|
| Cassandra | Flush, SSTable compaction, tombstone GC, repair | SSTables/tombstones, pending compactions, disk I/O | Data model, strategy, repair, throughput |
| RocksDB | Memtable flush, leveled/universal compaction | Pending bytes, write stalls, level stats | Rate limits, compaction options, I/O headroom |
| MongoDB WiredTiger | Cache eviction, checkpoint, TTL, indexes, balancer | Dirty/eviction metrics, checkpoint, TTL ops | Queries/indexes, cache config, TTL schedule, shard distribution |
| Redis | Expiry, eviction, defrag, RDB/AOF rewrite | Fork, RSS/fragmentation, expiry/eviction counts | Memory, TTL/eviction policy, persistence headroom |
| DynamoDB | Managed TTL, GSI backfill, replication | Throttles, capacity metrics, index status | Key design, capacity, backfill rollout |
| Elasticsearch | Lucene merge, refresh, translog, shard recovery | Segments/merge I/O, JVM GC, rejected tasks | Bulk rate, shards, rollover, merge scheduling |
| Couchbase | Data/index compaction, expiry, replication | Fragmentation, compaction progress, disk queue | Auto-compaction, capacity, index/replica load |
| Neo4j | Checkpoints, logs, index population, page cache | Page cache misses, index progress, GC | Query design, index rollout, log/disk headroom |

This table is meant to **guide observation**, not replace version-specific documentation or managed vs. self-hosted distinctions.

---

## 22. Background Tasks Can Collide: "Maintenance Storms"

An operational scenario:

~~~text
00:00  TTL expires many keys
00:05  Analytics export reads full table
00:10  DB snapshot backup starts
00:12  New secondary index backfill starts
00:15  Node repair/catch-up begins
00:20  LSM compaction backlog rises
~~~

Each job may be acceptable in isolation; when their schedules overlap, they contend for disk/network and turn p99 into a heavy tail.

### 22.1. Look at Resource Budgets

You can classify workloads into tiers:

- Critical foreground reads/writes.
- Essential background maintenance.
- Optional analytics/backfills.
- Recovery/repair.
- Backups/snapshots.

### 22.2. Do Not Defer All Maintenance Forever

Always prioritizing foreground work while starving compaction/repair increases debt and risk. A sound maintenance schedule ensures **long-term steady state**, not just pretty p99 right now.

### 22.3. Schedule Maintenance Windows Around Workload

Running backfills/index builds during low-traffic windows helps, though not every engine supports scheduling internal compaction. With managed services, you can still control **application load or self-managed jobs** rather than internal schedulers.

### 22.4. Topology Changes Can Disrupt Any Schedule

Bootstrapping a new node or replacing a disk can trigger unplanned streaming/repair load. Capacity plans must include headroom for abnormal events.

---

## 23. Why Does p99 Latency Jump While p50 Stays Flat?

A trace of 1,000 requests:

~~~text
950 requests: 10 ms
45 requests:  60 ms
5 requests:  500 ms
~~~

p50 can stay near 10 ms while p99 reflects the slow tail caused by queue contention or pauses.

### 23.1. Maintenance Can Affect Requests Unevenly

- Only one shard is running heavy compaction.
- Only a specific key range holds heavy tombstones.
- Only requests touching cold SSTables slow down.
- Only one Java process hits a GC pause.
- Only a replica leader is taking a snapshot.

### 23.2. Never Measure Only Averages

Track meaningful p50, p95, p99, max, error rates, timeouts, retries, and throughput. With histograms, watch for coordinated omission (a load generator stalling when blocked, masking overload).

### 23.3. Per-Layer p99 Does Not Simply Add Up

A request traverses network, queues, DB, and decoding. End-to-end p99 **does not automatically equal** the arithmetic sum of per-layer p99s because distributions and correlations differ.

### 23.4. Tails Can Come from Retries

A driver timing out after 200 ms and retrying turns a single logical request into 450 ms even though each DB attempt took 100–200 ms. Server-side and client-side metrics can tell two different stories; correlate via request IDs.

---

## 24. Measure Work and Saturation, Not Just Latency

A useful dashboard has four layers:

### 24.1. Workload Inputs

- Logical reads/writes/deletes per second.
- Item/row/document size distribution.
- Write update/delete ratio.
- TTL expiration rate.
- Read selectivity, scans/range reads.
- Per-partition/key popularity.
- Backfill/batch/analytics traffic.

### 24.2. Maintenance Progress

- Compaction bytes read/written per second.
- Pending compaction bytes/files.
- Flush queue/latency.
- Tombstone age/count.
- TTL deleted items/s.
- Index build progress.
- Repair/catch-up progress.
- Disk space reclaimed.

### 24.3. Resource Saturation

- CPU/steal, memory/RSS.
- Disk IOPS, read/write throughput, device busy/queue depth.
- Page-cache misses.
- Network throughput/RTT.
- JVM GC pause/allocation.
- Database thread-pool/executor queues.
- Connection acquisition wait times.

### 24.4. User Impact

- End-to-end p50/p95/p99.
- Successful logical operations/s (*goodput*).
- Timeouts, throttles, retries.
- Data staleness/read-model lag.
- Error budgets.
- Correctness invariants (no lost writes / no resurrected deletes).

**Only when the first three layers and user impact appear on the same timeline do we have grounds to attribute a latency spike to background tasks.**

---

## 25. A Capacity Model for Compaction I/O

Suppose:

~~~text
Application logical ingest:     4,000 writes/s
Average logical write size:     1 KiB
Effective physical WA estimate: 8
~~~

Logical throughput:

\[
R_{\text{logical}}
=4000 \times 1\text{ KiB/s}
=3.90625\text{ MiB/s}.
\]

If WA = 8 under the chosen measurement scope:

\[
R_{\text{physical-write}}
\approx 31.25\text{ MiB/s}.
\]

That is estimated storage write traffic, **before adding** network replication, compaction disk reads, analytics scans, or other workloads if WA does not already include them.

### 25.1. Budget Against Remaining Capacity

For example, if the device has a safe sustained write budget of 60 MiB/s for the database under test conditions and other workloads use 20 MiB/s, about 40 MiB/s remains; 31.25 MiB/s is still within budget, leaving only ~8.75 MiB/s of headroom.

If a bulk backfill adds 20 MiB/s, total traffic exceeds budget; latency and backlog can spike. Never substitute marketing "max SSD throughput" for sustained bandwidth under mixed reads/writes.

### 25.2. WA Is Not Constant

It varies with key distribution, deletes, compaction strategy, level fullness, compression, index writes, and snapshot retention. The value 8 is merely an example.

### 25.3. Do Not Forget Read I/O

Compaction usually both reads and writes; disk read budget is also needed. Many engines exhibit cache/page-cache interactions where compaction/backfill scans evict hot foreground reads from memory.

### 25.4. Do Not Forget Replication

RF=3 can multiply total physical cluster work under certain conditions, yet you cannot simply compute WA×RF for every engine because replication protocols, data movement, and storage layouts differ.

---

## 26. Sizing Disk Headroom for Compaction

A node holding 500 GiB of **logical live data** does not mean a 500 GiB disk is enough:

- Old versions/tombstones may still remain.
- Flushes create new files.
- Compaction temporarily retains both input and output files.
- Snapshots/backups use hardlinks or copies depending on the engine.
- Index builds require extra disk space.
- Repair/bootstrap may stream additional SSTables.
- WAL/commit logs also occupy disk.
- Disk fragmentation and filesystem overhead exist.

### 26.1. There Is No Single Universal Headroom Ratio

Some operations may require temporary space approaching a large fraction of the input data. The ratio depends on strategy, compaction scheduling, and workload.

### 26.2. Disk Full Makes Everything Worse

Without room to write compaction outputs, the engine cannot reclaim old files and hits write stalls. Manually deleting WAL/SSTables to free space can cause corruption/data loss.

### 26.3. Track Daily Disk Growth

Chart:

~~~text
logical_live_bytes
physical_storage_bytes
obsolete_version_bytes (if exposed)
pending_compaction_bytes
disk_free_bytes
snapshot/backup_reserved_bytes
~~~

If logical live data stays flat while physical storage keeps climbing, investigate retention/compaction/history store/index backlog.

### 26.4. Shard Imbalance

A cluster with 30% overall free space can still suffer an outage if one shard/node is down to 3% free. Track capacity **per node / per shard**, not just cluster average.

---

## 27. JVM Garbage Collection in Java Clients/Servers

If the NoSQL engine or application runs on the JVM, JVM GC is an independent source of latency.

### 27.1. When to Suspect GC

- Application p99 spikes share timestamps with GC pauses.
- GC logs/JFR record pause durations or heap cycles.
- Allocation rate spikes from deserializing large documents.
- Object churn from `List<Document>` / JSON conversion.
- Heap occupancy hovers near the limit.
- CPU spent on GC rises.

### 27.2. An Anti-Pattern Example

~~~java
List<Document> all =
    mongoCollection.find(filter).into(new ArrayList<>());
~~~

If the query returns millions of documents, the application retains all objects on the heap. Memory/GC pressure can be severe; a better approach is a cursor with bounded batching as needed.

### 27.3. Streaming Does Not Eliminate Allocation Automatically

Reactive `Flux` reduces the need to materialize a full list, yet it still allocates objects/buffers/operator state. Calling `collectList()` at the end of the pipeline can still pull everything into heap.

### 27.4. JVM GC and DB Storage Maintenance Can Compound

A Java process hitting a GC pause processes responses slowly, triggering client retries; if the database happens to be compacting at the same time, latency worsens further. Trace both sides.

### 27.5. Do Not Force One Collector Across Every JDK

G1 and ZGC have different trade-offs and behaviors across JDK versions. Choose based on measurements, heap requirements, and SLOs. Never tune JVM GC to cure a database disk bottleneck.

---

## 28. Isolating Root Cause Using a Timeline

One way to investigate a spike at 02:10:

~~~text
02:08  API p99: 12 ms
02:09  Compaction pending bytes rises
02:10  Disk write throughput hits limit
02:10  API p99: 250 ms
02:10  JVM GC pause: no increase
02:12  Compaction pending bytes drops
02:13  API p99: 14 ms
~~~

This is **suggestive correlational evidence**, not yet proof of causality.

### 28.1. Check Confounders

Did a batch job or traffic burst also start at 02:09? Was there a node restart, network jitter, backup, or index build?

### 28.2. Compare Unaffected Nodes

If only node A is compacting and only keys on A see higher latency, causation is more plausible. However, load-balancer retries can spread indirect impact to other nodes.

### 28.3. Controlled Experiments

In staging:

1. Generate a production-like workload.
2. Observe steady state.
3. Increase/decrease maintenance concurrency/rate within safe bounds.
4. Hold the request mix constant.
5. Measure p99, backlog, goodput, and storage.
6. Repeat across multiple cycles.
7. Re-verify correctness and recovery.

### 28.4. Do Not Stop Production Compaction Just to Test a Hypothesis

Many engines rely on compaction to maintain long-term bounds. Disabling or throttling it excessively can trigger instability later. Use a canary or staging under an approved change process.

---

## 29. Short Benchmarks Easily Produce "False Good Results"

A 60-second benchmark only generates 10 GiB of writes, whereas the engine's compaction cycle needs minutes or hours to build debt. Stopping right when ingest stops lets the benchmark skip paying the maintenance cost.

### 29.1. Distinguish Three Phases

1. **Warm-up:** warm caches, connections, and compaction levels.
2. **Sustained steady load:** long enough to confirm backlog does not grow unboundedly.
3. **Recovery/cool-down:** after stopping load, measure time to drain maintenance debt, reclaim disk, and restore read performance.

### 29.2. Time-Series/TTL Needs Realistic Simulation Windows

With 30-day retention, a 30-minute benchmark will not reflect expiration and tombstone churn. You can use a staging dataset with shorter valid TTLs to simulate the lifecycle, while avoiding claims of exact production equivalence.

### 29.3. Bulk Deletes

Measure both immediately after DELETE and after compaction/cleanup completes. A fast DELETE command does not prove disk usage and read p99 recover immediately.

### 29.4. Index Backfills

Measure baseline, build period, and post-build. An index can improve query p99 after completion while breaking SLOs during rollout if unbudgeted.

### 29.5. Measure Pending Maintenance After the Test

A benchmark with green p99 that leaves behind 100 GiB of pending compaction debt is not a reliable measurement of sustained capacity.

---

## 30. Workload Matrix for Testing Background Tasks

| Scenario | Write/Read Pattern | Background Task to Observe | Oracle |
|---|---|---|---|
| W01 | High-rate insert-only | Flush/compaction | Sustainable throughput, pending bytes |
| W02 | Updates on same hot keys | Old-version compaction | WA, read latency, SSD writes |
| W03 | Random updates across many partitions | Compaction and cache churn | p99 and CPU/disk |
| W04 | Synchronized TTL expiration | Expiry/tombstones | Deletion lag and p99 |
| W05 | Staggered TTL expiration | Steady background deletion | Resource smoothness |
| W06 | Bulk delete | Tombstone cleanup | Disk reclaim, no resurrection |
| W07 | Range scans concurrent with ingest | Read/compaction contention | Read p99, IO budget |
| W08 | New index build | Index backfill | Foreground SLO/throttling |
| W09 | Node repair/replica catch-up | Streaming/anti-entropy | Lag, throughput, no data loss |
| W10 | Shard rebalance | Data movement | Key hotspots, network, p99 |
| W11 | Snapshot/backup | Checkpoint/copy load | Latency, backup success |
| W12 | Disk nearly full in test | Compaction pressure | Predictable reject/stall, recovery |
| W13 | Long transaction/snapshot | Old-version retention | Storage growth, cleanup |
| W14 | Large result materialization | JVM GC | Heap, GC p99 |
| W15 | Small result streaming | Cursor/page cache | Bounded memory |
| W16 | Redis AOF rewrite | Fork/CoW/disk I/O | p99, memory headroom |
| W17 | Redis mass expiry | Active expiry | CPU, expired key backlog |
| W18 | DynamoDB GSI backfill | Managed index population | Write throttling, index ready |
| W19 | Elasticsearch bulk index | Segment merge | Merge bytes/segments, search p99 |
| W20 | Cassandra time buckets | TWCS and TTL aging | SSTable drop, late data cost |
| W21 | Offline replica past grace | Tombstone GC/repair | No zombie data/reseed |
| W22 | Restore old backup | Replay and cleanup | Deletes/versions do not regress |
| W23 | Rolling schema migration | Background backfill + CDC | No gaps, p99 budget |
| W24 | Burst load then idle | Debt drain | Time-to-recover and disk headroom |
| W25 | Concurrent compaction+backup | Maintenance overlap | Admission and SLO |
| W26 | Device I/O throttled | Flush/compaction stalls | Bounded queue, graceful reject |
| W27 | Mixed hot/cold tenants | Per-partition maintenance | Isolation/fairness |
| W28 | Cross-region failover | Replication/rebuild | Source correctness + recovery p99 |

---

## 31. Testing Background Tasks Without Corrupting Data

Performance tuning must never break correctness.

### 31.1. Tombstone Resurrection

Cassandra: if tombstones are purged too early relative to offline replicas/repairs, old records can resurrect.

### 31.2. Crashes During Compaction

After a crash/restart during compaction/flush (in staging), committed writes must recover per the durability contract. Do not just check that "the process came back up"—verify data and versions.

### 31.3. TTL and Business Expiry

The database may clean up physically at a lag, but the application must never accept an expired token or reservation while waiting for the TTL monitor.

### 31.4. Snapshots and Deletes

Restoring a pre-delete snapshot after an incident can resurrect PII. You need a deletion ledger/replay or revalidation per policy.

### 31.5. Index Backfill Correctness

Index builds must catch up with concurrent updates/deletes per protocol. Reading from an index before it is ready can return incomplete or stale results.

### 31.6. Migration Versioning

During background backfill, newer writes must not be overwritten by older snapshot copies. Verify version/checkpoint guards.

---

## 32. Throttling Compaction Instead of Fixing the Data Model: A Dangerous Trade-Off

An anti-pattern:

~~~text
Latency rises -> set compaction workers to 0
              -> latency looks good for 5 minutes
              -> SSTables and disk grow
              -> reads must scan many files
              -> write stalls + disk full
~~~

### 32.1. Targeted Tuning

Reducing I/O aggressiveness may be necessary to protect foreground latency during peak windows, but you must have a **plan to pay down the debt** and monitor backlog.

### 32.2. Pick a Cleanup-Friendly Data Model

When TTL is organized into time buckets with bounded windows, the engine can drop data far more efficiently than deleting individual scattered rows.

### 32.3. Reduce Write Amplification in the Application

- Avoid rewriting large documents for tiny changes when the data model allows it.
- Reduce duplicate/unnecessary writes.
- Batch updates according to engine semantics.
- Remove unused indexes.
- Avoid excessive unnecessary TTL churn.
- Reduce hot-key contention.

### 32.4. Reduce Read Amplification

- Query by partition/key.
- Bound range scans.
- Use appropriate indexes/Bloom filters.
- Reduce tombstone-heavy partitions.
- Tune compaction strategy based on benchmarks.
- Monitor page/block cache hit ratios.

### 32.5. Never Sacrifice Data to Improve p99

Disabling WAL, lowering replication, or forcing tombstone GC without understanding durability/consistency guarantees are far larger changes than maintenance tuning. Only do so if the business contract genuinely accepts it and has approved it.

---

## 33. Java: Measuring Latency at the Repository Boundary

A sound approach in Java applications is using Micrometer `Timer` to measure the latency of logical database operations. For example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import java.util.concurrent.CompletionStage;
import java.util.function.Supplier;

public final class NoSqlTiming {

    private final MeterRegistry registry;

    public NoSqlTiming(MeterRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public <T> T timeSync(
            String operation,
            Supplier<T> work) {

        Timer timer = Timer.builder("nosql.client.operation")
            .tag("operation", operation)
            .tag("mode", "sync")
            .register(registry);

        return timer.record(work);
    }

    public <T> CompletionStage<T> timeAsync(
            String operation,
            Supplier<CompletionStage<T>> work) {

        Timer timer = Timer.builder("nosql.client.operation")
            .tag("operation", operation)
            .tag("mode", "async")
            .register(registry);

        Timer.Sample sample = Timer.start(registry);

        try {
            return work.get().whenComplete((value, error) ->
                sample.stop(timer)
            );
        } catch (RuntimeException | Error failure) {
            sample.stop(timer);
            throw failure;
        }
    }
}
~~~

### 33.1. Measure Until the Operation Actually Completes

With async code, measuring only how long `client.getItem()` takes to return a `CompletableFuture` measures **request submission**, not I/O completion.

### 33.2. Never Use Arbitrary Key/Tenant/User IDs as Metric Tags

A metric tag containing millions of document IDs causes **high cardinality** and inflates monitoring costs. Use bounded labels such as `operation=point_read`, `store=cassandra`, `result=success/error`.

### 33.3. Separate Logical Operations from Attempts

A logical request might retry 3 times. Track separately:

~~~text
nosql.logical_latency
nosql.attempt_latency
nosql.attempt_count
nosql.timeout_count
~~~

Never report attempts/s as business request goodput.

### 33.4. Limitations of the Illustrative Code

This snippet omits result status tags, cancellation semantics, and tracing context. If a future completes early due to a local timeout while the remote operation keeps running, `sample.stop` measures **caller-visible completion**, not necessarily server-side request completion.

### 33.5. Cassandra/MongoDB/Redis Metric Paths Differ

The repository adapter above works at the application layer, but it does not replace driver metrics (pool wait, retries, server selection, cursor fetches) or server metrics (compaction, cache eviction, TTL).

---

## 34. Java: Bounded Execution for Application-Managed Maintenance Jobs

You do not directly control engine compaction from Java code, but **backfill, warm-up, export, and reindex** jobs owned by the application can be bounded.

~~~java
import java.util.concurrent.Semaphore;

public final class BoundedBackfill {

    private final Semaphore permits;

    public BoundedBackfill(int maxConcurrentBatches) {
        if (maxConcurrentBatches < 1) {
            throw new IllegalArgumentException(
                "Positive concurrency is required"
            );
        }
        permits = new Semaphore(maxConcurrentBatches);
    }

    public boolean processBatch(Runnable batch) {
        if (!permits.tryAcquire()) {
            return false; // Scheduler retries later; do not hot-loop.
        }

        try {
            batch.run();
            return true;
        } finally {
            permits.release();
        }
    }
}
~~~

### 34.1. Gating Is Not Scheduling

The snippet bounds batch concurrency **within a single JVM**. If the job runs across 10 instances, system-wide work can still be 10x higher. Use a job-wide or cluster-wide budget when appropriate.

### 34.2. Do Not Block Indefinitely Waiting for Permits

A backfill job competing with checkout over the DB needs pause/retry/deadline logic. Queuing millions of tasks waiting on a semaphore does not solve capacity.

### 34.3. Checkpointing and Idempotency

If a batch updates the DB and the process crashes before marking completion, retries must be safe. Use stable batch IDs, source versions, and post-commit checkpoints rather than relying solely on a semaphore.

### 34.4. Dynamic Throttling

The job can reduce concurrency when DB p99 or pending compaction bytes rise, scaling back up only when sufficient headroom returns. Prevent oscillation with hysteresis and observation windows.

---

## 35. Benchmarking Without Coordinated Omission

A load generator that sends the **next request only after the previous one completes** lowers offered load when the DB slows down, causing latency reports to understate actual queuing.

### 35.1. Closed-Loop Load

~~~text
client -> request -> wait response -> next request
~~~

This fits certain goals, but throughput drops automatically as latency rises.

### 35.2. Open-Loop or Arrival-Rate Control

~~~text
Scheduled arrivals at 1,000 requests/s
       |
       v
Measure queueing, rejects, completed requests, p99
~~~

This helps observe saturation and backlog under steady offered load. However, the tool must properly account for in-flight/incomplete requests and include safeguards against overloading the cluster.

### 35.3. Record Complete Population Statistics

Record:

- Offered operations.
- Accepted/rejected counts.
- Timed out operations.
- Successful completions.
- Retry attempts.
- P99 of logical requests, not just successes if errors make up a significant share.

### 35.4. The Goal Is Steady-State Sustainable Capacity

An engine handling 50,000 ops/s for 2 minutes while compaction debt grows unboundedly may have a much lower sustained capacity.

---

## 36. Performance Across Data Lifecycle Stages

A thorough test should pass through multiple states:

~~~mermaid
flowchart LR
    A["Empty / warmed cache"] --> B["Sustained writes"]
    B --> C["SSTables/segments accumulate"]
    C --> D["Compaction/GC active"]
    D --> E["TTL/deletes accumulate"]
    E --> F["Repair/rebuild/backup"]
    F --> G["Long-running steady state"]
~~~

### 36.1. Newly Created Database State

Few SSTables/segments, zero tombstones, and no aged data in cache; several read/write paths behave differently from production after 6 months.

### 36.2. Heavily Updated State

Old versions and index maintenance accumulate. Insert-only benchmarks fail to represent update-heavy workloads.

### 36.3. Heavy TTL/Delete State

Storage bloat and reads filtering out deleted data can dominate. Low `DELETE` command latency reveals nothing about cleanup cost.

### 36.4. Post-Failure Recovery State

Replicas catching up, snapshots restoring, and compaction/repair running together are often when business SLOs are hardest to maintain. Conduct disaster recovery capacity testing within safe bounds.

---

## 37. Reserving Resources for Foreground vs. Background Work

One illustrative allocation (example only, not a universal config):

~~~text
Disk sustainable mixed I/O budget = 100 units
Critical foreground reserve        = 55
Essential compaction/repair         = 25
Optional backfill/analytics         = 10
Safety margin                       = 10
~~~

### 37.1. No Hard Limit Is Perfect

Some engines cannot isolate CPU/I/O strictly by task type; OS cgroups and I/O schedulers vary in effectiveness. Measure empirically rather than treating the budget above as a hard guarantee.

### 37.2. Foreground Traffic Varies

Peak traffic can slow down compaction; afterward, maintenance must ramp up to pay down debt. If peak load lasts 24/7, a strategy of "compact during idle hours" is unsustainable.

### 37.3. Backfills Are Deferrable Work

If an index migration or export is non-critical, pausing it while the engine repairs/compacts usually makes more sense than halting core compaction.

### 37.4. QoS and Tenants

In multi-tenant systems, one tenant generating heavy TTL/delete churn can degrade another tenant's p99. Use partitioning, quotas, workload isolation, and fairness controls at the application/service layer.

---

## 38. Failure Modes to Watch When Tuning Maintenance

| Failure Mode | Symptoms | Risk If Mishandled |
|---|---|---|
| Rising pending compaction | Disk I/O near ceiling, SSTable count climbs | Write stalls or disk full |
| Flush backlog | Memtables/dirty buffers grow | Write throttling / OOM |
| Tombstone accumulation | High read p99, space unreclaimed | Zombie data if GC'd too early |
| Long-running snapshot | Old versions cannot be purged | Disk / history store bloat |
| Active index build | Write p99 rises, throttling | Partial index / premature reads |
| Repair + compaction | Overlapping CPU/disk/network load | Replica lag, availability drop |
| Redis AOF rewrite | Fork/CoW/memory spike | OOM / persistence failure |
| Mongo TTL burst | Delete/oplog/index load spike | CDC lag, query latency |
| Dynamo GSI backfill | Write throttling / index status lag | SLO violation |
| Elasticsearch merge storm | High search/index p99 | Disk watermark breaches / rejections |
| JVM GC pressure | Long pauses or high GC CPU | Deadline/retry cascade |
| Over-aggressive cleanup | Old data reappears or events skipped | Correctness / privacy violation |
| Under-aggressive cleanup | Disk continues growing | Storage exhaustion |
| Restoring old backup snapshot | Deleted records return | Data privacy / consistency breach |

### 38.1. Many Failure Modes Form Causal Chains

Bulk delete → tombstones → compaction backlog → disk pressure → write stalls → retries → even more requests. Merely increasing client timeouts can prolong the chain without fixing the cause.

---

## 39. Runbook When p99 Spikes Alongside Compaction or GC

### Step 1 — Define Scope

- All requests or only reads/writes?
- All nodes/shards or a single partition?
- Only one tenant/key range?
- Shortly after a deploy, index change, TTL wave, or batch job?
- Did p99 rise while goodput dropped?

### Step 2 — Collect a Synchronized Timeline

Record timestamps for:

~~~text
application p50/p95/p99
logical QPS / error / retries
server CPU/memory
disk read/write IOPS and throughput
compaction/flush/TTL/index progress
JVM GC pauses
replication lag and maintenance jobs
~~~

### Step 3 — Classify by Engine

**Cassandra/RocksDB:** SSTables/levels, pending bytes, stalls, tombstones, repair.

**MongoDB:** WiredTiger eviction/checkpoint/dirty pages, TTL, indexes, balancer.

**Redis:** expiry/eviction, fork/CoW, AOF rewrite, defrag, persistence, command latency.

**DynamoDB:** throttles, capacity, hot keys, GSI backfill, TTL; do not assume internal compaction blindly.

**Elasticsearch:** merge/segments, indexing/search queues, JVM GC, shard recovery.

### Step 4 — Protect Foreground Traffic

- Pause/throttle optional backfills/exports.
- Bound client retries and in-flight concurrency.
- Avoid unbounded queues.
- Preserve capacity for critical business writes.
- If capacity is insufficient, shed/defer a controlled fraction of requests.

### Step 5 — Verify Long-Term Stability

- Is compaction debt decreasing?
- Is free disk space recovering?
- Is the pending TTL/delete backlog draining?
- Is replica lag shrinking?
- Have p99 and goodput returned to normal?

### Step 6 — If Maintenance/GC Settings Must Change

- Read exact engine/version documentation.
- Simulate in staging with a sufficiently large dataset.
- Estimate I/O and disk headroom.
- Roll out via canary and monitor debt.
- Do not change multiple knobs at once.
- Keep a documented rollback path to prior settings.

### Step 7 — Reconcile Correctness

Verify committed writes, delete/tombstone safety, index query results, backup/restore viability, and any sensitive business invariants.

### Step 8 — Postmortem

Document root cause, triggering workload, compaction window, measured WA/RA/SA, config changes, data-loss risks, and regression tests to prevent recurrence.

---

## 40. Exercise 1 — Classify Tasks by Engine

Given these observations:

~~~text
A. Cassandra shows high SSTable counts and tombstone warnings.
B. MongoDB shows rising dirty cache pages and checkpoint duration.
C. Redis used_memory_rss rises during BGSAVE.
D. DynamoDB creates a large GSI on an active table.
E. Elasticsearch has many deleted docs while disk usage stays flat.
F. Java API experiences 400 ms GC pauses.
~~~

Explain:

1. Is each LSM compaction, TTL, segment merge, JVM GC, or another task?
2. Which metric helps confirm each observation?
3. What is the primary contended resource?
4. What is the lowest-risk intervention path?
5. Why isn't there one universal "run compact" button for every case?

---

## 41. Exercise 2 — Calculate Write Amplification and Capacity

An application ingests:

~~~text
6,000 writes/s
2 KiB logical payload/write
Observed WA = 5
Disk sustained write budget = 80 MiB/s
Other workloads = 25 MiB/s
~~~

1. Compute logical MiB/s.
2. Estimate physical write MiB/s using the given WA.
3. How much write bandwidth headroom remains?
4. If a backfill adds 30 MiB/s, what can happen?
5. Why must the conclusion also account for compaction read I/O, replication, and skew?
6. Why can WA change as the dataset grows larger?

Hint:

\[
6000\times2\text{ KiB}
=11.71875\text{ MiB/s}.
\]

\[
R_{\mathrm{physical}}\approx58.59\text{ MiB/s}.
\]

Adding 25 MiB/s from other writes already exceeds 80 MiB/s even before the backfill starts.

---

## 42. Exercise 3 — Compaction Debt After Peak

An engine generates 10 GiB/hour of new compaction work under normal load and processes 12 GiB/hour. During peak, the workload generates 25 GiB/hour while processing capacity remains 12 GiB/hour.

1. After 4 hours of peak, how much has debt increased?
2. After peak ends, leaving 2 GiB/hour of spare processing capacity, how long will it take to pay down the debt?
3. If disk headroom is only 30 GiB, what is the risk?
4. How can workload/indexes/TTL be adjusted to reduce debt generation?
5. Why might increasing background threads fail to raise throughput if the SSD is already saturated?

Hint: debt increases by \(25-12=13\) GiB/hour, reaching 52 GiB after 4 hours, taking ~26 hours at 2 GiB/hour spare capacity in this simplified model.

---

## 43. Exercise 4 — Cassandra and Zombie Data

An RF=3 Cassandra cluster:

~~~text
Node C offline for 10 days.
A/B receive DELETE for millions of rows.
Tombstones are GC'd when eligible.
C rejoins with old values.
~~~

Answer:

1. What problem do tombstones exist to solve?
2. Why is `gc_grace_seconds` not an exact-hour deletion timer?
3. How must repair/reseed coordinate with the offline horizon?
4. Why is lowering grace purely to save disk dangerous?
5. Why does retaining tombstones for a very long time also incur costs?
6. When the workload is mainly time-series TTL, under what conditions does TWCS fit?
7. What tests and metrics are needed before changing compaction strategy?

---

## 44. Exercise 5 — MongoDB TTL and Checkpoints

A MongoDB collection has 50 million sessions, with many documents expiring together at 00:00.

1. Will the TTL monitor delete all of them at exactly 00:00?
2. What happens to write load, indexes, oplog, and CDC?
3. How should session queries check `expiresAt`?
4. How can TTL bursts be smoothed out?
5. If on-disk files do not shrink right after deletes, does that prove TTL is broken?
6. Why does running WiredTiger `compact` require its own capacity/maintenance plan?
7. Which metrics distinguish TTL load from checkpoint/eviction load?

---

## 45. Exercise 6 — Redis Persistence and Memory Pressure

A Redis cache has RDB snapshots and AOF rewrites enabled. During peak write traffic:

~~~text
used_memory near maxmemory
used_memory_rss rising
AOF rewrite in progress
API p99 rising
expired_keys and evicted_keys rising
~~~

1. Distinguish expiry from eviction.
2. Why can `fork`/CoW cause RSS to climb?
3. What can active defrag help with, and what does it cost?
4. How do `BGSAVE`/AOF rewrites differ from LSM compaction?
5. Should you immediately lower `maxmemory` or disable persistence?
6. If Redis holds unique idempotency/session state, how does the failure model change?
7. Propose verifiable metrics and headroom targets.

---

## 46. Exercise 7 — DynamoDB GSI Backfill

A table already holds 100 million items. The team wants to add a GSI and migrate API queries onto the new index.

Write a plan covering:

1. Checking query/access patterns and the GSI partition key.
2. Estimating capacity and index storage.
3. Selecting a low-traffic window for GSI creation.
4. Monitoring creation/backfill status and throttling.
5. Rate-limiting background traffic from the application.
6. Cutting over only after the index is ready and data is reconciled.
7. Verifying eventual read semantics of the GSI.
8. Having a rollback/read-fallback plan.
9. Measuring p99/throughput before, during, and after backfill.
10. Avoiding claims about tuning "compaction threads" in managed DynamoDB.

---

## 47. Exercise 8 — Designing a 24-Hour Benchmark

A NoSQL workload consists of:

~~~text
50% point reads
25% inserts
15% updates
10% deletes
TTL retention: 7 days
Periodic analytics scan: hourly
Index rebuild: weekly
~~~

Design a benchmark/staging simulation including:

- Appropriately aged dataset and realistic key distribution.
- Warm-up and sampling.
- Sustained load across multiple flush/compaction cycles.
- Bulk TTL expiry/delete scenario.
- P99 latency and goodput.
- Compaction debt and read/write/space amplification.
- Disk/network/memory/JVM GC metrics.
- Repair/backup overlap.
- Driver retries and timeout budgets.
- Snapshot/rebuild correctness checks.
- Abort conditions if staging approaches disk full.
- Distinguishing 7-day/weekly cycles that cannot be fully reproduced within 24 hours; use separate lifecycle tests.

---

## 48. Common Misconceptions

| Misconception | More Accurate View |
|---|---|
| "Compaction is a form of JVM GC." | LSM storage compaction differs from JVM heap GC |
| "Background tasks don't affect requests." | CPU/disk/network/memory are shared |
| "Write ACK means already compacted." | ACK and compaction are separate boundaries |
| "DELETE frees disk immediately." | Tombstones/obsolete versions may remain |
| "TTL expiry means physical delete on the exact second." | Many engines purge asynchronously |
| "Many SSTables means something is broken." | Depends on workload/strategy; check metrics |
| "Lowering compaction threads always cuts long-term latency." | Debt can build up and cause write stalls |
| "Adding compaction threads always increases throughput." | Bounded by disk I/O and CPU |
| "WA is a fixed constant for a database." | Depends on workload/strategy/dataset |
| "LCS is always better than STCS." | Trade-off between read cost and write/disk cost |
| "TWCS automatically fits any table with a timestamp." | Requires compatible windows/TTL/late-write patterns |
| "`gc_grace_seconds` is a row's TTL." | Governs tombstone GC and repair safety |
| "Repair is the same as compaction." | Repair syncs replicas; compaction organizes storage |
| "Manual major compaction is always safe." | Can trigger severe I/O/disk spikes |
| "MongoDB WiredTiger works like RocksDB LSM." | Different storage architectures |
| "Deleting lots of MongoDB docs guarantees smaller files." | Internal space may be reused rather than returned |
| "Redis BGSAVE is SSTable compaction." | Snapshotting/persistence is different |
| "Redis expired and evicted keys are the same." | Expiry is TTL-based; eviction is memory-based |
| "DynamoDB has no maintenance." | Managed tasks still have observable effects |
| "You can tune DynamoDB's compaction threads." | No direct control as in self-hosted LSM engines |
| "Elasticsearch refresh is merge." | Refresh, flush, and merge serve distinct roles |
| "Force-merge every index for low p99." | Heavy I/O cost; unsuitable for write-heavy indexes |
| "Good p50 means good p99." | Maintenance spikes often show up in the tail |
| "A 1-minute benchmark measures sustained throughput." | Maintenance debt typically appears later |
| "Stopping a benchmark while latency looks fine means we're done." | Must measure debt drain and disk usage |
| "Adding pool threads fixes disk saturation." | Often increases queuing and retries |
| "Only check total cluster free disk." | A single shard/node can nearly fill up |
| "JVM GC pauses in the Java app explain every DB spike." | Always correlate with server-side metrics |
| "Changing knobs needs no correctness testing." | Tombstones/retention/restore carry data risks |
| "Managed cache/DB guarantees RPO=0 just because replicas exist." | Durability/replication contracts vary |

---

## 49. Operational and Benchmarking Checklist

- [ ] Identify exact engine and version before changing maintenance settings.
- [ ] Distinguish flush, compaction, GC, TTL, repair, index builds, and snapshots.
- [ ] Document read/write/space amplification definitions in benchmarks.
- [ ] Chart pending compaction/flush backlogs.
- [ ] Track p95/p99/goodput, errors, and retries.
- [ ] Monitor per-shard/per-node free disk and I/O saturation.
- [ ] Baseline memory, page cache, and JVM GC pauses where applicable.
- [ ] Run workloads long enough to observe steady-state maintenance.
- [ ] Measure debt drain time after peak traffic.
- [ ] Prevent self-managed maintenance jobs from running unbounded during peaks.
- [ ] Enforce rate/concurrency limits on backfills and index migrations.
- [ ] Ensure Cassandra tombstone retention and repair policies are safe.
- [ ] Monitor MongoDB TTL, index build, and checkpoint behavior.
- [ ] Keep memory/CPU headroom for Redis expiry/eviction/persistence overhead.
- [ ] Track DynamoDB GSI/TTL activity and throttling in CloudWatch.
- [ ] Monitor Elasticsearch merges, indexing queues, and shard recovery.
- [ ] Maintain runbooks for backup/restore and old-version cleanup.
- [ ] Test crashes mid-compaction/mid-flush in staging when applicable.
- [ ] Never manually delete WAL, SSTables, oplog, or snapshots in production.
- [ ] Do not trade away durability/consistency lightly just to lower p99.
- [ ] Require canaries, rollback plans, and success gates when changing strategies.
- [ ] Verify correctness after deletes, replays, and restores independently of performance.
- [ ] Alert when disk nears capacity or backlog climbs continuously.
- [ ] Measure post-migration outcomes, not merely job status `DONE`.

---

## 50. Summary

**Compaction, garbage collection, and background tasks represent the deferred cost of a storage architecture.** A NoSQL engine that writes fast for 30 seconds will not necessarily sustain the same throughput for 30 hours—especially when heavy updates, deletes, TTLs, and read models must be maintained.

Key takeaways:

1. **Compaction is not JVM GC.** Identify the exact storage, runtime, or device layer reclaiming resources.
2. **LSM trees defer part of write/delete costs to the background.** Flushes produce SSTables; compaction merges files/versions and introduces write, read, and space amplification.
3. **Compaction debt must reach steady state.** Ever-growing backlog alongside flat p50 signals insufficient long-term capacity.
4. **Cassandra/RocksDB expose specific compaction strategies** trading off read latency, write amplification, and disk usage; tombstone GC must stay aligned with repair/reseed safety.
5. **MongoDB WiredTiger relies on checkpoints, eviction, TTL, and index management**, and cannot be tuned like Cassandra LSM.
6. **Redis performs expiry, eviction, defrag, and RDB/AOF rewrites**, carrying distinct memory, CPU, fork/CoW, and persistence risks.
7. **Managed DynamoDB hides internal maintenance details**, yet TTL/GSI backfills, throttling, and partition design still shape SLOs.
8. **Elasticsearch merges Lucene segments**, distinct from refresh, flush, and application-level deletes.
9. **Benchmarks must span maintenance lifecycles**, measuring p99/goodput, disk, backlog, and debt drain time rather than only the first minute of ingest.
10. **Maintenance tuning must never break correctness.** Avoid losing committed writes, resurrecting tombstones, restoring deleted data, or serving incomplete indexes.

**Key takeaway: "Sustainable NoSQL performance is not the speed of the first write; it is the throughput a system can maintain when flushes, compaction, garbage collection, repairs, TTLs, and all background work are paid in full while keeping data correct."**
