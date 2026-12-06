# Distinguishing RAM operation counts from device access counts

When analyzing an algorithm, we usually count operations such as comparisons, additions, multiplications, or array accesses. This counting is useful when data resides in internal memory and the cost of a basic operation is modeled as constant. However, for data larger than RAM, the time to read or write data from a storage device can dominate the entire program. In that case, RAM operation counts are not enough to describe performance.

An algorithm may perform few calculations yet access data at scattered locations, forcing the system to wait for many block reads. Another algorithm may perform more calculations per element yet read data sequentially in large blocks, drastically reducing the number of data transfers. Two algorithms with the same growth rate in RAM operations can still differ substantially in I/O.

In the I/O or external-memory model, data resides in external memory and is transferred between external memory and internal memory in blocks. We commonly denote N as the number of data elements, M as internal memory capacity measured in elements, and B as the number of elements in one transfer block. Reading or writing one block counts as one I/O operation. When N is larger than M, the number of I/O operations can be a more important metric than CPU operation counts.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also examining lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement. This lesson belongs to the **I/O and Locality** chapter and focuses on distinguishing RAM operation counts from device access counts.

After this lesson, you can:

- Explain why RAM operation counts do not fully reflect cost when data resides outside internal memory.
- Describe the I/O model with N, M, and B.
- Compute the number of block transfers of a data scan.
- Compare sequential access with random access.
- Analyze searching, sorting, and matrix processing in terms of operation counts and I/O counts.
- Explain the roles of locality, buffering, blocking, and external-memory data structures.
- Read and apply basic I/O bounds under appropriate applicability conditions.
- Distinguish I/O counts, transferred byte volume, latency, and real runtime.
- Design benchmarks that measure CPU, memory, and I/O.
- Choose algorithms suited to the memory hierarchy and data size.

## 1. Two Different Cost Questions

Algorithm analysis needs to begin by asking: what kind of work are we measuring?

### 1.1. RAM Operation Counts

In the RAM model, we usually assume data is directly accessible in internal memory and basic operations such as reading an array cell, writing a cell, comparing, or arithmetic on machine words have O(1) cost.

For example, traversing an n-element array:

    total = 0
    for i = 0 to n - 1:
        total = total + A[i]

The algorithm performs O(n) element reads, O(n) additions, and O(n) index updates. Hence RAM time is O(n).

This model is useful when:
- The array fits in RAM.
- Memory access has relatively uniform cost at the level of abstraction.
- We want to compare computation or manipulation counts on data already in memory.

### 1.2. I/O Operation Counts

When data resides on disk, SSD, a remote file system, or another storage tier, data is usually transferred in blocks. The system does not read individual elements separately from the device; it transfers a block containing many elements into internal memory.

A sequential scan of N elements requires approximately:

\[
\left\lceil\frac{N}{B}\right\rceil
\]

block reads, if each block holds B elements and data is laid out contiguously.

Therefore, the algorithm may require:
- O(N) RAM operations.
- O(N/B) I/O operations.

The two numbers describe two different resources.

### 1.3. An Intuitive Example

Suppose a file contains one billion records and RAM can hold only a small fraction. If reading each record via a separate random request, the program can generate huge numbers of accesses. If reading sequentially in large blocks, one I/O brings in many records to process consecutively.

In both cases, the program still inspects the same number of records and performs the same O(N) comparisons. The difference lies in how data moves through the memory hierarchy.

### 1.4. Do Not Collapse All Costs into One Number

A complete analysis may require multiple metrics:

| Metric | Meaning |
|---|---|
| RAM operations | Number of computations and data operations in internal memory |
| I/O operations | Number of block transfers between two memory hierarchy levels |
| Bytes transferred | Total bytes read or written |
| Latency | Wait time for one request or one transfer |
| Throughput | Amount of data processed per unit time |
| CPU time | Time the processor actually spends running |
| Wall-clock time | Actual elapsed time from start to finish |
| Peak memory | Maximum memory used |

An algorithm with fewer I/Os does not necessarily always have the lowest wall-clock time if each I/O is very slow, transfers many bytes, or has many dependent sequential steps.

## 2. The I/O Model: N, M, and B

The basic I/O model divides memory into two levels:

- **Internal memory:** capacity of M elements, fast access, and directly manipulable.
- **External memory:** holds larger data, accessed via block transfers.
- **Block:** data transfer unit, holding B consecutive elements.

