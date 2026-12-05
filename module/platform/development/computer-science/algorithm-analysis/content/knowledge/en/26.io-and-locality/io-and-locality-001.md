# Data transfers (I/O) across memory hierarchy levels

## Learning Objectives

After this lesson, you can:

- Describe memory hierarchy levels from registers, cache, and RAM to external storage and networks.
- Explain why the CPU does not access all levels with the same latency and bandwidth.
- Distinguish latency, throughput, capacity, and transfer block size.
- Model I/O cost using the number of block transfers and total bytes.
- Use the external-memory model with \(M\) elements of RAM and blocks of \(B\) elements to analyze algorithms.
- Explain temporal locality and spatial locality.
- Recognize differences between sequential access, random access, and strided access.
- Apply buffering, batching, prefetching, and data layout to reduce I/O.
- Analyze examples of array scanning, blocked matrix multiplication, external merge sort, and B-trees.
- Separately measure CPU time, cache misses, page faults, read/write counts, and transferred data volume.

## 1. Why Analyze I/O?

An algorithm may perform few computations yet still run slowly if it continually waits for data. The CPU can only process data that is already in registers or has been brought to memory hierarchy levels close to it. When required data resides in RAM, SSD, hard disk, or a remote server, the system must transfer data across intermediate levels.

For example, two programs both sum one billion integers:

- The first program sequentially reads a contiguous array.
- The second program follows pointers scattered throughout memory.

The number of additions may be nearly the same, but the second program often causes more cache misses and memory stalls.

Therefore, analyzing algorithms on large data requires considering at least two cost groups:

1. **Computation cost:** the number of operations executed by the CPU.
2. **Data transfer cost (I/O):** the number of times and amount of data that must move between storage levels.

For data larger than RAM, the number of block reads and writes can dominate runtime. This is why external sorting, database indexing, and data stream processing algorithms are designed around I/O cost.

## 2. Memory Hierarchy

Computers typically have multiple memory levels with different capacities, latencies, and bandwidths.

A conceptual model:

~~~text
        CPU
         |
   Thanh ghi (registers)
         |
      L1 cache
         |
      L2 cache
         |
      L3 cache
         |
   RAM (main memory)
         |
   SSD / HDD / storage
         |
      Mạng / hệ thống từ xa
~~~

General characteristics:

- Levels closer to the CPU usually have lower latency and higher bandwidth.
- Levels farther away usually have larger capacity but slower access.
- Data is transferred in units such as cache lines, memory pages, disk blocks, or network packets.
- Software and hardware try to keep frequently used data in levels close to the CPU.

This is a conceptual model. A specific system may have additional cache levels, non-uniform memory, GPU memory, or distributed storage tiers.

## 3. Latency, Bandwidth, and Capacity

Three quantities need to be distinguished:

- **Latency:** the time from when data is requested until data begins to become available.
- **Bandwidth:** the amount of data that can be transferred per unit time.
- **Capacity:** the amount of data a level can store.

A device may have high bandwidth yet still have relatively high latency for a single request. When transferring a large block of data, bandwidth becomes important; when issuing many small sequential requests, latency can dominate.

Let:

- \(V\) be the total number of bytes to transfer.
- \(\beta\) be the effective bandwidth, measured in bytes/second.
- \(L\) be the startup latency of an I/O request.

A simple model for a large transfer stream is:

\[
T\approx L+\frac{V}{\beta}.
\]

If there are \(Q\) small requests that must be executed sequentially and each request incurs its own latency, an approximate model can be:

\[
T\approx QL+\frac{V}{\beta}.
\]

These are estimation models, not exact formulas for every device. Caches, queues, DMA, request coalescing, read-ahead, and parallel processing can change the observed time.

## 4. Data Transfer Units: Cache Line, Page, and Block

Memory levels do not necessarily transfer individual bytes as requested by the program. They usually transfer a data unit of fixed or nearly fixed size.

For example:

- Caches typically load data in cache lines.
- Operating systems manage virtual memory in pages.
- SSDs and HDDs process data in sectors, internal pages, or blocks.
- Storage systems and networks have their own transfer units.

