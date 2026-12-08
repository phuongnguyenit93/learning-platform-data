# External-Memory Data

## Hierarchy of Registers, Cache, RAM, and Storage Devices

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we learn how to organize data using arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Each structure has its own invariants, operations, and complexity. As data size grows, actual cost also depends on where the data resides: in CPU registers, CPU cache, RAM, or storage devices.

Accessing an element in an array can be very fast if the element is currently in CPU cache, slower if it must be fetched from RAM, and much slower if the operating system has to read data from an SSD or HDD. Therefore, two algorithms with the same asymptotic complexity can still have very different running times. Understanding the memory hierarchy helps us choose data structures, organize access patterns, and analyze costs appropriate to real-world scale.

## 1. Why Do Computers Need a Memory Hierarchy?

No single type of memory simultaneously has very large capacity, very high speed, and low cost. Memory closer to the CPU is generally faster, but has smaller capacity and higher cost per bit. High-capacity storage such as SSDs or HDDs is cheaper per bit, but has much higher access latency.

Computers combine multiple tiers so that the data the CPU needs frequently has a chance to reside in a faster tier. Systems rely on two forms of **locality**:

- **Temporal locality:** if a piece of data was just accessed, the program is likely to access that same data again in the near future. Examples: a loop counter variable, the root node of a tree, or a lookup table used repeatedly.
- **Spatial locality:** if an address was just accessed, the program is likely to access nearby addresses. Examples: traversing consecutive elements in an array or reading a file sequentially.

Hardware and the operating system exploit these properties to bring data in blocks into faster tiers. A program can run much faster if it accesses data in an orderly way and reuses data that has already been loaded.

```mermaid
flowchart TD
    A[CPU Registers] --> B[L1 Cache]
    B --> C[L2 Cache]
    C --> D[L3 Cache / LLC]
    D --> E[RAM - DRAM]
    E --> F[SSD / HDD]
    A --- G[Small capacity, very fast]
    F --- H[Large capacity, high latency]
```

The diagram is a high-level conceptual model. Some CPUs have no L3, have multiple cache clusters, or use different cache organizations. RAM is also used by the operating system as a file buffer (page cache), but the page cache is a way of using RAM rather than a separate type of memory chip.

## 2. Tiers in the Memory Hierarchy

| Tier | Role and characteristics | Common access unit |
|---|---|---|
| CPU registers | Located inside the processing core, holding operands and results operated on by CPU instructions; very small capacity and very high speed | One or a few registers per machine instruction |
| L1 cache | Small, very fast cache, typically split into instruction cache and data cache | Cache line, commonly 64 bytes on many modern CPUs |
| L2 cache | Larger and slower than L1; typically private per core or core cluster | Cache line |
| L3 cache / LLC | Last-level cache, typically larger and potentially shared across multiple cores | Cache line |
| RAM (DRAM) | Primary working memory of programs; larger capacity than cache with higher latency | Byte-addressable, though hardware transfers data in bursts and memory rows |
| SSD | Non-volatile storage when powered off; block-accessed, with no moving mechanical parts | Flash pages and internal erase blocks; the OS typically reads/writes in blocks or data extents |
| HDD | Magnetic storage, large capacity; random access incurs mechanical positioning overhead | Sectors and contiguous regions on disk |

Latency numbers vary by CPU, memory, device, system load, and access pattern. The following table only shows typical orders of magnitude to illustrate the gap between tiers, not a performance guarantee for any specific machine.

| Tier | Approximate reference latency |
|---|---:|
| L1 cache | A few CPU cycles, typically around 1 ns |
| L2 cache | A few to over a dozen cycles, typically a few ns |
| L3 / LLC | Tens of cycles, typically around 10–40 ns |
| DRAM access | Typically around 50–120 ns |
| SSD | Typically a few to tens or over 100 µs depending on device type and load |
| HDD | Typically a few ms to over 10 ms for random access |

Latency is the wait time for a specific request; **bandwidth** is the amount of data transferred per unit of time. A device can have high latency yet good sequential bandwidth when transferring large blocks. Performance analysis needs to consider both metrics.

