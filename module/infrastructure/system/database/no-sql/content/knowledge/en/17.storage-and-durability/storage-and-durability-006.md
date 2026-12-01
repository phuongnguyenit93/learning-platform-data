# Read Amplification, Write Amplification, and Space Amplification

When an application writes a 1 KiB document to a NoSQL database, the storage engine may also write a **WAL/commit log**, flush data to files, update indexes, and rewrite records during **compaction**. When reading a 1 KiB item, the engine may inspect multiple index blocks or SSTables. Similarly, 100 GiB of business data does not occupy only 100 GiB: the system also needs metadata, indexes, old versions, tombstones, logs, and replicas.

These three phenomena are known as:

- **Read amplification (RA):** how much read work at a lower layer is triggered by a logical operation or logical read volume.
- **Write amplification (WA):** how many bytes or write operations at the storage layer are generated per unit of logical data written.
- **Space amplification (SA):** how much physical storage space is required to retain live logical data.

This is a foundational topic in **storage and durability**, especially for NoSQL engines using **Log-Structured Merge Trees (LSM-trees)**, while also applying to **B-trees/B+trees**, MVCC, copy-on-write, secondary indexes, distributed databases, and in-memory stores.

**Important note:** these three terms do not share one standardized formula and scope across all products. Before comparing numbers, define the numerator, denominator, units, measurement window, and layer included. Ratios at the storage engine, SSD, and cloud billing layers may sound similar yet cannot be compared directly.

## 1. How Does One Logical Request Generate Physical Work?

Suppose an API exposes two operations:

```text
PUT /orders/O-1001:
    Payload = 1 KiB

GET /orders/O-1001:
    Response = 1 KiB
```

An LSM-style engine may process them as:

```mermaid
flowchart TD
    W[PUT one record] --> WAL[WAL or commit log]
    W --> MEM[Memtable in RAM]
    MEM -->|Flush| S0[New SSTable]
    S0 -->|Compaction| S1[Sorted and merged SSTable]
    R[GET one record] --> C[Check memtable and cache]
    C --> F[Bloom filter and file indexes]
    F --> D[Read data blocks from SSTables]
    D --> M[Reconcile versions and tombstones]
    M --> O[Return logical record]
```

These steps do not all happen synchronously during the request: compaction typically runs in the background; cached blocks may avoid SSD I/O; the WAL follows `fsync`/group-commit policies; and not every NoSQL system uses an LSM-tree.

### Three Measurement Layers That Must Not Be Mixed

| Layer | Examples | What is being measured? |
| --- | --- | --- |
| **Application/API** | PUT/GET a payload | Logical bytes and operation counts |
| **Storage engine/filesystem** | WAL, flush, index, compaction | Bytes read/written and page/block I/O |
| **Device/cluster** | NAND flash, replicas, network, snapshots | Physical writes, replicated storage, cost |

For example, extra writes from **compaction** belong to engine WA; SSDs also perform garbage collection and wear leveling, producing a separate **device WA**. Replica network traffic and backup capacity belong to the cluster or system tier.

## 2. Defining Read Amplification

One byte-level definition:

\[
RA_{\text{bytes}} =
\frac{\text{Bytes read at the chosen storage layer}}
{\text{Useful logical data bytes read or returned}}
\]

If a query returns 4 KiB of useful data while storage must read 64 KiB in total:

\[
RA_{\text{bytes}} = \frac{64}{4} = 16
\]

The result is **16x**, under this definition and scope.

It can also be measured in **I/O operations**, for example:

```text
One point lookup:
    read 2 index blocks
    read 1 data block

Read I/O operations per lookup = 3
```

These two measures use different units. **Three I/Os does not mean three bytes read per result byte.** One 256 KiB read differs from many 4 KiB reads in latency, queueing, and SSD efficiency.

### Read Amplification Has Two Layers

1. **Query-level:** the engine inspects far more index entries or documents than results returned.
2. **Storage-level:** to return one record, the engine inspects multiple files, blocks, or versions.

For example, a query returning 20 orders:

```text
nReturned:           20
totalKeysExamined:  60,000
totalDocsExamined:   8,000
```

The ratio **60,000/20 = 3,000 index entries per returned result** is a useful access-path metric. Yet it is **not byte-level RA**, because index entries and documents do not have the same size.

## 3. Read Amplification in an LSM-Tree

An LSM-tree keeps recent updates in a memtable and flushes them into SSTables. A key may have a newer version in a more recent SSTable and older versions in deeper levels.

```text
Memtable:      no K
L0 - File A:   might have K
L0 - File B:   might have K
L1 - File C:   no K
L2 - File D:   K = valid latest value
```

