# The I/O Model and Block-Based Data Transfer Units

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we learn how to organize data using arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. When data is larger than main memory, an operation can take a long time because data must be brought from storage devices into RAM. At that point, counting only comparisons or element accesses is no longer enough. We need to understand how data is transferred between memory levels in blocks.

The **I/O model** (or external-memory model) describes an algorithm's cost in terms of the number of data block transfers between external memory and internal memory. The block transfer unit determines how much data a single read or write carries. This model explains why sequential scans are typically efficient, why B-trees fit on-disk indexes, and why an algorithm with few computations can still be slow if it generates too many random reads.

## 1. Why Model I/O?

RAM has low latency and supports direct access to any address. Storage devices such as SSDs and HDDs have larger capacity, but differ in access method, latency, and throughput. Reading a record from a storage device usually does not bring just that single record into RAM; the system transfers a larger unit of data, such as a page or a block.

Imagine a file with several hundred million records. If a program reads each record with a separate I/O request, the setup and wait overhead for each request can overwhelm the time spent processing the record. If the program reads a contiguous region containing thousands of records, a single transfer can serve many consecutive operations.

This difference creates two access patterns:

- **Sequential:** reading or writing adjacent data regions in order. The system can coalesce requests, read ahead, and exploit high throughput.
- **Random:** accessing regions far apart from one another, often having to wait for many separate reads. On HDDs, moving the read head can be very costly; on SSDs, there is no mechanical head, yet the latency of many small requests and controller overhead remain significant.

The goal of external-memory design is to organize data and operation order so that each I/O brings back plenty of useful data, reduces block transfers, and takes advantage of reads already in buffers or caches.

## 2. The Two-Level I/O Model

The basic I/O model assumes two storage levels:

1. **Internal memory:** RAM, with limited capacity, allowing the CPU to process data currently residing in it.
2. **External memory:** a file or storage device with larger capacity, read and written in blocks.

We use three symbols:

| Symbol | Meaning |
|---|---|
| **N** | Number of data elements to process |
| **M** | Number of elements that fit in internal memory |
| **B** | Number of elements transferred in one block |

Assume elements have fixed size and one block holds **B** consecutive elements. RAM can hold roughly **M / B** blocks at once. Reading a block brings up to **B** elements from external memory into RAM; writing a block transfers up to **B** processed elements back to external memory.

**I/O complexity** is the number of block transfers an algorithm performs. We often denote this count as IO(N; M; B) or state it directly in algorithm analysis. Each block read and each block write counts as one I/O.

For example, if a file has N = 1,000,000 elements and each block holds B = 1,000 elements, a full scan of the file takes about 1,000 block reads. An element-by-element analysis might say the algorithm processes one million elements; the I/O model shows data is moved into RAM in roughly one thousand units.

The basic model typically assumes:

- Data in external memory is partitioned into fixed-size blocks.
- One block is transferred between the two memory levels in a single I/O operation.
- The CPU only operates directly on data already in RAM.
- Internal memory can hold M elements, equivalent to roughly M / B blocks.
- Computation cost in RAM is treated as negligible compared to block transfer cost.

This is an analytical model, not a complete description of every OS or device detail. It helps compare algorithms by data transfer counts. In real implementations, we still must measure latency, throughput, caches, I/O queues, and system overhead.

## 3. Block, Page, and Data Transfer Units

In technical documentation, the words *block*, *page*, *sector*, and *buffer* sometimes appear together, yet they do not necessarily refer to the same unit.

| Term | Typical role |
|---|---|
| Sector | Addressing or read/write unit at the device level; logical and physical sizes may differ |
| Filesystem block | Unit used by a filesystem to allocate or manage data regions |
| OS page | Unit of virtual memory management and typically the unit for loading file data into the page cache |
| Database page | Unit used by a database to store records, indexes, and metadata in its buffer pool |
| Block in the I/O model | Abstract unit that an algorithm transfers between external and internal memory |

The sizes of these units can differ. A database page read may be served from the OS page cache; a file read request may be split into multiple device operations or merged with adjacent requests. Therefore, one should not assume database pages, OS pages, and physical blocks are always equal.

In algorithmic modeling, **B** is measured in number of data elements per block. When moving to implementation, we typically start from the byte size of a block or page and derive how many records fit.

If a page has **P** bytes and each fixed-size record takes **s** bytes, the number of whole records that can fit in the page is approximately:

~~~text
b = floor(P / s)
~~~