## 3. CPU Registers

Registers are small storage locations right inside the processor. Machine instructions typically read operands from registers, perform an operation, and write the result back to a register. A CPU has groups of registers such as general-purpose registers, index registers, program counter, status registers, and vector registers used for operations on multiple values at once.

Compilers try to keep frequently used variables in registers. If a function needs more live variables at the same time than the number of registers that can be allocated, some values must be moved to memory in a process called **register spilling**. Thus, how a program is written affects optimization opportunities, though one should not assume each source-code variable corresponds to a fixed register.

Registers are also not synonymous with the program stack. The stack is a region of memory used for function calls, local variables, and temporary data; some values on the stack may be optimized into registers, while many others remain in RAM or cache.

## 4. CPU Cache

### 4.1. Cache Line, Cache Hit, and Cache Miss

The CPU usually does not load a single individual byte from RAM into cache. Hardware transfers a **cache line** containing a contiguous range of addresses. A 64-byte size is common on many modern architectures, though programs should rely on platform characteristics rather than treating this as a universal rule.

- **Cache hit:** the needed data is already present in the cache level being checked, so the CPU retrieves the data without waiting on a lower level.
- **Cache miss:** the data is not present at that level; the system must look in lower levels and may need to load the entire cache line.
- **Miss penalty:** the extra time required to fetch data from a lower level.

A miss at L1 does not necessarily have to go to RAM: the data may be in L2 or L3. Only when it is not found in the appropriate cache levels does the request need to go to DRAM. Similarly, a cache miss does not mean an SSD read; storage devices are involved only when the data is not yet in main memory and the OS must load it into RAM.

### 4.2. Cache Organization and Policies

A cache is divided into sets, with each set containing a number of lines (ways). A memory address maps to a particular set; if multiple addresses compete for the same set, the cache must choose a line to replace. A cache can be direct-mapped, set-associative, or fully associative. Modern CPUs typically use set-associative organization across multiple levels.

When space is needed for a new line, the cache applies a replacement policy. LRU (least recently used) is a common idea, though hardware typically uses variants or approximations to reduce cost. Programs should not rely on a specific replacement policy if the architecture does not guarantee it.

Caches also have to handle data writes. With **write-through**, written data is forwarded down to lower levels according to system policy. With **write-back**, the cache can hold modified lines and only write them down to lower levels when the line is evicted or synchronization is required. Write-back reduces write traffic but requires tracking dirty lines.

In multi-core systems, multiple cores may hold copies of the same cache line. **Cache coherence** mechanisms coordinate these copies so cores observe a write order consistent with the architecture's memory consistency model. Concurrent programming still requires proper synchronization; cache coherence does not replace mutexes, atomics, or language memory rules.

### 4.3. Examples of Locality

Arrays usually have good spatial locality because consecutive elements lie near one another. When the CPU loads a cache line, several subsequent elements may already be ready for the loop.

```cpp
#include <cstdint>
#include <vector>

std::uint64_t sum(const std::vector<std::uint64_t>& values) {
    std::uint64_t total = 0;
    for (std::uint64_t value : values) {
        total += value;
    }
    return total;
}
```

The loop reads elements sequentially. Conversely, a linked list typically stores each node at a separate location; reaching the next node requires reading the pointer in the current node. These accesses can fall in different cache lines, causing the CPU to stall on many cache misses and making the next address hard to predict.

That does not make linked lists always inferior to arrays. A list can be appropriate when inserting or deleting a node to which you already hold a pointer and indexed access is not needed. However, when traversing all of a large dataset, the cost of node allocations, pointers, and cache misses can outweigh the advantage of O(1) operations at a known position.

## 5. RAM: Main Memory

RAM (Random Access Memory) is the main working area for programs. Common RAM in modern computers uses DRAM, storing bits as electrical charges that need periodic refreshing. RAM is volatile: when power is lost, its contents are normally not retained.

The CPU and memory controller access DRAM across channels, ranks, and banks. DRAM organizes data into rows and columns; if accesses make good use of an already-open row, the system can reduce part of the access cost. Scattered accesses across many regions can increase latency. Consequently, for the same amount of data, layout and access order still affect performance.

