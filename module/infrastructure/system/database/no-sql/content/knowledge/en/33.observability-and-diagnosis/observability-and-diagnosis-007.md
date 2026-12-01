# Monitoring Capacity, Growth Rate, and Disk Load

## 1. Introduction: Why "25% Free Disk" Is Not Enough to Conclude Safety

A system uses a **NoSQL database** to store orders, activity history, and read models for a Java application. The dashboard reports:

~~~text
Cluster capacity:         12 TiB
Total disk used:           9 TiB
Cluster free:              3 TiB (25%)
Current write throughput:  18,000 events/s
API read p99:             110 ms
~~~

At a glance, an operator might think plenty of capacity remains. Yet breaking down by node reveals:

~~~text
Node A: 93% full
Node B: 78% full
Node C: 54% full
Node D: 71% full

Node A:
  hot partition: tenant-7
  compaction pending: high
  disk write latency: increasing
  snapshot/repair planned tonight
~~~

A single node can run out of space long before the cluster average crosses 75%. When Node A compacts, it may need **temporary space for output files** while input files still exist. Consequently, write stalls or failures can strike even while the cluster as a whole shows 3 TiB free.

Moreover, disk load can hit IOPS/throughput limits before capacity fills: **free space and disk performance are two separate axes**.

This lesson, **"Monitoring Capacity, Growth Rate, and Disk Load"**, belongs to the **"Observability and Diagnosis"** chapter in the **Database No SQL** module. Its goal is evidence-based measurement, forecasting, and response rather than watching a single `disk_used_percent` gauge.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish logical data size, physical allocated size, filesystem used/free, and usable capacity.
2. Account for storage with compression, replication, indexes, versions, tombstones, logs, snapshots, and compaction.
3. Monitor capacity by node, shard/partition, table/collection, tenant, and storage tier.
4. Forecast **growth rate, days-to-threshold**, and disk headroom for maintenance and failover.
5. Understand IOPS, bandwidth, I/O latency, queue depth, busy time, and how to interpret p95/p99.
6. Separate foreground read/write load from compaction, GC, backups, repairs, rebalancing, and index builds.
7. Design dashboard metrics and PromQL queries with clear units, labels, windows, and alerts.
8. Recognize differences across Cassandra, MongoDB, Redis, DynamoDB, Elasticsearch, RocksDB, and Couchbase.
9. Instrument Java clients with Micrometer without confusing request latency with physical disk latency.
10. Build capacity plans, runbooks, fault-injection tests, and SLO-aligned operational thresholds.

---

## 2. Four Distinct Questions a Dashboard Must Answer

| Question | Appropriate metric | Why they are not interchangeable |
|---|---|---|
| **How much data exists?** | Live/logical bytes, item count, index bytes | Logical bytes exclude replication and compaction |
| **How much storage is occupied?** | Filesystem used/allocated, snapshots, WAL, SSTables | Can grow even while live data shrinks |
| **When do we hit the danger threshold?** | Growth rate, forecast, headroom, days-to-threshold | 80% used and flat differs from 60% growing rapidly |
| **Can the disk keep up with I/O?** | Read/write IOPS, MiB/s, latency, queues, saturation | Empty disks can still throttle |

A system at 90% disk used with low write rates, zero compaction debt, and scheduled expansion can be less urgent than one at 65% used growing 5% per hour ahead of a repair.

### 2.1. Capacity Is *Stock*; Growth Rate Is *Flow*

- **Stock:** how many bytes are occupied at time `T`.
- **Flow:** how many bytes/sec or GiB/day change over time.
- **Latency:** how long each operation takes.
- **Throughput:** how many I/O operations or bytes are processed per second.

Never treat `ops/s` as "remaining capacity", and never infer from `disk_free_bytes` that an SSD can sustain the load.

### 2.2. Path of a Write

~~~mermaid
flowchart LR
    A["Java application"] --> B["NoSQL request"]
    B --> C["WAL / journal"]
    B --> D["Memtable / cache"]
    D --> E["SSTables / pages / segments"]
    E --> F["Compaction / merge"]
    C --> G["Disk / filesystem"]
    E --> G
    F --> G
    F -. "extra read/write I/O" .-> B
    H["Indexes / replication / backup"] --> G
~~~

This is a **conceptual diagram**. Not every NoSQL engine uses WAL, memtables, and SSTables together. For instance, Redis is primarily in-memory, MongoDB WiredTiger uses B-trees and checkpoints, and DynamoDB is a managed service that does not expose host disk counters.

---

## 3. Types of Capacity: Do Not Mix Denominators

### 3.1. Logical Live Data

The size of the dataset **meaningful to the application**.

For example, a collection with 10 million documents averaging 1 KiB of logical payload:

\[
D_{\text{logical}}\approx10\,000\,000\times1\text{ KiB}
\approx9.54\text{ GiB}.
\]

This excludes BSON/JSON overhead, metadata, indexes, compression, replicas, and obsolete files.

### 3.2. Serialized Data

When converting Java objects into BSON/JSON/Protobuf or native storage formats, size differs from raw text payloads due to field names, metadata, and encoding.

### 3.3. Compressed Data

When an engine compresses data, define the ratio:

\[
r_c=\frac{D_{\text{compressed}}}{D_{\text{uncompressed}}},
\]

with \(0<r_c\) typically under 1 for compressible data. If `r_c=0.4`, 100 GiB uncompressed takes roughly 40 GiB compressed at the measured layer.

Indexes, WALs, and metadata do not all compress at the same ratio.

### 3.4. Physical Allocated / Storage Bytes

Includes active engine files such as data files, indexes, journals/WALs, tombstones, obsolete versions, segment merges, temporary files, and sometimes snapshots depending on accounting.

### 3.5. Filesystem Used and Available

A filesystem consumes bytes for:

- The database.
- Logs.
- Snapshots/backups.
- OS/system files.
- Temporary files.
- Unlinked files still held open by a process.
- Reserved blocks and filesystem metadata.

**Filesystem available to the service** can be smaller than raw free blocks due to reserved capacity or quotas.

### 3.6. Provisioned vs. Usable Capacity

A 1 TiB provisioned volume does not give the application a safe 1 TiB. Subtract:

- OS/filesystem overhead.
- Watermark/headroom policies.
- Compaction/merge temporary space.
- Backup/snapshot headroom.
- Failover/rebalance allowance.
- Burst buffers and forecast uncertainty.

---

## 4. How Logical Size Differs From Physical Size

| Component | Impact on bytes | Example |
|---|---|---|
| Payload | Active business data | Documents, rows, values |
| Serialization/metadata | Adds overhead | Field names, headers, checksums |
| Compression | Usually shrinks bytes at some layers | Snappy/LZ4/Zstd per engine |
| Secondary indexes | Adds bytes and write I/O | MongoDB indexes, GSIs, search indexes |
| Replication | Multiple copies across nodes/regions | RF=3, multi-region |
| MVCC/history | Retains old versions temporarily | Snapshot readers, history stores |
| Tombstones/TTL | Deleted data retains metadata | Cassandra tombstones |
| WAL/journal | Recovery logs | Commit logs, journals |
| Compaction/merge | Inputs and outputs coexist temporarily | LSM SSTables, Lucene segments |
| Backup/snapshot | May add space depending on hardlinks/dedup | Local snapshots |
| Rebalance | Temporary copies/data streaming | Shard migration/bootstrap |
| Free fragments | Internal reusable space | Storage files not yet returned to OS |

### 4.1. Initial Sizing Model

An illustrative model:

\[
D_{\text{physical,cluster}}
\approx
(D_{\text{logical}}\times r_c+ D_{\text{index,per-copy}}
+D_{\text{overhead,per-copy}})\times RF
+D_{\text{logs}}+D_{\text{snapshots}}+D_{\text{temporary}}.
\]

**Never treat this formula as a universal law for every NoSQL engine**: some indexes/metadata do not multiply by RF identically to payloads, some stores use erasure coding, tiered storage, or cross-region replicas, and vendor metrics that already include replication can cause double-counting.

### 4.2. Example

~~~text
Logical dataset:                 500 GiB
Compression ratio (estimate):   0.45
Index + metadata per copy:       60 GiB
Replication factor:                  3
Local logs/snapshots/temp:      170 GiB (entire cluster)
~~~

Estimate:

\[
D\approx(500\times0.45+60)\times3+170
=1025\text{ GiB}.
\]

This is only an **initial estimate**. Once running, reconcile against real physical storage metrics, disk overhead, and peak maintenance footprint.

### 4.3. Replication Increases Both Storage and Fault-Tolerance Coupling

Never lower replication merely to relieve disk pressure without evaluating consistency, availability, and durability. Adding replicas also triggers temporary bootstrap/streaming load.

---

## 5. Space Amplification and Write Amplification

### 5.1. Space Amplification

One definition within a clear scope:

\[
SA=\frac{\text{Physical bytes currently occupied}}{\text{Logical live bytes}}.
\]

If logical live data = 100 GiB while data/obsolete versions occupy 180 GiB, \(SA\approx1.8\) within that scope.

The numerator may or may not include indexes, replication, and snapshots depending on reporting. **Always state the scope so comparisons stay valid.**

### 5.2. Write Amplification

\[
WA=\frac{\text{Physical storage bytes written}}{\text{Logical bytes written}}.
\]

