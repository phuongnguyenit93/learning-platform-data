# I/O Cost, Locality, and Trade-Offs Between Read, Write, and Space Amplification

## 1. Why doesn't storage performance depend only on device speed?

A program may request to read 2 KB of data, yet the system must read an entire 16 KB page, follow several index pages, or inspect multiple data regions before locating the needed record. Similarly, a 4 KB logical update can cause a database management system to write to a log, write a data page, and rewrite data files during merging. Actual I/O volume can therefore be much larger than the amount of data requested by the application.

**I/O cost** is the resources and time required to move data between storage layers and memory. This cost depends on access count, data size, sequential vs. random access pattern, latency, bandwidth, queueing, and cache effectiveness.

**Locality** describes a program's tendency to re-access recently used data or access data located near recently accessed regions. Good locality makes caches effective and reduces trips down to slower storage layers.

Three amplification metrics commonly used to evaluate storage systems are:

- **Read amplification:** the amount of physical reading or internal reads needed to satisfy a logical read.
- **Write amplification:** the amount of writing at lower layers relative to the logical data actually changed by the application.
- **Space amplification:** the physical storage space consumed relative to the valid logical data size.

These three quantities trade off against each other. A design that reduces read counts may have to write extra data or keep extra copies; a design that writes very efficiently may require more reads to locate data. Thus, no storage structure is optimal for every workload.

In **Computer Science System Foundations**, this topic connects memory, filesystems, storage devices, data structures, and database management systems. It explains why index design, data layout, caching, and compaction directly impact both performance and operational cost.

## 2. Path of an I/O request

A read or write request typically traverses multiple layers. Depending on the OS, DBMS, and configuration, some layers may be bypassed or combined.

~~~mermaid
flowchart TD
    APP["Application / Query"]
    DB["DB Buffer Pool or Page Cache"]
    OS["OS Page Cache and Filesystem"]
    BLK["Block Layer and I/O Queue"]
    CTRL["Controller / Device"]
    MEDIA["SSD, HDD, or Remote Storage"]

    APP --> DB --> OS --> BLK --> CTRL --> MEDIA
    MEDIA --> CTRL --> BLK --> OS --> DB --> APP
~~~

On reads, the system may find data in an application cache, the database buffer pool, or the OS page cache. Only on cache misses does the request descend to lower layers. On writes, data may be buffered temporarily in memory, written to a write-ahead log (WAL), and later written to data pages or merged into storage files.

An application-level read call therefore does not necessarily correspond to a device read. Nor does a logical write necessarily correspond to a single physical write. When analyzing performance, you must identify which layer you are measuring.

For instance, a database reporting 100 pages read from the buffer pool does not mean the SSD read 100 pages. Part or all of those pages may already have been in RAM. Conversely, an SSD controller may perform internal operations not directly visible to the OS.

## 3. Components of I/O cost

The time of an I/O request can be analyzed conceptually into components:

\[
T_{\text{I/O}} =
T_{\text{queue}} + T_{\text{service}} + T_{\text{transfer}}
\]

Where:

- \(T_{\text{queue}}\): time the request waits in line to be processed.
- \(T_{\text{service}}\): time the device or storage layer takes to service the request.
- \(T_{\text{transfer}}\): time to transfer the data, depending on size and bandwidth.

This is a simplified mental model for reasoning about latency. Real systems can have overlapping processing stages, multiple queues, and multiple cache layers.

### 3.1. Latency, IOPS, and bandwidth

Three commonly used metrics:

| Metric | Meaning | Best suited for observing |
|---|---|---|
| Latency | Time to complete a single request | Experience of an individual query or operation |
| IOPS | Number of I/O operations per second | Workloads with many small, often random requests |
| Throughput | Bytes transferred per second | Workloads reading/writing large or sequential blocks |

A device with high throughput may not handle workloads made of many small random requests well. Similarly, high IOPS does not guarantee low latency when queues grow too deep or the device is overloaded.

Latency should be viewed across multiple percentiles. p50 describes the median; p95 and p99 reveal the experience of slower requests. A system with low p50 but very high p99 may suffer from queueing, contention, or garbage collection.

### 3.2. Sequential vs. random access

- **Sequential:** reading or writing contiguous data regions in order. Devices and systems can often coalesce operations and exploit bandwidth.
- **Random:** accessing scattered locations. The system may need to issue many small requests and pay positioning or per-request overhead.

