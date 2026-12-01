# Measuring Space Reclamation Costs and Background Task Impact

In NoSQL, a record that is **no longer returned by queries** has not necessarily been **freed from disk**. Data may have passed its TTL, been deleted, or been superseded by a newer version, yet old bytes still sit in files, indexes, logs, snapshots, or replicas. To reclaim space, the database must perform work such as **TTL cleanup, compaction, tombstone purging, segment merging, garbage collection, partition drops, or file reorganization**.

None of that work is free: it consumes **CPU, RAM, disk I/O, network bandwidth, and temporary space**, contending directly with live reads and writes. A retention policy might shave off 100 GiB of data while forcing the cluster to process hundreds of GiB or several TiB of I/O. Conversely, suppressing all background work to make API p99 look pretty lets backlogs grow until disks fill up or the engine stalls writes.

Within the **Data Lifecycle** chapter of **NoSQL Databases**, this lesson focuses on **defining, measuring, and optimizing space reclamation costs**, while assessing **the impact of background tasks on latency and operability**.

> **Scope:** Mechanism names, metrics, TTL rules, and compaction strategies depend on product and version. Numbers below are illustrative assumptions and calculations, **not benchmarks or default limits** for Cassandra, HBase, MongoDB, DynamoDB, Redis, or RocksDB.

## 1. Data lifecycles span multiple milestones, not just a DELETE command

Consider an IoT document retained for 30 days:

~~~~json
{
  "eventId": "evt-903",
  "deviceId": "device-42",
  "eventTime": "2026-11-14T08:00:00Z",
  "temperature": 24.3,
  "expiresAt": "2026-12-14T08:00:00Z"
}
~~~~

End-of-lifecycle processing may pass through these milestones:

~~~~text
T0  Write succeeds
 |
T1  Retention / TTL deadline reached
 |
T2  Record no longer valid for queries
 |
T3  Cleanup identifies record as eligible for removal
 |
T4  Compaction/index cleanup produces structures with only live data
 |
T5  Old files no longer referenced by readers or snapshots
 |
T6  Space reused or returned to storage
~~~~

This is a conceptual timeline; an engine may merge, skip, or reorder steps. Crucially, **T1, T2, T4, and T6 rarely happen at the same instant**.

### 1.1. Four meanings of "storage usage"

| Concept | Meaning | Why measure separately? |
| --- | --- | --- |
| **Live logical data** | Currently valid data needing read serving | Shows current business dataset scale |
| **Expired/obsolete data** | Expired, deleted, or superseded versions not yet reclaimed | Measures storage debt and pending cleanup |
| **Physical occupied bytes** | Files, indexes, WALs, metadata, and blocks occupying resources | Drives disk headroom and costs |
| **Reclaimed/reusable bytes** | Space freed or available for reuse | Distinguishes internal reuse from shrinking file sizes |

For example, a storage engine may keep a 200 GiB file unchanged on disk after deleting many documents, while reporting 60 GiB of **reusable free space** inside the file. If the application keeps writing and the engine reuses that space, you already get storage savings even though the file-size chart has not dropped.

**Never conflate** logical volume, internal reusable free space, filesystem file size, object storage size, and billed bytes. When reporting "reclaimed 100 GiB," always specify **reclaimed at which layer**.

### 1.2. Logical deletion does not prove permanent erasure

Data stopped from API responses may persist across **replicas, snapshots, backups, commit logs, CDC streams, search indexes, read models, or data lakes**. For sensitive-data erasure mandates, run a dedicated workflow tracking and confirming each copy rather than relying solely on primary-table TTLs.

## 2. Compaction: why deleting a little data can cost a lot of I/O

In **LSM-tree** engines, writes flow through logs and memtables before flushing to SSTables or similar immutable files. Updates write new versions without mutating every old file in place; deletes write **tombstones**.

When compaction runs, the engine typically must:

1. Select a group of files to merge.
2. Read files containing both live data and obsolete data.
3. Decode and compare keys, versions, and tombstones.
4. Keep live entries and drop eligible dead entries.
5. Write new output files; delete old input files once safe.

~~~~mermaid
flowchart LR
    A["SSTable A: live + old value"] --> M["Compaction/merge"]
    B["SSTable B: live + tombstone"] --> M
    C["SSTable C: live"] --> M
    M --> D["New SSTable: retained data"]
    A -.-> X["Delete old files when safe"]
    B -.-> X
    C -.-> X
~~~~