One logical write may hit the WAL, then an SSTable, then multiple compaction rewrites, plus index and replica writes depending on scope.

### 5.3. Logical Bytes Stay Flat While Disk Used Climbs

Common causes:

- Continuous updates generating old versions.
- Compaction falling behind.
- TTL expired while physical cleanup lags.
- Snapshots pinning old files.
- Long-running transactions/snapshots blocking version reclamation.
- New index builds/backfills.
- Expanded log retention.
- Deleted files still held open by processes.
- Unrotated local backups.

### 5.4. A Delete Does Not Always Free Disk Immediately

MongoDB reuses free space internally; Cassandra retains tombstones until eligible for GC/compaction; Elasticsearch keeps deleted-doc markers in segments until merges; DynamoDB TTL cleanup runs asynchronously.

Never fire a "DELETE failed" alert just because disk bytes do not drop immediately. Measure actual cleanup semantics.

---

## 6. Growth Rate: From Daily Data to Forecasts

Let \(D(t)\) be occupied bytes in a given scope.

Observed growth rate:

\[
g=\frac{D(t_2)-D(t_1)}{t_2-t_1}.
\]

If \(D\) is in GiB and time in days, \(g\) is in **GiB/day**.

### 6.1. Example

~~~text
2026-11-01 00:00:  1.20 TiB
2026-11-08 00:00:  1.34 TiB
~~~

Growth:

\[
\Delta D=0.14\text{ TiB}\approx143.36\text{ GiB}
\]

over 7 days, averaging roughly 20.48 GiB/day.

### 6.2. Do Not Sample Two Arbitrary Points

A compaction run can drop physical usage sharply, while a snapshot temporarily spikes it. Picking two points in different phases distorts the growth rate.

Inspect multiple windows:

- 1 hour: catch bursts.
- 24 hours: daily operations.
- 7 days: weekly trend.
- 30 days: seasonality and baseline growth.
- Peak/campaign windows and retention expirations.
- Physical-vs.-logical divergence.

### 6.3. Net Growth vs. Gross Writes

**Gross logical writes** measure total new/updated bytes written. **Net storage growth** measures physical byte increase after deletes, TTLs, and compaction.

A system writing 500 GiB/day while deleting/reclaiming nearly as much may show tiny net growth—yet disk I/O remains intense.

### 6.4. Forecasts Must State Assumptions

Linear projection assumes steady \(g\). If write rates grow 10% per week, extrapolating linearly from last month under-provisions capacity. Use multiple scenarios and state every assumption.

---

## 7. Computing Days-to-Threshold

Let:

- \(C\): usable capacity in scope.
- \(u\): operational max utilization threshold, e.g., 0.75.
- \(D_0\): currently occupied capacity.
- \(g>0\): net growth in GiB/day.

Threshold capacity:

\[
D_{\text{threshold}}=uC.
\]

Time to threshold under a linear model:

\[
T=\frac{uC-D_0}{g}.
\]

### 7.1. Example

~~~text
Usable node capacity:      2.0 TiB = 2048 GiB
Operational threshold:     75%
Currently occupied:        1250 GiB
Net growth:                25 GiB/day
~~~

Threshold:

\[
0.75\times2048=1536\text{ GiB}.
\]

Remaining:

\[
1536-1250=286\text{ GiB}.
\]

Days:

\[
T=286/25=11.44\text{ days}.
\]

**Only ~11.4 days remain before hitting the safety threshold**, even though the filesystem is not full yet.

### 7.2. When \(g\le0\)

Never divide by zero or report "infinite safe days". State that *within this measurement window, no linear upward trend appeared*, while still checking peaks, snapshots, repairs, TTLs, and seasonal growth.

### 7.3. When the Threshold Is Already Breached

`T <= 0` means the threshold is already met or breached—act immediately per severity policy instead of printing confusing negative day counts.

### 7.4. Thresholds Are Not Always 75%

Elasticsearch uses disk watermarks; Cassandra and other storage engines require different headroom; managed services enforce distinct quota rules. Pick thresholds based on **your deployment's compaction and recovery requirements**, never by copying example numbers into production configs.

---

## 8. Forecast Multiple Scenarios, Not a Single Straight Line

A capacity plan should cover at least:

| Scenario | Growth assumption | When to use |
|---|---|---|
| Normal | 30-day average | Baseline capacity planning |
| Seasonal peak | 2–3× during campaigns | Protecting events/high-traffic seasons |
| Ingest burst | Batch imports / CDC replays | Bounding temporary disk spikes |
| Maintenance overlap | Compaction + backup + repair | Sizing peak temporary bytes |
| Node loss | Rebalancing/replication onto survivors | Degraded-state capacity |
| Retention change | Extended TTL or legal hold | Growing live-set |
| Lower compression | Less compressible payloads | Faster physical growth |
| Index migration | Dual indexes/collections | Space needed during rollout |

### 8.1. Linear vs. Exponential Growth

If customers grow at \(r\) per month, net data growth depends on total active users and retention; do not apply exponential formulas blindly to every dataset. TTL-bounded data approaches a plateau under a steady arrival rate.

### 8.2. TTL-Bounded Steady State

With steady arrival rate \(a\) bytes/day, retention \(R\) days, and timely reclamation, logical live-set approximates:

\[
D_{\text{live}}\approx aR.
\]

Actual physical disk usage can still be higher due to tombstones, GC lag, indexes, compression, and snapshots.

### 8.3. Retention Change Example

Data ingest 40 GiB/day:

- 30-day retention → ~1,200 GiB logical live set.
- 60-day retention → ~2,400 GiB.

Ignoring compression and replication, doubling retention nearly doubles steady-state live-set size. Run a capacity review before changing retention policies.

---

## 9. Never Look Only at Cluster Averages

One node at 95% used can trigger an outage even when the cluster mean is 65%.

### 9.1. By Node

Track:

~~~text
node_id
zone / availability domain
total, available, used
growth GiB/day
disk read/write throughput
IOPS and latency
compaction/repair backlog
~~~

### 9.2. By Shard / Partition / Table / Collection

Add:

- Top N largest partitions/collections.
- Top N fastest-growing shards.
- Hot partitions by IOPS/QPS.
- Uneven disk usage across replicas.
- Compaction debt by table/range where metrics exist.
- Index sizes and index usage.
- Tenant data footprints where permitted.

### 9.3. By Failure Domain

If replicas share an AZ or volume group, one failure can knock out multiple nodes simultaneously. Recovery capacity must account for **lost nodes/zones**, not just healthy steady state.

### 9.4. A New Node Does Not Help Instantly

Adding a node requires bootstrapping, shard relocation, data streaming, routing changes, and often compaction. When volumes are nearly full, **rebalancing itself consumes disk and network**.

### 9.5. High-Cardinality Caution

Attaching unbounded `tenant_id`, `document_id`, or `partition_key` values as Prometheus labels can overload the monitoring system. Use bounded tenant cohorts, top-K reports, log sampling, or offline analytics for extreme key counts.

---

## 10. Disk IOPS, Throughput, and Latency: Three Distinct Measures

### 10.1. IOPS

IOPS = read/write operations per second, usually separated:

\[
IOPS_{\text{read}},\quad IOPS_{\text{write}}.
\]

It does not reflect total bytes when request sizes vary.

### 10.2. Throughput

Bandwidth:

\[
B_{\text{read/write}}
=\frac{\text{Bytes transferred}}{\text{Second}}
\]

measured in MiB/s or MB/s; never confuse MiB (\(2^{20}\) bytes) with MB (\(10^6\) bytes).

### 10.3. Average I/O Size

\[
S_{\text{avg}}\approx
\frac{B_{\text{bytes/s}}}{IOPS}
\]

for `IOPS > 0`. If a device writes 100 MiB/s at 25,600 IOPS:

\[
S_{\text{avg}}\approx4\text{ KiB/operation}.
\]

### 10.4. Latency

Disk latency can be measured at the device, OS block layer, and database operation layer. **API p99 is not disk p99**: it also includes queuing, serialization, networking, locks, replication, and retries.

### 10.5. Queue Depth

Number of I/O requests waiting or in flight. Rising queue depth alongside latency indicates saturation; however, NVMe devices support deep multi-queue parallelism, so never apply one fixed queue threshold across all hardware.

---

## 11. Reading Busy Time and `%util` Properly

On Linux, tools like `iostat -x` report common fields:

~~~text
r/s    w/s
rkB/s  wkB/s
r_await w_await
aqu-sz
%util
~~~

Exact field names and calculations vary by `sysstat` and kernel version.

### 11.1. What Does High `%util` Mean?

It generally reflects the fraction of time I/O was active as reported by the kernel. On a serial device, near 100% signals heavy saturation. On SSD/NVMe devices supporting high concurrency, however, `%util` is not a reliable measure of "100% of maximum throughput used".

### 11.2. `await` Also Needs Context

`r_await` and `w_await` typically include time spent across queue and service stages per tool definition. Increases can stem from queuing, slow device service, or host throttling.

### 11.3. Cloud Volumes Have Distinct Quotas

A cloud volume can be constrained by:

- Provisioned IOPS.
- Provisioned throughput.
- Burst credits.
- Instance-level storage bandwidth.
- Queue-depth / burst windows.
- Multi-tenant device contention.

Never extrapolate virtual cloud volume limits from bare-metal SSD datasheets.

