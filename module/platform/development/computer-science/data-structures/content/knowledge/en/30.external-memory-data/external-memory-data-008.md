# File Merging and Read, Write, and Space Amplification

In systems where data exceeds RAM, data is typically split into sorted files on SSDs or HDDs. When new updates arrive, the system may write them into new runs/SSTables and then **merge/compact** multiple files in key order. Merging removes obsolete versions and expired tombstones while reducing the number of files to inspect during reads. However, it also reads and rewrites data, creating three key costs: **read amplification**, **write amplification**, and **space amplification**.

This lesson belongs to the **External-Memory Data** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in data structures across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while analyzing invariants and time/space complexity to choose the right structure. This lesson focuses on the block I/O model, merging multiple sorted runs, compaction in LSM-trees, how to measure the three amplification factors, and trade-offs between leveled compaction and tiered compaction. We also examine the roles of tombstones, snapshots, indexes, and Bloom filters when optimizing the read path.

## 1. Why Must Systems Merge Files?

An LSM-tree-style storage engine typically ingests fast writes into memory (memtable) and a sequential log. When the memtable fills up, the system sorts the data and flushes it into an immutable SSTable on disk. Subsequent flushes create additional SSTables.

~~~text
New writes
  |
  v
WAL + Memtable (RAM)
  |
  | flush when full
  v
SSTable A     SSTable B     SSTable C
     \           |           /
      \          |          /
       +------ compaction --+
                  |
                  v
         New compact SSTable
~~~

Without merging, a key may appear in multiple SSTables from different points in time. On reads, the system must check multiple places and pick the newest version. Old files also occupy space even when parts of their contents have been overwritten or deleted.

Compaction reads multiple input files in key order, merges them into new output files, and only removes old files after the outputs are safely installed. It reduces the number of runs and can reclaim obsolete data, yet creates extra I/O beyond the logical writes requested by the application.

## 2. The External-Memory I/O Model

When data is larger than RAM, the dominant cost is usually the number of block transfers between main memory and storage devices.

Notation:

- N: number of records or elements to process.
- M: RAM capacity available to the algorithm.
- B: number of elements in an I/O block.
- k: number of sorted runs to merge.
- L: number of storage tiers or compaction levels in an LSM design.

Sequentially reading B elements in one block is usually much more efficient than making B small random reads. Therefore, external-memory algorithms try to:
- Read and write in large, sequential blocks.
- Keep active portions of data in RAM.
- Merge many runs in a single pass.
- Limit how many times data must pass through storage devices.

In the I/O model, we count block transfers instead of counting CPU comparisons alone. An algorithm with few computations can still be slow if it randomly reads very many blocks.

## 3. Sorted Runs and SSTables

A **sorted run** is a sequence of records sorted by key. An **SSTable** (Sorted String Table) is an immutable file format holding sorted records, typically supplemented with:
- Indexes to locate blocks that may contain a key.
- Bloom filters to quickly check whether the file might contain a key.
- Metadata for min/max keys, checksums, and block locations.
- Per-block compression.
- Sequence numbers or timestamps to distinguish versions.

SSTables are usually immutable once created. When data changes, the system writes new runs and uses compaction to merge them. Immutability makes reads safe and simplifies caching and checksums, yet requires updates and deletes to be represented via new versions or tombstones.

## 4. Merging Two Sorted Runs

Given two ascending sorted runs A and B, merging uses two pointers:
1. Compare the first unprocessed elements of A and B.
2. Emit the smaller element to the output.
3. Advance the corresponding pointer.
4. Once one run is exhausted, append the remainder of the other run.

~~~text
A = [1, 4, 7, 12]
B = [2, 4, 8, 10]

Compare fronts:
1 < 2  -> take 1
4 > 2  -> take 2
4 = 4  -> take one according to stability/version rule
...

Output = [1, 2, 4, 4, 7, 8, 10, 12]
~~~

