# Reducing Random Access and Number of Passes

When a dataset is larger than RAM, an algorithm with O(n log n) CPU time can still run very slowly if it repeatedly requests records scattered across storage. In **external-memory algorithms**, one cannot merely count comparisons, additions, or loops: one must ask **how many blocks move between RAM and external memory, how many random seeks occur, and how many passes must scan the entire dataset**.

Two core strategies:

1. **Reduce random access:** batch small requests, read/write in large blocks and in physical or key order, and avoid jumping between distant positions.
2. **Reduce passes:** perform multiple computations in one scan, generate long runs, merge multiple runs concurrently, partition into subsets small enough to process once, and avoid re-reading the entire file per query.

This lesson belongs to **External Memory**, focusing on the block I/O model, sequential scanning algorithms, **external merge sort**, merge passes and fan-in, blocking/buffering, batch processing, sort-based processing, hash partitioning, HDD/SSD impacts, streaming correctness, and real-world measurements.

A representative problem is sorting **N integer records** when RAM holds only a small slice of data. This lesson provides a standalone **Java 17+ program** that genuinely writes data to **temporary binary files**, reads size-bounded chunks, builds sorted runs, and **merges multiple runs via sequential streams**. Sample outputs and counts of **logical record reads/writes** are verified independently. Never confuse logical record counters with physical I/O operations: OS caching and buffer sizes cause the two counts to differ.

## 1. The Challenge When Data Does Not Fit Entirely in RAM

Suppose we need to process a file of N=100 million records, while RAM allocatable to the algorithm holds only a small fraction.

If an algorithm repeatedly jumps to a random record:

- Each jump may force loading a page or block not yet in cache.
- On mechanical disks, seek latency can vastly exceed sequential reading of contiguous blocks.
- On SSD/NVMe, mechanical seeks disappear, yet small random I/O still carries request overhead, IOPS limits, contention, and write amplification; sequential or batched access generally remains advantageous.
- If RAM cannot retain the working set, caches thrash continuously, re-reading the same data repeatedly.

Meanwhile, a program that reads contiguous blocks and batches many records at once exploits:

- File-level buffering and OS page cache.
- Read-ahead / prefetching.
- Large I/O requests.
- Fewer system calls per record.
- Steady sequential read/write bandwidth.

**First conclusion:** for the exact same CPU operation count, two different data access schedules can have vastly different actual runtimes.

## 2. Two Cost Models That Must Be Separated

The traditional **RAM model** treats an array element access or word operation as O(1) and analyzes total operation count.

The **external-memory / I/O model** examines:

- **N:** number of input records (or elements).
- **M:** number of records holdable in working RAM.
- **B:** number of records in one transfer block between RAM and external memory.
- **I/O:** one transfer of one block between the two tiers.
- Typically **M≥2B**, and merging multiple streams efficiently requires M larger than total input/output buffers.
- Fixed record size is assumed in basic analysis; variable-length records must switch to byte capacities and suitable packing algorithms.

Units of M and B must **match**. If N counts records, then M and B also count records. If a record is 100 bytes and a buffer is 1 MB, records per buffer must be derived from actual size (including encoding/metadata), never plugging B=1 MB directly into a record-based N/B formula.

### Scan Cost

Sequentially reading all N records takes roughly:

**Scan(N)=Θ(⌈N/B⌉) block transfers**,

ignoring partial leading/trailing block effects.

Reading and rewriting the entire dataset to another file takes roughly:

**2⌈N/B⌉ block transfers**,

one read pass and one write pass, excluding metadata, other cache misses, data syncing, and write amplification.

### The RAM Model and I/O Model Do Not Negate Each Other

Analyze **both CPU and I/O**. An algorithm with few block transfers yet expensive decompression or record comparison can still be slow; an algorithm with few comparisons yet excessive random I/O can also be slow.

## 3. How Do Random Access, Sequential Access, and Passes Differ?

**Random access** in this context means reading/writing non-contiguous positions, forcing the system to switch blocks, seek, or issue many small requests.

**Sequential access** walks data in physical order, typically reading/writing adjacent blocks and coalescing into large requests.

**A pass/scan** is one traversal over all or a substantial fraction of the dataset.

Three distinct quantities:

- A sequential pass can read N records in roughly N/B block transfers.
- A pass processing records in random key order can still generate heavy random I/O, even if each record is logically read once.
- An algorithm that never jumps randomly yet scans the whole file 100 times is still heavily I/O-bound.
- A program reading the same block repeatedly from page cache may trigger no matching physical disk I/O, yet still pays RAM/cache and syscall costs.

**Never report "1 pass" and conclude I/O is optimal.** Inspect how that pass executes and which memory tier actually serves the data.

## 4. Estimating Sizes Before Choosing an Algorithm

Suppose records have fixed size s bytes. Rough raw data size:

**D≈N·s bytes**,

excluding headers, indexes, alignment, checksums, and compression.

With working RAM R bytes and block size b bytes:

**M≈floor(R/s)** records.

**B≈floor(b/s)** records.

In practice, never allocate all of R to one data array: leave room for heap, GC, input/output buffers, file descriptors, queues, metadata, and runtime overhead.

### Record-Based Model Example

Given:

**N=12,000,000** records.

**M=1,048,576** records in RAM.

**B=1,024** records/block.

We produce:

**ceil(N/M)=12** initial runs.

If merging with 1 output block and one input block per run, maximum input streams under the buffer model is:

**k≤floor(M/B)−1=1,023**.

With only 12 runs, one merge round suffices after run generation.

One sequential read pass takes roughly **ceil(N/B)=11,719 block reads**. If run generation and the merge round each read and write all N records, ideal block transfers are roughly:

**2 stages × (11,719 reads + 11,719 writes)=46,876**.

This is a **model estimate**. Trailing run blocks, physical layouts, target files, filesystems, and caches can alter real I/O counts.

## 5. From Reading Single Records to Reading in Blocks

A poor approach for disk-resident data:

~~~text
for each requested record id:
    seek to its offset
    read just that record
    process it
~~~

If IDs are nearly random and the dataset exceeds RAM, every record can trigger a separate block transfer. Cost approaches **Θ(N)** I/Os for N requests, rather than **Θ(N/B)** I/Os when read in block order.

### Batching and Sorting I/O Requests

If requests permit reordering:

1. Collect a batch of requested IDs.
2. Sort by physical block offset.
3. Read blocks in ascending order.
4. Within each block, process all relevant IDs.
5. Output results ordered by **original request ID** to preserve caller ordering.

When multiple IDs fall in the same block, only one block read occurs within that batch if buffered.

### When Is Reordering Invalid?

