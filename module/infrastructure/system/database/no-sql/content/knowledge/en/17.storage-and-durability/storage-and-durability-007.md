# Compaction, Garbage Collection, and Background Load Impact

A NoSQL cluster can successfully ingest tens of thousands of events per second, yet after a few days begin exhibiting puzzling symptoms: data file counts climb, disk usage fails to drop after TTL expiration, write API p99 suddenly spikes, some reads scan huge numbers of stale versions, or the system actively throttles writes even while CPU has headroom. The root cause often lies not in the query itself, but in **background storage work**.

Two crucial concepts in the **Storage and Durability** chapter of **NoSQL Databases** are:

- **Compaction:** reorganizing stored data, typically by merging files or data versions to improve read performance, reduce duplicate/stale records, maintain storage layout, and reclaim eligible space.
- **Storage-layer garbage collection (GC):** identifying and freeing objects, versions, blocks, files, or metadata no longer needed under system safety rules. It differs from **JVM garbage collection**, which reclaims unreferenced objects on the Java heap.

Compaction and storage GC can be closely linked yet **are not synonymous**. A compaction pass might rewrite hundreds of GiB while reclaiming hardly any bytes; a GC sweep deleting unreferenced files can free space without merging records like compaction does. Both consume CPU, memory, I/O, and network, and impact user-facing request latency.

Lesson goals: understand **why these background tasks exist**, how they interact with data and replica durability, what kinds of background load they generate, which metrics measure them, and how to design and test them to achieve **throughput, p99, headroom, and correctness** together.

> **Convention:** Examples using Cassandra, HBase, RocksDB, MongoDB, Redis, DynamoDB, and search engines only illustrate common architectures. Metric names, strategy details, limits, and configurability depend on product and version. All performance figures in this article are **hypothetical for reasoning**, not vendor benchmarks.

## 1. Why Do Modified or Deleted Records Stay on Disk?

Consider key **sensor:42** with versions over time:

~~~~text
10:00  PUT sensor:42 = 22.5
10:01  PUT sensor:42 = 23.0
10:02  PUT sensor:42 = 23.4
10:03  DELETE sensor:42
~~~~

In an in-place update model, you might picture simply overwriting the last value. However, many NoSQL systems optimize writes by **appending or creating new versions** to support sequential I/O, crash recovery, and distributed state.

Older values or deletion markers can then live in separate places:

~~~~text
Memtable:       sensor:42 -> tombstone
Newer SSTable:  sensor:42 -> 23.4
Middle SSTable: sensor:42 -> 23.0
Old SSTable:    sensor:42 -> 22.5
~~~~

Reading this key must apply **version ordering and deletion rules** rather than arbitrarily returning any version. Compaction consolidates versions into a cleaner storage layout; GC removes pieces **provably unneeded for any valid read or recovery path**.

### 1.1. Data Can Be "Dead" in Multiple Senses

| State | Example | Can physical bytes be deleted immediately? |
| --- | --- | --- |
| Value superseded by newer value | `sensor:42 = 22.5` before `23.4` | Only if no reader/snapshot still needs the old version |
| Key deleted via `DELETE` | `sensor:42` has tombstone | Must account for replica safety, ordering, and older copies |
| Record past TTL | Event older than 30 days | Only when policy, snapshots, and engine rules permit |
| Compaction input file | SSTable replaced by merged output | Only after output/metadata commit and zero remaining references |
| Block no longer referenced by index | Old blob after value update | GC can reclaim after proving zero references remain |
| Checkpointed WAL segment | Old log of safely flushed writes | Follows engine durability, replication, and backup rules |
| Expired snapshot/backup | Archive no longer required | Once retention policies and recovery constraints permit |

**Data disappearing from ordinary queries does not prove every byte of it is unneeded.** An older transaction, a lagging replica, or an active snapshot may still require that data.

### 1.2. Distinguishing Layers of Garbage Collection

In a Java application using NoSQL, the term GC appears in at least three contexts:

1. **JVM GC:** reclaims unreachable Java objects in the service or database JVM heap; shows up in pause times, allocation rates, heap, and CPU.
2. **Storage GC:** frees files, blocks, record versions, or segments no longer reachable per database metadata/durability rules.
3. **Application-level cleanup:** jobs deleting data per retention, inactive accounts, expired sessions, or obsolete derived projections.

They can interact, yet they are not the same operation. For example, a compaction job allocating many temporary buffers can pressure **JVM GC**, yet **JVM GC never frees old SSTables**. Conversely, a Redis key expiring via TTL does not mean the Java service calling Redis just ran garbage collection.

## 2. Write Path and Crash Tolerance in an LSM-Based NoSQL Store

To understand compaction, trace the write path in a **Log-Structured Merge-tree (LSM)** model:

~~~~mermaid
flowchart TD
    W["Client write"] --> WAL["Commit log / WAL"]
    W --> MEM["Memtable (in memory)"]
    WAL --> ACK["Write acknowledgment per config"]
    MEM --> FLUSH["Flush"]
    FLUSH --> L0["SSTable at new level / tier"]
    L0 --> COMPACT["Background compaction"]
    OLD["Old SSTables"] --> COMPACT
    COMPACT --> OUT["Merged file / level"]
    OUT --> META["Commit metadata / manifest"]
    META --> GC["GC input files when safe"]
~~~~

Steps and ACK ordering depend on the engine, write consistency, and configured durability. **Never assume write success always means `fsync` finished on every replica.**

### 2.1. What Is the Commit Log / WAL For?

The **write-ahead log (WAL)** or commit log records intent/mutations to recover state after memory loss. In a typical implementation:

1. Write request is validated and accepted.
2. Log and write memory are updated per the engine's sync/durability boundary.
3. Client receives ACK per write policy.
4. Memtable flushes into a storage file.
5. Once data is safely checkpointed/flushed, corresponding log segments become eligible for reclamation.

**Compaction does not replace the WAL.** Compaction organizes and optimizes post-write data; the WAL provides recovery and write ordering before data reaches durable primary files.

### 2.2. Memtable Flush Is Not Compaction

- **Flush:** transfers memtable contents to storage files. May create new SSTables without removing all old versions.
- **Compaction:** reads existing files, merges/reorganizes them, and emits output files.
- **Garbage collection:** verifies and frees files, blocks, or versions no longer needed.

