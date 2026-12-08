# B+ Tree Indexes and LSM Organization at the Storage System Level

## 1. Why do storage systems need index structures?

A data table can contain millions or billions of records. If every query had to read the entire dataset sequentially to find a key, processing time would grow with table size and generate massive disk read activity. An **index** is an auxiliary structure that speeds up locating data by organizing keys according to a searchable rule.

At the storage layer, two common structure families are the **B+ tree** and the **Log-Structured Merge Tree (LSM tree)**. A B+ tree maintains a balanced tree structure and updates pages in place in a controlled manner. An LSM tree organizes data into sequential write batches and later merges sorted files in the background. The two approaches yield different trade-offs in read latency, write throughput, write amplification, and maintenance cost.

In the Data Management chapter, this topic connects indexing to how storage systems use disk pages, buffers, write logs, data files, and recovery mechanisms. Understanding B+ trees and LSM trees helps explain why a query can read very few pages, why a single write can cause multiple physical writes, and why compaction can affect service latency.

## 2. Indexes and key order

Suppose an orders table has the fields:

~~~text
orders(order_id, customer_id, created_at, total)
~~~

If we frequently look up orders by `order_id` or look up a customer's orders chronologically, the database management system can build indexes on the corresponding columns. An index stores sorted keys along with information to locate records or subsequent positions.

For example, for the query:

~~~sql
SELECT *
FROM orders
WHERE customer_id = 42
ORDER BY created_at;
~~~

an index on `(customer_id, created_at)` can locate the key range for customer 42 and scan keys in chronological order. Indexes are beneficial when queries use conditions matching key order, though they consume space and must be updated when data changes.

### 2.1. An index does not replace the original data

An index is usually a supplemental structure. When a record is inserted, updated, or deleted, the system may need to update both the primary data and one or more indexes. A table with many indexes can make read queries faster while making write operations do extra work.

An index entry may contain:

- Sorted key value.
- Pointer to a child page or record.
- Record identifier, such as a row ID or primary key.
- Auxiliary information for filtering, checking, or navigation.

Specific designs depend on the DBMS. Some indexes store the full record directly (a clustered index or key-organized data layout); secondary indexes store the secondary key and a pointer to the record in another structure.

## 3. What is a B+ tree?

A **B+ tree** is a balanced multi-way search tree. Internal nodes primarily store separator keys and pointers to child nodes; records or pointers to records are stored in leaf nodes. Leaf nodes are typically linked together in key order to support range scans.

Key characteristics:

- The tree is always kept balanced by level; all leaf nodes reside at the same depth.
- Each node holds many keys and pointers, giving the tree a large breadth (high fanout).
- Separator keys in internal nodes guide searches; data in leaves supports point lookups and range scans.
- The tree is divided into pages sized appropriately for the storage system's I/O unit.

~~~mermaid
flowchart TD
    R["Root: 30 | 60"] --> A["Internal: < 30"]
    R --> B["Internal: 30 to < 60"]
    R --> C["Internal: >= 60"]
    A --> L1["Leaf: 5, 12, 18, 24"]
    B --> L2["Leaf: 30, 37, 45, 52"]
    C --> L3["Leaf: 60, 68, 75, 91"]
    L1 -. "leaf link" .-> L2
    L2 -. "leaf link" .-> L3
~~~

The diagram only illustrates key partitioning. A real B+ tree can have many keys per node, more levels, and specific splitting rules chosen by the DBMS.

### 3.1. Why does a B+ tree have high fanout?

In storage systems, a node is typically stored in a page, such as a 4 KiB, 8 KiB, or 16 KiB page. If each key and pointer takes only a few bytes, one page can hold dozens or hundreds of entries. A high branching factor makes the tree much shallower than a binary tree.

For example, with an average fanout of 100, three levels of branching can route to roughly one million leaf regions in an ideal estimate. The actual count depends on key size, page fill factor, metadata, and data distribution.

