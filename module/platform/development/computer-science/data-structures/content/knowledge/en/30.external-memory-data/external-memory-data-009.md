# Comparing B+-Trees and LSM-Trees Under Lookup and Update Workloads

## 1. Why Must We Choose External-Memory Data Structures?

When data exceeds RAM, systems cannot keep all indexes and records in main memory. Every query may have to read pages from an SSD or disk; every update may rewrite one or more pages. I/O cost is typically far greater than CPU comparisons or arithmetic operations.

Two common index structures for this workload are:

- **B+-tree:** a multi-way search tree where data keys reside at the leaves and leaves are usually linked in order. Updates typically modify pages in place, protected by a write-ahead log (WAL).
- **LSM-tree (Log-Structured Merge-tree):** buffers updates in memory and writes them out as immutable sorted files (SSTables); files are gradually merged via compaction.

B+-trees generally have an advantage when predictable point lookups and range scans are needed, especially when the index caches well. LSM-trees generally have an advantage under heavy write workloads that can be batched sequentially, though read amplification, write amplification, and compaction must be managed.

Neither structure wins in every scenario. The choice depends on read/write ratios, query types, tail latency, dataset size, RAM dedicated to caching, and compaction policies.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/space complexity to select appropriate structures. This lesson in the **External-Memory Data** chapter focuses on comparing B+-trees and LSM-trees under lookup and update workloads.

After this lesson, you can:

1. Explain the I/O model and why page accesses dominate cost.
2. Describe the structure and read/write paths of a B+-tree.
3. Describe memtables, SSTables, manifests, and compaction in an LSM-tree.
4. Distinguish point lookups, range scans, and write-heavy workloads.
5. Analyze read, write, and space amplification.
6. Explain the roles of Bloom filters, tombstones, and block indexes.
7. Choose a structure based on workload and latency requirements.

## 2. The External-Memory Model and I/O Cost

In a simple external-memory model:

- N: number of records.
- B: number of records or entries that fit in one page/block.
- M: number of entries that fit in RAM.
- One page read/write counts as one I/O.

RAM offers fast access but finite capacity. SSDs/disks offer larger capacity, yet a single block access is usually far costlier than many CPU operations. Thus, the goal is minimizing page I/Os and leveraging locality.

### 2.1. Tree Height and Fanout

If a B+-tree node has average fanout F, height is close to:

\[
h\approx\lceil\log_F N\rceil.
\]

F is large because a single page holds many separator keys and child pointers. Consequently, the tree is typically very shallow.

Illustrative example: with 16 KiB pages and each separator plus child reference averaging about 16 bytes, theoretical fanout is roughly one thousand before accounting for headers, slot tables, and fill factor. Even for huge N, just a few levels suffice to locate a leaf.

### 2.2. Caching Changes Actual I/Os

The root and upper nodes are usually retained in RAM. If the root and internal pages are cached, a point lookup may need only a single leaf page read. Therefore, do not equate tree height with actual disk reads.

### 2.3. CPU and I/O

An LSM-tree may need to check multiple indexes/filters and merge multiple iterators; a B+-tree may incur page splits or latches. A benchmark counting only CPU comparisons ignores the biggest costs: page reads/writes, cache misses, and flushes/compaction.

## 3. How Does a B+-Tree Store Data?

A B+-tree is a multi-way search tree:

- Internal nodes hold separator keys and pointers to child pages.
- Leaf pages hold keys and values or row pointers.
- Leaves are usually linked in key order.
- Each node has a size limit matching a page/block.

~~~text
                         [ 20 | 40 ]
                       /      |      \
                      /       |       \
             [5, 9, 14] [20, 27, 35] [40, 51, 63]
                  <-------- leaf links -------->
~~~

Simplified diagram: the root node partitions keys into intervals. Leaves hold ordered data and are linked for range scans.

### 3.1. Separator Keys

Separators in internal nodes guide searches to the right child. Depending on the variant and implementation convention, a separator may be a copy of the smallest key in the right child or an equivalent dividing value. What matters is that the key-partitioning invariant across children always holds.

### 3.2. Leaf Pages and Linked Leaves

Leaf pages store records in key order. After locating the first leaf of a range, the system can step through subsequent leaves without returning to the root for every record.

### 3.3. Fanout and Fill Factor

High fanout makes the tree shallower. However, pages must leave room for headers, slot arrays, keys, pointers, and payloads. Pages are usually not packed 100% full so space remains for insertions; fill factor affects storage footprint and split frequency.

## 4. Reads in a B+-Tree

### 4.1. Point Lookup

To find key k:

1. Read the root if not already in cache.
2. Use separator keys to pick the child.
3. Traverse internal pages down to a leaf.
4. Search for k within the leaf page.
5. Return the value or row pointer.

Worst-case cost in the page I/O model:

\[
O(\log_F N)
\]