One I/O operation reading or writing a block of B elements counts as one unit of cost.

### 2.1. The Parameters

| Symbol | Meaning | Unit |
|---|---|---|
| N | Number of data elements to process | Elements |
| M | Number of elements that can fit in RAM | Elements |
| B | Number of elements in one I/O block | Elements |
| N/B | Approximate number of data blocks | Blocks |
| M/B | Number of blocks that can be held in RAM | Blocks |

Usually it is assumed M is greater than or equal to B, because internal memory must hold at least one block. External-memory sorting bounds usually also require M/B to be large enough to perform efficient multi-way merging.

### 2.2. What Is an I/O Operation?

Reading one block from external memory into RAM is one I/O operation. Writing one block from RAM to external memory is also one I/O operation.

If an algorithm reads a block, modifies its contents in RAM, and writes that block back, we usually count one read and one write. If the block is already in RAM from an earlier access, the ideal model may not count that re-read; in real systems, this depends on caches and write policies.

### 2.3. Why Count by Blocks?

Storage devices and memory systems usually transfer data in units larger than one element. Reading a block can bring in many neighboring elements at much lower incremental cost than issuing an independent request for each element.

The block model reflects the benefits of sequential access and locality.

### 2.4. Data Scan Example

Suppose N = 1,000,000 elements and each block holds B = 1,000 elements. One sequential read pass requires:

\[
\frac{N}{B}=1,000
\]

block reads, if N is divisible by B.

The algorithm may perform one million checks in RAM yet require only about one thousand block reads.

If all data must be read and all results written, the minimum I/O cost via sequential scanning is approximately:

\[
\frac{N}{B}+\frac{N}{B}
=2\frac{N}{B}
\]

block transfers, ignoring partial start/end blocks and metadata.

## 3. I/O Bound of a Single Scan

If an algorithm must read N elements residing in external memory, a sequential scan requires:

\[
\boxed{\Theta\left(\frac{N}{B}\right)\text{ I/O}}
\]

assuming data is stored contiguously and each transfer brings in B elements.

### 3.1. Lower Bound for Reading Data

If every element can affect the answer and the algorithm must read them, it must move all N elements into RAM. Each I/O brings in at most B elements, so at least:

\[
\Omega\left(\frac{N}{B}\right)
\]

block reads are required.

This is the lower bound in the block-transfer model for problems requiring observation of all data. If the problem permits early stopping or has an index allowing most data to be skipped, the read-everything assumption no longer holds.

### 3.2. Counting Both Reads and Writes

For operations transforming an entire file, both input reads and output writes must be counted. One read pass plus one write pass usually requires about \(2N/B\) I/Os.

One should not write merely "one scan" without stating whether it is a read pass, a write pass, or both.

### 3.3. Single Scan and Multiple Scans

If an algorithm must scan data p times, sequential cost can be:

\[
O\left(p\frac{N}{B}\right)
\]

If p is a constant, I/Os remain O(N/B). If p grows with N, cost can be substantially larger.

For example, an algorithm iterating over the entire file N times can require O(N²/B) I/Os, even though each pass performs only O(N) RAM operations.

### 3.4. Streaming

In streaming algorithms, data is read sequentially and the algorithm maintains a small state in RAM. A streaming pass may require only O(N/B) I/Os and O(1) or O(s) state memory, depending on the problem.

However, a single pass does not mean the problem can always be solved exactly with small memory. One must examine the minimum amount of information that must be retained between data segments.

## 4. Sequential Access and Random Access

Two algorithms touching the same number of elements can still have different I/O counts and real-world runtimes.

### 4.1. Sequential Access

Sequential access reads elements in nearby order in memory:

    for i = 0 to N - 1:
        process(A[i])

When the array is stored contiguously, the system can prefetch a block and use multiple elements within that block. One scan requires O(N/B) block transfers.

### 4.2. Random Access

If each query selects an unpredictable position:

    for each index i in query_indices:
        process(A[i])

queries may land in different blocks. If each query triggers a block load and there is no reuse of blocks in cache, q queries can require O(q) I/Os.

If q queries are distributed across N elements and multiple queries fall into the same block, actual I/Os may be lower than q. Thus, query distribution and block reuse potential must be examined.

### 4.3. Spatial Locality

Spatial locality is the tendency for nearby addresses to be accessed within the same time interval. When an element is read, neighboring elements are usually loaded in the same block or cache line.

Contiguous arrays usually exploit spatial locality well. Data structures with many pointers and scattered objects can cause discontinuous access.

