# The LSM-Tree Structure: In-RAM Buffers and Sorted Files

In the **External-Memory Data** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we study how to organize data when the entire dataset cannot fit in RAM. The module builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; it also develops skills in analyzing invariants, operations, and time and space complexity to choose structures suited to each problem.

An **LSM-tree** (*Log-Structured Merge-tree*) is a data structure designed for heavy write workloads. Instead of updating an arbitrary location on disk after each change, an LSM-tree batches changes in RAM, flushes them out as sorted files in batches, and merges those files in the background. This approach turns many small random writes into large sequential writes suited to external storage devices.

## 1. The Problem: Data Larger Than RAM

Suppose a service stores hundreds of millions of key-value pairs, such as order IDs and order statuses. On each update, the program needs to locate the key, replace the old value with the new value, and ensure data is not lost if the machine shuts down unexpectedly.

If all data fits in RAM, a balanced search tree or hash table can handle lookups and updates quickly. But when data is larger than RAM, the structure must reside on SSD or disk. At that point, the cost of accessing a data block from storage is typically much larger than CPU comparisons or computations.

One on-disk layout may optimize for reading a page and modifying it in place. However, scattered updates can generate many small writes at different locations. An LSM-tree chooses another strategy:

1. Accept changes into an ordered structure in RAM.
2. Append change records to a log so recovery is possible after a crash.
3. When the buffer fills up, sort and write an immutable data file.
4. Merge sorted files in batches to bound the number of places to check during reads.

In the external-memory model, we care about the number of data block reads or writes between RAM and storage devices. An LSM-tree aims to leverage sequential access and batching to reduce random I/O cost. In exchange, a record may be written to disk multiple times across merge stages.

## 2. Main Components

An LSM-tree typically consists of several cooperating components. Exact names and implementation details vary across systems, yet their core roles are similar.

### 2.1. Memtable: Mutable Data Region in RAM

The **Memtable** is an in-memory data structure used to accept the latest writes. It is commonly implemented using a skip list or balanced search tree. The key point is that the memtable maintains key order so it can emit a sorted stream of records when flushed to disk.

For example, after writes for keys in the order **m**, **a**, **t**, the memtable can store and iterate them in order **a**, **m**, **t**. This ordering lets the flush step write data sequentially on disk.

Some systems use multiple memtables: one active memtable accepting writes and one or more frozen memtables waiting to be written out as files. Frozen memtables do not accept new updates, so the flush process can iterate them safely.

### 2.2. WAL: Sequential Write-Ahead Log

The **WAL** (*Write-Ahead Log*) is an append-only log. Before acknowledging a write as durable, the system typically writes a description of the operation to the WAL. When restarting after a crash, the system reads the log and replays operations not yet fully reflected in the data files.

A typical write flow is:

1. Write the change record to the WAL.
2. Update the memtable in RAM.
3. Acknowledge to the application according to the system's durability policy.

The acknowledgment policy may require syncing the WAL to storage before replying, or batching multiple records and syncing periodically. This choice affects latency and protection against power loss. Therefore, do not assume all LSM-trees sync to disk the same way.

The WAL and memtable solve two different problems: the WAL supports crash recovery, while the memtable serves fast lookups and updates in RAM.

### 2.3. SSTable: Sorted String Table File

When a memtable reaches its size threshold, the system flushes it into an **SSTable** (*Sorted String Table*). An SSTable is an immutable data file containing records sorted by key. Once created, the system does not directly edit a record inside that file; a new change is written to the memtable and later appears in a new SSTable.

An SSTable typically contains:

- Data blocks containing sorted key-value pairs.
- A block index to roughly locate where a key resides.
- Minimum and maximum key bounds of the file.
- Optionally a Bloom filter to quickly test whether a key may exist.
- Metadata for integrity verification and file management.

Because keys are already ordered, the system can locate a key via the index and read a small number of relevant blocks. When scanning a key range, it can also read blocks in that range sequentially.

### 2.4. Storage Levels

SSTables are typically organized into multiple levels, commonly labeled L0, L1, L2, ... Each level has its own capacity rules and key-overlap rules.

- **L0** usually receives new SSTables flushed from memtables. Files in L0 may have overlapping key ranges.
- **L1 and below** in leveled organization are usually arranged so that key ranges of files within the same level do not overlap. Thus, a key usually needs to check at most one candidate file per level.
- Lower levels typically have larger target total capacities than the level above by a growth factor.

