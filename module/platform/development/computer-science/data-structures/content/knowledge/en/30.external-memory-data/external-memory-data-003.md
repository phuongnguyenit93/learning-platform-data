# Why Page Read Counts Can Matter More Than Comparison Counts

When data fits entirely in RAM, we usually evaluate algorithms by the number of comparisons, assignments, or computational steps. But when data is larger than main memory and must reside on an SSD or disk, a single page read can take far more time than many comparisons in the CPU. In that setting, the key question is not only "how many steps are needed?" but also "how many data pages must be transferred between storage and RAM, and do those transfers exploit sequentiality?"

This is why external-memory data structures such as B-trees and external sorting algorithms are designed to minimize page reads and writes. In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, choosing an appropriate structure is always tied to data invariants, required operations, and time and memory costs. When data does not fit in RAM, page transfer count becomes a major part of that cost.

## 1. Two Different Cost Contexts

### 1.1. The RAM Model

In the standard RAM model, we assume an element can be accessed directly in main memory at nearly uniform cost. Thus, binary search on a sorted array has:

- \(O(\log N)\) comparisons.
- \(O(1)\) auxiliary memory if implemented iteratively.

For data residing in RAM, this is often a good choice for single-key lookup queries.

### 1.2. The External-Memory I/O Model

When data is too large to fit in RAM, the system must exchange data in blocks. A transferred data block is commonly called a **page** or **block**. The basic I/O model uses three parameters:

| Symbol | Meaning |
|---|---|
| \(N\) | Number of elements in the dataset |
| \(M\) | Capacity of RAM or working memory, measured in number of elements |
| \(B\) | Number of elements that can fit in a single data page |

Transferring one page between external memory and RAM counts as one **I/O**. If \(N\) elements are stored contiguously, the number of pages to read is approximately:

\[
\left\lceil \frac{N}{B} \right\rceil.
\]

This model usually assumes \(N > M > B\), and that pages are reasonably aligned. Algorithms are evaluated by the number of page reads/writes, called **I/O complexity**. Computations in RAM still have cost, but the model focuses on block transfers because they are typically the bottleneck.

Actual runtime can be pictured roughly as:

\[
T \approx I_{\text{random}}L_{\text{random}}
 + I_{\text{sequential}}L_{\text{sequential}}
 + \frac{\text{bytes transferred}}{\text{bandwidth}}
 + T_{\text{CPU}},
\]

where \(I\) is the number of page accesses, \(L\) is the startup cost per access, and \(T_{\text{CPU}}\) is processing time in RAM. This is an explanatory model, not a formula that predicts exact times for every device. Storage controllers, the OS, buffers, and system load all affect measured time.

The key takeaway is that a random read typically has significant startup overhead. A sequential read can benefit from the device transferring multiple adjacent pages and from read-ahead mechanisms. Therefore, the same number of bytes accessed under different access patterns can take vastly different times.

## 2. One Page Holds Many Elements: Why Does That Change the Algorithm?

Suppose each page holds \(B=256\) records. When reading a page, the system brings all 256 records into RAM. If an algorithm uses only one record on the page and then jumps to a distant page, most of the data just read may go unused.

Conversely, if an algorithm processes many consecutive records on the same page before moving to the next page, a single I/O serves many operations. We call this **locality**:

- **Spatial locality:** nearby elements are accessed within the same page or adjacent pages.
- **Temporal locality:** a page already read is likely to be reused while still in buffer/cache.

An algorithm that is good for RAM is not necessarily good for external-memory data. External-memory algorithms typically organize work into large sequential read/write passes and try to process as much data as possible each time a page is loaded.

## 3. Example: Binary Search and B-tree

Suppose there are \(N=16\,000\,000\) sorted keys, with each page holding \(B=256\) keys. The dataset occupies:

\[
\frac{16\,000\,000}{256}=62\,500\text{ pages}.
\]

### 3.1. Binary Search on a Flat File

Binary search needs approximately:

\[
\lceil \log_2 N \rceil \approx 24
\]

comparisons. If the array resides on disk and the midpoints of the search range fall on different pages, a query may require nearly 24 random page reads. In RAM, 24 comparisons are negligible; on a storage device, waiting for 24 pages can dominate runtime.

A page contains many keys, yet binary search on a flat file typically inspects only one key per step. The other keys on the page may not be used during that query.

### 3.2. B-trees Pack Many Keys into One Node

A B-tree exploits page size by storing many separator keys and child pointers in a single node. Reading one node eliminates a large fraction of the key space. If the effective branching factor is \(F\), tree height is roughly on the order of:

\[
O(\log_F N).
\]

For example, if each node can branch to about 128 children, we have:

\[
\log_{128}(16\,000\,000) \approx 3.4.
\]

Because height is an integer, a search path requires about 4 nodes in this simple model. Each node sits on a page, so a query needs about 4 page reads. The root node or upper-level nodes are often kept in buffers, making actual device reads even lower.