### 4.4. Temporal Locality

Temporal locality is the likelihood that recently accessed data will be accessed again soon. If the block remains in cache or RAM, the next access may not need to read from slower storage.

An algorithm can improve performance by:
- Reusing data before block replacement.
- Processing each data region completely.
- Reducing return visits to the file.
- Using data structures suited to the access pattern.

### 4.5. Comparison Examples

| Access pattern | Elements processed | Adverse-case I/O | Characteristics |
|---|---:|---:|---|
| Sequential scan | N | \(\Theta(N/B)\) | Each block carries many used elements |
| Random access without reuse | q | Potentially \(\Theta(q)\) | Each query may require a separate block |
| Random access with cache hits | q | Potentially lower than q | Depends on distribution and cache |
| Repeated scan p times | pN | \(\Theta(pN/B)\) | Data is re-read across multiple passes |

RAM operation counts may be identical, yet access ordering determines how much data must move.

## 5. Searching: RAM and I/O

Binary search on a sorted array performs O(log N) comparisons in RAM. However, if the array resides on disk, each access to a distant position can trigger a block read.

### 5.1. Binary Search on a File

Binary search repeatedly chooses between left and right. Each step accesses a position near the midpoint of the search range. If positions lie in different blocks and are not cached, I/O count can be O(log N).

Although the number of comparisons is O(log N), the algorithm may perform nearly one block read per level.

### 5.2. B-Tree

A B-tree organizes many keys inside a node sized close to one block or a few blocks. Each node read brings in many keys and many child pointers.

If a node can hold roughly B keys or pointers in the simple model, tree height can be:

\[
O(\log_B N)
\]

A search query needs I/Os proportional to height:

\[
O(\log_B N)
\]

This is typically fewer than the O(log N) block reads of binary search on an unsuitable layout.

### 5.3. Why Do B-Trees Reduce I/O?

One node contains many keys, so a single block read provides information to prune many search branches. Instead of shrinking the search space by a factor of 2 per read, a B-tree reduces it by a factor related to a node's branching count.

B-trees are designed to match block-transfer storage tiers, especially when data does not fit in RAM.

### 5.4. Searching in RAM Versus External Memory

If the entire array already resides in RAM, O(log N) binary search can be a good choice. If data resides outside RAM and there are many queries, a B-tree index or similar structure can reduce access counts.

Index structures incur build, update, and storage costs. When data changes frequently, those costs must be accounted for.

## 6. Sorting: Comparison Counts and I/O Counts

Sorting is a clear example of two cost models leading to two different evaluations.

In RAM, comparison sorting may require O(N log N) comparisons. If data does not fit in RAM, the algorithm must also read and write blocks.

### 6.1. Merge Sort in RAM

Merge sort splits the array into two halves, sorts recursively, and merges. In RAM, runtime is O(N log N), and auxiliary memory is typically O(N).

### 6.2. External Merge Sort

When N is larger than M, sorting in external memory proceeds in phases:

1. Read a chunk of at most M elements into RAM.
2. Sort that chunk in RAM.
3. Write the sorted chunk to a file as a run.
4. Repeat until all data is partitioned into runs.
5. Merge multiple runs simultaneously using buffers in RAM.
6. Repeat merge passes until only one sorted run remains.

### 6.3. Number of Initial Runs

If RAM holds M elements, the number of initial runs is approximately:

\[
R=\left\lceil\frac{N}{M}\right\rceil
\]

Each run can be generated by one read pass and one write pass over its corresponding data portion. The I/O cost of the run-generation phase is on the order of:

\[
O\left(\frac{N}{B}\right)
\]

for reads and the same order for writes.

### 6.4. Merging Multiple Runs

If RAM can hold roughly M/B block buffers, we can merge roughly M/B runs simultaneously, dedicating one input buffer per run and one output buffer.

The number of merge passes is on the order of:

\[
O\left(\log_{M/B}\frac{N}{B}\right)
\]

Each pass reads and writes all data, requiring O(N/B) I/Os.

Therefore, external merge sort has the bound:

\[
\boxed{
O\left(
\frac{N}{B}
\left(1+\log_{M/B}\frac{N}{B}\right)
\right)
}
\]

In the regime where N is larger than M and parameters are suitable, this is commonly written concisely as:

\[
O\left(
\frac{N}{B}\log_{M/B}\frac{N}{B}
\right)
\]