Suppose input totals 600 GiB and only 100 GiB are dropped. The system still may have to **read 600 GiB and rewrite 500 GiB of surviving live data**. I/O volume dwarfs the reclaimed space. The exact ratio depends on levels, compaction strategy, file counts, live/dead mixing, compression, and snapshots.

### 2.1. Other background tasks

| Task | Role | Resources consumed |
| --- | --- | --- |
| TTL/expiration cleanup | Locate and purge expired records | CPU, index scans, I/O, metadata |
| Compaction/merge | Merge files and drop obsolete versions | Read/write I/O, compression CPU, RAM |
| Tombstone cleanup | Drop deletion markers once safe | I/O; depends on replica/repair state |
| Index cleanup/rebuild | Prune or reconstruct indexes | CPU, I/O, temporary disk space |
| Repair/anti-entropy | Sync data across replicas | Network, CPU, disk |
| Snapshot/backup cleanup | Drop old archives and file references | Metadata, object ops, storage |
| Rebalance/resharding | Move data across nodes or regions | Network, disk, spare capacity |
| Garbage collection/vacuum | Reclaim unused blocks/extents | Metadata scans, copy/rewrite per engine |

**Background work is part of the workload**, even though user APIs do not invoke it directly.

## 3. TTL, DELETE, tombstones, and physical deletion differ

**TTL** sets a validity window; **`DELETE`** expresses a deletion request; **tombstones** retain deletion evidence for replica reconciliation; **compaction/cleanup** reorganizes storage and reclaims physical space.

| Mechanism | Impact on reads | Frees disk immediately? | Risk if misdesigned |
| --- | --- | --- | --- |
| TTL | Record may be treated as expired at deadline | Not guaranteed | Serving expired data if read path ignores deadline |
| DELETE | Record excluded from active dataset | Not guaranteed | Replicas/indexes keep stale copies |
| Tombstone | Records deletion per engine mechanics | Tombstones themselves occupy space | Purging too early resurrects zombie data in some engines |
| Compaction | Merges files, drops eligible dead values | Reclaims space when old files delete | I/O contention, temp-space exhaustion, write stalls |

### 3.1. Why must tombstones sometimes be kept?

Suppose Replica A processes `DELETE`, while Replica B is disconnected and retains the old record. If A purges all deletion markers before B syncs under the required protocol, the old record can reappear after repair. In susceptible engines, that creates **zombie data**.

In Cassandra, **repair, replicas, and tombstone retention** are part of data safety. **Never shorten `gc_grace_seconds` or force compaction** just to reclaim disk fast without understanding replica health and repair policies.

### 3.2. Tombstones can slow down queries

A scan returning 100 live rows across a range holding millions of deletion markers must step through massive dead entries before collecting enough results. **Few returned rows** does not mean **few scanned entries**.

When diagnosing slow reads, inspect **tombstone scans, SSTables/files touched, bytes scanned, and p99** rather than looking only at query result counts.

### 3.3. Row-by-row deletion differs from dropping a whole partition or segment

When records share similar lifetimes and the engine supports **dropping whole storage units**, splitting by day/week and dropping entire segments beats deleting row by row:

~~~~text
events_20261001 -> past retention -> drop whole unit
events_20261002 -> past retention -> drop whole unit
events_20261003 -> within retention
~~~~

Yet a **logical partition key** does not always map to **an independent droppable file**. Cassandra, DynamoDB, HBase, MongoDB, and segment stores work differently. Verify:

- Does the engine truly support dropping time partitions/segments structurally?
- Does a partition hold any records not yet eligible for deletion?
- How are late events and updates into older buckets handled?
- Do snapshots, indexes, or replicas keep old files pinned?
- Do queries spanning many buckets inflate read fan-out?

## 4. Reclamation mechanisms across NoSQL families

| Engine / family | Common mechanism | Metrics to focus on |
| --- | --- | --- |
| **Cassandra** | TTL/tombstones, SSTable compaction, repair, replicas | Compaction pending, tombstones, read latency, disk growth |
| **HBase** | Cell TTL/versions, delete markers, HFile compaction | Regions/StoreFiles, HDFS I/O, compaction backlog |
| **RocksDB/LSM** | Delete markers and leveled/tiered compaction | Compaction bytes, pending bytes, write stalls |
| **MongoDB** | TTL monitor deletes documents; storage engine reuses space | TTL deletes, reusable bytes, index/storage stats |
| **DynamoDB** | Epoch-seconds item TTL, asynchronous sweeps | Expired item age, deletion lag, streams/replicas |
| **Redis** | Passive/active expiration; separate eviction under RAM pressure | `expired_keys`, `evicted_keys`, memory/fragmentation |
| **Search/segment stores** | Deleted-document markers and segment merges | Merge I/O, deleted-doc ratio, segment counts |

