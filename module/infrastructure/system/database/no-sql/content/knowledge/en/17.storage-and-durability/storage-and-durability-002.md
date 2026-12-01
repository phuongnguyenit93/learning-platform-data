# Hash Tables, B-Trees, and LSM-Trees in Storage Designs

In NoSQL databases, how data is organized at the application layer—document, key–value, wide-column, or graph—**is not synonymous with how data is actually stored and searched in memory, on SSD, or on disk**. Two DBMSs may expose the same `GET key`, `PUT key value` operations while using very different internal structures. One system looks up data through an in-RAM hash table; another searches a page-organized B-tree; another accepts writes into a memtable and merges sorted files under an LSM-tree model.

Three structure families are especially important:

- **Hash table**: maps a key via a hash function to locate a bucket/slot, typically efficient for exact-key access.
- **B-tree/B+tree**: balanced search tree storing keys in order, suited to both exact-key and range queries.
- **LSM-tree** (*Log-Structured Merge-tree*): optimizes the write path with sequential writes, a memtable, and sorted data files, followed by compaction to reorganize data.

All three can power a database, but they differ in **point lookups, range scans, update writes, background overhead, read/write amplification, space usage, and crash recovery**.

A key takeaway of the *Storage and Durability* chapter is: **index/storage structures govern how data is found and modified; durability additionally depends on logging, device sync, checkpoints, recovery, and overall system configuration**. Simply saying "uses B-tree" or "uses LSM" does not prove committed data survives power loss.

## 1. First, Distinguish Data Model, Index, and Storage Engine

Consider a document:

~~~json
{
  "orderId": "O1007",
  "customerId": "C42",
  "status": "PAID",
  "createdAt": "2026-11-14T09:30:00Z",
  "totalMinor": 125000,
  "currency": "VND"
}
~~~

An application may ask:

~~~text
GET orderId = O1007
FIND orders WHERE customerId = C42 ORDER BY createdAt DESC
UPDATE orderId = O1007 SET status = SHIPPED
~~~

Here there are three layers:

~~~text
Business / API layer
  Order document, GET/UPDATE/FIND
                 │
                 ▼
Access path layer
  Primary key; index customerId + createdAt
                 │
                 ▼
Storage engine layer
  Hash table, B-tree/B+tree, or LSM-like structures
                 │
                 ▼
RAM, SSD/disk, page buffer, WAL, data files
~~~

**There is no mandatory one-to-one mapping** between layers:

- A document DBMS may use B-trees for indexes.
- A key–value engine may use an LSM-tree rather than a hash table.
- A system may use an in-RAM hash table to index a memtable while persisting data with a log.
- An LSM-tree may use Bloom filters, hash tables, sparse indexes, and caches at different layers.
- A DBMS may support multiple storage engines or combine structures.

Therefore, when you hear "NoSQL usually uses LSM-trees," understand it as **a common choice for certain workloads**, not the definition of NoSQL.

## 2. Why Do Storage Structures Affect Performance?

RAM and SSD/disk have different characteristics. In memory, accessing an element of an array or hash bucket can be very fast. For durable data, the system must also contend with:

- **Number of I/O operations** required to locate a record.
- **Page/block size** that must be read or written.
- **Random vs. sequential access** on the storage device.
- **Cache hits/misses** in RAM.
- **Cost of syncing written data** to meet durability commitments.
- **Background work** such as checkpoints, flushes, compaction, and garbage collection.
- **Contention** between concurrent reads and writes.

For example, a query looking for a single key may return only a few hundred bytes, yet the engine might have to read much larger metadata and data pages. Conversely, when scanning 10,000 keys in order, a sorted structure allows reading contiguous blocks and reduces seek steps.

### Three Access Patterns for Comparison

| Access pattern | Example | What the storage engine must do |
| --- | --- | --- |
| **Point lookup** | `GET order:O1007` | Locate the exact key |
| **Range scan** | `createdAt` within one day, ordered | Find the starting boundary then read a key range |
| **Continuous updates/inserts** | Tens of thousands of events per second | Persist changes while preserving recoverability |

No single structure is strictly optimal across all three groups for every workload ratio. **Changing the write path can increase read costs or background work**, and vice versa.

## 3. Hash Table: Core Idea

A **hash table** uses a hash function `h(key)` to map a key to a slot or **bucket**:

~~~text
Key                  Hash function         Bucket
order:O1007 ─────────── h(key) ───────────> 5
order:O1008 ─────────── h(key) ───────────> 2
order:O1009 ─────────── h(key) ───────────> 5

Bucket 0: ...
Bucket 1: ...
Bucket 2: [O1008]
Bucket 3: ...
Bucket 4: ...
Bucket 5: [O1007, O1009]  ← collision
~~~

A simple in-memory model:

~~~text
index = hash table

put(key, value):
  bucket = hash(key)
  search key in bucket
  if found update, otherwise insert new entry

get(key):
  bucket = hash(key)
  search key in bucket
  return value or NOT_FOUND
~~~

With a well-distributed hash function, controlled load factor, and suitable collision handling, **point lookups have expected cost near O(1)** in an in-RAM model.

However, `O(1)` here describes **expected complexity in terms of item count**, not a fixed latency guarantee in milliseconds. Cache misses, long buckets, resizing, key skew, and I/O can introduce variance.

### Hash Collisions

Two distinct keys can land in the same bucket:

~~~text
h("order:O1007") → 5
h("order:O1009") → 5
~~~

A hash table must handle collisions, typically using one of these technique families:

1. **Separate chaining**: a bucket links to or holds multiple entries.
2. **Open addressing**: when a slot is occupied, probe other slots according to a probing rule.
3. **Bucketized variants**: organize groups of entries according to engine-specific layouts.

Storing only the hash code without checking the actual key can confuse two colliding keys. In a correct implementation, entry identification must always verify the **key and key-comparison rules**.

### Load Factor and Resizing

If a hash table has too few buckets relative to entries, frequent collisions slow down lookups. The engine can increase the bucket count and **rehash** keys:

~~~text
Before resize: 8 buckets, 7 entries
After resize:  16 buckets, entries redistributed
~~~

Resizing preserves expected access time, but consumes CPU, temporary memory, and can cause latency spikes at certain moments. Implementations may perform incremental resizing to avoid long pauses.

## 4. Strengths and Limitations of Hash Tables

### Well Suited for Exact-Key Queries

Examples:

~~~text
GET session:S123
GET cache:product:P1001
GET userId:U42
~~~

When the application already knows the key and does not need ordering, a hash table is straightforward and typically efficient.

### Does Not Preserve Natural Key Ordering

A hash table does not organize keys in lexicographical order:

~~~text
event:0001
event:0002
event:0003
...
~~~

may land in non-contiguous buckets. Therefore the query:

> "Find all keys from `event:0100` to `event:0200` in order."

is not natively served well by a hash table. With only a plain hash table, you may have to **scan many entries, filter, and sort**, or maintain an auxiliary ordered structure.

### When Hash Tables Are Used on Disk