### 6.5. Sorting I/O Lower Bound

In the standard external-memory comparison sorting model, under suitable parameter conditions, the lower bound on block transfers has the form:

\[
\boxed{
\Omega\left(
\frac{N}{B}\log_{M/B}\frac{N}{B}
\right)
}
\]

This bound applies to comparison sorting in the I/O model, when data exceeds RAM and blocks are transferred between the two memory levels under the model's assumptions.

It is not a lower bound on RAM comparisons. It bounds the number of block transfers needed in the external-memory model.

### 6.6. Two Cost Columns for the Same Algorithm

| Metric | External merge sort |
|---|---|
| RAM comparisons | Same O(N log N) order for comparison sorting |
| RAM work | Includes comparisons, data movement, and merging elements |
| I/O | \(O((N/B)\log_{M/B}(N/B))\) |
| RAM usage | O(M) elements per configuration |
| Temporary storage | May need O(N) intermediate data on external memory |

An algorithm can be I/O-optimal while still performing O(N log N) comparisons.

## 7. Blocking and Blocked Processing

Blocking is the technique of dividing data into regions that fit in fast memory, processing a region before moving to the next region.

### 7.1. Idea

Instead of reading one element, processing one element, and jumping to a distant location, we:
- Load a block or tile.
- Perform many operations on data currently in RAM/cache.
- Write results or move to the next block.

The goal is to increase useful computations per data transfer.

### 7.2. Matrix Multiplication Example

Multiplying two N x N square matrices using the three-loop algorithm performs O(N³) multiply/add operations. If traversed in an order poorly aligned with row/column layout, the program can continually load distant data regions.

Blocking divides the matrices into tiles. One tile of A, one tile of B, and one accumulator tile C are retained in fast memory long enough to be reused many times.

Under the ideal external-memory model and the condition that memory is large enough to hold the tiles, blocked classical matrix multiplication can achieve I/O count on the order of:

\[
O\left(\frac{N^3}{B\sqrt M}+\frac{N^2}{B}\right)
\]

for dense matrices, assuming suitable model and tile size conditions. The \(N^2/B\) component reflects at least reading/writing matrices in block form; the first component reflects data transfers needed for the computation.

One should not use this formula if the problem is sparse, data is compressed, matrix dimensions differ, or the storage layout does not satisfy the assumptions.

### 7.3. Choosing Tile Size

Tiles too small increase region transitions and loop overhead. Tiles too large fail to fit in cache or RAM and cause data evictions.

Suitable size depends on:
- Cache or RAM capacity dedicated to tiles.
- Element size.
- Number of matrices that must be held simultaneously.
- Row/column layout.
- Hardware cache policies and vectorization.

### 7.4. Does Blocking Change Operation Counts?

Usually blocking does not change the asymptotic arithmetic operation count of the algorithm. It changes access order and how often data must be reloaded.

This is a classic example: the same O(N³) RAM operations, yet I/Os and real-world runtime can differ substantially.

## 8. Buffering and Merge Fan-In

A buffer is a RAM region used to temporarily hold data being read or prepared for writing.

### 8.1. Input Buffer

When reading a data stream sequentially, a buffer holds one block in RAM. The program pulls each record from the buffer before requesting the next block.

### 8.2. Output Buffer

When writing, the program accumulates data in a buffer and writes it as a block. Writing individual elements separately can generate many small requests and high overhead.

### 8.3. Merging Multiple Streams

When merging k runs, we need a buffer for each input run and one output buffer. If each buffer holds B elements, buffer memory is approximately:

\[
(k+1)B
\]

elements.

Since total buffer capacity cannot exceed M, the number of runs merged simultaneously is on the order of M/B.

### 8.4. Larger Buffers Are Not Always Better

Larger buffers can reduce small I/O calls, yet occupy RAM and can reduce how many streams can be merged simultaneously. One must balance:
- Device block size.
- Number of streams.
- RAM capacity.
- Allocation and copying cost.
- I/O parallelism level.

## 9. Cache, RAM, SSD, and Disk: Multiple Levels of I/O

Modern computers have multiple memory levels: registers, L1/L2/L3 caches, RAM, SSD, hard disk, and remote storage. Each level has different capacity, latency, and bandwidth.

### 9.1. Same Principle, Multiple Block Sizes

CPU caches transfer data in cache lines. Storage devices and file systems have their own block or page units. A program may have good locality at the cache level while still generating heavy external-memory I/O.