### 4.1. Cassandra

Example CQL on a properly defined table:

~~~~sql
INSERT INTO telemetry.events_by_device (
    device_id, day_bucket, event_time, event_id, temperature
) VALUES (
    'device-42',
    '2026-11-14',
    '2026-11-14T08:00:00Z',
    550e8400-e29b-41d4-a716-446655440000,
    24.3
) USING TTL 2592000;
~~~~

A 2,592,000-second TTL equals 30 days. Expiring does not make SSTables vanish instantly. Compaction and replica/repair safety govern when dead versions and tombstones are dropped.

Time-series workloads with uniform TTLs can suit a time-window compaction strategy, yet account for **late writes, updates to older rows, window size, and replica counts**. Never assume one strategy is fastest across every workload.

### 4.2. HBase

HBase supports cell versions and column-family TTL configurations; illustrative example:

~~~~ruby
create 'sensor_history',
       { NAME => 'm', TTL => 2592000, VERSIONS => 1 }
~~~~

Delete markers, cell versions, and HFiles persist until compaction meets eligibility conditions. Track **StoreFile counts, region compaction queues, read latency, HDFS I/O**, and region split/balance impacts.

**Cell timestamps** do not automatically equal business event times; verify which timestamp governs deadlines before applying retention.

### 4.3. MongoDB

An absolute-deadline TTL index:

~~~~javascript
db.events.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~~

`expiresAt` must use a type recognized by the TTL monitor, typically **BSON Date**. Background sweeps can delete **after the deadline**, with no exact-second promise. Deletions also impact indexes and replication.

Post-deletion, the storage engine may retain free extents internally for **reuse** without shrinking filesystem file sizes. Inspect **reusable free space, allocated storage, index size, and actual disk headroom** before running compact/rebuild operations.

### 4.4. DynamoDB

DynamoDB TTL uses a **Unix epoch seconds** attribute. Items may remain visible briefly past expiration until the asynchronous sweeper removes them. If expired items must never be returned, queries or application layers must check the deadline.

Never assume delete costs, latency, or stream/global-replica impacts match MongoDB or Cassandra; consult current service behavior.

### 4.5. Redis

~~~~redis
SET cache:product:P-42 "{\"priceMinor\":1390000}" EX 300
TTL cache:product:P-42
INFO stats
INFO memory
~~~~

Keys can expire after TTL, yet can also **be evicted early** under memory pressure if policy permits. `expired_keys` and `evicted_keys` reflect distinct causes; Redis memory allocators reclaim memory differently from SSTable compaction.

## 5. Metrics for measuring reclamation costs

### 5.1. Reclaim lag

Definition:

\[
L_{\text{reclaim}} = t_{\text{reclaimed}} - t_{\text{eligible}}
\]

Where **eligible** is when data qualifies for cleanup under retention and replica safety; **reclaimed** is when space is freed at **the chosen layer**. Never subtract timestamps from unsynchronized clocks to claim millisecond accuracy.

Measure **p50/p95/p99 reclaim lag**, **age of the oldest pending data**, and **bytes awaiting reclamation**. Averages easily hide a few files stuck for weeks.

### 5.2. Reclaim throughput

\[
R_{\text{reclaim}} =
\frac{\Delta B_{\text{actually reclaimed}}}{\Delta t}
\]

For instance, physically reclaiming **120 GiB over two hours** is **60 GiB/hour**, or roughly **17.1 MiB/s**. Never count bytes from "issued DELETE commands" as reclaimed bytes before storage actually frees them.

### 5.3. Reclaim efficiency

\[
E_{\text{reclaim}} =
\frac{B_{\text{reclaimed}}}{B_{\text{processed}}}
\]

If compaction reads **500 GiB of input** and drops **50 GiB of obsolete data**, efficiency is **10%** using input bytes as the denominator. That compaction pass may still improve file counts and read amplification, so do not judge it solely by this ratio.

### 5.4. I/O cost per GiB reclaimed

\[
C_{\text{IO/reclaim}} =
\frac{B_{\text{background read}}+B_{\text{background write}}}
{B_{\text{reclaimed}}}
\]

Example:

~~~~text
Compaction read:        800 GiB
Compaction write:       500 GiB
Physical reclaimed:     100 GiB

Cost = (800 + 500) / 100
     = 13 GiB of I/O per 1 GiB reclaimed
~~~~