Each adds disk I/O. Having only an aggregate "background disk writes" metric without separating flush, compaction, WAL, and repair makes root-cause analysis difficult.

### 2.3. Crash Durability of Compaction

Safe compaction must guard against:

~~~~text
Read old files A and B
Writing new file C
Process crashes mid-way
Restart
~~~~

Deleting A and B before C is durably written and published loses data. Engines typically implement an equivalent protocol:

1. Write output C to a new file.
2. Finalize data, checksums, and durability state per contract.
3. **Atomically install/publish** the new file list via manifest/metadata.
4. Free A and B only once current metadata, readers, and snapshots no longer reference them.

After a crash, the engine must identify the valid file set and clean up **partial output files**. That is why compaction is tied to **durability**, not just performance optimization.

> Specific atomic-install, journaling, manifest, and `fsync` mechanisms vary by engine. This describes general correctness requirements rather than one database's internal algorithm.

## 3. What Does Compaction Improve Beyond Reclaiming Space?

An engine may compact even when **zero records have expired**:

- Reduce the number of files consulted on a point lookup.
- Group related key ranges into cleaner file layouts.
- Collapse multiple updates to the same key.
- Organize data into levels/tiers to bound read amplification.
- Rebuild secondary index structures, Bloom filters, and metadata per engine design.
- Prune old versions and tombstones once eligible for removal.

### 3.1. Read Amplification

**Read amplification** expresses how much storage work is required to serve a given amount of logical data. Definitions vary by engine.

For instance, a point lookup might check 12 SSTables before finding the newest version, compared to 2 SSTables after compaction. Both queries return **one value**, yet touch different numbers of files, metadata, and blocks.

For range scans, read amplification can also stem from:

- Duplicate key versions scattered across files.
- Tombstones and expired-TTL records.
- Files with overlapping key ranges.
- Compression forcing reads of blocks larger than the requested slice.

Useful metrics: **files/tables touched per read, bytes scanned / bytes returned, cache misses, tombstones scanned**, and p99.

### 3.2. Write Amplification

**Write amplification (WA)** is the ratio of physical bytes written attributable to a workload to logical user bytes written, under an explicitly stated scope.

\[
WA =
\frac{B_{\text{physical writes attributable to workload}}}
{B_{\text{logical application writes}}}
\]

Compaction is often a major contributor because live data can be rewritten multiple times as it moves through levels. However, total WA can also include WAL, indexes, replicas, and device-layer writes.

Illustrative period totals:

~~~~text
Logical application writes:          100 GiB
WAL physical writes:                 100 GiB
Flush output (compressed):            70 GiB
Compaction output writes:            280 GiB
Index/metadata physical writes:       30 GiB
                                     -------
Total counted components:            480 GiB
~~~~

Under this scope, WA is roughly **480/100 = 4.8**. Yet if counters overlap on WAL/indexes or one metric measures block-device writes while another measures engine bytes, you cannot sum them blindly. Verify **what each byte counter counts**, and never compare raw input against compressed output without noting the difference.

### 3.3. Space Amplification

**Space amplification** expresses total storage occupied relative to valid logical data:

\[
SA =
\frac{B_{\text{physical storage occupied}}}
{B_{\text{logical live data}}}
\]

If 300 GiB of live data requires 600 GiB of files, indexes, and old versions on one node, local SA = **2**. Including three replicas and cluster snapshots changes the numerator. Keep **identical measurement boundaries** when comparing results.

The three goals trade off against each other: minimizing read amplification, write amplification, and space amplification **simultaneously** is generally impossible on the same workload and engine.

## 4. Common Compaction Strategies

A compaction strategy decides **when to pick which files to merge, how many to pick, and where to place outputs**. Exact names vary across products; below are conceptual models.

### 4.1. Size-Tiered Compaction

**Size-tiered** compaction groups similarly sized files and merges them into a larger file.

~~~~text
Input:  4 small files ~100 MB
         ↓ merge
Output: 1 file ~400 MB (minus obsolete data)
~~~~

Benefits:

- Efficient sequential writes without constantly touching every level.
- Often sensible for high-ingest, append-heavy workloads.

Trade-offs:

- Many files/groups have overlapping key ranges → point/range reads may check multiple places.
- Merging large files can demand **high temporary free space**.
- Stale records and tombstones may wait for a matching merge tier before cleanup.

### 4.2. Leveled Compaction

**Leveled** compaction organizes files into levels with size targets and overlap rules, typically minimizing how many files per level can hold a given key.

~~~~text
L0: multiple new files, may overlap
L1: organized key ranges
L2: larger capacity, bounded key overlap
L3: ...
~~~~

Benefits:

- Can lower read amplification, helping heavy point-lookup and range-scan workloads.
- Bounds the number of files relevant to a query in organized levels.

Trade-offs:

- Can raise write amplification as values merge/move down through multiple levels.
- Compaction runs steadily with noticeable write pressure.
- When backlogs fall behind, write stalls or read latencies can climb.

Do not claim leveled always writes more than size-tiered in all configs; actual results depend on level sizes, fan-out, compression, and workload.

### 4.3. Time-Window Compaction

For time-series data with relatively uniform retention, a **time-window** strategy merges mainly within each window's files and avoids rewriting older, stabilized history.

~~~~text
Day D window:     file A + B + C -> file D-stable
Day D+1 window:   file E + F -> file D+1-stable
Day D+2 window:   actively receiving writes
~~~~

Potential strengths:

- Avoids mixing very old and brand-new data.
- Aligns with uniform age-based TTL, minimizing work on closed windows.
- Enables whole-file cleanup once an entire group expires.

Where it breaks down:

- Frequent **late writes** updating older windows.
- One file mixing records with widely differing TTLs.
- Repeated updates/overwrites to older keys.
- Windows too large (heavy cleanup passes) or too small (too many files).

Never assume time-window compaction equals a `DROP PARTITION` operation in every NoSQL store. Always check engine deletion rules and metadata.

### 4.4. Universal/Other Compaction and Selection

Some LSM engines offer **universal compaction** or variants optimizing writes, latency, or space. Never pick one solely by its name.