When analyzing, one must specify which level is being modeled and have B represent the block size at that level.

### 9.2. Cache Misses and Block Transfers

In the cache model, a cache miss can trigger loading an entire cache line from a lower level. In the external-memory model, one I/O transfers a block between RAM and external memory.

The two concepts are related, not necessarily identical:
- Cache line size is determined by CPU architecture.
- Page size is determined by the operating system/memory manager.
- Device block size may differ.
- A logical program read can be served from cache without incurring a device access.

### 9.3. Remote Storage Tiers

If data resides over a network or remote storage service, a request can incur network latency, throughput limits, retries, and protocol overhead. Then the model must be extended to include:
- Request count.
- Bytes transferred.
- Round-trip latency.
- Bandwidth.
- Connection count and concurrency level.
- Retry or failure cost.

One cannot use a single simple block-I/O number to describe every distributed system.

## 10. External-Memory Data Structures

Data structures directly affect I/O counts because they govern how data is laid out and accessed.

### 10.1. Sorted Arrays

Contiguous arrays support efficient sequential scans. A segment of N consecutive elements requires O(N/B) block reads.

Binary search on an array may require many accesses at distant locations; for many queries, a suitable index may be better.

### 10.2. B-Trees

A B-tree stores many keys per node, typically designing node size to match a page or block. Searches, insertions, and deletions follow a root-to-leaf path, with I/O count proportional to tree height.

Height is O(log_B N) in a model with fanout proportional to B.

### 10.3. External Hashing

Hash tables can support good average lookups, but must handle buckets and overflows on disk. If a bucket does not fit in RAM or hash distribution is skewed, I/Os can increase.

External hashing structures usually organize buckets into pages/blocks and optimize access counts for lookup operations.

### 10.4. Log-Structured and Sequential Writes

Some systems optimize writes by appending data sequentially to a log and merging runs over time. This reduces random writes but can create compaction or merge costs.

When evaluating, one must include:
- Writing new data.
- Reads/writes during merging.
- Cleanup/reclamation cost.
- Query latency.
- Temporary storage space.

## 11. Analyzing Algorithms by Both RAM and I/O

A useful presentation creates two cost columns for each phase.

### 11.1. File Scan and Filter Example

Problem: read N records, keep records matching a condition, and write the output.

Algorithm:
1. Sequentially read block by block.
2. Check each record in RAM.
3. Put matching records into an output buffer.
4. Write the buffer when full.

Analysis:
- Number of checks: O(N).
- RAM work: O(N) if checking each record takes O(1).
- Read I/O: O(N/B).
- Write I/O: O(K/B) if K records are kept and written sequentially.
- Memory: O(B) or O(M) depending on buffer count.

If only a small fraction of data is kept, write I/O can be lower than read I/O.

### 11.2. Joining Two Sorted Files Example

If two files are sorted by the same key, merge join can be used:
- Read each file sequentially.
- Compare current keys.
- Advance the pointer in the file with the smaller key.
- Write matching pairs.

If the two files have N and K records, read I/O is on the order of O((N+K)/B), plus output write I/O.

A nested-loop join may repeatedly scan one file for every record of the other file, leading to massive I/O without an index or sufficiently large buffers.

### 11.3. Example of an Algorithm with Good RAM Work Yet Poor I/O

An algorithm may use an in-RAM hash map and process each record. If the hash map exceeds RAM, accesses can cause page faults or random I/O. Then the O(N) bound on hash operations in RAM fails to reflect cost when the structure spills to disk.

Data structures must be analyzed in their actual storage tier, rather than assuming every hash map slot stays in RAM.

## 12. Lower Bounds and Limits of the I/O Model

I/O lower bounds state the minimum number of block transfers a problem requires in a defined model.

### 12.1. Scan Lower Bound

If all N elements must be read and each I/O brings in B elements, at least:

\[
\Omega(N/B)
\]

block reads are needed.

### 12.2. Sorting Lower Bound

In the standard external-memory comparison sorting model, the lower bound has the form:

\[
\Omega\left(
\frac{N}{B}\log_{M/B}\frac{N}{B}
\right)
\]

under suitable parameter conditions.

This bound reflects the number of block transfers needed to distinguish and sort data in the external-memory comparison model.

### 12.3. Search Lower Bound

With sorted data and a B-tree-like structure having fanout proportional to B, height is on the order of log_B N. A search query on this structure requires I/Os proportional to height in the worst case, unless part of the path is already in cache.