This measures **reclamation I/O efficiency**, **not** the full definition of write amplification.

### 5.5. Write amplification

A practical convention:

\[
WA =
\frac{B_{\text{physical writes attributed to workload}}}
{B_{\text{logical user writes}}}
\]

Specify whether physical writes include WAL, indexes, replicas, compaction, and which storage tiers. Reporting only **compaction writes / ingested bytes** captures **one WA component**, not whole-system WA.

For example, logical user writes are 200 GiB and compaction writes are 600 GiB. Counting just those two, the system writes 800 GiB—**4×** logical input—even before adding all other write types.

### 5.6. Storage amplification

\[
SA =
\frac{B_{\text{occupied physical storage}}}
{B_{\text{logical live data}}}
\]

If live data is 300 GiB while local files/indexes/obsolete data occupy 600 GiB, local `SA = 2`. When reporting cluster-wide SA, state clearly whether replicas are included.

### 5.7. Backlog growth rate

\[
G_{\text{backlog}} =
R_{\text{new work}} - R_{\text{completed work}}
\]

If 800 GiB of maintenance work arrives daily while only 600 GiB completes, the backlog grows by **200 GiB/day** under that measurement model. Sustainable operations require **long-term average cleanup capacity** to keep up with incoming maintenance work.

## 6. How do background tasks affect APIs?

~~~~text
                   Finite-resource node
                 ┌───────────────────────┐
Read API --------│ CPU / RAM / SSD I/O   │
Write API -------│ Network / queues      │ ---> p50 / p95 / p99
Compaction ------│                       │
TTL cleanup -----│                       │
Repair/backups --│                       │
                 └───────────────────────┘
~~~~

Contention points:

- **I/O:** background merges read/write huge files, lengthening disk queues and latency tails.
- **CPU:** compression, decompression, key merging, checksums, garbage collection.
- **RAM:** compaction buffers compete with caches and memtables.
- **Network:** repairs, rebalances, and replication compete for bandwidth.
- **Temp space:** outputs are written before old inputs delete.
- **Concurrency limits:** write stalls or locks/latches depending on the engine.

### 6.1. p99 reflects impact far better than average throughput

| Hypothetical state | Achieved throughput | Write p50 | Write p99 | Timeouts |
| --- | ---: | ---: | ---: | ---: |
| Normal | 10,000 req/s | 8 ms | 45 ms | 0.01% |
| Moderate compaction | 9,900 req/s | 10 ms | 110 ms | 0.10% |
| Heavy compaction backlog | 9,300 req/s | 14 ms | 480 ms | 2.50% |

**Numbers are purely illustrative.** Average throughput can stay nearly flat while tail latency and timeouts breach SLOs. Always track **offered vs achieved throughput**, p95/p99, and error rates rather than just successful request counts.

### 6.2. Prolonged backlogs can trigger write stalls

Some LSM engines throttle writes when pending compaction bytes, file counts, or level pressure cross thresholds. Example:

~~~~text
New compaction work:    450 GiB/day
Completed work:         300 GiB/day
Growth:                 150 GiB/day
After 7 days:         1,050 GiB additional backlog
~~~~

Throttling compaction down can make p99 look great for the first 30 minutes yet cause full disks or write stalls days later. Run tests **long enough** to reveal backlog accumulation trends.

### 6.3. Low CPU does not mean abundant spare capacity

A node at 40% CPU can still crawl if SSD IOPS, throughput, or I/O latency saturate. Likewise, network quotas or cloud volume burst credits can exhaust well before CPU does.

Correlate **CPU, RAM, disk read/write, queue depth, I/O latency, network, p99**, and background task activity per node/shard.

## 7. Temporary space and headroom

When compaction must write **output files** before deleting inputs, cleanup needs extra free space right when disks may already be filling up.

~~~~text
Input files:       600 GiB
Live output:       500 GiB
Obsolete data:     100 GiB
Output must be written before deleting old files in this scenario
~~~~

Not every engine needs an entire 500 GiB upfront—many process small file groups and delete incrementally. Still, **never assume** "reclaiming 100 GiB" can succeed when only a few GiB remain free.

A headroom framework:

\[
H_{\text{required}} =
H_{\text{ingest burst}} +
H_{\text{maintenance peak}} +
H_{\text{recovery}} +
H_{\text{safety}}
\]

These terms may not peak simultaneously; measure **peak simultaneous occupancy** during tests rather than summing worst cases mechanically.

### 7.1. Snapshots can pin files no longer needed by queries

~~~~text
Old SSTable ------> Referenced by Snapshot A
      |