page reads, ignoring caching. When internal levels are cached, a query may take just one leaf read.

### 4.2. Range Scan

To read keys in [a, b]:

1. Locate the leaf containing the first key not less than a.
2. Scan entries in that leaf.
3. Follow the leaf sibling pointer to the next page.
4. Stop when a key exceeds b.

If results occupy K records and each leaf holds about B records:

\[
O(\log_F N+K/B)
\]

page I/Os, ignoring caching and partially full pages. B+-trees excel at range queries because leaves are sorted and linked.

### 4.3. Covering Index

If an index already includes all columns needed by the query, the query can avoid reading separate data pages. This is a covering index; it can cut I/O dramatically at the cost of a larger index and higher update overhead.

## 5. Updates in a B+-Tree

### 5.1. Insert

1. Find the leaf page where the key belongs.
2. Insert the entry if the page has room.
3. If the page is full, split it into two pages.
4. Add a separator to the parent.
5. If the parent is full, continue splitting upward.
6. If the root splits, create a new root.

A normal insert writes one leaf page; a split can require updating multiple pages and ancestor pages. Page splits can cause localized write amplification and fragmentation if fill factor is poorly tuned.

### 5.2. Delete

Deleting removes the entry from the leaf. If occupancy drops below a threshold:

- Redistribute entries from a sibling if possible.
- Merge two siblings if appropriate.
- Update the separator in the parent.
- Possibly propagate structural changes upward.

Some engines defer merges or use alternative cleanup mechanisms to avoid thrashing splits/merges when workloads fluctuate.

### 5.3. WAL and Crash Recovery

B+-trees normally modify pages in place. Before data pages are durably flushed, the system logs sufficient information under WAL rules. After a crash, recovery replays/undoes logs to restore a consistent state.

The WAL is the mechanism ensuring durability/recovery; a B+-tree by itself does not provide ACID without transactions, locking/MVCC, and proper logging.

### 5.4. Write Cost

A small insert can trigger a random page write to a leaf and possibly a split. If many inserts scatter across the keyspace, caches and storage must touch many different pages. On the flip side, data is updated immediately inside the index, and subsequent point lookups follow a single tree path.

Monotonically increasing key inserts concentrate near the rightmost leaf and can exhibit better locality than random inserts. However, the rightmost leaf can become a hotspot under concurrent writers; page splits and WAL still must be handled.

## 6. How Does an LSM-Tree Store Data?

An LSM-tree organizes data into fresh write buffers and sorted files:

~~~text
             Writes
               |
               v
          WAL / log
               |
               v
        Mutable memtable
               |
        flush when full
               v
       Immutable memtable
               |
               v
       L0: SSTable files
               |
           compaction
               v
       L1, L2, ... levels
~~~

Common components:

- **WAL:** sequential log to recover un-flushed updates.
- **Memtable:** in-RAM structure receiving inserts/updates, typically a skip list, tree, or ordered structure.
- **Immutable memtable:** sealed memtable accepting no new writes while awaiting flush.
- **SSTable:** immutable file holding sorted key/value pairs.
- **Manifest/version metadata:** records which SSTables belong to which level and their key bounds.
- **Compaction:** reads sorted files, merges them, and writes new files according to level/tier policies.

### 6.1. Write Path

A typical write:

1. Append a record to the WAL.
2. Add the key/value or tombstone to the memtable.
3. When the memtable fills up, freeze it into an immutable memtable.
4. Flush the immutable memtable into a new SSTable, usually in Level 0.
5. Compaction merges SSTables across levels.

Appending to the WAL and flushing SSTables are mostly sequential I/O. This is often more storage-friendly than scattered in-place page modifications.

### 6.2. Updating the Same Key

LSMs commonly keep multiple versions of the same key across different regions. Each record carries a sequence number/timestamp or equivalent ordering to identify the newest version. Compaction can drop old versions once no snapshot needs them.

## 7. Reads in an LSM-Tree

### 7.1. Point Lookup

To locate key k, the system typically checks data sources from newest to oldest:

1. Active memtable.
2. Un-flushed immutable memtables.
3. Level 0 SSTables.
4. Deeper levels in an order that may hold the key.

If multiple versions are found, pick the newest sequence number visible to the snapshot. If a newer region holds a tombstone, the tombstone proves the key was deleted and prevents returning an older value from a deeper file.

### 7.2. Why Does Read Amplification Occur?

A key may not reside in the memtable or the first SSTable checked. If data is spread across many files/levels, a query must check multiple metadata entries or blocks before concluding.

With leveled compaction, deeper levels are organized so SSTable key ranges within the same level have minimal or no overlap by design. Level 0 may hold multiple overlapping files. With tiered compaction, many runs at the same tier can overlap more heavily.

Checking a file does not automatically mean a disk read: Bloom filters, block caches, and index blocks can avoid I/O for many files.

### 7.3. Bloom Filters