The engine must resolve which version is active and whether a newer tombstone exists. On a **negative lookup** (a non-existent key), the engine must gather enough proof to conclude the key is absent.

Factors involved:

- Number of **SSTables/files** that could hold the key.
- Whether key ranges **overlap**.
- Whether **Bloom filters** eliminate files guaranteed not to contain the key.
- Whether index and data blocks sit in **cache**.
- Whether there are many **updates/tombstones** for the same key.
- Whether the query is a point lookup or a range scan.
- Whether multiple replicas/shards participate in the read path.

The same engine can exhibit low RA for cached lookups and high RA for unindexed scans.

## 4. Bloom Filters and Negative Lookups

A **Bloom filter** is a probabilistic structure that tests whether a key **might** belong to a set.

- A **negative** result from a valid Bloom filter means the key is not in the represented set.
- A **positive** result only says the key might exist, because **false positives** can occur.

Suppose a key is missing across ten SSTables. If filters eliminate nine of them, the engine avoids many block reads. In exchange, filters consume RAM or metadata and cost CPU to build.

| Policy | Effect on RA | Other costs |
| --- | --- | --- |
| Few or no Bloom filters | More files must be checked | Less filter memory |
| Low false-positive filter | Fewer wasted I/Os on lookup | More bits/index memory needed |
| Good index caching | Reduces SSD I/O | Consumes RAM |
| Compaction reducing file count | Fewer candidate files to check | Can raise WA |
| Replacing scan with exact-key lookup | Fewer candidates at query layer | May require new index/read model |

Never crank up Bloom filters and assume every query improves: large range scans and non-key attribute filters behave differently from point lookups.

## 5. Defining Write Amplification

A common calculation:

\[
WA_{\text{engine}} =
\frac{\text{Total bytes written to storage by engine in period}}
{\text{Total logical bytes written by application in same period}}
\]

If the application sends **100 GiB of logical writes** and the engine produces **500 GiB of host writes**, including WAL, flushes, compaction, and scoped auxiliary writes:

\[
WA_{\text{engine}} = \frac{500}{100} = 5
\]

### Example Writing One 1 KiB Record

| Step | Assumed bytes written |
| --- | ---: |
| WAL | 1 KiB |
| Flush to SSTable | 1 KiB |
| First compaction rewrite | 1 KiB |
| Second compaction rewrite | 1 KiB |
| Third compaction rewrite | 1 KiB |
| **Total** | **5 KiB** |

The ratio is **5 KiB / 1 KiB = 5**. This is an illustrative model, **not a fixed write multiplier for all NoSQL systems**. Real numbers depend on compression, memtable behavior, indexes, deleted records, file formats, batching, and compaction strategy.

### Why Is the Same Data Rewritten?

LSM engines create **immutable SSTables**; to merge files and bound version counts, compaction reads multiple SSTables and **writes new outputs**. Live records can be copied across multiple compaction passes over their lifetime.

Compacting more aggressively can shrink the number of files reads must inspect, yet increase bytes rewritten.

## 6. Distinguishing Byte WA, Write Fan-Out, and SSD WA

One order update can trigger:

```text
1. Update source order
2. Update secondary index
3. Update status-lookup table entry
4. Emit event to outbox
5. Update revenue summary table
```

Those are **five logical write effects** across multiple structures, which does not automatically mean **engine WA = 5**. Each effect has its own payload size, and each storage engine adds its own WAL/compaction writes.

| Metric | Denominator | Numerator |
| --- | --- | --- |
| **Engine byte WA** | Logical bytes written | Engine/filesystem bytes written |
| **Write operation fan-out** | Business write operations | Storage write operations across structures |
| **Device/NAND WA** | Host writes to SSD | Actual NAND bytes written |
| **Cluster write multiplier** | Source logical writes | Writes across replicas/read models per scope |

If engine WA = 4 and SSD device WA = 1.5 across the **exact same stream, time window, and compatible units**, NAND writes may reach roughly six times logical bytes. Never multiply two ratios measured under incompatible scopes.

## 7. Defining Space Amplification

One measurement:

\[
SA_{\text{engine}} =
\frac{\text{Storage space occupied by engine}}
{\text{Live logical data size}}
\]

Suppose:

```text
Live logical data:       100 GiB
Data files and old vers: 125 GiB
Indexes:                  25 GiB
WAL/metadata:              5 GiB

Total engine storage:    155 GiB
```

When logical data and file sizes are measured on consistent representations, the ratio is **155/100 = 1.55x**.

However, if **100 GiB of uncompressed logical data** compresses down to **35 GiB of compressed data**, total engine storage may fall below 100 GiB, making SA under this formula less than 1. That does not mean the engine has zero overhead—numerator and denominator use different representations.