| Primary workload | Priority | What to measure |
| --- | --- | --- |
| Very heavy append writes | Write throughput, write amplification | Backlog, read amplification, file overlap |
| Heavy point lookups | Read latency and files touched | Write amplification, background CPU/I/O |
| Range scans | Sequential reads, live records clustered | Tombstones, file count, block reads |
| Uniform-TTL time series | Co-expiring file groups, clean reclamation | Late data, mixed TTLs, time fan-out |
| Heavy updates/deletes | Purge old versions, cut scan overhead | Compaction I/O, tombstone safety |
| Expensive or tight disk | Space amplification and temp files | Compaction aggressiveness, p99, stalls |

**Choose strategies based on real workload measurements** and product docs rather than copying settings from another system.

## 5. Storage-Layer Garbage Collection

Compaction organizes data and versions; **storage GC** identifies what is no longer referenced or required under the data contract.

### 5.1. Reachability: Who Still References the Data?

A file absent from the active file set may still be pinned by:

- Snapshots.
- Open transactions or read snapshots.
- Active scan iterators.
- Backup/recovery checkpoints.
- Replicas or migration tasks needing recovery.
- Uncommitted manifest/metadata transitions.

Example:

~~~~text
Current manifest --> File C (post-compaction)
Old snapshot -----> File A, File B
Active reader ----> File B
~~~~

**Files A and B may only be deleted once policies permit and no protected references remain.** Compaction finishing C does not automatically mean A and B can be unlinked immediately.

### 5.2. Mark-and-Sweep in Object/Block Stores

A conceptual GC cycle:

1. Identify valid **root references** from manifests, snapshots, and version metadata.
2. **Mark** reachable objects/blocks.
3. Wait or verify safety under metadata consistency rules.
4. **Sweep** unreferenced objects eligible for deletion.
5. Checkpoint progress and support idempotent retries.

~~~~mermaid
flowchart TD
    ROOT["Current manifest + snapshots"] --> MARK["Mark reachable objects"]
    ALL["Current object inventory"] --> DIFF["Reachable vs all"]
    MARK --> DIFF
    DIFF --> SAFE{"Eligible for deletion?"}
    SAFE -->|Yes| DELETE["Delete garbage objects"]
    SAFE -->|No| KEEP["Retain until next cycle"]
~~~~

Never sweep based on a **potentially incomplete listing** when concurrent writes or delayed metadata updates exist. GC algorithms need snapshot boundaries, generations/epochs, grace windows, or equivalent safety guards to avoid deleting newly referenced data.

### 5.3. Reference Counting, Epochs, and Snapshot Pinning

Engines use mechanisms such as:

- **Reference counts** tracking how many readers/snapshots hold a file.
- **Epochs/generations** delaying reclamation until older readers finish.
- **Manifest snapshots** freezing the valid file set for a read snapshot.
- **Leases** or checkpoints coordinating objects on remote storage.

Each carries trade-offs. A leaked reference count after a crash can cause disk leaks or premature deletion; a stalled epoch pins old files too long. When investigating rising disk usage, ask **who is pinning old files**, not just how many compactions ran.

## 6. Tombstones, TTL, Replicas, and Safe Deletion Conditions

One of the hardest parts of GC in distributed NoSQL is **safety in the presence of slow replicas**.

### 6.1. Why Are Tombstones Needed?

Suppose:

~~~~text
Replica A: DELETE key=K applied
Replica B: offline, still holds key=K with old value
~~~~

If A purges the deletion record too early, B can reintroduce the old value upon resynchronization under certain protocols. This is **deleted data resurrection** or **zombie data**.

A tombstone represents deletion at a specific version, timestamp, or causal order. It may only be purged once the engine meets safety conditions under its rules.

### 6.2. Tombstone GC Conditions Depend on More Than Time

In Cassandra and related architectures, tombstone retention windows interact with **repair and replica status**. If a replica stays offline longer than repair assumptions allow, deleted data can resurrect.

**Never arbitrarily shrink `gc_grace_seconds` or equivalent settings** just because tombstones use disk space. Understand how the engine handles markers, offline nodes that missed deletes, repair schedules, topology, and version rules.

Likewise, in snapshot/MVCC engines, deleting a row in a newer version does not mean older transactions or snapshots have finished.

### 6.3. Does TTL Expiration Always Free Space Immediately?

No. There are at least three milestones:

~~~~text
expiresAt reaches deadline
  -> Queries stop returning data per policy
  -> Background cleanup/compaction processes eligible records
  -> Bytes/files are reused or freed
~~~~

Some services run background expiration lazily rather than at the exact millisecond; applications must **filter expired records on the read path** if the contract forbids ever returning expired data.

### 6.4. Data Lifecycle and Legal Hold

Regulatory deletion and operational recovery/investigation may have **conflicting policies**. Safe GC must account for:

- Deadline to stop serving data to users.
- Physical deletion deadline and allowed exceptions.
- Snapshot/backup retention and recovery requirements.
- Whether read models, search indexes, caches, and event logs hold copies.
- Whether records are under a **legal hold**.

Never run compaction and assume every copy everywhere is erased.

## 7. MVCC and GC of Old Versions

Some NoSQL/document engines use **multi-version concurrency control (MVCC)** or equivalent snapshot mechanics. Read transactions may need older versions while writers commit newer ones.

Example:

~~~~text
T0: Reader R1 starts snapshot at version 10
T1: Writer updates K from v10 to v11
T2: Reader R2 sees v11
T3: Reader R1 is still entitled to read v10
T4: Reader R1 finishes
~~~~

If GC discards `v10` before T4 without another way to serve old snapshots, R1 fails or reads corrupt state. Thus, the **oldest active snapshot/read timestamp** often bounds old-version reclamation.

### 7.1. Long-Running Transactions Slow Down GC

A transaction or iterator running for hours can pin versions/files already replaced by newer writes. This affects:

- Space amplification.
- Capacity retained for snapshots.
- Compaction's ability to reclaim bytes.
- p99 latency due to traversing many versions.

You need not kill every long reader blindly, yet set appropriate bounds, timeouts/leases, pagination, and alerts on **oldest pinned snapshot**. Specific controls depend on the engine.

