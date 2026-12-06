# Parameters N, M, and B in the external memory model

## Parameters N, M, and B in the External Memory Model

When data is larger than main memory, data access cost can dominate an algorithm's runtime. The external-memory model describes this cost using three parameters:

- \(N\): the number of input data elements.
- \(M\): internal memory capacity, measured in the same element units.
- \(B\): the number of elements transferred in one I/O block.

The processor operates on data currently residing in internal memory. The remaining data resides in external memory, such as a disk or a slower storage tier. Each I/O operation transfers one block of B elements between the two levels. Therefore, algorithms are typically evaluated by the number of block transfers, rather than counting only CPU operations.

For a sequential scan of N elements, the number of block transfers is approximately \(N/B\). For external sorting, memory M determines how many data chunks can be created and held in RAM, while the ratio \(M/B\) determines how many runs can be merged in one pass. In the standard comparison model, typical I/O bounds are:

\[
\operatorname{Scan}(N)=\Theta(N/B)
\]

\[
\operatorname{Sort}(N)=
\Theta\left(
\frac NB\log_{M/B}\frac NB
\right)
\]

These expressions explain why an algorithm with few operations can still be slow if it accesses data discontinuously, and why reading or writing contiguous blocks is usually more efficient than random element-by-element access.

This lesson belongs to the **I/O and Locality** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. The external-memory model adds a necessary perspective: besides operation counts, one must measure data transferred between memory levels and how an algorithm utilizes each loaded block.

After this lesson, learners can:

- Define N, M, and B in the external-memory model.
- Distinguish data size, RAM capacity, and I/O block size.
- Explain why cost is measured by the number of block transfers.
- Derive the sequential scan cost \(\Theta(N/B)\).
- Explain the role of M/B in multiway merging.
- Establish the number of merge passes and the I/O bound of external sorting.
- Understand the \(\Theta((N/B)\log_{M/B}(N/B))\) bound in the comparison model.
- Distinguish sequential access, random access, and locality.
- Analyze B-tree searches and range queries.
- Recognize the assumptions, measurement units, and limitations of the model.
- Evaluate the individual impact of N, M, and B on performance.

## 1. Why Is the External-Memory Model Needed?

A computer has multiple storage levels with different speeds and capacities. Registers and caches close to the processor are usually very fast but small; RAM is larger; SSDs and disks have larger capacity but higher access cost.

If all data fits in RAM, CPU time and internal memory access are usually the focus. If data is larger than RAM, the algorithm must continually load and write data between levels. At that point, I/O wait time can exceed computation time.

Examples:

- Analyzing logs with billions of records.
- Sorting a file larger than RAM.
- Building indexes for databases.
- Merging multiple sorted data files.
- Scanning scientific datasets on storage drives.
- Processing large graphs that cannot be held entirely in main memory.

The external-memory model abstracts hardware into internal memory and external memory, and counts the number of data blocks that need to be transferred.

### 1.1. The Two-Level Model

We consider two regions:

1. **Internal memory:** holds at most M data elements; the CPU can operate directly on data here.
2. **External memory:** holds the entire large dataset; data is transferred into or out of internal memory block by block.

One I/O reads or writes one block consisting of B consecutive elements. An algorithm cannot operate directly on an element in external memory without first loading the block containing that element into internal memory.

Conceptual diagram:

    External memory
    [block 0][block 1][block 2][block 3] ...
          |       read/write B elements
          v
    +-----------------------------+
    |       Internal memory       |
    |   max capacity M elements   |
    +-----------------------------+
                  |
                  v
               Processor

This model does not describe every detail of SSDs, disks, caches, or operating systems. It focuses on the amount of data transferred between the two levels.

### 1.2. Units of N, M, and B Must Be Consistent

In this lesson, N, M, and B are measured in the same unit, usually machine words or fixed-size records.

- If an element is a 64-bit word, N is the number of words, M is the number of words of RAM allocated to the algorithm, and B is the number of words in one block.
- If a record has a fixed size, records can be used as the unit.
- If records have variable length, they must be converted into total words or bytes stored and transferred.

One should not measure N in bytes while measuring M in record count or B in page count and plug them directly into formulas without unit conversion.

### 1.3. Basic Assumptions

In the external-memory regime, we usually consider:

\[
B\le M\le N
\]