Tree height grows slowly as record count increases. Consequently, key lookups usually require a number of page reads equal to the tree height, and root or upper-level pages are frequently kept in the buffer cache.

### 3.2. Internal nodes and leaf nodes

Internal nodes store separator keys and pointers to key ranges. When searching for key `k`, the algorithm compares `k` against separator keys to choose the appropriate branch, then descends to the lower level.

Leaf nodes store keys at the bottom of the tree along with values or pointers to records. In many systems, leaves are linked in key order. After locating the first key in a range, the system can traverse subsequent leaves rather than starting over from the root for each key.

This makes B+ trees well suited for:

- Exact key lookups.
- Range queries, such as `created_at >= t1 AND created_at < t2`.
- Scanning data in key order.
- Prefix queries or multi-column queries when key ordering aligns.

## 4. Lookup, insertion, and deletion in a B+ tree

### 4.1. Key lookup

To find a key:

1. Start at the root node.
2. Compare the target key against separator keys.
3. Follow the pointer to the child node covering the matching key range.
4. Repeat down to the leaf node.
5. Search for the key inside the leaf node and retrieve the value or record pointer.

If a node is not yet in the buffer pool or page cache, the system must read that page from storage. Upper nodes are accessed frequently, giving them a strong chance of remaining cached.

### 4.2. Key insertion and node splitting

When inserting a new key, the system locates the appropriate leaf node and inserts the key entry in order. If the page has room, the operation can complete by updating the page. If the page is full, the B+ tree must perform a **split**:

1. Divide the key entries of the full node into two nodes.
2. Update leaf links if the split node is a leaf.
3. Promote the separator key and new pointer up to the parent node.
4. If the parent node is also full, continue splitting upward.
5. If the root must split, create a new root and increase tree height.

~~~mermaid
flowchart TD
    A["Leaf page is full"] --> B["Split key entries into two pages"]
    B --> C["Update links between leaves"]
    C --> D["Insert separator key into parent node"]
    D --> E{"Does parent have space?"}
    E -->|Yes| F["Done"]
    E -->|No| G["Split parent node and propagate upward"]
    G --> H{"Did the root split?"}
    H -->|No| D
    H -->|Yes| I["Create new root"]
~~~

Splits can cause a single write operation to trigger multiple page updates. The DBMS must coordinate tree updates with logging and recovery mechanisms to avoid structural corruption if power fails mid-operation.

### 4.3. Key deletion and merge/redistribution

When deleting a key, the system removes the entry from the leaf. If the node still meets the minimum fill level per tree rules, no structural changes are needed above. If the node becomes too sparse, the system may:

- **Redistribute:** borrow or rebalance keys from a sibling node and update the separator key in the parent.
- **Merge:** combine two nodes into one, removing the redundant pointer and separator key in the parent.

Merging can propagate upward, potentially even reducing tree height if the root is left with only one pointer. Some DBMSs choose to defer or avoid frequent merges because of structural update costs; details depend on the implementation.

## 5. B+ trees and range reads

A major strength of B+ trees is range scanning. Suppose an index is ordered by `(customer_id, created_at)`. To find customer 42's orders for a month:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
  AND created_at >= '2026-11-01'
  AND created_at <  '2026-12-01'
ORDER BY created_at;
~~~

The system locates the first matching entry by descending from root to leaf, then sequentially scans entries across subsequent leaves until keys exceed the target range. When leaves are linked in key order, this exploits sequential access.

Column order in a composite index matters greatly. An index on `(customer_id, created_at)` typically supports equality on `customer_id` combined with a range on `created_at`. A query filtering only on `created_at` may not effectively use that same index because keys are ordered by `customer_id` first.

### 5.1. Clustered and secondary indexes

In some DBMSs:

- A **clustered index** organizes data records in the order of the index key. Leaf entries can contain the actual record or row data.
- A **secondary index** is a separate structure storing the secondary key alongside the primary key or record location to find the underlying data.