RAM has much higher bandwidth than storage devices, but its latency is still higher than CPU cache. RAM capacity limits how much data can be kept resident in main memory. If the active working dataset is larger than available RAM, the OS may have to move memory pages between RAM and storage; when that happens, latency can spike sharply.

On multi-socket machines or NUMA systems, RAM access time can depend on which node holds the memory. A core accessing RAM attached to another socket may take longer than accessing local memory. High-performance programs need to consider thread placement and memory allocation placement, whereas ordinary applications can leave management to the OS and runtime.

## 6. SSDs, HDDs, and Persistent Storage

### 6.1. SSD

SSDs typically use NAND flash memory. Data is read and written in pages, while erasure happens in blocks consisting of many pages. The SSD controller and flash translation layer (FTL) map logical addresses seen by the OS to physical locations. The device also manages wear leveling, garbage collection, and error correction.

Because flash pages cannot be overwritten arbitrarily like a RAM cell, small updates can trigger writing new data and garbage-collecting old blocks. This causes **write amplification**: the actual amount of data written to flash can be larger than what the application requested. SSDs have much lower random-access latency than HDDs, yet RAM is still substantially faster.

### 6.2. HDD

HDDs store data on spinning magnetic platters. The read/write head must move to the right track and wait for the sector to pass beneath it. Random access incurs both seek time and rotational latency; thus, a sequence of small scattered requests can be much slower than sequentially reading a contiguous region.

Sequential reads of large blocks help an HDD sustain better bandwidth because the head can continue across nearby sectors. With HDDs, batching small operations into large ones and ordering requests by location can improve performance significantly.

### 6.3. Persistent Storage and Buffering

SSDs and HDDs retain data after power-off, but application data may still be sitting in the OS cache or the device write cache. A write call returning success does not always mean the data has been durably written to the storage medium. When crash durability is required, applications must use an appropriate synchronization API such as `fsync` or the platform equivalent, while following the write protocol of the filesystem and device.

## 7. Virtual Memory, Paging, and Page Cache

### 7.1. Virtual Addresses and Memory Pages

Processes usually work with **virtual addresses**. Memory management hardware (MMU) and page tables map virtual addresses to physical addresses. Memory is divided into pages; a 4 KiB page size is common on many systems, though larger pages and other sizes can exist depending on architecture or configuration.

When a process accesses a page that is not validly mapped or not present in RAM under its current state, the CPU may raise a **page fault** for the OS to handle. A page fault does not necessarily mean a disk read: in some cases the OS only needs to update a mapping or allocate a new page. If the data must be loaded from a storage device, that is a major (I/O-bound) page fault and is typically much more expensive.

If the system runs low on RAM, infrequently used pages may be pushed out to swap space or evicted if they can be reloaded from a file. When a program repeatedly accesses pages that were evicted and then needs them again, the system can enter **thrashing**: most of the time is spent moving pages rather than doing useful work.

### 7.2. Page Cache and File I/O

The operating system typically uses part of RAM as a **page cache** to hold pages of file contents that have been read or written. When an application reads the same file region again, the OS can serve it from RAM without reading the SSD/HDD again. File writes can also be buffered in RAM before being flushed to the device.

There are two common ways to work with files:

- **Buffered I/O:** the application calls read/write APIs; libraries or the OS may use buffers to batch small operations into larger ones.
- **Memory-mapped I/O (`mmap` on Unix-like systems):** maps a region of a file into the virtual address space. The application reads/writes as if operating on memory; the OS loads pages on demand and manages writeback according to platform rules.

Memory mapping is convenient for accessing data regions and sharing data between processes, but it does not eliminate the cost of page faults, I/O, synchronization, or handling truncated files. For large datasets, programs still must control traversal order, working set size, and write durability.

## 8. The External-Memory I/O Model

When data is larger than RAM, analyzing only the number of CPU comparisons or arithmetic operations is not enough. We must count the number of data block transfers between main memory and storage devices. The I/O model (also called the external-memory model or DAM model) uses these parameters:

- `N`: number of elements in the dataset.
- `M`: number of elements that fit in the RAM allocated to the algorithm.
- `B`: number of elements transferred in one I/O block.

One I/O reads or writes a block of `B` elements. The model's assumptions simplify many characteristics of real devices, but are useful for comparing algorithms when block transfer costs far exceed in-RAM computation costs.

### 8.1. Sequential Scan

Reading all `N` elements in order takes approximately:

\[
\Theta\left(\frac{N}{B}\right)
\]

I/Os, ignoring rounding at the last block. Sequential reading exploits spatial locality and enables the storage device to transfer data in large blocks. If each element is requested with a separate random read, the number of I/Os can rise toward `N`.

### 8.2. External Sorting

If `N` elements do not fit in RAM, a sorting algorithm can split the data into memory-sized runs, sort each run, and write it to temporary files. Then, the algorithm merges multiple sorted runs block by block. In the standard I/O model, the I/O count of external sorting is of order:

\[
\Theta\left(\frac{N}{B}\log_{M/B}\frac{N}{B}\right)
\]

assuming `M` and `B` are large enough to perform the merge passes. This approach reduces random accesses by using RAM as buffers for sequential read and write streams.

### 8.3. Searching and B-trees

An ordinary binary search tree may have height `O(log N)`, but if each node sits at a separate location on disk, each step down can cause a random I/O. B-trees and B+-trees increase each node's branching factor so that a node holds many keys and pointers, usually sized to fit one page block or a few blocks.

With a branching factor roughly proportional to `B`, tree height can be around `O(log_B N)`, so searching requires substantially fewer block reads than a scattered binary tree. B+-trees typically keep records or record pointers at the leaves and link leaf nodes in order, supporting efficient range queries.

## 9. Implications for Choosing Data Structures

No single structure is optimal for every memory tier. You must consider whether data fits in RAM, which operations occur frequently, whether random access is needed, and how data is stored in blocks.

| Structure / layout | When working primarily in RAM | When data exceeds RAM or resides on disk |
|---|---|---|
| Contiguous array | O(1) indexed access, sequential traversal has good locality | Sequential scans are efficient; binary search can cause many block reads without suitable index organization |
| Linked list | O(1) insert/delete given the node, but traversal involves pointer chasing and poor locality | Each step may require a separate I/O; generally unsuitable as a primary on-disk index structure |
| Hash table | O(1) average lookup in the RAM model; accesses can be scattered | External-memory hashing needs to group records into buckets or use partitioning to reduce random I/O |
| Binary search tree | Can be efficient if balanced and data fits in RAM | Small nodes, many levels; can incur many I/Os when each node sits on a separate page |
| B-tree / B+-tree | Can be used for large indexes; nodes hold many keys | Matches storage pages, reduces height and block reads; supports range queries |
| Array-backed heap | Maintains a priority queue with contiguous layout and relatively good locality | External-memory heaps require buffers or specialized structures to reduce block reads/writes |
| CSR-format graph | Adjacency lists stored contiguously, favorable for edge traversal | Can scan by region and compress neighbor IDs; scattered vertex accesses still need partitioning or indexing |

Some concrete examples:

- **Dataset fitting in RAM:** dynamic arrays or vectors are often a good choice for sequential data because they save auxiliary memory and utilize cache well. Hash tables are suitable when fast key lookup is needed and extra memory is acceptable.
- **Database indexes:** B+-trees are often suitable because each node holds many keys, reducing the number of pages that must be read; linked leaves aid range queries.
- **Posting lists by keyword:** document IDs can be sorted and delta-encoded to reduce size; independent blocks and restart points allow accessing a slice without decoding from the beginning.
- **Large graphs:** CSR representation groups a vertex's edges into a contiguous region. When all edges need to be traversed, this layout generally utilizes I/O better than a linked list of scattered nodes.
- **Data larger than RAM:** external sorting or streaming processing can be better than loading the entire dataset into an in-RAM structure and letting the OS page continuously.

## 10. Optimizing Block-Based Access