A Bloom filter is a probabilistic structure testing whether a key may exist in an SSTable or is definitely absent:

- If the filter returns **not present**, the key is definitely absent from the file (given a valid filter).
- If the filter returns **possibly present**, the file might hold the key; check the index/data block.
- False positives can happen; false negatives are disallowed in standard designs.

Bloom filters are particularly effective for negative lookups and data sitting in older files. They cut useless file reads, yet do not replace indexes and do not make point lookups always O(1).

### 7.4. Block Indexes and Caching

Within an SSTable, the block index maps keys/ranges to data blocks. Filter and index blocks are usually cached in RAM. If the filter reports possibly present, the system uses the index to locate the target block instead of scanning the entire file.

### 7.5. Point Lookup Cost Bounds

In a leveled LSM, a key typically has at most one candidate SSTable per deep level, plus potentially overlapping L0 files. Thus, the number of candidate sources scales with level count and relevant L0 files; Bloom filters cut data-block reads without eliminating metadata checks. With tiered compaction, many runs at the same tier can cover the same key range, increasing candidate counts.

## 8. Range Scans in an LSM-Tree

Range queries must combine multiple ordered data sources:

- Memtable and immutable memtables.
- Multiple SSTables across levels.
- Potentially multiple overlapping runs in L0 or tiered levels.

Each source exposes a sorted iterator. The system uses a k-way merge to emit keys in order and pick the newest version of each key.

### 8.1. K-Way Merge

With k iterators and K output entries, a min-heap selects the next smallest key:

- Heap initialization: O(k) or O(k log k), depending on build method.
- Popping an item and pushing the next item from that iterator: O(log k).
- Total merge CPU: O(K log k), excluding I/O and decoding.

If a range intersects many SSTables, scanning may have to open and merge many sources. Effective compaction reduces the number of sources to coordinate.

### 8.2. Example of Merging Two Runs

~~~text
Run A:  1, 4, 7, 10
Run B:  2, 4, 8, 11

Merge by key:
        1, 2, 4, 7, 8, 10, 11

At key 4, sequence/version must be checked to pick the newest value.
~~~

### 8.3. Comparison with B+-Trees

A B+-tree finds the first leaf and scans adjacent leaves. An LSM-tree opens multiple iterators and merges them. Hence B+-trees typically have a simpler range-scan path and good locality; LSMs can scan efficiently when run counts are small, blocks are large and sequential, and compaction keeps overlap low.

LSM range-scan I/O cost depends on how many SSTables/blocks intersect the query interval and how much data must be decoded. Beyond I/O, merging K outputs from k iterators costs roughly O(K log k) CPU. There is no single fixed O(log N + K/B) bound for all LSMs without knowing run overlap and layout.

## 9. Compaction: The Heart of an LSM-Tree

Compaction merges sorted SSTables, discards obsolete versions no longer needed, applies tombstones, and writes new files. It runs in the background yet can compete with queries for I/O and CPU.

### 9.1. Leveled Compaction

In leveled compaction:

- Each level has a capacity cap.
- SSTables in deeper levels are organized with non-overlapping key ranges within the same level.
- When a file is chosen for compaction, the system reads overlapping files in the target level and merges them.
- Deeper levels hold more total data than the preceding level by a size ratio T.

Pros:

- Point lookups generally inspect fewer files in deep levels.
- Range scans merge fewer overlapping runs.
- Space amplification is generally tighter than tiered in common setups.

Cons:

- A single logical write may be rewritten across multiple levels.
- Compaction creates more background I/O and higher write amplification.

### 9.2. Tiered (Size-Tiered) Compaction

In tiered compaction:

- Multiple similarly sized SSTables/runs coexist in the same tier.
- Once enough runs accumulate, they are merged into a larger run at the next tier.

Pros:

- Generally reduces data rewrites compared to leveled.
- Suits heavy-write and append-heavy workloads.

Cons:

- Multiple runs may share overlapping key ranges.
- Point lookups and range scans may inspect/merge more sources.
- Space amplification can be higher in some configurations.

### 9.3. No Single Universal Optimal Policy

Leveled generally prioritizes low read amplification; tiered generally prioritizes lower write amplification. Engines may use hybrid, universal compaction, or per-level policies. Naming and exact rules depend on the product.

## 10. Three Types of Amplification

Amplification describes physical work relative to the logical data requested by the application.

### 10.1. Write Amplification (WA)

\[
WA=\frac{\text{physical bytes written}}{\text{logical bytes written by application}}.
\]

For example, if an application updates 1 GB of data while WAL, flushes, and compaction write 8 GB total:

\[
WA=8.
\]

High WA increases write traffic, consumes storage bandwidth, and can affect SSD endurance.

### 10.2. Read Amplification (RA)

Read amplification can be measured by files/blocks inspected or physical bytes read divided by logical bytes returned. Clarify the measurement method because different systems define the metric differently.