## 8. Java Garbage Collection Differs from Storage GC

In a NoSQL service written in Java or a Java app talking to NoSQL, **JVM GC** can pause or delay request-handling threads.

Example:

~~~~text
Compaction thread allocates many temporary buffers/objects
    -> Allocation rate spikes
    -> Heap or GC pressure rises
    -> GC pauses / GC CPU climb
    -> API p99 rises even before disk I/O saturates
~~~~

Some engines use off-heap memory, native code, or memory-mapped files, changing how compaction interacts with the JVM heap. Never assume every NoSQL database runs on the JVM.

When analyzing metrics:

| Metric | Category | Meaning |
| --- | --- | --- |
| JVM pause p99, GC CPU, allocation rate | JVM GC | Reclaims Java objects; impacts pauses/CPU |
| Compaction pending bytes, SSTables merged | Storage compaction | Background storage merging work |
| Expired/deleted object cleanup | Storage/application GC | Purges expired data per policy |
| Reusable disk/file bytes | Storage reclamation | Space freed or marked reusable |

If p99 spikes during compaction, inspect **both disk I/O contention and JVM GC** rather than guessing only one.

## 9. Which Resources Do Background Tasks Contend For?

~~~~text
                          ONE NODE
                +------------------------+
Client reads -->|                        |
Client writes ->| CPU / RAM / Disk I/O   |--> p50, p95, p99
Compaction ---->| Network / Cache /      |
Storage GC ---->| Disk free space        |
Repair -------->|                        |
Backup -------->|                        |
                +------------------------+
~~~~

### 9.1. Disk: Bandwidth, IOPS, and Queue Depth

Compaction typically reads and writes large volumes. If disk headroom is tight, small foreground requests queue behind:

- **IOPS:** I/O operations per second.
- **Throughput:** MiB/s or GiB/s.
- **Latency:** time to complete a single I/O.
- **Queue depth:** queued I/Os waiting for service.
- **Volume quotas/credits:** limits imposed by cloud volume tiers.

Low CPU does not prove a node has spare I/O capacity. A deep disk queue can hurt p99 even when CPU sits at 40%.

### 9.2. CPU and Data Compression

Compaction may decompress input files, compare keys, and recompress outputs. Stronger compression shrinks storage and I/O at higher CPU cost. Measure:

- Compaction CPU vs. client-serving CPU.
- Compression/decompression throughput.
- JVM GC pauses if applicable.
- Request p99 when switching compression codecs.

Never change compression and compaction strategy at the same time and guess which one moved p99.

### 9.3. Memory and Page Cache

Compaction buffers, Bloom/index caches, memtables, and OS page cache compete for RAM. A large compaction scan can evict hot blocks from cache, forcing subsequent foreground reads back to disk.

Thus, impact does not necessarily stop the instant compaction finishes: **cache re-warming** afterward can keep p99 elevated.

### 9.4. Network and Replicas

Repair or rebalancing can push heavy network traffic alongside compaction. If a node serves replica reads while streaming data to peers, network contention slows both reads and writes.

**Plot compaction I/O, repair traffic, and foreground traffic on the same timeline** to avoid misdiagnosis.

### 9.5. Temporary Space During Compaction

Engines may need to **write output files before deleting inputs**. If 600 GiB of inputs contain 100 GiB of obsolete data, outputs may be 500 GiB. You do not always need 500 GiB extra all at once if compaction runs in smaller batches, yet **a nearly full disk is a major risk to cleanup itself**.

A planning framework:

\[
H_{\text{required}} =
H_{\text{ingest burst}}+
H_{\text{compaction peak}}+
H_{\text{recovery}}+
H_{\text{safety}}
\]

This categorizes headroom needs rather than giving an exact formula for all engines; measure concurrent peaks in testing.

## 10. Compaction Debt and Write Stalls

**Compaction debt** is uncompleted merge work tracked by the engine. When daily work created exceeds daily work completed, the backlog grows.

\[
G_{\text{backlog}}=
R_{\text{new work}}-R_{\text{completed work}}
\]

Example:

~~~~text
Compaction work created:   450 GiB/day
Compaction completed:      300 GiB/day
Backlog growth:            150 GiB/day
After 7 days:            1,050 GiB additional backlog
~~~~

In LSM engines, when file counts or pending bytes cross thresholds, the system may **slow down or block writes** to prevent runaway instability. Exact threshold names (slowdown/stop triggers) vary by product.

### 10.1. The Backlog Spiral

~~~~mermaid
flowchart TD
    IN["High ingest"] --> FILES["New files/versions accumulate"]
    FILES --> BACKLOG["Compaction backlog grows"]
    BACKLOG --> READ["Read amplification / disk usage rises"]
    READ --> LAT["p99 climbs"]
    BACKLOG --> STALL["Write throttling / stalls"]
    STALL --> RETRY["Client timeouts and retries"]
    RETRY --> IN
~~~~

Uncontrolled retries amplify load even when earlier logical writes succeeded or are queued. Design timeouts, backoff, and idempotency per application contract so slow maintenance never escalates into a retry storm.

### 10.2. Why Throttling Compaction to Improve p99 Can Backfire

Suppose compaction can process 450 GiB/day normally against 400 GiB/day of new work. If throttling concurrency caps compaction at 250 GiB/day, **peak-hour p99 may drop**, while backlog grows by ~150 GiB/day.

Therefore any throttling policy needs:

- Off-peak **catch-up capacity** if traffic is diurnal.
- Long-term processing capacity at least matching new work generated.
- Reserve disk headroom for bursts and failures.
- Alerts on pending bytes, file counts, and write stalls.
- A rollback trigger if backlog or disk growth exceeds forecasts.

## 11. Quantitative Example of Background Load

Suppose a compaction pass processes:

~~~~text
Input SSTables read:         800 GiB
Output SSTables written:     600 GiB
Logical obsolete data gone:  200 GiB
Duration:                      1 hour
~~~~

### 11.1. Total I/O

\[
B_{\text{IO}}=800+600=1{,}400\text{ GiB}
\]

Average I/O rate:

\[
R_{\text{IO}}=
\frac{1{,}400\times1024}{3{,}600}
\approx398.2\text{ MiB/s}
\]

