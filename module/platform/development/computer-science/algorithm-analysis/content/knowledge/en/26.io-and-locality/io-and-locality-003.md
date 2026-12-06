# Sequential scans versus random access measured in block transfers

When data is larger than main memory, an algorithm's runtime often depends heavily on how data is read from external memory. Two algorithms with the same CPU operation count can have very different real-world runtimes if one algorithm reads consecutive elements while the other continually jumps to distant locations. The I/O model measures this cost by the number of block transfers between external memory and internal memory.

If a block holds \(B\) elements, sequentially scanning \(N\) consecutive elements requires about \(N/B\) block transfers. Randomly accessing one element at each location may require nearly one transfer per request. When the number of requests is large, the difference can be roughly a factor of \(B\), not counting positioning latency and cache effects. Therefore, data locality is an important part of algorithm analysis.

This lesson belongs to the **I/O and Locality** chapter of the course analyzing correctness, time, and space of algorithms. The course combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; while also examining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, learners can:

- Describe the external-memory model with internal memory \(M\) and transfer block \(B\).
- Compute the number of block transfers when sequentially scanning a data region.
- Estimate the cost of random accesses and the number of distinct blocks touched.
- Explain the roles of cache, locality, and data layout.
- Compare sequential scanning with random searching or querying.
- Analyze the benefit of batching and sorting access requests.
- Evaluate algorithms by CPU time, I/O count, and real-world latency.

## 1. Why Is an I/O Model Needed?

In the simple RAM model, reading an array element is usually treated as an \(O(1)\) operation. This assumption is suitable when data resides in main memory and access time is considered uniform.

When data resides on an SSD, hard disk, remote file system, or other storage device, a small read request can force the system to transfer an entire block of data. The cost of fetching that block can be much larger than an addition or comparison in the CPU.

For example, an algorithm processing one million records can:

- Sequentially read the entire file across contiguous regions.
- Read one million records using one million scattered addresses.

Both approaches process one million records, but the number of external memory accesses can differ dramatically.

The I/O model separates data transfer cost from CPU operation counts to make this difference clear.

## 2. The External-Memory Model

We use two parameters:

- \(M\): internal memory capacity, measured by the number of elements that can be held simultaneously.
- \(B\): transfer block size, measured by the number of consecutive elements in a block.

Suppose data is stored contiguously in external memory. When the algorithm needs an element, the system transfers the entire block containing that element into internal memory. One transfer of a block between external memory and internal memory is counted as one I/O.

This model is commonly called the external-memory model or I/O model.

### 2.1. Basic Assumptions

In the simple model:

- Internal memory can hold at most \(M\) elements.
- Each read or write transfers a block of at most \(B\) elements.
- Data in internal memory can be processed by the CPU at standard RAM cost.
- The primary cost counted is the number of blocks read or written between the two memory levels.

The basic model usually assumes \(M\geq B\). When analyzing a specific algorithm, one must state clearly whether data is read, written, or both.

### 2.2. Number of Blocks in a File

A file with \(N\) consecutive elements occupies:

\[
D=\left\lceil\frac NB\right\rceil
\]

blocks, assuming each block holds at most \(B\) elements.

If \(N\) is divisible by \(B\), there are exactly \(N/B\) blocks. Otherwise, the last block holds only the remaining elements.

For example, with \(N=10\,000\) elements and \(B=100\) elements per block:

\[
D=\left\lceil\frac{10\,000}{100}\right\rceil=100
\]

The file requires 100 blocks to read completely.

## 3. Sequential Scan

Sequential scanning reads elements in ascending address order. Once a block is loaded into memory, the algorithm processes the elements in that block before moving to the next block.

Pseudocode:

~~~text
SEQUENTIAL-SCAN(file, N):
    open file
    while there are unread records:
        block = read next block
        for record in block:
            process(record)
    close file
~~~

Each block is read once. With \(N\) consecutive elements:

\[
\boxed{
\operatorname{Scan}(N)=
\left\lceil\frac NB\right\rceil
=\Theta\left(1+\frac NB\right)
}
\]

If \(N\) is much larger than \(B\), this is commonly written concisely as:

\[
\operatorname{Scan}(N)=\Theta(N/B)
\]

CPU cost to process each element can still be \(\Theta(N)\). The I/O model only states that the number of block transfers is \(\Theta(N/B)\).

### 3.1. Example

An algorithm sums \(N=1\,000\,000\) integers, with each block holding \(B=4\,096\) numbers:

\[
\left\lceil\frac{1\,000\,000}{4\,096}\right\rceil
=245
\]