and memory has room for at least a few block buffers, such as \(M\ge 2B\). This condition allows the algorithm to hold one input block and one output block when transferring data.

Asymptotic bounds typically ignore rounding and assume N, M, and B are sufficiently large. When exact counts are needed, the number of blocks is \(\lceil N/B\rceil\), the number of data chunks is \(\lceil N/M\rceil\), and the number of merge passes must be rounded up.

## 2. The Three Parameters N, M, B

The three parameters describe three different aspects of the same problem.

| Parameter | Meaning | Question it answers |
|---|---|---|
| N | Total number of data elements | How large is the data? |
| M | Number of elements that can be held in internal memory | How much data can be processed in RAM at once? |
| B | Number of elements in one transfer block | How much data does one I/O transfer? |

### 2.1. N — Data Size

N is the number of elements to process. In the standard model, we usually assume each element occupies one word and has a fixed size.

N affects the total amount of data that must be read, written, or sorted. If N doubles while M and B remain unchanged, a scan requires approximately twice as many blocks.

### 2.2. M — Internal Memory Capacity

M is the number of data elements that can coexist in the RAM available to the algorithm. It determines:

- How many elements can be loaded at once.
- The size of each chunk sorted in RAM.
- How many input buffers can be kept when merging.
- How many nodes or blocks of a data structure can be retained.

Larger M reduces how often the algorithm must return to external memory, because it can process larger chunks and merge more runs in a single pass.

M does not necessarily equal total physical RAM. When analyzing a program, one must subtract memory reserved for the operating system, other processes, program code, auxiliary structures, and buffers not belonging to the algorithm.

### 2.3. B — I/O Block Size

B is the number of elements transferred in one block read or write. This is the smallest unit for which the model counts one I/O.

If one element is needed, the system usually must load the entire block containing it. If the algorithm continues using adjacent elements in the block, the block-loading cost is amortized over multiple operations.

Larger B allows one I/O to bring in more elements. However, for a fixed M, larger B also reduces the number of blocks that can be held simultaneously in RAM, since the number of block buffers is approximately M/B.

### 2.4. The Ratio M/B

The ratio:

\[
\boxed{M/B}
\]

indicates approximately how many blocks can be held in internal memory.

In external sorting, if each input stream needs one B-element buffer and an output buffer is also needed, the number of streams that can be merged simultaneously is of order:

\[
f=\Theta(M/B)
\]

f is called the merge fan-in. This is the most important role of M/B in the sorting I/O bound.

### 2.5. The Ratios N/B and N/M

Two other ratios also frequently appear:

\[
N/B
\]

is the number of blocks needed to store all data, ignoring rounding.

\[
N/M
\]

is the number of M-sized chunks needed to partition the data into parts that fit in RAM.

In summary:

- N/B measures data size in blocks.
- N/M measures the number of initial runs.
- M/B measures how many runs can be merged simultaneously.

## 3. Counting I/O Cost

One block transfer is counted as one I/O. Both reads and writes are counted.

For example, if an algorithm reads one block and writes one block, it performs two I/Os. If it reads N elements sequentially, the number of reads is \(\lceil N/B\rceil\). If it writes all N elements back out, \(\lceil N/B\rceil\) additional writes are required.

### 3.1. Do Not Count Each Element as One I/O

Suppose B=1024. One block read can bring 1024 elements into RAM. If the algorithm processes all 1024 elements before loading the next block, we count only one read I/O.

If we counted each element as one I/O, we would ignore the benefit of block transfers and no longer be using the external-memory model.

### 3.2. Number of Block Transfers When Scanning

With N elements stored contiguously, the number of blocks to read is:

\[
\left\lceil\frac NB\right\rceil
\]

Therefore:

\[
\boxed{\operatorname{Scan}(N)=\Theta(1+N/B)}
\]

When N≥B, this can be written concisely as:

\[
\operatorname{Scan}(N)=\Theta(N/B)
\]

If an algorithm reads data and writes output of the same size, the total number of I/Os is still \(\Theta(N/B)\), differing only by a constant factor.

### 3.3. CPU Time and I/O Time

An algorithm can have:

- CPU time: the number of operations performed in RAM.
- I/O cost: the number of blocks read and written.
- Internal memory: the number of elements that must be held simultaneously.
- External memory: the storage space for data and output.