These units do not necessarily share the same size or alignment boundaries. Reading one page may pull in multiple cache lines; a block in an algorithmic model is an abstract unit chosen for analysis, not assumed by default to be identical to a physical sector or cache line.

Suppose a block contains \(B\) elements. If we need to read \(N\) consecutive elements, the minimum number of blocks is approximately:

\[
Q=\left\lceil\frac NB\right\rceil.
\]

If an algorithm reads only one element from each distinct block, it may require nearly \(N\) transfers, even though the total useful bytes is only \(N\) times the size of one element.

This explains why sequential access is usually more efficient than random access.

## 5. The External-Memory Model

The external-memory model, also called the I/O model, is used to analyze algorithms processing data larger than internal memory.

The model has two parameters:

- \(M\): internal memory capacity, measured in the number of elements or data units that can be held simultaneously.
- \(B\): the number of elements transferred in one block between internal memory and external memory.

Basic assumptions:

1. RAM holds at most \(M\) elements.
2. One I/O reads or writes one block of \(B\) elements.
3. Computations on data already in RAM are accounted for separately or treated as free in the basic I/O model.
4. The goal is to minimize the number of block transfers.

Usually it is assumed that \(M\geq B\); multi-way merge algorithms need room for at least one input buffer and one output buffer, so a stronger condition such as \(M\geq2B\) is often used.

Notation:

\[
Q(N;M,B)
\]

is the number of I/Os required to process an input of \(N\) elements.

This model does not say the CPU is truly free. It isolates data transfer cost to highlight the bottleneck when data exceeds RAM.

## 6. Sequential Scanning Costs \(\Theta(N/B)\)

Suppose we need to read all \(N\) elements stored contiguously. Each transfer brings in \(B\) elements, so the number of block reads is:

\[
Q_{\text{scan}}(N)=
\left\lceil\frac NB\right\rceil.
\]

Therefore:

\[
\boxed{
Q_{\text{scan}}(N)=\Theta(N/B)
}
\]

when \(N\) is sufficiently large compared to \(B\).

This is the optimal bound if the algorithm must inspect every element: merely bringing all the data into memory requires at least \(\Omega(N/B)\) block reads.

Sequential scan pseudocode:

~~~text
sumArray(A):
    total = 0

    for i from 0 to length(A) - 1:
        total = total + A[i]

    return total
~~~

If the array is stored contiguously and accessed in order, the hardware can exploit cache lines and prefetching mechanisms. The I/O cost is close to the number of blocks needed, rather than a separate request for each element.

## 7. Random Access Can Cost Nearly \(\Theta(N)\) I/Os

Suppose each access touches an element located in a different block, and that block is not yet in cache or RAM.

Then, \(N\) accesses can cause nearly \(N\) block reads:

\[
Q_{\text{random}}(N)=\Theta(N).
\]

Compared to sequential scanning:

\[
\frac{Q_{\text{random}}}{Q_{\text{scan}}}
\approx B.
\]

If a block contains many elements, the difference can be very large.

For example, an algorithm traversing a linked list where each node lies in a different memory region can trigger many cache line loads. A contiguous array usually utilizes many elements per load.

Not every random access causes a new I/O: cache hits, locality, buffers, and working set size can reduce the number of transfers. The \(\Theta(N)\) bound describes the case where accesses genuinely fall on distinct blocks and are not reused.

## 8. Temporal and Spatial Locality

Two locality principles help systems predict data that is about to be used.

### 8.1. Temporal Locality

If a piece of data has just been accessed, the probability that it will be accessed again in the near future is usually high.

Examples:

- A counter variable updated in every loop iteration.
- The root node of a search tree read in many queries.
- A small lookup table used repeatedly.

Keeping that data in cache can avoid reloading from a slower level.

### 8.2. Spatial Locality

If an address has just been accessed, nearby addresses are often about to be accessed as well.

Examples:

- Traversing consecutive elements in an array.
- Reading each record in a page.
- Processing neighboring cells in a matrix block.

Cache lines or pages load the entire neighboring region to exploit this principle.

An algorithm with good locality usually reduces cache misses and page faults, even when the number of operations remains the same.