### Define the Scope Explicitly

- Are live bytes measured **uncompressed** or compressed?
- Does the numerator include **indexes, WAL, tombstones, MVCC history**?
- Does it include **temporary compaction outputs** and preallocated free space?
- Are **snapshots and backups** inside or outside scope?
- Does it count one replica or all replicas?
- Does it include all auxiliary tables and application search indexes or just one engine?
- Does it measure **disk used** or cloud-billed provisioned storage?

Never compare SA of a self-hosted database against cloud storage billing if their replica scopes differ.

## 8. How Do the Three Amplifications Trade Off?

```text
Aggressive compaction:
    fewer files and old versions
    -> RA tends to decrease;
    -> SA can decrease after cleanup;
    -> WA tends to increase from rewriting data.

Less aggressive compaction:
    fewer immediate rewrites
    -> WA may decrease short term;
    -> more SSTables/versions accumulate
    -> RA and SA can increase.
```

| Decision | RA | WA | SA |
| --- | --- | --- | --- |
| More aggressive compaction | Can decrease | Can increase | Can decrease, though temp peak space rises |
| Keep more unmerged files | Can increase | Can decrease short term | Can increase |
| Add index for primary query | Query RA can decrease | Increases for index maintenance | Increases |
| Drop truly unused index | Dependent queries would slow | Decreases | Decreases |
| Increase cache | SSD RA usually drops | Not necessarily changed | Increases RAM |
| Better compression | Disk bytes read can drop | Disk bytes written can drop | Usually shrinks disk, raises CPU |
| Higher replication factor | Depends on read routing | Cluster writes increase | Cluster storage increases |

These tendencies are **not rigid laws**. Changing one layer can ripple into others.

## 9. LSM-Tree: WAL, Memtable, SSTable, and Compaction

General LSM write/read flow:

```mermaid
flowchart TD
    A[Client PUT] --> W[WAL / commit log]
    A --> M[Memtable]
    M -->|Flush| L0[L0 SSTables]
    L0 -->|Compaction| L1[L1 SSTables]
    L1 -->|Compaction| L2[L2 SSTables]
    R[Client GET] --> M
    R --> C[Block cache / Bloom]
    C --> L0
    C --> L1
    C --> L2
```

**Potential strengths:**

- Writes are absorbed in RAM and flushed in sequential I/O batches.
- Suited to high-ingest workloads.
- Supports block compression, Bloom filters, and key-range optimizations.

**Trade-offs:**

- WA from compaction rewriting live data.
- RA when consulting multiple SSTables/versions.
- SA from stale files, tombstones, and temp outputs.
- Compaction competes with queries for CPU, RAM, and IOPS.
- If compaction falls behind ingest, write stalls can occur.

LSM does not mean every `GET` is slow. Point lookups with a good key, effective filters, and cached blocks can be very fast.

## 10. Size-Tiered and Leveled Compaction

Two common LSM strategies:

**Size-tiered compaction (tiering):** merges files of similar sizes per policy. It can reduce rewrites in some write-heavy workloads while leaving multiple files with overlapping key ranges.

**Leveled compaction (leveling):** organizes data into target-sized levels; in deeper levels, files are arranged to minimize key-range overlap. Point lookups typically touch fewer files and space overhead is tighter, at the cost of rewriting data more often.

| Trade-off aspect | Size-tiered (tendency) | Leveled (tendency) |
| --- | --- | --- |
| WA | Can be lower | Can be higher |
| Point lookup RA | May check more files | Often fewer candidate files in deeper levels |
| SA | Can spike awaiting merges | Usually better bounded |
| Write-heavy | Worth evaluating | Check I/O budget carefully |
| Read-heavy | Needs strong filters/cache | Worth evaluating |
| Backlog | Can cause large compaction spikes | Can cause sustained rewrite pressure |

**Never infer exact ratios from an algorithm's name.** Fan-out, level count, file sizing, Bloom configuration, compression, and data distribution all matter. **L0** can still accumulate overlapping files even under leveling.

## 11. Time-Window Compaction for Time Series

In time-ordered event systems, many records share similar TTLs:

```text
Nov 12 -> Window A
Nov 13 -> Window B
Nov 14 -> Window C

Daily retention:
    Expired windows meeting safety conditions
    can be dropped per engine rules.
```

**Time-window compaction** works well when data arrives roughly in order, older records are rarely updated, and TTLs are uniform. If long-lived records mix with expiring ones, whole-file drops fail. Heavy late backfills, updates to old data, or varying TTLs erode its advantage.

For Cassandra/ScyllaDB, verify version-specific behavior and guidelines for strategies like TWCS. Never shorten TTL just to see disk shrink if business retention forbids it.