In the classical I/O model, we optimize the number of block transfers. CPU cost in RAM is usually treated as secondary or analyzed separately.

If an algorithm performs O(N) CPU operations but needs O(N) random I/Os, it can be slower than an algorithm performing more operations that needs only O(N/B) sequential I/Os.

### 3.4. Read and Write I/O

One can separate:

\[
I/O_{\text{total}}=I/O_{\text{read}}+I/O_{\text{write}}
\]

In many asymptotic bounds, the two types are summed because both are block transfers. In real systems, reads and writes may have different speeds, latencies, and costs; when needed, they should be reported separately.

## 4. Sequential Scans and Locality

Sequential scanning reads blocks in consecutive order. Once a block is loaded, the algorithm uses many elements within the block before moving to the next block.

Example:

    for i = 0 .. N-1:
        process(A[i])

If A is stored contiguously and read buffering is managed well, data is loaded block by block. The number of reads is \(\lceil N/B\rceil\), while RAM processing operations are O(N).

### 4.1. Spatial Locality

Spatial locality means that when a location is accessed, the algorithm tends to access nearby locations soon afterward.

A block containing B adjacent elements exploits spatial locality: load once, then use many elements.

For example, traversing an array in index order usually has good spatial locality. Accessing elements in a random permutation may fail to utilize the other elements in the block.

### 4.2. Temporal Locality

Temporal locality is the likelihood of reusing loaded data within a short period of time.

If an algorithm reads a block, performs multiple passes of work on that data, and only then moves to another block, the block may stay in RAM or cache. If it returns to the data after it has been evicted, the system may have to reload it.

### 4.3. Random Access

Suppose an algorithm needs to read one element from each distinct block. If every access falls into a block not yet in RAM, N accesses can require O(N) I/Os.

Conversely, scanning N consecutive elements requires only O(N/B) I/Os.

This is a difference that can create a factor of B in block transfers. Therefore, data structures and access order are often just as important as operation counts.

### 4.4. Comparison Examples

| Access pattern | Pattern description | Typical I/O count |
|---|---|---:|
| Sequential scan of N elements | Uses most elements in each block | \(\Theta(N/B)\) |
| Fetching one element from each distinct block | Uses only one element per block each time | Potentially \(\Theta(N)\) |
| Re-reading a block still in RAM | Reuses loaded data | May incur no new I/O |
| Re-reading a block evicted from RAM | Must reload the block | One or more additional I/Os |

Bounds depend on the access pattern, block replacement policy, and capacity M.

## 5. Why Does M Determine How Data Is Partitioned?

If N≤M, all data can be kept in internal memory after loading. The algorithm can perform most work without repeated exchanges with external memory.

If N>M, the data must be partitioned into multiple chunks. M determines the maximum size of each chunk that can be processed in RAM.

### 5.1. Partitioning Data into Memory-Sized Chunks

Suppose the data has N elements. Partitioning into chunks, each with at most M elements:

\[
R=\left\lceil\frac NM\right\rceil
\]

R is the number of initial chunks.

If each chunk is processed completely in RAM, the algorithm only needs to load that chunk, perform computation, and write results out. This approach is the foundation of many external-memory algorithms.

### 5.2. Increasing M Reduces the Number of Chunks

With N and B fixed, increasing M decreases N/M. For external sorting, there are fewer initial runs and more streams can be merged simultaneously.

If M increases enough to hold all data, we can sort in RAM after one data read and write the output.

### 5.3. Not All of M Is Available for Primary Data

A practical algorithm needs RAM for:

- Read buffers.
- Write buffers.
- Index structures.
- Variables and stack.
- Temporary data.
- Algorithm code and state.

Therefore, if physical RAM capacity is M, the capacity usable for data streams may be lower than M. When setting the fan-in, space reserved for output and auxiliary structures must be subtracted.

## 6. External Sorting

External sorting is the problem of sorting N elements when N can be larger than M. A standard algorithm is multiway external merge sort.

Idea:

1. Partition data into chunks that fit in RAM.
2. Sort each chunk in internal memory.
3. Write each sorted chunk as a run in external memory.
4. Merge multiple runs simultaneously.
5. Repeat until only one sorted run remains.

### 6.1. Creating Initial Runs

Each run contains at most M elements. The number of runs is:

\[
R=\left\lceil\frac NM\right\rceil
\]