The algorithm needs 245 block reads. The CPU still adds one million numbers, but there are only 245 block transfers under the model.

### 3.2. Scanning a Subrange

If we need to read \(L\) consecutive elements starting at an arbitrary position in the file, that range may span more than \(\lceil L/B\rceil\) blocks because the starting point does not align with a block boundary.

A simple upper bound is:

\[
\left\lceil\frac LB\right\rceil+1
\]

blocks. The extra \(+1\) term accounts for the partial block at the start of the range. If the range begins on a block boundary, the cost is \(\lceil L/B\rceil\).

## 4. Random Access

Random access occurs when the address of the next element is not near the address just accessed. For example:

- Reading a record by an index obtained from a lookup table.
- Following pointers from node to node in a linked list.
- Reading selected edges or vertices from a graph stored on disk.
- Querying keys scattered across a large file.

If each request touches a block not yet in internal memory and there is no reuse, \(q\) random requests can require:

\[
\boxed{\operatorname{RandomIO}(q)=q}
\]

block reads.

In the worst case, \(q\) requests can touch \(q\) different blocks. If \(q=N\), the cost can be \(N\) I/Os, whereas sequentially scanning the same \(N\) elements requires only about \(N/B\) I/Os.

### 4.1. Comparing the Same Amount of Data

Suppose we need to read \(N\) elements:

- Sequential scan: about \(N/B\) block transfers.
- Random read of each element, with each element in a different block: \(N\) block transfers.

Ratio of transfer counts:

\[
\frac{N}{N/B}=B
\]

If \(B=256\), the number of block transfers in the random case can be roughly 256 times larger.

This is a comparison of block transfer counts. On real devices, the time ratio also depends on latency, queues, controllers, caches, and the ability to perform parallel I/O.

## 5. Multiple Random Requests Can Touch the Same Block

Not every random request always requires a new block read. If multiple elements lie in the same block, the first read can bring the entire block into cache or a buffer. Subsequent requests can be served from internal memory.

Suppose a file has \(D\) blocks and each request independently and uniformly chooses one of the \(D\) blocks. With \(q\) requests, the expected number of distinct blocks touched is:

\[
\boxed{
\mathbb E[U]
=D\left(1-\left(1-\frac1D\right)^q\right)
}
\]

where \(U\) is the number of distinct blocks that appeared among the requests.

### 5.1. Derivation of the Formula

For each block \(j\), define an indicator variable:

\[
X_j=
\begin{cases}
1,&\text{if block }j\text{ is requested at least once}\\
0,&\text{otherwise}
\end{cases}
\]

The number of distinct blocks is:

\[
U=\sum_{j=1}^{D}X_j
\]

The probability that a specific block is not chosen in one request is \(1-1/D\). After \(q\) independent requests:

\[
\Pr(X_j=0)=\left(1-\frac1D\right)^q
\]

Therefore:

\[
\mathbb E[X_j]
=1-\left(1-\frac1D\right)^q
\]

By linearity of expectation:

\[
\mathbb E[U]
=\sum_{j=1}^{D}\mathbb E[X_j]
=D\left(1-\left(1-\frac1D\right)^q\right)
\]

We do not need to assume the indicator variables \(X_j\) are independent to add expectations.

### 5.2. Two Regimes of Behavior

If \(q\ll D\), an approximate expansion gives:

\[
\mathbb E[U]\approx q
\]

Most requests touch new blocks.

If \(q\) is much larger than \(D\), the number of distinct blocks approaches \(D\). Once every block has been read and remains in memory, repeated requests require no further block transfers.

This formula describes the number of distinct blocks in the entire set of requests. Actual I/Os can be larger if the cache lacks space and a block is evicted before being requested again.

## 6. Role of Buffers and Caches

Caches retain blocks already read to serve subsequent accesses. When a request targets a block already in cache, it is a cache hit and does not need to read the block from the slower storage level. If the block is absent, it is a cache miss and the system must load the block.

### 6.1. Working Set

The working set is the set of blocks that an execution phase uses frequently. If the working set has at most \(C\) blocks and the cache can hold \(C\) blocks, after the initial loading phase, many accesses can become cache hits.

If the working set is larger than the cache, blocks can continually replace one another. The algorithm may re-read a block multiple times even if the total number of distinct blocks is not excessively larger.

### 6.2. Cache with Uniform Access

Suppose \(D\) blocks are accessed independently and uniformly, and the cache holds \(C\) blocks, with \(C<D\). After the cache is full and under the LRU replacement model, the probability that the next request hits one of the \(C\) held blocks is:

\[
\Pr(\text{hit})=\frac CD
\]