If a query uses a secondary index but needs columns not present in that index, the system may have to perform an extra record lookup by primary key. A covering index that includes all required columns can avoid extra reads, at the cost of a larger index and higher write overhead.

Terminology and clustered index layouts vary across DBMSs. Do not assume all databases store row data in the exact same way.

## 6. What is an LSM tree?

A **Log-Structured Merge Tree (LSM tree)** is a family of storage structures optimized for heavy write workloads. Rather than updating a tree page in place at random locations on every write, the system typically writes sequentially to a log and an in-memory buffer, then flushes sorted key sets into immutable files on storage.

An LSM tree is not a single tree sitting entirely in RAM. It usually consists of several components:

- **Write-Ahead Log (WAL):** a log written beforehand to recover data if a process or server crashes.
- **Memtable:** an ordered in-memory structure holding the latest updates, typically a skip list or balanced tree.
- **Immutable memtable:** a memtable that is full and frozen while a new memtable accepts incoming writes.
- **SSTable** (Sorted String Table): an immutable file containing entries sorted by key.
- **Compaction:** the background process of merging SSTables to control file counts, discard obsolete versions, and organize data into levels.

### 6.1. Write path

A typical write path:

1. The application sends a write operation.
2. The system appends a record to the WAL per the configured sync policy.
3. The system updates the memtable in RAM.
4. When the memtable reaches a threshold, it becomes an immutable memtable; a new memtable is created to continue accepting writes.
5. A background process sorts and flushes the immutable memtable into an SSTable on storage.
6. The system can reclaim the corresponding WAL segment once data is durably persisted per recovery rules.

~~~mermaid
flowchart TD
    A["Write request"] --> B["Append to WAL"]
    B --> C["Update memtable"]
    C --> D{"Memtable at threshold?"}
    D -->|No| E["Continue accepting writes"]
    D -->|Yes| F["Freeze into immutable memtable"]
    F --> G["Create new memtable"]
    F --> H["Flush sorted by key into SSTable"]
    H --> I["Update metadata and storage state"]
~~~

Writing to the WAL is typically sequential, and updating the memtable happens in RAM. Flushing writes a new SSTable in key order sequentially, leveraging SSD/HDD throughput. This mechanism avoids many small random writes.

WAL and memtable serve different roles: WAL provides crash recovery; memtable serves fast queries for unflushed updates. A system can choose different WAL sync levels to trade off durability and latency. If writes are acknowledged before the WAL is durably persisted, a power loss can lose recently acknowledged updates; exact behavior depends on durability configuration.

### 6.2. SSTable

An **SSTable** is an immutable data file in which entries are sorted by key. Because key order does not change after the file is created, the system can build metadata such as:

- A sparse index mapping selected milestone keys to offsets in the file.
- A Bloom filter to quickly test whether a key might exist in the file.
- Metadata about the minimum and maximum key range.
- Checksums, compression details, and block structure.

SSTables are typically divided into blocks so partial data can be read instead of loading the entire file. Blocks can be compressed and cached individually. When looking up a key, the system uses metadata to locate the block and reads the block that may hold the key.

Immutable files reduce the need for in-place updates and simplify certain concurrency mechanisms. However, old and new versions of data can coexist across multiple SSTables until compaction merges them.

## 7. The read path in LSM

When reading a key, the system must find the latest version of that key. The read path typically checks:

1. The active memtable.
2. Unflushed immutable memtables.
3. SSTables capable of containing the key, in order of version or level priority.

If a key appears in multiple places, the system picks the latest version by sequence number or logical timestamp used by the implementation. A newer tombstone indicates the key was deleted, so the system must not return an older record residing in another SSTable.