High RA can increase point-lookup latency and range-scan merge cost.

### 10.3. Space Amplification (SA)

\[
SA=\frac{\text{physical bytes currently occupied}}{\text{bytes of live logical data}}.
\]

Space amplification includes uncompacted older versions, tombstones, block slack, and metadata. Leveled compaction usually controls SA better than tiered, though size ratios, level counts, and compaction state also matter.

### 10.4. Trade-Off Relationships

| Optimization goal | Possible consequence |
| --- | --- |
| Reduce WA | Retain more runs; RA/SA may rise |
| Reduce RA | Compact more aggressively; WA may rise |
| Reduce SA | More compaction/cleanup; higher background I/O |

Do not optimize only one metric. Measure all three on realistic workloads.

## 11. Bloom Filter Sizing

For a standard Bloom filter with n elements and m bits, the optimal hash function count is close to:

\[
k=\frac{m}{n}\ln 2.
\]

Approximate false-positive probability:

\[
p\approx(1-e^{-kn/m})^k.
\]

Bits per key needed to hit target false-positive probability p:

\[
\frac{m}{n}\approx-\frac{\ln p}{(\ln 2)^2}.
\]

For example, p = 1% needs roughly 9.6 bits/key and around 7 hash functions. This is a theoretical estimate; real implementations also depend on hashing schemes, alignment, and metadata.

Larger Bloom filters reduce false positives at the cost of more RAM/disk. If a workload consists mostly of positive lookups, the payoff may be lower than for negative-heavy workloads.

## 12. Tombstones and Deletions in LSMs

Because SSTables are immutable, a record written in an older file cannot be erased directly. Instead, the LSM writes a **tombstone** representing the deletion:

~~~text
Old SSTable:       key=42, value="old"
New Memtable:      key=42, TOMBSTONE

Point lookup: sees newer tombstone -> returns "not found"
Compaction: removes old record and tombstone when safe
~~~

### 12.1. Why Not Drop Tombstones Immediately?

If an older value still exists in a deeper SSTable, dropping a tombstone too early can make the old value reappear during lookups. Tombstones are dropped only when compaction can prove no related older version remains in other levels/partitions and no active snapshot still needs to see it.

### 12.2. Range Tombstones

Some engines support tombstones spanning an entire key range. They make bulk range deletes cleaner, yet complicate lookups/compaction because key intervals and version orders must be checked.

### 12.3. Deletions in B+-Trees

B+-trees normally remove entries from leaves and update pages/ancestors per occupancy policies. Under MVCC, old records may temporarily persist for active snapshots; vacuum/cleanup reclaims them later. Thus, logical deletion and physical reclamation can also occur at different times.

## 13. Comparing Read and Write Paths

| Operation | B+-tree | LSM-tree |
| --- | --- | --- |
| Point lookup | Root-to-leaf traversal; internal pages may be cached | Check memtable and candidate SSTables; use filters/indexes |
| Range scan | Locate first leaf, follow leaf links | Open multiple iterators, merge runs by key/version |
| Insert | Modify leaf page, possibly split and write ancestors | WAL + memtable; SSTable flush; background compaction |
| Update existing key | Locate and modify entry/page; may cause WAL/page writes | Append new version; old version cleaned up later |
| Delete | Remove entry, redistribute/merge or mark per engine | Write tombstone; purge old data when compaction proves safe |
| Recovery | WAL and page recovery | WAL replay, manifest/version metadata, and SSTables |

### 13.1. Latency Stability

B+-trees typically have predictable point-lookup paths bounded by tree height. Splits, latch contention, cache misses, and checkpoints can still create spikes.

LSM-trees can achieve low write latency when appending to WAL/memtable, yet flushes or compaction can compete for I/O, CPU, and bandwidth. If compaction falls behind, file counts grow and read latency can degrade.

Therefore, compare p95/p99 latency, not average throughput alone.

## 14. Example: K-Way Merge of LSM Runs

Each run below is a list of records sorted by key. Records have the form `(key, sequence, value)`; `value=None` represents a tombstone in this example. Assume sequence numbers define global newest/oldest order.

~~~python
import heapq


def merge_latest(runs):
    iterators = [iter(run) for run in runs]
    heap = []

    for run_index, iterator in enumerate(iterators):
        try:
            key, sequence, value = next(iterator)
            heapq.heappush(
                heap,
                (key, run_index, sequence, value),
            )
        except StopIteration:
            pass

    output = []
    while heap:
        current_key = heap[0][0]
        versions = []

        while heap and heap[0][0] == current_key:
            _, run_index, sequence, value = heapq.heappop(heap)
            versions.append((sequence, value))

            try:
                next_key, next_sequence, next_value = next(
                    iterators[run_index]
                )
                heapq.heappush(
                    heap,
                    (next_key, run_index, next_sequence, next_value),
                )
            except StopIteration:
                pass

        newest_sequence, newest_value = max(
            versions,
            key=lambda item: item[0],
        )
        if newest_value is not None:
            output.append((current_key, newest_value))

    return output