For each run:

- Read at most M elements, corresponding to about M/B blocks.
- Sort in RAM.
- Write the sorted run to external memory.

All data is read and written once, so the run-generation phase costs:

\[
O(N/B)
\]

read I/Os and O(N/B) write I/Os, still O(N/B) in total.

### 6.2. Merging Multiple Runs

Suppose we have R sorted runs. A merge pass can take one block from each run while holding one output block.

Using about one B-element block per run and one output block, the number of runs that can be merged simultaneously is:

\[
f=\Theta(M/B)
\]

We call f the fan-in. Each merge combines at most f runs into a larger run that remains sorted.

The algorithm uses a priority queue or equivalent structure in RAM to select the next smallest element among the input blocks. When a block is exhausted, the next block of the corresponding run is loaded.

### 6.3. Number of Merge Passes

Each merge pass reduces the number of runs by roughly a factor of f. Starting from R initial runs, the number of passes needed is:

\[
P=\left\lceil\log_f R\right\rceil
\]

Substituting \(R\approx N/M\) and \(f\approx M/B\):

\[
P=
O\left(
\log_{M/B}(N/M)
\right)
\]

If R≤1, no merge pass is needed.

### 6.4. Cost per Pass

In one merge pass, each element is read from an input run and written to an output run exactly once. Therefore, each pass requires:

- O(N/B) read I/Os.
- O(N/B) write I/Os.

The total cost of one pass is O(N/B).

Adding the run-generation phase and P merge passes:

\[
O\left(
\frac NB\left(1+\log_{M/B}(N/M)\right)
\right)
\]

Since:

\[
\log_{M/B}(N/B)
=
1+\log_{M/B}(N/M)
\]

we usually write the standard bound:

\[
\boxed{
\operatorname{Sort}(N)=
O\left(
\frac NB\log_{M/B}\frac NB
\right)
}
\]

In the standard external-memory comparison model, this is also the asymptotically optimal bound:

\[
\boxed{
\operatorname{Sort}(N)=
\Theta\left(
\frac NB\log_{M/B}\frac NB
\right)
}
\]

This bound is understood in the external-memory regime, under standard assumptions about block size and memory. Cases where N≤M or special sorting models must be interpreted separately.

### 6.5. External Sorting Diagram

    File of N elements
          |
          v
    Partition into R = ceil(N/M) chunks
          |
          v
    Sort each chunk in RAM
          |
          v
    Write R sorted runs
          |
          v
    Merge up to f = Theta(M/B) runs per pass
          |
          v
    Repeat for about log_f(R) passes
          |
          v
    One final sorted run

### 6.6. Why Does Fan-In M/B Matter?

If only two runs are merged per pass, the number of passes can be \(\Theta(\log R)\). If f runs are merged per pass, the number of passes drops to \(\Theta(\log_f R)\).

The larger M is compared to B, the more input blocks can be held simultaneously, so fan-in increases and the number of merge passes decreases.

However, too large a fan-in can make each stream's buffer too small or cause management overhead. The theoretical model assumes M can be partitioned into appropriate buffers; practical implementations must choose buffer sizes suitable for the system.

## 7. I/O Bounds of Scanning and Sorting

Two bounds commonly used as benchmarks:

\[
\boxed{\operatorname{Scan}(N)=\Theta(N/B)}
\]

\[
\boxed{\operatorname{Sort}(N)=
\Theta((N/B)\log_{M/B}(N/B))}
\]

### 7.1. Lower Bound for Scanning

If an algorithm must read every element and each I/O transfers only B elements, at least:

\[
\left\lceil N/B\right\rceil
\]

reads are needed. Therefore, \(\Omega(N/B)\) is a lower bound for problems that must inspect all data.

A sequential scan algorithm achieves this bound, so it is asymptotically optimal in I/O count.

### 7.2. Lower Bound for Comparison Sorting

In the external-memory comparison model, sorting must distinguish among many order permutations of N elements. Loading a block and processing within M elements of RAM only allows a finite amount of ordering information to be resolved before further data transfers are needed.

The standard lower bound result for comparison sorting has the form:

\[
\Omega\left(
\frac NB\log_{M/B}\frac NB
\right)
\]

Multiway merge sort achieves the same order, so it is asymptotically optimal in this model.

