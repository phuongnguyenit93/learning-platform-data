# SSTables or Immutable Structures and Compaction

## 1. A Record Updated Many Times: Where Does the Real Data Live?

Imagine an online learning app storing a learner's progress:

~~~text
Key:   (learnerId = L001, courseId = C101)
Value: progressPercent
~~~

As the learner completes more lessons, progress climbs steadily:

~~~text
09:00  progressPercent = 10
09:05  progressPercent = 20
09:10  progressPercent = 35
09:15  progressPercent = 50
~~~

In a **Log-Structured Merge Tree (LSM-tree)** storage system, each update does not necessarily seek to a fixed disk location and overwrite it immediately. Instead, new data typically passes through a write buffer (**memtable**) with a recovery log (**write-ahead log/commit log**) and is flushed into ordered, largely **immutable** files on disk.

As a result, multiple files can simultaneously hold **different versions of the same key**:

~~~text
SSTable-A (old): L001/C101 -> 10
SSTable-B:       L001/C101 -> 20
SSTable-C:       L001/C101 -> 35
Memtable (new):  L001/C101 -> 50
~~~

When the application reads, the storage engine must determine which value is currently valid using the system's mutation order, timestamp, or sequence number. Later, **compaction** reads older files, drops superseded records when safe, and writes leaner new files.

That is the core focus of this lesson: **why storing data in immutable structures makes writes efficient, and why doing so forces the system to read, merge, garbage-collect old records, and manage deletion markers carefully**.

After this lesson, you should be able to:

1. Describe the write and read paths of an LSM system with WAL, memtables, and SSTables.
2. Explain SSTable immutability and the purpose of compaction.
3. Distinguish flush from compaction, commit from flush, and compaction from backup.
4. Understand read amplification, write amplification, and space amplification.
5. Compare size-tiered, leveled, time-window, and other strategies within what a system supports.
6. Explain tombstones, TTL, replica repair, and the risk of deleted data resurrecting.
7. Evaluate how to configure, monitor, and benchmark workloads rather than picking strategies by name alone.

**Scope note:** Not every NoSQL database uses SSTables or LSM-trees. Apache Cassandra and ScyllaDB use SSTable structures of their own design; RocksDB and RocksDB-based systems also belong to the LSM family. HBase has HFiles and a conceptually similar flush/compaction cycle. MongoDB/WiredTiger is typically deployed with B-trees; Redis primarily uses in-RAM data models with its own persistence mechanisms. Terminology and configuration options differ across systems.

## 2. What Is an SSTable?

### 2.1. Sorted String Table

An **SSTable (Sorted String Table)** typically refers to a durable on-disk data structure whose entries are organized in key order and **not modified in place after creation** during normal writes.

Illustrative logical contents:

~~~text
SSTable-001
--------------------------------
Key          Sequence   Value
C001         11         value-A
C015         15         value-B
C027         13         value-C
C099         21         value-D
--------------------------------
~~~

The name "String Table" is historical; keys and values **do not have to be text strings**. A real SSTable can store binary serialization, timestamps, cells, columns, tombstones, checksums, compressed blocks, and various engine-specific metadata.

### 2.2. Two Key Properties

**Key-ordered:** The system can use indexes to locate target regions, read ranges sequentially, and merge sorted streams across multiple files.

**Immutable after creation:** To update a value, the system writes a new version in the active write path rather than mutating entries in place inside an old SSTable file.

Immutability helps because:

- The write path mainly produces new data, suited to batched sequential writes.
- It is straightforward to maintain checksums and auxiliary index structures alongside the file.
- A finalized file can be read by many concurrent readers without exposing half-written mutations.
- Compaction can build new files and switch over atomically when safe.
- Snapshots can leverage immutable files in some systems, depending on reference and retention mechanics.

In return, the system must manage multiple files, multiple versions, and when old data can be discarded.

### 2.3. One SSTable Is Not the Entire Database

In Cassandra, a single table can have many SSTables on each node across multiple memtable flushes and compactions. In another LSM implementation, files may be organized into **levels** or sets of sorted runs.

Never picture "one SSTable per table" or "each key appears in only one file" at all times.

### 2.4. Sorted Runs and SSTables

A **sorted run** is a dataset sorted by key. It can be represented by one or multiple files. An SSTable is one implementation of a sorted run used by many storage engines.

In this article, we often say "SSTable/immutable file" to explain principles; exact file formats, indexes, sharding, and file commit protocols depend on the engine.

## 3. LSM-Tree Architecture: WAL, Memtable, and SSTable

### 3.1. Overall Diagram

~~~mermaid
flowchart TD
    A["Client writes key/value"] --> B["Write-Ahead Log / Commit Log"]
    A --> C["Memtable in RAM"]
    C --> D["Flush"]
    D --> E["New, immutable SSTable"]
    E --> F["Compaction"]
    G["Older SSTables"] --> F
    F --> H["Merged SSTable"]
    H --> I["Update metadata and reclaim old files when safe"]
~~~

This diagram highlights **components** rather than prescribing a strict I/O ordering. Exact write paths and WAL–memtable ACK/sync timing vary by engine. Arrows from client to WAL and memtable do not imply every operation `fsync`s the WAL before updating RAM.

### 3.2. Write-Ahead Log / Commit Log

RAM loses its contents when a process crashes or a machine loses power. If an application only writes to the memtable without durable persistence, a crash loses the most recent mutations.

The **WAL/commit log** records mutation information for recovery:

~~~text
Log:
  seq 101: PUT K1 = A
  seq 102: PUT K2 = B
  seq 103: PUT K1 = C
  seq 104: DELETE K2
~~~

After a crash, the storage engine can load finalized SSTables and replay valid, still-needed log mutations to reconstruct the memtable and current state.

**Important:** How durable an ACKed log write actually is depends on flush/fsync mechanisms, durability settings, storage hardware, and replica policies. An API append call does not automatically mean bytes reached durable media. Know the product's ACK contract.

### 3.3. Memtable