Compaction creates new SSTable
      |
Normal queries no longer need old SSTable
      |
Old file cannot delete due to snapshot
~~~~

Account for snapshot retention, incremental backups, unique blocks, WAL retention, and object-storage copies. Shortening primary retention **does not cut backup bills automatically** if backups keep pinning historical files.

## 8. Cost modeling: from traffic to storage and I/O

Suppose **50 million events/day**, **1 KiB/event** payload, **30-day** hot retention, and replication factor **3**.

### 8.1. Logical payload

\[
B_{\text{daily}}
=50,000,000\times1,024
=51,200,000,000\text{ bytes}
\]

Roughly **47.68 GiB/day**.

Over 30 days:

\[
47.68\times30 \approx 1,430.4\text{ GiB}
\approx1.40\text{ TiB}
\]

Across three replicas, **raw payload alone before compression/overhead** is roughly **4.19 TiB**. That is not real disk footprint, which also includes indexes, keys, metadata, compression, tombstones, WALs, temp files, snapshots, and partition skew.

### 8.2. If reclamation lags by three days

\[
47.68\text{ GiB/day}\times3\text{ days}
\approx143.04\text{ GiB logical backlog}
\]

Across three replicas in similar state, that adds roughly **429.12 GiB of replicated payload** before overhead—an easy way to estimate the steady-state storage cost of **reclaim lag**.

### 8.3. I/O cost of a cleanup pass

Suppose over 2 hours compaction reads **800 GiB**, writes **500 GiB**, and reclaims **100 GiB**.

\[
B_{\text{IO}}=800+500=1,300\text{ GiB}
\]

\[
\text{Average I/O} =
\frac{1,300\times1,024}{7,200}
\approx184.9\text{ MiB/s}
\]

I/O cost is **13 GiB I/O per 1 GiB reclaimed**. If the disk only sustains ~200 MiB/s safely across the whole workload, maintenance contends heavily with APIs. **Never infer p99 directly** from average I/O alone: measure tail latency concurrently.

### 8.4. Total financial and operational cost

\[
C_{\text{total}} =
C_{\text{storage}}+
C_{\text{I/O}}+
C_{\text{compute}}+
C_{\text{network}}+
C_{\text{backup}}+
C_{\text{operational}}
\]

Billing may cover GiB-months, provisioned IOPS/throughput, node hours, cross-region transfer, backup retention, and incident labor. Each service bills differently; never assume TTL or `DELETE` costs the same across all NoSQL providers.

## 9. Optimizing retention from data design

### 9.1. Grouping data with matching lifetimes

For time-series and uniform-lifecycle datasets, partition by day or week when the engine supports dropping whole units. Weigh tradeoffs:

| Bucket | Pros | Tradeoffs |
| --- | --- | --- |
| Hourly | Expires close to deadline; small cleanup batches | Huge partition counts; high read fan-out |
| Daily | Balances management and unit size | Busy days can grow very large |
| Monthly | Few storage units | Massive cleanup batches; holds expired data long if dropping whole months |
| Hash key | Spreads write load | Hard to delete by time |
| Time + hash | Bounds age and spreads load | Multi-bucket reads; higher complexity |

If retention mandates minute-level accuracy while files rotate daily, read paths must **filter expired data past deadline** and physical deletion must meet allowed lag bounds.

### 9.2. Late-arriving data

A sensor records an event on Day 10 and delivers it on Day 12. If retention tracks **`eventTime`**, only 28 days remain upon receipt. If retention tracks **`serverAcceptedAt`**, a full 30 days remain.

Clarify:

- Does the deadline use `eventTime` or `ingestionTime`?
- Are events already expired upon arrival dropped or routed to cold storage?
- Do updates into older files/buckets inflate compaction?
- Must read models and historical reports recompute?

Never let an untrusted client timestamp field silently dictate retention or deletion of critical records.

### 9.3. Never add jitter past mandatory deadlines

Spreading expiration times avoids mass expiration spikes in **flexible caches**. However, for data governed by legal or security deletion deadlines, never extend TTL past the deadline just to smooth load.

Instead, tune file partitioning, capacity headroom, cleanup schedules, and logical expiry checks to preserve correctness.

## 10. Tuning background tasks: balancing p99 against backlogs

Engine-dependent levers:

- Compaction strategy (size-tiered, leveled, time-window).
- Concurrent compaction jobs/threads.
- Background I/O rate limits / throttling.
- Flush/memtable sizes and compaction input thresholds.
- Schedules for repairs, snapshots, rebalances, and index rebuilds.
- Batch sizes and concurrency for application `DELETE` jobs.
- Scaling nodes, disks, and headroom when limits are reached.