This bound applies to general comparison sorting. If keys are integers in a small domain or have special structure, non-comparison-based algorithms can have different bounds.

### 7.3. Why Is Sorting More Expensive Than Scanning?

Scanning only needs to read data in order, whereas sorting must reorganize the relative order among elements. When data does not fit in RAM, the algorithm must create runs and merge across multiple passes.

The factor:

\[
\log_{M/B}(N/B)
\]

describes the number of block-level data-processing passes required in the standard bound. As M/B grows, the logarithm base increases and the number of passes decreases.

## 8. Example Computing N/M, N/B, and M/B

Suppose a dataset has:

- \(N=1\,000\,000\,000\) elements.
- \(M=1\,000\,000\) elements that can be held in RAM.
- \(B=1\,000\) elements per block.

We have:

\[
N/B=1\,000\,000
\]

meaning about one million data blocks.

\[
N/M=1\,000
\]

meaning about one thousand initial runs are needed if each run holds one million elements.

\[
M/B=1\,000
\]

meaning RAM can hold about one thousand block buffers, before subtracting space reserved for output and auxiliary structures.

With fan-in around 1,000, a single merge pass can combine about 1,000 runs. This example shows that M/B determines merging capacity, while N/M determines the number of initial runs.

### 8.1. If M Increases Tenfold

Keeping N and B constant, if M increases to 10,000,000 elements:

- N/M drops from 1,000 to 100 runs.
- M/B rises from 1,000 to 10,000 block buffers under the ideal model.
- The number of merge passes does not increase and usually decreases.
- The number of blocks to read to scan all N remains approximately N/B.

Increasing RAM improves the ability to hold and merge data, but does not change the total number of elements that must be read in a single scan.

### 8.2. If B Increases Tenfold

Keeping N and M constant, if B increases from 1,000 to 10,000 elements:

- N/B decreases tenfold, so the number of scanned blocks decreases.
- M/B decreases tenfold, so the number of simultaneous block buffers decreases.
- The number of merge passes may increase because fan-in is smaller.
- The amount of data transferred per I/O increases.

The overall effect on sorting depends simultaneously on N/B and M/B. One should not conclude that larger B makes every algorithm faster without examining the I/O formula and device characteristics.

### 8.3. If N Increases

Keeping M and B constant:

- The number of blocks N/B grows linearly.
- The number of runs N/M grows linearly.
- The number of merge passes grows logarithmically with the number of runs.
- Scan cost grows linearly with N/B.
- Sorting cost grows by an additional factor of the number of merge passes.

This is why external sorting grows faster than a single sequential scan.

## 9. Searching and Block-Based Data Structures

The N, M, B model also explains how to design data structures to reduce I/O.

### 9.1. Sequential Search

If data is unsorted and every element may need to be checked, sequential search may have to read:

\[
\Theta(N/B)
\]

blocks in the worst case.

### 9.2. B-trees

A B-tree organizes keys into nodes roughly one block in size. Each node contains multiple keys and pointers to child nodes.

If a node holds \(\Theta(B)\) keys and pointers, the branching factor is on the order of B. The tree height is on the order of:

\[
\Theta(\log_B N)
\]

A single-key search visits one node at each level, so it requires:

\[
O(\log_B N)
\]

I/Os in the worst case, if the nodes are not cached.

### 9.3. Range Queries

Suppose we need to retrieve K consecutive elements in key order after finding the starting position.

The cost consists of:

1. Descending the tree to find the starting position: \(O(\log_B N)\) I/Os.
2. Reading the blocks containing the K result elements: \(O(K/B)\) I/Os.

Therefore:

\[
\boxed{
O(\log_B N+K/B)
}
\]

If the result is very large, the K/B term dominates. This is the benefit of storing data in sorted order and reading sequentially after the initial positioning step.

### 9.4. Caching Upper Nodes

If nodes near the root of the B-tree are kept in RAM, each query does not need to re-read them from external memory. The basic model usually counts the full height for a simple bound; real systems can reduce I/O through caching.

M determines how many frequently used nodes can be retained. B determines the number of keys per node and the branching factor.

## 10. Sorting, Scanning, and Searching: Choosing Operations by Data Pattern

Different operations have different I/O costs.