On HDDs, random access is expensive because the read/write head must seek to another track and wait for the platter to rotate into position. On SSDs, there are no mechanical heads so random access has less penalty, yet it is still bounded by IOPS limits, controller latency, queue depth, flash mapping, and garbage collection.

Therefore, shifting a workload from many small random reads toward clustered or sequential reads usually improves performance, especially when data exceeds cache size.

## 4. Data locality

Locality helps the system predict which data is likely to be used next and retain it in a faster tier.

### 4.1. Temporal locality

Data that was recently accessed is likely to be accessed again in the near future.

Examples:

- An account record read repeatedly within a session.
- The root index page of a B+ tree used across very many queries.
- A configuration or small lookup table used by many threads.

Caches exploit temporal locality by keeping accessed data in RAM. If reused before eviction, the system avoids a read from a slower layer.

### 4.2. Spatial locality

When a location is accessed, nearby locations are also likely to be accessed.

Examples:

- Reading a record often requires adjacent fields on the same page.
- Scanning a key range accesses consecutive data pages.
- An image processing loop reads neighboring pixels in contiguous memory.

Filesystems and devices typically transfer data in blocks or pages larger than the exact data requested by an application. Spatial locality ensures the extra bytes read are not wasted if the program soon uses neighboring bytes.

### 4.3. Sequential locality

Sequential locality is access in a steady, ordered progression, often viewed as an easily exploited case of spatial locality. When reading records in key order or writing sequential segments, the system can batch multiple operations into larger I/Os.

### 4.4. What happens with poor locality?

If a program continually jumps across large data regions, cached items may be evicted before reuse. The system must read many pages, generate many small I/Os, or cause memory contention.

For example, scanning a very large table in random order can cause heavy cache misses. If that same query can read data in key order or clustered by page, physical accesses can drop dramatically.

## 5. I/O units: logical bytes, pages, and blocks

An application may request a field of only a few bytes, while the database usually manages data in **pages**. The OS and storage device may in turn use different block or sector sizes.

Example:

- The application needs a 100-byte field.
- The record resides in a 16 KiB database page.
- The page is not in the buffer pool, so the entire page is read from below.
- Part of the page's data may be used by subsequent queries.

Reading 16 KiB to return 100 bytes is not necessarily wasteful: if neighboring records are accessed next, spatial locality leverages what was already read. But if only 100 bytes are used and that page is never visited again, the extra bytes increase read amplification.

Page size is a design choice:

- Larger pages reduce total page count and can aid sequential scans.
- Larger pages can increase wasted read/write bytes for small random record accesses.
- Smaller pages reduce unneeded data per access but can increase page counts, metadata, and index management overhead.

There is no single best page size for every workload; you must consider record size, query width, cache size, and access patterns.

## 6. Read amplification

Read amplification describes how much reading work is required at a lower layer to serve a logical read at an upper layer.

One byte-based definition:

\[
RA = \frac{\text{Bytes read at the measured layer}}
          {\text{Logical data bytes requested}}
\]

It can also be measured in read operations or pages instead of bytes, provided units and measurement boundaries are clearly stated. In some data structure literature, read amplification is also described as the number of locations or files that must be checked for a query. These measurements are related though not strictly identical.

For example, a query requests 2 KiB of data, yet the system must read 4 pages of 16 KiB each:

\[
RA = \frac{4 \times 16\text{ KiB}}{2\text{ KiB}} = 32
\]

By this byte metric, read amplification is 32x. If those pages are already cached, bytes read from the device may be lower; in that case, distinguish read amplification at the database engine layer from physical device reads.

### 6.1. Sources of read amplification

- Page size exceeding the data actually needed.
- Queries lacking suitable indexes and scanning many pages.
- Indexes requiring traversal of multiple levels or accessing data in scattered locations.
- Data split across multiple segments, runs, or partitions that must be checked.
- Fragmented records or widely dispersed layouts.
- Cache misses forcing the same data to be re-read from slower tiers.

### 6.2. Reducing read amplification

- Create indexes matching filter predicates and query ordering.
- Sort or cluster data by commonly accessed keys.
- Use covering indexes when beneficial to avoid extra data page reads.
- Keep hot data in the buffer pool or cache.
- Batch queries and perform range reads instead of issuing many random reads.
- Use Bloom filters or metadata to quickly skip regions guaranteed not to hold target keys.

Indexes can cut down the data read for queries, at the cost of increased storage space and write overhead. A covering index can avoid a primary table lookup, though updating the record may require updating the extra index as well.

## 7. Write amplification