~~~mermaid
flowchart TD
    A["Read key k"] --> B{"In memtable?"}
    B -->|Yes| C["Return latest version"]
    B -->|No| D["Check immutable memtables"]
    D --> E{"Found?"}
    E -->|Yes| C
    E -->|No| F["Identify SSTables that may contain k"]
    F --> G["Use Bloom filter and index"]
    G --> H["Read required block"]
    H --> I{"Suitable version found?"}
    I -->|Yes| C
    I -->|No| J["Return not found"]
~~~

If a key is not in the memtable, the system may need to check multiple SSTables. The number of files and how they are organized directly affect read latency. Caches, Bloom filters, and compaction help reduce the number of disk reads needed.

### 7.1. Bloom filters

A **Bloom filter** is a probabilistic structure used to test whether an element might belong to a set or definitely does not belong to it. For a key:

- If the Bloom filter answers **not present**, the system can skip that SSTable.
- If the Bloom filter answers **possibly present**, the system must still check the index and data inside the SSTable.

A Bloom filter can produce **false positives** (reporting possible presence when the key does not exist), but cannot produce false negatives if built and used properly. Thus, it avoids futile reads while never replacing actual data verification.

Filter size and number of hash functions affect the false-positive rate and memory usage. Configuring filters is a trade-off between RAM, metadata size, and SSTable read counts.

### 7.2. Range reads in LSM

Because SSTables are ordered by key, range scans can locate the starting block and read subsequent blocks sequentially. However, data may span multiple SSTables and key versions may overlap. The system must merge multiple sorted streams, select the latest version, and discard appropriate tombstones.

Consequently, range queries in LSM may have to read and merge data from multiple files. Cost depends on compaction strategy, level count, key overlap, and caching.

## 8. Compaction: merging sorted files

**Compaction** is the background process of reading one or more SSTables, merging entries in key order, and writing new SSTables according to the system's strategy. Once the new files are safely published, the input files can be reclaimed.

Compaction helps:

- Reduce the number of files the read path must inspect.
- Coalesce multiple versions of the same key.
- Discard overwritten old versions once no longer needed for snapshots.
- Discard tombstones once it is certain no older data remains to be shadowed.
- Organize data into levels with size or key-range rules.

Compaction consumes CPU, RAM, storage bandwidth, and I/O. It may re-read and re-write bytes that the application only wrote once. If incoming write rates exceed compaction capacity over a long period, files can accumulate, increasing read latency or forcing write throttling.

### 8.1. Leveled compaction

In **leveled compaction**, SSTables are organized into levels. Each level typically has a total size limit; when exceeded, selected files are merged down into the next level. In many common leveled designs, files within a level from L1 onward have non-overlapping key ranges, making it easier to pinpoint which file to read. Level L0 can usually contain overlapping files because they are flushed independently from memtables.

Advantages:

- The number of files and ranges to check for a key can be tightly controlled.
- Point reads are generally more predictable once leveled compaction keeps up.

Trade-offs:

- Some data can be read and rewritten multiple times as it moves across levels.
- Write amplification can be high.
- Compaction can generate substantial I/O load and compete with application requests.

### 8.2. Tiered / size-tiered compaction

In **tiered compaction** (also called size-tiered in some systems), multiple files of similar size are grouped and merged together when a threshold is reached. Files within the same tier can have overlapping key ranges.

Advantages:

- Typically reduces how many times data is rewritten compared to leveled compaction on certain workloads.
- Well suited for write-throughput-oriented workloads that can tolerate more overlapping files.

Trade-offs:

- A key may need to be checked across more files.
- Read amplification and temporary space usage can increase.
- Large compactions can cause noticeable I/O spikes.

No single compaction strategy is optimal for every workload. Systems may offer multiple policies, rate limits, or per-level tuning.

## 9. Deleting data in LSM: tombstones

Because SSTables are immutable files, a delete operation generally does not modify every file containing the key in place. Instead, the system writes a newer **tombstone** (deletion marker) to mark the key as deleted.

When reading a key, the system compares versions and tombstones. If the tombstone is newest, the result is that the key does not exist, even if an older SSTable still holds a record. During compaction, the tombstone can be removed once the system ensures no older version or snapshot needs it to return correct results.