Merging two runs totaling N elements takes O(N) CPU time and O(N) output space if building a new array. If writing output sequentially to a file, auxiliary RAM may need only the input and output block buffers.

## 5. K-Way Merge Using a Heap

Compaction typically needs to merge k runs, not just two. A min-heap can hold the current head element of each run:
1. Read the first element of each run and push it onto the heap.
2. Pop the smallest element and write it to output.
3. Read the next element from the same run just popped and push it onto the heap.
4. Repeat until the heap is empty.

With N total elements:
- Each element is pushed onto and popped from the heap once.
- The heap holds at most k elements.
- CPU cost is O(N log k).
- Heap memory is O(k), excluding block buffers.

This merges many runs in global sorted order without loading all data into RAM.

## 6. Python Example: Merging Multiple Runs

The code below demonstrates a k-way merge over sorted iterators. Each iterator only yields its next element; output is yielded lazily without holding all results in RAM.

~~~python
import heapq


def merge_sorted_runs(runs):
    heap = []

    for run_id, run in enumerate(runs):
        iterator = iter(run)
        try:
            first = next(iterator)
        except StopIteration:
            continue
        heapq.heappush(heap, (first, run_id, iterator))

    while heap:
        value, run_id, iterator = heapq.heappop(heap)
        yield value

        try:
            following = next(iterator)
        except StopIteration:
            continue

        heapq.heappush(heap, (following, run_id, iterator))


runs = [
    [1, 4, 7, 12],
    [2, 4, 8, 10],
    [0, 5, 9],
]

assert list(merge_sorted_runs(runs)) == [
    0, 1, 2, 4, 4, 5, 7, 8, 9, 10, 12
]
~~~

The example assumes each run is sorted ascending and values are comparable. For external-memory data, actual iterators read one block at a time from files; buffers must be allocated for each open run plus one output buffer.

## 7. Fan-In Limits and Number of Merge Passes

We cannot open arbitrarily many runs simultaneously. If RAM has M bytes, blocks are B bytes, and one input buffer per run plus one output buffer are required, the fan-in k must satisfy roughly:

\[
(k+1)B\le M.
\]

Ignoring metadata, maximum k is roughly M/B - 1. In practice, RAM must also be reserved for the heap, indexes, compression buffers, file descriptors, and other tasks, so safe fan-in is lower than the theoretical ceiling.

With R initial runs and each merge pass combining up to k runs, the number of passes is roughly:

\[
\lceil\log_k R\rceil.
\]

Increasing k reduces full-dataset read/write passes, yet increases buffer count, heap operations, and open file descriptors. Fan-in must balance both RAM and device I/O costs.

## 8. External Merge Sort

External merge sort sorts data larger than RAM in two phases:

1. **Run generation:** read RAM-sized chunks, sort in RAM, and write each chunk as a sorted run.
2. **Merge passes:** merge multiple runs across passes until a single sorted run remains.

If RAM holds M elements and a block holds B elements, initial runs have length around M. Each merge pass has fan-in around M/B - 1 if dedicating one block per run and one output block.

The number of merge passes scales as:

\[
O\left(\log_{M/B}(N/B)\right).
\]

Total block I/Os scale as:

\[
O\left(\frac{N}{B}\log_{M/B}\frac{N}{B}\right),
\]

assuming N exceeds M under the standard block I/O model. Specific constants depend on run creation, fan-in, buffering, and whether the initial read/write pass is counted.

## 9. LSM-Tree: Write Fast, Merge Later

An LSM-tree (Log-Structured Merge-tree) organizes data into multiple regions:
- A memtable in RAM accepts updates.
- A WAL logs sequentially to recover the memtable after crashes.
- Flushes produce immutable SSTables.
- Compaction merges SSTables across levels.

~~~text
              Writes
                 |
                 v
          WAL + Memtable
                 |
               Flush
                 v
             L0 files
                 |
              Compact
                 v
             L1 files
                 |
              Compact
                 v
             L2 files
                 |
                ...