## 12. B-Trees/B+Trees Also Have Amplification

B-tree/B+tree engines access data via pages:

```text
Root page
  |
  +-- Internal page
        |
        +-- Leaf page containing key K
```

A point lookup may touch a few pages; root/internal pages are typically cached. Updating one field can trigger WAL writes, page updates, page splits, or multiple secondary index updates. MVCC/copy-on-write can retain older versions and write additional pages.

- **RA:** reading index pages, fetching source data, scanning leaf pages.
- **WA:** WAL, page updates, page splits, secondary index maintenance.
- **SA:** page fragmentation, free space, MVCC versions, indexes, and snapshots.

You cannot conclude **B-trees have no WA** or **LSM always reads worse than B-tree**. Measure both under identical workloads and durability guarantees.

## 13. Tombstones, TTL, and Stale Data

In an LSM engine, deleting a key may write a tombstone:

```text
L0: K = TOMBSTONE, newer version
L1: K = old value
L2: K = older value
```

On read, the engine resolves the latest valid state. Compaction can only discard old values and tombstones when safety conditions are satisfied.

Impacts:

- **RA:** may read metadata/files just to learn a key was deleted.
- **WA:** `DELETE` and compaction generate extra writes.
- **SA:** old values and tombstones occupy space until reclaimed.
- **Correctness:** tombstones prevent stale copies from resurfacing.

### Stale Replicas and Resurrection

In Cassandra, an offline replica can miss a `DELETE`. If other replicas purge the tombstone before repair propagates the deletion, the old value risks **reappearing** when the node returns.

`gc_grace_seconds`, anti-entropy repair, and compaction must be operated together coherently. **Never lower tombstone grace arbitrarily** just to improve SA; storage optimization must never violate deletion semantics.

## 14. MVCC and Snapshots Retain Space for Correctness

**Multi-Version Concurrency Control (MVCC)** lets transactions and queries read consistent snapshots:

```text
K = v1 at T1
K = v2 at T2
K = v3 at T3

Snapshot S from T1 still needs v1
while current requests read v3.
```

To keep snapshot S valid, the engine cannot yet discard `v1`. Old data raises SA, yet it is not garbage to purge unconditionally.

Other causes of space retention:

- Long-running read transactions.
- Backup snapshots pinning pages/files.
- Stalled replication checkpoints.
- CDC consumers still reading older logs.
- Document versions required for rollback or historical reads.

Optimizing SA must respect **isolation, snapshot semantics, and durability**.

## 15. WAL / Commit Log and Durability

A hypothetical write cycle:

```text
Client PUT
    -> append WAL/commit log
    -> update memtable
    -> ACK per durability policy
    -> flush SSTable later
    -> free old logs when safe
```

The WAL adds writes and space, yet serves as the crash recovery mechanism in that engine model. Disabling `fsync` or skipping the WAL in a benchmark speeds up numbers while **altering the durability commitment**.

| Concept | Question |
| --- | --- |
| **Write ACK** | When does the server return success? |
| **Durable commit** | After a crash, are ACKed writes guaranteed to survive? |
| **Replication acknowledgment** | How many copies confirm? |
| **Checkpoint/flush** | When can WAL segments be reclaimed? |
| **RPO/RTO** | What are the guaranteed max data loss and recovery time? |

A WA comparison is only fair when both configurations share the same durability, replication, and failure semantics.

## 16. Secondary Indexes and Denormalization Increase Fan-Out

Suppose one order appears in three access paths:

```text
orders_by_id
orders_by_customer
orders_by_store_status
```

Transitioning an order `PENDING → PAID` may require:

```text
1. Update source order
2. Update customer history
3. Delete PENDING entry
4. Insert PAID entry
5. Update revenue summary table
```

Those are five logical writes across structures. If maintained internally by the database, index work happens inside the engine; if maintained by the application, you must handle idempotency, transactions/outbox, and recovery.

Trade-offs:

- Faster reads by customer/status, lower query RA.
- More writes, higher fan-out and system-wide WA.
- Auxiliary tables/indexes consume extra SA.
- Deletes and updates must synchronize every copy.
- Updating a hot key can hit contention.

Never optimize one query by adding multiple projections without accounting for total write and operational costs.

## 17. Wrong Access Paths Can Dwarf Storage-Engine RA

Suppose a collection holds 10 million orders and the API needs:

```text
tenantId = T1
storeId = S12
status = PENDING
sort createdAt DESC
limit 20
```

If only `status` is indexed, the engine may scan huge numbers of orders from other stores before finding 20 matches.