run_a = [(1, 2, "a"), (4, 3, "old"), (7, 1, "g")]
run_b = [(2, 4, "b"), (4, 8, None), (8, 5, "h")]

assert merge_latest([run_a, run_b]) == [
    (1, "a"),
    (2, "b"),
    (7, "g"),
    (8, "h"),
]
~~~

Key 4 with sequence 8 is a tombstone, so the output omits that key. The example illustrates merge/visibility principles; real engines must also handle snapshot sequences, range tombstones, comparators, duplicate versions, and compaction rules.

### 14.1. Cost

With k runs and K emitted keys:

- The heap holds at most one head per run.
- Fetching the next key requires O(log k) heap operations.
- Merge CPU is roughly O(K log k), excluding block reads, decoding, and multi-version handling.
- Merge iterator memory is typically O(k) plus block buffers.

With many runs, both heap overhead and I/O source counts rise.

## 15. Modeling Point Lookups

A simple LSM lookup can be viewed as checking newer sources first and older sources later:

~~~text
get(key):
  if key in mutable memtable:
      return version matching snapshot
  if key in immutable memtable:
      return version matching snapshot
  for each SSTable that may contain key, newest to oldest:
      if Bloom filter says "not present":
          skip file
      use block index to locate data block
      if matching record found:
          update newest candidate
  if newest candidate is tombstone:
      return not found
  if value present:
      return value
  return not found
~~~

Engines can short-circuit early if source ordering and metadata guarantee no newer version remains. With snapshot isolation, sequence numbers and snapshot boundaries must be checked rather than simply picking the globally newest record.

In a B+-tree, point lookups normally follow a single root-to-leaf path. If internal pages are cached, actual page reads can be near one leaf read. Still, indexes larger than RAM, cache misses, or tree latch contention can increase latency.

## 16. Evaluation by Workload

### 16.1. Read-Heavy, Point Lookup

B+-trees often fit well when:

- Point lookups need stable latency.
- Working set/index fits in RAM or upper levels are cached.
- Updates are not overly dense.
- You want to avoid checking multiple SSTables per key.

LSMs can still fit well if Bloom filters and block caches are effective, level/run counts are controlled, and queries mostly read existing keys.

### 16.2. Read-Heavy, Range Scan

B+-trees typically hold an edge because leaf pages are linked in order and range scans step sequentially across leaves.

LSMs can serve range scans well if run counts are low, block indexes are effective, and compaction keeps overlap low. If many sources must be merged, CPU and I/O can rise.

### 16.3. Write-Heavy, Random Key Updates

LSMs are often worth considering because the write path mainly appends WAL and updates the memtable in RAM; flushes create SSTables sequentially. Compaction defers data rewriting to the background.

B+-trees can still achieve high throughput with buffer pools, group commit, batching, and fast storage, yet random page modifications and splits can produce scattered I/O.

### 16.4. Append-Heavy Time Series

LSMs often suit time-ordered appends, especially when queries filter by time range and blocks/levels align with timestamps. B+-trees also suit workloads needing keyed record updates and ordered range scans.

### 16.5. Mixed Workloads

With concurrent point lookups, range scans, and continuous writes, benchmark with realistic ratios. Tunables include:

- B+-tree: page size, fill factor, cache size, batching, index coverage.
- LSM: leveled/tiered compaction, size ratio, memtable size, Bloom filter bits/key, block size, and compaction bandwidth.

## 17. Leveled vs. Tiered: Picking a Compaction Policy

| Criterion | Leveled | Tiered |
| --- | --- | --- |
| SSTables in deep levels | Typically little key-range overlap | May have multiple overlapping runs |
| Point lookup | Typically inspects fewer files | May inspect many runs |
| Range scan | Fewer sources in deep levels | May merge many sources |
| Write amplification | Typically higher | Typically lower |
| Space amplification | Typically lower | Can be higher |
| Common objective | Balance reads and space | Prioritize write throughput |

These observations reflect typical policy trends, not strict guarantees across every engine. Level sizes, run counts, file overlap, compression, and compaction scheduling all affect outcomes.

### 17.1. Size Ratio

Let T be the size ratio between consecutive levels. If each deeper level is roughly T times larger than the previous one, the number of levels is approximately:

\[
L\approx\left\lceil\log_T\left(\frac{N}{M}\right)\right\rceil,
\]

where N is on-disk data size and M is memtable/base unit size in a simplified model.

A larger T reduces level count yet increases the amount of data merged per compaction. A smaller T creates more levels and shifts write/read amplification.

### 17.2. Compaction Debt

If the write rate produces SSTables faster than compaction processes them, a backlog builds up. The system may experience:

- Many L0 files or many runs.
- Point lookups forced to inspect more files.
- Growing disk footprint from unmerged old data.
- Heavier subsequent compaction competing for I/O.

Therefore, track pending compaction bytes, file counts per level, compaction throughput, and backlog duration.

When backlog exceeds safety thresholds, some engines throttle or stall writes to prevent unbounded L0/file counts and disk usage. This is why write benchmarks must run long enough for compaction to catch up, rather than measuring short bursts while memtables still have room.

## 18. Transactions, Snapshots, and Durability

B+-trees and LSM-trees are storage/index structures. ACID properties additionally depend on transaction managers, logging, concurrency control, and recovery.

### 18.1. B+-Tree

- WAL protects page modifications and enables recovery.
- Locking or MVCC coordinates readers and writers.
- Page splits/merges must be logged and published under consistency rules.
- Checkpoints bound the amount of WAL needing replay.

### 18.2. LSM-Tree

- WAL protects acknowledged data not yet flushed.
- Sequence numbers/versions determine which records are visible to a snapshot.
- Immutable SSTables allow readers to continue reading old files while compaction produces new ones.
- Manifest/version edits must be published atomically or via a safe recovery protocol.
- Old files are deleted only when no reader/snapshot still needs them.

### 18.3. Consistent Reads During Compaction

Compaction must never pull files out from under active readers. Engines typically create new output files, publish new version metadata, and defer deleting input files until old readers release their references. This is file versioning, akin to snapshots and structural sharing.

## 19. Choosing a Structure by Workload

| Workload | Starting choice | Rationale and what to measure |
| --- | --- | --- |
| Heavy point lookups, moderate updates | B+-tree | Single root-to-leaf path; measure cache hits and leaf I/O |
| Large ordered range scans | B+-tree | Leaf links and locality; measure page fill and sequential scans |
| Continuous writes, scattered keys | LSM-tree | Sequential WAL/memtable and flushes; measure compaction WA |
| Append-only events/time series | LSM-tree | Batched ordered writes; measure range scans across levels |
| Heavy negative lookups | LSM with Bloom filters | Filters skip files lacking the key; measure false positives |
| Mixed reads/writes, tight tail latency | Benchmark both | B+-tree splits/cache and LSM compaction spikes both matter |
| Dataset fits in RAM | May not need external-memory index | In-RAM hash/tree may suffice; factor operational cost |
| Bulk range updates/deletes | Depends on engine and semantics | Examine range tombstones, page cleanup, compaction, and snapshots |

### 19.1. Preliminary Selection Guidelines

- Favor B+-trees when point/range queries need steady paths, updates are moderate, and data benefits from leaf locality.
- Favor LSMs when write throughput is primary, data can be batched, and the system has headroom for background compaction.
- If both look plausible, benchmark using production-like key distributions, update rates, cache budgets, and concurrency.

### 19.2. Do Not Decide by Read/Write Ratio Alone

Two workloads that are both 90% reads can behave very differently:

- Workload A reads existing keys, with the working set fitting in cache.
- Workload B frequently queries nonexistent keys, with SSTables spread across many levels.

Bloom filters can help an LSM on B. A B+-tree can have an edge on A if leaf/internal pages cache well. Measure key hit ratios, range sizes, and access distributions too.

## 20. Tuning and Operations

### 20.1. B+-Tree

- **Page size:** larger pages raise fanout and shrink height, yet can read excess bytes.
- **Fill factor:** leave room for inserts, cutting immediate splits.
- **Buffer pool:** retain hot root/internal/leaf pages.
- **Batching/group commit:** coalesce WAL and I/O.
- **Index coverage:** add columns to skip data-page lookups, at the cost of larger indexes and pricier updates.
- **Vacuum/cleanup:** reclaim obsolete versions/pages after deletes or MVCC.

### 20.2. LSM-Tree

- **Memtable size:** larger sizes cut flushes and new files, using more RAM and potentially lengthening recovery time.
- **Bloom filter bits/key:** trade RAM to cut false positives.
- **Block size:** impacts compression, caching, and random reads.
- **Compaction style:** leveled/tiered/hybrid shifts RA, WA, and SA.
- **Compaction bandwidth:** too low builds debt; too high starves foreground I/O.
- **Write buffer count:** more immutable memtables absorb bursts at higher memory pressure.
- **Compression:** saves disk bytes while spending CPU on encode/decode.

### 20.3. Monitoring Metrics

| Metric | Used to detect |
| --- | --- |
| B+-tree page split rate | Scattered inserts, unsuitable fill factor, or poor page size |
| Buffer pool hit ratio | Working set exceeding cache or poor locality |
| Leaf page reads/writes | Point/range and update costs |
| LSM L0 file count | Compaction backlog or overly fast flushes |
| Pending compaction bytes | Compaction debt |
| Bloom filter false-positive rate | Filter sizing or workload shifts |
| Write amplification | Physical write cost vs. logical writes |
| Read amplification | Files/blocks/bytes inspected |
| Space amplification | Unreclaimed old data/tombstones/overlap |
| p95/p99 latency | Spikes from splits, cache misses, or compaction |