An LSM-tree does not strictly have to use a single level scheme. Some systems use a tiered organization with multiple overlapping files at the same level. Regardless of the scheme chosen, the shared goal is balancing write cost, read cost, and space overhead.

## 3. Invariants to Maintain

To read data accurately while background flush and compaction run, an LSM-tree must maintain several invariants.

1. **Order within each SSTable:** records within a file are sorted by key under a consistent comparison rule.
2. **Created files are immutable:** a published SSTable is not modified in place. New changes create new records in the memtable and future files.
3. **Version ordering:** if a key is written multiple times, the system must know which version is newer. Each operation is typically tagged with a sequence number or monotonically ordered timestamp.
4. **Manifest consistency:** metadata tracking active SSTables must be updated in a crash-recoverable manner. An unpublished temporary file must not be treated as official data.
5. **Deletions leave a trace:** when deleting a key that already exists in an older file, the system must write a tombstone to shadow the old value until compaction can safely remove both the deletion marker and the related older versions.

The versioning invariant is especially important. A key can simultaneously appear in the memtable, L0, and lower levels. On a read, the system must return the latest valid version, not simply the first record it finds.

## 4. Path of a Write Operation

Consider updating the key **order-42** to status **shipped**.

### Step 1: Write to WAL

The system appends a record describing the change to the end of the WAL. Appending is usually friendlier to storage devices than seeking and modifying a scattered location.

### Step 2: Update the Memtable

The memtable inserts or replaces the current version of the key. If the memtable is a skip list or balanced tree, finding the position and updating typically costs O(log M), where M is the number of records currently in the memtable. Specific data structures determine constant factors and performance traits.

### Step 3: Freeze a Full Memtable

Upon exceeding the threshold, the current memtable is switched to read-only. A new memtable is created to continue accepting writes. A background process iterates the frozen memtable in key order and creates a new SSTable.

### Step 4: Flush to an SSTable

Records are written as a sorted stream. The new file usually appears in L0. Once the file and related metadata are durably recorded, the WAL segments covering those flushed operations can be reclaimed according to the system's log-management rules.

### Step 5: Compaction

A background process selects a set of SSTables, reads them in key order, merges the sorted streams, and writes out new SSTables at the target level. Only after the output files are safely published are the old input files removed from the manifest and reclaimed.

This flow can be summarized as follows:

~~~text
Application
   |
   v
WAL (append-only) ---> Crash recovery
   |
   v
Memtable in RAM
   |
   | reaches threshold
   v
Frozen Memtable
   |
   | flush in key order
   v
New SSTable in L0
   |
   | background compaction
   v
SSTables in lower levels
~~~

Key insight: an update does not have to locate and overwrite the old record on disk immediately. The new record is added to a new data stream; cleaning up old versions happens later.

## 5. Path of a Read Operation

Suppose the application needs to read key **order-42**. The latest value may reside in several places, so the system searches in priority order from newest to oldest.

A typical read sequence:

1. Check the active memtable.
2. Check frozen memtables not yet flushed.
3. Check L0 SSTables in an order likely to hold newer versions.
4. Check lower levels according to their organizational rules.
5. Compare sequence numbers or version metadata of found entries, and return the latest valid version.

For each SSTable, the system may use a Bloom filter to skip files guaranteed not to contain the key. If the filter indicates the key might exist, the block index helps locate the data region to read. A Bloom filter can return false positives, meaning it says "possibly present" even if the key does not exist; it must not return false negatives if built and queried properly.

If the newest version is a tombstone, the read result is that the key has been deleted. The system must not fall back and return an older value just because it found one in another SSTable.

### Reading a Key Range

For a query like "read all keys from **order-100** to **order-199**", each relevant data source provides a sorted stream. The system can open those streams and merge them in key order, similar to the merge step in merge sort. If the same key appears in multiple streams, only the newest version is emitted; a tombstone excludes the key from results.

The cost of a range scan depends on the number of blocks read, the number of streams merged, and the number of returned records. Thus, LSM-trees support range queries thanks to key ordering, even though a query may need to combine data from multiple SSTables.

## 6. Compaction: Merging Sorted Files

**Compaction** is the process of selecting input SSTables, merging them in key order, and writing out new output SSTables. Because each input is already sorted, merging can use a technique similar to merge sort's merge step.

For example, suppose two files contain:

~~~text
File A: (a, 1), (c, 3), (f, 6)
File B: (b, 2), (c, 30), (e, 5)
~~~

When merged, the system produces a sorted key stream:

~~~text
(a, 1), (b, 2), (c, 30), (e, 5), (f, 6)
~~~

If the version in B is newer than the version in A, the old `(c, 3)` record is dropped from the output. This example assumes no old snapshot needs to read the earlier version; real systems must retain versions still needed by snapshots, transactions, or history retention policies.

Compaction also handles tombstones. A tombstone can only be dropped when the system guarantees no older record can remain visible to a valid read. Removing a tombstone too early can cause an old value in another file to "resurrect."

### Two Common Strategies

| Strategy | Organization | Characteristics |
|---|---|---|
| Tiered | Group several similarly sized files and merge them into a larger file | Reduces data rewrites in some configurations, yet may have to check many files during reads |
| Leveled | Maintain levels with increasing target capacities; compaction pushes data to the next level and resolves overlapping key ranges | Usually reduces candidate files during reads, yet may rewrite data more times |

No single strategy is best for every workload. Practical configurations must balance read/write ratios, data size, allowable latency, disk space, and capacity to run background compaction.

## 7. Time, I/O, and Memory Analysis

To avoid confusion, separate CPU cost in RAM from I/O cost between RAM and disk. Let:

- N be total number of stored records.
- M be maximum or approximate number of records in a memtable.
- S be number of records or data size in files compacted in one batch.
- B be average number of records in an I/O block.
- K be number of records returned in a range query.

| Operation | In-RAM / CPU cost | Typical I/O cost |
|---|---|---|
| Insert or update in tree/skip-list memtable | Usually O(log M) | Append to WAL; may be batched |
| Memtable flush | Iterate and emit sorted stream, usually O(M) if memtable is ordered | Sequential write of data corresponding to the memtable |
| Lookup key in one SSTable | Search index and inspect block; usually logarithmic in block count | Read one or a few blocks if well-indexed and uncached |
| Lookup key across levels | Check candidate sources and compare versions | May incur multiple block reads depending on level count and filters/caches |
| Key range scan | Merge sorted streams; usually processes read records | Read blocks covering the query range from relevant files |
| Compaction | Merge sorted streams, usually O(S) in input records | Batch read inputs and batch write outputs; data may be rewritten multiple times over its lifetime |

Numbers in the table represent a typical model, not guarantees for every implementation. Caches, index structure, block size, level count, and compaction strategy all affect actual cost.

### Write Amplification

**Write amplification** is the ratio between the amount of data actually written to storage and the amount of data the application requested to write. A record may be written to the WAL, flushed into an SSTable, and then read and rewritten across multiple compaction cycles. Therefore, total bytes written to disk can be much larger than bytes sent by the application.

### Read Amplification

**Read amplification** describes the amount of data or number of files/blocks that must be examined to answer a query. If a key might exist in multiple SSTables, the system may need to inspect multiple sources. Bloom filters, indexes, caches, and compaction help reduce this cost.

### Space Amplification

**Space amplification** is the physical storage capacity used compared to the current logical data size. Multiple versions of the same key, tombstones, and input/output files coexisting temporarily during compaction can inflate storage usage. After compaction finishes and old files are reclaimed, excess space usage drops.

### RAM Usage

RAM is typically allocated for:

- Active memtable and memtables waiting to flush.
- Block buffers and caches.
- SSTable indexes or metadata.
- Bloom filters.
- Compaction coordination structures and background tasks.

Thus, an LSM-tree does not eliminate the need for RAM. It bounds the active mutable data in RAM and uses disk to hold the larger dataset.

## 8. Why Are Bloom Filters and Indexes Helpful?

If every read had to open every SSTable to search for a key, I/O counts would grow rapidly as file count increases. Two auxiliary structures commonly reduce this work.

A **Bloom filter** is a probabilistic structure using a bit vector and multiple hash functions. When checking a key:

- If the filter answers "definitely not present," the system can skip that SSTable.
- If the filter answers "possibly present," the system proceeds to check the index and data.
- False positives can occur; false negatives cannot occur if the filter is constructed and queried properly.

Bloom filters excel at quickly ruling out files that do not contain a key, though they do not replace source data and cannot return values.

A **block index** stores boundary keys or positions of data blocks. Instead of scanning an entire SSTable, the system finds the block that may contain the key and reads that block. Some implementations use a sparse index: storing a marker only once per group of records, saving RAM while accepting a short scan inside the block.