~~~

A key may have multiple versions across levels. On reads, the system must find the newest valid version. Compaction merges runs with overlapping key ranges, retains needed versions, and drops old versions when safe.

An LSM-tree converts part of update cost into sequential writes and background compaction. It often suits write-heavy workloads, though read performance and write amplification depend on compaction configuration.

## 10. Read Amplification: How Much Data Must a Query Inspect?

**Read amplification** describes physical read work relative to the logical data requested by the application.

There are multiple ways to measure it, so state the metric explicitly:
- **File/run amplification:** number of SSTables or runs checked per point lookup.
- **Block/I/O amplification:** number of blocks or physical reads per query.
- **Byte read amplification:** bytes read from storage divided by logical bytes returned.

For a point lookup in an LSM-tree, a key might not be in the memtable and could sit in one of many SSTables. Without helpful indexes or filters, the system might check many files and read many blocks.

High read amplification raises latency, especially under random accesses on HDDs or cache misses on SSDs.

## 11. Reducing Read Amplification

Common techniques:

- **Compaction:** lowers the number of runs/files to inspect and removes old versions.
- **Bloom filters:** if a filter reports "definitely absent," skip the file; false positives only add a lookup, while false negatives must not happen if filters are properly maintained.
- **Indexes and sparse indexes:** locate the block that may hold a key instead of scanning the entire file.
- **Block cache:** keep frequently used blocks in RAM.
- **Partitioning and key-range metadata:** open only files whose key bounds can contain the query.
- **Leveled compaction:** keep fewer overlapping files in compacted levels.

These techniques carry trade-offs. Bloom filters and indexes consume extra space; caches require RAM; compaction increases writes; partitioning can create skew if keys are unevenly distributed.

## 12. Write Amplification: Physical Writes vs. Logical Writes

**Write amplification (WA)** is commonly measured as:

\[
WA=\frac{\text{bytes written to storage}}{\text{logical bytes written by application}}.
\]

Measurement scope must be specified. Some benchmarks include WAL, flush, and compaction; others count only compaction bytes or only host writes reported by the device.

Example over a measurement window:
- 100 MB of logical application data updated.
- 100 MB of WAL written.
- 100 MB of SSTables flushed.
- Compaction writes another 400 MB.

If WAL is included, total written bytes are 600 MB, so WA = 6x. If the metric counts only SSTable flushes and compaction, WA = 5x. The two numbers differ because of measurement scope; there is not necessarily a single universal figure for every report.

High WA increases I/O, consumes bandwidth, triggers write stalls, and raises wear on SSDs, potentially affecting device endurance.

## 13. Why Does Compaction Cause Write Amplification?

When an SSTable is compacted down through multiple levels, live records can be rewritten repeatedly. New data is flushed once, then may pass through L1, L2, and deeper levels.

~~~text
Application writes 1 MB
       |
       v
Flush: writes 1 MB
       |
       v
L1 compaction: rewrites part
       |
       v
L2 compaction: rewrites part
       |
       v
L3 compaction: rewrites part
~~~

Total compaction bytes can be several times logical bytes. WA magnitude depends on:
- Number of levels and size ratio.
- Leveled vs. tiered compaction.
- Degree of key-range overlap.
- Fraction of data overwritten/deleted before compaction.
- Compression and record sizes.
- File selection policy and compaction rate.

Compaction can reduce read and space amplification at the cost of write amplification.

## 14. Leveled Compaction vs. Tiered Compaction

Two common strategies:

**Leveled compaction**
- Each level beyond L0 typically holds files with non-overlapping key ranges within that level.
- When compacting a file, the system merges it with overlapping files in the next level.
- Point lookups generally inspect fewer files.
- Data may be rewritten multiple times as it descends levels, so WA is usually higher.