If operations have order dependencies or side effects, reordering can alter outcomes. Interleaved writes to the same record, or queries bound to a point-in-time snapshot, cannot be arbitrarily permuted.

**An optimization is valid only if it preserves data semantics and consistency guarantees.**

## 6. Reducing System Calls with Buffering

Issuing a `read` syscall per 4-byte integer is generally an inefficient way to process large files.

Use **buffered streams or NIO `ByteBuffer`/`FileChannel`** to batch many records:

~~~text
disk/filesystem
      |
   large block read
      |
memory buffer [many records]
      |
parse many records in memory
~~~

On the write path:

~~~text
produce records
      |
append into output buffer
      |
flush large blocks
      |
filesystem/storage
~~~

### No Single Buffer Size Fits Every System

Growing buffers reduces syscalls and raises throughput up to a plateau. Oversized buffers can:

- Consume RAM needed for processing or merge fan-in.
- Increase GC or memory pressure.
- Increase unflushed dirty data.
- Imbalance concurrent I/O streams.

In the Java example, each stream uses `BufferedInputStream`/`BufferedOutputStream` with a fixed byte buffer, while actual **physical I/Os** remain governed by the runtime and OS.

## 7. One Scan, Multiple Tasks

Reducing passes does not always demand complex algorithms. If a large file requires computing:

- Sum of a column.
- Record count.
- Min/max values.
- Filtered record count.
- A bounded-domain histogram.

We can **fuse** these aggregations into **one sequential scan**:

~~~text
count = 0
sum = 0
min = +infinity
max = -infinity

for each record in a single sequential scan:
    count++
    sum += value(record)
    min = min(min, value(record))
    max = max(max, value(record))
~~~

Whereas separate passes might cost nearly `4·N/B` block reads, fusing costs one scan near `N/B`, trading a small amount of RAM for accumulators.

### When Simple Fusion Is Impossible

If step two depends on the **final output** of step one to decide how to handle each record—e.g., finding the exact global median before tagging every record above median in exact streaming with insufficient RAM for all records—an extra pass, temporary spill data, or a different algorithm may be required.

## 8. Pipelining, Early Filtering, and Early Projection

In a data pipeline, reading unused columns or writing temporary files before filtering generates unnecessary I/O.

Common improvements:

**Predicate pushdown:** filter out non-matching records early before expensive sort/join stages.

**Projection pushdown:** keep only needed fields; if columnar storage supports selective column reads, entire row payloads need not be read.

**Pipeline operators:** stream filter outputs straight into aggregates or writers without writing intermediate files only to re-read them once.

**Late materialization:** defer reading large payloads until a list of qualifying IDs is known, where storage layout supports it.

### Beware Illusory Gains

Reading a row-oriented file may still load entire blocks into RAM even if only one column is kept. Projection cuts physical I/O substantially only when storage layout and APIs support it. Evaluate every optimization against the **concrete storage format**.

## 9. External Merge Sort: Solution Framework

When `N≫M`, calling `Arrays.sort` safely on an entire file is impossible if it requires loading everything into heap.

**External merge sort** has two phases:

**Phase 1 — Run generation:**

1. Sequentially read up to M records into RAM.
2. Sort that chunk in RAM.
3. Write sequentially to a sorted **run file**.
4. Repeat until input ends.

This creates roughly:

**r=ceil(N/M)** initial runs,

when each run holds up to M records, ignoring buffer overhead.

**Phase 2 — Multiway merge:**

1. Open up to k input runs.
2. Give each input a read buffer, plus one output write buffer.
3. Keep a min-heap holding the first element of each run.
4. Repeatedly extract the smallest element, write to output, and read the next element from that exact run.
5. Repeat until all input runs exhaust.
6. If multiple runs remain after a round, execute another merge round.

Each merge round reduces up to k runs into one new run while maintaining ascending order.

## 10. Run Generation: Why Sequential Run Writes Beat Random Sorting

A misguided design keeps records in small structures and updates sorted positions directly in the output file, turning writes into random writes.

By contrast, run generation:

- Reads input sequentially.
- Sorts in RAM, where random access is far cheaper than random disk access.
- Writes sorted output runs contiguously.

Example:

~~~text
Input:  [14, -5, 8, 8, 1, 0, 27, -9, 6, 3, 2, 2, -1, 13, 4, 7, -3]

Chunk size = 4 records

Run 0: [-5, 8, 8, 14]
Run 1: [-9, 0, 1, 27]
Run 2: [2, 2, 3, 6]
Run 3: [-1, 4, 7, 13]
Run 4: [-3]
~~~

Every run is sorted, yet **the whole input is not yet globally sorted**. Runs must be merged before publishing final output.

### Optimizing Run Generation Further

**Replacement selection** uses a heap and eligibility rules to extend runs; under some random data models, average run length approaches 2M, though **doubling is never guaranteed for all inputs**. Under adverse distributions, the gain can vanish.

The Java code here uses fixed-size chunks for clear RAM bounds, easy verification, and distribution independence.

## 11. Multiway Merge Cuts Passes Compared to Two-Way Merge

Suppose there are r runs and each merge round combines up to k runs, k≥2.

After one round, remaining runs are roughly:

**ceil(r/k)**.

After p rounds, at most:

**ceil(r/k^p)** runs remain.

Rounds needed to reach one run:

**p=ceil(log_k r)** for r>1, and p=0 if r≤1.

### Why Does k Matter?

Given r=100 runs:

- 2-way merge needs `ceil(log₂100)=7` rounds.
- 4-way merge needs `ceil(log₄100)=4` rounds.
- 16-way merge needs `ceil(log₁₆100)=2` rounds.
- 100-way merge needs 1 round, if RAM and file descriptors permit.

Each round typically reads and rewrites most of the data. Increasing fan-in k sharply reduces **passes**, though each input stream consumes a buffer and a heap entry.

### Memory Constraint

If each input buffer holds B records and output also needs B records, roughly:

**(k+1)B ≤ M**.

Hence:

**k ≤ floor(M/B)−1**.

This is an **ideal bound**; real RAM also funds the heap, metadata, JVM, object overhead, and I/O pipelines. Never allocate 100% of M to buffers alone.

## 12. I/O Complexity of External Merge Sort

With N records, RAM M, and block B (all in matching units), full-pass stages cost:

- Run generation: roughly **2N/B I/Os**.
- Each full merge round: roughly **2N/B I/Os**.
- Roughly **ceil(log_k ceil(N/M))** merge rounds under k-way merge.

This yields a bound of the form:

**O((N/B)·[1+log_k max(1,N/M)])**,

for k≥2 ignoring ceiling effects, with constants covering read/write per stage.

In the standard external-memory model, general sorting I/O is commonly written:

**Sort(N)=Θ((N/B)·[1+log_{M/B}(N/B)])**,