## 9. Working Set and Cache Misses

The working set is the set of data that a segment of execution currently needs to use frequently.

If the working set fits in cache or RAM:

- Data can be reused without reading it again from a distant level.
- Cache misses and page faults can be low.
- Runtime is usually more stable.

If the working set is larger than the memory level's capacity:

- Old data may be evicted before being reused.
- The algorithm may continually load and evict blocks.
- Thrashing can occur when accesses exceed the capacity to retain data.

Therefore, the total byte count of all data is not enough to predict performance. One must examine the set of data accessed concurrently and the access order.

## 10. Example: Contiguous Array and Linked List

Suppose we need to traverse \(N\) integers.

**Contiguous array**

- Elements are adjacent to one another.
- One cache line can hold multiple elements.
- The CPU can prefetch subsequent lines.
- Indexed access has simple address calculation cost.

**Linked list**

- Each node contains data and a pointer to the next node.
- Nodes may reside in distant locations.
- The address of the next node is known only after reading the current node.
- It is hard to batch multiple independent read requests and hard to utilize prefetching.

Both structures can traverse \(N\) nodes in \(O(N)\) operations. However, the number of cache lines or pages loaded can differ significantly.

This is a classic example showing that RAM complexity and I/O cost describe two different aspects.

## 11. Buffering and Batching

Buffering groups many small operations into a larger operation.

Instead of writing each record individually, a program can:

1. Accumulate records into a buffer in RAM.
2. When the buffer is full or at flush time, write the entire block.
3. Continue using the buffer for subsequent data.

If each record is much smaller than the transfer block, buffering reduces the number of I/O calls and utilizes bandwidth better.

Batching applies the same idea to multiple requests: grouping them into a batch to reduce startup, context-switching, and request management overhead.

One must distinguish:

- **Buffer:** a temporary memory region holding data before or after I/O.
- **Batch:** a group of multiple operations sent or processed together.
- **Flush:** pushing buffered data down to the next level.
- **Durability:** guaranteeing that data has been written persistently according to the storage system's contract.

Writing data into a process buffer does not necessarily mean the data is stored durably on the device.

## 12. Prefetching and Read-Ahead

Prefetching proactively loads data before the program needs it.

If a program reads sequentially, the system can predict the next block and begin transferring it while the CPU processes the current block.

Example:

~~~text
for each block in input:
    process(block)
    request_prefetch(next_block)
~~~

The goal is to overlap data transfer time with computation time.

Prefetching is useful when:

- The access pattern is predictable.
- The next data is not already in cache.
- There is enough work to perform while waiting.
- Prefetching does not evict other important data from cache.

Incorrect prefetching can waste bandwidth and cache capacity. For hard-to-predict random access, effectiveness can be low.

## 13. Alignment and Block Size

An access can cross a block boundary. In that case, the data to be read may span two blocks instead of one.

Suppose each element occupies \(s\) bytes, and a block contains \(B\) bytes. If data starts at an unaligned position and crosses a boundary, the number of blocks that must be read can increase by one.

Aligning data to cache line or page boundaries can:

- Reduce the number of blocks that must be touched.
- Avoid some extra reads.
- Support vectorization and sequential access.

However, padding for alignment also consumes memory. Design must balance the number of transfers and capacity.

## 14. Data Layout: Array of Structures and Structure of Arrays

Suppose each record has three fields: coordinates \(x,y,z\).

**Array of Structures (AoS)** stores record by record:

~~~text
[x1, y1, z1] [x2, y2, z2] [x3, y3, z3] ...
~~~

**Structure of Arrays (SoA)** stores field by field:

~~~text
x: [x1, x2, x3, ...]
y: [y1, y2, y3, ...]
z: [z1, z2, z3, ...]
~~~

If the algorithm always processes all three fields of each record, AoS may be suitable because the needed data lies close together.

If the algorithm only processes field \(x\) of millions of records, SoA can reduce the amount of data that must be loaded because it does not need to read \(y,z\).

There is no optimal layout for every query. One must choose based on frequent access patterns and actual transfer cost.