A candidate MongoDB index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  storeId: 1,
  status: 1,
  createdAt: -1,
  orderId: -1
});
```

When access patterns and data distribution fit, this index locates `tenant/store/status` and walks in time order. Cutting **`totalKeysExamined` / `totalDocsExamined`** can matter far more than tweaking storage-engine Bloom filters.

However, the new index adds write and storage overhead. Measure **status update speed** and total indexes on the collection, not only GET p95.

## 18. Compression Shrinks Bytes at the Cost of CPU

A logical 64 KiB block might compress to 16 KiB for suitable data. Then:

- Disk reads and writes can drop.
- File size shrinks.
- Cache efficiency may improve depending on whether caches hold compressed or uncompressed blocks.
- Encode/decode CPU increases.
- Small updates may cause the engine to reprocess blocks per internal design.

Reports should separate:

```text
logical_uncompressed_bytes
compressed_data_file_bytes
physical_host_bytes_read
physical_host_bytes_written
compression_cpu_time
decompression_cpu_time
cache_hit_ratio
```

The algorithm with the highest compression ratio is not automatically best when CPU is saturated or p99 latency is too high.

## 19. Caches and Read Amplification

A block cache or OS page cache can satisfy many lookups without hitting SSD. Then **physical SSD RA drops**, while CPU, memory access, and index traversal still carry cost.

```text
Query A:
    1,000 index/cache operations
    0 SSD reads

Query B:
    1 SSD read of 64 KiB
    fewer CPU operations
```

Looking only at SSD bytes makes A look better; looking only at CPU may favor B. Evaluate **latency, CPU, cache misses, and disk I/O** together.

Benchmarks should cover:

- **Warm cache:** hot working set in RAM.
- **Cold cache:** post-restart/failover.
- **Cache pressure:** working set exceeds RAM.
- **Write churn:** updates causing continuous invalidation/eviction.
- **Negative lookups:** non-existent keys.

Never extrapolate long-term I/O under 10× data growth from a brief warm-cache run.

## 20. Replication Changes the Scope of WA and SA

Suppose 100 GiB of logical data has three replicas, each consuming 150 GiB including overhead under an assumed measurement.

```text
Logical data:              100 GiB
One replica:               150 GiB
Three replicas:            450 GiB
```

Two ratios:

\[
SA_{\text{replica}} = \frac{150}{100} = 1.5
\]

\[
SA_{\text{cluster}} = \frac{450}{100} = 4.5
\]

Both can be valid **under different scopes**. In a real sharded cluster, not every node holds the whole dataset, so calculate replica totals and partition ownership accurately.

The same applies to WA:

- Engine WA on **one replica** excludes writes on other replicas.
- Cluster write multiplier may include writes to all replicas and read models.
- Consistency level governs how many ACKs are awaited; it does not determine final total stored replicas.
- Backups and cross-region replication add costs outside single-engine scope.

Never compare a per-replica ratio against a cluster-wide ratio without explicit labels.

## 21. Redis: Memory Amplification and Persistence

Redis typically keeps data in RAM, so it has no LSM-style SSTable read amplification for standard in-memory operations. Yet it still has:

- Per-key metadata and internal data structure overhead.
- Memory allocator fragmentation.
- Auxiliary sets/sorted sets for query support.
- AOF appends/rewrites and RDB snapshots per configuration.
- Replication traffic and snapshot copy-on-write overhead.
- Cache misses triggering reloads from the source database.

A key carrying a 20-byte payload **does not necessarily consume only 20 bytes of RAM**. You may measure **memory used / logical payload**, provided you label it **memory amplification** rather than confusing it with Cassandra disk SA.

If Redis is a regenerable cache, its persistence policy differs from Redis storing recoverable business state. When comparing costs, state RPO and RTO explicitly.

## 22. MongoDB, Cassandra, and DynamoDB Measure Differently

### MongoDB

A deployment using a storage engine like WiredTiger has page caches, compression, journaling, indexes, and checkpoints per configuration. Inspect:

- Explain plans: **`keysExamined`, `docsExamined`, `FETCH`, `SORT`**.
- WiredTiger cache, dirty pages, eviction, and I/O.
- Data/index size, compression, and fragmentation.
- Index count, update-heavy workloads, and replication.
- Read/write latency under real transactions and write concern.

**Do not describe MongoDB as an LSM SSTable engine** just because both are NoSQL.

### Cassandra / ScyllaDB

For wide-column LSM engines, key metrics include:

- SSTables consulted per read.
- Bloom false positives and block/cache hit rates.
- SSTable sizes by table/level.
- Pending compaction tasks and bytes read/written.
- Tombstones, TTLs, partition sizes, and repair health.
- Commit log, memtable flushes, and disk throughput.
- p95/p99 while compaction runs alongside user traffic.

Compaction strategy must align with workload and data lifecycle. Giant partitions or queries missing the partition key can cause worse RA than any Bloom or compaction issue.

### DynamoDB

DynamoDB is a managed service; internal engine and SSD details are not exposed like a RocksDB instance. Evaluate via published metrics:

- Consumed read/write capacity or billing units per table mode.
- Request latency, throttling, and hot partitions.
- Item size, PK/SK, GSIs, `FilterExpression`, and scanned item counts.
- Index projection and replication costs.
- Backups/PITR, TTL, and Streams per service contract.

**Never treat WCU/RCU as a direct count of internal NAND bytes written or read.** Capacity units are not device WA/RA.

## 23. Compaction Backlogs and Tail Latency

If ingest outpaces compaction capacity:

```text
Write rate rises
    -> rapid memtable flushes
    -> L0 SSTables pile up
    -> compaction backlog grows
    -> lookups inspect more files
    -> disk/CPU contention
    -> write stalls or p99 read latency rises