This is **combined read+write throughput** under the observed scope, not per-direction bandwidth; devices may have asymmetric read and write limits.

### 11.2. I/O per GiB Reclaimed

\[
C_{\text{IO/reclaim}}=
\frac{800+600}{200}
=7\text{ GiB I/O/GiB reclaimed}
\]

**This is not the definition of WA.** It measures the resource spent to purge obsolete data in this pass. Because compaction also improves read layout, a pass reclaiming zero bytes can still be valuable.

### 11.3. Reclaim Throughput

\[
R_{\text{reclaim}}=
\frac{200\text{ GiB}}{1\text{ hour}}
=200\text{ GiB/hour}
\]

However, **logical obsolete data gone** does not automatically equal **bytes returned to the filesystem**. If snapshots still pin old files, the new output is valid yet physical bytes stay allocated. State clearly which layer the numerator measures.

### 11.4. What If the Disk Only Has 250 MiB/s of Headroom?

If background I/O averages ~398 MiB/s while infrastructure only has ~250 MiB/s spare bandwidth above application traffic, one of the following happens:

- Background I/O gets throttled and compaction drags out.
- API traffic suffers I/O contention and p99 climbs.
- Both occur simultaneously.

You cannot compute exact p99 by subtracting bandwidth numbers. Measure **latency histograms, queue depth, offered vs. achieved throughput, and timeouts** in real experiments.

## 12. Impact on p99: Why Averages Are Not Enough

A hypothetical table under identical API load:

| State | Achieved throughput | Write p50 | Write p99 | Timeouts |
| --- | ---: | ---: | ---: | ---: |
| Light compaction, steady state | 10,000 req/s | 7 ms | 35 ms | 0.01% |
| Heavy compaction I/O | 9,900 req/s | 9 ms | 130 ms | 0.15% |
| Large backlog, write slowdown | 8,700 req/s | 20 ms | 550 ms | 3.20% |
| Over-throttled background | 10,000 req/s short term | 8 ms | 42 ms | 0.02% |

Looking at a 10-minute slice, the bottom row looks best. Yet over 24 hours of rising backlog, that config is unsustainable.

**Evaluation must combine live latency with pending-work trends.** Foreground metrics need p50/p95/p99, errors, retries, throughput, and per-node peaks; background metrics need pending bytes, file counts, reclaimed bytes, and completion rate.

### 12.1. Tail Latency and Cache Effects

Compaction can push p99 upward even when total CPU/I/O is below 100% due to:

- Hot cache eviction from large scans.
- Deep disk queues on a node holding hot keys.
- Lock/flush coordination and write stalls.
- JVM GC pauses or memory pressure.
- Too many files forcing a tail fraction of queries to touch many locations.

Always inspect **latency by endpoint, shard/partition, node, and query type**, not just cluster-wide average p99.

## 13. Observability Tools by System

Products name metrics differently; the table below lists **metric groups** to look up for your exact version.

| System | Background tasks to understand | Typical observation sources |
| --- | --- | --- |
| Cassandra | SSTable flush, compaction, tombstones, repair | Compaction stats, pending tasks, SSTable metrics, read/write latency, repair status |
| HBase | MemStore flush, HFile compaction, region splits, TTL/version cleanup | RegionServer metrics, StoreFile count, compaction queue, HDFS I/O |
| RocksDB | L0 files, levels, compaction, write stalls | Properties/statistics for pending compaction bytes, compaction read/write bytes, stall counters |
| MongoDB | TTL monitor, document/index deletion, reusable storage, WiredTiger maintenance | TTL/delete metrics, collection/index/storage stats, cache and operation latency |
| Redis | Key expiration, eviction, allocator behavior | `INFO stats`, `INFO memory`, latency, and expired/evicted counters |
| DynamoDB | Asynchronous TTL deletion, service-managed storage maintenance | Service-provided TTL/deletion, latency, throttling, and storage metrics |
| Search engines | Segment merges, deleted docs, refresh, snapshots | Merge/segment/indexing stats, query latency, and storage |

Not every managed service exposes compaction knobs or full internal I/O. In those cases, rely on **published metrics**, end-to-end testing, and vendor-supported capacity models rather than guessing hidden mechanics.

### 13.1. Questions Your Dashboard Should Answer

**Durability and storage state:**

- How far have WAL/commit log flushes and checkpoints progressed?
- How many files/SSTables/segments exist per level/tier/window?
- How much space is live, obsolete, free/reusable, allocated, and snapshot-pinned?
- Which snapshots, readers, or replicas are pinning old files?

**Background work:**

- Compaction bytes read/written per second?
- Pending jobs/bytes and age of oldest pending task?
- Flush, repair, cleanup, and rebalance rates?
- Write slowdown/stall time and I/O throttling?

**User impact:**

- p95/p99 for point lookups, range scans, inserts, and updates?
- Offered vs. achieved RPS, timeouts, retries, errors?
- Disk I/O latency/queue, CPU, JVM GC if applicable, RAM/cache, and network?
- Which node/shard has the highest background load or disk utilization?

### 13.2. Counters Can Reset or Measure Different Scopes

A cumulative metric like `bytes_compacted_total` climbs from process start and resets on restart. Compute GiB/hour using time deltas and reset detection. Similarly:

- Binary GiB (1024 MiB) differs from decimal GB (1000 MB).
- Uncompressed logical bytes differ from compressed physical bytes.
- Node-local metrics differ from cluster totals.
- Engine reads/writes differ from block-device I/O.
- Aggregating across replicas and storage layers can double-count.

**Defining units and scope is part of metric design**, not dashboard decoration.

## 14. Technical Examples: Inspecting Cassandra and RocksDB Workloads

### 14.1. Cassandra with TTL

Assume the CQL table exists:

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

A TTL of 2,592,000 seconds equals 30 days. Once expired, the item no longer counts as live per TTL semantics, yet **removing old bytes from SSTables awaits compaction and safety rules**.

An operator can inspect compaction and SSTable sizes using tools/metrics appropriate to the Cassandra version, combining:

~~~~text
Compaction pending tasks
Bytes compacted / compaction throughput
SSTable count and disk usage per table
Tombstones scanned per query
Repair health and replica node status
Read/write latency p95/p99
~~~~