For example, a 4 KiB page has 4,096 bytes, and each record occupies 100 bytes. The page holds 40 records, using 4,000 bytes and leaving 96 bytes that are not enough for another record. With one million records, the minimum number of data pages is approximately:

~~~text
ceil(1,000,000 / 40) = 25,000 pages
~~~

This calculation excludes page headers, slot directories, metadata, alignment, or space reserved for updates. If records have variable length, the number of records per page is not fixed; it must be calculated from the actual layout or estimated with an average under explicitly stated assumptions.

When a record is larger than the remaining space on a page, a system may move the record to an overflow page, span it across multiple pages, or use a separate storage mechanism. This decision affects the number of I/Os needed to read a complete record.

## 4. Reading and Writing by Blocks

Suppose an external-memory array contains **N** elements, with **B** elements per block. If we need to read the entire array in order, we divide it into contiguous chunks:

~~~text
for each block from start to end of file:
    read block into RAM
    process elements in the block
    if results need to be saved:
        write result block to file
~~~

The number of reads to scan the entire file is:

~~~text
ceil(N / B)
~~~

If all results must be written to another file, the number of writes is also roughly ceil(N / B). Total cost can be close to 2 × ceil(N / B) I/Os: one read pass and one write pass.

If only part of the data is read, cost depends on how many blocks contain that portion. If the needed elements are scattered across many blocks, the number of I/Os can approach the number of touched blocks, even if the total number of elements to process is small.

For example, suppose we want to read 100 records:

- If they are contiguous on a single page with enough space, only one page read may be needed.
- If each record sits on a different page, up to 100 page reads may be needed.
- If the pages are already in cache, device I/O does not necessarily occur for each access.

Thus, the number of requested records alone does not determine I/O cost. Record placement and how records are grouped into blocks also matter.

## 5. Sequential Access and Random Access

Sequential access exploits the fact that consecutive elements typically reside in a small number of blocks. One block read can supply many elements for subsequent processing steps.

With N elements and B elements per block, a sequential scan costs:

~~~text
O(N / B) I/Os
~~~

This is why operations such as full table scans, reading large files, traversing adjacency lists in a contiguous layout, or merging sorted streams generally achieve good I/O performance.

Random access may require one read for each newly touched block. If an algorithm makes K accesses falling in K distinct blocks with no cache hits, the cost can be O(K) I/Os. An algorithm performing only a few comparisons can still take a long time if each comparison forces waiting for another page.

On a sorted file, binary search over elements can require many block reads. If after reading a page we search in RAM and narrow the search interval along page boundaries, the number of reads drops with the number of halving levels across pages, roughly O(log₂(N / B)) under an appropriate organization. A multi-way index such as a B-tree can narrow the search range further: each page holds many separator keys and pointers to child pages, yielding O(log_B N) I/Os assuming fan-out proportional to B.

The two expressions reflect two different organizations. Binary search on a flat file shrinks the search range across many reads; a B-tree uses each page as a multi-way node to eliminate many search subranges after a single read.

## 6. Why Do B-trees Suit External Memory?

In-RAM binary search trees typically have one or two branches per node. If each node resides on its own page, searching can require many page reads. B-trees and B+-trees increase each node's branching factor so a single page read brings in many separator keys and child pointers.

Suppose a page has **P** bytes, each key takes **k** bytes, each page pointer takes **p** bytes, and the header takes **h** bytes. The number of keys and pointers that fit in one node is constrained by:

~~~text
h + n × k + (n + 1) × p ≤ P
~~~

The larger **n** is, the higher the fan-out. High fan-out reduces tree height, thereby reducing the number of pages that must be read from root to leaf.

A B+-tree typically stores separator keys and pointers in internal nodes, while records or record pointers reside in leaf nodes. Leaf nodes are linked in order, making range queries and sequential scans convenient.

With average fan-out **F**, the number of search levels is approximately:

~~~text
O(log_F N) = O(log_B N)
~~~

This result assumes F scales with the number of keys that fit on a page, meaning it is proportional to B when key and pointer sizes are fixed. Actual height also depends on fill factor, key sizes, node-splitting behavior, and record count.

B+-trees illustrate an external-memory design principle: choose a node structure so each I/O brings back plenty of information to guide the next step.

## 7. Sorting Data Larger Than RAM