Hash tables do not exist only in RAM. Techniques such as **extendible hashing** or **linear hashing** organize buckets on storage media and provide mechanisms to expand buckets.

~~~text
Hash(key)
   │
   ▼
Directory / bucket metadata
   │
   ▼
Disk bucket containing keys or pointers to records
~~~

In on-disk designs, lookups must still account for block I/Os and whether the directory/bucket is cached. You cannot take an in-RAM `O(1)` formula and conclude an on-disk query always takes exactly one I/O.

**Key point:** a hash table is a **key-based access structure**, not a durability mechanism. A pure RAM hash table loses data when the process loses memory unless paired with logs, snapshots, or durable storage.

## 5. B-Tree: Balanced Search Tree for Block-Based Storage

A **B-tree** is a family of multi-way, balanced search trees designed to minimize block/page accesses when datasets grow large.

In a binary search tree, a node has few children. A B-tree allows each node to hold **many separator keys and many children**, keeping tree height small even for large datasets.

Intuitive example:

~~~text
                       [M | T]
                     /    |    \
                 keys<M  M..T  keys>T
~~~

An actual node can hold dozens or hundreds of key references depending on page and key sizes; the illustration above is intentionally simplified.

### How Do B-Trees and B+Trees Differ?

In many storage engines, the term "B-tree" is used broadly; however, **B+tree** is an especially common variant in database indexes:

- **General B-tree**: some designs can store records/values in internal nodes as well as leaf nodes.
- **B+tree**: internal nodes mainly store separator keys and child pointers; data or record references live in **leaf nodes**, and leaves may be linked for sequential scanning.

B+tree diagram:

~~~text
                    Root
                 [20 | 40]
                /    |     \
               ▼     ▼      ▼
          [5,10,15] [20,30] [40,50,60]
              │        │        │
              └────────┴────────┘
                 Ordered leaf chain
~~~

For a key range, the engine locates the starting point via the tree and then follows leaf pages in order rather than hashing each key independently.

### Complexity in Terms of Pages

If a node has an effective fan-out of approximately `B`, tree height grows roughly as:

\[
O(\log_B N)
\]

where `N` is the number of indexed entries. Large fan-out keeps the tree shallow and reduces the number of pages traversed during lookup.

In practice, latency also depends on:

- Whether root and internal pages are cached in RAM.
- Page size and key length.
- Node fill factor.
- Number of reads/writes and concurrency control.
- Storage device and OS/DBMS caching behavior.

Do not infer a fixed I/O count solely from `O(log_B N)` notation.

## 6. How a B+Tree Executes Point Lookups and Range Scans

Suppose `orderId` keys are sorted ascending:

~~~text
Leaf A: O1001 O1002 O1003
Leaf B: O1004 O1005 O1006
Leaf C: O1007 O1008 O1009
~~~

**Point lookup:**

~~~text
GET O1008
  → traverse from root via separator keys
  → reach Leaf C
  → locate O1008
~~~

**Range scan:**

~~~text
GET O1003..O1008
  → locate Leaf A, position O1003
  → continue scanning Leaf B
  → continue scanning Leaf C up to O1008
~~~

Range scanning is a core strength of **key-ordered** structures.

### B+Trees Help with Sorting and Cursors

A composite index with keys:

~~~text
(tenantId, customerId, createdAt, orderId)
~~~

can support queries with equality predicates on `tenantId`, `customerId` and a range on `createdAt` when the index ordering is compatible.

Whether an index supports descending sorts or a specific predicate combination depends on the DBMS and index rules—not every B-tree automatically satisfies arbitrary orderings.

### Inserts and Page Splits

When inserting a key:

~~~text
INSERT O1010
  → find appropriate leaf page
  → insert entry in sorted order
  → if page has space: logical update complete
  → if page is full: split the page
  → update parent node, potentially propagating to root
~~~

**Page splits** can modify multiple pages and metadata, especially when new keys arrive interleaved across the key space. Under random updates on large datasets, modifying scattered pages can increase random I/O and write amplification.

However, B-trees do not mean "slow writes" in all cases: engines use buffer pools, WAL, group commit, and write-coalescing/scheduling for pages. If the working set fits in RAM, many operations do not need to read pages from SSD every time.

## 7. How Is a B-Tree Updated Durably?

Consider a DBMS using a B+tree and **write-ahead logging (WAL)**. A transaction updating an order's `status` might proceed through:

~~~text
UPDATE order O1007:
  status = PAID
         │
         ▼
Modify page/record in buffer pool
         │
         ▼
Write change description to WAL per protocol
         │
         ▼
Ensure WAL reaches durable threshold per commit contract
         │
         ▼
Return commit result
         │
         ▼
Dirty data pages flushed to data files later
~~~

The exact ordering among RAM updates, WAL record creation, log flushing, and returning commit depends on the engine. **The principle of WAL** is that required recovery information must be persisted durably **before the corresponding data-page changes are allowed to become the sole persistent state**.

If power fails after the WAL is durable but before dirty pages are flushed, the engine can **replay/recover** the changes according to its recovery protocol.

### A B-Tree Does Not Guarantee Durability by Itself

A B+tree kept purely in RAM does not survive crashes on its own. Durability depends on:

- WAL or copy-on-write / equivalent write mechanisms.
- `fsync`/flush policies and storage device behavior.
- Checkpoints.
- Recovery of uncommitted/committed transactions.
- Integrity checks on pages and metadata.

Not every B-tree engine uses the same WAL format; some use **copy-on-write pages**, journals, or other methods to protect update atomicity.

## 8. LSM-Tree: Solving the Write Problem with a Multi-Tier Structure

**LSM-tree** (*Log-Structured Merge-tree*) is a storage design family that typically uses:

1. **WAL/commit log** to support recovery of acknowledged writes per durability contract.
2. **Memtable** in RAM, typically an ordered key structure suited to writes and reads.
3. **SSTables** (*Sorted String Tables*) or immutable files holding key-sorted data.
4. **Compaction** to merge, re-sort, and discard unneeded versions according to rules.

General diagram:

~~~text
Client PUT/DELETE
       │
       ├──────────────> WAL / commit log
       │
       ▼
    Memtable (RAM)
       │ when threshold reached
       ▼
 Flush into immutable SSTable
       │
       ▼
   Level 0: SSTable A, SSTable B, ...
       │
       ▼
   Compaction / merge
       │
       ▼
   Level 1 / Level 2 / ...
       │
       ▼
   SSD/disk
~~~

Core idea: instead of immediately modifying a disk page at a random location on every update, the engine **records updates in a write-friendly structure and later combines them into sorted files using sequential operations**.

The name "tree" can be misleading: an LSM-tree **is not a pointer-based tree like a B-tree**. It is a multi-tier storage model of sorted runs with merge compaction.

## 9. Step-by-Step LSM-Tree Write Path

Suppose the operation is:

~~~text
PUT order:O1007 {"status":"PAID"}
~~~

A typical LSM engine may:

1. Validate input and API transaction/write batch.
2. Append the mutation to the **WAL**.
3. Update the **memtable** with the key and new version.
4. Acknowledge the write per durability policy—for example, waiting for WAL sync if configured.
5. Once the memtable grows large enough, freeze it into an immutable memtable and **flush** it to an SSTable.
6. Later compact SSTables to bound file count, resolve duplicate versions, and optimize reads.

~~~text
Time t0:
  WAL:      PUT order:O1007 = PAID
  Memtable: order:O1007 → PAID

Time t1:
  Memtable flushes → SSTable-001
  Old WAL can be reclaimed per recovery checkpoint/metadata

Time t2:
  SSTable-001 merges with other SSTables
  → produces new SSTable
~~~

### Flush Is Not Compaction

**Flush:**

- Transfers data currently in the memtable into one or more files on disk.
- Typically preserves key-sorted order.
- Persists data in SSTable form per engine mechanics.

**Compaction:**

- Reads multiple SSTables/runs.
- Merges them in key and version order.
- Writes new SSTables.
- Drops eligible old versions/tombstones when safe.
- Updates metadata so the engine adopts the new structure.

Flush moves data from RAM to storage format; compaction **reorganizes already-flushed data**. They are distinct steps, even though both generate background I/O.

### Do Not Equate "Written to Memtable" with "Durable"

An in-RAM memtable is lost if the process dies unless a recovery record exists. The WAL/commit log must reach the durability threshold required by the **write acknowledgment contract** for the engine to recover writes after a crash.

A configuration may prioritize throughput by skipping sync on every write; in that case, acknowledged writes have weaker durability than in strict sync mode. Always check the **write acknowledgment and durability settings of the actual DBMS**, rather than guessing from the word "LSM."

## 10. What Is an SSTable and Why Are Immutable Files Useful?

An **SSTable** is typically a file containing records **sorted by key** and not modified in place after creation.

Example:

~~~text
SSTable-001
  a:001 → value A
  a:004 → value D
  a:008 → value H

SSTable-002
  a:003 → value C
  a:004 → value D2 (newer version)
  a:010 → value J
~~~

Instead of seeking to `a:004` inside SSTable-001 to overwrite it, an LSM engine puts the new version into the memtable and later into SSTable-002. During compaction, the engine determines which record to keep based on ordering/version rules.

### What Do Immutable Files Provide?

- New files can be created via **sequential writes**.
- Avoids in-place record mutation inside older SSTables.
- Multiple sorted runs can be combined using merge algorithms.
- Easy to build index blocks, Bloom filters, and file metadata for the new file.
- Engines can take snapshots/references to immutable files according to their design.

In exchange, the same key can exist in **multiple places and multiple versions** until compaction, making the read path more complex than in a structure storing each record at a single primary location.

## 11. LSM-Tree Read Path

To read `a:004`, the engine typically checks the newest state first and searches downward across tiers:

~~~text
GET a:004
   │
   ▼
Current memtable?
   ├── Yes → return appropriate version
   └── No
        │
        ▼
Immutable memtables / cache?
        │
        ▼
Level 0 SSTables (possibly multiple files)
        │
        ▼
Deeper levels per metadata/indexes
        │
        ▼
Return value or NOT_FOUND
~~~

Because a key may appear multiple times, the engine must know **which record is newer**. Older versions in SSTables must never override newer logical state simply by being found later.

### Bloom Filters Help Avoid Reading Files Without the Key

Many LSM engines use **Bloom filters** to test whether an SSTable might contain a key:

~~~text
Bloom filter for SSTable X:
  "key definitely not present" → skip file X
  "key might be present"       → must check further
~~~

A Bloom filter can have **false positives**: reporting "might be present" when the key does not exist. Under a proper implementation, it has **no false negatives** for the key set it represents: it must never say "definitely not present" if the key is actually in that set.

A Bloom filter **does not return values**, does not replace checking actual keys in the data, and does not solve arbitrary range scans on its own.

### Block Caches and Indexes Inside SSTables

To reduce I/O, engines may also use:

- **Block cache**: keeps frequently accessed data or index blocks in RAM.
- **Sparse index / index block**: locates key ranges inside an SSTable.
- **Min/max key metadata**: skips files that cannot possibly contain the target key.
- **Compression**: reduces storage footprint and I/O at the cost of decompression CPU.

Therefore, concluding "LSM must open every SSTable on every GET" is false. The actual read path depends on level configuration, Bloom filters, caches, key-range overlap, and the query.

## 12. Tombstones: Logical Delete First, Physical Cleanup Later

With immutable files, when a client calls:

~~~text
DELETE a:004
~~~

the engine generally cannot immediately erase every old copy of `a:004` scattered across SSTables. Instead, it writes a **tombstone** or deletion marker:

~~~text
New memtable:
  a:004 → TOMBSTONE

Old SSTables:
  a:004 → value D
  a:004 → value D2
~~~

When reading `a:004`, the newer tombstone must **shadow** older values. If compaction drops the tombstone **too early**, an older value from an unmerged tier could reappear.

### Why Not Remove Tombstones Immediately?

To drop a marker safely, the engine must know that the older records it shadows have been processed, while also accounting for:

- The scope of SSTables/levels participating in compaction.
- Snapshots or read views that still need to see older state.
- Record versions/sequences.
- In distributed databases, replicas, repair, and specific tombstone policies.

In Cassandra, tombstones and cleanup conditions also interact with replication/repair and settings like `gc_grace_seconds`; never arbitrarily lower cleanup windows just to free disk space without understanding the risk of deleted data resurrecting from stale replicas.

**TTL expiration can also behave like a logical deletion**. An expired record does not necessarily free all disk bytes right at its deadline; physical reclamation may wait for compaction.

### A Tombstone Is Different from Complete Business Erasure

If an API returns that `DELETE` succeeded, the logical meaning is usually that data no longer appears via normal read paths. It **does not prove** every byte that ever held the data has been erased from SSDs, replicas, backups, snapshots, search indexes, or logs.

For retention/security requirements, you must design the data lifecycle across **all copies and storage tiers**, rather than relying solely on tombstones.

## 13. Compaction: Trade-Off Between Write Speed and Background Cost

LSM engines gain fast write ingestion by avoiding immediate in-place updates to old records. However, overlapping runs and old versions accumulate. **Compaction** is a mandatory maintenance step in many designs to keep reads and disk usage acceptable.

Illustration:

~~~text
SSTable A:  a:001  a:004(v1)  a:008
SSTable B:  a:003  a:004(v2)  a:010
SSTable C:  a:004(TOMBSTONE) a:012
                 │
                 ▼
            Merge/compaction
                 │
                 ▼
New SSTable:
  a:001 a:003 a:008 a:010 a:012
  (a:004 can be dropped when safety conditions are met)
~~~

If snapshots or replication constraints prevent dropping tombstones or old versions yet, compaction **must retain the required metadata** rather than blindly discarding every duplicate-key entry.

### Two Common Compaction Strategy Families

**Size-tiered compaction:**