| Task | Typical I/O bound | Role of parameters |
|---|---|---|
| Full scan of N elements | \(\Theta(N/B)\) | N determines data volume; B determines block count |
| External sorting | \(\Theta((N/B)\log_{M/B}(N/B))\) | M/B determines fan-in and number of passes |
| B-tree search | \(O(\log_B N)\) | B determines branching factor |
| Range query of K elements | \(O(\log_B N+K/B)\) | B packs many result elements into each block |
| Random reads across many blocks | Potentially \(\Theta(N)\) I/Os | Locality and M affect how many blocks must be reloaded |

The bounds are typical models. Data structures, caches, record sizes, and access orders can change constants or bounds for a specific task.

## 11. The External-Memory Model and CPU Caches

The N, M, B model originally described an external storage tier, but the block concept also appears in CPU caches.

- N is the algorithm's data volume.
- M can be the capacity of the cache or fast memory under consideration.
- B is the cache line or transfer block size.

If data fits in cache, subsequent accesses may not need to go to RAM. If an algorithm accesses data sequentially, cache lines are well utilized. If it accesses randomly, each cache line may supply only one needed element.

### 11.1. Multiple Memory Levels

Real computers can have multiple levels:

    Registers
       |
    L1 cache
       |
    L2 cache
       |
    L3 cache
       |
    RAM
       |
    SSD / disk

Each level has different capacity, block size, and access cost. The ideas of the external-memory model can be applied to each pair of levels, provided M and B are chosen appropriately for the level being analyzed.

### 11.2. Cache-Aware

Cache-aware algorithms know the values of M and B, and choose block sizes, stream counts, or data structures based on these parameters.

For example, external sorting chooses fan-in according to M/B to allocate buffers for runs.

### 11.3. Cache-Oblivious

Cache-oblivious algorithms do not directly use the values of M and B in the algorithm code. They are designed to have good locality across many block sizes and cache capacities.

A cache-oblivious algorithm is still analyzed using M and B; the difference is that the algorithm does not need to know those values in advance to run.

## 12. Limitations and Assumptions of the Model

The N, M, B model is very useful, but it simplifies many hardware characteristics.

### 12.1. Uniform-Cost I/O

The basic model treats every block read or write as having the same cost. Real devices may have:

- Different startup latencies.
- Different sequential and random transfer speeds.
- I/O queues and parallel access.
- Different write, flush, and synchronization costs.

Therefore, two algorithms with the same I/O count can still have different real runtimes.

### 12.2. Ignoring CPU in Internal Memory

The classical I/O model focuses on the number of block transfers. An algorithm may achieve an optimal I/O bound yet perform many CPU operations or use complex RAM data structures.

CPU time should also be reported if in-RAM computation is significant.

### 12.3. Fixed-Size Element Assumption

If a record has variable length, B is no longer simply a fixed number of records per block. One must convert data into bytes or machine words, then compute block counts based on actual size.

### 12.4. Usable Memory May Be Smaller Than M

M is the amount of memory the algorithm can actually use. If the operating system, other caches, or other processes occupy RAM, remaining capacity drops. This can lower fan-in and increase the number of merge passes.

### 12.5. The Tall-Cache Assumption

Some algorithms and bounds in the external-memory model use the tall-cache assumption:

\[
M=\Omega(B^2)
\]

This means internal memory is large enough relative to the square of the block size. This assumption ensures that certain structures and algorithms achieve cleaner optimal bounds.

Not every I/O result requires tall-cache. When using a specific theorem or algorithm, one must verify the exact conditions of that result rather than automatically applying this assumption to every problem.

### 12.6. Data May Already Reside in RAM

If the input has already been loaded into RAM before measurement begins, the algorithm's I/O count may exclude the initial read. When comparing two algorithms, one must agree on the measurement scope: whether data loading, output writing, and flushing are included.

## 13. Process for Analyzing an Algorithm with N, M, B

When evaluating an algorithm on large data, one can perform the following steps:

1. **Identify N.** Count the number of elements or total words/bytes to process.
2. **Identify M.** Measure internal memory capacity actually dedicated to the algorithm.
3. **Identify B.** Use the transfer block size appropriate for the memory level under study.
4. **Check units.** Ensure N, M, and B use the same unit.
5. **Count data blocks.** Compute approximately N/B.
6. **Describe access order.** Determine whether access is sequential, blocked, or random.
7. **Determine data retention capacity.** Estimate how many blocks can reside in RAM simultaneously.
8. **Compute processing passes.** For sorting, compute the number of runs N/M and fan-in M/B.
9. **Count reads and writes.** Separate the two types if they have different costs.
10. **Analyze CPU separately.** Do not merge CPU operation counts into I/O counts.
11. **State assumptions.** Such as N≥M≥2B or tall-cache when needed.
12. **Validate empirically.** Measure block counts, bytes read/written, cache misses, and real runtime.