Write amplification is the ratio between bytes written at a storage layer and logical bytes changed by the application.

\[
WA = \frac{\text{Bytes written to the measured layer}}
          {\text{Logical bytes updated}}
\]

If an application updates 10 MiB of data, yet the database issues 40 MiB of writes to the block device, write amplification at that boundary is:

\[
WA_{\text{engine}} = \frac{40}{10}=4
\]

Meaning the system writes 4 bytes at the block layer for every 1 logical byte changed.

### 7.1. Why does one update cause multiple writes?

- **Write-ahead log (WAL):** writing a recovery log before the data page is written to its main location.
- **Page writes:** updating one field can require rewriting the entire containing page.
- **Index maintenance:** changing a record can update one or more indexes.
- **Page splits:** full index pages may need to split, move, or allocate additional pages.
- **Compaction:** storage structures may rewrite old and new data into cleaner regions.
- **SSD garbage collection:** the device may have to copy valid flash pages before erasing and reusing an erase block.

### 7.2. Page writes and WAL

In a DBMS using a B+ tree, updating a record can modify both data pages and index pages. WAL is written first to guarantee recovery; data pages can be written later by checkpoints.

WAL increases write volume but provides durability and crash recovery. Turning off or weakening durable logging can lose committed data during power loss or crashes. Therefore, you should not reduce write amplification by skipping durability commitments when applications require committed data to survive failures.

### 7.3. Writes and compaction in LSM-trees

LSM-trees typically buffer new data in an in-memory memtable and flush it to immutable SSTable files. As SSTables accumulate, the system merges them across levels or tiers.

A record may be rewritten several times across compaction passes. This keeps data organized into sorted runs, improves sequential writes, and bounds structure size, at the cost of higher write amplification.

### 7.4. Write amplification at the SSD layer

SSDs store data in NAND flash. Flash typically writes in pages but erases in larger erase blocks. When some pages in a block are superseded, the device may have to read and copy valid pages to another block before erasing the old block.

Thus, physical NAND bytes written can exceed the bytes sent by the host to the SSD. Distinguish:

- Database engine write amplification: bytes written by the engine to the OS/block device vs. logical bytes.
- Device write amplification: NAND bytes written inside the SSD vs. host bytes sent to the device.

If measured over the same workload and matching boundaries, the two factors can be multiplied to estimate combined amplification. Do not add counters across layers if they double-count the same operation.

## 8. Space amplification

Space amplification compares the physical storage occupied by the system against the volume of valid logical data.

\[
SA = \frac{\text{Physical storage space used}}
          {\text{Valid logical data size}}
\]

If live logical data is 100 GiB, yet data files, indexes, metadata, and temporary storage occupy 130 GiB:

\[
SA = \frac{130}{100}=1.3
\]

The system has a space amplification of 1.3x under the chosen measurement scope.

In practice, clearly define which components count toward physical space. Some measurements only count storage engine data; others may include indexes, WAL, backups, deleted-but-unreclaimed data, and slack space inside pages.

### 8.1. Sources of space amplification

- Pages or blocks retaining slack space for future updates.
- Auxiliary indexes and metadata.
- Unreclaimed old records or versions.
- Overlapping SSTables across LSM-tree levels.
- Internal fragmentation in files or filesystems.
- Retained WALs, snapshots, checkpoints, or data copies.
- Redundant data or replication.

Replication is typically a system-level redundancy and availability cost. It can be included in whole-system capacity ratios, though it should be separated from a storage engine's internal space amplification for fair comparison.

### 8.2. Reducing space amplification

- Compress data and indexes.
- Delete or expire data under retention policies.
- Run compaction or vacuum to reclaim obsolete versions.
- Tune fill factors or choose suitable page sizes.
- Remove rarely used indexes.
- Drop expired snapshots or copies according to policy.

Compression reduces disk space and I/O bytes, at the expense of CPU for compression/decompression. Compaction reclaims old data, though it consumes I/O and increases write amplification while running.

## 9. The three amplifications and their trade-offs

The three quantities should be viewed together:

| Metric | Question | If too high |
|---|---|---|
| Read amplification | How much data must be read to answer a request? | Slow queries, heavy I/O, wasted bandwidth and cache |
| Write amplification | How much data must be written per logical update? | Higher write latency, write bandwidth use, and SSD wear |
| Space amplification | How much storage is needed to hold logical data? | Wasted storage, poor cache efficiency, higher storage cost |

Reducing one metric often increases one or both of the others:

- Keeping extra copies or indexes lowers read amplification but raises space and write amplification.
- Append-only writes cut random write costs, yet require compaction and can raise read/space amplification.
- Aggressive compaction reduces runs to read and reclaims space, yet increases write volume.
- Compression reduces space and transferred bytes, yet increases CPU and can complicate random access.
- Large pages can aid sequential scans yet increase wasted reads on small queries.

The design goal is not to force every factor to 1 under all conditions. The goal is to optimize total cost for the workload, latency targets, durability, capacity, and hardware budget.

## 10. B+ trees and LSM-trees: two classic trade-offs

B+ trees and LSM-trees are two common database structures. They organize data and handle reads/writes differently.

### 10.1. B+ trees

B+ trees keep sorted keys in pages. Internal pages guide searches; leaf pages contain keys and pointers or data. Leaf pages are usually linked to support range scans.

~~~mermaid
flowchart TD
    R["Root page"]
    A["Internal page"]
    B["Internal page"]
    L1["Leaf page 1"]
    L2["Leaf page 2"]
    L3["Leaf page 3"]
    R --> A
    R --> B
    A --> L1
    A --> L2
    B --> L3
~~~

With a balanced tree, key lookups traverse a number of page levels typically growing logarithmically with page count. The buffer pool can hold frequently accessed root and internal pages, keeping device reads low for hot queries.

In-place updates rewrite the page containing the record. When a page fills up, the B+ tree may split and update related pages. WAL is typically used to recover changes.

Typical traits:

- Clear structure for key lookups and range scans.
- Can cache upper-path pages effectively.
- Updates can cause random writes and page splits.
- Secondary indexes increase space usage and write maintenance cost.

### 10.2. LSM-trees

LSM-trees accumulate changes in memory and flush them as immutable SSTable files, typically sorted by key. Files are organized into levels or tiers and merged via compaction.

~~~mermaid
flowchart TD
    W["Write request"]
    M["Memtable in RAM"]
    L0["SSTable / Level 0"]
    L1["Level 1"]
    L2["Level 2"]
    W --> M -->|"flush"| L0
    L0 -->|"compaction"| L1
    L1 -->|"compaction"| L2
~~~

Fast writes to the memtable and sequential flushes avoid many small random writes. However, a key can exist across multiple runs until compaction merges them. Queries may need to check multiple places, creating read amplification.

Bloom filters help determine when an SSTable definitely does not contain a target key, avoiding unnecessary reads. A Bloom filter can return "possibly present" when the key is absent (false positive), but must never return "not present" if the key actually exists (no false negatives under proper operation). Thus, it cuts down opening SSTables that lack the key; when the filter reports "possibly present," the engine still checks the actual data.

### 10.3. General comparison

| Aspect | B+ tree | LSM-tree |
|---|---|---|
| Writes | Page updates, WAL, possible splits | Memtable writes, flushes, and compaction |
| Point reads | Follow tree page path | May inspect multiple runs/levels |
| Range scans | Strong with ordered leaf pages | Good when merging sorted runs, cost depends on run count |
| Read amplification | Typically stable with tree height and cache | Can grow with run/level count |
| Write amplification | Page rewrites, index maintenance, WAL | Compaction may rewrite data multiple times |
| Space amplification | Page slack, indexes, fragmentation | Old versions and runs awaiting compaction |
| Typical workload fit | Key lookups, updates, and mixed queries | Write-heavy, continuous ingest, tolerant of compaction |

This is a general comparison. Actual results depend on implementation, dataset size, cache sizing, compaction level, record width, and read/write ratio.

## 11. Compaction: trading extra writes for fewer reads and less space

Compaction is the process of merging or reorganizing data regions. In an LSM-tree, compaction typically reads input SSTables, discards obsolete versions per MVCC/retention rules, and writes new SSTables.

Compaction can:

- Reduce the number of runs queries must inspect, lowering read amplification.
- Remove old records or eligible tombstones.
- Lower space amplification.
- Produce cleaner, key-ordered files and ranges.

However, compaction also reads and writes large amounts of data. When running concurrently with application workloads, it can contend for bandwidth, raise queue depth, and increase tail latency.

### 11.1. Leveled and tiered compaction

Two common strategies tend toward different trade-offs:

- **Leveled compaction:** levels are generally organized so key ranges within a level overlap minimally. Point queries may check fewer files, but data may be rewritten across multiple merge passes.
- **Tiered compaction:** retains multiple runs per tier and merges less frequently. It can reduce compaction write volume, though queries may check more runs and need more temporary space.