interpreting the logarithm as floored at 0, under standard assumptions on M, B, and comparison/indivisibility models. Formulas are **asymptotic**, not exact syscall promises.

### CPU and I/O

Run generation spends comparison time sorting each chunk in RAM. K-way heap merge handles N elements per round, taking roughly O(N log k) CPU per merge round.

Therefore analyze:

**Time_CPU** and **I/O_block_transfers** separately.

An algorithm with near-optimal I/O can still become CPU-bound if key comparisons are expensive.

## 13. Merge Pass Count Example on 17 Records

With the 17-element input from section 10:

**Chunk size=4** creates 5 runs of lengths:

**[4,4,4,4,1]**.

Choose **fan-in k=3**:

**Round 1:**

- Merge the first three runs: 4+4+4=12 elements.
- Merge the remaining two runs: 4+1=5 elements.
- **2 runs** remain, of lengths [12,5].

**Round 2:**

- Merge both runs: 12+5=17 elements.
- **1 globally sorted run** remains.

Thus:

**initialRuns=5**.

**mergeRounds=2**.

**mergeBatches=3** (two batches in round 1 and one batch in round 2).

### Counting Logical Records, Not Block I/O

Run generation:

- Reads 17 records.
- Writes 17 records.

Both merge rounds process all 17 records:

- Round 1 reads/writes 17.
- Round 2 reads/writes 17.

Total inside **the sorter itself, excluding initial input creation and output verification reading**:

**logicalReads=17+17+17=51**.

**logicalWrites=17+17+17=51**.

The count 51 measures **algorithm-level record reads/writes**. With 4-byte binary `int`s, each direction represents 204 payload bytes flowing through the sorter, **not 51 physical disk I/Os**.

## 14. Carrying Forward a Singleton Run to the Next Round

Not every round must read and rewrite **every** element.

If a group contains **only one run**, we can carry that run's path forward directly to the next round without reading or rewriting it. This is **carry-over**.

Example with 9 elements, chunk=3, fan-in=2:

~~~text
Initial runs: [3,3,3]
Round 1: merge [3,3] -> [6]; carry [3]
Round 2: merge [6,3] -> [9]
~~~

Logical record reads:

- Run generation: 9.
- Round 1: 6, because the length-3 run carries intact.
- Round 2: 9.

**Total reads=24**, writes=24.

Using a formula assuming every round reads/writes N=9 predicts 27 reads and 27 writes. That is a **simple upper bound**, whereas an implementation with carry-over saves 3 reads and 3 writes in round 1.

### Counting Rounds and Batches Separately

One round may contain multiple **merge batches**. Major scan passes relate to rounds; new files created and heap setups relate to batches. Track both separately.

## 15. Heap for K-Way Merge and Correctness

Each input run is sorted ascending. The heap always retains the **current smallest unconsumed element** from every non-exhausted run.

Invariant:

**The smallest element across all unemitted data resides in the heap**.

Because any non-empty run has its suffix head no larger than any element behind it, the minimum across all run heads is the minimum across all remaining data.

After extracting an element from run j:

1. Write it to output.
2. Read the next element from **that same run j**.
3. Push the new element onto the heap if present.

By induction, output stays nondecreasing and preserves the exact multiset across all input runs.

### Duplicates

If two runs both hold 8, both 8s must be written. The comparator can tie-break by run index for deterministic execution. For payload records requiring **stable sorting**, attach an original sequence number or choose an appropriate stable merge strategy; sorting plain `int`s does not demonstrate payload stability.

## 16. Multiway Merge and Real Buffers

In the conceptual model, each input run has one block buffer, output has one block buffer, and the heap holds up to k heads.

Layout:

~~~text
input run 0 --> buffered reader --\
input run 1 --> buffered reader ---\ 
input run 2 --> buffered reader ----> min-heap --> buffered writer --> output run
...
input run k --> buffered reader ---/
~~~

Opening at most **k input streams** per batch avoids exceeding open-file-descriptor limits.

### Large Fan-In Is Not Always Better

- Each stream consumes buffer RAM.
- Larger heap increases pop/push cost as O(log k).
- Many concurrent streams can keep I/O schedulers and caches busy.
- Memory is also needed for the output buffer, parsing, key comparison, and runtime.
- Maximum open files depend on OS and process configuration.

Pick k from **RAM budget, block size, file descriptors, and benchmarks**, instead of blindly setting k equal to total run count regardless of resources.

## 17. Reducing Reads in Aggregation Queries

When computing multiple statistics over the same dataset, build a **streaming aggregation**:

~~~text
read each record once:
    if record passes filter:
        update count
        update sum
        update min/max
        update per-group aggregate if memory permits
~~~

If data is already grouped by key, group-by runs in **one sequential pass** with O(1) state for the current group.

If input is ungrouped/unsorted and distinct groups exceed RAM:

- External-sort records by group key, then aggregate while scanning.
- Hash-partition records into small buckets, then aggregate each bucket.
- Use approximate sketches if error tolerances allow.
- Controlled spilling of cold groups to disk.

### When Groups Exceed RAM

An out-of-RAM grouping `HashMap` suffers heavy page faults and random accesses. To avoid this, partition data into bucket files **written sequentially via buffers**, then process each bucket in RAM if small enough.

Never claim partitioning always needs just two passes; skewed data can produce oversized buckets requiring repartitioning or a sort-based fallback.

## 18. Sort-Based Grouping vs. Hash Partitioning

Two classic database techniques to curb random access:

**Sort-based:**

1. External-sort records by group key.
2. Scan sorted output.
3. Aggregate consecutive records sharing the same key.

Trades sorting I/O for simple, streamable aggregation of adjacent equal keys.

**Hash-based partitioning:**

1. Use `hash(key)` to route records across partitions.
2. Buffer per-partition outputs and write in blocks.
3. Read each partition into RAM and aggregate.
4. If a partition exceeds RAM, repartition further or fall back.

Hashing avoids sorting the entire dataset when only grouping is needed, with trade-offs around **skew, partition count, buffer memory, and overflow buckets**.

### Never Write Unbuffered Single Records to Buckets

With 1,000 buckets, issuing a tiny write syscall per record interleaves writes across files and generates heavy random write traffic. **Buffer per bucket** and flush in blocks, or cap open buckets and run controlled multi-pass partitioning.

## 19. Block Nested-Loop Join Instead of Record-by-Record Nested Loops

Suppose we join two relations R and S that do not fit in RAM.

A naive nested loop:

~~~text
for each record r in R:
    scan all records s in S:
        if joinKey(r) == joinKey(s):
            output pair
~~~

When R has many records, S is rescanned far too many times.

### Blocking the Outer Relation by RAM Blocks