### 10.1. Batch Processing

If a program must read many records, consider reading a block into a buffer and processing it before fetching the next block. This reduces the number of small I/O calls and utilizes sequential bandwidth. Block size should balance RAM capacity, buffer overhead, page size, and device characteristics.

### 10.2. Blocking / Tiling

For computations on matrices or multidimensional arrays, traversing an entire large region can evict data from cache before it is reused. Splitting data into cache-sized blocks allows nearby data to be reused many times before moving to another block.

For example, matrix multiplication by tiles can keep portions of rows and columns in cache to perform many multiply-add operations before loading new data. Optimal tile size depends on cache size, data types, thread count, and compiler vectorization; there is no single size that is right for every machine.

### 10.3. Prefetching and Concurrency

CPUs can predict subsequent accesses and prefetch cache lines. Sequential reads help hardware predict better; pointer chasing dependent on recently read data makes prefetching harder. For storage I/O, the OS and device can also reorder or coalesce requests, though issuing too many concurrent random requests can increase contention and memory consumption.

## 11. Measuring Performance Properly

When comparing two data structures, measure the exact workload pattern the application actually encounters:

1. Identify whether data lives in L1/L2/L3, RAM, page cache, or must be read from storage. Dataset size and how the benchmark runs can change which tier is used.
2. Separate sequential access from random access. The two access patterns can have vastly different bandwidth and latency.
3. Measure both cold/first runs and repeated runs. The first run may have to load data; subsequent runs may be served from cache or page cache.
4. Record latency, throughput, cache misses, page faults, and I/O volume if platform tools support them.
5. Use representative datasets, run multiple iterations, and avoid letting background tasks or uncontrolled cache state skew conclusions.
6. Account for auxiliary memory overhead, allocation, fragmentation, and updates; do not measure isolated lookups alone.

A benchmark that runs fast when data is already in RAM does not prove that the structure suits a dataset larger than RAM. Conversely, a cold-disk benchmark does not reflect cases where hot data regularly sits in the page cache. Simulate the real deployment environment accurately.

## 12. Common Misconceptions

- **Assuming O(1) is always fast:** O(1) describes growth rate with respect to input size in an analytical model, not low cache-miss or I/O counts. An O(1) lookup into a hash table can cause costly random accesses.
- **Equating CPU cache with page cache:** CPU cache is managed by hardware in cache lines; the page cache is managed by the OS in RAM to buffer file contents.
- **Assuming a cache miss always reads RAM:** an L1 miss can be satisfied from L2 or L3.
- **Assuming a page fault always reads disk:** many page faults are resolved without storage I/O.
- **Confusing latency with bandwidth:** reading a small random block and reading a large sequential region have different performance characteristics.
- **Treating SSDs as fast as RAM:** SSDs are faster than HDDs for many access patterns, yet remain orders of magnitude slower than RAM and have their own write rules.
- **Counting only arithmetic operations:** for datasets larger than RAM, the number of block transfers can dominate runtime.
- **Assuming every machine has the same cache line or cache hierarchy:** hardware characteristics vary by architecture; use platform information when doing deep optimization.

## 13. Workflow for Choosing a Structure and Storage Layout

When designing a data structure for a large dataset, answer these questions in order:

1. Does the dataset fit in available RAM? If not, design for external-memory or streaming processing.
2. Is the dominant operation sequential traversal, key lookup, range search, insertion/deletion, or in-place update?
3. Can data be laid out contiguously or grouped into pages/blocks to exploit locality?
4. Are random accesses frequent? If so, suitable indexes, checkpoints, B-trees, or partitioning are needed.
5. Does data need to persist across power loss or crashes? If so, define clearly when synchronization to the device occurs.
6. Do auxiliary memory overhead, I/O counts, and latency meet goals? Verify with representative benchmarks.

The memory hierarchy explains why a data structure is not just an abstract set of operations. Element layout determines locality; locality affects cache hits and I/O counts; and I/O counts can determine scalability when data exceeds RAM. A good design preserves the structure's invariants while organizing access to match the memory tiers the data actually uses.