### 12.4. Lower Bounds Depend on Assumptions

One must state:
- How many input elements can be read per transfer.
- How many elements RAM can hold.
- Whether only comparisons or other operations are allowed.
- Whether indexes or preprocessing exist.
- Whether output must be written to external memory.
- Whether measuring worst-case, expected, or amortized cost.

One must not take the I/O bound of comparison sorting and apply it to radix algorithms or models with key-bit operations if the proof does not cover those operations.

## 13. Trade-Off Between CPU and I/O

An algorithm may intentionally spend more CPU to reduce I/O.

### 13.1. Computing on Loaded Data

Once a block is in RAM, performing extra operations on elements in that block is usually cheaper than re-reading the block from the device.

For example, instead of reading a block multiple times for multiple checks, we can perform all required checks in a single load.

### 13.2. Data Compression

Compression can reduce bytes read/written, but requires CPU to decompress and may increase temporary memory.

Total time depends on:
- Compression ratio.
- Device read speed.
- Decompression speed.
- Parallelism level.
- Ability to randomly access compressed data.

Compression does not always reduce I/O operation counts if blocks are defined by element count rather than byte count; the transfer unit must be defined accurately.

### 13.3. Preprocessing and Indexing

Building an index costs CPU and I/O, yet reduces reads during queries. With q queries, total cost is:

\[
T_{\text{total}}=
T_{\text{build}}+
qT_{\text{query}}
\]

Similarly, total I/O must sum build, update, and query costs. An index pays off when access savings are large enough to offset creation and maintenance costs.

### 13.4. When Is Adding CPU a Good Choice?

If the storage device is the bottleneck and CPU is idle, adding computations in RAM can improve overall performance. If CPU is already saturated or data lacks locality, the same strategy may not pay off.

CPU utilization, I/O wait, throughput, and latency must all be measured.

## 14. Parallelizing I/O

I/O can be performed asynchronously or in parallel to overlap wait time with computation.

### 14.1. Double Buffering

While the CPU processes buffer A, the system can read the next block into buffer B. Afterward the two buffers swap roles.

This overlaps reading and computation, though it requires enough RAM for both buffers and proper synchronization coordination.

### 14.2. Multiple Concurrent I/O Requests

For SSDs or network storage, multiple pending requests can increase throughput by utilizing queue depth. However:
- Request count is not the same as byte count.
- Too many requests can increase latency.
- Random and sequential accesses have different characteristics.
- Devices have queue and bandwidth limits.

### 14.3. Total I/O and Wall-Clock Time

If two reads are independent, wall-clock time can be reduced by executing concurrently, yet total bytes and I/O operation counts remain unchanged.

One must distinguish:
- Total work/I/O of the system.
- Completion time when running in parallel.
- Number of concurrent requests.
- Bandwidth and device limits.

### 14.4. Parallelism Can Degrade Locality

Multiple workers accessing scattered data regions simultaneously can cause cache contention, increase read counts, or reduce sequential access efficiency. Dividing work into contiguous regions and assigning stable workers can improve locality.

## 15. Empirically Measuring I/O Cost

Benchmarks should be designed to separate CPU work and I/O work.

### 15.1. Metrics to Record

- N: number of records or elements.
- B: block or page size used in analysis.
- Logical read and write counts.
- Actual bytes read and written.
- Cache misses or page faults if tools support them.
- CPU time.
- Wall-clock time.
- I/O wait.
- Throughput.
- Peak memory.
- Number of data scan passes.
- Number of random accesses.

### 15.2. Cold Cache and Warm Cache

The first run may read data from the device; subsequent runs may fetch most data from the operating system's page cache.

One must specify whether the benchmark measures:
- Cold-cache behavior.
- Warm-cache behavior.
- Mixed system behavior in real operation.

One must not compare two algorithms if one runs with cached data while the other must read from the device without stating so clearly.

### 15.3. Data and Layout

Use multiple patterns:
- Contiguous data.
- Fragmented data.
- Sequential access.
- Random access.
- Data fitting in RAM.
- Data larger than RAM.
- Files with fixed-size and variable-size records.

Record data generation methods and seeds for reproducibility.

### 15.4. Measuring by Phase

For external merge sort, measure separately:
- Initial run generation.
- Each merge pass.
- Temporary file reads and writes.
- In-RAM sorting.
- I/O wait time.
- Total time and memory.

This helps identify which phase is the bottleneck.