| Strategy | Read amplification trend | Write amplification trend | Space amplification trend |
|---|---|---|---|
| Leveled | Lower | Higher | Usually lower after compaction |
| Tiered | Higher due to multiple runs | Lower | Can be higher while retaining multiple runs |

These are tendencies, not absolute guarantees across all implementations. Systems offer many variants and compaction policies.

### 11.2. When compaction falls behind

If new write rates exceed compaction capacity for extended periods, the number of runs and pending merge data can grow. The system may:

- Consume additional temporary storage space.
- Have to check more SSTables during reads.
- Experience rising read amplification.
- Hit write stalls or write throttling to protect the system.
- Suffer higher latency due to resource contention from compaction.

Therefore, monitor incoming data creation rate against compaction rate, not just final disk usage.

## 12. Caches and locality reduce physical I/O

Caches store copies of data in faster tiers. When a query needs data already cached, the system avoids lower-layer I/O.

Common cache layers:

- CPU cache: keeps cache lines close to CPU cores.
- OS page cache: keeps file pages in RAM.
- Database buffer pool: keeps data and index pages.
- Application cache: keeps frequently accessed results or objects.

Caching works well when workloads exhibit temporal or spatial locality. If the hot working set fits in cache, hit ratios can be high. If random access spans more than the cache size, misses rise and the system must read from storage more often.

### 12.1. Caches do not eliminate read amplification at all layers

A query can have high read amplification inside the storage engine without generating much physical I/O if most data is already in RAM. Conversely, cache misses can turn internal reads into physical device I/Os.

Therefore, distinguish:

- Logical read amplification at the engine layer.
- Cache hits/misses in the buffer pool or page cache.
- Physical bytes and IOPS actually issued to the device.

You cannot conclude a data structure has low read amplification simply because disk reads are low in a warm-cache benchmark.

### 12.2. Organizing data to leverage locality

- Sort data by keys frequently used in range scans.
- Place fields often read together close to one another.
- Use partitioning to limit the data region scanned.
- Avoid excessive random accesses when batching is possible.
- Choose appropriate page and batch sizes.
- Size caches to the actual working set with suitable eviction policies.

Row stores are typically convenient when queries fetch many columns of a few records. Column stores can reduce bytes read when analytics only need a few columns across many records. However, columnar layouts can make single-record updates more complex or require extra structures; the choice depends on the workload.

## 13. Indexes: cutting reads at the expense of writes and space

An index is an auxiliary structure that helps find data without scanning the whole table. A query filtering on an appropriately indexed column might read a handful of pages rather than thousands.

However, every index has costs:

- Storage space for keys and pointers or included data.
- I/O to build and update the index.
- Cache memory to keep hot index pages resident.
- Maintenance overhead on inserts, deletes, and updates.

A secondary index can cut read amplification for read queries while increasing write amplification for update workloads and space amplification for the overall database.

### 13.1. Covering indexes

A covering index contains all fields a query needs to return. The engine can then satisfy the query directly from the index without reading primary table pages.

For example, a query needing customer ID and order status can be served from an index containing both fields. In return, the index is larger and must be updated whenever those fields change.

### 13.2. Choosing indexes by workload

Do not create an index merely because a column occasionally appears in a filter condition. Consider query frequency, selectivity, data size, update cost, and whether one index can serve multiple queries.

A rarely used index can increase disk usage, cache pressure, and write amplification without delivering meaningful benefit.

## 14. Quantitative example of the three amplifications

Suppose a service processes a batch of data updates:

- The application updates 10 MiB of logical data.
- The storage engine issues 40 MiB of writes to the block device.
- The SSD reports 60 MiB of NAND writes internally.
- Valid logical data occupies 100 GiB.
- Pages, indexes, metadata, and data awaiting reclamation occupy 130 GiB.

We have:

\[
WA_{\text{engine}} = \frac{40}{10}=4
\]

\[
WA_{\text{device}} = \frac{60}{40}=1.5
\]

If both measurements cover the same workload, time window, and aligned boundaries, the combined write factor is approximately:

\[
WA_{\text{total}} = 4 \times 1.5 = 6
\]

Meaning 10 MiB of logical updates results in roughly 60 MiB of NAND writes.

Space amplification is:

\[
SA = \frac{130}{100}=1.3
\]

If a query requests 2 KiB, yet the storage engine reads 64 KiB of pages from the measured layer, byte read amplification is:

\[
RA = \frac{64}{2}=32
\]