The **memtable** is an in-memory structure holding recent mutations, usually organized for fast key lookups and sorted output.

~~~text
Memtable:
  K1 -> C, seq 103
  K2 -> DELETE, seq 104
~~~

Multiple updates to the same key may be represented or merged in the memtable per engine semantics. Never assume the memtable always stores every mutation as a linear list; systems supporting multiple versions or cells may organize it differently.

### 3.4. Flush

When the memtable hits a threshold or another operational trigger, the engine **flushes** its contents to disk as a new SSTable:

~~~text
Memtable  -> serialize/sort -> SSTable-002
~~~

Engines typically rotate between an active writable memtable and immutable memtables awaiting flush so incoming requests continue without blocking.

Flush **is not compaction**. Flush writes a new file from RAM; compaction processes multiple existing files to reorganize or prune old data.

### 3.5. When Can Logs Be Reclaimed?

Once the mutations protected by a WAL segment have been written to eligible durable structures, the engine can reclaim that log segment.

If a crash occurs mid-flush, recovery must know which files finished and which logs still need replay. That requires appropriate metadata, checksums, manifest/commit protocols, and write ordering per implementation.

Never manually delete WAL files merely because you "see a few new SSTables."

## 4. Step-by-Step Example: Updating the Same Key

Suppose product P101's stock value is updated:

~~~text
t1: PUT P101 = 12
t2: PUT P101 = 10
t3: PUT P101 = 9
~~~

An illustrative sequence:

| Point in time | Memtable | SSTables on disk |
|---|---|---|
| After t1 | P101 → 12 | Not yet flushed |
| After flush 1 | Empty/rotated | S1: P101 → 12 |
| After t2 | P101 → 10 | S1: P101 → 12 |
| After flush 2 | Empty/rotated | S1: 12; S2: 10 |
| After t3 | P101 → 9 | S1: 12; S2: 10 |
| After flush 3 | Empty/rotated | S1: 12; S2: 10; S3: 9 |
| After proper compaction | Logically unchanged | New file has valid value 9 |

This is a conceptual model. Engines differ on version visibility, timestamps, sequence numbers, and snapshots. **Never use "last write by wall-clock time" as a universal rule**: a system may resolve ordering via mutation timestamps, sequence numbers, MVCC, or conditional writes.

When compaction replaces older SSTables with a new file, the value observed by the application must never revert from 9 back to 10 or 12. Compaction is a **physical** operation that must preserve the storage engine's **logical** guarantees.

## 5. Read Path: Finding a Key Across Many Immutable Files

### 5.1. Reading One Key Is More Than Opening One File

Example:

~~~text
Memtable:       K -> version 7
SSTable S3:     K -> version 6
SSTable S2:     K -> version 4
SSTable S1:     K -> version 1
~~~

A reader must determine:

1. Does the memtable hold relevant data?
2. Which SSTables **might contain the key or key range**?
3. Within each file, which entry is valid by timestamp or sequence number?
4. Is there a tombstone or expired TTL?
5. Which snapshot point does the reader require, if snapshots/MVCC are supported?

You cannot simply return the first value found in an arbitrary file unless that file is guaranteed to hold the newest state under the engine's rules.

### 5.2. Indexes Inside an SSTable

Because files are sorted, engines can use structures such as:

- **Sparse index:** stores sample keys and block offsets rather than every single entry.
- **Index summary:** narrows the search region before consulting the full index.
- **Block index:** locates the block containing a key range.
- **Key range metadata:** records min/max keys to skip files that cannot contain the target key.
- **Compression metadata:** identifies compressed blocks needing decompression.
- **Checksums:** detect corrupted data or blocks.

Exact names and layouts vary across Cassandra, RocksDB, HBase, and other engines.

### 5.3. Bloom Filters

A **Bloom filter** is a probabilistic structure that tests whether an SSTable **might contain** key K.

~~~text
Bloom(K) = "definitely not present" -> skip file.
Bloom(K) = "possibly present"       -> check index/data.
~~~

For a properly built and used Bloom filter:

- **False positives** can occur: the filter reports "possibly present" even when the file lacks K.
- **False negatives** do not occur in the standard Bloom filter model when data and metadata are uncorrupted: if the file actually has K and the filter says definitely not, something is broken.

A Bloom filter **does not return the latest value**, does not replace reading data, and cannot skip entire SSTables for arbitrary range queries.

### 5.4. Bloom Filters Have a Memory Cost

If a filter uses $m$ bits for $n$ keys and $k$ hash functions, the ideal false-positive probability is approximated by:

\[
f \approx \left(1-e^{-kn/m}\right)^k.
\]

For a fixed bits-per-key ratio, the optimal number of hash functions is approximately:

\[
k \approx \frac{m}{n}\ln 2.
\]

Increasing bits per key lowers false positives at the expense of RAM and metadata. A system with very many SSTables can consume substantial memory for Bloom filters and index summaries.

**Optimization** is not always minimizing false-positive rate—it is balancing RAM, disk reads, and query workload.

### 5.5. Point Lookup vs. Range Scan

**Point lookup:**

~~~text
GET key = P101
~~~

Bloom filters and key ranges can cut down the number of files read.

**Range scan:**

~~~text
GET keys from P100 to P200
~~~

Many files may hold keys inside that range. The engine typically opens sorted iterators and merges streams, filtering out superseded versions and tombstones per semantics.

Consequently, a workload with 99% point reads favors different tuning than one running long range scans.

## 6. K-Way Merge: The Foundation of Compaction

### 6.1. Merging Sorted Streams

Suppose:

~~~text
S1: A=1, C=3, E=5
S2: B=2, C=4, F=6
S3: A=7, D=8, G=9
~~~

All files are sorted by key. Compaction can scan all three streams concurrently and emit a new sorted file:

~~~text
Output keys: A, B, C, D, E, F, G
~~~

For duplicate keys, apply **version/timestamp rules**, never arbitrarily picking whichever file came first.

In a simple value model without snapshots or tombstones:

~~~text
A -> 7 (replaces A=1)
B -> 2
C -> 4 (replaces C=3)
D -> 8
E -> 5
F -> 6
G -> 9
~~~

In real engines, older versions may still need to be retained if active snapshot readers need them or if the engine stores separate timestamped cells.

### 6.2. Why Can Merging Be Efficient?

If $k$ sorted streams hold $n$ total entries, merging does not need to re-sort all $n$ entries from scratch. A min-heap or key-ordered iterators pick the next entry directly.

The theoretical complexity model is typically:

\[
O(n\log k)
\]

for k-way merging with a heap, excluding block decompression, storage I/O, tombstone filtering, and implementation optimizations.

**Practical benefit:** streaming merges exploit sequential I/O and avoid many small random writes.

### 6.3. Immutability Does Not Mean Always Producing One Output File

A compaction pass can:

- Read a group of SSTables.
- Emit **multiple output SSTables** split by size, level, or key range.
- Update metadata/manifest to publish the new files.
- Reclaim old files only once no active readers, snapshots, or references still need them.

It transforms one **set of files** into a **new set of files** while preserving valid observed state.

## 7. How Do Flush and Compaction Differ?

| Criterion | Flush | Compaction |
|---|---|---|
| Data source | Memtable in RAM | One or more existing SSTables |
| Output | New SSTable | Reorganized/merged SSTables |
| Primary purpose | Persist RAM data into on-disk structure | Deduplicate versions, organize levels/runs, optimize reads/space |
| Reduces old data? | Depends on memtable contents, not primary goal | Drops superseded versions/tombstones when safe |
| Causes disk I/O? | Yes | Yes, sometimes heavily |
| Related to durability? | Plays a role in persisting flushed data | Not the sole definition of commit/durability |
| Trigger timing | Memtable thresholds or triggers | Compaction strategy, load, and resources |

A write can already be ACKed under WAL/replication policies **before the memtable flushes**. Never use "not yet in an SSTable means not committed" as a general rule.

Conversely, data existing in an SSTable does not mean every replica has it or every backup contains it.

## 8. Why Compact at All?

### 8.1. Reduce the Number of Files Checked

After thousands of flushes without merging, a point read could face a huge number of SSTables. Bloom filters reduce negative lookups, yet do not eliminate physical files or stale versions.

Compaction reduces overlapping sorted runs/files, improving read amplification.

### 8.2. Drop Superseded Versions

Suppose:

~~~text
K1 -> version 1 in S1
K1 -> version 2 in S2
K1 -> version 3 in S3
~~~

If readers and snapshots no longer need older versions and semantic rules allow it, compaction can keep only version 3 in its output.

This reduces **space amplification** caused by stale data.

### 8.3. Clean Up Tombstones and Expired TTL Data When Safe

`DELETE` typically writes a deletion marker, and expired TTL makes data logically invalid. Compaction can discard markers and associated data **only when safe under system rules**.

In Cassandra, a replica may have missed a `DELETE`, so tombstone cleanup ties into grace periods and repair. In a snapshot/MVCC engine, retaining versions also depends on active snapshot readers and protection levels.

### 8.4. Maintain Strategy-Specific File Layouts

Some strategies group SSTables by size; some organize levels with minimal key overlap; some group by time window. Compaction builds and maintains that layout.

### 8.5. The Trade-Off: Reading and Writing Data Multiple Times

Compaction reads input files and writes output files. That creates **write amplification**, while consuming:

- Disk bandwidth/IOPS.
- CPU for merging, compression, and checksums.
- Buffers and metadata.
- Temporary disk space while new files coexist with old files.

Therefore, "compact as aggressively as possible" is not universally optimal.

## 9. Three Types of Amplification to Understand

### 9.1. Write Amplification

**Write amplification** captures how many more physical bytes are written than logical bytes written by the application.

One storage-layer measurement:

\[
\text{WA} =
\frac{\text{Total bytes written to device}}
{\text{Logical bytes written by application}}.
\]

Illustrative example:

~~~text
Application logical writes:     100 GB
WAL and SSTable flushes:        180 GB
Additional compaction writes:   420 GB
Total measured bytes written:   600 GB
Observed WA:                      6
~~~

Numbers are illustrative only. WA varies by measurement layer (including/excluding WAL, replication, filesystem, compression), so compare results only when **numerator and denominator definitions match**.

### 9.2. Read Amplification

**Read amplification** can measure how many files, blocks, or physical bytes must be read for one logical request. A single point lookup inspecting many SSTables is an example.

~~~text
GET K -> check memtable
      -> Bloom S4
      -> Index S4
      -> Bloom S3
      -> Index S3
      -> Data block
~~~

This read path does more work than fetching a single matching block directly, even when Bloom filters skip many files.

### 9.3. Space Amplification

**Space amplification** is the extra storage consumed by multiple versions, tombstones, metadata, and compaction overhead, depending on definition.

Example:

~~~text
Live logical data:             200 GB
SSTables currently in use:     300 GB
Temporary during compaction:  +100 GB
~~~

Actual storage ratio fluctuates before, during, and after compaction. Without headroom for output files, compaction can stall with **disk full** even if the merged result would eventually shrink disk usage.

### 9.4. The Trade-Off Triangle

Optimizing writes with many small files can increase the files reads must inspect. Aggressive merging reduces file count and space while increasing bytes written. Some strategies favor reads; others favor writes or TTL data.

**No single strategy simultaneously minimizes read amplification, write amplification, and space amplification across all workloads.**

## 10. Size-Tiered Compaction Strategy (STCS)

### 10.1. Core Idea

**Size-tiered compaction** typically selects SSTables of similar sizes into a group and merges them together.

~~~text
S1  64 MB --\
S2  70 MB ---+--> Compaction --> SSTable approx. 270 MB
S3  66 MB ---+
S4  70 MB --/
~~~

Sizes and grouping thresholds here are illustrative, not fixed settings.