Hence the miss probability is:

\[
\Pr(\text{miss})=1-\frac CD
\]

With \(q\) requests after the cache warm-up phase, the expected number of misses is:

\[
q\left(1-\frac CD\right)
\]

under the independent uniform access model. If the access distribution is heavily skewed toward a few hot blocks, the hit rate can be higher. If accesses follow a time-dependent pattern, a separate model is needed.

### 6.3. Cache Does Not Make Every Random Access Cheap

If every request chooses a new block and the working set is much larger than the cache, the miss rate can be close to 1. Caches help greatly when there is reuse or locality; they cannot manufacture locality for a non-repeating scattered sequence of addresses.

## 7. Spatial and Temporal Locality

Two forms of locality are commonly used to explain cache effectiveness:

- **Spatial locality:** after accessing an address, the program is likely to access nearby addresses.
- **Temporal locality:** the program is likely to re-access a recently used address or block in the near future.

Sequential scanning has high spatial locality: when reading one element, subsequent elements usually lie in the same block or the next block.

Loops repeatedly processing a small dataset have high temporal locality: blocks remain in cache and are reused.

An algorithm chasing pointers across scattered nodes in memory may have low spatial locality. If the nodes are revisited, temporal locality can still help the cache.

## 8. Data Layout Affects I/O Count

The same logical structure can be stored in multiple ways.

### 8.1. Contiguous Array

Array elements lie next to each other. Scanning an array makes good use of each loaded block because multiple elements in the block can be processed before needing to read the next block.

### 8.2. Linked List

Each node contains a pointer to the next node. If nodes are allocated scattered across memory, traversing the list can require one block load per node or every few nodes.

If \(N\) nodes lie on \(N\) different blocks, traversing the list can require \(\Theta(N)\) I/Os. If nodes are allocated close together, multiple nodes can share the same block and the number of I/Os drops.

### 8.3. Array of Structures and Structure of Arrays

Suppose a record consists of fields id, timestamp, payload. If an algorithm only scans timestamps, an array-of-structures layout may read unnecessary payloads. A structure-of-arrays layout places timestamps contiguously, allowing each block to hold many values the algorithm needs.

Choosing a layout requires balancing different queries. A layout good for scanning one field may be poorly suited when entire records are frequently needed.

## 9. Example: File Scan Versus Random Lookup

Suppose a file has:

- \(N=10^8\) records.
- \(B=10^3\) records per block.
- \(D=10^5\) blocks.

If scanning the entire file:

\[
\operatorname{Scan}(N)=10^5\text{ I/O}
\]

If we need to read 100,000 random records, each in a different block and cache does not help:

\[
\operatorname{RandomIO}(q)=10^5\text{ I/O}
\]

Both approaches have the same number of block transfers in this example, yet sequential scanning reads all 100 million records while random access retrieves only 100,000 records. Actual runtime can still differ because sequential scanning has a continuous access pattern and fewer seeks.

If there are only \(q=1\,000\) random requests across \(D=100\,000\) blocks, the expected number of distinct blocks is roughly 1,000. Scanning the entire file would read significantly more blocks. In this case, random access may be more suitable.

There is no rule that sequential scanning is always better. One must compare the number of blocks actually read, reuse potential, seek cost, and the number of elements to process.

## 10. When Should You Scan Everything Instead of Using Random Access?

Suppose we need to retrieve \(q\) records from a file with \(D=\lceil N/B\rceil\) blocks.

A simple model:

- Random access without reuse: about \(q\) block reads.
- Full sequential scan: \(D\) block reads.

If \(q\gg D\), scanning the whole file can be cheaper in I/O count. If \(q\ll D\), random access can avoid reading most of the data.

In practice, the comparison should be adjusted for distinct blocks, cache hits, seek latency, and whether requests can be batched.

## 11. Batching and Sorting Access Requests

Suppose an application needs to read records given a list of random indices:

\[
q_1,q_2,\ldots,q_s
\]

If executed immediately in request order, the system may jump back and forth across many regions of the file.

One strategy:

1. Compute the block number containing each request.
2. Sort the requests by block number.
3. Read each block once.
4. Return the requested records.
5. If the original output order must be preserved, store the original request position index and sort back or write results into their proper positions.

If the request list fits in memory, it can be sorted in RAM. If larger than memory, external sorting cost must be included, usually of the form:

\[
\operatorname{Sort}(s)
=\Theta\left(
\frac sB\log_{M/B}\frac sB
\right)
\]

in the standard I/O model, when parameters lie within the applicable regime and lower-order terms are ignored.