If buffers hold **m−2 blocks** of R (reserving one block for S input and one for output), load each chunk of R into RAM and scan S once per chunk.

Let:

- **r** = blocks in R.
- **s** = blocks in S.
- **m** = RAM blocks allocated to the join.

Approximate I/O for **block nested-loop join** with R as outer:

**r + ceil(r/(m−2))·s**,

for m>2, excluding output writes.

Compared to scanning S per record of R, S scans drop sharply as m grows.

### When Is Sort-Merge Join Better?

If R and S are already sorted by join key, scanning both sides is near-linear in blocks plus duplicate-group handling.

If unsorted, external sorting carries an upfront cost, though sorted order/indexes may benefit other queries. Choice depends on **input order, RAM, and output size**.

## 20. Reducing Random Access in Large Graph Processing

On graphs with billions of edges, traversing neighbors via scattered object pointers causes severe cache misses and I/O.

Improvements:

- Store adjacency lists in compact layouts like **CSR/CSC**, packing neighbor edges contiguously per vertex.
- Group processing of vertices sharing a partition.
- Sort edge updates by destination vertex prior to state writes.
- Batch requests targeting the same block/chunk.
- Keep compact structures like vertex metadata in RAM across iterations if feasible.
- Choose **scan/partition-based** graph algorithms over random edge-per-query lookups.

### Never Reorder When It Alters Algorithm Semantics

Graph algorithms often have ordering or frontier dependencies: round-based state updates, shortest-path levels, or step consistency. Reorder I/O only when preserving **logical invariants**.

Double buffering (old state / new state) may be required so a pass never mixes updates from the current iteration into reads expecting prior state.

## 21. Indexes: Cutting Read Volume Yet Potentially Increasing Random I/O

A B-tree index lets selective queries skip full-file scans:

- Looking up a rare key reads only a few index and data pages.
- Range scans across contiguous leaf pages can be very fast.
- Retrieving a large fraction of scattered rows via random index lookups can be slower than a single sequential scan.

### Covering Indexes

If an index contains all columns required by a query, the engine answers from the index alone without fetching base rows, cutting random table lookups.

### Statistics and the Query Planner

The crossover between index scan and full table scan depends on selectivity, clustering, page cache, storage hardware, and optimizer statistics.

Never claim "an index always costs less I/O than a scan"; when a query returns most of the table, scanning can win.

## 22. LSM-Trees, B-Trees, and Read/Write Trade-Offs

**B-trees** support updates and lookups via page trees, though random inserts/updates may modify non-contiguous pages.

**LSM-trees** buffer writes in memory and flush them as immutable sorted files (SSTables); background compaction merges data to keep lookups structured.

LSM benefits:

- Converts many small random writes into larger sequential writes.
- Exploits batching and merge/compaction.

Trade-offs:

- **Write amplification:** records may be rewritten multiple times across levels.
- **Read amplification:** lookups may consult multiple levels/files, typically aided by Bloom filters and indexes.
- **Space amplification:** temporary duplicate or obsolete versions exist.
- Background compaction I/O can contend with foreground workloads.

### Avoid Absolute Statements

Never say "LSM always beats B-tree" or "B-trees always do random I/O." Real behavior depends on cache ratios, read/write mix, key distribution, implementation, storage, and compaction policies.

## 23. HDD, SSD, NVMe: Logical I/O vs. Physical I/O

**HDD:** seek and rotational latency make small random I/O far worse than sequential streaming.

**SSD/NVMe:** no mechanical seeks, yet random reads/writes still face:

- Request and device overhead.
- IOPS, queue depth, and latency limits.
- Write amplification, erase blocks, and internal FTL mapping.
- Sensitivity to request size and parallelism.

This narrows the random/sequential gap **relative to some HDD scenarios**, without making random access free.

### Measure the Right Device Under Proper Conditions

A benchmark reading a recently accessed file may hit OS page cache without touching the SSD. Measuring physical storage requires controlling cache warmup and appropriate I/O flags while avoiding destructive tests.

For this educational task, the Java program reports **logical record transfers**, without claiming physical seek or SSD throughput measurements.

## 24. Read-Ahead, Async I/O, and Parallelism

During sequential reads, the system can predict upcoming blocks and **prefetch** into RAM. Asynchronous I/O pipelines can overlap:

**I/O read → CPU processing → I/O write**.

Improvements:

- Double buffering.
- Prefetching from each input run during merge.
- Writing large chunks rather than flushing per record.
- Tuning I/O concurrency to avoid saturating the device.
- Separating read/write queues when throughput and latency needs differ.

### Parallelism Does Not Automatically Reduce Passes

Running 8 threads scanning a file 8 times creates more total I/O than a single pass, potentially causing bandwidth contention. Parallelism primarily cuts **wall-clock latency** given adequate I/O bandwidth and independent work.

Distinguish:

- **I/O volume:** total bytes/blocks transferred.
- **I/O operations:** request count.
- **Wall-clock latency:** elapsed time.
- **CPU utilization:** CPU load.

An optimization may reduce latency without reducing bytes, or lower IOPS while moving the exact same bytes.

## 25. Compression and Reducing Block Transfers

Compression shrinks data read/written:

- Smaller inputs/outputs ⇒ fewer bytes over the bus/disk.
- Higher effective records per block.
- Potential speedups when I/O-bound.

Yet compression spends CPU and can hinder random seeking into compressed streams.

### Chunked Compression

Splitting files into independent **compressed blocks** with an offset index balances:

- Efficient sequential reads.
- Ability to fetch a specific chunk on demand.
- Partial decompression without unpacking the whole file.

### Do Not Measure Compression Ratio Alone

Measure decompression CPU, latency, cache pressure, and metadata-driven block skipping. A format great for archival scans may hurt random point lookups.

## 26. Spill-to-Disk and Strict Memory Management

**Spilling** moves intermediate data from RAM to disk when memory budgets fill.

Common bugs:

- Holding all N records in an `ArrayList` before writing out, leaving the external algorithm O(N) RAM.
- Opening thousands of runs simultaneously, hitting descriptor limits.
- Allocating buffers for all runs at once without subtracting them from the memory budget.
- Writing one file per record, exploding metadata overhead.
- Leaking temp files on job failure, filling disk.
- Ignoring peak temporary disk usage despite low RAM usage.

### Design Principles

Explicitly bound:

- Records per in-memory sort chunk.
- Input streams per merge batch.
- Size of each stream buffer.
- Output buffer size.
- Temp file counts and disk space.
- Cleanup policy on failure or cancellation.

The Java code below uses **`chunkSize`** and **`fanIn`** as illustrative parameters, retaining at most one heap record per input stream during merge. Internal `BufferedInputStream` objects also consume RAM, so `chunkSize` is **not** the entire real budget M in integer units.