### 15.5. Do Not Confuse Request Counts with Physical I/O Counts

The operating system, runtime, drivers, and devices can merge, split, cache, or reorder requests. The number of `read()` calls in an application does not necessarily equal the number of physical block transfers.

When reporting, distinguish:
- Logical read/write calls.
- Block/page requests.
- Bytes transferred.
- Physical device operations if reliable measurement tools exist.

## 16. Process for Analyzing an Algorithm with Out-of-RAM Data

When data may exceed internal memory, follow this sequence:

1. **Identify data size N.** Count elements, records, or bytes.
2. **Identify RAM capacity M.** The memory actually dedicated to the algorithm.
3. **Identify block size B.** Page, block, or cache line depending on the level studied.
4. **Count RAM work.** Comparisons, calculations, array accesses, and per-record processing.
5. **Count I/Os.** How many blocks does each read/write pass transfer?
6. **Identify access pattern.** Sequential, random, blocked, or tree-based?
7. **Examine locality.** Is nearby data used together? Is recently read data reused?
8. **Compute buffers.** How many streams exist and how much memory does each stream need?
9. **Account for temporary data.** Does the algorithm write runs, indexes, or intermediate results to disk?
10. **Separate reads and writes.** Do not lump all operations into an ambiguous single pass.
11. **Consider parallelism.** Are requests independent and can they overlap?
12. **Compare against lower bounds.** Does the problem have an I/O lower bound in the same model?
13. **Benchmark by layer.** Measure cold/warm cache, bytes, requests, CPU, and wall time.
14. **Report assumptions.** State the model, cost units, and system limitations clearly.

## 17. Comprehensive Example: Choosing Algorithms for a Large File

Suppose there is a file of N records, needing to:
- Filter records by a condition.
- Sort records by key.
- Answer many key-lookup queries.

Three phases can be examined.

### 17.1. Filtering

Sequentially scan the entire file:
- RAM work: O(N).
- Read I/O: O(N/B).
- Output write I/O: O(K/B), where K is the number of kept records.

This is usually the right approach if every record must be checked.

### 17.2. Sorting

If filtered data fits in RAM, an in-RAM sorting algorithm can be used. If it does not fit, external merge sort creates runs and performs multi-pass merges.

One must compute:
- RAM work in each run and merge.
- Number of full-data read/write passes.
- Temporary file space.
- I/O count in terms of M and B.

### 17.3. Querying

If there are only a few queries, scanning the file or searching on the sorted file may suffice. If there are many queries, building a B-tree or index can reduce access counts.

Total cost must include:
- Index creation.
- Storing and updating the index.
- I/Os per query.
- Query cache hit rate.
- Cost when data changes.

### 17.4. Overall Comparison

| Phase | RAM work | Primary I/O |
|---|---|---|
| Sequential filter | O(N) | O(N/B) reads, O(K/B) writes |
| In-RAM sort | O(K log K) | Data read/write if loading and outputting are required |
| External merge sort | O(K log K) in comparisons | \(O((K/B)\log_{M/B}(K/B))\) |
| B-tree search | O(log_B K) nodes examined | O(log_B K) block reads in worst case |
| Scan to find per query | O(K) per query | O(K/B) per query |

The table is only a growth-rate model. Real systems are also affected by caches, record sizes, compression, fragmentation, and hardware.

## 18. Common Mistakes

### 18.1. Equating O(N) Operations with O(N) I/Os

A sequential scan of N contiguous elements usually requires O(N/B) block transfers, not one I/O per element. Conversely, random access can require nearly one I/O per query.

### 18.2. Ignoring Data Writes

An algorithm creating results or temporary runs must write data. Counting only reads underestimates cost.

### 18.3. Assuming All Data Fits in RAM

If data structures exceed RAM, accesses can cause page faults or I/O. Simple RAM bounds do not fully describe cost.

### 18.4. Confusing Cache Hits with Device I/O

An array access may be served from CPU cache or page cache. Application logical operation counts do not equal physical device accesses.

### 18.5. Using RAM Sorting Bounds for the I/O Model

O(N log N) comparisons do not directly tell the number of block transfers. The I/O bound must be analyzed separately.

### 18.6. Ignoring Buffer Size

An algorithm merging k streams needs buffers for every stream. If buffers consume all of M, no room remains for data and other control structures.

### 18.7. Comparing Benchmarks Across Different Cache States

A warm-cache program and a cold-cache program cannot have their runtimes compared directly without explaining conditions.