Removing a tombstone too early can cause old data to reappear if an older SSTable has not been merged yet or an old copy is restored. Therefore, tombstone reclamation conditions must account for levels, snapshots, replicas, and system consistency rules.

## 10. Read, write, and space amplification

When comparing B+ trees and LSM trees, look at three kinds of amplification:

- **Read amplification:** how many physical pages, blocks, or files a logical query must read.
- **Write amplification:** how many physical bytes are written to storage per byte written by the application.
- **Space amplification:** how much more physical space is consumed compared to logical live data due to old versions, metadata, fragmentation, or temporary compaction space.

These metrics depend on workload and implementation. They are not fixed constants of each structure.

### 10.1. Read amplification

In a B+ tree, a lookup typically traverses a few node levels; if upper levels are cached, disk reads can be low. Range queries continue scanning leaves in order.

In LSM, a read may check the memtable and multiple SSTables. Bloom filters, sparse indexes, and compaction reduce the files/blocks that need reading. If many overlapping files exist, read amplification can rise.

### 10.2. Write amplification

In a B+ tree, writing a key can modify a leaf page and occasionally parent pages during splits/merges. Because page updates can involve random writes, cost depends on page size, caching, WAL, checkpoints, and durability settings.

In LSM, data is written to the WAL and memtable, then flushed to SSTables; afterward, compaction may read and rewrite data across multiple levels. Sequential writes boost throughput, but compaction makes total physical bytes written exceed the bytes sent by the application.

### 10.3. Space amplification

B+ trees can have empty space inside pages due to fill factors and fragmentation; allocated but partially filled pages still consume space.

LSM can simultaneously hold multiple versions of the same key, tombstones, and input/output files during compaction. Once compaction finishes and snapshots no longer need old data, excess space can be reclaimed.

## 11. Comparing B+ trees and LSM trees

| Criterion | B+ tree | LSM tree |
|---|---|---|
| Write model | In-place page updates with WAL and buffer/cache | Write WAL, update memtable, flush SSTables, and compact |
| I/O pattern | Can generate random page writes | Typically favors batched sequential writes |
| Point reads | Traverse tree levels down to leaf | Check memtable and candidate SSTables |
| Range reads | Strong thanks to ordered, linked leaves | May need to merge multiple SSTable streams |
| Heavy write loads | Split and page-write costs can be significant | Usually high write throughput, traded against compaction |
| Read amplification | Typically tied to tree height and secondary lookups | Can grow with SSTable and level count |
| Write amplification | Depends on page updates, WAL, and splits | Depends on compaction strategy and level count |
| Extra space | Page slack and index structures | Old versions, tombstones, and compaction files |
| Typical workload fit | Read-heavy, range queries, and direct updates | Write-heavy, large datasets, tolerant of background compaction |

Do not conclude that LSM is always faster for writes or B+ trees are always faster for reads. Outcomes depend on read/write ratio, record size, key distribution, query width, hardware, caching, and operational tuning.

## 12. Durability and crash recovery

Both B+ trees and LSM trees require mechanisms to ensure storage structures can recover after sudden process termination or power loss. A common mechanism is **Write-Ahead Logging (WAL)**: recording change descriptions to a log before writing corresponding data pages to their main locations.

### 12.1. WAL with B+ trees

In a B+ tree system, an update can modify a leaf page, parent page, or multiple pages during a split. The WAL stores enough information so the system can redo committed changes or undo uncommitted changes per the DBMS recovery protocol.

The write-ahead rule requires relevant log records to be persisted durably before corresponding data pages are written to the device in the required order. On restart, the system reads the checkpoint and WAL to bring pages back to a consistent state.

### 12.2. WAL with LSM