- Groups files/runs of similar size and merges them.
- Can reduce how many times some data is rewritten compared to leveled configurations.
- Files have overlapping key ranges, so point lookups may have to inspect more runs.
- A large compaction can require substantial temporary disk space and I/O.

**Leveled compaction:**

- Organizes data into multiple levels with size targets and overlap rules.
- Deeper levels in many designs keep non-overlapping key ranges within the same level.
- Can reduce read amplification for point/range lookups.
- Data may be rewritten multiple times as it moves across levels, increasing write amplification.

These are **trade-off tendencies**, not laws saying "leveled is always better for all reads" or "size-tiered is always better for all writes." Engines also have universal/tiered, time-window, hybrid variants, and specific tuning parameters.

### Compaction Debt and Backpressure

If the application writes faster than flushes and compaction can keep up:

~~~text
Incoming writes rise
         │
         ▼
Memtable flushes create many SSTables
         │
         ▼
Compaction falls behind
         │
         ▼
Overlapping files and pending bytes grow
         │
         ▼
Read latency rises / disk usage grows
         │
         ▼
Engine may stall or throttle writes
~~~

A system showing high write throughput in a 30-second benchmark may fail to sustain that rate over hours if compaction debt keeps growing.

## 14. Three Important Types of Amplification

When comparing storage engines, looking only at requests/second can hide background costs. Three common concepts are:

### 14.1. Write Amplification

**Write amplification** is the ratio between total data written to the device layer (including logs, metadata, compaction, or rewrites) and the logical data the application intended to write, under a clearly defined measurement method.

\[
\text{WA}\approx
\frac{\text{bytes physically written}}{\text{bytes logically written}}
\]

Example:

~~~text
Application updates 1 GiB of logical data.
Total device writes including WAL, SSTable flushes, compaction = 8 GiB.
WA by this measurement = 8x.
~~~

This is an arithmetic example, **not the default WA of LSM or B-tree**.

A B-tree may rewrite an entire large page even for a few changed bytes; an LSM-tree may rewrite data multiple times across compactions. Which one is better depends on block size, caching, write pattern, fragmentation, compaction strategy, value size, WAL, and configuration.

### 14.2. Read Amplification

**Read amplification** describes how much extra data or how many structures the engine must read/inspect compared to the logical data returned.

For example, a query requesting a single value:

~~~text
Logical result: 1 record
Engine: checks memtable, 3 filter/index blocks, 2 SSTable blocks
~~~

Read amplification may be expressed in **I/O count**, **bytes**, **file count**, or **keys examined**, depending on context. Therefore, never compare two RA charts if their measurement definitions differ.

LSM engines may pay across multiple levels/runs; B-trees may traverse root → leaf. **Cache hits**, Bloom filters, and index coverage strongly influence RA.

### 14.3. Space Amplification

**Space amplification** reflects how much actual storage capacity exceeds live logical data due to:

- Old versions.
- Tombstones.
- Temporary files during compaction.
- Empty/fragmented pages.
- Indexes and metadata.
- WAL and internal copies, depending on definition.

\[
\text{SA}\approx
\frac{\text{physical bytes used}}{\text{live logical data bytes}}
\]

This is only an illustrative formula; clarify whether replicas, backups, compression, and secondary indexes are included.

### Intuitive Trade-Off Table

| Structure | Primary read path | Primary write path | Notable costs |
| --- | --- | --- | --- |
| **Hash table** | Locate bucket via hash | Update/insert entry, possible resize | Collisions, memory overhead, lack of order |
| **B/B+tree** | Traverse tree, sorted leaves | Update pages, split/merge, WAL or other durability | Random page writes, contention, fragmentation |
| **LSM-tree** | Memtable, filters/indexes, multiple SSTables/levels | WAL + memtable + sequential flush | Compaction, old versions, read/write/space amplification |

**You cannot score a structure using a single WA/RA/SA number.** Compare against specific workloads and SLOs.

## 15. Complexity Comparisons: Avoid Oversimplification

In algorithms textbooks, we often see:

~~~text
Hash lookup: O(1) average
B-tree lookup: O(log_B N) in blocks
LSM write: amortized efficient
~~~

Those descriptions help explain design ideas, but they are not latency predictors.

### Hash Table

- Average point lookup is typically fast when hashes distribute evenly.
- Poor outcomes occur with heavy collisions, rehashing, or memory pressure.
- Range queries lack an ordered structure.

### B-Tree/B+Tree

- Lookup, insert, and delete scale with tree height in algorithmic analysis.
- Range scans benefit from ordered keys.
- Page splits, cache misses, and WAL syncs affect real-world timing.

### LSM-Tree

- Writes to memtable and WAL favor ingestion speed, but you must account for **amortized compaction** and potential write stalls.
- Point lookups may check multiple structures, mitigated by Bloom filters, indexes, and caches.
- Range scans may need to **merge** results from multiple sorted runs rather than reading a single linked leaf chain like a B+tree.

If two systems both advertise `O(log N)`, that does not mean they achieve the same p99 or write the same number of bytes. For storage engines, **behavior under sustained load** and **I/O amplification** often matter more than a single Big-O symbol.

## 16. Range Scans: Both B+Tree and LSM Are Ordered, but Costs Differ

Suppose we need:

~~~text
GET all events where key in [device:D7#2026-11-01,
                             device:D7#2026-11-14]
ORDER BY key ASC
~~~

**B+tree:**

~~~text
Find lower bound
     │
     ▼
Read contiguous leaf pages over range
     │
     ▼
Return in order
~~~

**LSM:**

~~~text
Locate range in memtable and relevant SSTables
     │
     ▼
Read sorted runs
     │
     ▼
Merge iterators by key/version
     │
     ▼
Shadow old values/tombstones, return in order
~~~

LSM still supports range scans because keys in memtables/SSTables are sorted. However, it can spend extra work **merging multiple iterators** when the same key range spans many runs.

If the workload relies heavily on long range scans, measure scan size, file overlap, and compaction strategy. Do not assume LSM only works for point lookups or cannot handle range queries.

## 17. Durability Is a Guarantee About the Write Point

**Durability** generally means that data the system has acknowledged as committed will survive the failure modes it guarantees to tolerate.

Be explicit about which failures:

- **Process failure**: the DBMS process crashes.
- **OS/machine failure**: the operating system reboots.
- **Power loss**: OS/device buffers may not yet be persisted.
- **Disk failure**: a storage device fails or corrupts data.
- **Node failure**: a machine in the cluster is completely lost.
- **Zone/region failure**: loss of multiple nodes or an entire data center.

A synced WAL helps survive some failures, but **does not replace replicas or backups** when a disk physically fails. Replication also does not replace backups: accidental deletes or bad writes can replicate to every replica.

### Key Question: After Which Step Is ACK Sent?

~~~text
Client PUT
    │
    ▼
Server receives request
    │
    ▼
Write to RAM
    │
    ▼
Append WAL in memory/OS buffer
    │
    ▼
WAL synced via durability mechanism
    │
    ▼
Other replicas acknowledge per consistency setting (if required)
    │
    ▼
ACK sent to client
~~~

This is a **list of possible milestones**, not a mandatory sequence for every system. Some configurations ACK earlier; others require durable WAL or multiple replicas before ACKing.

**Durability cannot be deduced solely from the name B-tree, LSM, or hash.** You must know the **write concern**, sync policy, and failover guarantees of the running DBMS.

## 18. WAL, Fsync, and Checkpoints

### WAL — Write-Ahead Log

A WAL is a recovery log written ahead of data changes according to an appropriate protocol. Depending on the engine, log entries may describe:

- Logical operations.
- Page changes.
- Transaction/sequence metadata.
- Commit/abort metadata.

After a crash, the engine uses the log to **redo**, **undo**, or restore a consistent state per its recovery algorithm.

### `fsync`/Sync and the Page Cache

A write succeeding at the application layer may only have entered the OS page cache. To satisfy stronger durability, a DBMS typically issues an appropriate sync call instructing the storage stack to flush required data down to the device.

However, `fsync` is not magic:

- Storage controllers and devices must honor flush/barrier guarantees.
- The engine must order WAL and metadata writes properly.
- Records may need checksums and corruption detection.
- Total device failure can still destroy a single local copy.

### Checkpoint

A **checkpoint** records a state milestone safe enough to bound recovery work. In a WAL-backed B-tree engine, dirty pages may be flushed gradually while checkpoints track progress. In an LSM engine, flushed memtable state, WAL segments, and manifest/SSTable metadata are key components.

A "checkpoint" is not necessarily a full point-in-time copy of the entire database. It is part of the engine's **recovery protocol**.

## 19. Crash Recovery Example with a B-Tree

Suppose a storage engine uses a buffer pool, a B+tree, and a WAL.

~~~text
T0: Disk data page has balance=1000
T1: Transaction subtracts 200
T2: WAL records sufficient recovery information
T3: WAL is durable; transaction commit is ACKed
T4: Buffer pool data page has balance=800
T5: Crash before the updated page is flushed
~~~

After restart:

~~~text
Old disk data page: balance=1000
WAL: contains committed transaction subtracting 200
Recovery:
  brings data to balance=800
  per engine replay/redo rules
~~~

If a crash happens **before the transaction commits per contract**, the engine must ensure uncommitted changes do not appear as completed transactions, using rollback/undo/redo or its recovery protocol.

**This example illustrates the concept only.** Real recovery algorithms must handle page LSNs, partial page writes, checksums, idempotent redo, transaction ordering, and many edge cases.

## 20. Crash Recovery Example with an LSM-Tree

Suppose:

~~~text
T0: Old SSTable has order:O1007 status=NEW
T1: PUT order:O1007 status=PAID
T2: WAL is durable per write policy
T3: Memtable contains status=PAID
T4: ACK success
T5: Crash before memtable flushes
~~~

On startup:

~~~text
Old SSTable still has status=NEW
WAL has committed PUT status=PAID
Recovery replays into memtable or equivalent state
GET order:O1007 → status=PAID
~~~

What matters is that the **WAL or an equivalent durable mechanism** saved the change before the memtable was lost. If the WAL stayed only in a buffer and the engine ACKed before the needed sync milestone, a crash or power loss can lose ACKed writes under weaker configurations.

### Flush and WAL Cleanup Must Be Coordinated

An engine must never delete a needed WAL **before** the corresponding state has another durable recovery path—such as properly committed SSTables and manifest updates.

Dangerous scenario:

~~~text
WAL deleted too early
  +
Memtable not safely flushed
  +
Crash
  =
No reliable record left to recover recent writes
~~~

Mature engines design metadata, manifest, and flush ordering protocols to prevent this. Operators should never manually delete WAL or SSTable files just to free disk space.

## 21. Does Compaction Affect Durability?

Yes. Although compaction is a storage optimization task, it **must never lose still-valid data**.

A conceptually safe compaction:

~~~text
Old SSTables A, B
        │
        ▼
Read and merge → create new SSTable C
        │
        ▼
Durably persist new data/metadata per protocol
        │
        ▼
Atomically update manifest/version set
        │
        ▼
Only after safe, obsolete A and B can be deleted
~~~

If a crash occurs mid-way while creating C, the engine must be able to fall back to A/B or complete recovery without treating a half-written file as valid data.

A **manifest** is metadata describing which files and tiers constitute the recognized storage state version in an LSM engine. It matters because **immutable SSTables are only useful if the engine knows which ones are currently valid**.

Beyond crashes, compaction must also preserve the semantics of:

- Multiple versions of the same key.
- Tombstones.
- Snapshots or transactions reading older state.
- TTL.
- Data not yet safely replicated/repaired in distributed environments.

Simply "keeping the newest version" is not always right for engines supporting MVCC or snapshots.

## 22. Atomicity, Isolation, and Durability Are Different Questions

A DBMS can survive crashes yet still suffer from **lost updates** if the application uses the wrong concurrency protocol.

Example:

~~~text
balance = 1000
Client A reads 1000, wants to subtract 700
Client B reads 1000, wants to subtract 700

A writes 300
B writes 300
~~~

If both report success, the business invariant is broken even if both writes of `300` were durably logged in the WAL.

Distinguish:

| Property | Question |
| --- | --- |
| **Atomicity** | Can an operation/transaction be observed partially applied? |
| **Consistency by business invariant** | Does post-operation state satisfy required domain rules? |
| **Isolation/concurrency control** | How can concurrent operations affect each other? |
| **Durability** | Do committed writes survive failures within guaranteed scope? |
| **Replication consistency** | In what order and under what guarantees do replicas see changes? |

A hash table, B-tree, or LSM-tree **does not provide this entire set of properties automatically**. The engine and transaction layer must work together with the application to meet requirements.

## 23. Same Data, Three Design Approaches

Suppose a key–value store holds:

~~~text
Key: product:P1001
Value: {"title":"Notebook","priceMinor":89000,"stock":42}
~~~

### Option A — In-RAM Hash Table + Log/Snapshot

~~~text
RAM:
  hash(product:P1001) → value or offset

Persistence:
  AOF / append log or snapshot per policy
~~~

Exact-key reads are usually fast when data/indexes fit in RAM. However, key range scans are unnatural, and durability depends on how logs/snapshots are written.

**Related example:** Redis uses multiple in-memory data structures; whether data survives restarts depends on persistence mechanisms such as RDB snapshots or AOF and their configuration. Calling Redis `HGET` on a hash **does not mean the entire Redis storage engine is a "disk hash table."**

### Option B — On-Disk B+Tree with Buffer Pool

~~~text
Root/internal pages
     │
     ▼
Leaf page containing product:P1001
     │
     ▼
Value or record reference
~~~

Exact-key reads traverse the tree; range scans can walk leaves in order. Updates dirty pages and require WAL, copy-on-write, or an equivalent durability path.

**Related example:** MongoDB with WiredTiger uses B-tree structures across many storage and index paths. Still, distinguish **internal engine structures** from MongoDB's document query syntax.

### Option C — LSM-Tree

~~~text
PUT product:P1001 → WAL + memtable
                  → SSTable flush
                  → compaction levels
~~~

Heavy update workloads benefit from batched sequential writes, trading off compaction work and checking multiple structures to find the latest version on read.

**Related example:** LevelDB and RocksDB are well-known LSM-based key–value storage engines. Cassandra, HBase, and related wide-column systems share ideas around commit logs, memtables, and immutable files compacted in the background, though their exact implementations differ.

## 24. Which Structure Fits Which Workload?

### Workload A — Sessions or Key-Accessed Cache

~~~text
GET session:S123
SET session:S123
EXPIRE session:S123
~~~

If the dataset fits in memory and mainly performs point lookups, hash-based in-memory access can be efficient. Yet if sessions must not be lost prematurely, do not treat cache eviction and persistence as minor details. Separate **regenerable cache** from **state requiring durable guarantees**.

### Workload B — Orders Queried by Time Range

~~~text
Find orders for customer C42
createdAt in [start, end)
ORDER BY createdAt DESC
~~~

A composite B+tree index or an LSM-based sorted-key layout can serve range reads. The choice depends on read/write ratio, update frequency, result set size, and query semantics; a plain hash table on `orderId` is insufficient for this pattern.

### Workload C — Continuous Sensor Event Stream

~~~text
Device D7 sends 2000 events/second
Query recent events by device and time
Retention = 30 days
~~~

LSM-like storage is often worth evaluating under heavy writes, allowing bucketing by device/time and tolerating compaction/TTL. Even so, measure:

- Sustained write throughput after several hours.
- Compaction backlog.
- Tombstone/TTL overhead.
- Hot partitions by device.
- Range scan p95/p99.
- Storage usage and data cleanup rules.

### Workload D — Analytical Queries Scanning Billions of Records

Do not assume you must pick from only these three structures. For multi-dimensional aggregations and column scans, **columnar storage, an analytical engine, or materialized aggregates** may fit much better than scanning a transactional key–value store.

**Conclusion:** choosing a storage engine is one piece of overall design—it does not replace partition key design, indexing, transactions, or dedicated analytics systems.

## 25. When Keys Increase with Time, How Does Structure Matter?

Ordered keys often help range scans, yet can create **write hot spots** or concentrated pages/levels depending on the engine.

Example keys:

~~~text
event:D7:2026-11-14T09:00:00Z
event:D7:2026-11-14T09:00:01Z
event:D7:2026-11-14T09:00:02Z
~~~

In a B+tree, monotonically increasing keys can concentrate writes on the rightmost leaf region of a range. In an LSM engine, increasing keys can suit sequential flushes while still loading whichever partition/shard owns that key range. With hash partitioning, keys distribute more broadly, though time-range scans may become harder.

Do not ask only "hash or tree"; consider:

- At which layer does **partitioning/sharding** happen?
- Are keys sorted within each partition?
- Can a single hot device/tenant overwhelm one partition?
- Does reading a time range require fanning out across many shards?

A perfect B-tree on every shard still cannot fix **shard routing misaligned with the query**.

## 26. Value Size and Separating Large Payloads

For large values such as images, document payloads, or blobs:

~~~text
Key: product:P1001
Value: a few KiB of metadata + 15 MiB image
~~~

If every update to `priceMinor` forces the engine to rewrite the large image, costs can spike dramatically.

Storage engines use different strategies:

- Store values inline in pages/blocks.
- Store pointers/references to values in another region.
- Offload blobs to object storage and keep metadata/URIs in the DB.
- Use **key–value separation** or log-structured value storage in certain designs.

Not every LSM engine rewrites the entire blob on every compaction, and not every B-tree places the entire value inside leaf pages. Check **record layout and whether values are stored separately**.

### Design Data Around Access Patterns

If a list screen needs only 5 fields, storing a document containing a huge blob can produce very different fetch/projection costs depending on engine and index. Beyond picking a storage engine, you may need:

- Projections selecting only needed fields.
- Covering indexes or summary read models.
- Separating metadata from large payloads.
- Object storage for large binaries.

This shows why **data model, indexes, and storage engine must be evaluated together**.

## 27. Distributed Storage Makes the Problem Harder

Hash tables, B-trees, and LSM-trees are often explained on a single node, whereas many NoSQL DBMSs distribute data across nodes:

~~~text
Client
  │
  ▼
Coordinator / Router
  ├── Node A: local storage engine
  ├── Node B: local storage engine
  └── Node C: local storage engine
~~~

Each node may use LSM or B-tree locally, yet requests must also answer:

- Which node/replica owns the routed key?
- How many replica ACKs does a write require?
- From which replica can reads observe stale data?
- How do failover and repair work when a node fails?
- How are conflicting replica copies resolved?

### Sharding-Layer Hashing Differs from Internal Hash Tables

A database may use **consistent hashing** or hash partitioning to select nodes:

~~~text
hash(partitionKey) → token → replica set
~~~

while **each node** stores data using an LSM-tree.

Those are two distinct roles:

| Distributed-layer hashing | Storage/index hash table |
| --- | --- |
| Chooses which partition/node owns a key | Finds an entry inside a local structure |
| Focuses on distribution balance and routing | Focuses on collisions, buckets, and load factor |
| Does not dictate each node's local engine | Does not govern placement across nodes |

Never say "Cassandra uses hashing so its storage engine is a hash table." A system can use hashing to distribute keys while using memtables/SSTables inside each node.

## 28. A Practical Walkthrough: Tracking One Key Across Three Structures

Given operations:

~~~text
PUT   k:7 = "A"
PUT   k:9 = "B"
PUT   k:7 = "C"
GET   k:7
DELETE k:7
GET   k:7
~~~

Expected logical outcomes:

~~~text
After PUT k:7="C":  GET k:7 → "C"
After DELETE k:7:   GET k:7 → NOT_FOUND
GET k:9 → "B"
~~~

### With a Properly Persisted Hash Table

~~~text
hash(k:7) → bucket
PUT A → entry k:7=A
PUT C → replace entry with C
DELETE → remove/mark entry
~~~

To survive crashes, the engine also needs logs/snapshots or durable persistence under its protocol.

### With a B+Tree

~~~text
Find leaf containing k:7
PUT A → insert record
PUT C → update record/version per engine mechanism
DELETE → logical/physical delete per protocol
~~~

These steps can dirty pages, trigger page splits/merges, and require WAL/transaction metadata. Under snapshots/MVCC, older versions may be retained temporarily.

### With an LSM-Tree

~~~text
WAL/memtable:
  k:7 → "A"
  k:9 → "B"
  k:7 → "C"  (newer version wins)
  k:7 → TOMBSTONE

SSTables across flushes:
  may still contain "A", "B", "C", TOMBSTONE

GET k:7:
  encounters newest tombstone → NOT_FOUND

Compaction:
  drops old versions/tombstone once safety conditions hold
~~~

LSM clearly highlights the **difference between the newest logical state** and **multiple physical records persisting until compaction**.

## 29. A Thought Experiment on ACKed Data and Recovery

Suppose the application writes `k:7 = "C"` and receives success. Then power fails before the storage engine completes all background tasks.

The outcome **cannot be determined from the structure name alone**:

| Structure | If only RAM changed | If durability mechanism committed/persisted properly |
| --- | --- | --- |
| RAM hash table | Latest state may be lost | Can recover from appropriate log/snapshot |
| B-tree with buffer pool | Unflushed dirty pages in RAM can be lost | WAL/copy-on-write can recover committed state |
| LSM-tree with memtable | Memtable lost on crash | Safe WAL/commit log and metadata allow replay |

Even when a WAL exists on the device, "can data be lost?" still depends on:

- Whether the WAL includes the commit record or needed metadata.
- Which sync policy was applied.
- How many replicas were durable at ACK time.
- Whether the storage device itself failed.
- Whether checkpoints/manifests are consistent.

**Never use "fast writes" as a synonym for "durable writes."** An engine may write very quickly by deferring syncs, which is an explicit durability trade-off.

## 30. Representative Products and Labeling Pitfalls to Avoid

| Product/family | Relationship to structures | Notes |
| --- | --- | --- |
| **Redis** | Multiple in-RAM data types and lookup tables; may use hash-based indexing internally | Durability depends on RDB/AOF and config; the Redis hash data type is not the entire storage engine |
| **LevelDB** | LSM-based key–value engine | WAL, memtable, sorted files, and compaction |
| **RocksDB** | LSM-based key–value engine with many compaction/cache options | Costs depend on tuning, hardware, and workload |
| **Apache Cassandra** | Commit log, memtable, SSTables, and LSM-style compaction | Token/partition distribution, replication, and tombstones have specific rules |
| **Apache HBase** | LSM-family storage architecture with memstore/HFiles/compaction | Region layout and data distribution affect routing |
| **MongoDB + WiredTiger** | Uses B-tree structures in storage/index across many paths | Document API, journaling, checkpoints, and replication are additional layers |
| **An RDBMS with B-tree indexes** | Common B-tree/B+tree indexing | Not NoSQL, but shares storage engine concepts |

These are **conceptual examples**, not a guarantee that every version of a product uses a single engine or identical mechanics. Some DBMSs support multiple engines/formats and evolve across versions.

### Questions to Ask When Evaluating a Specific DBMS

1. What are the primary storage and secondary index structures?
2. Which structures serve point reads vs. range reads?
3. At what WAL/replica state are writes acknowledged?
4. How much RAM do memtables/buffer pools/caches consume?
5. Can flushes/checkpoints/compaction cause stalls?
6. Do TTL/deletes require tombstones and physical cleanup?
7. What are the value size limits and record layouts?
8. Which metrics expose read/write/space amplification?

These questions are far more useful than asking simply "is this engine a B-tree or an LSM?"

## 31. Summary Comparison Table

| Criterion | Hash table | B-tree/B+tree | LSM-tree |
| --- | --- | --- | --- |
| Lookup mechanism | Hash function → bucket/entry | Balanced tree traversal | Memtable + sorted runs/levels |
| Natural key order | Usually no | Yes | Yes within runs |
| Point lookup | Usually very fast with suitable hash/cache | Good with indexes and buffer pool | Good when filters/indexes/caches are tuned |
| Range scan | Not a strength without auxiliary structure | Natural strength | Supported, often merges multiple runs |
| Update writes | Modify/insert entry; may resize | Modify pages, split/merge; possible random writes | WAL + memtable, flush; background compaction |
| Sequential data-file writes | Depends on disk/log hash design | Not the primary goal of every update | Central idea at flush/merge |
| Background work | Resize/rehash or log/snapshot | Checkpoints/page flush/vacuum per engine | Flush, compaction, cleanup |
| Deletes | Remove/mark entry per design | Remove/mark, rebalance/versioning | Tombstones, compacted when safe |
| Inherent durability from structure? | **No** | **No** | **No** |
| What to measure | Collisions, load factor, RAM/I/O | Page cache, splits, random I/O, WAL | Compaction debt, RA/WA/SA, Bloom/cache |
| Notable fit | Key-based lookups | Ordered lookups and range scans | Write-heavy workloads with organizable key–ranges |

**This table shows engineering tendencies**, not benchmark guarantees. A well-cached B+tree can write very fast, a well-tuned LSM can serve range reads efficiently, and hash-based storage can pair with auxiliary structures for ordering.

## 32. Common Reasoning Errors

| Claim | Why it is inaccurate | Better understanding |
| --- | --- | --- |
| "NoSQL is key–value so it must use a hash table." | API and physical structure differ | Inspect the actual engine |
| "Hash lookup is O(1) so it is always fastest." | Cache, collisions, resizing, I/O, and query shape matter | Measure real latency and load distribution |
| "Hash tables cannot persist durably." | Can pair with logs/snapshots/disk hashing | Separate access structure from durability |
| "B-trees always do random writes on every PUT." | Buffer pools, WAL, and batching coalesce writes | Examine the real write path |
| "B-trees cannot handle concurrent updates." | Concurrency belongs to transaction/locking/MVCC layers | Check DBMS guarantees |
| "LSM is only for writes and cannot do ranges." | SSTables are sorted and use merge iterators | Measure range scans across run counts |
| "The WAL is the memtable." | WAL is a recovery log; memtable is an in-RAM access structure | Two components with distinct roles |
| "Flush and compaction are the same." | Flush writes memtables to SSTables; compaction merges files | Separate their metrics and effects |
| "SSTables are immutable so keys cannot be deleted." | Tombstones enable logical deletion | Physical cleanup requires compaction |
| "Tombstones can be deleted on sight." | Can resurrect old versions or break replicas | Clean up only when safe |
| "Compaction is optional optimization and safe to skip." | Backlogs slow reads/writes and bloat disk | Treat as critical operational work |
| "LSM always has lower WA than B-tree." | Compaction can rewrite data multiple times | Measure WA on real workloads |
| "Once written to WAL, data can never be lost." | Depends on sync, hardware, replicas/backups, failure scope | Specify ACK point and failure model |
| "Replication replaces backups." | Accidental deletes or corruption replicate too | Design independent backup/restore |
| "Durability protects balances from lost updates." | Durability differs from isolation/invariants | Use atomic conditional updates/transactions |
| "Hash partitioning means local storage uses a hash table." | Hashing may only choose nodes | Separate sharding from local engine |

## 33. Hands-On Exercises

### Exercise 1 — Choosing Structures by Query Pattern

A system has three needs:

~~~text
A. GET session by sessionId; almost never scans.
B. Fetch orders by customerId and createdAt within 30 days.
C. Ingest 100,000 events/second then query recent ones by device/time.
~~~

Identify the **structure family worth evaluating first** for each need and what must be measured before deciding.

**Hint:** A suggests hash-based point lookup; B suggests a B+tree or LSM sorted-key layout; C makes LSM worth investigating. Still check durability, partitioning, latency, and dataset size.

### Exercise 2 — Hash Tables and Range Scans

A hash table contains keys:

~~~text
item:001, item:002, item:003, ..., item:100000
~~~

The application wants to return items from `item:010000` to `item:019999` in ascending order. Why is a pure hash table not ideal? What complementary options can serve the query?

**Hint:** hashing destroys key order; you can add a B-tree/sorted index, maintain an ordered read model, or use a storage engine supporting range scans.

### Exercise 3 — Simulating a B+Tree

Suppose each leaf page in an illustrative B+tree holds at most 3 keys.

~~~text
Leaf 1: [10,20,30]
Leaf 2: [40,50,60]
~~~

When inserting key `25`, which page is located? Why can a split occur? After the split, which components must be updated?

**Hint:** locate the page covering key range 10–30; inserting 25 exceeds simulated capacity, requiring leaf splitting/reorganization and updating separator keys in the parent node per the tree algorithm.

### Exercise 4 — Old Versions in LSM

Given:

~~~text
SSTable A: k=100 → "v1"
SSTable B: k=100 → "v2" (newer)
Memtable:  k=100 → TOMBSTONE (newest)
~~~

What must `GET k=100` return? Why must compaction not remove the tombstone before knowing older versions have been processed?

**Hint:** return `NOT_FOUND`; dropping the tombstone too soon could let `v1` or `v2` reappear.

### Exercise 5 — WAL and Crash

An LSM engine ACKs a `PUT` after updating the memtable **before syncing the WAL**, and then power fails. Can you guarantee the value still exists after restart?

**Hint:** no. The outcome depends on durability mode and what actually persisted safely before the crash.

### Exercise 6 — Flush or Compaction?

Classify:

~~~text
A. An immutable memtable is written out as a new SSTable.
B. Multiple SSTables are merged into a new file.
C. Old versions are discarded once verified safe.
D. The WAL is replayed to restore the memtable after a crash.
~~~

**Hint:** A is flush; B/C relate to compaction; D is recovery.

### Exercise 7 — Multi-File Reads and Bloom Filters

An LSM engine has 12 SSTables with Bloom filters aiding key lookups. If 11 filters say "definitely not present" and one says "might be present," can the engine immediately return a value without inspecting that file?

**Hint:** no. Bloom filters can produce false positives; the engine must inspect the actual key in that file's data/index.

### Exercise 8 — Write Amplification

An application writes 5 GiB of logical data; total storage device bytes written across WAL, flushes, and compaction are measured at 35 GiB. Compute WA per this article's definition. Why cannot that number be compared directly against a dashboard counting only SSTable bytes?

**Hint:** WA = 7 under this definition; numerator and denominator components must match across comparisons.

### Exercise 9 — Long-Running Workloads

A 30-second LSM benchmark hits 150,000 PUTs/second, yet after 2 hours throughput drops to 40,000 PUTs/second and p99 latency spikes. Name at least four things to inspect.

**Hint:** compaction backlog, Level 0 SSTable count, write stalls, disk I/O, cache pressure, WAL sync, duplicate versions, hot partitions.

### Exercise 10 — Durability and Distribution

A DBMS durably writes to node A's WAL and ACKs. Immediately afterward, node A's disk suffers total physical failure. Is the WAL enough to recover the data? List what other components may be needed.

**Hint:** you cannot recover from a WAL lost along with the failed disk; you need replicas, backups/snapshots, failover mechanisms, and appropriate consistency policies.

### Exercise 11 — B-Tree vs. LSM for Order History

One system has 95% point lookups, 4% range scans, and 1% writes; another has 80% writes, 15% point lookups, and 5% range scans. Can you conclude the first must use a B-tree and the second must use an LSM?

**Hint:** no. Value size, working set, p99 SLA, concurrency, shard routing, durability, and cache config also matter. Read/write ratio is a signal, not a verdict.

### Exercise 12 — Data Lifecycle

Cassandra sets a 30-day TTL on events. Right after 30 days, disk usage has not dropped. Does that necessarily mean TTL failed?

**Hint:** no. Logical expiration, tombstones, and compaction/physical reclamation are separate steps. Inspect actual policies, delays, and metrics.

## 34. Storage Engine Decision Record Template

A design team can use the following YAML template to avoid picking an engine based on slogans like "fast writes" or "fast lookups":

~~~yaml
dataset: "Order events"
businessPatterns:
  - "Append events by order and time"
  - "Point lookup by event ID"
  - "Range query by order/time"
volume:
  estimatedEventsPerDay: "TBD"
  payloadBytesP50: "TBD"
  payloadBytesP99: "TBD"
  peakWritesPerSecond: "TBD"
  retainedDays: 90
correctness:
  durabilityAfterAck: "Define tolerated failure model"
  atomicity: "Define transaction/write batch boundary"
  ordering: "Per-order ordering, if required"
  replication: "Define required replicas and ACK level"
storageEvaluation:
  candidates:
    - "B-tree/B+tree based engine"
    - "LSM-tree based engine"
  measures:
    - "Sustained write throughput"
    - "Point-read p95/p99"
    - "Range-read p95/p99"
    - "WAL sync and commit latency"
    - "Compaction/checkpoint stalls"
    - "Read/write/space amplification"
    - "Recovery time after crash"
    - "Disk use after TTL and deletion"
operationalQuestions:
  - "How are snapshots and backups produced?"
  - "Can online traffic continue during compaction/rebuild?"
  - "How are corrupt data files detected and repaired?"
  - "What happens on a full disk?"
  - "How are hot partitions distributed?"
decisionStatus: "Needs workload measurements"
~~~

This is a **documentation template**, not a configuration for a specific DBMS. `TBD` fields require measured data or explicit assumptions; the retention number here is purely illustrative.

## 35. Conclusion

**Hash tables, B-trees, and LSM-trees address different trade-offs along the read and update paths:**

1. **Hash tables** organize lookups via hash functions; typically effective for point lookups, but do not inherently keep keys ordered for range scans. Hashing to pick shards and internal hash tables are two separate layers.
2. **B-trees/B+trees** store keys in order in balanced trees with high fan-out; well suited for point lookups and range scans. Page modifications, splits, and dirty-page management carry specific costs supported by buffer pools and durability mechanisms.
3. **LSM-trees** ingest writes via WAL/memtable, flush to SSTables, and compact in the background; a pattern often useful for write-heavy workloads, requiring management of multiple versions, tombstones, read amplification, and compaction debt.
4. **No structure guarantees durability on its own.** Knowing whether an ACKed write survives crashes or power loss requires specifying WAL/sync, checkpoints/manifests, replication, backups, and the tolerated failure scope.
5. **No single structure wins every workload.** Measure point lookups, range scans, durable writes, tail latency, write/read/space amplification, and background work on representative data and load.

**Practical rule:** never choose a storage engine based solely on a label like "hash," "B-tree," or "LSM." Start from **access patterns, consistency boundaries, durability requirements, and data lifecycle**, then evaluate how each structure executes **reads, writes, cleanup, and recovery**. That is the foundation for designing NoSQL systems that achieve both performance and data protection under failure.