In Cassandra, **SizeTieredCompactionStrategy (STCS)** has specific parameters; behavior can differ across versions and configurations.

### 10.2. Benefits

- Can fit write-heavy workloads well.
- Merges in batches, avoiding constant rewriting at small levels.
- Relatively straightforward structure.

### 10.3. Limitations

- Many SSTables can overlap in key ranges.
- Point reads and range reads may need to check multiple files.
- Space amplification can stay high while shadowed old records wait for a matching compaction tier.
- Temporary disk headroom needed can be substantial when merging large files.

### 10.4. When to Consider STCS

Often considered when workloads are mostly writes, have few overlapping updates, or have relaxed read latency targets. Still, base decisions on your actual product, metrics, and data distribution—not just the label "write-heavy."

If data has uniform TTL and a time-series pattern, a time-window strategy may fit better under appropriate conditions.

## 11. Leveled Compaction Strategy (LCS)

### 11.1. Leveling Idea

**Leveled compaction** organizes data into levels, typically aiming to bound **key-range overlap among files within organized levels**.

Conceptual example:

~~~text
L0: [S1: A..Z] [S2: C..T] [S3: A..F]
      (may overlap)

L1: [A..F] [G..M] [N..T] [U..Z]
      (little or no overlap within level by design)

L2: [A..D] [E..H] [I..L] [M..P] [Q..T] [U..Z]
      (larger set; organized ranges)
~~~

Compacting from a smaller level into a larger level may pull in all target-level files with **overlapping key ranges**.

### 11.2. Benefits

- Read paths typically consult fewer files across non-overlapping levels.
- Can improve read amplification and bound stale overlapping versions.
- Often considered for latency-sensitive point and range read workloads.

### 11.3. Costs

- A key range at a deeper level can be rewritten repeatedly as data flows down from smaller levels.
- Write amplification can be higher than size-tiered compaction on update-heavy workloads.
- Compaction demands steady disk bandwidth.
- Overlapping L0 files or compaction backlogs can degrade both reads and writes.

### 11.4. A Level Does Not Mean "One File per Level"

Each level usually holds **multiple SSTables**. The goal is partitioning key ranges and capacities to bound overlap, not stuffing the whole database into one file per level.

### 11.5. When to Consider LCS

Frequent point/range reads, repeated updates to the same keys, and tight latency SLOs are common reasons to evaluate LCS. However, if compaction falls behind write rate, read benefits erode while write pressure rises.

## 12. Time-Window Compaction Strategy (TWCS)

### 12.1. Organizing by Time Windows

**Time-window compaction** groups data into time windows, typically suited for TTL/retention datasets written relatively steadily over time.

~~~text
Window 2026-11-12: [SSTables from this period]
Window 2026-11-13: [SSTables from this period]
Window 2026-11-14: [SSTables from this period]
~~~

Once an older window stabilizes and all its contents expire, the engine can drop data much more cleanly than from files mixing very old and brand-new records.

In Cassandra, **TimeWindowCompactionStrategy (TWCS)** has specific behavior and parameters. Do not confuse schema-level time bucketing with storage-level TWCS: they solve related problems at **two different layers**.

### 12.2. Suitable Conditions

TWCS is commonly evaluated for:

- Telemetry/time-series data.
- Time-ordered event logs.
- Relatively uniform TTL retention.
- Older data rarely updated after a window closes.

### 12.3. Late Writes and Out-of-Order Data

If events keep arriving with old timestamps, or old keys are updated across windows, files across different windows may hold related versions that do not merge under initial assumptions.

This can prevent clean whole-file expiration, create lingering tombstones/versions, and hurt read expectations. Workloads with late-arriving events or historical backfills must evaluate TWCS carefully.

### 12.4. Non-Uniform TTL

If a single file holds both 7-day TTL records and 2-year TTL records, the entire file cannot simply be dropped when the 7-day data expires. Mixed retention undermines window-based cleanup.

### 12.5. TWCS Does Not Replace Repair

Even when time-ordered data helps compaction, deletes and TTL in replicated systems must still obey tombstone safety, grace periods, and repair rules.

## 13. Universal Compaction and Other Variants

Some engines like RocksDB support **universal compaction** or other heuristics/modes. They select sorted runs by count, size, or overlap to balance write, read, and space costs.

Cassandra/ScyllaDB also offer additional strategies and versions; names and capabilities are not strictly equivalent to RocksDB's compaction styles.

When reading configuration documentation, verify:

- Which engine is this mechanism for?
- Are files grouped by size, level, time window, or another heuristic?
- Is changing strategies live on populated tables supported?
- Does switching configurations trigger a massive backfill/rewrite?
- What version-compatibility limits apply?

Never copy RocksDB parameters directly into Cassandra configs or vice versa merely because both belong to the LSM family.

## 14. Conceptual Comparison of Strategies

| Dimension | Size-tiered | Leveled | Time-window |
|---|---|---|---|
| Primary file grouping | Similar size | Levels and key ranges | Time windows |
| Relative fit | Write-heavy workloads | Read-oriented workloads needing bounded overlap | Time-series/TTL with clear time alignment |
| Read amplification | Can rise with many overlapping files | Generally better bounded when levels are healthy | Depends on query and window count |
| Write amplification | Can be lower for some workloads | Can be higher due to cross-level rewrites | Depends on late updates and write patterns |
| Space amplification | Can be substantial between large merges | Structure bounds overlap, still needs temp space | Beneficial when windows expire uniformly |
| Key risks | Many files, huge compactions, temp space | Compaction backlog and write pressure | Late writes, mixed TTL |

This is a **directional** guide, not a quantitative guarantee. Outcomes depend on engine, compression, file sizes, update ratio, key distribution, cache, replicas, and storage media.

## 15. Tombstones: Why Can't `DELETE` Just "Drop the Row from the File"?

### 15.1. Replicas May Still Hold Older Data

Suppose key K lives on three replicas:

~~~text
Replica A: K = active, timestamp=100
Replica B: K = active, timestamp=100
Replica C: K = active, timestamp=100
~~~