In LSM, the WAL records updates before or alongside updating the memtable. If the machine stops before the memtable is flushed to an SSTable, the system can replay the WAL to recover confirmed updates. Once flushing completes and metadata is safely published, older WAL segments can be reclaimed per checkpoint rules.

Immutable SSTables make publishing new files easier to manage, though atomic metadata and version-swapping procedures are still needed to avoid referencing incomplete files or deleting files still in use.

WAL does not automatically mean every write is durable. The system must explicitly define when logs are flushed, use `fsync` or equivalent mechanisms, group commit, and the durability guarantees promised to applications.

## 13. Concurrency, snapshots, and data versioning

Multiple queries and updates can run concurrently. The system must ensure readers never observe half-modified structures and transactions obey their committed isolation levels.

In B+ trees, the system can use latches or short-term locks to protect page structures during reads, writes, or splits. Transaction locks handle logical data isolation at the transaction level; the two lock types solve different problems. Some implementations use latch coupling or crabbing to descend the tree while safely holding necessary nodes during modifications.

In LSM, immutable SSTables favor snapshots because a query can continue referencing a stable set of files and metadata version throughout its read. Memtables and SSTables can hold multiple versions of the same key. Sequence numbers or logical timestamps determine which version is visible in a snapshot.

A system with MVCC (Multi-Version Concurrency Control) can retain multiple record versions so snapshot-reading transactions see a consistent state. Compaction may only discard old versions once no active snapshot or transaction needs them. Exact mechanisms vary across DBMSs, and not every LSM implements MVCC the same way.

### 13.1. Consistency during compaction

Compaction usually runs in the background concurrently with queries and new writes. When producing output SSTables, the system must ensure:

- Output files are complete and have valid checksums before publication.
- New metadata versions reference the correct output file set.
- Input files are only reclaimed once no readers or snapshots still reference them.
- Necessary key versions and tombstones are preserved.

These rules allow running readers to continue using the old version while new readers see the new file set, without losing data or improperly reading duplicates.

## 14. Choosing a structure by workload

No single index structure is optimal for every application. Choosing between a B+ tree and an LSM tree should start with access characteristics:

| Workload characteristic | Consideration |
|---|---|
| Many exact-key queries and in-place updates | B+ tree can fit well with direct read paths and stable tree depth |
| Many key-ordered range queries | B+ tree is often advantageous due to linked leaves |
| Heavy write traffic, background processing acceptable | LSM can leverage batched writes and sequential flushes |
| Very latency-sensitive point reads | Must evaluate SSTable check counts, Bloom filters, and compaction if using LSM |
| Frequent updates across scattered keys | Must measure random write costs and write amplification of each option |
| Long-lived snapshots or multi-versioned data | Must evaluate retention costs for old versions and reclamation rules |

Some systems provide both types of structures for different purposes. For instance, relational databases typically use B+ trees for table indexes, while many key-value stores and distributed storage engines use LSM designs. This is a common trend rather than an absolute rule.

### 14.1. What to measure when evaluating

For realistic evaluation, use a representative workload and track at least:

- Read/write throughput (operations per second).
- Latency percentiles: p50, p95, and p99.
- Page or block reads from storage devices.
- Buffer pool or page cache hit ratio; distinguish storage caching from CPU caching.
- SSTable counts, Bloom filter checks, blocks read, and compaction sizes.
- Application bytes written vs. physical device bytes written.
- Live data size vs. total file space occupied on disk.
- CPU, RAM, IOPS, and storage device bandwidth utilization.

When measuring LSM, observe compaction debt (backlog of pending compaction work), file counts in lower levels, and write stalls. When measuring B+ trees, observe page splits, page fill factor, cache hits, secondary lookups, and fragmentation.

Do not rely solely on a sequential benchmark or a tiny dataset fitting completely in RAM to judge performance. Dataset size, key distribution, read/write ratio, query width, concurrency, and cache state all influence results.

## 15. Synthesis example: storing events by key