These numbers illustrate the calculation rather than default values for any specific database or SSD. In real measurements, keep units, measured layers, observation windows, and logical data definitions consistent.

## 15. Evaluating by workload type

A system can optimize differently depending on whether an application is read-heavy, write-heavy, or batch-analytical.

| Workload | Typically prioritized goal | Design directions to consider |
|---|---|---|
| Heavy point reads, few updates | Low read amplification and latency | Suitable indexes, caching, Bloom filters, key-ordered layout |
| Continuous writes, moderate key reads | Write amplification and write throughput | Append/LSM, batching, group commit, controlled compaction |
| Large analytical scans | Throughput and sequential locality | Column stores, partition pruning, large-block scans |
| Small dataset, repeated access | High cache hit rate | Keep working set in RAM, minimize round trips |
| Large dataset, tight storage budget | Low space amplification | Compression, retention, vacuum/compaction, index audit |
| Transactions needing high durability | Durability and predictable commit latency | WAL, proper fsync, group commit, power-loss-protected devices if required |

A choice suited to one workload may fit poorly for another. For example, append-only writes and compaction suit heavy write streams but may not be ideal for very low-latency point queries if too many runs accumulate.

## 16. How to measure and diagnose

To diagnose amplification, first define measurement boundaries. Comparing application-requested bytes with engine bytes read is one measurement; comparing engine bytes written with host bytes sent to the SSD is another.

A practical workflow:

1. **Characterize the workload:** read/write ratio, record size, query size, ops/sec, and randomness.
2. **Determine the working set:** total frequently accessed data and cache memory available for it.
3. **Measure across layers:** logical bytes, engine page reads/writes, cache hits/misses, block I/O, and device counters if available.
4. **Track latency percentiles:** p50, p95, p99 of queries and I/O; observe queue depth and wait times.
5. **Compute amplification:** use consistent units and windows to compute RA, WA, and SA.
6. **Locate amplification sources:** table scans, redundant indexes, page splits, compaction backlogs, stale data, or fragmentation.
7. **Change one variable at a time:** cache config, indexes, batching, pages, compaction, or compression.
8. **Re-run representative workload:** compare throughput, latency, space, CPU, and amplification before and after.

Useful metrics include:

- Logical reads and physical reads.
- Buffer pool hit ratio and page cache hit ratio.
- Bytes read/written, device IOPS, and throughput.
- Queue depth, await time, and utilization.
- SSTable/run counts, compaction bytes, and write stalls if using LSM.
- WAL bytes, checkpoints, and page flushes if using B+ trees or page-based engines.
- Live data size, indexes, temporary files, and data awaiting reclamation.
- CPU used for compression, decompression, and checksums.

A high hit ratio alone does not guarantee a healthy system: the cache might be large yet hot data still doesn't fit, or queries might scan too many pages even if all reside in RAM. Combine hit rates with latency, bytes read, and CPU time.

## 17. Common design mistakes

- **Measuring throughput only:** ignoring tail latency and queue wait times.
- **Looking only at application bytes:** failing to measure what the engine or device actually reads/writes.
- **Evaluating caches on a single warm run:** ignoring cold starts and realistic workloads.
- **Creating too many indexes:** speeding up a few queries while inflating storage and update overhead.
- **Compaction too slow:** runs and old data accumulate, raising read costs and space usage.
- **Compaction too aggressive:** competing for I/O with the main workload, raising write amplification and p99 latency.
- **Choosing pages too large or too small:** mismatching record sizes and access patterns.
- **Cutting writes by dropping durability:** risking committed data guarantees.
- **Comparing metrics across mismatched layers:** accidentally double-counting WAL, page writes, and NAND writes, or comparing different time windows.

## 18. Key takeaways

- I/O cost depends on operation count, data size, latency, throughput, queueing, and access patterns.
- Temporal locality and spatial locality allow caches and block reads to reduce slower-tier I/O.
- Read amplification is the reads at a measured layer relative to requested logical data.
- Write amplification is the writes at a measured layer relative to modified logical data.
- Space amplification is the physical space consumed relative to valid logical data.
- B+ trees generally provide clear page-based read paths but updates can cause random page writes; LSM-trees batch sequential writes but require compaction and can increase read amplification.
- Compaction reduces run counts and reclaims space, but consumes I/O and increases write volume.
- Indexes and caches reduce reads at the expense of storage space or maintenance overhead.
- Measure at the right layers and on realistic workloads; there is no single best storage structure for all systems.