### 11.4. Completed Throughput Differs From Offered Load

Once IOPS are capped, measured throughput may **flatten** even as the application sends more requests; rising queues, p99, and timeouts reveal demand exceeding capacity.

---

## 12. Little's Law for Understanding In-Flight I/O

In steady state:

\[
L=\lambda W,
\]

where:

- \(L\): average work inside the system.
- \(\lambda\): completed throughput per second.
- \(W\): average residence time per operation.

For example, a storage path stably serving 10,000 I/O/s at 2 ms average latency:

\[
L=10\,000\times0.002=20.
\]

If latency climbs to 20 ms while throughput remains 10,000/s:

\[
L=10\,000\times0.02=200.
\]

### 12.1. Critical Assumptions

This formula describes **steady state** over a consistent boundary. If arrival rate keeps rising and queues grow unstably, do not use Little's Law to assume the system will self-recover.

### 12.2. Practical Purpose

Compare queue/in-flight counts against latency and throughput to locate the point where raising concurrency **stops increasing goodput** and only inflates waiting.

### 12.3. Client Concurrency Is Not Device Queue Depth

One NoSQL request can trigger multiple disk I/Os, hit cache, or fan out to replicas; never assume a 1:1 mapping from HTTP requests to device I/Os.

---

## 13. Disk Saturation Can Arrive Before Disk Full

A volume at just 40% used can suffer write stalls if the app generates intense random writes or an index build scans the dataset.

### 13.1. Saturation Signals

- Throughput/IOPS hitting known quotas.
- Latency climbing sharply under added load.
- Growing queue depth.
- Growing database compaction/flush backlogs.
- Both read p99 and write p99 degrading.
- I/O throttling or depleted burst credits.
- Request timeouts and retries.

### 13.2. Space-Pressure Signals

- Shrinking available filesystem space.
- Per-node disk watermarks breached.
- Compaction lacking temporary space.
- Failing index builds or backups.
- Database switching to read-only or rejecting writes per engine rules.
- Oplog/WAL cleanup stalling.

### 13.3. The Two Issues Can Compound

A nearly full disk prevents compaction/rewrites, growing backlog; backlog triggers extra I/O, slowing requests; retries amplify load. Thus an incident can start as capacity pressure and escalate into a performance outage.

### 13.4. Never Raise Client Retries to Cure a Disk Bottleneck

When the backend is throttled, unbounded retries multiply attempts, lengthen queues, and prolong outages. Use bounded retries, backoff/jitter, and load shedding.

---

## 14. Foreground vs. Background I/O

Foreground:

- Point reads/writes.
- Conditional updates / CAS.
- Queries and scans.
- Transaction commits.
- Index lookups.

Background:

- LSM compaction/flushes.
- TTL expirations and tombstone cleanup.
- Checkpoints, snapshots, and backups.
- Replication catch-up and repairs.
- Shard relocation/rebalancing.
- Index builds/backfills.
- Log/AOF rewrites.
- CDC replays/exports.
- Search segment merges.

### 14.1. When Sharing One Disk

~~~text
Foreground writes ----+
                      +--> disk / device quota
Compaction ----------+
Backup snapshot -----+
Repair --------------+
~~~

A workload producing just 50 MiB/s of foreground writes can overwhelm a 100 MiB/s disk quota if compaction writes 50 MiB/s and backups read/write another 30 MiB/s.

### 14.2. Never Disable Maintenance Indiscriminately

Throttling compaction may improve p99 briefly while pending bytes and disk usage swell. A system that falls too far behind on maintenance eventually stalls or runs out of disk.

### 14.3. Monitor Recovery Too

After a write peak, measure:

- Time for compaction backlogs to drain.
- Time for TTL cleanup to catch up.
- Time for disk usage to return to its stable band.
- Time for replica lag to recover.
- Time for p99 to return to baseline.

---

## 15. LSM Compaction: Why Disk Usage Suddenly Spikes

An LSM engine may retain input SSTables until compaction outputs are safely written and metadata updates commit.

~~~text
Before compaction:
  SSTable A: 100 GiB
  SSTable B:  80 GiB

During compaction:
  A + B still present
  New output C: up to ~160 GiB
  Temporary footprint can be large

After successful switch/cleanup:
  A and B become obsolete
  C remains
~~~

Byte figures are illustrative, not exact predictions for every strategy.

### 15.1. Headroom Is an Operational Requirement

With only 50 GiB available, a compaction needing 160 GiB of output space can fail or refuse to run.

### 15.2. Compaction Debt

A system writing faster than sustained compaction throughput exhibits:

~~~text
pending_compaction_bytes ↑
disk_used_bytes ↑
read_amplification ↑
write_stalls ↑
~~~

Exact pending-byte metrics depend on the engine and are not exposed uniformly everywhere.

### 15.3. Temporary Space and Instantaneous Growth

Do not forecast only average GiB/day. A maintenance batch creates a huge **peak instantaneous space requirement**. Capacity plans need dedicated **temporary headroom**.

---

## 16. Cassandra: What Should You Measure?

Apache Cassandra uses memtables, commit logs, SSTables, and compaction. Useful metric groups include:

- Per-node filesystem used/available.
- Keyspace/table live disk space used.
- SSTable counts and sizes.
- Table total disk space used and snapshots.
- Compaction pending tasks, bytes, and duration.
- Pending/blocked flush operations.
- Tombstone scans and read latency.
- Commit log usage.
- Repair/streaming progress.
- Read/write latency and timeouts.
- Node/partition ownership and data distribution.
- JVM heap/GC pauses, CPU, and network.

### 16.1. Distinguish Live vs. Total Disk Space Used

Cassandra metrics and `nodetool tablestats` report live SSTable bytes and total bytes (including additional files depending on version/metric). Never sum these blindly or equate them directly with filesystem used.

### 16.2. Suggested Tools

~~~text
nodetool tablestats
nodetool compactionstats
nodetool tpstats
nodetool netstats
nodetool status
~~~

These commands are diagnostic starting points. Field names, JMX metrics, and access permissions vary by Cassandra version; avoid mutating commands on production without an approved runbook.

### 16.3. STCS / LCS / TWCS

Compaction strategies govern write/read/space amplification and when SSTables are reclaimed. Time-bucketed TTL workloads often fit TWCS when timestamps, retention, and late writes align; mixed workloads may not.

### 16.4. Many Tombstones, Disk Not Shrinking

Deletes and TTLs create tombstones that await GC eligibility and compaction. Never slash `gc_grace_seconds` hastily to free disk: an unrepaired offline replica can resurrect zombie data upon return.

### 16.5. Disk Skew in Clusters

`RF=3` does not guarantee every node holds identical bytes. Token ranges, partition sizes, vnode distribution, hot tenants, snapshots, and repairs all cause skew. Monitor the **worst node**, not just cluster totals.

### 16.6. When Nearly Full

Before adding nodes or tweaking compaction, verify disk headroom for bootstrapping/rebalancing, repair status, authorized snapshot cleanup, and compaction pressure. Never manually delete SSTables or commit logs to "free space fast".

---

## 17. MongoDB: `dataSize`, `storageSize`, and `indexSize`

MongoDB with WiredTiger typically requires watching:

- `dataSize`: logical data size per reported statistics.
- `storageSize`: storage allocated to the collection per metric definition.
- `totalIndexSize`: total index footprint.
- Detailed storage/free-space stats where supported by version.
- OS filesystem used/available.
- WiredTiger cache dirty/eviction metrics.
- Checkpoint activity.
- TTL deletions.
- Oplog usage and window.
- Replication lag.
- Sharding chunk migrations and balancer activity.
- Query/command latency plus OS/cloud disk metrics.

### 17.1. Sample Diagnostic Commands

~~~javascript
db.stats()
db.orders.stats()
db.serverStatus().wiredTiger
db.serverStatus().metrics
~~~

Across releases and deployments, statistics APIs and field names may change or have replacement commands. Consult documentation for your exact MongoDB version and permissions.

### 17.2. Low `dataSize` Yet High `storageSize`

Possible explanations:

- Preallocated structures and page reuse.
- Deleted data whose physical storage has not been returned to the OS.
- Fragmentation.
- Compression/page overhead.
- Mixing index/metadata scopes across numbers.

Never assume duplicated data without verifying.

### 17.3. WiredTiger Space Reuse

MongoDB reuses free space internally within data files; OS file sizes do not necessarily shrink right after `DELETE`. `compact` (where supported) is a separate operation with I/O and availability trade-offs—never treat it as the default response to high p99.

### 17.4. TTL Indexes

A background TTL monitor deletes expired documents asynchronously. A large batch sharing the same `expiresAt` can generate heavy delete, index, and oplog activity, spiking disk I/O.

### 17.5. Sharding

Add **per-shard** dashboards, not just `mongos` or cluster aggregates: a single shard may hold a massive tenant or hot range. Rebalancing also drives temporary disk and network spikes while moving chunks/ranges.

---

## 18. DynamoDB: No `df -h` for Customers

Amazon DynamoDB is a managed NoSQL service: you do not inspect host disk used/available or SSTable compaction as in a self-managed Cassandra cluster.

Useful metrics and tools:

- Table/item counts and table size statistics reported by the service.
- GSI sizes and GSI write/read capacity.
- Consumed read/write capacity units.
- Provisioned vs. on-demand capacity behavior.
- Throttling and unsuccessful requests.
- Client-side latency and retries.
- Hot partition/key insights where exposed.
- TTL deleted item metrics where available.
- Backups, exports, PITR, quotas, and cost.

### 18.1. Table Size Statistics Are Not Real-Time Per-Second Gauges

Some table size and item-count statistics refresh periodically, so never rely on them alone to catch minute-by-minute bursts. Pair write rates, item size sampling, and quota/cost metrics.

### 18.2. GSIs Carry Their Own Footprint

Every GSI stores a projection of indexed attributes; adding a GSI triggers backfill and increases storage and write cost. A poorly designed index key can also create a hot partition even when the base table is evenly distributed.

### 18.3. Capacity Throttling Does Not Mean Disk Full

A throttled DynamoDB request reflects key distribution or service/index capacity limits, not "AWS disks are full". Never claim internal storage causes without supporting telemetry.

### 18.4. TTL Deletion Is Not Accurate to the Second

Expired items can remain briefly before physical cleanup. Business logic must filter on `expiresAt` as required rather than relying solely on physical TTL deletion.

### 18.5. Plan Capacity in Service Units

For DynamoDB, plan around **data/index storage, RCU/WCU or request quotas, hot-key limits, backup costs, TTL lag, and growth**, rather than trying to mimic self-hosted LSM disk headroom.

---

## 19. Redis: Memory Capacity Is Primary; Disk Is Persistence

For Redis caches or in-memory stores, separate:

- `used_memory`: allocator-used logical memory per engine.
- RSS and memory fragmentation.
- `maxmemory` and eviction policy.
- Key count and expiry rate.
- RDB snapshot size.
- AOF size and rewrite growth.
- Persistence disk free space.
- Copy-on-write memory during fork/rewrite.
- Replication buffers.
- Latency and `SLOWLOG`.

### 19.1. Memory Fills Before Disk

A Redis cache can begin evicting keys or rejecting writes under policy while the disk filesystem still has plenty of space. Never alert "Redis full" solely on `node_filesystem_avail_bytes`.

### 19.2. AOF Growth

The AOF logs write operations and grows until rewrite/compaction per configuration. AOF write volume can be high even when live key count stays flat.

### 19.3. RDB Snapshots

`BGSAVE` and AOF rewrites generate temporary disk I/O, CPU, fork, and copy-on-write memory pressure. Persistence storage headroom is separate from value memory headroom.

### 19.4. Reference Commands

~~~text
INFO memory
INFO persistence
INFO stats
INFO replication
LATENCY LATEST
SLOWLOG GET
~~~

Fields vary by Redis version and service tier. `SLOWLOG` excludes network and client queue latency.

### 19.5. Cache Loss Is Not Always Business Origin Loss

If Redis holds derived cache only, memory/disk sizing must still consider cold-miss amplification onto the NoSQL origin. If Redis holds unique session, idempotency, or queue state, treat durability and backups far more seriously than a disposable cache.

---

## 20. RocksDB: Pending Compaction, Stalls, and Levels

RocksDB is an embedded LSM engine. Common metrics/properties (depending on version):

~~~text
rocksdb.estimate-pending-compaction-bytes
rocksdb.num-running-compactions
rocksdb.num-immutable-mem-table
rocksdb.cur-size-all-mem-tables
rocksdb.levelstats
rocksdb.stats
rocksdb.num-files-at-level<N>
~~~

### 20.1. Pending Compaction Bytes

Estimates engine compaction backlog. If it climbs steadily under flat workload, sustained compaction throughput is not keeping up.

### 20.2. Write Stalls

When L0 files or immutable memtables pile up, the engine slows down or stalls writes for safety. Client p99 spikes may reflect **compaction debt**, not networking.

### 20.3. Level Distribution

Inspect files and bytes per level, block cache hit ratio, and compaction read/write bytes to assess read vs. write amplification.

### 20.4. Snapshots and Iterators

Long-lived snapshots or iterators can pin old versions/files and delay space reclamation. Audit embedded engine lifecycles before concluding "compaction isn't deleting data".

### 20.5. Embedded Does Not Mean Free

When a Java service embeds RocksDB (for example as a state store), local disk I/O competes with application threads and OS page cache. Plan storage capacity and headroom **per instance**, not just on external databases.

---

## 21. Elasticsearch/OpenSearch: Segments and Disk Watermarks

Lucene-based search engines store data in segments; updates and deletes do not free disk bytes immediately. Segment merges reclaim and reorganize space later.

Track:

- Primary store size vs. total store size including replicas.
- Segment counts and sizes.
- Deleted document counts.
- Merge duration, bytes, and active merges.
- Indexing, refresh, flush, and translog activity.
- Per-node filesystem space.
- Shard relocation and recovery.
- JVM heap/GC and OS page cache.
- Disk watermarks and allocation decisions.

### 21.1. Primary vs. Replicated Size

In `_cat/indices`, primary store size differs from total store size across all replicas. Never multiply by RF again if the metric already includes replica bytes.

### 21.2. One Full Node Skews Shard Allocation

Disk watermarks govern shard allocation and write blocks depending on version and configuration. Ample cluster-wide free space does not stop one node from hitting high or flood-stage watermarks.

### 21.3. Segment Merges Need Temporary Space

Force merges create heavy extra I/O and temporary bytes. Never force-merge active write-heavy indexes just to make disk usage dip briefly.

### 21.4. Overview Observation APIs

~~~text
GET /_cat/allocation?v
GET /_cat/indices?v
GET /_cat/segments?v
GET /_nodes/stats/fs,indices
GET /_stats/store,merge
~~~

Endpoints and field paths vary by Elasticsearch/OpenSearch version. Avoid polling cluster-wide heavy diagnostic commands too frequently just to populate dashboards.

### 21.5. Retention by Index / Rollover

Time-based indexes or data streams allow dropping whole indexes instead of millions of individual document deletes when access patterns and retention permit. Plan shard counts, rollover policies, snapshots, and legal holds carefully.

---

## 22. Couchbase: Disk Fragmentation, Indexes, and Replication

A Couchbase deployment spans:

- Data bucket/item storage size.
- Data disk usage and fragmentation.
- Separate index disk/storage.
- Expiry, deletion, and compaction.
- DCP/replication backlogs.
- Replica copies.
- XDCR cross-region traffic.
- Backups, rebalancing, and failover.

### 22.1. Data Service vs. Index Service

A bucket summary alone may miss index disk growth on separate index nodes/services. Set alerts per service and resource.

### 22.2. Auto-Compaction

Version-appropriate settings/thresholds reclaim and reorganize storage; compaction competes for I/O with foreground KV operations.

### 22.3. Rebalancing Consumes Temporary Disk

Adding nodes or failing over triggers data movement and replication. Storage does not rebalance instantaneously.

### 22.4. Expiry and Purge Semantics

Expired/deleted items retain tombstone/purge metadata long enough for replication and streams. Never shrink purge retention arbitrarily when offline replicas or consumers exist.

---

## 23. Log Retention, Snapshots, and Backups: Often-Ignored Growth Sources

A node's disk may hold:

~~~text
/data/
  db-data/
  indexes/
  wal/
  snapshots/
  temporary-compaction/
  cdc/
  diagnostics/
  backups/
~~~

Not every engine uses this exact layout; it is an illustrative checklist when investigating why `df` climbs.

### 23.1. WAL / Oplog / Commit Logs

Retention may depend on backups, replication lag, consumer checkpoints, or recovery settings. A stalled replica or CDC consumer can force the origin log to retain extra history, swelling disk usage.

### 23.2. Snapshots and Hard Links

Snapshots using hard links or copy-on-write can show apparent directory sizes that far exceed additional filesystem bytes consumed. Summing per-file sizes naively double-counts shared blocks.

### 23.3. Incremental Backups

Incremental backups save space yet require managing retention chains and restore points. Never delete arbitrary middle links of a backup chain just to reclaim disk.

### 23.4. Backups Sharing a Failure Domain

Backups stored on the same volume or cluster consume disk yet fail to protect against total volume loss. Align DR targets, storage locations, and restore drills.

### 23.5. High-Cardinality Diagnostic Logs

An app logging full JSON payloads per request can write more disk bytes than the dataset itself if retained locally too long. Separate log/trace budgets and avoid logging unnecessary sensitive data.

---

## 24. Distinguishing "Truly Full Disk" From Apparently Contradictory Numbers

### 24.1. High `df` Yet Low `du`

Possible causes:

- Unlinked files still held open by a running process.
- Filesystem reserved space.
- Mount overlays or snapshot semantics.
- Different quotas.
- Hidden directories or unreadable permissions.
- Checking the wrong path on another filesystem.

### 24.2. Database Reports Little Data Yet OS Disk Is Large

Inspect snapshots, WALs, indexes, backups, temporary files, logs, and other co-located services. Never delete files by extension alone.

### 24.3. OS Disk Has Free Space Yet Database Reports Near-Full

Check per-table quotas, disk watermarks, partition-level quotas, managed storage limits, `maxmemory`, or service config caps.

### 24.4. Sudden Negative Growth

Possible causes:

- Compaction cleanup.
- Snapshot rotation.
- Retention deletes or index drops.
- Node replacement changing metric labels.
- Mountpoint changes.
- Missing monitoring series.