After batching, the number of primary data reads can be close to the number of distinct requested blocks, rather than the number of requests. However, the benefit must outweigh the cost of sorting the request list and restoring output order if needed.

## 12. Binary Search on Disk and B-Trees

A sorted file can be searched with binary search. In RAM, the number of comparisons is \(O(\log N)\). However, if each midpoint access falls in a different block, the number of I/Os can be:

\[
O(\log_2 N)
\]

Each step may require reading a new block.

A B-tree utilizes a block to store many keys and pointers. Each node can have order approximately \(B\) in the simple model, so tree height is:

\[
O(\log_B N)
\]

Each level needs to read one node, usually corresponding to one I/O if the node is not in cache. Therefore, searching has the bound:

\[
\boxed{O(\log_B N)\text{ I/O}}
\]

This is an example of designing a data structure around block size rather than optimizing only comparison counts in RAM.

## 13. Sequential Scanning in Large Algorithms

Many external-memory algorithms try to turn random accesses into large scans:

- External merge sort creates sorted runs and merges them sequentially.
- Joining two sorted tables can scan both inputs simultaneously.
- Level-by-level graph processing can pack adjacency lists or frontiers into contiguous regions.
- Log analysis typically scans a file once and updates aggregate state in RAM.

Sequential scanning is usually efficient because almost every element in each block is used before replacement. If an algorithm must read the same file in multiple passes, I/O count grows with the number of passes:

\[
O\left(p\frac NB\right)
\]

for \(p\) scan passes, ignoring the first-block term and overhead.

## 14. I/O Cost and CPU Cost

A general model can separate:

\[
T_{\mathrm{total}}
=T_{\mathrm{CPU}}+T_{\mathrm{I/O}}
\]

This is a conceptual way of writing it; when I/O and CPU overlap, real time does not necessarily equal the arithmetic sum of the two components.

An algorithm can:

- Spend heavy CPU but little I/O.
- Spend little CPU but heavy random I/O.
- Use more RAM to reduce re-reads.
- Use multiple I/O streams to hide device latency.

In the pure I/O model, we count only block transfers. When measuring on a real system, one should record CPU time, I/O wait time, bytes read/written, IOPS, latency, and cache hit rate if available.

## 15. HDD, SSD, and Remote Storage Systems

The block-transfer model does not describe all hardware differences, but provides guidance:

- **HDD:** random access can take considerable time because the read head must seek; sequential scans usually have a major advantage.
- **SSD:** has no mechanical seek time, but random access still incurs page, controller, queue, and IOPS costs.
- **Network storage:** each request can incur network latency and protocol overhead; batching many requests can reduce overhead.
- **Object storage:** reading a small region may incur larger request and minimum transfer units; range scans are usually more efficient than many small requests.

Therefore, one should not use a fixed factor to convert I/O counts into milliseconds across all devices. Measurements must be taken on the target deployment environment.

## 16. Buffers and Block Size

Block size \(B\) affects the number of transfers:

\[
\operatorname{Scan}(N)=\left\lceil\frac NB\right\rceil
\]

As \(B\) increases, the number of block transfers for one scan decreases. However, overly large blocks can:

- Read much unused data.
- Occupy large buffer memory.
- Increase latency before the first element is ready.
- Reduce the number of independent requests that can be processed concurrently.

An external-memory algorithm usually chooses a buffer size matching \(M\), \(B\), and the access pattern. If there are multiple read streams, each stream needs a buffer; total buffer capacity must stay within the internal memory budget.

## 17. Locality in Data Structures

A data structure can be evaluated by the number of blocks that must be read for common operations:

| Structure or layout | Access pattern | Locality |
|---|---|---|
| Contiguous array | Scan in ascending index order | High spatial |
| Row-major matrix | Row-by-row scan | High spatial |
| Row-major matrix scanned column-by-column | Large strides between rows | Can be low |
| Scattered linked list | Pointer chasing | Usually low |
| B-tree | Traversing nodes holding many keys | Reduces I/O levels |
| External hash table | Accessing buckets by key | Random, depends on distribution and cache |

For example, with a row-major matrix of \(R\) rows and \(C\) columns, row-by-row scanning reads consecutive elements. Column-by-column scanning can touch a new block at every step if the distance between consecutive elements exceeds the block size. Same \(RC\) elements, yet I/O counts can differ.

## 18. Analyzing an Algorithm with Mixed Access

Real algorithms often combine scans and random access. For example, processing \(N\) records sequentially, while for each record looking up an entry in a reference table.

A coarse bound:

\[
T_{\mathrm{IO}}
=O\left(\frac NB+N\right)
=O(N)
\]