## 14. Example Analysis of a Scan and Sort

Suppose an application analyzes N log records. Each record is represented by a fixed number of machine words. RAM can hold M records, and an I/O block holds B records.

### 14.1. Scanning to Count Records Satisfying a Condition

The algorithm reads block by block, checks B records in RAM, and moves to the next block.

- Blocks read: \(\lceil N/B\rceil\).
- Number of checks: N.
- Auxiliary memory: one or a few blocks.
- I/O cost: \(\Theta(N/B)\).
- CPU cost: O(N), if each record is checked in constant time.

### 14.2. Sorting Records by Timestamp

If N>M, we create about \(\lceil N/M\rceil\) runs. Each run is sorted in RAM and written out. Then up to about \(\Theta(M/B)\) runs are merged in one pass.

Number of merge passes:

\[
O\left(\log_{M/B}(N/M)\right)
\]

Total I/O count:

\[
O\left(
\frac NB
\left(1+\log_{M/B}(N/M)\right)
\right)
\]

This is higher than scanning because multiple read and write passes are needed to establish global order.

### 14.3. Finding All Records in a Time Range

If the data is already sorted and has a B-tree index:

- Find the start of the range in O(log_B N) I/Os.
- Read consecutive records in the K-element range in O(K/B) I/Os.

Total:

\[
O(\log_B N+K/B)
\]

If K is large, the cost is close to a single scan of the result data.

## 15. Common Mistakes

1. **Confusing N with M.** N is the data size; M is internal memory capacity.
2. **Confusing M with B.** M is the number of elements that can be kept in RAM; B is the number of elements per I/O block.
3. **Inconsistent units.** Measuring N in bytes while M and B are in records makes formulas wrong.
4. **Counting every element as one I/O.** The model counts one transfer for an entire block of B elements.
5. **Ignoring data writes.** Algorithms producing output files must count write I/Os too.
6. **Claiming scanning and sorting have the same cost.** Scanning takes \(\Theta(N/B)\); external sorting needs additional merge passes.
7. **Ignoring fan-in.** How many runs can be merged simultaneously depends on M/B.
8. **Using the wrong logarithm base.** The number of merge passes depends on \(\log_{M/B}(N/M)\), not automatically \(\log_2 N\).
9. **Forgetting the output buffer.** Part of M must be reserved for writing output and auxiliary structures.
10. **Claiming larger B always improves every algorithm.** Larger B reduces scanned blocks but also reduces M/B if M is unchanged.
11. **Assuming data fitting in RAM means zero I/O.** If the file starts in external memory, initial input loading must still be counted when the measurement scope includes it.
12. **Ignoring access order.** Sequential access utilizes each block better than random access.
13. **Confusing I/O with CPU time.** Block transfer count and operation count are two separate quantities.
14. **Applying comparison-sorting bounds to all key domains.** Integer algorithms or special key domains may use different models.
15. **Applying tall-cache to every result.** One must check the specific assumptions of the theorem being used.
16. **Failing to state measurement scope.** One must specify whether input loading, output writing, and cache warm-up are included.

## 16. Self-Check Exercises

### Exercise 1: Parameter Meanings

In the external-memory model, what do N, M, and B respectively represent?

**Answer:**

N is the number of data elements; M is internal memory capacity measured in elements; B is the number of elements transferred in one I/O block.

### Exercise 2: Block Count When Scanning

A file has N=1,000,000 elements, with each block containing B=1,000 elements. How many block reads are needed to scan the entire file?

**Answer:**

\[
N/B=1,000,000/1,000=1,000
\]

About 1,000 block reads are needed.

### Exercise 3: Sequential Scan Bound

Why does sequentially scanning N elements cost \(\Theta(N/B)\) I/Os?

**Answer:**

Each block transfer brings B elements. About N/B blocks are needed to read all data; the algorithm reads each block once and thus achieves this bound.