Check operational events before assuming business data shrank.

### 24.5. Counter Resets

I/O byte counters reset on node restarts. Use `rate()` and proper counter semantics rather than naive `delta()` across restarts.

---

## 25. Collecting Data Across Three Layers

### Layer 1 — Java Application

- Logical read/write/delete operations/s.
- Serialized/payload bytes.
- End-to-end request latency.
- Attempts, retries, and timeouts.
- API error rate.
- Tenant/workload class.
- Batch, export, and CDC job volume.

### Layer 2 — Database Server / Service

- Logical and physical database size.
- Index, table, and shard sizes.
- SSTables/segments and compaction backlog.
- TTL, delete, and eviction metrics.
- Internal queues and connection wait.
- Replication, repair, backup, and index build status.
- Query/command p99.
- Service throttling and quotas.

### Layer 3 — Host / Device / Cloud Volume

- Filesystem used, available, and total.
- Volume IOPS and bytes/s.
- I/O wait, latency, and queue depth.
- Device busy time and quotas/burst credits.
- CPU, memory, and OS page cache.
- Network I/O.
- Hardware errors and filesystem alerts.

### 25.1. Avoid Mixing Boundaries

A host `disk_write_bytes_total` counter may include OS logs and other services. A `database_storage_bytes` gauge may already include replicas. Never divide two metrics from different scopes to compute WA without stating assumptions.

### 25.2. Correlate on the Same Timeline

Clock skew, scrape intervals, exporter restarts, and dashboard downsampling can shift timelines. Align timestamps before blaming compaction for a latency spike.

---

## 26. Prometheus / Node Exporter: Illustrative Queries

The examples below assume Linux hosts running `node_exporter`. Metric and label names reflect common defaults; verify against your deployed exporter and runtime.

### 26.1. Filesystem Used Percentage

~~~promql
100 *
(
  1 -
  node_filesystem_avail_bytes{
    fstype!~"tmpfs|overlay"
  }
  /
  node_filesystem_size_bytes{
    fstype!~"tmpfs|overlay"
  }
)
~~~

`avail_bytes` is space available to user-space on the filesystem; dividing by `size` yields the **non-available fraction**. It does not necessarily equal physical blocks allocated due to reserved blocks/quotas. Filter mountpoints and devices carefully so root or container overlays are not double-counted.

### 26.2. Available GiB by Node and Mount

~~~promql
node_filesystem_avail_bytes{
  mountpoint="/var/lib/nosql"
} / 1024^3
~~~

### 26.3. Disk Read / Write MiB/s

~~~promql
sum by (instance, device) (
  rate(node_disk_read_bytes_total[5m])
) / 1024^2
~~~

~~~promql
sum by (instance, device) (
  rate(node_disk_written_bytes_total[5m])
) / 1024^2
~~~

### 26.4. Read / Write IOPS

~~~promql
sum by (instance, device) (
  rate(node_disk_reads_completed_total[5m])
)
~~~

~~~promql
sum by (instance, device) (
  rate(node_disk_writes_completed_total[5m])
)
~~~

### 26.5. Average Disk I/O Latency

An example average read duration from block-layer counters:

~~~promql
rate(node_disk_read_time_seconds_total[5m])
/
clamp_min(
  rate(node_disk_reads_completed_total[5m]),
  1e-9
)
~~~

Units are **seconds/read** (multiply by 1,000 for ms/read). This computes the **mean**, not p99; host block counters do not automatically provide per-read p99 histograms. When IOPS are near zero, samples fluctuate wildly.

### 26.6. I/O Busy Fraction

~~~promql
rate(node_disk_io_time_seconds_total[5m])
~~~

This approximates the fraction of time I/O was active per kernel counters—**not a reliable percentage of maximum NVMe/cloud volume bandwidth**. Combine with throttling, latency, and queue depth.

### 26.7. Watch Out for Device Labels

One logical I/O traverses filesystem → LVM/RAID → virtual device → physical disks. Summing across all device labels double-counts the same I/O across layers. Pick **one clear block-device layer** on dashboards.

---

## 27. PromQL Growth Forecasting: Use to Warn, Not as Prophecy

Suppose we have a gauge:

~~~text
nosql_node_physical_bytes{node="db-01"}
~~~

### 27.1. Growth GiB/Day via Slope

~~~promql
deriv(
  nosql_node_physical_bytes{node="db-01"}[7d]
) * 86400 / 1024^3
~~~

`deriv()` estimates linear slope over a gauge. Sawtooth patterns from compaction or snapshots make slopes sensitive to window length; inspect multiple horizons.

### 27.2. Simple Linear Prediction

You can compare `predict_linear(metric[7d], 7*24*3600)` against a byte threshold, **but** it is purely linear extrapolation. When retention, index migrations, or node rebalancing occur, predictions can miss badly.

### 27.3. Never Sum Gauges Blindly Before Per-Instance Forecasting

If `nosql_node_physical_bytes` carries replica/volume labels, account for per-node duplication. Forecast **per-node worst case**, not just cluster sums.

### 27.4. Forecast Confidence

Pair forecasts with:

- 7d and 30d projections.
- 1d, 7d, and 30d growth rates.
- Peak daily increases.
- Scheduled one-off jobs.
- Confidence/error bounds where appropriate.
- Human review before major storage changes.

---

## 28. Three-Tier Alert Thresholds

A dashboard can define:

| Tier | Condition | Recommended response |
|---|---|---|
| **Watch** | Rapid growth, 30 days to policy threshold | Capacity review, validate forecast |
| **Warning** | A node approaching threshold within 14 days | Schedule safe expansion or cleanup |
| **Critical** | Free headroom below temp compaction need or ETA a few days | Shed load and execute runbook |
| **Immediate** | Write failures, read-only mode, severe disk full/throttling | Incident response to protect data |

Day counts and percentages are **examples**. Tune alerts to procurement/provisioning lead times, seasonality, and business risk.

### 28.1. Time to Act Matters More Than Percentage

If cluster expansion takes 5 days, alerting 2 days out is too late. Conversely, an 80%-full disk whose data expires tomorrow needs inspection rather than knee-jerk volume expansion.

### 28.2. Use `for` Clauses to Prevent Flapping

Prometheus rules can require conditions to persist for several minutes to filter noise, though sudden disk-full alerts must not wait too long.

### 28.3. Alert on Worst Node / Shard

A cluster-average warning is insufficient. Use `max by (cluster)(used_percent)` or alert directly per node and mount.

### 28.4. Pair p99 Alerts With Compaction Debt

78% disk used with flat p99 and zero pending compaction differs completely from 78% used with runaway pending compaction, write stalls, and disk I/O throttling.

---

## 29. Monitoring Capacity During Scaling and Failover

### 29.1. Scale-Out Is Not Free

Adding a node involves:

1. Provisioning the instance/volume.
2. Bootstrapping and rebalancing.
3. Streaming data from source nodes.
4. Consuming temporary disk on destination nodes.
5. Potential spikes in indexing and compaction.
6. Shifting traffic and routing.
7. Verifying replica/quorum completeness per design.

### 29.2. Failovers Amplify Skew

Losing a node or AZ shifts read/write traffic and data movement onto survivors. Evaluate `N+1` and `N+AZ` capacity explicitly.

### 29.3. Do Not Check Only Cluster Free Space After Adding a Node

The brand-new node may be empty while older nodes stay dangerously full for hours during streaming. Watch per-node headroom **throughout** rebalancing.

### 29.4. Vertical Scaling

Expanding volume size can be faster than adding nodes in some services, yet it does not always scale IOPS or throughput proportionally. Cloud disks may decouple capacity from provisioned performance.

### 29.5. Tiered Storage

Some engines offload cold data to object storage/remote tiers. Measure local hot storage, remote bytes, object counts, network egress, cache misses, and restore latency separately; never collapse them into one free-space gauge.

---

## 30. Java Micrometer: Measuring Payload Size and Logical Latency

Java 17 example wrapping a repository. This measures **from the application side**, not physical disk I/O sensors.

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import java.util.function.Supplier;

public final class NoSqlClientMetrics {

    private final MeterRegistry registry;

    public NoSqlClientMetrics(MeterRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public <T> T observeWrite(
            String operationClass,
            long serializedBytes,
            Supplier<T> call) {

        if (serializedBytes < 0) {
            throw new IllegalArgumentException(
                "serializedBytes cannot be negative"
            );
        }

        String kind = boundedKind(operationClass);

        DistributionSummary.builder(
                "nosql.client.payload.bytes")
            .baseUnit("bytes")
            .tag("operation", kind)
            .register(registry)
            .record(serializedBytes);

        Timer timer = Timer.builder(
                "nosql.client.operation.latency")
            .tag("operation", kind)
            .register(registry);

        try {
            T result = timer.record(call);

            Counter.builder("nosql.client.operations")
                .tag("operation", kind)
                .tag("result", "success")
                .register(registry)
                .increment();

            return result;
        } catch (RuntimeException | Error failure) {
            Counter.builder("nosql.client.operations")
                .tag("operation", kind)
                .tag("result", "failure")
                .register(registry)
                .increment();

            throw failure;
        }
    }

    private static String boundedKind(String operation) {
        return switch (operation) {
            case "point_write" -> "point_write";
            case "batch_write" -> "batch_write";
            case "delete" -> "delete";
            default -> "other";
        };
    }
}
~~~

### 30.1. Measure Bytes at a Consistent Scope

`serializedBytes` should measure a chosen representation (e.g., BSON or protocol payload) consistently across samples. It does **not** equal physical disk bytes because of compression, WALs, indexes, replicas, and compaction.

### 30.2. Never Use Document IDs as Metric Labels

Unbounded `user_id`, `order_id`, or `partition_key` labels explode cardinality and bloat metric-server memory. Stick to fixed sets like `operation`, `db_type`, and `result`.

### 30.3. Classify Latency Properly

This measures the method call; if the driver retries internally, one logical call spans multiple attempts. Separating attempts requires driver-level instrumentation.

### 30.4. Never Time Async Calls When Returning a Future

If `call()` merely returns a `CompletionStage`, wrapping it in `Timer.record()` stops before the DB even responds. Measure from invocation until stage completion.

---

## 31. Java: Timing Async Completion Properly

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import java.util.concurrent.CompletionStage;
import java.util.function.Supplier;

public final class AsyncDbMetrics {