## 27. Measuring Logical vs. Physical Costs Separately

To compare two external sort implementations, record:

**LogicalReads:** records read during run generation and merge phases.

**LogicalWrites:** records written out to runs.

**InitialRuns:** runs created after chunking.

**MergeRounds:** major merge pass rounds.

**MergeBatches:** groups of at least two runs merged into one run.

**PhysicalReads/Writes:** blocks or bytes actually processed by storage hardware; obtained via OS tooling, runtime instrumentation, or tracing—never inferred directly from record-level counters.

### Why Not Count `readInt` Calls as IOPS?

In Java, `DataInputStream.readInt` reads 4 bytes from a `BufferedInputStream` that already prefetched an 8192-byte chunk. Thousands of `readInt` calls may map to only a handful of OS reads, which themselves may hit OS page cache.

Thus:

**recordReads=51 does not mean physicalDiskReads=51**.

Likewise, writes do not correspond one-to-one with `write` syscalls or device writes.

## 28. Java 17+ — Real External Sequential Sort Using Temp Files

The program below:

1. Generates a **binary `int` input file** for each test case (demo setup only).
2. **Sequentially reads** input up to `chunkSize` integers at a time and sorts each slice in RAM.
3. Writes a sorted binary `int` run to a temporary file using buffered streams.
4. Merges groups of up to `fanIn` runs via **`PriorityQueue`**, holding one head per stream with buffered reads/writes.
5. When a round leaves a single odd run, **carries its path intact** without re-reading or rewriting.
6. Loops until one sorted output run remains.
7. On small demo inputs, loads output into RAM solely to **verify correctness** against `Arrays.sort` and print stdout. Reading the whole output to print **is not part of core external sort** and is unsuitable for huge data.
8. Deletes temporary files on exit.

**Filename: ExternalSequentialSortDemo.java**

~~~java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.stream.Stream;

public class ExternalSequentialSortDemo {

    static final int IO_BUFFER_BYTES = 8192;

    static final class Counters {
        long reads;
        long writes;
    }

    record Head(int value, int source) {}

    record Result(
            Path sortedFile,
            int initialRuns,
            int mergeRounds,
            int mergeBatches) {}

    static DataInputStream openRead(Path path)
            throws IOException {
        return new DataInputStream(
                new BufferedInputStream(
                        Files.newInputStream(path),
                        IO_BUFFER_BYTES));
    }

    static DataOutputStream openWrite(Path path)
            throws IOException {
        return new DataOutputStream(
                new BufferedOutputStream(
                        Files.newOutputStream(path),
                        IO_BUFFER_BYTES));
    }

    // Create the demo input. Not counted as sort I/O.
    static void writeDemoInput(Path file, int[] values)
            throws IOException {
        try (DataOutputStream out = openWrite(file)) {
            for (int value : values) {
                out.writeInt(value);
            }
        }
    }

    // At most chunkSize int records are sorted in RAM.
    static List<Path> createSortedRuns(
            Path input, Path dir, int chunkSize,
            Counters counters) throws IOException {

        List<Path> runs = new ArrayList<>();

        try (DataInputStream in = openRead(input)) {
            boolean reachedEnd = false;

            while (!reachedEnd) {
                int[] chunk = new int[chunkSize];
                int count = 0;

                while (count < chunkSize) {
                    try {
                        chunk[count] = in.readInt();
                        counters.reads++;
                        count++;
                    } catch (EOFException end) {
                        reachedEnd = true;
                        break;
                    }
                }

                if (count == 0) {
                    break;
                }

                Arrays.sort(chunk, 0, count);

                Path run = Files.createTempFile(
                        dir, "sorted-run-", ".bin");

                try (DataOutputStream out =
                             openWrite(run)) {
                    for (int i = 0; i < count; i++) {
                        out.writeInt(chunk[i]);
                        counters.writes++;
                    }
                }

                runs.add(run);
            }
        }

        return runs;
    }

    // The input files are already individually sorted.
    static void mergeGroup(
            List<Path> group, Path output,
            Counters counters) throws IOException {

        List<DataInputStream> readers = new ArrayList<>();

        PriorityQueue<Head> heap =
                new PriorityQueue<>(
                        Comparator.comparingInt(Head::value)
                                .thenComparingInt(Head::source));

        try (DataOutputStream out = openWrite(output)) {
            for (int source = 0; source < group.size();
                    source++) {
                DataInputStream in = openRead(
                        group.get(source));
                readers.add(in);
                pushNext(in, source, heap, counters);
            }

            while (!heap.isEmpty()) {
                Head head = heap.remove();

                out.writeInt(head.value());
                counters.writes++;

                pushNext(
                        readers.get(head.source()),
                        head.source(),
                        heap,
                        counters);
            }
        } finally {
            for (DataInputStream in : readers) {
                in.close();
            }
        }
    }

    static void pushNext(
            DataInputStream in, int source,
            PriorityQueue<Head> heap, Counters counters)
            throws IOException {

        try {
            int value = in.readInt();
            counters.reads++;
            heap.add(new Head(value, source));
        } catch (EOFException end) {
            // This run is exhausted.
        }
    }

    static Result sort(
            Path input, Path dir,
            int chunkSize, int fanIn, Counters counters)
            throws IOException {

        if (chunkSize < 1 || fanIn < 2) {
            throw new IllegalArgumentException(
                    "chunkSize >= 1 and fanIn >= 2 required");
        }

        // The binary format is exactly 4 bytes per int.
        if (Files.size(input) % Integer.BYTES != 0) {
            throw new IOException(
                    "Input length is not a multiple of 4");
        }

        List<Path> runs = createSortedRuns(
                input, dir, chunkSize, counters);

        int initialRuns = runs.size();
        int rounds = 0;
        int batches = 0;

        if (runs.isEmpty()) {
            Path empty = Files.createTempFile(
                    dir, "empty-result-", ".bin");

            return new Result(empty, 0, 0, 0);
        }

        while (runs.size() > 1) {
            List<Path> next = new ArrayList<>();

            for (int i = 0; i < runs.size(); i += fanIn) {
                int to = Math.min(i + fanIn, runs.size());
                List<Path> group = runs.subList(i, to);

                if (group.size() == 1) {
                    // Carry the run without rereading/rewriting.
                    next.add(group.get(0));
                    continue;
                }

                Path merged = Files.createTempFile(
                        dir, "merged-run-", ".bin");

                mergeGroup(group, merged, counters);
                next.add(merged);
                batches++;

                for (Path old : group) {
                    Files.delete(old);
                }
            }

            runs = next;
            rounds++;
        }

        return new Result(
                runs.get(0), initialRuns, rounds, batches);
    }