## 21. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Comparing CPU comparisons instead of page I/O | Misjudging external-memory workloads | Use a page/block model and measure I/O |
| Assuming B+-trees always read all disk levels | Ignoring cached internal pages | Measure per-level cache hit rates |
| Assuming LSM writes are always fast | Ignoring compaction and WAL | Measure sustained throughput with compaction active |
| Testing only point lookups | Ignoring multi-run range-scan merges | Benchmark range queries too |
| Ignoring Bloom filters | Overestimating or misjudging read amplification | Measure false positives and filter memory |
| Believing Bloom filters have zero false positives | Mispredicting file read counts | Distinguish false positives from false negatives |
| Dropping tombstones too early | Old values can reappear | Drop only when compaction proves safe |
| Ignoring compaction debt | File/space/read amplification climbs | Track backlog and compaction throughput |
| Assuming leveled always beats tiered | Can cause excessive write amplification | Choose per SLA and workload |
| Excluding WAL/metadata from I/O | Artificially low amplification reports | Define measurement scope clearly |
| Measuring only average throughput | Missing compaction/split latency spikes | Measure p95/p99 and sustained load |
| Assuming B+-trees provide ACID automatically | Missing recovery/concurrency protocols | Combine with WAL, transactions, and locking/MVCC |
| Assuming immutable SSTables suffice for recovery | Neglecting WAL/manifest publication | Design a complete durability protocol |
| Forgetting snapshots during compaction | Readers lose files mid-scan | Use file versioning and deferred deletion |

## 22. Mini Project: Choosing an Index for an Event Service

**Context:** A service ingests hundreds of thousands of events per second, keyed by event ID or timestamp, while supporting single-event lookups and reading events over time intervals.

### 22.1. Requirements

- Durable writes before acknowledging success.
- Support point lookups by event ID.
- Support range scans by timestamp.
- Time-based deletion/retention.
- Measure throughput, p95/p99 latency, disk bytes, and memory.
- Quantify compaction or page-split costs.

### 22.2. Two Approaches

**Option A — B+-Tree**

- Index event ID and/or timestamp.
- Use leaf pages for range scans.
- Use WAL, buffer pool, and group commit.
- Track split rate, page fill, cache hits, and random write I/O.

**Option B — LSM-Tree**

- Append events to WAL and memtable.
- Flush SSTables in key order.
- Use Bloom filters for point lookups.
- Use leveled or tiered compaction.
- Track pending compaction, write amplification, L0 files, and range merge cost.

### 22.3. Test Matrix

Test at least these workloads:

1. 95% point reads, 5% updates.
2. 50% point reads, 50% inserts.
3. 90% appends, 10% range scans.
4. Negative lookups comprising 50% of point queries.
5. Burst writes followed by idle time to observe compaction catch-up.
6. Retention deletions by time range.

Keep dataset, key distribution, concurrency, cache budget, and storage device constant.

### 22.4. Completion Criteria

The project succeeds when it reports:

- Throughput and p50/p95/p99 latency.
- Pages/files/blocks read for point and range queries.
- Write/read/space amplification.
- Peak RAM and disk footprint.
- Behavior under burst writes and compaction backlog.
- Rationale for selecting B+-tree, LSM, or a hybrid for each SLA.

## 23. Practice Exercises and Hints

### Exercise 1 — External-Memory

Why do page I/Os usually matter more than CPU comparisons when data exceeds RAM?

**Hint:** A single block read from storage costs far more than many in-RAM operations.

### Exercise 2 — Fanout

Why can a B+-tree stay very shallow even with huge record counts?

**Hint:** Each node holds many separators and child pointers, giving a large fanout.

### Exercise 3 — B+-Tree Point Lookup

Which parts of a B+-tree does a point lookup traverse?

**Hint:** Root, internal pages, leaf page.

### Exercise 4 — B+-Tree Range Scan

Why are linked leaves helpful for range queries?

**Hint:** Once the first leaf is located, subsequent leaves can be scanned sequentially in order.

### Exercise 5 — Page Split

When a leaf page is full and a new key is inserted, what does a B+-tree do?

**Hint:** Split the page and push a separator up to the parent.

### Exercise 6 — WAL

What problem does a WAL solve when a B+-tree updates pages in place?

**Hint:** Crash recovery and ensuring logs are written before data pages.

### Exercise 7 — Memtable

Where does the memtable live in an LSM-tree and what operations does it accept?

**Hint:** In RAM; accepts new inserts, updates, and deletes.

### Exercise 8 — SSTable

What are the key characteristics of an SSTable?