### 10.1. Throttling trades latency for backlog; it does not eliminate cost

~~~~text
New compaction work:     400 GiB/day
Pre-throttle capacity:   450 GiB/day
=> backlog has room to shrink

Post-throttle capacity:  250 GiB/day
=> backlog grows ~150 GiB/day
~~~~

If you throttle during peak hours to protect p99, schedule **off-peak catch-up capacity** and verify long-term average capacity suffices. A 24/7 workload often prefers steady moderate throttling over one massive overnight burst.

### 10.2. Adding concurrency can slow APIs down

Extra compaction workers clear backlogs faster when spare capacity exists. Once SSD or CPU saturates, adding workers can:

- Lengthen I/O queues and tail latency.
- Evict useful OS page cache.
- Consume more temporary file space.
- Collide with repairs and rebalances.

Pick concurrency from **reclaim throughput, p99, errors, and backlog** curves—not simply CPU core counts.

### 10.3. Avoid heavy production operations without a plan

Major/force compactions, compact/vacuum runs, or massive index rebuilds consume heavy I/O and temp space. Before running one, confirm engine safety checks, backups, rollback plans, disk limits, and API impact. **Never trigger force compaction as a knee-jerk reaction to rising disk usage.**

## 11. Lifecycle observability dashboard

Plot three metric groups on the same timeline:

| Group | Metrics | Question answered |
| --- | --- | --- |
| **Storage** | live/obsolete/reusable/physical bytes, index/WAL, snapshot bytes | Where does the data sit? |
| **Maintenance** | compaction read/write bytes, pending queue, reclaim lag, repair progress | Is background work keeping up? |
| **Application** | offered/achieved RPS, p50/p95/p99, errors, timeouts, retries | How are users affected? |

Overlay **disk IOPS/throughput/latency/queues, CPU/RAM/GC, network, hottest node/shard**, and cost. One hot node filling up can break the cluster even while cluster-average disk usage looks low.

Exact metric names vary by version and exporter: Cassandra exposes compaction/SSTable/repair metrics; HBase exposes region/StoreFile/compaction; RocksDB exposes pending bytes and stalls; MongoDB exposes TTL/storage/index stats; Redis exposes `expired_keys`/`evicted_keys`/memory. Verify each counter's **units and scope** before computing ratios.

### 11.1. Correlation does not prove causation

~~~~text
Time             10:00    10:15    10:30    10:45
Compaction I/O    low      high     high     falling
Disk queue        low      high     high     moderate
Write API p99     45ms     190ms    260ms    90ms
~~~~

Co-moving curves are a strong signal, yet customer traffic may also have surged at 10:15. Always **compare against offered workload** or run controlled experiments to establish causality.

### 11.2. Forecasting time-to-full

\[
T_{\text{to-full}} \approx
\frac{B_{\text{usable free}}}{R_{\text{net physical growth}}}
\]

Meaningful only when net physical growth rate is **positive** over a representative window. Compaction frees files in steps while ingestion bursts; track headroom and load shifts instead of trusting naive linear extrapolation.

## 12. Testing reclamation and background impact

A 5-minute benchmark writing only fresh records **does not** represent 30-day retention. You need aged data, files across compaction levels, snapshots, and tombstones. Populate historical datasets via engine-supported APIs or tools; **never skew server clocks arbitrarily** just to trigger TTL fast, as that breaks replication and sibling services.

### 12.1. Five test phases

1. **Baseline:** stabilize workload; record normal p99, throughput, and background activity.
2. **Prepare obsolete data:** generate a known volume of aged/expired records.
3. **Reclaim phase:** sustain the same API load while cleanup/compaction runs.
4. **Post-reclaim:** observe reclaimed bytes, queues, and p99 after settling.
5. **Repeatability:** record versions, topology, indexes, replicas, disk types, consistency, and multi-run results.

### 12.2. Experiment matrix

| Scenario | Variable changed | What to measure |
| --- | --- | --- |
| Baseline | Normal reads/writes and maintenance | p99, background steady state |
| TTL wave | Many records expire close together | Cleanup peak, reclaim lag, API impact |
| Distributed TTL | Deadlines spread legitimately | Compare I/O peaks and tail latency |
| Sparse deletes | Delete 10% interleaved with live rows | Tombstones, bytes scanned, reclaim efficiency |
| Time partition | Drop whole units where engine supports | Cleanup cost, multi-bucket read cost |
| High churn | Frequent updates/deletes on same keys | WA, SSTables/indexes, p99 |
| Snapshot held | Snapshots pin input files | Reusable vs physically freed |
| Overlap | Compaction + repair + backups | CPU/I/O/network contention |
| Data growth | 1×, 5×, 10× dataset size | Queues, index pressure, headroom |
| Failure | Node/region loss in test env | Repair, recovery, correctness |