### 18.8. Reporting Only Request Counts

Request counts can differ from byte counts and physical operations. Logical requests, bytes, and device metrics (if available) should all be reported.

## 19. Self-Check Exercises

### Exercise 1: A Single Scan

A file has N = 2,400,000 records, each block holding B = 4,000 records. How many block reads does one sequential read pass require?

**Reference answer:**

\[
N/B=600
\]

600 block reads are needed if data divides evenly by B.

### Exercise 2: Reading and Writing

If an algorithm reads all N elements and writes all N elements to a new file, what is the order of sequential I/Os?

**Reference answer:**

\[
\Theta(N/B)
\]

for reads and the same order for writes, totaling roughly \(2N/B\) block transfers.

### Exercise 3: Random Access

There are q random queries, each falling in a different block with no cache reuse. What can the I/O count be?

**Reference answer:** \(\Theta(q)\), because each query needs to load a separate block.

### Exercise 4: B-Tree

Why can a B-tree reduce I/Os compared to binary search on a large file?

**Reference answer:** One node contains many keys and pointers, so each block read can shrink the search space by a factor larger than 2. Tree height is on the order of \(O(\log_B N)\).

### Exercise 5: External Merge Sort

In external merge sort, if RAM holds M elements and a block holds B elements, roughly how many runs can be merged simultaneously when allocating one buffer per run?

**Reference answer:** On the order of \(M/B\) runs, after reserving an output buffer and appropriate auxiliary memory.

### Exercise 6: Sorting I/O Lower Bound

What form does the I/O lower bound of external-memory comparison sorting take?

**Reference answer:**

\[
\Omega\left(\frac{N}{B}\log_{M/B}\frac{N}{B}\right)
\]

under the standard parameter conditions of the model.

### Exercise 7: Blocking

Matrix blocking typically reduces which type of cost?

**Reference answer:** It improves locality and reduces data transfers between memory levels by reusing loaded tiles. Asymptotic arithmetic operation counts may remain unchanged.

### Exercise 8: RAM Work and I/O

Two algorithms both perform O(N) checks. One scans sequentially, while the other randomly accesses each element. Must they have the same I/O count?

**Reference answer:** No. Sequential scanning usually requires O(N/B) I/Os; random access without reuse can require O(N) I/Os.

### Exercise 9: Buffers

If merging k streams with a B-element buffer per stream and an output buffer of the same size, how much buffer memory is needed?

**Reference answer:**

\[
(k+1)B
\]

elements.

### Exercise 10: Benchmarks

Why must both cold cache and warm cache be measured?

**Reference answer:** Cold cache may need to read data from slow storage; warm cache can serve from RAM/page cache. The two states have different runtimes and physical I/O counts.

### Exercise 11: Preprocessing

An index costs substantial I/O to build yet reduces I/O per query. What total quantity must be computed?

**Reference answer:**

\[
I/O_{\text{total}}=
I/O_{\text{build}}+
q\cdot I/O_{\text{query}}
\]

along with index update cost if data changes.

### Exercise 12: Scan Lower Bound

If every element can affect the answer, why are \(\Omega(N/B)\) block reads required?

**Reference answer:** The algorithm must observe N elements and each read brings in at most B elements, so at least N/B reads are required.

## 20. Takeaways

RAM operation counts and device access counts measure two different types of cost. The RAM model typically counts operations on data already in internal memory; the I/O model counts block transfers between external memory and RAM. With N elements and blocks of B elements, one sequential scan requires \(\Theta(N/B)\) I/Os if all data must be read.

Spatial and temporal locality help utilize loaded data. Sequential access, buffering, and blocking can reduce data transfers; random access can cause many block loads. B-trees reduce search I/Os by storing many keys in one node. External merge sort uses runs and multi-way merging, achieving an I/O bound of order \((N/B)\log_{M/B}(N/B)\) in the appropriate model and conditions.

When analyzing external-memory algorithms, report RAM work, read I/Os, write I/Os, bytes transferred, memory, scan passes, and real-world runtime separately. Never use comparison counts as a proxy for device access counts. An algorithm may perform extra calculations in RAM yet run faster overall across the system by reducing I/O.

Finally, every I/O bound is tied to its model, block size, RAM capacity, operation type, and input assumptions. Benchmarks must explicitly state cache state, device configuration, data, and read/write phases. Analyzing both RAM and I/O accurately helps select suitable algorithms when data exceeds internal memory.