**Hint:** Immutable file containing records sorted by key.

### Exercise 9 — Flush

When a memtable fills up, where does its data go?

**Hint:** Becomes an immutable memtable, then flushed to an SSTable.

### Exercise 10 — Compaction

What tasks does compaction perform?

**Hint:** Merges SSTables, resolves versions/tombstones, and writes new files.

### Exercise 11 — Read Amplification

Why can an LSM point lookup check multiple files?

**Hint:** A key may reside in the memtable or across multiple SSTables/levels.

### Exercise 12 — Bloom Filter

What does a Bloom filter returning "not present" mean?

**Hint:** The key is definitely absent from the file if the filter is built properly.

### Exercise 13 — False Positive

What happens on a Bloom filter false positive?

**Hint:** The system reads/checks an extra file even though the key is absent.

### Exercise 14 — Tombstone

Why does an LSM need tombstones instead of deleting records directly from SSTables?

**Hint:** SSTables are immutable; tombstones shadow old versions until compaction proves safe.

### Exercise 15 — Write Amplification

An application writes 2 GB while storage writes 10 GB total. What is WA?

**Hint:** 5.

### Exercise 16 — Leveled Compaction

What aspect does leveled compaction typically optimize?

**Hint:** Reduces overlap/read amplification in exchange for higher write amplification.

### Exercise 17 — Tiered Compaction

What advantage does tiered compaction typically offer?

**Hint:** Reduces data rewrites, fitting write-heavy workloads.

### Exercise 18 — LSM Range Scan

Why must an LSM merge multiple iterators?

**Hint:** Data is spread across multiple sorted memtables and SSTables.

### Exercise 19 — Snapshots

When compaction produces a new SSTable, why can't old files always be deleted immediately?

**Hint:** Older readers/snapshots may still reference the old files.

### Exercise 20 — Choosing a Structure

A system receives continuous writes with scattered keys, batch inserts, and tolerates background compaction. Which structure should be tested first?

**Hint:** LSM-tree; still measure read amplification, compaction debt, and p99 latency.

## 24. Checklist and Summary

Before choosing between a B+-tree and an LSM-tree, check:

1. **Data size:** do data and indexes exceed RAM?
2. **I/O model:** what are the page/block size and actual I/O counts?
3. **Read mix:** do point lookups, negative lookups, or range scans dominate?
4. **Write mix:** inserts, updates, deletes, or append-only?
5. **Key distribution:** random keys, monotonically increasing, or skewed hotspots?
6. **Cache:** do root/internal pages, filters, and block indexes fit in RAM?
7. **B+-tree:** fanout, fill factor, split rate, and buffer pool hit ratio?
8. **LSM:** memtable size, SSTable/run counts, and per-level overlap?
9. **Bloom:** bits/key and false-positive rate?
10. **Compaction:** leveled, tiered, or hybrid; is backlog growing?
11. **Amplification:** have WA, RA, and SA been measured with clear definitions?
12. **Deletes:** are tombstones/page cleanups safe with snapshots?
13. **Range scans:** merging multiple sources or stepping across leaf pages?
14. **Durability:** do WAL, manifest, and recovery protocols meet SLAs?
15. **Concurrency:** are locking/MVCC and file/page lifecycles safe?
16. **Latency:** have p50/p95/p99 been measured under sustained and burst loads?
17. **Resources:** are RAM cache, compression CPU, and compaction I/O sufficient?
18. **Operations:** are metrics in place to catch splits, cache misses, and compaction debt?

### Key Takeaways

- B+-trees store ordered data in leaf pages; internal nodes route lookups and linked leaves support range scans.
- B+-tree point lookups take O(log_F N) page I/Os worst-case without caching; upper levels are usually cached.
- B+-trees update pages in place, may split/merge, and require WAL/recovery.
- LSMs write to WAL/memtables, flush immutable SSTables, and merge via compaction.
- LSMs can achieve high write throughput via sequential writes, yet compaction creates write amplification.
- LSM point lookups may check multiple sources; Bloom filters skip files guaranteed not to hold the key.
- LSM range scans merge multiple iterators; run counts and overlap impact CPU and I/O.
- Tombstones shadow old records and are purged only when compaction proves safe.
- Leveled usually lowers read amplification; tiered usually lowers write amplification.
- Decisions must weigh read/write mix, range scans, caching, WA/RA/SA, compaction debt, and p95/p99 latency.

**Conclusion:** B+-trees suit ordered queries needing steady point-lookup and range-scan paths, whereas LSM-trees suit batching many updates into sequential writes when background compaction costs are acceptable. B+-trees shift costs to page splits, random writes, and WAL; LSMs shift part of write costs into read, write, and space amplification. Bloom filters, checkpoints, caches, and compaction policies can shift outcomes dramatically. Choose based on realistic workloads, measure I/O, CPU, memory, and tail latency, and only then commit to a structure for your system.