```

This shows why tuning solely to reduce immediate WA can push **RA, SA, and tail latency** upward over time.

Monitor:

1. Pending compaction jobs/bytes.
2. Ingest rate vs. compaction throughput.
3. L0 and per-level file counts.
4. Free disk and peak compaction headroom.
5. Read/write p95/p99 during background I/O.
6. Write stall counts and durations.
7. Restart recovery time when carrying a backlog.

A healthy system needs compaction that **keeps pace with sustained workloads**, not one that survives a short burst only to stall for hours.

## 24. Peak Space Can Spike During Compaction

While merging SSTables, input files may remain on disk until output files are written and safe to swap in.

```text
Before compaction:
    80 GiB input

During compaction:
    80 GiB input retained
    60 GiB output being written
    illustrative peak total = 140 GiB

After safely deleting inputs:
    approx. 60 GiB output remains
```

These numbers are hypothetical; file deletion rules and ordering depend on the engine.

Therefore distinguish:

- **Steady-state SA:** storage at equilibrium.
- **Peak SA:** maximum storage during compaction, repair, backup, restore, or index builds.
- **Disk headroom:** free space reserved so background tasks and recovery can complete.

If the disk is nearly full, compaction may lack space to shrink disk usage. Never plan capacity at 100% disk utilization hoping the engine will clean up automatically.

## 25. Measure WA Over the Right Time Window

A common measurement error:

```text
10:00–10:05:
    10 GiB logical writes, memtables not yet flushed
    engine bytes written looks artificially low.

10:05–10:10:
    zero new writes
    compaction still writes 30 GiB.
```

Computing WA per 5-minute window makes the first window look artificially great and divides by near-zero in the second. Measure over a **long enough window after warm-up near steady state**, or attribute costs to a data cohort.

Define the measurement:

```text
logicalWriteBytes:
    counted by payload, full record, or field delta?

engineHostWrites:
    includes which of WAL, flush, compaction, indexes, metadata?

window:
    how long, and has backlog drained?

compression:
    denominator before or after compression?

replication:
    single node, whole cluster, or including read models?
```

If taking WA from an engine-specific metric, use the vendor's exact definition rather than reusing the label for a different ratio.

## 26. Measuring RA and SA Alongside Query Metrics

### Read

```text
RA_bytes = physicalStorageReadBytes / logicalReadBytes
```

If a response is just `COUNT=1` while the engine scans gigabytes, dividing by response bytes produces an astronomical ratio. Also report:

```text
keysExamined / nReturned
docsExamined / nReturned
blocksRead / lookup
SSTablesConsulted / lookup
cacheMissRate
```

Supplementary metrics help pinpoint root causes rather than merely stating extra reading occurred.

### Space

```text
liveLogicalBytes
compressedDataFilesBytes
indexFilesBytes
walBytes
oldVersionsBytes
tombstoneBytes
temporaryCompactionBytes
snapshotBytes
clusterReplicaBytes
```

Multiple ratios can be published:

```text
SA_engine  = engineOccupiedBytes / liveLogicalBytes
SA_cluster = clusterOccupiedBytes / liveLogicalBytes
```

When compression is heavy, explain why the ratio can fall below 1. Never compare two products if their index or snapshot scopes differ.

## 27. Complete RA, WA, SA Calculation Example

A NoSQL service has these hypothetical numbers:

```text
During period:
    Logical writes:           100 GiB
    WAL writes:               100 GiB
    Initial flushed files:     80 GiB
    Compaction rewrites:      220 GiB
    Index/metadata writes:     50 GiB
    Total engine writes:      450 GiB

    Logical read payload:      20 GiB
    Physical SSD reads:       120 GiB