Example workload spec:

~~~~yaml
experiment: reclaim-background-impact
dataset:
  eventsPerDay: 50000000
  avgPayloadBytes: 1024
  retentionDays: 30
  replicationFactor: 3
  hotDeviceSharePercent: 20
workload:
  peakWritesPerSecond: 12000
  readsPerSecond: 24000
  queries:
    - point_lookup
    - latest_100_by_device
    - range_last_24h
    - range_last_30d
maintenance:
  scenarios:
    - baseline
    - expiration_wave
    - sparse_deletes
    - time_partition_if_supported
    - snapshot_held
    - repair_overlap
measure:
  - live_expired_reusable_physical_bytes
  - reclaimed_bytes_per_hour
  - reclaim_lag_p95_p99
  - background_read_write_bytes
  - pending_compaction_bytes
  - disk_IOPS_latency_queue
  - API_p50_p95_p99_errors
  - offered_vs_achieved_RPS
  - data_correctness_and_recovery
~~~~

This is a **specification template**, not a runnable benchmark config. Pick SLOs, engines/drivers, nodes, indexes, replicas, and metric exporters matching your real environment.

### 12.3. Illustrative results

| Scenario | Reclaimed | Background I/O | Write p99 | Read p99 | Backlog |
| --- | ---: | ---: | ---: | ---: | --- |
| Normal | 40 GiB/h | 300 GiB/h | 65 ms | 45 ms | Stable |
| Sparse row-by-row deletes | 25 GiB/h | 700 GiB/h | 170 ms | 140 ms | Growing |
| Eligible time-segment drop | 90 GiB/h | 180 GiB/h | 75 ms | 55 ms | Shrinking |
| Aggressive throttle | 12 GiB/h | 120 GiB/h | 55 ms | 50 ms | Growing fast |
| Higher concurrency | 80 GiB/h | 950 GiB/h | 310 ms | 260 ms | Shrinking |

**All figures are hypothetical.** Never pick aggressive throttling just for pretty p99 if backlogs keep growing; nor pick maximum concurrency if SLOs break. Good configurations satisfy **logical retention, sustainable reclamation, p99, headroom, replica safety, and total cost**.

## 13. Verifying correctness after cleanup

Tests must verify more than GiB numbers:

1. **Unexpired** data remains readable.
2. **Expired** data stops appearing on retention-governed read paths.
3. Deleted data does not resurrect when stale replicas rejoin.
4. Indexes/read models respect deletion status within freshness budgets.
5. Late-arriving data obeys defined `eventTime`/`ingestionTime` rules.
6. Snapshots/restores and repairs still meet RPO/RTO.
7. Counters/rollups never double-count removed data.
8. Batch cleanup and compaction never cause unmeasured API stalls.

A critical test:

~~~~text
Replica A receives DELETE event-42.
Replica B disconnects, still holding old event-42.
While B is offline, A runs compaction.
B reconnects and runs repair/sync.
~~~~

Outcomes must uphold the engine's tombstone/repair guarantees. Never run destructive fault simulations in production outside tightly controlled exercises.

### 13.1. Checking backups and restores

Restoring from an old snapshot can reintroduce previously deleted records. Verify whether deletion events must replay, new retention must reconcile, or expired rows must be blocked before reopening APIs. **RPO/RTO and data erasure policies** are separate contracts that must be tested together.

## 14. Runbook when TTL is enabled yet disk keeps growing

**Step 1 — Verify expiration settings:** Is TTL applied to the right records? Any seconds/milliseconds bug? Correct field type? Do updates clear TTL? Were historical records backfilled?

**Step 2 — Break down storage:** Measure live, expired, obsolete, reusable, physical, index, WAL, snapshot, and per-node skew. Never stop at total `disk used`.

**Step 3 — Find background bottlenecks:** Is pending compaction growing or shrinking? Compare cleanup throughput against incoming work, I/O queues, RAM/CPU/network, snapshot-pinned files, and lagging repairs.

**Step 4 — Mitigate safely:** Pause non-essential jobs, add disk headroom if needed, stagger maintenance schedules, tune throttles cautiously, and fix stuck repairs/backups/snapshots. Trigger force compact/rebuild only when costs and recovery paths are understood.