Comparing the two approaches:

| Organization | Comparisons | I/O for a point query (approx.) |
|---|---:|---:|
| Binary search on a flat file | \(O(\log_2 N)\) | \(O(\log_2 N)\) random page reads |
| Search in a B-tree | \(O(\log N)\) overall | \(O(\log_F N)\) node/page reads |

A B-tree does not eliminate comparisons; it organizes them so each page read provides more information. Within each node, the CPU can use binary or linear search over keys already in RAM. Overall comparisons can still be \(O(\log N)\), while the number of pages fetched from external memory drops thanks to the large branching factor.

### 3.3. When Is a Sequential Scan Better?

If we need to read and process all \(N\) records, a sequential scan takes:

\[
\Theta(N/B)
\]

page reads, while performing \(O(N)\) checks in RAM. In the example above, that is 62,500 pages. That is more pages than a single point query via a B-tree, yet a sequential scan is the sensible way to process the whole dataset: every record must be examined at least once.

If we need to return a contiguous range of \(K\) records starting from a key, a B+-tree typically costs:

\[
O(\log_F N + K/B)
\]

I/Os: navigate to the first leaf page, then read subsequent leaf pages in order. This estimate assumes records reside in leaf pages or are stored close together in key order. If leaves only hold pointers to records scattered across many data pages, fetching actual records can incur extra random I/Os. That is why B+-trees suit range queries, ordered reporting, and ordered scans, especially when data is clustered in key order.

One should not directly compare "24 pages" against "62,500 pages" while ignoring the query goal. A point query needs one result; a full scan needs to inspect every record. A good algorithm matches the amount of data to be returned and the access pattern.

## 4. Sequential Scans, Random Access, and Buffering

Two algorithms can read the same amount of data yet have different runtimes:

- A sequential scan reads pages 0, 1, 2, 3, ... in order. The device and OS can often read ahead many pages.
- Random access may jump from page 10 to 50,000 and then to 700. Each jump may need a separate read request and reduces read-ahead effectiveness.

For example, suppose a program needs to inspect 1 million records. If the data is stored contiguously and processed in order, it can read each page once. If a linked list stores each node at a scattered location, following pointers can cause a page load per node or small group of nodes. Both approaches visit 1 million records, yet the number of effectively utilized pages and read-ahead efficiency are very different.

In real systems, not every logical read causes a physical I/O:

- If a page is already in the OS page cache or database buffer pool, the read can be served from RAM.
- If the program just read a page and continues using data on that page, no second device read is needed.
- If the system accurately predicts upcoming pages, read-ahead can coalesce many sequential accesses.
- If caches are too small or data is accessed without locality, pages can be evicted before reuse.

Therefore, distinguish logical read calls in code, cache misses, and actual device reads. The abstract I/O model typically counts block transfers between external memory and working memory; when analyzing real systems, specify which buffer layer is being measured.

## 5. Implications for Choosing Data Structures

When data is larger than RAM, data layout can matter as much as the search algorithm.

### 5.1. Sorted Arrays

Sorted arrays have the advantages of contiguous storage, space efficiency, and good sequential scans. Binary search uses few comparisons, but accessing distant positions can cause many random page reads. If range queries or full data processing are needed, reading pages sequentially is often efficient.

### 5.2. B-trees and B+-trees

B-trees store keys and branches in page-sized nodes. B+-trees typically store records or record pointers in leaf nodes, while internal nodes store separator keys; leaves can be linked in order. This design helps:

- Reduce height through a large branching factor.
- Reduce the number of pages read when searching for a key.
- Traverse consecutive keys by reading leaf pages sequentially.
- Support insertions and deletions via node splits or merges, maintaining ordering and balance invariants.

In return, updates may have to rewrite several pages and maintain tree structure. Key size, pointer size, record size, and node fill factor affect the actual branching factor.

### 5.3. External-Memory Hash Tables

Hash tables can support fast average key lookup, but if each lookup lands on a bucket on a different page, many queries can generate many random I/Os. Extendible hashing or linear hashing can divide data into buckets and adjust structure as buckets fill. These designs suit equality queries; they typically do not support ordered range queries as well as B+-trees.

### 5.4. Linked Lists and Sequential Layouts

Linked lists are convenient when inserting/deleting at known nodes, yet if nodes are scattered across storage, list traversal can cause continuous random access. For large datasets, an array or sequential file can utilize each page better. If a linked structure is needed, packing multiple records per page and using page-level indexes or pointers can reduce data transfers.

| Structure | Suitable queries | I/O characteristics to note |
|---|---|---|
| Sequential file/array | Full scans, batch processing | Fewer I/Os via sequential reads, roughly \(O(N/B)\) |
| Sorted array | Point search, range queries | Binary search can generate \(O(\log N)\) random page reads |
| B-tree / B+-tree | Point search and range queries | Roughly \(O(\log_F N)\) I/Os to reach a key or leaf page |
| External-memory hash table | Equality key lookup | Can be fast if buckets rarely overflow; bucket accesses are often random |
| Scattered linked list | Insert/delete at known nodes | Traversal can perform poorly due to loading many scattered pages |