At measurement snapshot:
    Live logical data:        200 GiB (uncompressed)
    Data files:               130 GiB (compressed, incl. old versions)
    Secondary indexes:         30 GiB
    WAL/metadata:              10 GiB
    Compaction temp files:     20 GiB
    Total engine storage:     190 GiB
```

With scope clearly defined:

\[
WA_{\text{engine}} = \frac{450}{100} = 4.5
\]

\[
RA_{\text{disk}} = \frac{120}{20} = 6
\]

\[
SA_{\text{engine}} = \frac{190}{200} = 0.95
\]

**SA = 0.95 does not deny index or tombstone overhead**: the denominator is uncompressed logical data, whereas the numerator consists of compressed files. That is why units and scope must accompany every number.

These numbers are illustrative only, **not a real product benchmark**.

## 28. Workload Determines the Right Trade-Off

### High-Intensity Log / Time-Series Ingest

```text
90% inserts
8% recent range scans
2% point lookups
TTL: 30 days
```

Priorities: WAL/flush throughput, compaction WA, partition/time buckets, TTL, and lifecycle file cleanup. Time-window compaction can fit well when late writes are rare and TTLs are uniform.

### Ultra-Low-p99 Point Lookups

```text
95% GET by ID
5% updates
Dataset larger than RAM
```

Priorities: Bloom filters, caches, SSTable/level counts, negative lookups, and cold-cache p99. More compaction may be justified when reads dominate.

### Hot Counters and Heavy Updates

```text
Many requests hitting the same key
Read-modify-write and index updates
```

Priorities: atomic updates, contention, MVCC history, WAL, index fan-out, replica write latency, and load distribution. Never shard an important counter if doing so breaks invariants.

### Multi-Filter Dashboards / Analytics

```text
COUNT/SUM by tenant, day, category
Multi-year data growth
```

Priorities: scan-induced query RA, compound indexes, precomputed aggregates, and search/analytics stores. Read models lower read cost while adding write and space overhead; plan freshness and idempotency.

**No compaction, cache, or index policy is optimal for every workload.**

## 29. Benchmarks Must Cover a Full Data Lifecycle

A short test can miss:

- Memtables not yet flushed.
- Compaction not yet triggered.
- Dataset still fitting in RAM.
- Lack of update/delete tombstones.
- Indexes not yet grown large.
- Uncheckpointed WAL.
- Replicas/read models not yet caught up.
- Dataset lacking deep SSTable levels.

Test plan:

| Phase | What to observe |
| --- | --- |
| Dataset load | Data/index size, bytes written |
| Warm-up | Cache hits, compaction starting |
| Steady-state mixed load | RA/WA/SA, throughput, p95/p99 |
| Update/delete churn | Old versions, tombstones, SA |
| Traffic peak | Backpressure, write stalls |
| Cold restart | Cache misses and read p99 |
| Failure/repair | Durability and replica convergence |
| Post-load settle | Compaction backlog and space reclamation |

Also verify **correctness**: do contract-ACKed writes survive crashes? Do deleted records stay gone after repair? A configuration with low WA that violates durability is not a valid optimization.

## 30. Recommended Operational Metrics

```text
# Read
read_latency_p50_p95_p99
physical_bytes_read
read_iops
cache_hit_rate
bloom_false_positive_rate
sstables_per_read
index_keys_examined
documents_examined

# Write
logical_write_bytes
engine_host_write_bytes
wal_bytes_written
memtable_flush_bytes
compaction_bytes_read
compaction_bytes_written
compaction_pending_bytes
write_stalls
write_latency_p95_p99

# Space
live_logical_bytes
data_file_bytes
index_file_bytes
wal_bytes
tombstone_count_and_age
snapshot_bytes
temporary_compaction_bytes
disk_free_bytes

# Cluster
replication_network_bytes
per_node_disk_io
hot_partition_latency
replica_lag
repair_backlog
```

Actual metric names vary by product. If an engine does not expose exact bytes, report the number as a **proxy/estimate** rather than attributing host I/O counter precision to it.

## 31. Common Interpretation Mistakes

**"Low WA during initial ingest means the system is optimal."** Compaction may kick in later; measure long term.

**"Compaction increases WA, so disable it."** RA and SA can climb, L0 files pile up, and write stalls appear.

**"Lowering tombstone grace saves disk harmlessly."** Deleted data can resurrect when stale replicas return.

**"RA=0 because SSD reads=0."** Cache hides disk I/O, yet CPU and index work still happen.

**"KeysExamined/Returned equals byte RA."** That is an entry-count query metric, not read bytes.

**"SA under 1 means zero overhead."** That can result from compression and denominator choice.

**"Replication factor 3 multiplies engine WA by three."** Clarify whether engine WA is measured per replica or cluster-wide.

**"DynamoDB WCUs show NAND bytes written."** Those are service/billing units, not device WA.

**"B-trees have zero write amplification."** WAL, page splits, MVCC, and indexes all generate extra writes.

**"Expired TTL means data vanishes physically right away."** Cleanup and compaction follow their own schedule and rules.

**"Adding indexes always makes the system faster."** It reduces query RA while increasing WA, SA, and cache pressure.

**"p50 latency is enough to pick settings."** Compaction backlogs and cold caches show up clearly at p95/p99.

## 32. Practice Exercises

A hypothetical cluster shows:

```text
Logical writes/day:        80 GiB
Engine host writes/day:   360 GiB
Logical reads/day:         40 GiB
SSD reads/day:            200 GiB