Especially with uniform time-series TTLs, evaluate whether a time-window compaction strategy fits; with frequent updates to older days, data may spill across unexpected windows.

### 14.2. RocksDB: A Compaction Control Model

An embedded app using RocksDB may need to configure compaction and background limits. Illustrative **pseudo-configuration**, not copy-paste Java API:

~~~~yaml
storageEngine: RocksDB
compaction:
  style: level
  backgroundConcurrency: bounded
  inputOutputRateLimit: configured
  writeStallThresholds: workload_based
observability:
  - pendingCompactionBytes
  - level0FileCount
  - writeStallCountAndDuration
  - compactionBytesRead
  - compactionBytesWritten
  - pointLookupP99
~~~~

Look up exact option names and configuration for your RocksDB/Java binding version. The goal is to **measure variables driving stalls** before cranking up threads or relaxing throttles.

### 14.3. MongoDB: TTL Monitor and Reusable Space

A TTL index on an expiration timestamp:

~~~~javascript
db.events.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~~

`expiresAt` must be an appropriate date type (typically BSON Date). The TTL monitor deletes expired documents in the background after the deadline rather than promising exact-second deletion. Afterward, the storage engine may retain freed space for future writes.

Seeing file sizes stay flat is insufficient to conclude TTL/cleanup failed. Inspect **document count, TTL deletions, reusable bytes, index size, and disk headroom** via engine-supported metrics.

### 14.4. Redis: Expiration/Eviction and Memory GC

~~~~redis
SET cache:product:P-42 "{\"priceMinor\":1390000}" EX 300
TTL cache:product:P-42
INFO stats
INFO memory
~~~~

A key with a TTL can still be evicted before expiration under memory pressure if the eviction policy allows. `expired_keys` differs from `evicted_keys`; process RSS may not shrink proportionally to expired keys due to allocator fragmentation. Do not call this SSTable compaction.

## 15. Retention and GC Policies: When Should You Partition by Time?

Time-series data with uniform TTL often warrants evaluating **time bucketing**, balanced against queries, hot partitions, late data, and compaction strategy.

| Organization | Potential benefit | Cost / risk |
| --- | --- | --- |
| One very long logical partition | Simple per-device query | Huge partition, many tombstones, hard to clean |
| Daily partition | Bounds historical partition size | Long queries must read multiple partitions |
| Day + hash bucket | Spreads load for hot devices/tenants | Fan-out and result merging |
| Engine-supported segment/time window | Can drop old files as a group | Late writes and mixed TTLs erode efficiency |
| Row-by-row deletes | Flexible for varied deadlines | Generates many delete/index ops and compaction debt |

### 15.1. Logical Retention and Physical Reclamation Do Not Coincide

A record expiring at 09:00 may need to vanish from APIs immediately, whereas the file containing it is reclaimed only once the entire group qualifies. **The read path must enforce the retention contract**, rather than waiting for physical GC when deadlines are strict.

### 15.2. Late-Arriving Data

An event generated at 23:58 on day D arrives at the server at 00:05 on day D+1:

- Under **eventTime** retention, it belongs to day D's bucket.
- Under **ingestionTime** retention, it belongs to day D+1's bucket.
- Writing into a closed window can spawn extra files and additional historical compaction.

Decide which timestamp is authoritative and how to handle already-expired arriving events; never trust unvalidated client timestamps to govern deletion of sensitive data.

### 15.3. Snapshots Pin Old Files Beyond TTL

A valid snapshot can keep SSTables or blocks containing logically expired data alive. When physical files are reclaimed depends on snapshot and backup lifecycles, **not TTL alone**.

When sizing capacity, separate:

~~~~text
Live data
Obsolete values/tombstones
Temporary compaction output
Indexes and WAL
Snapshot-held files/blocks
Backups/object store
Replica copies
~~~~

## 16. Designing Controlled Compaction/GC Benchmarks

You cannot benchmark sustainable compaction by loading a few thousand records and drawing conclusions after 5 minutes. A representative workload needs:

- Enough runtime to populate **multiple levels/windows/files**.
- Realistic **insert/update/delete/TTL** ratios.
- Key distributions, hot keys, and value sizes.
- Point lookups, range scans, and queries traversing tombstones.
- Snapshot/reader hold durations matching production.
- Replicas, repair/rebalancing, and plausible faults.

### 16.1. Phases

1. **Baseline steady state:** read/write under normal load until file counts and queues stabilize.
2. **Churn/aging phase:** generate controlled versions, TTLs, and deletes.
3. **Compaction/GC phase:** measure while background tasks drain backlog alongside live API traffic.
4. **Recovery phase:** measure p99 and headroom after heavy background work finishes.
5. **Repeat:** rerun with alternate configurations using identical dataset seeds and offered load.

### 16.2. Test Matrix

| Scenario | Variation | Measurements to collect |
| --- | --- | --- |
| Append-only baseline | New writes, point/range reads | File growth, read/write p99, WA |
| Heavy overwrite | Repeated updates to same key set | Old versions, compaction I/O, WA |
| Sparse deletes | Many row deletes interspersed with live data | Tombstone scans, reclaim lag, read p99 |
| Synchronized TTL wave | Many keys expiring in one window | Cleanup peak, disk I/O, p99 |
| Staggered TTL | Deadlines spread per valid policy | Backlog, peak usage, total cost |
| Snapshot pinning | Long-lived snapshot or read iterator | Reclaimed bytes, disk headroom |
| Late data | Writes landing in older time windows | Extra compaction, query correctness |
| Repair overlap | Compaction + repair/rebalance | CPU/I/O/network contention |
| Compaction throttle | Varying background rate caps | Short-term p99 vs. long-term backlog |
| High concurrency | More background worker threads | Merge throughput, cache, and p99 |
| Low disk headroom | Safe test environment near capacity | Fail-safes, write stalls, recoverability |
| Process crash | Crash mid-output/manifest update | Zero lost ACKed data, temp files cleaned |

### 16.3. Sample Benchmark Specification

~~~~yaml
experiment: compaction-gc-background-impact
dataset:
  keys: 100000000
  averageValueBytes: 1024
  retentionDays: 30
  replicationFactor: 3
  hotKeySharePercent: 20