There is no single best structure for all query types. Start from the access pattern: finding a key, fetching a range, full scans, frequent inserts/deletes, or a mix of operations.

## 6. External Sorting: Reducing Read and Write Passes

If \(N\) elements exceed RAM capacity \(M\), the whole dataset cannot fit in memory to use an in-RAM sorting algorithm. **External merge sort** solves this by dividing the work into passes:

1. Read chunks of data that fit in RAM, sort each chunk in RAM, and write it out as a sorted run.
2. Read multiple runs concurrently, with an input buffer per run; use an in-RAM priority queue to pick the next smallest element.
3. Write results into an output buffer and sequentially write full pages out.
4. Repeat merging until only one sorted run remains.

If RAM holds \(M\) elements and each page holds \(B\) elements, the initial number of runs is roughly \(\lceil N/M \rceil\). A single merge pass can read about \(M/B\) runs at once, minus space reserved for the output buffer and control structures. Thus, each merge pass reduces the number of runs by a large factor instead of merging only two runs like a simple in-RAM merge sort.

In the standard I/O model, external sorting cost takes the form:

\[
\operatorname{Sort}(N)
= \Theta\!\left(
\frac{N}{B}\left(1+\log_{M/B}\frac{N}{B}\right)
\right)
\]

I/Os, often written concisely as:

\[
\operatorname{Sort}(N)
= \Theta\!\left(
\frac{N}{B}\log_{M/B}\frac{N}{B}
\right).
\]

This expression describes page transfers in an ideal model with suitable buffering and merging. It shows how RAM capacity \(M\) affects merge passes: the larger RAM is relative to page size, the more runs can be merged together, and the fewer full read/write passes over the data are required.

Each merge pass typically reads and writes nearly the entire dataset sequentially. This can be much faster than performing many random search operations, even though total in-RAM comparisons remain large. I/O-efficient algorithms organize work so each page is used thoroughly before being replaced.

## 7. How to Analyze an External-Memory Algorithm

When evaluating a solution, you can follow this sequence:

1. **Characterize the data:** how many records \(N\), how many bytes per record, and how many records \(B\) fit on a page?
2. **Identify RAM available to the task:** how many pages or records can working memory \(M\) hold? Must it be shared with other processes?
3. **Describe the access pattern:** sequential, random, range-based, key-based, or repeated over the same region?
4. **Count pages:** how many times does the algorithm read a page, write a page, and re-read previously used pages?
5. **Evaluate buffering:** can pages be retained in RAM? Can read-ahead or batching combine multiple requests into one pass?
6. **Account for output volume:** if a query returns \(K\) records, at least the data corresponding to the result must be transferred. One cannot expect I/O cost below the mandatory output size.
7. **Measure on a real system:** capture cache hits/misses, bytes read/written, latency, throughput, and CPU time. Do not infer actual runtime solely from comparison counts.

For example, if all records in a file must be filtered, a sequential scan costs roughly \(N/B\) page reads. Using a B-tree to look up each record individually can generate many tree traversals and random page reads. Even though B-trees excel at selective queries, they may not be best for processing an entire dataset.

## 8. Common Misconceptions

- **"Fewer comparisons is always faster."** False when fewer comparisons still require reading a new page per step. Both I/O and access patterns must be considered.
- **"Reading one record only costs one record."** Devices typically transfer an entire page. If the algorithm uses only one element on the page, the rest of the loaded data can be wasted.
- **"Logical read count equals disk read count."** Pages may already be in cache, or requests may be prefetched/coalesced. Clarify which layer is being counted.
- **"B-trees are always faster than sequential scans."** B-trees are typically good for selective searches; sequential scans fit when most or all records must be read.
- **"I/O complexity completely replaces CPU complexity."** The I/O model highlights page transfer costs. Once data is in RAM, CPU work, compression algorithms, synchronization, and parallelism can still become bottlenecks.
- **"B is a fixed page size across all systems."** Page size and record size depend on the storage system, database, and file format. Use actual values when calculating.

## 9. Key Takeaways

For data outside RAM, each page read or write can be far more expensive than many CPU comparisons. Therefore, comparison counts alone are insufficient to evaluate an algorithm. You must consider the number of page transfers, how sequential or random accesses are, how much data on each page is utilized, and whether pages can be kept in buffers.

Binary search on a flat file uses few comparisons yet can cause many random page reads. B-trees reduce page reads by placing many keys and branches in a single page-sized node. Sequential scans and external merge sort leverage large block transfers, proving especially effective when most or all of a dataset must be processed.

When choosing a data structure, start from actual operations and access patterns. For large datasets, a structure with more comparisons but better page utilization can finish sooner because it reduces data transfer costs between external memory and RAM.