## 15. Example: Blocked Matrix Multiplication

Multiplying two square \(n\times n\) matrices has a basic number of multiply-add operations:

\[
\Theta(n^3).
\]

If matrices are stored in row-major order, the algorithm accesses one row sequentially but may access the other matrix by column. Column-wise access can cause many cache misses if the data layout does not match.

One way to improve this is to divide the matrices into tiles (blocks) of size \(t\times t\).

~~~text
for each tile C[i, j]:
    load tile C[i, j]

    for each compatible tile A[i, k]:
        for each compatible tile B[k, j]:
            multiply and accumulate

    write tile C[i, j]
~~~

We choose \(t\) so that the three working tiles \(A,B,C\) can fit in cache simultaneously:

\[
3t^2s\leq M_c,
\]

where:

- \(s\) is the number of bytes per element.
- \(M_c\) is the cache capacity dedicated to the working set, in bytes.

It follows that the tile size can be chosen near:

\[
t=O\left(\sqrt{M_c/s}\right).
\]

When tiles are reused many times before being evicted, data transferred from RAM into cache drops significantly compared to access patterns lacking locality.

In the ideal I/O model with \(M\) elements held in memory and blocks of \(B\) elements, classical blocked matrix multiplication has an I/O bound of the form:

\[
O\left(\frac{n^3}{B\sqrt M}+\frac{n^2}{B}\right),
\]

under the standard assumptions of the I/O model, especially \(M=\Omega(B^2)\), with matrices stored in a suitable block layout and the working set of tiles kept in memory. This formula describes block transfer cost; the number of arithmetic operations remains \(\Theta(n^3)\).

## 16. External Merge Sort

When the data to be sorted is larger than RAM, the entire array cannot be loaded into internal memory.

External merge sort solves this in multiple passes:

1. Read a chunk that fits in RAM.
2. Sort that chunk in RAM.
3. Write the sorted chunk as a run on external storage.
4. Repeat until all data is processed.
5. Merge multiple sorted runs into larger runs.
6. Continue merging until one run remains.

If RAM holds \(M\) elements, a block has \(B\) elements, and \(M\) is large enough to hold the input buffers plus an output buffer (usually assuming \(M\geq2B\)), an initial run-generation pass processes chunks of size \(M\). The number of initial runs is approximately:

\[
R=\left\lceil\frac NM\right\rceil.
\]

When merging, we can keep one input buffer for each run and one output buffer. The number of runs that can be merged simultaneously is typically on the order of:

\[
\Theta(M/B),
\]

after reserving space for buffers and control structures.

The number of merge passes is approximately:

\[
\left\lceil\log_{M/B}(N/B)\right\rceil.
\]

Each pass reads and writes all data, so the external-memory comparison sort I/O bound has the form:

\[
\boxed{
\Theta\left(
\frac NB
\left(1+\log_{M/B}\frac NB\right)
\right)
}
\]

in the standard external-memory model when \(N\) is larger than RAM.

Compared to reading/writing individual elements separately, the algorithm utilizes each transfer to process an entire block.

## 17. B-trees and Indexed Access

A B-tree is a multi-way search tree structure designed so that each node can occupy one block or one page.

If each node can hold \(\Theta(B)\) keys and pointers, the large branching factor keeps the tree height small.

With \(N\) keys, the height is typically on the order of:

\[
\Theta(\log_B N).
\]

A search operation traverses a sequence of nodes along a path from the root to a leaf. If each node resides in a separate block, the number of I/Os for a search is:

\[
O(\log_B N).
\]

B-trees are well suited for databases and file systems because reading one page brings in many keys that can be used to direct the query.

If an ordinary binary tree were used on externally stored data, a search path could require \(O(\log_2 N)\) block reads. A B-tree reduces the number of levels that must be accessed by increasing the branching factor at each node.

## 18. Page Faults and Virtual Memory

The operating system maps a process's virtual address space to physical memory pages.

When a process accesses a page not yet in RAM, a page fault may occur. The operating system handles this event; if the page resides in swap storage or a memory-mapped file, loading the page may require slow I/O.

One must distinguish:

- A page fault is not always a program error.
- A page fault can be handled quickly if the page is already in RAM but not yet mapped in the page table.
- A page fault requiring reading data from a storage device can be very time-consuming.
- Accesses exceeding the working set can generate many consecutive page faults.

A program scanning data sequentially usually produces a predictable page access pattern. A program jumping randomly across millions of pages can put heavy pressure on virtual memory.

## 19. Synchronous and Asynchronous Read/Write

In synchronous I/O, the execution thread usually waits for the operation to complete before continuing to use the result.

In asynchronous I/O, the program submits a request and continues doing other work. When data is ready, the program receives a notification or checks completion status.

Asynchrony is useful when it is possible to overlap:

- The CPU processing a block that has been read.
- The device reading the next block.
- A pending write request while the program prepares another buffer.

However, asynchrony does not by itself reduce the total number of bytes that must be transferred. It mainly improves overlap and device utilization.

To be effective, the program needs enough independent work, proper buffer management, and to avoid submitting too many requests that overload memory or queues.

## 20. Parallel I/O and Throughput Limits

A system may have multiple devices, multiple channels, or multiple I/O requests active simultaneously.

If requests are independent, executing in parallel can reduce overall waiting time. However, speed does not increase indefinitely because of limits:

- Bus or interconnect bandwidth.
- Queue count and device processing capability.
- RAM bandwidth.
- CPU capacity to process data.
- Lock contention and scheduling overhead.
- Dependencies between requests.

If every request depends on the result of the previous request, increasing the number of threads does not necessarily improve throughput.

One must distinguish total I/O count from completion time when I/O runs in parallel. Total work can remain unchanged even when wall-clock time decreases.

## 21. I/O Lower Bounds

If an algorithm must read every element in a dataset of \(N\) elements, and each I/O transfers only \(B\) elements, then the minimum number of reads is:

\[
\Omega(N/B).
\]

This is a lower bound due to the amount of input information that must be brought into memory.

If the algorithm must output \(N\) elements, the number of writes is also at least:

\[
\Omega(N/B).
\]

A sequential scan algorithm has bound \(\Theta(N/B)\), so it achieves I/O optimality for tasks that only need to read or write all data once.

For more complex problems such as sorting, table joins, or matrix multiplication, I/O lower bounds depend on problem structure and memory model. One cannot apply the sequential scan bound to all algorithms.

## 22. Distinguishing I/O Count and Byte Count

The number of I/Os and the total bytes transferred are related quantities, not identical ones.

For example:

- One request reading 1 MB.
- One thousand requests, each reading 1 KB.

The total data is 1 MB in both cases, but the second case may incur many more request startups.

We should record:

\[
Q=\text{number of block transfers or I/O requests}
\]

and:

\[
V=\text{total bytes transferred}.
\]

If each transfer moves exactly \(B\) bytes with no waste, \(V\) is approximately \(QB\). However, in practice, alignment, partially filled final blocks, read-ahead, and read-modify-write can cause total physical bytes to differ from the application's useful bytes.

## 23. Measuring I/O Cost

When measuring algorithms, one should not record only total runtime. One should also collect:

- Total bytes read and written.
- Number of read/write requests.
- Cache misses or cache-line misses if tools support it.
- Page fault count.
- I/O wait time.
- Throughput in MB/s or GB/s.
- Average latency and high percentiles such as p95, p99.
- Cache hit rate.
- Number of times the same block is re-read.
- Peak memory and working set size.

CPU time should be separated from device wait time if the measurement environment allows.

For experiments to be meaningful:

1. Use the same data and the same system conditions when comparing.
2. Determine whether data is already in cache or not.
3. Distinguish cold-cache and warm-cache.
4. Repeat multiple times and report the distribution, not just a single run.
5. Keep block size and buffer configuration constant.
6. Specify the storage device, operating system, and data format.
7. Measure both useful bytes and physical data volume transferred when possible.

A measurement on data already residing in the page cache may not reflect the cost of reading from SSD or HDD.

## 24. Process for Designing Locality-Friendly Algorithms

When an algorithm is I/O-bound, one can follow this process:

1. Identify which level the data resides in and which level is the bottleneck.
2. Estimate block size \(B\), memory capacity \(M\), and total data \(N\).
3. Identify the access pattern: sequential, strided, or random.
4. Check whether the working set fits in cache or RAM.
5. Find repeated reads of the same data.
6. Reorder processing to increase temporal and spatial locality.
7. Consider contiguous storage or switching between AoS/SoA.
8. Group small reads/writes using buffering and batching.
9. Use prefetching when the access pattern is predictable.
10. Divide the problem into blocks or tiles that fit in memory.
11. For data larger than RAM, consider external-memory algorithms.
12. Measure I/O count, byte count, cache misses, and page faults.
13. Verify whether I/O optimizations increase memory usage or alter correctness.

It is not always necessary to change the algorithm. Sometimes simply changing data layout or loop order significantly reduces the amount of data that must be transferred.

## 25. Common Mistakes

- **Counting only CPU operations.** An algorithm with few computations can still be slow due to waiting for I/O.
- **Equating latency with bandwidth.** Small requests are sensitive to latency; large streams are usually sensitive to bandwidth.
- **Assuming each element is one I/O.** A block can carry many elements.
- **Assuming sequential and random access have the same cost.** They can produce very different numbers of block transfers.
- **Ignoring caches and page cache.** Data already in a closer level may not need to be read from the device.
- **Claiming buffering reduces useful bytes.** Buffering mainly coalesces requests and improves transfer efficiency.
- **Treating prefetching as always beneficial.** Loading the wrong data can waste bandwidth and evict useful data from cache.
- **Reporting only total time.** One needs to measure bytes, request count, cache misses, and wait time as well.
- **Confusing I/O count with byte count.** One large request and many small requests have different costs.
- **Using the RAM model to conclude external-memory performance.** An I/O model is needed when data exceeds RAM capacity.
- **Assuming parallel I/O always scales linearly.** Bandwidth, devices, and data dependencies limit parallelism.
- **Ignoring durability write cost.** Writing to a buffer does not guarantee completion of writes to the device.

## 26. Self-Check

### Question 1

If each block contains \(B\) elements, how many I/Os are required to sequentially read \(N\) elements?

**Answer:**

\[
\left\lceil\frac NB\right\rceil
\]

and of order \(\Theta(N/B)\).

### Question 2

Why can random access cost nearly \(N\) I/Os while sequential scanning needs only about \(N/B\)?

**Answer:** Sequential scanning utilizes each block for many neighboring elements. Random access can touch a new block on every access, failing to exploit neighboring data.

### Question 3

What are the two basic types of locality?

**Answer:** Temporal locality is the likelihood that recently used data will be used again soon; spatial locality is the likelihood that data at addresses near a recently accessed region will soon be used.

### Question 4

In the external-memory model, what do \(M\) and \(B\) denote?

**Answer:** \(M\) is internal memory capacity measured in elements; \(B\) is the number of elements transferred in one block between internal and external memory.

### Question 5

Why does external merge sort merge multiple runs simultaneously?

**Answer:** Reading one block from each run and writing one output block utilizes RAM to process many elements per I/O, reducing the number of full-data read/write passes.

### Question 6

How do buffering and asynchronous I/O differ?

**Answer:** Buffering groups small data or operations into larger chunks; asynchronous I/O allows the program to continue working while I/O requests are pending. The two techniques can be combined but address two different aspects.

## Conclusion

I/O cost arises when data moves between memory hierarchy levels with different latencies, bandwidths, and capacities. In the external-memory model, if each block contains \(B\) elements, sequentially scanning \(N\) elements requires \(\Theta(N/B)\) transfers, whereas random access can require nearly \(\Theta(N)\). Temporal and spatial locality, contiguous data layout, buffering, batching, prefetching, and blocked processing help utilize loaded data. Algorithms such as tiled matrix multiplication, external merge sort, and B-trees are designed to reduce block transfers. When evaluating performance, one must measure operation counts, I/O counts, total bytes, latency, bandwidth, cache misses, and page faults; looking only at CPU operation counts misses a critical part of algorithm cost.