workload:
  offeredWritesPerSecond: 12000
  offeredReadsPerSecond: 24000
  updateSharePercent: 30
  deleteSharePercent: 10
  readPatterns:
    - point_lookup
    - latest_100_by_device
    - range_last_24_hours
maintenance:
  scenarios:
    - steady_state
    - compaction_backlog
    - ttl_wave
    - sparse_delete
    - snapshot_pinned
    - repair_overlap
    - crash_during_compaction
measure:
  - foreground_p50_p95_p99
  - offered_versus_achieved_throughput
  - timeout_retry_stall_rate
  - files_per_level_and_read
  - compaction_bytes_read_written
  - pending_compaction_bytes_and_age
  - reclaimed_reusable_physical_bytes
  - disk_IOPS_latency_queue
  - CPU_RAM_JVM_GC_if_applicable
  - snapshot_and_replica_health
  - correctness_after_restart_repair
~~~~

This is an **experiment description template**, not a runnable config file. Adjust figures and metric names for your driver, engine, topology, compression, indexes, and SLOs.

### 16.4. Illustrative Outcomes

| Hypothetical config/scenario | Write p99 | Read p99 | Compaction output | Pending work | What to weigh |
| --- | ---: | ---: | ---: | ---: | --- |
| Steady state | 55 ms | 45 ms | 250 GiB/h | Stable | Baseline |
| Higher compaction concurrency | 170 ms | 135 ms | 420 GiB/h | Shrinking | Cleans fast, contends with API I/O |
| Heavy compaction throttle | 40 ms | 50 ms | 110 GiB/h | Growing | Good short-term p99, backlog risk |
| Snapshot pinning old files | 75 ms | 60 ms | 250 GiB/h | Stable | Physical bytes not yet freed |
| Heavy overwrite/delete | 230 ms | 210 ms | 380 GiB/h | Growing | WA and tombstone pressure |

**All numbers are purely hypothetical.** Never pick a config just for low p99 over one hour if pending work grows daily; nor crank concurrency so high that it breaks SLOs just to clean faster.

## 17. Correctness After Crashes, Deletes, and Replica Repair

Compaction/GC is not purely a performance concern. A valid test must ensure:

1. **No loss of ACKed data** under the engine's durability contract.
2. **No exposure of uncommitted data** after a crash or rebuild.
3. **No reversion to old versions** once a newer version committed and was served per contract.
4. **No resurrection of `DELETE`s** when a stale replica returns.
5. **Snapshots/read iterators** continue reading guaranteed state while compaction runs.
6. **Indexes, checksums, and manifests** remain valid after an abrupt stop.
7. **Unexpired data** is never accidentally purged; expired data stays off read paths per policy.
8. **Backups/restores** satisfy defined RPO/RTO and data-erasure policies.

### 17.1. Testing a Crash Mid-Compaction

A verification scenario:

~~~~text
T0: Seed data and record write ACKs
T1: Run updates/deletes to create multiple files
T2: Trigger compaction
T3: Abruptly kill process in test environment
T4: Restart
T5: Scan and checksum expected dataset
T6: Verify zero lost ACKed writes and zero uncommitted leaks
T7: Verify recovery cleans temp outputs and resumes compaction safely
~~~~

Never simulate this kind of fault in production. Interpret ACKs strictly by write concern, replication, and durability settings; an unacknowledged or weakly durable write cannot expect full commit guarantees.

### 17.2. Testing Delayed-Delete Replicas

~~~~text
Replica A receives DELETE K.
Replica B goes offline prior to DELETE.
A cleans old data per engine mechanism.
B returns and runs repair/sync.
~~~~

Results must uphold tombstone and repair rules. If A drops the marker too early while B still holds an acceptable older value, that is a severe correctness bug.

### 17.3. Testing Old Snapshots

Hold a snapshot or read iterator from before updating K; write new versions and let compaction run. Verify **the old reader still sees exact snapshot-consistent data** and old files are GCed only once safe.

## 18. Runbook: Rising p99 and Accumulating Compaction Queue

During an incident, resist the reflex to **force compaction** or tweak every knob at once.

### Step 1 — Classify Symptoms

- Is read p99 or write p99 climbing?
- Did throughput drop from slow I/O or **write stalls**?
- Is it one node/shard or the entire cluster?
- When did file counts, pending bytes, and disk queues shift?
- Did JVM GC pauses or backups/repairs spike concurrently?

### Step 2 — Identify Background Work

- Current compaction strategy and worker threads?
- Compaction bytes read/written per second—is backlog growing or shrinking?
- Are flushes creating files faster than compaction clears them?
- Did TTLs/tombstones trigger a large wave of dead data?
- Are snapshots or read iterators pinning old files?
- Are repair, rebalance, or index rebuilds overlapping peak traffic?

### Step 3 — Check Safety and Headroom

- Free disk on the worst node?
- Is there enough headroom for compaction outputs, WAL, and recovery?
- Are replicas/repairs healthy enough for safe tombstone cleanup?
- Do backups/snapshots still meet policy?
- Is a hot customer/tenant skewing data distribution?

### Step 4 — Apply Controlled Load Shedding

- Defer non-urgent backfills or reindexing.
- Rate-limit batch deletes or optional secondary ingestion.
- Adjust throttles/concurrency within tested bounds while watching p99 and backlog.
- Add disk/node capacity if maintenance structurally cannot keep up.
- Fix leaked snapshots/readers or stuck repairs.
- Plan a compaction strategy or layout migration for future data if needed.

### Step 5 — Verify After Changes

Success is not merely "p99 dropped for 10 minutes." Prove:

- Pending work stabilizes or shrinks under real workload.
- Disk headroom stops depleting.
- p99 and error rates meet SLOs at peak hours.
- Zero zombie data, data loss, or snapshot/restore errors occurred.
- CPU/I/O/cleanup capacity fits long-term projections.

## 19. Mistakes to Avoid