    private final MeterRegistry registry;

    public AsyncDbMetrics(MeterRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public <T> CompletionStage<T> time(
            String operationClass,
            Supplier<CompletionStage<T>> supplier) {

        Timer timer = Timer.builder(
                "nosql.client.async.latency")
            .tag("operation", operationClass)
            .register(registry);

        Timer.Sample sample = Timer.start(registry);

        try {
            CompletionStage<T> stage =
                Objects.requireNonNull(supplier.get());

            return stage.whenComplete(
                (result, error) -> sample.stop(timer)
            );
        } catch (RuntimeException | Error failure) {
            sample.stop(timer);
            throw failure;
        }
    }
}
~~~

### 31.1. Local Future Timeouts

If the SDK/client completes the Future locally on timeout while the server keeps running, the metric reflects **caller-observed latency**, not true disk execution time. Correlate with server metrics and attempt IDs when needed.

### 31.2. Reactive Pipelines

For `Mono`/`Flux`, start timing on **subscription** when cold and stop on complete/error/cancel per contract. Never time construction of a `Publisher` and pretend the DB ran.

### 31.3. Bound Histograms

Configure Micrometer histogram/SLO buckets carefully; too many buckets × labels consume heavy memory. Understand how client/server p99s are computed rather than estimating from averages.

### 31.4. Keep Instrumentation Lightweight

Instrumentation should never re-serialize large payloads multiple times just to count bytes, nor trace huge rows carrying PII.

---

## 32. Three-Layer Dashboard Design

### 32.1. Executive / Overview Layer

~~~text
Critical: Nodes below safe free-space headroom
ETA to threshold (worst node)
Logical data growth GiB/day
Physical storage growth GiB/day
Disk I/O latency p95/p99 (if available)
DB request p99 and error rate
Pending maintenance bytes/time
Current/forecast cost
~~~

### 32.2. Diagnostic Layer — SRE / DBA

~~~text
Per node/mount:
  total/available/used bytes
  read/write IOPS, MiB/s, io wait/queue
  pressure/throttle counters
  compaction/flush/TTL/repair progress

Per data scope:
  table/collection/index sizes
  active/expired/deleted records
  log/snapshot/backup bytes
  shard distribution
~~~

### 32.3. Forensics / Incident Layer

~~~text
Timeline:
  deployment changes
  traffic spikes
  batch/backfill start/stop
  index build
  compaction/TTL waves
  disk quota change
  replica failover
  node/zone maintenance
  backup/restore
~~~

### 32.4. Dashboards Must State Units and Scope

A panel saying "Storage 3000" is useless. Specify `GiB`, `per node`, `includes indexes?`, `replicas included?`, `scrape interval`, and `source metric`.

### 32.5. Never Run Heavy Admin Queries Every 5 Seconds

Per-partition stats or full collection scans burn CPU and I/O. Use lightweight server-exported counters for high-frequency panels, and collect top-N partition/index stats on bounded schedules.

---

## 33. Sample Data Table for Capacity Analysis

| Node | Usable GiB | Used GiB | Used % | Growth GiB/day | Days to 80% |
|---|---:|---:|---:|---:|---:|
| db-a | 2048 | 1500 | 73.2% | 20 | 6.9 |
| db-b | 2048 | 1100 | 53.7% | 35 | 15.4 |
| db-c | 2048 | 900 | 43.9% | 12 | 61.5 |
| db-d | 2048 | 1350 | 65.9% | 2 | 144.2 |

Calculation for the \(0.8\times2048=1638.4\) GiB threshold:

- db-a: \((1638.4-1500)/20=6.92\) days.
- db-b: \((1638.4-1100)/35\approx15.38\) days.
- db-c: \((1638.4-900)/12\approx61.53\) days.
- db-d: \((1638.4-1350)/2=144.2\) days.

**db-a needs action soonest**, even though db-b has a faster growth rate. Numbers are illustrative and exclude peak maintenance/failover headroom.

### 33.1. Prioritize Forecasts by Worst Node

If one node fills up, replication, indexing, and compaction fail even with free space elsewhere in the cluster.

### 33.2. Rebaseline Rates After Rebalancing

When shard ownership shifts, old per-node growth rates lose meaning. Track origin per-partition growth as well to see underlying drivers.

---

## 34. Capacity Review Before a Product Change

A product plans to extend retention from 90 days to 365 days and add two secondary indexes.

### 34.1. Questions to Answer

- What is daily logical ingest in bytes/day?
- What is real compression on this data?
- How long do old versions and TTL cleanup take?
- What are the replication factor and region count?
- What is index footprint given field cardinality?
- What are peak disk and I/O during index backfills?
- Will rollout involve dual-writes or dual-indexes?
- Must WAL/oplog retention grow for CDC?
- Do RPO/RTO or backup retention change?
- What if a node fails mid-backfill?

### 34.2. Simplified Model

Assume 10 GiB compressed data/day before indexes and replicas:

- 90 days → ~900 GiB live.
- 365 days → ~3,650 GiB live.

That adds ~2,750 GiB of logical compressed data **before replication and index overhead**. At RF=3 with symmetric copies, replicated data alone adds ~8,250 GiB cluster-wide, before indexes, backfill, or temp space.

### 34.3. Changing Retention Changes Both Capacity and Performance

Larger datasets inflate indexes, widen read ranges, tax compaction/GC, and slow backups. Do not calculate storage dollars alone.

---

## 35. Tracking Fast-Growing Top-N Partitions / Keys

NoSQL engines partition/shard by key. Oversized or hot partitions drive up both latency and disk skew.

### 35.1. Questions to Ask

- Which are the top 10 largest partitions?
- Which partitions grew fastest over the last 24 hours?
- Did a new tenant start sending 10× normal traffic?
- Are TTL or cold records piling up on one shard?
- Can rebalancing split or move the partition?
- Are partition sizes exceeding data-model targets?

### 35.2. By Engine

Cassandra offers tools/metrics to spot large partitions by version; MongoDB sharding exposes chunk/range distributions; DynamoDB offers limited hot-key/capacity insights; Redis supports sampling big keys and memory usage.

**Never run expensive full keyspace scans in production** just to build a top-10 list without tight controls.

### 35.3. Tenant Privacy

Top tenant sizes can be commercially sensitive. Enforce access control on per-tenant dashboards and never leak raw keys, emails, or payloads.

### 35.4. Hot Keys Differ From Large Keys

A tiny key read 1 million times/sec bottlenecks throughput, while a huge rarely read partition creates capacity risk. Track **size and access rate** separately.

---

## 36. Disk Usage Flat Yet SSDs Still Overloaded

A dataset stays flat at 100 GiB while updated completely every hour:

~~~text
Live data ~= 100 GiB
Updates per hour ~= 100 GiB logical writes
LSM compaction rewrites old data
Indexes updated
WAL / journal appended
~~~

Physical write volume is enormous despite near-zero net disk growth.

### 36.1. Why This Matters for SSDs

- IOPS and throughput limits.
- Endurance / write-wear budgets depending on drive class.
- Compaction multiplies write amplification.
- Backups and index rebuilds compete for bandwidth.
- Device latency degrades under sustained heavy writes.

### 36.2. Never Use `disk_used` as a Proxy for Disk Wear or Load

Track `bytes_written_total`, IOPS, latency, device health, and engine compaction metrics.

### 36.3. Value of Write Coalescing

Eliminating redundant updates, batching appropriately, and refining data models often cut physical write load far more than enlarging disks.

---

## 37. Data Lakes, Archiving, and Tiering: Keep Long History Off Hot Disks

A tiered policy might look like:

~~~text
0–7 days: hot NoSQL data
8–90 days: warm/secondary storage
>90 days: archive/object storage
~~~

### 37.1. Check Business Queries

If the app still performs point lookups by ID on 2-year-old records, archiving requires clear retrieval paths and SLAs. Do not save disk at the cost of breaking required reads.

### 37.2. CDC and Deletion Propagation

When users delete data, archives and backups may also require deletion or masking per policy. Tiering must honor delete semantics.

### 37.3. Index Footprint

Offloading raw payloads to object storage while keeping huge search indexes on SSD still consumes expensive storage. Plan capacity per tier.

### 37.4. Cold Data Retrieval

Restoring/rehydrating cold data incurs latency, egress fees, and temporary hot-disk footprint. Concurrent archive queries need admission control and caching plans.

---

## 38. Diagnosis When `disk_used` Spikes Suddenly

A concise workflow:

1. Identify the exact **node, mount, volume**, and metric source.
2. Confirm real byte growth rather than metric resets or mount changes.
3. Compare logical data count/growth against physical storage growth.
4. Check recent deploys, batch jobs, TTLs, index builds, rebalances, snapshots, and backups.
5. Inspect SSTables, segments, indexes, WALs, logs, and temp directories.
6. Check deleted/expired data awaiting reclamation.
7. Identify which table, collection, or tenant drove the byte jump.
8. Check whether compaction/cleanup is running or stalled.
9. Compute time to threshold under worst-case growth.
10. Pick load-shedding, cleanup, or expansion actions **without compromising durability**.

### 38.1. Never Manually Delete Engine Files

Never delete WALs, SSTables, journals, oplogs, segment files, or snapshot metadata by hand. Doing so can corrupt the database or destroy recovery points. Use only engine-supported tools and approved runbooks.

### 38.2. Fix Root Cause Instead of Only Adding Disk

If log retention swelled because a CDC consumer went offline, adding 1 TiB merely postpones the incident. Fix consumer lag and retention/rebootstrap policies.

---

## 39. Diagnosis When Disk Latency and p99 Rise Together

### Step 1 — Separate User-Visible vs. Disk-Side Latency

- Did API p99 actually rise?
- Did DB client request latency rise?
- Did device read/write latency rise?
- Are errors/retries stretching request duration?

### Step 2 — Check Saturation

- Are IOPS or throughput near quotas?
- Is queue depth climbing?
- Is disk busy time climbing?
- Are instance-level volume caps or burst credits exhausted?
- Is a single hot shard overloading the node?

### Step 3 — Check Background Work

- Compaction backlog?
- Snapshots/backups?
- TTL deletes?
- Index builds/backfills?
- Replica catch-up?
- Rebalance/repair?
- JVM GC or OS memory pressure?

### Step 4 — Place Findings on a Timeline

~~~text
02:10 backfill starts
02:11 disk read throughput climbs
02:11 write p99 increases
02:12 client retry attempts rise
02:15 backfill paused
02:16 disk queue drains
02:17 p99 improves
~~~

This is **suggestive correlation**, not standalone causal proof; check concurrent workloads and run controlled tests.

### Step 5 — Protect Foreground SLOs

Pause or throttle optional jobs, cap in-flight/retries, and shed export traffic. Never leave core maintenance disabled indefinitely if compaction debt keeps mounting.

### Step 6 — Post-Incident

Verify pending work drained completely, free space suffices for failover, and correctness/retention remained intact.

---

## 40. When Disk Is Full and Cannot Expand Immediately

Prioritize safe actions per engine and workload:

- Pause non-critical bulk ingest, backfills, and exports.
- Dampen retry storms.
- Block new disk-filling jobs.
- Identify logs/backups eligible for rotation **per policy**, never deleting blindly.
- Check whether unused indexes can be dropped **through an approved process** after assessing query impact.
- Investigate why TTL/retention cleanup is lagging.
- Expand volume size or add capacity with a bootstrap plan.
- Preserve enough remaining disk for compaction and recovery.
- Verify disk watermarks and read-only/write-reject behavior.

### 40.1. Never Lower Replication as a Knee-Jerk Reaction

Changing RF, quorums, or replicas weakens durability and availability and shifts data distribution. That is an architectural change, not routine disk cleanup.

### 40.2. Never Blindly Lower Tombstone Grace Periods

In Cassandra, slashing GC grace aggressively risks zombie data if an offline replica remains unrepaired.

### 40.3. Never Arbitrarily Delete the Latest Backup

Backups protect against disk or node loss; deletion must follow retention/recovery policies while ensuring valid restore points remain.

### 40.4. Admission Control Beats Infinite Queues

If the origin cannot sustain more writes/reads, reject or defer cleanly with clear errors rather than buffering unbounded requests until memory or disk crashes.

---

## 41. Capacity and I/O Test Matrix

| ID | Scenario | Signals to measure | Oracle |
|---|---|---|---|
| C01 | Insert-only steady load | Logical/physical growth | Stable ETA, bounded backlog |
| C02 | Updates on same hot keys | WA, IOPS, old versions | Zero lost writes, no runaway bloat |
| C03 | Bulk delete | Tombstones, disk reclaim | Accurate logical delete, eventual cleanup |
| C04 | Synchronized TTL burst | Expiry/deletion workload | SLO within budget, no invalid reads |
| C05 | Jittered/bucketed TTL spread | I/O profile | Reduced spikes, valid expiry semantics |
| C06 | New secondary index | Index bytes, backfill I/O | Cutover only once ready |
| C07 | Cassandra compaction backlog | SSTables/pending tasks | Debt does not grow unbounded |
| C08 | Cassandra offline replica | Tombstones/repair | Zero zombie data |
| C09 | MongoDB checkpoint/eviction | Dirty pages, disk latency | p99 and recovery accurate |
| C10 | MongoDB TTL mass delete | Oplog/replication lag | CDC drops no deletes |
| C11 | Redis AOF rewrite | Disk/RSS/fork | No OOM or persistence corruption |
| C12 | Redis `maxmemory` evictions | Memory/eviction counters | Cache miss fallback behaves properly |
| C13 | DynamoDB GSI backfill | Capacity/throttles/index status | Serving path stays intact |
| C14 | Elasticsearch segment merge | Segments/merge bytes | Search p99 stays within budget |
| C15 | Disk IOPS capped | Queue/latency/throttles | Bounded requests, graceful rejection |
| C16 | Disk bandwidth capped | MiB/s/await | No unbounded retries |
| C17 | Disk 90% full in staging | Compaction/temp headroom | Safe read/write/recovery policy |
| C18 | Node fails during rebalance | Per-node free/catch-up | Capacity handles N+1 scenario |
| C19 | Snapshot/backup overlap | Disk/CPU/network | Foreground SLO preserved |
| C20 | Old backup restored | Deletion replay/versions | Deleted data never resurrects |
| C21 | CDC consumer lag | Log retention/disk | Rebootstrap when window exceeded |
| C22 | App retry storm | Attempts/queue | Retry budget enforced |
| C23 | One tenant grows 10× | Per-shard growth/heat | Fairness/capacity alert fires |
| C24 | Filesystem mount changes | Metric labels | No false capacity forecast |
| C25 | High `df`, low `du` | Open files/reserved bytes | Root cause identified, no blind delete |
| C26 | Short vs. long benchmark | Debt and p99 | Sustainable capacity reported |
| C27 | Remote archive tier migration | Hot/remote bytes, restore | Retrieval/deletion contract preserved |
| C28 | Heavy physical writes, 0 net growth | Bytes written/WA | Disk pressure detected |
| C29 | Nearly full disk + index build | Temporary space | Job aborts before unsafe state |
| C30 | Two app versions dual-writing | Storage growth/index size | Migration headroom and rollback ready |
| C31 | LSM snapshots block GC | Old files and compaction | Snapshot lifecycle fixed |
| C32 | Multi-region replica addition | Egress, per-region storage | DR sizing and consistency preserved |

All destructive cluster operations, disk-full tests, forced node losses, GC/compaction tuning, and failure injections must run in an **authorized staging/disposable environment**, never on live production.

---

## 42. Exercise 1 — Distinguishing Metrics

A node reports:

~~~text
Logical live data:  450 GiB
Storage allocated:  690 GiB
Filesystem used:    810 GiB
Filesystem size:   1024 GiB
Filesystem avail:   190 GiB
~~~

1. Why do these numbers differ?
2. What could account for the 120 GiB gap between filesystem used and storage allocated?
3. Why does `size - used` differ from `avail`?
4. Compute space amplification for the chosen physical/logical scope.
5. If compaction needs 250 GiB of temporary space, does this node have enough?
6. Which alerts should fire even though the filesystem is not 100% full?

---

## 43. Exercise 2 — Forecasting Time to Threshold

A shard has:

~~~text
Usable capacity:  4 TiB
Current used:     2.5 TiB
Growth net:       60 GiB/day
Safe threshold:   80%
~~~

1. Compute the threshold in GiB.
2. Compute remaining headroom to the threshold.
3. Compute days to threshold under a linear model.
4. If compaction needs 400 GiB of temporary space, is the 80% threshold still sufficient?
5. If growth rises 50% after a campaign, how does ETA change?
6. Why add a per-node worst-case forecast?

---

## 44. Exercise 3 — Capacity With Replication and Indexes

A 2 TiB logical dataset has:

~~~text
Compression ratio: 0.5
Indexes: 0.25 TiB per replica
RF: 3
Logs + snapshots + temp across cluster: 0.7 TiB
~~~

1. Estimate physical storage using the formula in this lesson.
2. With 6 nodes of 1 TiB usable each, is capacity sufficient?
3. If one node fails, do surviving nodes have enough space during rebalancing?
4. If the schema adds one 0.1 TiB/copy index, how much does overhead rise?
5. What extra margin is needed while storing old and new data side by side?

---

## 45. Exercise 4 — IOPS, Throughput, and Latency

Given:

~~~text
Disk read bandwidth:  240 MiB/s
Disk read IOPS:       30,720/s
Average read latency: 8 ms
~~~

1. What is the average read size in KiB?
2. If read IOPS double while throughput stays nearly flat, how did I/O size change?
3. Why can't you infer p99 from an 8 ms average latency?
4. Under steady state, what does Little's Law give for average in-flight I/Os?
5. If queue length climbs continuously, can you invoke simple Little's Law to claim steady state?

---

## 46. Exercise 5 — Cassandra Compaction and Disk Full

A Cassandra cluster shows:

~~~text
Node A disk 88% used.
Pending compaction high.
TTL-heavy table.
Replica B offline long.
Snapshot storage growing.
~~~

Requirements:

1. Identify which metric groups to collect.
2. Explain why SSTables must never be deleted manually.
3. Explain why `gc_grace_seconds` must not be lowered hastily.
4. How do you check repair/reseed and tombstone lifecycles?
5. Evaluate snapshot cleanup policies.
6. Does expanding storage need headroom for bootstrapping/streaming?
7. Build a plan to shed foreground/backfill load without losing data.

---

## 47. Exercise 6 — MongoDB Data Deleted Yet Disk Does Not Shrink

A MongoDB collection deletes 80% of its documents, yet `storageSize` barely drops.

1. Distinguish `dataSize`, `storageSize`, `totalIndexSize`, and filesystem used.
2. What role does WiredTiger space reuse play?
3. Why shouldn't `compact` be the default reflex?
4. Could TTL cleanup still be running?
5. Do backups, snapshots, and the oplog consume separate disk?
6. How would running an index build now affect I/O?
7. Under what conditions can physical space reclamation be evaluated?

---

## 48. Exercise 7 — Designing a Prometheus Dashboard and Alerts

Design a dashboard for a self-managed NoSQL cluster covering:

- Filesystem used/available and ETA per node.
- Read/write MiB/s and IOPS.
- Disk latency, queue depth, and busy time.
- Database p99, errors, and retries.
- Compaction, TTL, index, and backup metrics.
- 1d, 7d, and 30d growth.
- Worst shard and tenant cohorts.
- Forecasts with confidence caveats.
- Links to runbooks and owners.
- Watch, warning, and critical alerts.

Write PromQL for real available metrics. Explain clearly why **host disk busy fraction does not equal percentage of maximum NVMe bandwidth**.

---

## 49. Exercise 8 — Retention and Archive Plan

An analytics service ingests 30 GiB of compressed events/day and retains 365 days at RF=3.

1. Estimate logical live data under retention.
2. Estimate physical replicated data before indexes/logs.
3. If data older than 90 days moves to object storage, how much hot live-set remains?
4. What retrieval SLA does the archive need?
5. Must search indexes retain cold data?
6. How do deletes and PII erasures propagate to archives and backups?
7. During storage-tier migration, what peak temporary bytes and network costs must be budgeted?
8. Build forecasts before and after the retention policy change.

---

## 50. Common Misconceptions

| Misconception | Better understanding |
|---|---|
| "Cluster has 25% free so we're safe." | A single node/shard may be nearly full |
| "DB data size equals OS file usage." | Indexes, logs, snapshots, temp, and replicas differ in scope |
| "Lots of DELETEs shrink disk immediately." | Compaction, space reuse, and GC take time |
| "Filesystem used + avail always equals size." | Reserved blocks and quotas create gaps |
| "`df` and `du` must always match." | Open-deleted files, mounts, snapshots, etc. |
| "Write amplification only hurts latency." | Increases physical bytes, I/O, and SSD wear |
| "Zero net storage growth means disk is idle." | Update churn still writes heavily |
| "Last week's growth forecasts every future week." | Seasonality, batches, compaction, and policies shift |
| "80% disk always means expand volume now." | Check ETA, headroom, and upcoming maintenance |
| "Monitor cluster sums only." | Worst node/shard drives outages |
| "RF=3 merely triples payload bytes." | Indexes, logs, temp, and overheads vary |
| "Adding a node fixes disk skew instantly." | Rebalancing takes time and resources |
| "High disk IOPS always means high throughput." | I/O size governs MiB/s |
| "`%util=100` on NVMe means max bandwidth reached." | Multi-queue devices require checking latency and quotas |
| "Disk latency equals API latency." | Networking, queues, replicas, and retries add on |
| "Growing queues are fine if QPS stays flat." | Backlogs and p99 may be degrading |
| "Adding client threads cures disk saturation." | Adds queuing and retries |
| "Compaction needs no temporary space." | Inputs and outputs can coexist |
| "Throttling compaction aggressively is always good." | Debt and disk usage can spiral |
| "DynamoDB exposes disk usage like Cassandra." | Managed services expose different primitives |
| "Sufficient Redis persistence disk means cache memory is fine." | Memory/`maxmemory` is a separate bottleneck |
| "MongoDB `storageSize` must shrink after DELETE." | WiredTiger reuses free blocks internally |
| "Elasticsearch primary size includes all replicas." | Verify metric scope |
| "Java GC is the same as DB tombstone GC." | Two completely different layers |
| "Snapshot size equals extra disk bytes used." | Hardlinks/CoW/dedup change actual usage |
| "Linear forecasts are exact." | Use scenarios and safety margins |
| "PromQL `rate` on gauges beats `deriv`." | Counters and gauges have distinct semantics |
| "Disk alerts only need used percent." | Include ETA, IOPS, queues, and maintenance |
| "Storage scaling doesn't touch the network." | Bootstraps/replica streaming can saturate links |
| "Backups on the same volume suffice for DR." | Shared failure domain |
| "Deleting WALs/snapshots with `rm` frees space safely." | Can break crash recovery and corrupt data |

---

## 51. Capacity and Disk-Load Monitoring Checklist

- [ ] Distinguished logical data, compressed storage, physical allocation, and filesystem available.
- [ ] Verified which metrics already include indexes, replicas, and snapshots.
- [ ] Tracked per-node and per-shard disk used and available bytes.
- [ ] Tracked 1d/7d/30d growth and worst-node forecasts.
- [ ] Defined headroom policies for compaction, backups, and failover.
- [ ] Tracked per-node read/write IOPS and MiB/s.
- [ ] Tracked disk latency/queues alongside cloud volume quotas/credits where applicable.
- [ ] Avoided using `%util` alone as proof of NVMe saturation.
- [ ] Built dashboards for compaction, flush, TTL, repair, and index builds.
- [ ] Tracked application p99, goodput, retries, and throttles.
- [ ] Tracked storage footprints by table/collection/index/tenant cohort appropriately.
- [ ] Set alerts based on ETA and capacity provisioning lead time.
- [ ] Monitored log/oplog/WAL/CDC retention and backup footprints.
- [ ] Separated Redis memory metrics from persistence disk metrics.
- [ ] Used service-appropriate DynamoDB size, capacity, and throttle metrics.
- [ ] Separated Elasticsearch primary vs. total replica storage.
- [ ] Separated MongoDB `dataSize`, `storageSize`, `indexSize`, and WiredTiger cache.
- [ ] Avoided purging Cassandra tombstones without proper repair policies.
- [ ] Never manually deleted engine files to reclaim disk.
- [ ] Ran benchmarks long enough for maintenance backlogs to stabilize.
- [ ] Included peak, node loss, region loss, and backfill scenarios in capacity plans.
- [ ] Kept unbounded IDs out of metric labels.
- [ ] Reviewed alerts whenever volumes, mountpoints, or topologies changed.
- [ ] Assigned runbooks and owners to critical disk alerts.
- [ ] Audited forecast accuracy after incidents.
- [ ] Never sacrificed durability, retention, or delete correctness for prettier disk charts.

---

## 52. Summary

**NoSQL capacity observability is a problem of time, location, and load—not just one disk-usage percentage.** A cluster-wide free-space figure tells you neither when a single node will fill up nor whether drives can survive compaction, replication, and foreground I/O.

Core principles to remember:

1. **Measure capacity within exact scopes:** logical live data differs from physical files, filesystem usage, and managed storage quotas.
2. **Account for compression, indexes, replication, WALs, snapshots, tombstones, and temporary compaction space** in capacity plans.
3. **Forecast from growth rates and headroom** across multiple time windows and scenarios rather than treating linear extrapolation as prophecy.
4. **The worst node/shard matters more than the cluster average**, especially under skew or failover.
5. **Disk IOPS, MiB/s, latency, and queues are distinct axes.** Plenty of free space does not prevent I/O saturation.
6. **Compaction, GC, TTLs, backups, repairs, and index builds generate background load**; observe them alongside foreground p99 and goodput.
7. **Each NoSQL engine exposes different signals:** Cassandra SSTables, MongoDB WiredTiger, Redis memory/AOF, DynamoDB service capacity, and Elasticsearch Lucene segments.
8. **Deletes do not mean instant reclamation**; understand cleanup lifecycles and never remove engine files outside sanctioned workflows.
9. **Alerts should reflect time to act**, not just an arbitrary percentage threshold.
10. **Sustained performance requires paying down maintenance debt** without breaking data correctness, replication, or backup/recovery guarantees.

**Key question to remember: "Don't just ask how many GB are left. Ask which node holds those GB, how fast they are growing, how much headroom compaction and failover demand, how much I/O the drives are enduring, and how much time remains to act before users are impacted."**