Suppose a service writes hundreds of thousands of events per second. Each event has an `event_id` key, a timestamp, and a payload. The application mainly appends new data, occasionally looks up an event by ID, and scans events over time ranges.

With LSM, each write is appended to the WAL and updates the memtable. When the memtable fills, the system flushes sorted events into an SSTable. Bloom filters help skip SSTables guaranteed not to contain `event_id`; sparse indexes locate blocks to read. Compaction merges files and organizes data across levels. This can suit high write throughput, though compaction must be monitored to prevent backlogs from increasing latency.

With a B+ tree, an index on `event_id` preserves key order and locates records directly at the leaves. A composite index on `(event_time, event_id)` can support time-range scans. However, inserts across many key positions can trigger page writes and splits; effectiveness depends on caching, key distribution, and index design.

If time-based queries are central, partitioning data by time or picking an appropriate sort key may be needed. If queries are mainly by random ID, lookup costs must be measured. A sound decision must rely on real workloads rather than just structure names.

## 16. Common misconceptions

| Claim | Accurate understanding |
|---|---|
| A B+ tree only has two children like a binary tree | Each B+ tree node can have many pointers; high fanout keeps tree height small |
| All records sit inside internal nodes | Internal nodes mainly route searches; data or record pointers live in leaves in a B+ tree |
| B+ tree insertion always modifies only one page | Full pages can split and propagate updates up to parent nodes |
| An LSM tree is just a single tree in RAM | LSM usually coordinates a WAL, memtables, and multiple SSTables on storage |
| SSTables are updated in place | SSTables are normally immutable; new changes go into the memtable and flush to new files |
| Bloom filters confirm with certainty that a key exists | Bloom filters can only say "possibly present"; positive results require checking the actual data |
| Deletes in LSM immediately erase all copies | Systems usually write a tombstone and discard old data safely during compaction |
| Sequential writes mean zero write amplification | Compaction can read and rewrite data multiple times |
| Leveled compaction is always better than tiered | Leveled usually improves reads but can increase rewrites; tiered usually reduces rewrites but can increase files to read |
| Benchmarking throughput alone is enough | You must inspect latency percentiles, amplification, space usage, compaction, and durability |

## 17. Self-check

1. How does a B+ tree differ from a binary search tree in fanout and leaf node organization?
2. Why are leaf nodes in a B+ tree usually linked together?
3. What happens when a leaf page is full during key insertion?
4. What distinct roles do the WAL, memtable, and SSTables play in LSM?
5. Why does LSM need compaction?
6. Can a Bloom filter produce false positives or false negatives? How does that affect the read path?
7. How do tombstones represent delete operations?
8. What three costs do read amplification, write amplification, and space amplification describe?
9. What trade-offs distinguish leveled compaction from tiered compaction?
10. Which metrics should be monitored when evaluating LSM under heavy write loads?

**Answer hints:** B+ trees have many branches per node and store data in leaves; leaf links support range scans; full pages trigger splits and may update parent nodes; WAL handles recovery, memtables hold recent updates in RAM, and SSTables store immutable sorted entries; compaction reduces file count and merges versions; Bloom filters have false positives but no false negatives when used properly; tombstones mark deletions to shadow old records; the three amplifications measure physical read, write, and space costs; leveled narrows read scope at the expense of more rewrites, while tiered reduces rewrites at the cost of more overlapping files; monitor throughput, p95/p99, compaction backlog, SSTables, I/O, and physical bytes written.

## 18. Conclusion

B+ trees and LSM trees are two ways of organizing indexes and stored data with distinct characteristics. B+ trees maintain balanced multi-way trees, supporting lookups and range scans via ordered leaf pages. LSM batches updates in a WAL and memtable, flushes immutable SSTables, and uses compaction to merge versions. B+ trees typically offer direct read paths and can incur random page writes; LSM leverages batched writes but must manage read amplification, write amplification, and compaction. Understanding their structures, read/write paths, and workloads helps select the right solution and diagnose storage system performance.