If all **N** elements fit in RAM, we can read the data in, sort it with an in-memory algorithm, and write the result. When N > M, the entire dataset cannot be held in RAM. **External merge sort** solves the problem by creating sorted runs and then merging multiple runs block by block.

The process has two phases:

1. **Create sorted runs:** read up to M elements into RAM, sort in RAM, and write them out sequentially as a run to external memory. Repeat until all data is consumed. The initial number of runs is roughly ceil(N / M).
2. **Merge multiple runs:** dedicate one read buffer per run being merged and one write buffer for output. Repeatedly pick the smallest element across the buffers and write output in blocks. When a run's buffer empties, read the next block of that run.

If RAM holds roughly M / B blocks, after reserving space for the output buffer and metadata, we can merge roughly M / B - 1 runs in a single pass. The number of merge passes depends on the number of runs and how many runs can be merged simultaneously.

In the I/O model, the cost of external sorting is commonly expressed as:

~~~text
O((N / B) × log_(M/B)(N / B)) I/Os
~~~

This formula describes the asymptotic cost of external merge sort under standard block and memory assumptions; constant factors depend on run creation, buffer count, and read/write passes. If the data already fits in RAM, only about one read pass and one write pass are needed, i.e., O(N / B) I/Os.

The key point is that the merge algorithm reads runs sequentially by block. It reduces random accesses by keeping one buffer per input stream and requesting the next block only when the current buffer is exhausted.

## 8. I/O in Other Data Structures

The block model influences how we design and select data structures:

- **Arrays:** stored contiguously, so very favorable for sequential scans. Indexed access can be fast if the relevant page is already in cache; scattered accesses on a large file can cause many I/Os.
- **Linked lists:** each node usually holds a pointer to the next node. If nodes are scattered, traversing the list can incur many page reads. Packing multiple nodes onto the same page or using a contiguous layout increases the number of nodes read per I/O.
- **Stacks and queues:** if data can be processed in batches, block-based buffering coalesces reads and writes. An external-memory queue can use sequential input and output regions rather than updating individual elements on disk.
- **Hash tables:** buckets are organized by page so a single read can inspect many keys. If buckets overflow, overflow pages or partitioning schemes can increase I/O counts; load factor and overflow chain length must be controlled.
- **Trees and heaps:** B/B+-trees use page-sized nodes to increase fan-out. External-memory heaps can use buffers and data partitioning to batch priority operations rather than assuming the whole heap fits in RAM.
- **Graphs:** CSR representation stores adjacency lists in contiguous arrays. When scanning a range of vertices, blocks of the neighbors array can be read sequentially. For graphs larger than RAM, partitioning vertices/edges and sorting data by partition can reduce scattered page reads.

The same logical interface can have very different I/O costs depending on physical layout. For instance, looking up a key in an in-RAM hash table is usually analyzed by hashes and comparisons; when the table resides on disk, we must also count the bucket pages and overflow pages read.

## 9. Buffers and Caches Change Actual I/O Counts

The basic model counts block transfers between RAM and external memory. In real systems, multiple cache layers can retain previously read data:

- CPU caches hold cache lines from RAM.
- The OS page cache holds file pages in RAM.
- A database buffer pool holds pages actively used by the engine.
- Application buffers hold read data for batch processing.

If a page is already in cache, a read operation may not need to access the storage device. Thus, a second run of a benchmark can be noticeably faster than the first. Also note that a cache miss at one level does not necessarily trigger a device read; the next level may already have the data.

To take advantage of caching:

1. Process elements in a block before moving on to another block.
2. Reuse data already read instead of reading the same page multiple times.
3. Coalesce small writes into large buffers.
4. Traverse data in physical order when operations allow.
5. Keep the working set within available memory if possible.

Caches do not eliminate memory limits. If an algorithm repeatedly accesses a set of pages larger than the cache in a hard-to-predict order, data can be evicted before it is reused. This causes actual read counts to climb.

## 10. Estimating I/O Cost by Example

Suppose an analytics system has:

- 12,000,000 records.
- Each record occupies 128 bytes.
- Data page size is 8 KiB = 8,192 bytes.
- Ignore headers, metadata, and padding in the initial calculation.

Each page holds:

~~~text
B = floor(8,192 / 128) = 64 records
~~~

The number of pages to read to scan the entire dataset is:

~~~text
ceil(12,000,000 / 64) = 187,500 pages
~~~

The data size is:

~~~text
12,000,000 × 128 = 1,536,000,000 bytes
~~~