1. **"Compaction and GC are the same."** Compaction organizes/merges data; GC removes unneeded objects/versions. They can work together, yet are not synonymous.
2. **"JVM GC cleans SSTables."** JVM GC reclaims Java objects; storage files and blocks use separate mechanisms.
3. **"Deleting frees disk immediately."** Tombstones, old versions, snapshots, or internal free-lists may remain.
4. **"Compaction only runs when there are `DELETE`s."** Many passes reduce file overlap and read amplification even without deletes.
5. **"Write amplification is bytes deleted."** WA compares physical bytes written to logical writes across multiple sources.
6. **"More compaction workers is always better."** They can saturate SSDs and spike p99.
7. **"Throttle compaction as much as possible for users."** Backlogs can grow until write stalls hit.
8. **"Zero pending tasks means all old data is gone."** Snapshots, replicas, and backups can still hold files.
9. **"TTL eliminates the need for expiration filters in APIs."** Background expiration lags in some services; enforce read contracts explicitly.
10. **"Dropping tombstones early is safer."** Deleted data can resurrect when stale replicas return.
11. **"Cluster average disk usage is low, so we're fine."** The hottest node/shard can fill up first.
12. **"File size didn't shrink so GC did nothing."** Reusable internal space may have been reclaimed.
13. **"Successful compaction guarantees no data loss."** That still depends on atomic metadata installs, WAL, ACKs, and crash recovery.
14. **"Benchmarks only need throughput."** You also need p99, stalls, pending work, I/O, and post-fault correctness.
15. **"Leveled/time-window always beats size-tiered."** Each trades off read/write/space amplification differently by workload.
16. **"Keeping snapshots is free once compacted."** Snapshots can pin files and block physical reclamation.

## 20. Practice Exercise: IoT Event Platform

A platform ingests events from 80,000 devices. Assumptions:

- Ingests **40 million events/day**, averaging **1 KiB** each before compression and metadata.
- **Replication factor = 3**.
- Hot retention **14 days**.
- API reads **latest 100 events per device** and queries the **last 24 hours**.
- Peak write load is **3×** normal.
- 10% of events can arrive up to 12 hours late.
- Read p99 must stay under **150 ms**; write p99 under **200 ms**.
- Cluster runs daily snapshots and periodic repairs.

After running for one week:

~~~~text
SSTable count is climbing.
Pending compaction bytes grow by 150 GiB/day.
Disk usage on the hottest node rose from 72% to 86%.
Write p99 rose from 60 ms to 280 ms during peak hours.
An old snapshot remains pinned by the backup workflow.
~~~~

### Part A — Explain the Symptoms

Distinguish **flush**, **compaction**, **storage GC**, and **JVM GC**. For each, identify which metrics to inspect and why seeing 86% disk used is insufficient to diagnose the root cause.

### Part B — Compute Payload Capacity

With 40 million events/day × 1 KiB:

\[
B_{\text{daily}}=
40{,}000{,}000\times1{,}024
=40{,}960{,}000{,}000\text{ bytes}
\]

Convert to GiB/day, multiply by 14 days, and multiply by replication factor 3. Then list what is **not yet counted**: compression, indexes, key metadata, WAL, tombstones, compaction temp space, snapshots, and node skew.

**Hint:** roughly **38.15 GiB payload/day**; 14 days roughly **534.1 GiB logical**; three replicas roughly **1,602.2 GiB**, or about **1.56 TiB replicated payload** before overhead/compression.

### Part C — Compute Compaction I/O

One compaction pass measures:

~~~~text
Read:                 900 GiB
Write:                700 GiB
Obsolete bytes gone:  200 GiB
Duration:               4 hours
~~~~

Calculate:

- Total I/O.
- Average I/O in MiB/s.
- I/O cost per 1 GiB of obsolete data removed.
- Why **obsolete bytes gone** can differ from **physical bytes freed** when a snapshot still pins files.

**Hint:** total I/O **1,600 GiB**; average **(1600 × 1024)/(4 × 3600) ≈ 113.8 MiB/s**; cost **8 GiB I/O per 1 GiB obsolete data gone**.

### Part D — Backlog and Throttling

Pending compaction bytes grow by 150 GiB/day. Left unchanged, how much additional backlog accrues in 7 days under a linear model? If reducing compaction threads brings write p99 down to 100 ms while backlog grows at 250 GiB/day, has that decision met long-term operational goals?

### Part E — Designing the Compaction Strategy

Compare **size-tiered, leveled, and time-window** for this case:

1. Append writes with 24-hour range reads.
2. Frequent updates to older events.
3. Relatively uniform TTL.
4. 10% late events.
5. Limited disk headroom.

Identify what must be verified against the exact engine rather than picking a strategy by name alone.

### Part F — Crash Recovery and Zombie Data

Design two tests:

1. Kill the process while compaction is writing output/manifest files; restart and verify all durability-contract-ACKed writes survive and metadata never points to corrupt files.
2. Take a replica offline prior to a `DELETE`, bring it back after multiple compactions, and verify deleted data does not resurrect.

Also describe a scenario where a long-lived snapshot or iterator blocks storage GC of old files, and how to detect it.

### Part G — Benchmark and Runbook

Build a dashboard tracking **compaction bytes read/written, pending work, files per level, JVM GC if applicable, disk I/O latency, API p99, timeouts, reclaimed bytes, snapshot-held bytes, and replica/repair status**. Propose one safely testable change, success criteria, and rollback conditions.

### Solution Direction

No single **force compaction** command replaces understanding the write path, compaction debt, snapshot pinning, and deletion safety. A plan might evaluate time-window compaction for uniform-TTL data if engine and workload fit, minimize updates to older windows, keep repairs and snapshots healthy, reserve compaction headroom, and tune concurrency so it **clears long-term backlogs without breaking p99**. Every step must be verified against late data, replicas, and recoverability.

**Conclusion:** Compaction and storage garbage collection are the background mechanisms enabling NoSQL databases to sustain **efficient reads, space reuse, and accurate storage state across updates, deletes, and crashes**. They tie directly into **WAL, snapshots, replicas, tombstones, and durability boundaries**, not merely disk cleanup. Sound evaluation measures **read/write/space amplification, compaction backlogs, disk/CPU/RAM/network, headroom, p99, and post-fault correctness** together. A sustainable system needs **background cleanup capacity that keeps pace with incoming work** while protecting data and user SLOs.