**Step 5 — Confirm:** Backlog stops growing under real load, disk growth returns to predictable bounds, p99 meets SLOs, zero valid data was lost, and backups/replicas stay healthy.

## 15. Misconceptions to avoid

1. **"`DELETE` succeeded means disk space is freed."** False: many engines only update logical state initially.
2. **"TTL expiration makes files vanish immediately."** No guarantee.
3. **"File size didn't shrink means nothing was cleaned."** Free extents may be reused internally.
4. **"Reclaiming 100 GiB only takes 100 GiB of I/O."** Compaction may read and rewrite far more live data.
5. **"Background compaction never affects APIs."** It contends for CPU, I/O, RAM, and network.
6. **"Disabling compaction keeps latency great forever."** Backlogs and write stalls eventually hit.
7. **"More compaction workers is always better."** Can saturate disks and spike p99.
8. **"Daily partitions mean daily droppable files."** Depends on the engine.
9. **"Purging tombstones early is always safer."** Risks resurrecting deleted data from lagging replicas.
10. **"Shortening retention lowers bills immediately."** Snapshots, internal file reuse, and billing rules introduce lag.
11. **"`Disk used (%)` is enough."** Track lag, backlogs, WA, headroom, and p99 too.
12. **"Steady average throughput means zero impact."** Tail latency and error rates can still degrade.
13. **"Midnight bulk deletes are always harmless."** Backups and repairs often overlap overnight.
14. **"Zero pending compaction means all copies are erased."** Backups and read models follow separate lifecycles.

## 16. Case study: IoT log platform

An IoT platform has:

- 100,000 devices generating **60 million events/day**.
- Average payload **0.8 KiB** before compression/indexes.
- Replication factor **3**, hot retention **14 days**.
- APIs reading **latest 100 events** and **24-hour history**.
- Target read p99 **under 150 ms**, write p99 **under 200 ms**.
- Peak traffic **3×** normal; 5% of events arrive up to 12 hours late.

After one week:

~~~~text
TTL is configured.
Expired document/row count rises.
Disk used: 72% -> 83%.
Compaction backlog climbs continuously.
Peak write p99: 90 ms -> 320 ms.
Daily snapshots retained for 14 copies.
~~~~

### Part A — Capacity

Calculate daily raw payload, 14-day total, and ×3 replicas. List omitted factors: compression, indexes, metadata, WALs, tombstones, snapshots, compaction temp space. Explain why **83% disk used** alone does not pinpoint where space is held.

### Part B — Reclamation pass cost

~~~~text
Compaction read:        750 GiB
Compaction write:       600 GiB
Actually reclaimed:     150 GiB
Duration:               3 hours
~~~~

Compute reclaim throughput, I/O cost/GiB reclaimed, and average I/O in MiB/s. **Hint:** `150/3` = **50 GiB/h**; `(750+600)/150` = **9 GiB I/O/GiB reclaimed**; `(1350×1024)/(3×3600)` ≈ **128 MiB/s**.

### Part C — Choosing a retention strategy

Compare per-record TTL, engine-supported time-segment drops, and keeping raw data 3 days + hourly rollups for 14 days. Analyze effects on 24-hour queries, late events, deadlines, indexes, backups, and reclamation cost.

### Part D — Backlogs

If **350 GiB/day** of maintenance work arrives while only **250 GiB/day** completes, how much does the backlog grow after 7 days? How do you make long-term cleanup keep pace while keeping p99 within SLO?

### Part E — Benchmarks

Design tests for baseline, TTL wave, sparse deletes, time partitions, snapshot-held, 3× bursts, and repair overlap. Report **reclaimed bytes, reclaim lag, background I/O, p99, headroom, backlog, and correctness** for each.

### Solution outline

Operations may need to adjust retention layout, cut sparse row deletes where the engine permits, expand headroom, stagger background schedules, and tighten snapshot lifecycles. Before changing anything, however, **measure actual reclamation mechanics and preserve repair/replica safety**. No single force compaction substitutes for a verifiable data-lifecycle plan.

**Conclusion:** In NoSQL, **logical expiration, physical deletion, internal space reuse, and billing reduction are distinct milestones**. To evaluate retention, measure **actual reclaimed capacity, reclaim lag, maintenance I/O/CPU, backlogs, headroom, and application p99** together. Sustainable operations require **long-term cleanup throughput matching expired data generation** without compromising correctness, recoverability, or SLOs.