Replica C goes offline. A and B receive `DELETE`:

~~~text
Replica A: tombstone K, timestamp=110
Replica B: tombstone K, timestamp=110
Replica C: K = active, timestamp=100
~~~

If A and B purge the tombstone **before C is repaired**, C can reintroduce the old data during synchronization. This is the risk of **data resurrection / zombie data**.

### 15.2. Deletion Markers Must Live Long Enough

In Cassandra, `gc_grace_seconds` governs how long tombstones are retained before becoming eligible for garbage collection, alongside other rules. Pair it with repair schedules and operational procedures so relevant replicas do not miss deletions.

**Never lower `gc_grace_seconds` arbitrarily** just to speed up compaction or reduce tombstones, as it can compromise correctness.

### 15.3. Compaction Must Not Purge Tombstones Unconditionally

A compaction merging only a subset of SSTables may not cover every file still holding older versions of a key. If the tombstone is dropped from output while an uncompacted file still holds an old version, later reads can see deleted data again.

Hence, engines must enforce rules over **file scope, timestamps, grace periods, snapshots, replicas/repairs, and metadata** before safely dropping tombstones.

### 15.4. TTL Also Creates Stale Data Cleanup Needs

CQL example:

~~~sql
INSERT INTO activity_by_device_day (
    device_id, activity_day, occurred_at, event_id, payload
) VALUES (
    'D17', '2026-11-14', '2026-11-14T09:00:00Z',
    550e8400-e29b-41d4-a716-446655440001, 'reading'
) USING TTL 2592000;
~~~

The value 2,592,000 seconds equals 30 days calculated as $30 \times 24 \times 3600$. Assume the table and keys have already been created accordingly.

After the TTL elapses, data expires under Cassandra semantics, yet physical cleanup does not happen at the exact instant the 30-day clock hits zero.

### 15.5. Hinted Handoff and Anti-Entropy Repair

Hinted handoff helps forward mutations to temporarily unavailable replicas, though hints have limited retention. When a replica is disconnected for longer periods, **anti-entropy repair** is critical for converging state, including `DELETE` markers.

Grace periods, compaction, and repair must be designed as one unified decision, not three independent knobs.

## 16. TTL Data and Time-Series: Aligning Schema with Storage

### 16.1. A Daily Partitioned Table

Example:

~~~sql
CREATE TABLE activity_by_device_day (
    device_id text,
    activity_day date,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY (
        (device_id, activity_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

The partition key `(device_id, activity_day)` supports queries per device/day and bounds partition growth. If a single device emits millions of events per day, evaluate finer buckets or sharding rather than assuming one day is always small enough.

### 16.2. Schema Bucketing Differs from Compaction Windows

**Schema bucketing** partitions logical rows using keys such as `deviceId` and `activityDay`.

**Compaction windows** group SSTables by time at the storage engine layer.

The two mechanisms complement each other, yet are not identical. Partitioning a table by day does not automatically group SSTables by day; you must select an appropriate compaction strategy if the engine supports it and the workload fits.

### 16.3. Retention by Event Time or Ingest Time?

Suppose an event occurred on day 1 but arrives on day 40, while retention policy is 30 days from event time.

If the application applies a fresh 30-day TTL upon ingest, the record stays longer than policy allows. Define explicit rules:

- Drop already-expired events, or
- Compute remaining TTL relative to event time if valid, or
- Route to an archive area with its own policy.

Late writes are not solely a business concern—they also disrupt time-window compaction layouts.

### 16.4. Historical Updates

If older events are frequently modified, the same key can produce versions across SSTables written at different times. Under TWCS, evaluate this carefully because the assumption of nearly immutable past windows breaks down.

A truly **append-mostly** workload generally fits much better than one continually rewriting data from months ago.

## 17. Compaction Backlogs and Their Impact on Writes

### 17.1. When Flushes Outpace Compaction

Suppose the system generates new SSTables faster than compaction clears them:

~~~text
Flush generates:     500 MB/min
Compaction handles:  300 MB/min
Deficit:             200 MB/min
~~~

Over time, pending files or bytes accumulate. The system may experience:

- Rising read amplification due to overlapping files.
- Rising disk usage.
- Higher CPU and I/O consumption for compaction.
- **Write stalls/throttling** per engine protection rules.
- Degraded p95/p99 latency.

This is a conceptual illustration. "Compaction MB/min" is not directly 1:1 with "flush MB/min" when a logical byte gets rewritten multiple times across levels; always consult actual engine metrics.

### 17.2. Write Stalls

Many LSM engines intentionally slow down or pause writes temporarily when:

- Too many immutable memtables await flushing.
- Level 0 has too many files.
- Compaction cannot keep up.
- Memory or disk crosses thresholds.

Write stalls are often a safeguard against prolonged overload, not a random bug to turn off at all costs.

### 17.3. Backpressure

When write demand persistently exceeds storage capacity, the pipeline needs backpressure:

~~~text
Client requests
      |
      v
Bounded ingestion queue
      |
      v
Storage writes
      |
      v
Flush + compaction
~~~

Control producer rates, queue bounds, retries, timeouts, and idempotency. Merely enlarging memory buffers without increasing disk throughput only delays a bigger failure later.

## 18. Free Space and Compaction

### 18.1. Compaction Needs Space for Output Files

A compaction job may read 120 GB of SSTables and write a new file set while old files must remain until state transitions safely.

During that window, disk usage can **spike temporarily**. If the filesystem is nearly full, compaction can run out of space to finish, even though the output after dropping old versions would occupy less space long term.

### 18.2. No Universal Reserve Percentage Exists

Free-space needs depend on:

- Compaction strategy.
- Size and count of selected files.
- Old vs. new compression ratios.
- Concurrent compactions.
- Snapshots or hard links pinning old SSTables.
- Disk placement and engine cleanup policies.

Never prescribe "keep exactly 10% free disk" as a universal rule. Monitor **peak temporary space** and consult specific storage engine guidelines.

### 18.3. Snapshots and Immutable Files

In some engines, snapshots hold references or hard links to immutable SSTables. Consequently, compaction creating new files **does not automatically free** bytes from old SSTables while snapshots still reference them.

When disk usage fails to drop after compaction, check snapshot retention and other pins before assuming compaction failed.

## 19. Compression and Checksums in SSTables

### 19.1. Block-Level Compression

SSTables typically compress blocks/files per engine design. Compression shrinks disk footprint and sometimes reduces bytes read, trading CPU for decompression.

~~~text
Logical data       1,000 MB
Compressed blocks    450 MB
Metadata              30 MB
--------------------------------
Stored approx.       480 MB
~~~

This is an illustrative example, not a default compression ratio.

### 19.2. Why Can Compaction Change Compressed Size?

During merging, data is reordered and old records may be dropped; blocks are rebuilt with a different distribution of values. Compression ratios can shift even if live logical record count barely changes.

### 19.3. Checksums and Data Corruption

Checksums detect certain block/file corruption during reads or verification. They do not replace replication, backups, or data-recovery processes—checksums detect errors rather than providing a healthy copy.

If an SSTable is corrupt, recovery usually relies on product tools: repair, restore, or specialized verification/repair utilities. Never hand-edit bytes inside an immutable file with an editor.

## 20. Durability: WAL, Flush, Compaction, Replication, and Backup

### 20.1. A Write Path Has Multiple Protection Layers

Example:

~~~text
Client sends mutation
  |
  +--> WAL/commit log per durability policy
  |
  +--> Memtable
  |
  +--> Replica ACK per consistency/durability level
  |
  +--> Flush to SSTable
  |
  +--> Compaction later
~~~

This diagram illustrates concepts only; exact ACK and `fsync` timing depend on the product.

Do not confuse:

- **Durability of an ACKed write:** preserving mutations per contract across crashes/failovers.
- **Flush:** writing memory contents to disk files.
- **Compaction:** reorganizing files and reclaiming obsolete data when safe.
- **Replication:** maintaining copies across nodes/regions per policy.
- **Backup:** ability to restore state from historical copies.

### 20.2. Replication Does Not Replace Backups

If an application accidentally `DELETE`s a table, that deletion can replicate to every replica. Replication helps survive node loss, not restore state prior to an accidental delete.

Backups and snapshots serve a different goal: historical recovery. Still, restoring an old backup requires reapplying legitimate deletion decisions made after that snapshot so deleted user data does not resurface improperly.

### 20.3. SSTable-Based Backups

Immutability lets engines take snapshots by referencing finalized files. Yet snapshot files alone may be insufficient to recover to a specific point if un-flushed mutations remain in logs; use the engine's backup and WAL archiving workflow.

Never copy random SSTables from a live node and treat them as a consistent backup, especially in distributed systems.

### 20.4. Crash Recovery

A conceptual recovery sequence:

1. Read metadata to identify committed SSTables.
2. Ignore or clean up incomplete flush/compaction files per engine protocol.
3. Open valid SSTables.
4. Replay needed mutations from the WAL.
5. Reconstruct memtable/index metadata as designed.
6. Rejoin replication/repair to converge data if needed.

This is not a manual recovery runbook. Real recovery depends on the engine and must use official product mechanisms.

## 21. Systems Using Immutable Structures with Different Details

### 21.1. Cassandra

Apache Cassandra combines memtables, commit logs, SSTables, compaction strategies, and repair within a distributed wide-column database. This lesson maps directly to many Cassandra concepts.

However, Cassandra typically models data at the **cell/column/partition** level with timestamps and TTLs. Never assume each SSTable holds only "one key → one JSON value."

### 21.2. ScyllaDB

ScyllaDB implements many wide-column/LSM/SSTable concepts similar to Cassandra, while differing technically in runtime, I/O scheduling, compaction, shard-per-core architecture, and version-specific features.

Never copy thread counts, memory settings, or admin assumptions verbatim from Cassandra to ScyllaDB without verifying product documentation.

### 21.3. RocksDB

RocksDB is an embedded LSM-family key–value storage engine using WAL, memtables, and SSTables with its own compaction styles and options.

RocksDB does not automatically provide **distributed replication/consensus** simply because it uses SSTables; distributed guarantees come from the system built around it.

### 21.4. HBase

HBase uses MemStore, HFiles, WAL, and minor/major compaction aligned with its distributed storage architecture. HFile is conceptually a sorted/immutable file format, yet its protocols, layout, and repair differ from Cassandra.

### 21.5. MongoDB and Redis

MongoDB/WiredTiger typically uses B-trees with checkpoints and journaling under its own architecture; never claim every MongoDB document update creates a new SSTable awaiting LSM compaction.

Redis primarily stores data in memory with persistence options like RDB and AOF. Redis also has rewrite/compaction mechanics in related layers, yet they are not equivalent to Cassandra's LSM compaction.

**Rule:** Before tuning compaction parameters, confirm which storage engine your system actually runs.

## 22. Comparing LSM and B-Tree Fundamental Trade-Offs

| Dimension | Typical LSM/SSTable | Typical B-tree |
|---|---|---|
| Write path | Write log/buffer, emit sorted runs, merge later | Update tree-organized pages/indexes, usually with logging |
| Small random writes | Can batch into sequential writes | May update pages at scattered locations, depending on cache |
| Point reads | May consult memtable and multiple runs/files | Typically traverses tree to the leaf page holding the key |
| Range scans | Merges sorted runs; can perform well | Traverses ordered leaf pages |
| Old versions | Can persist until compaction/GC | Uses engine-specific reclamation/MVCC |
| Space cleanup | Compaction and GC of tombstones/old versions | Page management, vacuum/cleanup per engine |
| Background cost | Compaction I/O and CPU | Page splits, checkpoints, vacuum, or other work |

This is a directional comparison, not a claim that "LSM always writes faster than B-tree" or "B-tree always reads faster than LSM." Caching, compression, flash storage, workload, concurrency, query range, and engine optimizations can invert real-world outcomes.

## 23. Monitoring Compaction in Operations

### 23.1. Important Metrics

| Metric | Meaning |
|---|---|
| SSTable count per table or level | More files can increase read overhead |
| Pending compaction tasks/bytes | Backlog size |
| Compaction throughput | Rate of processing/rewriting data |
| Flush frequency and duration | Path from memtable to disk |
| Immutable memtable count | Flush pressure on supporting engines |
| WAL/commit-log size | Unprotected data awaiting flush per engine rules |
| Read amplification / file checks | Cost of inspecting multiple files per read |
| Write amplification / bytes rewritten | Background write cost |
| Tombstone scans/warnings | Deletion markers pressuring queries |
| Disk free and temporary peak | Ability for compaction to finish |
| Read p50/p95/p99 | Read-path latency |
| Write p50/p95/p99, stall time | Write latency and backpressure |
| CPU/disk utilization | Resource contention between traffic and compaction |
| Repair backlog/health | Replica and tombstone safety |

### 23.2. One Metric Alone Is Not Enough

"Having 1,000 SSTables" does not automatically mean trouble if they span many tables, partitions, or organized levels. Check:

- Do files overlap in key ranges?
- Are queries mostly point reads or range scans?
- How well are Bloom filters and index summaries performing?
- Are reads examined per query and latencies climbing?
- Is the compaction backlog growing steadily?

Likewise, a compaction pass rewriting hundreds of GB can be normal after a strategy change or rebuild, yet alarming if it repeats continuously under steady workload.

### 23.3. Trend-Based Alerting

Watch these signals together:

~~~text
SSTable count rising continuously
  + pending compaction bytes rising
  + write stalls rising
  + free disk shrinking
  + p99 read latency rising
~~~

This combination suggests compaction is falling behind. Diagnose whether the bottleneck is disk throughput, CPU, compaction config, a write spike, snapshots pinning files, or another issue.

## 24. Choosing Strategies by Real Workload

### 24.1. Workload A: Write-Heavy, Few Key Reads

~~~text
100,000 mutations/sec
80% new INSERTs
15% UPDATEs
5% DELETEs
Mostly point lookups
~~~

Measure flush speed, write amplification, file count, and lookup p99. A write-saving strategy looks attractive, yet if reads end up inspecting too many files, cost simply shifts onto the read path.

### 24.2. Workload B: Read-Heavy, Overlapping Updates

~~~text
20,000 mutations/sec
Frequent UPDATEs across the same 1M keys
200,000 GETs/sec
Tight read p99 SLO
~~~

A strategy that strictly limits file overlap may be worth prioritizing even with higher rewrite volume. Measure write stalls and disk bandwidth so background work does not overwhelm the system.

### 24.3. Workload C: Telemetry with TTL

~~~text
Millions of new events per day
Mostly time-ordered appends
Relatively uniform 30-day TTL
Reads target recent events
~~~

Time-window compaction can make sense in engines that support it when late writes do not break window assumptions. Design partition/time buckets, late-event handling, and repair policies together.

### 24.4. Workload D: Historical Data Updated Frequently

~~~text
2 years of activity retained
Customers routinely edit or backfill records 3–6 months old
Long range queries
Different TTLs across record types
~~~

Do not pick TWCS merely because records carry timestamps. Updating old history and mixing TTLs undermines window-based cleanup.

### 24.5. Don't Optimize Averages Alone

A system averaging 3 ms latency that spikes to hundreds of ms at p99 during every large compaction may miss its SLO. Benchmarks must include **active compaction periods**, not just idle-background runs.

## 25. Example Calculation of Write Load and Capacity

A service writes 1,000 events/sec, each averaging 1 KB of **logical data** using 1 KB = 1,000 bytes.

In one day:

\[
1,000 \times 86,400 = 86,400,000\ \text{events}.
\]

Logical volume:

\[
86,400,000 \times 1,000
= 86,400,000,000\ \text{bytes}
= 86.4\ \text{GB/day}.
\]

This is volume before compression, replication, indexes, WAL, and compaction.

Suppose the workload shows **single-node write amplification = 4** under your chosen measurement definition; physical bytes written at that node are several times higher than logical bytes sent to it. Do not multiply 86.4 GB × 4 and call that steady-state disk occupancy: **WA measures cumulative writes over time**, not live retained disk usage.

With replication factor RF=3, total cluster storage also depends on replica placement, compression, and topology. Separate:

- **Daily logical ingest bytes**.
- **Physical bytes written/day**.
- **Current live data bytes**.
- **Occupied disk including old versions, tombstones, snapshots**.
- **Peak free-space headroom required during compaction**.

Capacity plans that look only at ingest volume miss substantial background costs.

## 26. Hands-On Exercises

### Exercise 1. Distinguishing Flush and Compaction

Given:

~~~text
Memtable: K1=V3, K2=V1
SSTable S1: K1=V1
SSTable S2: K1=V2, K3=V1
~~~

Tasks:

1. Describe the memtable flush step.
2. List the files that may simultaneously contain `K1` after the flush.
3. Explain what problem compaction addresses.
4. Contrast the conditions for dropping old versions of `K1` when no snapshot exists versus when a snapshot needs an older version.

**Hint:** Flushing writes a new SSTable; it does not merge S1 and S2.

### Exercise 2. Bloom Filters

An SSTable does not contain key K, yet its Bloom filter returns "possibly present."

1. Is this a false positive or a false negative?
2. What must the engine do next?
3. Why do Bloom filters still save disk reads despite occasional errors in this direction?
4. How does increasing bits per key affect RAM and false-positive rate?

### Exercise 3. K-Way Merge

Three sorted runs:

~~~text
S1: A@1, C@1, E@1
S2: A@3, B@2, D@2
S3: B@4, C@5, F@2
~~~

Assume the number after `@` is a version and the highest version always wins, with no snapshots or tombstones.

Produce the merged key–version sequence in key order. Then explain why "highest version wins" here is a **modeling assumption**, not a universal rule for every storage engine.

### Exercise 4. Choosing Size-Tiered vs. Leveled

A system has:

- 90% point-lookup reads.
- Frequently updated keys.
- Very tight read p99 SLO.
- SSDs with finite write endurance.

Explain why LCS may be worth considering, while identifying compaction/write-amplification costs that must be measured before deciding. Never answer simply "LCS is always better."

### Exercise 5. Time-Series and Late Writes

A time-series sensor table uses a 30-day TTL, yet 20% of events arrive via backfill after 45 days.

1. Which TWCS assumptions are violated?
2. If retention is measured by event time, how should events arriving after 45 days be handled?
3. How does daily schema bucketing differ from storage-layer compaction windows?
4. Which metrics should be measured before changing strategies?

### Exercise 6. Zombie Data

A Cassandra RF=3 cluster: nodes A and B receive a tombstone for K while node C stays offline long-term holding old K. Compaction on A and B purges the tombstone before C is repaired.

1. How can K resurrect?
2. How do `gc_grace_seconds` and anti-entropy repair interact here?
3. Why is hinted handoff insufficient in all cases?
4. Why should you not set `gc_grace_seconds=0` to fix slow tombstone scans?

### Exercise 7. Calculating Ingest Traffic

A system ingests 1,500 events/sec, each 2 KB using 1 KB = 1,000 bytes.

1. How many events per day?
2. How many logical GB/day?
3. If observed physical write amplification is 5, how many physical bytes are written under that measurement definition?
4. Why is the answer to #3 not the final disk capacity needed for storage?
5. What additional costs must be added for replication, snapshots, and compaction?

### Exercise 8. Investigating a Compaction Backlog

A dashboard shows:

~~~text
SSTable count:         rising steadily
Pending compaction:    rising
Disk usage:            92%
Write stall time:      rising
Read p99:              rising
Snapshot retention:    14 days
~~~

Outline an investigation plan: verify workload, compaction metrics, I/O/CPU, pinned snapshot files, temporary free space, current config, and risk levels. Contrast **load shedding** with manually **deleting SSTable/WAL files** on disk.

### Exercise 9. Post-Crash Durability

A mutation was ACKed by the API, yet the memtable had not flushed when the node lost power.

1. Which mechanism can recover the mutation?
2. What conditions on the WAL/commit log are required for the ACK to be truly durable?
3. How does replication help if the node is permanently destroyed?
4. Why should compaction not be treated as what determines all durability properties?

### Exercise 10. Designing an Experiment

Design an A/B benchmark for two compaction strategies on a dataset with:

- 40% new INSERTs.
- 50% repeated UPDATEs across keys.
- 10% DELETEs.
- 70% point reads, 30% range reads.

Specify how to keep workloads equivalent, warm-up duration, read/write/compaction metrics, how to observe background runs, stopping criteria, and why short runs cannot be trusted alone.

## 27. Common Misconceptions

| Misconception | Reality |
|---|---|
| An SSTable is a table you can edit directly like a CSV file | SSTables are typically immutable; updates create new mutations |
| Each key lives in only one SSTable | Multiple files can hold versions for the same key |
| Flush equals compaction | Flush writes memtables to files; compaction merges existing files |
| Unflushed writes are always lost on crash | Depends on WAL/commit log, `fsync`, and durability contract |
| Appending to WAL means `fsync` already finished | Depends on configuration and ACK mechanics |
| Compaction creates exactly one SSTable | It can emit multiple output files |
| Compaction only shrinks disk usage | It also shapes layout, run count, and read amplification |
| A Bloom filter confirms a key definitely exists | It can have false positives; it returns "definitely not" or "possibly" |
| Deleting data immediately wipes bytes on disk | Tombstones, old versions, and snapshots may persist |
| Faster tombstone cleanup is always better | Can cause data resurrection when replicas missed `DELETE` |
| `gc_grace_seconds` is a record TTL | It is a separate concept governing safe tombstone GC |
| TWCS is always best for any timestamped data | Late updates and mixed TTLs undermine its benefits |
| LCS is always faster than STCS | Reads may improve, yet write cost and backlogs can be higher |
| WA = 4 means disk needs exactly 4× live data size | WA measures cumulative bytes written over time, not occupied disk |
| Replication replaces backups | An accidental delete replicates to all replicas too |
| Having many SSTables always hurts equally | Must inspect levels, overlap, caches, Bloom filters, and query shape |
| You can manually delete SSTable/WAL files when disk is full | Extremely dangerous; use official engine procedures |

## 28. Summary

**SSTables and immutable structures** form the foundation of many LSM-tree NoSQL storage engines. Instead of mutating old data files in place on every write, the engine buffers new writes in a memtable, protects them with a WAL/commit log per durability policy, and flushes them to sorted on-disk files.

The read path coordinates the memtable and SSTables, using indexes, metadata, and Bloom filters to skip unneeded files and reconciling valid versions. **Compaction** periodically merges files, reduces overlap, purges obsolete versions and tombstones when safe, and maintains a layout suited to the workload.

The core trade-offs are:

1. **Fast writes by creating new files** require downstream merge work later.
2. **Lowering read amplification** typically trades off higher write amplification and temporary disk space.
3. **Size-tiered, leveled, and time-window** strategies serve different workloads; there is no universal winner.
4. **Tombstones and repair** protect deletion semantics in replicated clusters; compaction must never drop deletion evidence too soon.
5. **Flush, compaction, durability, replication, and backups** have distinct responsibilities and must be designed and monitored together.
6. **Real efficiency must be measured** via SSTable counts, backlogs, disk bytes, p95/p99, stalls, TTL, snapshots, and update patterns over time.

The final question is not merely "Does compaction shrink disk space?" but: **"Under our real workload, how does creating immutable files shift read, write, storage, deletion-safety, and fault-tolerance costs—and when can data be merged while preserving the exact semantics observed by users?"**