Live logical data:        100 GiB
Compressed data files:     65 GiB
Secondary indexes:         20 GiB
WAL/metadata:               5 GiB
Compaction temp:           15 GiB
```

### Exercise 1 — Compute Amplification

\[
WA = \frac{360}{80} = 4.5
\]

\[
RA = \frac{200}{40} = 5
\]

\[
SA = \frac{65+20+5+15}{100} = 1.05
\]

Explain why you must explicitly note that live logical bytes are uncompressed while data files are compressed.

### Exercise 2 — Adding a Compound Index

An index reduces **`keysExamined` from 80,000 down to 100** on an important query, yet consumes 15 GiB and adds 30 GiB/day of host writes.

Analyze query QPS, read SLO, update frequency, storage budget, write budget, and whether a cheaper index exists. Never decide based on one faster query alone.

### Exercise 3 — Compaction Backlog

During a traffic surge, L0 files grow and GET p99 climbs. Outline how to inspect pending compaction, disk bandwidth, file count, Bloom hits, cache hits, write stalls, and peak disk space. How would switching compaction strategies shift RA, WA, and SA?

### Exercise 4 — TTL and Deletes

One million records pass TTL yet disk usage does not drop immediately. Explain tombstones, compaction cleanup conditions, and resurrection risks if a replica stays offline too long.

### Exercise 5 — Benchmark

Design a test with a dataset larger than RAM, cold/warm caches, inserts/updates/deletes, negative lookups, active compaction, a hot tenant, and failover. Specify metrics and how to verify RPO/RTO.

## 33. Controlled Optimization Workflow

```mermaid
flowchart TD
    A[Latency, disk, or I/O rises] --> B[Identify layer: query, engine, device]
    B --> C[Define RA, WA, SA and measurement scope]
    C --> D{Primary symptom}
    D -->|Read| E[Query plan, cache, Bloom, SSTables]
    D -->|Write| F[WAL, index fan-out, compaction]
    D -->|Space| G[Compression, tombstones, snapshots]
    E --> H[Propose small change]
    F --> H
    G --> H
    H --> I[Benchmark and fault injection]
    I --> J{Meets SLO, durability, correctness?}
    J -->|No| K[Rollback or adjust]
    K --> H
    J -->|Yes| L[Roll out with monitoring and headroom]
```

A practical workflow:

1. Identify whether the primary pain is **read latency, write stalls, disk usage, or cloud cost**.
2. Pick the right denominator and layer; never confuse query RA with byte RA.
3. Check **partition keys, indexes, and queries** before changing storage tuning.
4. Inspect cache, SSTable counts, compaction backlog, tombstones, and snapshots.
5. Inspect index/read-model fan-out and replication.
6. Hold durability, retention, and consistency constant when comparing benchmarks.
7. Change one variable at a time: index, compaction, compression, cache, or data model.
8. Measure on a representative workload long enough for compaction to run.
9. Test cold restarts, failovers, repairs, and deletion correctness.
10. Roll out only when p95/p99, cost, and headroom all meet targets.

## Conclusion

**Read amplification**, **write amplification**, and **space amplification** explain why physical NoSQL costs differ from the bytes and operation counts visible at the API layer. RA reflects extra read work; WA reflects rewritten or multiplied writes; SA reflects total storage needed to keep live data accessible.

In **LSM-trees**, WAL, memtables, SSTables, and compaction create explicit trade-offs. In **B-trees/MVCC**, page updates, WAL, indexes, fragmentation, and versioning produce different amplification shapes. Bloom filters, caches, compression, secondary indexes, replication, TTLs, and tombstones all shift these ratios—yet **storage optimization must never lose ACKed data or break deletion semantics**.

The reliable approach is to **define units and scope clearly, profile the workload, measure at the right layer, inspect query plans and compaction, and select trade-offs that simultaneously satisfy correctness, durability, p95/p99, and operational cost**.