because there can be one random access per record. This bound does not reflect cache behavior or multiple records looking up the same block.

If lookup keys are grouped by block, lookup I/Os can drop toward the number of distinct requested blocks. When the reference table's working set fits in RAM, after initial loading, lookups may generate almost no additional I/O.

Therefore, analysis should separate:

- Primary data scan I/O.
- Reference table access I/O.
- Result write I/O.
- Number of blocks reused in cache.

## 19. Process for Analyzing Block Transfer Counts

When analyzing an external-memory algorithm, follow these steps:

1. Determine how many elements \(N\) the input data has.
2. Determine the block size \(B\) and memory capacity \(M\).
3. Determine whether data regions are stored contiguously or scattered.
4. List all scans, random accesses, repeated reads, and writes.
5. For each scan, compute the block count around \(\lceil N/B\rceil\).
6. For random accesses, determine request count \(q\), distinct blocks, and cache hit potential.
7. Account for the cost of sorting or batching queries if applicable.
8. Separate I/O counts from CPU operation counts.
9. Check whether the working set fits in internal memory.
10. Validate the model against benchmarks on real hardware.

One should not count only processed elements. One must count blocks transferred between memory levels and determine whether a block is reused.

## 20. Common Mistakes

- **Equating an element read with one I/O.** Systems usually transfer the entire block containing that element.
- **Assuming every random access needs a new I/O.** Caches and multiple requests hitting the same block can reduce reads.
- **Assuming distinct block count equals I/O count in all cases.** A small cache can evict a block and force a reload.
- **Ignoring CPU cost when concluding total time.** The I/O model only counts block transfers.
- **Using \(\Theta(N/B)\) for a scattered access sequence.** This bound applies to a scanned contiguous region, not any arbitrary way of reading \(N\) elements.
- **Forgetting the first and last blocks of a subrange.** An unaligned start can require an extra block.
- **Assuming SSDs have no random access issues.** SSDs lack mechanical seek but still have overhead and IOPS limits.
- **Not counting the cost of batching requests.** Sorting or batching queries also consumes CPU, RAM, or I/O.
- **Failing to distinguish byte count from block transfer count.** A final block may be only partially full yet still counts as one transfer.
- **Treating model outputs as exact real-world runtimes.** Benchmarking is needed because hardware, caches, and system load affect results.

## 21. Self-Practice Exercises

**Exercise 1.** A file has \(N=2\,500\,000\) records, with each block containing \(B=5\,000\) records. How many I/Os are needed to scan the entire file once?

**Answer hint:**

\[
\left\lceil\frac{2\,500\,000}{5\,000}\right\rceil=500
\]

Thus 500 block reads are needed.

**Exercise 2.** A file has \(D=1\,000\) blocks. Perform \(q=100\) independent requests, each choosing a block uniformly. Write the formula for the expected number of distinct blocks touched and approximate the value.

**Answer hint:**

\[
\mathbb E[U]
=1000\left(1-\left(1-\frac1{1000}\right)^{100}\right)
\]

The value is approximately 95.2 blocks. Because \(q\ll D\), the result is close to 100 but smaller because some requests hit the same block.

**Exercise 3.** A cache holds \(C=200\) blocks out of a set of \(D=1\,000\) blocks accessed independently and uniformly. After the cache is full, what is the miss probability of the next request under the model?

**Answer hint:**

\[
\Pr(\text{miss})=1-\frac{C}{D}
=1-\frac{200}{1000}=0.8
\]

The hit probability is 0.2.

**Exercise 4.** A file has \(N\) elements and each block contains \(B\) elements. Compare the I/O count of sequentially scanning the whole file versus reading single elements from \(N\) different blocks.

**Answer hint:** Sequential scanning takes \(\lceil N/B\rceil=\Theta(N/B)\) I/Os. Random access to \(N\) distinct blocks takes \(N=\Theta(N)\) I/Os if there is no cache or reuse. The ratio is approximately \(B\).

## Conclusion

The I/O model measures the number of block transfers between external memory and internal memory, with \(B\) elements per block and \(M\) elements held in RAM. Sequentially scanning \(N\) elements takes \(\Theta(N/B)\) I/Os because each block is used contiguously; random access can take nearly one I/O per request if requests hit different blocks. Caches and temporal locality reduce repeated reads, while spatial locality exploits adjacent data within the same block. Batching queries, contiguous data layout, and structures like B-trees can reduce block transfer costs. When evaluating algorithms, one must separate I/O counts from CPU time, account for caches, buffers, and data writes, and measure on target hardware.