These two structures illustrate combining multiple data structures: bit vectors and hash functions for Bloom filters, arrays or trees for indexes, and sorted data blocks for SSTables.

## 9. Lifecycle Example of a Key

Suppose initially key **user-7** has value **basic**.

1. Application writes **user-7 = basic**. WAL records the operation and the memtable holds the new version.
2. The memtable fills up and flushes. An L0 SSTable contains **user-7 = basic**.
3. Application updates **user-7 = premium**. The new record goes into the WAL and memtable; the old SSTable still holds **basic**.
4. When reading **user-7**, the system finds version **premium** in the memtable and returns it because it is newer.
5. The next memtable flushes into another SSTable. Two SSTables now both contain **user-7**.
6. Compaction merges the files. If no snapshot needs the old version, output only keeps **premium**; the old files are later reclaimed.

If step 3 is a delete operation, the memtable writes a tombstone. On reads, the tombstone shadows the **basic** value in the older SSTable. Compaction permanently drops the tombstone only when it is safe to conclude no older record remains to be shadowed.

The example shows that an LSM-tree tolerates multiple versions coexisting for a period of time. Versioning rules and compaction work together so applications always observe a consistent logical state.

## 10. When to Choose an LSM-Tree?

An LSM-tree is often suitable when:

- The application has a high write rate and can batch writes.
- Data is larger than RAM and stored on SSDs or external storage.
- Queries are primarily key lookups or ordered key-range scans.
- The application tolerates background compaction and can dedicate I/O resources to it.
- The system can tune trade-offs among write amplification, read amplification, and space amplification.

An LSM-tree may be less suitable when read latency must remain highly stable at all times, compaction competes for I/O with the primary workload, or data continuously mutates in ways demanding in-place updates. Measure real workloads rather than relying solely on the structure's name.

### High-Level Comparison with B-Trees

| Criterion | LSM-tree | On-disk B-tree / B+-tree |
|---|---|---|
| Writes | Written to WAL and memtable, then flushed/compacted in batches | Can update the page holding the key and related pages |
| Key reads | May check multiple sources or levels | Follows path from root to leaf |
| Range scans | Merges sorted streams | Sequentially traverses linked leaves or adjacent pages |
| Background cost | Compaction can rewrite data | Tree balancing and page writes on updates |
| Common strengths | Write-heavy workloads, batched sequential writes | Structured page reads and updates, more predictable query latency in many designs |

This table is a directional comparison. B-trees also have write-optimized variants, and LSM-trees have many compaction strategies. Final decisions depend on workload, hardware, and latency requirements.

## 11. Design Bugs and How to Reason About Them

When implementing or operating an LSM-tree, watch out for bugs that can corrupt data or degrade performance:

- **Reading stale versions:** finding a key in the first SSTable and returning immediately without checking newer versions in other sources.
- **Mishandling tombstones:** dropping a deletion marker before all related older records have been safely merged.
- **Unsafe file publication:** deleting input files before output files and updated metadata are durably recorded.
- **Letting compaction fall too far behind:** file counts and key overlap grow, forcing reads to perform far more I/O.
- **Choosing an unordered memtable:** if the memtable does not support key-ordered traversal, flushing incurs extra sorting cost.
- **Measuring only RAM write latency:** writes may look fast initially while accumulating heavy compaction later; measure background latency and total bytes written too.

A good analysis practice is tracing a key across its entire lifecycle: WAL, memtable, SSTable, reads, compaction, and file reclamation. At each step, ask which invariant protects data, how many places the data may exist, and whether the step consumes RAM or I/O.

## 12. Self-Check

1. Why does an LSM-tree record changes in a memtable and flush to SSTables instead of modifying a record directly on disk?
2. How do the roles of the WAL and memtable differ?
3. Why must SSTables be sorted by key?
4. A key appears in the memtable and three SSTables with different sequence numbers. Which version must the system pick?
5. How do tombstones prevent old values from reappearing?
6. How can compaction increase write amplification and space amplification while running?
7. When a Bloom filter returns "possibly present," what must the system do next?
8. For a write-heavy workload with random key reads, which metrics would you monitor to evaluate an LSM-tree configuration?

When answering, separate in-RAM CPU cost from I/O counts, and clearly explain the roles of key ordering, versioning, and compaction. These are the core ideas behind how LSM-trees handle large datasets under high write volume.