    // Only the DEMO verifier loads all output into RAM.
    static int[] readDemoOutput(Path file)
            throws IOException {

        List<Integer> values = new ArrayList<>();

        try (DataInputStream in = openRead(file)) {
            while (true) {
                try {
                    values.add(in.readInt());
                } catch (EOFException end) {
                    break;
                }
            }
        }

        return values.stream()
                .mapToInt(Integer::intValue)
                .toArray();
    }

    static void runCase(
            String name, int[] values,
            int chunkSize, int fanIn, Path tempDir)
            throws IOException {

        Path input = Files.createTempFile(
                tempDir, "input-", ".bin");

        writeDemoInput(input, values);

        Counters counters = new Counters();

        Result result = sort(
                input, tempDir, chunkSize, fanIn, counters);

        int[] actual = readDemoOutput(result.sortedFile());
        int[] expected = values.clone();
        Arrays.sort(expected);

        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError(
                    "External sort mismatch: " + name);
        }

        System.out.println(
                name + " sorted: " + Arrays.toString(actual));

        System.out.println(
                name + " runs=" + result.initialRuns()
                + ", rounds=" + result.mergeRounds()
                + ", batches=" + result.mergeBatches()
                + ", reads=" + counters.reads
                + ", writes=" + counters.writes);
    }

    public static void main(String[] args)
            throws Exception {

        Path tempDir = Files.createTempDirectory(
                "external-sequential-sort-demo-");

        try {
            runCase("Mixed",
                    new int[] {
                            14, -5, 8, 8, 1, 0, 27, -9, 6,
                            3, 2, 2, -1, 13, 4, 7, -3
                    }, 4, 3, tempDir);

            runCase("Single run",
                    new int[] {5, -1, 5},
                    4, 3, tempDir);

            runCase("Empty",
                    new int[] {},
                    4, 3, tempDir);

            runCase("Duplicates",
                    new int[] {
                            4, 4, 4, -2, -2,
                            4, 1, 1, 1, 0
                    }, 3, 2, tempDir);

            runCase("Carry over",
                    new int[] {9, 7, 5, 3, 1, 2, 4, 6, 8},
                    3, 2, tempDir);
        } finally {
            // Only flat temp files are created by this demo.
            try (Stream<Path> files = Files.list(tempDir)) {
                for (Path file : files.toList()) {
                    Files.deleteIfExists(file);
                }
            }

            Files.deleteIfExists(tempDir);
        }

        System.out.println("All cases verified.");
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ExternalSequentialSortDemo.java
java ExternalSequentialSortDemo
~~~

**Exact program output:**

~~~text
Mixed sorted: [-9, -5, -3, -1, 0, 1, 2, 2, 3, 4, 6, 7, 8, 8, 13, 14, 27]
Mixed runs=5, rounds=2, batches=3, reads=51, writes=51
Single run sorted: [-1, 5, 5]
Single run runs=1, rounds=0, batches=0, reads=3, writes=3
Empty sorted: []
Empty runs=0, rounds=0, batches=0, reads=0, writes=0
Duplicates sorted: [-2, -2, 0, 1, 1, 1, 4, 4, 4, 4]
Duplicates runs=4, rounds=2, batches=3, reads=30, writes=30
Carry over sorted: [1, 2, 3, 4, 5, 6, 7, 8, 9]
Carry over runs=3, rounds=2, batches=2, reads=24, writes=24
All cases verified.
~~~

### Why Is This a Real External Sort?

In **core sort**, data comes from a binary file via `BufferedInputStream`. Run generation retains at most **`chunkSize` `int`s** in the array being sorted. Multiway merge retains **one `Head` on the heap per input stream**, plus I/O buffers.

Intermediate runs are genuine files on external storage; data is never combined into an N-element array for global sorting.

**Demo-only exception:** `readDemoOutput` loads small results into RAM to verify against `Arrays.sort` and print. On large datasets, replace this with a **sequential streaming consumer** or **record-by-record stream comparison**, never loading all data.

### What Do `reads`/`writes` Statistics Mean?

`Counters` tracks only successful `readInt`/`writeInt` calls inside **run generation + merge**.

They **exclude**:

- Initial writes of demo arrays to input files.
- Output reads for printing.
- Metadata operations.
- Actual block I/O and OS page-cache behavior.

Hence 51 reads / 51 writes for `Mixed` represent **logical record operations**, not 51 physical disk read commands.

## 29. Cost Analysis of This Java Program

**Run generation:**

- Reads all N records once.
- Sorts chunks of at most C records, where `C=chunkSize`.
- Writes each chunk as one run.
- Total sorting CPU is O(N log C) in general.
- Logical reads=N, writes=N.

**Merge rounds:**

- `r=ceil(N/C)` initial runs.
- Each round shrinks runs to at most `ceil(r/k)`, `k=fanIn`.
- `P=ceil(log_k r)` rounds when `r>1`.
- Each record participates in at most P merge rounds.
- Heap CPU is O(NP log k) for merged records.
- Logical reads/writes per side **≤N(1+P)**; possibly lower thanks to carry-over.

**Memory beyond buffers:**

- Run generation: O(C) integers.
- Merge: O(k) `Head` records and streams.
- `Path` list and temp-file bookkeeping: O(r) references, which can matter when run counts grow huge.

### Java Memory Reality

`BufferedInputStream`/`BufferedOutputStream` allocate byte buffers per stream. With `fanIn=k`, byte buffers per batch alone approach:

**(k+1)·IO_BUFFER_BYTES**,

excluding heap nodes, `ArrayList`s, `Path` objects, and JVM overhead.

Therefore, production configuration must pick **C, k, and buffer size** so total RAM stays within budget, rather than looking solely at O(C+k) and assuming zero other costs.

### Block-Level Complexity

If C≈M records and buffers transfer B records/block, the ideal I/O model returns:

**O((N/B)·[1+ceil(log_k ceil(N/M))])**.

This bridges streaming code and external-memory analysis.

## 30. Independent QA for External-Memory Sorting

A simple oracle for small inputs:

**expected = an input copy sorted in RAM by an independent algorithm**.

After the external sorter finishes:

1. Read output and verify exact record count.
2. Compare position-by-position against `expected`.
3. Verify duplicates and negatives are preserved.
4. Verify output is nondecreasing.
5. Compare input multiset vs. output multiset.
6. Verify `mergeRounds` and `initialRuns` match run structure.
7. Verify logical record read/write counts against actual elements processed per batch.
8. Verify original input file remains intact in the example.

### Mandatory Cases

- N=0: zero runs, empty output, 0 rounds.
- N<C: 1 run, no merge needed.
- N=C: one full run, no extra empty run.
- N=C+1: two runs, needing one merge round if `fanIn≥2`.
- N not divisible by C: short trailing run.
- Duplicates.
- Negatives, `Integer.MIN_VALUE`, and `Integer.MAX_VALUE`.
- Ascending, descending, and all-equal inputs.
- `fanIn=2` and `fanIn` larger than run count.
- Run count not divisible by `fanIn`, exercising carry-over.
- Corrupted input not a multiple of 4 bytes: program must reject format.
- File exceeding physical RAM: verify no `readAll` calls in core.

### Why Use an Independent Oracle?

Comparing two external-merge implementations sharing the same heap bug could pass both. An `Arrays.sort` oracle on **small** arrays plus multiset checking catches dropped records or broken merges.

Repeated random trials alone do not prove worst-case bounds for all inputs; correctness is proved via sorted-run and k-way merge invariants, and cost bounds via read/write counts across rounds.

## 31. Further Reducing Passes: Architectural Choices

If initial runs are numerous, options include:

**Increase initial run size:** allow larger chunk C when the memory budget truly supports it. From `r=ceil(N/C)`, smaller r lowers rounds.

**Increase fan-in:** if RAM accommodates k input buffers and 1 output buffer, merge more runs per round.

**Build longer runs via replacement selection:** can help on certain input distributions, at extra CPU cost and with no universal length guarantee.

**Do not re-merge singletons:** carry-over saves logical transfers.

**Pipeline next stage with final merge output:** if a downstream stage only reads output sequentially, consume the final merge stream directly instead of writing and re-reading, accounting for retry/recovery and API contracts.

**Avoid unnecessary intermediate materialization:** when consumers can process streaming output, avoid persisting an intermediate file.

### Optimization Limits

Cutting passes can raise RAM and open-stream counts or complicate error handling. On small workloads, file-open and heap overhead can exceed I/O savings.

Always start by measuring the real bottleneck, then pick the trade-off.

## 32. Error Handling, Durability, and Temporary Data

The demo cleans up temp files on normal exit or exceptions caught inside `try`. Production systems must also address:

- Process or machine crashes leaving orphaned temporary files.
- Running out of disk space mid-run.
- Never publishing an incomplete output as a valid final file.
- Atomic publish/rename where supported on the same filesystem, plus `fsync`/durability when required by contract.
- Retries tracking completed stages without double-merging records.
- Verifying checksums, record counts, file lengths, schema versions, and encodings.
- Bounding temp file counts rather than retaining all runs indefinitely.
- Never deleting original inputs during cleanup.
- Monitoring disk pressure and free space before huge jobs start.

### Do Not Confuse Flush with Durability

Pushing bytes from `BufferedOutputStream` to a file descriptor does not guarantee bytes are durable on the physical device. Strong durability needs `fsync`/force, safe renames, and environment-appropriate recovery.

The Java example **demonstrates the algorithm and sequential I/O flow**, not a transactional durable storage engine with crash recovery.

## 33. Common Mistakes

1. **Counting only O(n log n) CPU while ignoring block I/O** when data exceeds RAM.
2. **Confusing one `readInt` with one physical disk I/O**, forgetting buffered streams and OS page cache.
3. **Confusing number of passes with number of seeks**, which are distinct metrics.
4. **Reading single records at random offsets** instead of sorting IDs and batching by block.
5. **Sorting request IDs without saving original IDs**, returning results out of order.
6. **Reordering dependent write operations**, breaking semantics.
7. **Scanning a file repeatedly for statistics that could be fused**, wasting block reads.
8. **Creating unnecessary intermediate files**, forcing redundant writes and reads.
9. **Assuming predicate pushdown cuts physical I/O on every row store** regardless of layout.
10. **Holding all N elements in an `ArrayList` and calling it external sorting**, leaving RAM at O(N).
11. **Writing unsorted runs**, causing the merge heap to emit wrong order.
12. **Merging runs by taking arbitrarily from any stream instead of the smallest head**, corrupting order.
13. **Reading the next element from the wrong stream after popping the heap**, dropping or duplicating records.
14. **Ignoring duplicate values**, losing multiset semantics.
15. **Confusing numeric sortedness with stable sorting**, scrambling payload order.
16. **Opening all runs at once without RAM or file descriptors**, failing on resource limits.
17. **Increasing fan-in while forgetting input/output buffers**, blowing the memory budget.
18. **Treating `chunkSize` as all of M while ignoring stream buffers**, miscalculating budgets.
19. **Failing on N=0 or a single run**, trying to merge an empty queue.
20. **Rewriting a singleton group unnecessarily**, wasting I/O.
21. **Counting merge batches as merge rounds**, misreporting metrics.
22. **Assuming every round reads all N**, ignoring carry-over.
23. **Claiming 51 logical reads means 51 disk reads**, conflating metrics.
24. **Counting demo verifier reads into sorter counters**, skewing algorithm comparisons.
25. **Omitting buffered writes**, issuing many tiny syscalls.
26. **Writing one record per partition file**, causing severe metadata overhead.
27. **Hash partitioning without skew handling**, overflowing RAM on heavy buckets.
28. **Using record-by-record nested-loop joins** instead of block nested loops.
29. **Blindly transferring HDD seek ratios quantitatively to SSDs** without benchmarking.
30. **Benchmarking a page-cached file and concluding random disk access is fast**, measuring the wrong tier.
31. **Adding I/O threads and assuming total bytes transferred drop**, usually changing only latency/parallelism.
32. **Ignoring temporary disk space**, running out of disk mid-job.
33. **Ignoring malformed/truncated inputs**, silently dropping broken trailing bytes.
34. **Skipping output record-count verification**, missing lost elements in merge.
35. **Failing to distinguish read amplification from write amplification**, under-reporting cost.
36. **Using memory-mapped files assuming page faults are free**, ignoring paging I/O.
37. **Omitting M, B, and N conditions on `Sort(N)`**, misapplying the formula.
38. **Claiming exactly `ceil(log_k r)` full-data passes always occur**, ignoring carry-over and pipelining.
39. **Omitting O(q log q) ID sorting or O(N log C) CPU cost**, giving incomplete analysis.
40. **Ignoring decompression CPU in compression optimizations**, missing shifted bottlenecks.
41. **Allocating more bucket buffers than RAM allows**, spilling or thrashing.
42. **Assuming any compressed file supports O(1) random access**, missing chunk indexes.
43. **Confusing sequential disk scans with database index scans**, where layout differs greatly.
44. **Claiming indexes always beat full scans**, ignoring selectivity.
45. **Claiming LSM always beats B-tree**, ignoring read/write amplification.
46. **Ignoring snapshot consistency** when pipelines read mutating data.
47. **Lacking publish/cleanup protocols**, exposing incomplete outputs.
48. **Treating `flush` as device durability**, ignoring explicit durability requirements.
49. **Reducing passes by altering meaningful record order**, breaking correctness.
50. **Benchmarking only one tiny workload**, unrepresentative of production.

## 34. Practice Exercises with Answers

**Exercise 1.** With N records and B records/block, how many block reads does one full sequential scan cost in the model?  
**Answer:** Θ(⌈N/B⌉).

**Exercise 2.** Roughly how much ideal I/O to read and write a copy of all N records?  
**Answer:** Roughly 2⌈N/B⌉ block transfers.

**Exercise 3.** N=12,000,000, M=1,048,576 records; roughly how many initial runs if each run holds at most M?  
**Answer:** ceil(12,000,000/1,048,576)=12.

**Exercise 4.** With M/B=1024 buffers and 1 reserved for output, at most how many input buffers in the simple model?  
**Answer:** 1023.

**Exercise 5.** 12 runs, fan-in=1023 needs how many merge rounds?  
**Answer:** 1.

**Exercise 6.** 100 runs, fan-in=2, how many rounds?  
**Answer:** ceil(log₂100)=7.

**Exercise 7.** 100 runs, fan-in=16, how many rounds?  
**Answer:** ceil(log₁₆100)=2.

**Exercise 8.** 17 records, chunk 4 creates how many runs and of what lengths?  
**Answer:** 5 runs of lengths [4,4,4,4,1].

**Exercise 9.** Those five runs merged with fan-in 3 require how many rounds and batches?  
**Answer:** 2 rounds, 3 merge batches.

**Exercise 10.** Run generation and two merge rounds each process 17 records; how many logical reads per side does the sorter count?  
**Answer:** 51 reads and 51 writes.

**Exercise 11.** Do 51 logical reads mean 51 disk I/Os?  
**Answer:** No; buffered I/O and OS caching alter the mapping.

**Exercise 12.** Three runs of lengths [3,3,3], fan-in=2; how many records read/written in round 1 if the third run carries over?  
**Answer:** 6 records per side.

**Exercise 13.** After round 1 leaves [6,3], how many records must round 2 merge?  
**Answer:** 9.

**Exercise 14.** Total reads for run generation 9, round 1 6, round 2 9?  
**Answer:** 24.

**Exercise 15.** Why does multiway merge reduce passes?  
**Answer:** Each round merges up to k runs into one, taking roughly log_k r rounds.

**Exercise 16.** Why not choose infinite fan-in?  
**Answer:** RAM buffers, heap, file descriptors, and I/O schedulers are finite.

**Exercise 17.** Why do `readInt` call counts not equal physical I/Os?  
**Answer:** One buffered read supplies many `readInt` calls, and OS cache may serve reads from RAM.

**Exercise 18.** Multiple independent statistics on one large file: simplest optimization?  
**Answer:** Fuse them into a single sequential scan.

**Exercise 19.** What happens when hash partitioning without per-bucket buffers?  
**Answer:** Many tiny writes, random interleaving, and high overhead.

**Exercise 20.** In block nested-loop join with r, s pages and m RAM pages, how many passes over inner S?  
**Answer:** Roughly ceil(r/(m−2)) passes when m>2, excluding output writes.

**Exercise 21.** Why do covering indexes reduce random I/O?  
**Answer:** Queries can be answered directly from the index without fetching base rows.

**Exercise 22.** Do SSDs make random I/O free?  
**Answer:** No; request overhead, IOPS limits, queues, and flash behavior still apply.

**Exercise 23.** Why must external sort preserve record count after merging?  
**Answer:** Sorting only permutes order; it must never drop or duplicate records.

**Exercise 24.** Should core external sort call `readAll` on full output to validate terabyte datasets?  
**Answer:** No; use only in small demos, and use sequential comparison or appropriate checksums/counts on huge datasets.

**Exercise 25.** If input records carry payloads requiring stable order, does plain `int` sorting suffice?  
**Answer:** No; carry original-order tie-breakers or implement stable runs/merges per contract.

**Exercise 26.** If a job crashes mid-merge, can partial output serve as the final result?  
**Answer:** No; atomic publishing or metadata/checkpoint/recovery is required.

## 35. Application Checklist and Conclusion

Before designing an external-memory algorithm:

1. **Define N, M, and B in matching units**; for variable-length records, use byte budgets.
2. **Check whether the dataset exceeds RAM**, and how much RAM remains for buffers/metadata.
3. **Distinguish block transfers, seeks, passes, bytes, and wall-clock time**.
4. **Favor sequential scans over random lookups** whenever semantics allow.
5. **Batch and sort requests by block/offset** when reorderable, restoring original IDs on output.
6. **Use buffered reads/writes**, avoiding tiny per-record syscalls.
7. **Fuse independent aggregations into one pass** when state fits in memory.
8. **Filter and project early** when storage layout supports it.
9. **For out-of-RAM sorting, split into sorted runs** then k-way merge.
10. **Size chunks from the memory budget**, never allocating all RAM while forgetting buffers.
11. **Choose fan-in from input/output buffers and open-file limits**.
12. **Track initial runs, merge rounds, and batches separately**.
13. **Use carry-over**, avoiding pointless reads/writes of singleton runs.
14. **Maintain invariants that runs are sorted** and the heap holds one head per run.
15. **Verify output against small oracles**, checking record count and multiset.
16. **Never load whole outputs into RAM in production**.
17. **For group-by, choose sort vs. hash partitioning** based on skew and memory.
18. **For joins, prefer block nested-loop, sort-merge, or hash join** over record-by-record inner scans.
19. **For graphs, lay out adjacency and updates in blocks** while preserving round-based state.
20. **For indexes, check selectivity**; never assume index scans always beat full scans.
21. **Distinguish HDD/SSD and OS page cache**, measuring the intended storage tier.
22. **With compression/prefetch, measure CPU and tail latency** alongside byte throughput.
23. **Design temp-file cleanup, disk space, publishing, and recovery**.
24. **Report logical record I/O separately from physical I/O** to avoid conflating metrics.
25. **Test empty, single-run, multi-run, duplicates, extreme `int`s, and small fan-in**.
26. **Base conclusions on real data measurements**, not RAM-model Big-O alone.

**Conclusion:** The two most effective levers when data exceeds RAM are **turning scattered accesses into block-aligned sequential streams** and **reducing full-dataset scan passes**. External merge sort exemplifies this: building sorted runs via sequential scans, then merging many runs per round to cut passes. When applying these ideas to group-by, joins, graphs, caches, or storage engines, always confirm reordering preserves correctness and measure block transfers, seeks/random I/O, CPU time, and temporary disk cost. Truly effective optimizations **reduce data movement while keeping the output contract intact**.