That is about 1.536 GB in decimal units, or about 1.43 GiB in binary units. One sequential scan reads about 1.536 GB of data. If all results must be written to another file, total data transferred can be nearly double.

Suppose the program only needs 12,000 records:

- If they are contiguous in the file, roughly ceil(12,000 / 64) = 188 pages may be read.
- If each record resides on a different page, the worst case can require up to 12,000 pages.
- If some pages are already in cache, the actual number of device reads will be lower than the number of pages accessed.

Simply changing the placement of the records to be read creates a huge difference in page count. This is why index design, sorting data, and grouping records by workload have a clear impact.

## 11. Comparing Common I/O Costs

The following table summarizes common asymptotic complexities in the external-memory model. The formulas assume data and indexes are organized appropriately for the corresponding structure.

| Operation | Typical I/O cost | Key assumptions |
|---|---:|---|
| Scan N elements | O(N / B) | Contiguous data, sequential reads |
| Read K known blocks | O(K) | Each block requested once |
| Search in a B/B+-tree | O(log_B N) | Fan-out proportional to keys fitting on a page |
| Lookup in external-memory hash | O(1) expected | Good hash function, controlled load factor, small average bucket/overflow pages |
| Sort N elements | O((N / B) log_(M/B)(N / B)) | External merge sort and enough RAM for multiple buffers |

Asymptotic bounds do not replace empirical measurement. For instance, hash lookup can have constant expected cost yet degrade sharply if many keys fall into the same bucket or overflow chains grow long. B-trees can incur extra I/O when nodes split or updates cause cascading writes. A scan has linear I/O count yet can still take time if pages are read fragmented or the device is under heavy load.

## 12. How to Read an External-Memory Algorithm Analysis

When encountering an I/O formula, check the assumptions before comparing:

1. **Units of N, M, B:** are they measured in bytes, records, or elements? Do not mix byte sizes with element counts.
2. **How much useful data fits in a block:** headers, pointers, metadata, and padding reduce the actual number of records per page.
3. **Counting reads only or both reads and writes:** an algorithm might read once but write multiple intermediate passes.
4. **Sequential or random access:** the same byte count transferred can have different latency and throughput.
5. **How many blocks fit in RAM:** buffer count determines how many streams can be merged concurrently and what working set can be kept.
6. **Whether caching is assumed:** an analysis may treat every block miss as one I/O; benchmarks must state cache state.
7. **Whether update costs are included:** structures optimized for queries may require many page splits, log writes, or reorganization on updates.

A meaningful comparison must use the same assumptions about record size, page size, RAM, and operation pattern. Changing B or M can significantly alter the cost order or number of passes.

## 13. Design and Measurement Workflow

When building an external-memory data structure, you can follow this workflow:

1. **Describe the workload.** Identify ratios of queries, updates, sequential scans, random lookups, and range queries.
2. **Estimate data sizes.** Calculate record size, records per page, total pages, and metadata size.
3. **Choose the organizational unit.** Select page or block sizes suited to the storage tier and libraries in use; document how software units map to actual I/O.
4. **Choose the structure.** Use contiguous layout for scans, multi-way trees for ordered search, page-sized buckets for hashing, and CSR for adjacency lists needing sequential traversal.
5. **Batch operations.** Read and write in batches, use buffers, and reuse pages to reduce small fragmented requests.
6. **Measure under defined conditions.** Record bytes read/written, I/O counts, latency, throughput, cache hits, working set size, and warm/cold cache state.
7. **Test edge cases.** Test datasets larger than RAM, nearly full pages, bucket overflows, node splits, and skewed query distributions.

In experiments, distinguish **logical I/Os** requested by the algorithm from **actual device operations**. The OS may merge or split requests, read ahead, delay writes, and serve data from cache. Both views are useful: the model explains the algorithm, while system metrics evaluate the implementation.

## 14. Conclusion

The I/O model views external memory as a sequence of blocks and measures cost by the number of block transfers between storage devices and RAM. Block size determines how much data each read or write carries; RAM capacity determines how many blocks can be held and processed concurrently.

Good designs typically exploit sequential access, batch operations by page, and choose structures with high useful information per I/O. Arrays and CSR favor contiguous scans, B/B+-trees reduce access levels through large fan-out, and external-memory hashing needs page-oriented buckets and overflows. When evaluating a structure, examine both its invariants and in-RAM operation complexity as well as the number of blocks transferred, because for large data, data-movement cost often governs overall performance.