### Exercise 4: Role of M/B

If M=1,000,000 elements and B=1,000 elements per block, roughly how many blocks can be held in RAM?

**Answer:**

\[
M/B=1,000
\]

Roughly 1,000 blocks, before subtracting space reserved for output and auxiliary structures.

### Exercise 5: Number of Initial Runs

A file has N elements, and each run holds M elements. How many initial runs are there?

**Answer:**

\[
R=\lceil N/M\rceil
\]

### Exercise 6: Fan-In

Why does multiway merge sort have fan-in \(\Theta(M/B)\)?

**Answer:**

Each input run needs a buffer of about B elements; an output buffer is also needed. With M elements of RAM, it is possible to maintain a number of input buffers on the order of M/B.

### Exercise 7: Number of Merge Passes

There are R runs and each pass merges at most f runs. Roughly how many passes are needed?

**Answer:**

\[
\lceil\log_f R\rceil
\]

because each pass reduces the number of runs by approximately a factor of f.

### Exercise 8: External Sorting Bound

Write the standard I/O bound for comparison sorting N elements.

**Answer:**

\[
\Theta\left(\frac NB\log_{M/B}\frac NB\right)
\]

in the standard regime and under the standard assumptions of the external sorting model.

### Exercise 9: Effect of Increasing M

Keeping N and B fixed, how does increasing M affect external sorting?

**Answer:**

N/M decreases so there are fewer initial runs; M/B increases so more runs can be merged per pass. The number of merge passes usually decreases. The number of blocks needed to scan all N remains roughly N/B.

### Exercise 10: Effect of Increasing B

Keeping N and M fixed, what are the two effects of increasing B?

**Answer:**

N/B decreases so one scan needs fewer blocks; M/B also decreases so merge fan-in can be smaller. Both effects must be considered when evaluating sorting.

### Exercise 11: Spatial Locality

Traversing a contiguous array exploits which type of locality?

**Answer:**

Spatial locality: nearby elements are used consecutively after a block containing them is loaded.

### Exercise 12: Temporal Locality

An algorithm reads a data block and reuses that block many times before moving to another block. Which type of locality does it exploit?

**Answer:**

Temporal locality, because recently accessed data is reused within a short time.

### Exercise 13: B-Tree Search

If each B-tree node contains \(\Theta(B)\) keys and pointers, what is the order of the height?

**Answer:**

\[
\Theta(\log_B N)
\]

A single-key search needs O(log_B N) I/Os if the nodes are not cached.

### Exercise 14: Range Query

After locating the starting position with a B-tree, we need to output K consecutive elements. What is the I/O bound?

**Answer:**

\[
O(\log_B N+K/B)
\]

The first term is positioning; the second term is reading the blocks containing the results.

### Exercise 15: Inconsistent Units

N is measured in bytes, M in number of records, and B in number of pages. Can they be plugged directly into N/B or M/B?

**Answer:**

No. All three parameters must be converted to the same unit before using the formulas.

### Exercise 16: Data Fitting in RAM

If N≤M but the data initially resides on disk, can all I/O be ignored?

**Answer:**

No. If the measurement scope starts from reading the file, the data still needs to be loaded into RAM and results may need to be written out. After loading, the computation part may require no further I/O.

## 17. Conclusion on Parameters N, M, and B in the External Memory Model

The external-memory model uses N to represent data volume, M to represent internal memory capacity, and B to represent the number of elements transferred in one I/O block. N/B is the number of blocks for the entire dataset, N/M is the number of memory-sized chunks, and M/B is the number of blocks that can be held simultaneously, thereby determining the merge fan-in.

Sequential scanning exploits spatial locality and requires \(\Theta(N/B)\) I/Os. External sorting divides data into RAM-sized runs and performs multiway merges, achieving the standard bound:

\[
\operatorname{Sort}(N)=
\Theta\left(
\frac NB\log_{M/B}\frac NB
\right)
\]

B-trees use block-sized nodes to search in \(O(\log_B N)\) I/Os; a range query returning K elements has bound \(O(\log_B N+K/B)\).

When analyzing or implementing algorithms on large data, one must unify the units of the three parameters, count both reads and writes, consider access order, and account for the actual RAM capacity available for buffers. The N, M, B model helps explain why block-based data organization and locality can determine performance even when CPU operation counts remain unchanged.