**Tiered compaction** (also called size-tiered in some systems)
- Keeps multiple sorted runs of similar rank or size together.
- Once enough runs accumulate, merges them into a larger run.
- Rewrites data fewer times under some workloads, so WA is usually lower.
- More overlapping runs may coexist, increasing read amplification and space amplification.

| Property | Leveled | Tiered |
| --- | --- | --- |
| File overlap within level | Typically low in compacted levels | May have multiple overlapping runs |
| Read amplification | Typically lower | Typically higher |
| Write amplification | Typically higher | Typically lower |
| Space amplification | Typically lower | Can be higher |
| Goal | Predictable reads, fewer files checked | Reduce data rewrites |
| Trade-off | Higher compaction I/O | More reads and retained runs |

These are general trends, not inequalities guaranteed for every configuration. Actual results depend on size ratio, fan-in, workload, caching, and how an implementation handles L0.

## 15. Space Amplification: Physical Footprint vs. Live Data

**Space amplification (SA)** can be measured as:

\[
SA=\frac{\text{physical bytes occupied}}{\text{logical bytes of live data}}.
\]

Physical bytes may include:
- Older versions not yet removed by compaction.
- Tombstones.
- Indexes, Bloom filters, and metadata.
- Padding, block slack, or partially filled files.
- Snapshots or backups retained within the measurement scope.

Logical live data is data currently valid under application semantics. When reporting SA, clarify whether WAL, snapshots, backups, and filesystem slack are counted.

For instance, if an application has 10 GB of live data while SSTables, indexes, and older versions occupy 16 GB, SA = 1.6x under that scope.

## 16. Tombstones, Old Versions, and Snapshots

In an LSM-tree, deletion normally does not immediately erase bytes from old SSTables. The system writes a **tombstone** marking the key as deleted. During reads, a newer tombstone hides older values.

Compaction may drop a tombstone only when it is certain no older record in unexamined files or levels can reappear. Dropping a tombstone too soon can let an old value "resurrect."

Snapshots or transactions reading data as of an earlier point in time may need older versions. Thus, compaction must retain versions still visible to active snapshots. Only when no reader/snapshot needs them can old versions be safely discarded.

Tombstones and version retention temporarily raise space amplification, yet are required to preserve accurate read/delete semantics.

## 17. Relationship Among the Three Amplifications

The three factors are linked yet cannot substitute for one another:

~~~text
More aggressive compaction
   |                    \
   v                     v
Read amplification drops
   |
   +----> Space amplification may drop

But compaction rewrites data:
   |
   v
Write amplification rises
~~~

A system can optimize read amplification through aggressive compaction, raising write amplification and background I/O. Conversely, deferring compaction cuts immediate writes while keeping more files and versions around, raising read and space amplification.

The goal is not always forcing all three down to 1x. The goal is picking a balance tailored to workload and SLAs:
- Read-heavy workloads: prioritize read latency, accepting extra compaction.
- Write-heavy workloads: reduce rewrites, accepting more runs or higher read latency.
- Storage-constrained setups: tightly control version retention, tombstones, and space amplification.
- Endurance-limited devices: track host writes and write amplification.

## 18. Measuring and Diagnosing in Real Systems

To measure accurately, collect counters over the same time window with consistent scope:

| Metric | Suggested measurement | Signal to investigate |
| --- | --- | --- |
| Logical write bytes | Bytes sent by application | Denominator for WA |
| WAL bytes | Bytes written to log | Clarifies if WAL is counted |
| Flush bytes | Bytes of new SSTables | Flush cost |
| Compaction bytes read/written | Bytes read/written by compaction | Data rewrite portion |
| Point lookup files checked | Candidate files per lookup | File-level read amp |
| Storage bytes read | Physical bytes read | Byte-level read amp |
| Live logical bytes | Size of currently valid data | Denominator for SA |
| Physical disk bytes | Actual file footprint | Numerator for SA |
| Pending compaction bytes | Compaction debt | Risk of write stalls or rising read amp |

A systematic diagnosis:
1. Identify whether the rising metric is read, write, or space amplification.
2. Check run/SSTable counts, level sizes, and overlap degrees.
3. Check Bloom filter false positives, index hit rates, and cache hit rates.
4. Compare compaction throughput against incoming write rate.
5. Check for old snapshots or tombstones blocking version reclamation.
6. Change one parameter at a time and compare latency, throughput, bytes read/written, and disk footprint.

Do not compare two WA reports if one includes WAL and the other does not. Nor compare file-count read amplification with byte-count read amplification as if they were the same metric.

## 19. Choosing Merge and Compaction Strategies by Workload

| Workload | Usually suitable direction |
| --- | --- |
| Continuous writes, few reads | Tiered/size-tiered can cut rewrites |
| Heavy point lookups, tight read latency | Leveled compaction with tuned Bloom filters/indexes |
| Large range scans | Sorted SSTables, sequential block reads, reasonable merge fan-in |
| Frequent overwrites on keys | Compaction reclaims old versions when safe |
| Long-lived snapshot readers | Must retain versions; expect higher space amplification |
| SSD endurance limits | Monitor host writes, WAL, and compaction write bytes |
| Limited RAM | Choose fan-in and buffer count matching M/B |
| Continuously growing compaction debt | Increase compaction capacity or adjust ingest/strategy |

No single compaction strategy is optimal for every system. Base decisions on read/write ratio, key-range sizes, update distributions, snapshot lifetimes, RAM budgets, and device characteristics.

## 20. Self-Check Questions and Selection Workflow

### Self-Check Questions

1. Why do LSM systems produce multiple SSTables?
2. How do a sorted run and an SSTable differ?
3. How does two-pointer merging combine two sorted runs?
4. How does a k-way merge use a heap to combine k runs?
5. Why is fan-in bounded by M/B?
6. What quantity does the number of merge passes in external merge sort depend on?
7. How can read amplification be measured by file, block, and byte?
8. Bloom filters cut read amplification, yet what kind of error can they introduce?
9. What ratio defines write amplification?
10. Why must reports specify whether WAL and flush are included in WA?
11. How does compaction create write amplification?
12. How do leveled and tiered compaction trade off reads and writes?
13. How is space amplification computed from physical and live data?
14. Why can't a tombstone be deleted as soon as one compaction sees it?
15. How do old snapshots affect version purging and space amplification?
16. Why can reducing read amplification increase write amplification?
17. How do you distinguish compaction debt from cache misses?
18. When should leveled compaction, tiered compaction, or higher fan-in be preferred?

### Selection Workflow

1. Measure read/write ratios and query types (point lookups vs. range scans).
2. Explicitly define read, write, and space amplification using concrete metrics.
3. Determine RAM budget M, block B, run count k, and open file limits.
4. Use k-way merge for sequential block reads/writes while keeping fan-in within buffer bounds.
5. Choose leveled to reduce file overlap and read amplification; consider tiered if write amplification is the bottleneck.
6. Use Bloom filters and indexes to skip files/blocks guaranteed not to hold keys.
7. Retain tombstones/versions until snapshots and relevant levels no longer need them.
8. Monitor compaction backlog, bytes read/written, lookup files checked, and disk usage.
9. Tune compaction based on measured workloads rather than chasing a single metric.

**Key takeaway:** Merging combines sorted runs/SSTables into new runs, typically via k-way merge to read and write in blocks. Read amplification measures files/blocks/bytes read per logical datum retrieved; write amplification measures physical bytes written vs. logical bytes written; space amplification measures physical footprint vs. live data. Leveled compaction generally cuts reads and space at the cost of more rewrites; tiered compaction generally cuts rewrites while keeping more runs. Tombstones and snapshots determine when old versions can be safely discarded. Always define measurement scope before comparing amplification numbers.
