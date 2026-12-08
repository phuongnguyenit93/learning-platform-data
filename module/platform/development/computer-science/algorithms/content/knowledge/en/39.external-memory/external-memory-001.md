# Data Block Model and Read/Write Cost

When a dataset is larger than RAM, an algorithm cannot assume that every element access has the same cost. A comparison in the CPU can be very cheap, whereas bringing data from an SSD/HDD into RAM, writing a dirty page out to the device, or randomly accessing millions of data regions can dominate the running time. Therefore, **external-memory algorithms** (*out-of-core algorithms*) typically analyze the **number of data block transfers** rather than counting only CPU operations.

This lesson belongs to the **External Memory** topic. The focus is on the **data block model and read/write cost**: defining `N`, `M`, `B`; the difference between reading a record and reading a block; sequential reading versus random access; page cache, eviction, write-back/flush; buffered merging; B-trees and external-memory sorting; as well as how to translate block-count analysis into real-world system design.

The Java 17+ program at the end of the lesson simulates a block device, an **LRU** buffer, and merging two sorted runs. It accurately counts **block reads / block writes** in the model, checks correctness using a reference array, and distinguishes **simulated I/O counts** from **actual OS or SSD wall-clock time**.

## 1. Why Is the Standard RAM Model Insufficient?

In the simple **RAM** model, we usually count:

```text
Read a[i]:           O(1)
Write a[i]:          O(1)
Compare two numbers: O(1)
```

This model is very useful when data resides in RAM and access is relatively uniform. However, if a dataset consists of terabytes on disk while RAM has only a few gigabytes, reading `a[i]` can force the system to **load an entire page/block**. A subsequent access to a nearby record can be served from the buffer, whereas an access to a distant location requires another I/O.

In particular, two algorithms that both read N elements can incur vastly different numbers of block transfers:

- **Sequential scan:** reads elements in physical order, utilizing the entire loaded block.
- **Scattered access:** each element lies in a different block and old blocks are evicted from the cache before being reused.

In practice, storage devices also have different latencies, bandwidths, queues, page caches, and write amplification. The **I/O model** intentionally abstracts away those factors to focus on the fundamental question: *How many blocks must the algorithm transfer between fast memory and slow memory?*

## 2. The Two-Level Memory Model (*External-Memory / I/O Model*)

The classical model, commonly associated with **Aggarwal–Vitter**, has two levels:

1. **Internal memory**, of size holding at most `M` data items.
2. **External memory** (disk or SSD), holding the larger dataset.
3. Each I/O operation transfers a **block** of `B` consecutive items between the two levels.
4. The algorithm processes data residing in internal memory and is constrained by capacity `M`.

In simplified notation for fixed-size records:

```text
N = total number of records to process.
M = number of records that fit in RAM allocated to the algorithm.
B = number of records contained in one I/O transfer block.

1 <= B <= M, usually N >> M.
```

In real systems, `B` is typically measured in **bytes per page** (e.g., page size), and M is measured in bytes. When records have variable sizes, "B records per block" is only a simplification for studying algorithms; converting to bytes requires accounting for record sizes and packing.

### 2.1. One I/O Is One Block Transfer

If one block holds 4 integers:

```text
Block 0: [8, 3, 7, 1]
Block 1: [6, 2, 5, 4]
Block 2: [13,11,15,9]
Block 3: [10,16,12,14]
```

reading one element of Block 0 from disk into RAM typically entails **loading all of Block 0** in the model. Once Block 0 is in the buffer, reading the other three elements in the same block **costs no additional block transfers**, provided the block has not been evicted.

Cost is described as:

```text
Q_read  = number of block loads from external memory into internal memory.
Q_write = number of block writes from internal memory out to external memory.

Q_total = Q_read + Q_write.
```

These symbols are **I/O counters**, not time in milliseconds. A block read and a block write can have different actual costs; the basic model still counts them in the same unit of *one block transfer*.

### 2.2. Example: N=16, B=4, M=8

```text
N = 16 records.
B =  4 records / block.
M =  8 records in RAM.

Number of disk blocks: N/B = 4.
Number of block frames in RAM: M/B = 2.
```

Illustration:

```text
DISK                            RAM: at most 2 frames
+-----------+                   +-----------+
| block 0   | -- read -->       | frame A   |
+-----------+                   +-----------+
| block 1   | -- read -->       | frame B   |
+-----------+                   +-----------+
| block 2   |                   When block 2 is needed:
+-----------+                   evict an old frame,
| block 3   |                   possibly writing if dirty.
+-----------+
```

If the program needs block 2 when both frames are full, it must perform a **page replacement** (*eviction*). If the evicted page has been modified and not yet written to disk, a **block write** must occur under a write-back policy.

### 2.3. Counting Blocks Differs from Counting Records and Comparisons

For example, scanning 16 numbers:

```text
16 record accesses
4 block reads (when the data is not yet in cache)
0 block writes if read-only
```

An algorithm can perform thousands of internal computations on already-loaded data without increasing `Q_total`. Conversely, an algorithm that performs only a few computations but continually loads different blocks can be very I/O-expensive.

**Do not equate `Q_total` with the number of Java instructions, the number of accessed elements, or total bytes read from the device when compression, logging, or prefetching is involved.**

## 3. Sequential Scan Cost: `Scan(N)`

If we need to read **all N records**, stored consecutively in blocks of B records, and memory initially holds no data:

```text
Scan(N) = ceil(N/B) block reads.
```

When N is divisible by B:

```text
Scan(N) = N/B.
```

Example:

```text
N=16, B=4
Read a[0],a[1],...,a[15]

Block 0: 1 read.
Block 1: 1 read.
Block 2: 1 read.
Block 3: 1 read.

Q_read=4.
```

I/O complexity:

```text
Theta(1 + N/B)
```

when accounting for the minimum startup cost; for N≥B, this is commonly written **Theta(N/B)**. When the entire input must be read and is not already in RAM, **at least** the blocks containing all required data must be transferred, so scanning is near-optimal in block transfers.

### 3.1. If N Is Not Divisible by B

Example:

```text
N=10, B=4
The blocks hold 4, 4, and 2 useful records.

ceil(10/4)=3 block reads.
```

The last block may contain padding or unused records. One block I/O operation still counts as one full-block transfer in the simple model.

### 3.2. Do Multiple Scans Cost the Same I/O?

Not necessarily. If the entire dataset fits in RAM `N<=M` and is not evicted from cache, a second scan may incur zero block reads. If `N>>M`, each scan pass typically must re-read many blocks and costs nearly `N/B` I/Os, unless another cache layer exists or the system redistributes data.

An algorithm that reads the same data p times has the intuitive bound:

```text
O(p * N/B) block reads
```

when each pass must reload the data. However, this is not an invariant equality: caching and processing order can change the result.

### 3.3. Prefetching and Parallel Scanning

The operating system may detect that a program is scanning sequentially and **prefetch** subsequent blocks. This can reduce wait time and utilize bandwidth, though it does not necessarily reduce the number of data blocks actually transferred below `ceil(N/B)` when all data must be read. Therefore, **block-count I/O cost** and **wall-clock latency** must be reported separately.

## 4. Random Access and Working Sets Exceeding RAM

Reading `a[i]` requires block:

```text
blockId = floor(i / B).
offset  = i mod B.
```

If the corresponding block is already in RAM:

```text
Q_read increases by 0.
```

If not yet present:

```text
Q_read increases by 1.
```

Hence, t positional queries can cost **t block reads** if each query causes a cache miss, even though only t records are used.

### 4.1. Example: 2-Frame Cache and Four Blocks

With `B=4` and a buffer holding **2 blocks**, consider the sequence:

```text
Access record indices:
0, 4, 8, 12, 0, 4, 8, 12.

Corresponding blocks:
0, 1, 2, 3, 0, 1, 2, 3.
```

The **LRU** (*least recently used*) policy keeps the two most recently accessed blocks. Because every time an old block is revisited both frames are occupied by other blocks, all **8 queries miss**:

```text
Q_read=8.
Q_write=0.
LRU evictions=6.
```

Meanwhile, scanning **16 consecutive records** of the same dataset costs only `4 block reads`. This is a **difference in locality**, not just record count.

### 4.2. Spatial and Temporal Locality

**Spatial locality**: accessing nearby records within the same block.

```text
0,1,2,3      => only requires loading block 0 once.
```

**Temporal locality**: re-accessing a recently used block while it is still in cache.

```text
0,2,1,3      => all four indices are in block 0.
```

Data structures that place related elements close together can drastically reduce I/O. Conversely, a linked list whose nodes reside in distant blocks can incur nearly one I/O per traversal step if uncached.

### 4.3. LRU Is a Cache Policy, Not an Optimality Theorem

LRU evicts the block that has gone **unused for the longest time**. It often works well for workloads with temporal locality, but it can suffer *thrashing* when the working set exceeds the number of frames. LRU is not the optimal replacement algorithm for every access sequence. A policy with clairvoyant knowledge of the future can make better decisions, but in practice we cannot assume all future queries are known.

**External-memory algorithm problems** sometimes analyze an optimal I/O schedule in an ideal model rather than requiring LRU specifically. The Java program uses LRU to illustrate precisely the impact of buffer capacity and access order.

## 5. Write Cost: Dirty Pages, Write-Back, Flush

Reading a block to modify one record and then writing it back to disk can require:

```text
1 block read
1 block write.
```

However, if multiple records in **the same block** are modified while the block remains in RAM, the system can **coalesce multiple edits** into **one block write**.

### 5.1. Write-Through and Write-Back

**Write-through** is a policy that writes changes to the lower layer early or immediately upon a write operation per contract. Its advantage is simpler synchronization; its disadvantage is that many small edits can generate many writes.

**Write-back** only marks the block **dirty**, waiting until eviction or flush to write the block out to the device:

```text
cache.set(index,value):
  ensure owning block is in RAM
  change buffered value
  mark page dirty

cache.flush():
  write each dirty page to device
  mark clean
```

In the example, updating four records in **the same block** and then flushing:

```text
4 logical record edits
1 block read
1 block write
```

This is **coalescing**: a single block write carries all four changes. Do not add "four record edits = four block writes" when using write-back.

### 5.2. Dirty Page Eviction

With 2 frames, suppose we sequentially edit one record in blocks 0, 1, 2, and 3, then flush.

```text
Update block 0: load 0, dirty 0.
Update block 1: load 1, dirty 1.

Update block 2:
  evict dirty block 0 -> one write;
  load block 2 -> one read.

Update block 3:
  evict dirty block 1 -> one write;
  load block 3 -> one read.

Flush:
  write dirty blocks 2 and 3.
```

Total:

```text
Q_read = 4
Q_write = 4
evictions = 2
```

It is not a bug if a page is written multiple times across multiple read–modify–evict cycles: a constrained buffer may have to reload and rewrite the same block in a long workload.

### 5.3. Difference Between Partial-Block Update and Bulk Write

If we want to modify **part** of a block without already having a copy of the block in RAM, the page model generally requires **reading the existing block** before modifying it so as not to lose other records in the block. Conversely, if an algorithm constructs an **entirely new output block** from values computed in RAM, it can **write the whole block directly without reading the old output block**.

That is why the external merge in Java does:

```text
Read full input blocks: block reads.
Build complete output block in RAM.
Write full output block: block writes.
```

The output block writer does not need to call `readBlock` to learn old values that it will completely overwrite.

### 5.4. Dirty Buffers Are Not Data Durability

A record updated in RAM is not guaranteed to be **durable across power loss**. Flushing in the Java simulation merely copies data into an array representing the device, rather than providing guarantees equivalent to filesystem `fsync`, FUA, a journal, or persistent drive storage features.

In a real system, one must distinguish:

- Logical value modification.
- Page cache modification.
- Issuing a write command to the device.
- Device write completion.
- Data meeting durability requirements after a crash.

The basic I/O model only **counts block transfers**; it does not by itself prove ACID properties, crash consistency, or transaction safety.

## 6. Two-Way Read and Write Cost Model

We can use the pair:

```text
(Q_read, Q_write)
```

instead of reporting only the sum, to see whether a workload is read-heavy or write-heavy. In the basic two-level model:

```text
Q_total = Q_read + Q_write.
```

If an estimate of practical time is needed, a simple engineering approximation can be used:

```text
Time_IO ≈ Q_read * time_per_read
        + Q_write * time_per_write
```

However, this is **not a universal exact time formula**, because I/O can overlap, execute in parallel, be cached/compressed, batched, or be affected by random access, request size, and bandwidth.

Responsible reporting usually separates:

1. **In-model block transfers** (`Q_read`, `Q_write`).
2. **Byte volume** transferred, approximately `B * recordSize * Q_total` for fixed-size records and full blocks.
3. **Number of seeks / random I/O commands** if relevant to the workload.
4. **CPU time**, including comparisons, internal sorting, and encoding/compression.
5. **Wall-clock time**, measured on a real OS/hardware environment.

**Do not use CPU Big-O time to conclude I/O superiority**, and do not use simulated I/O counts to claim an unmeasured MB/s throughput on real hardware.

## 7. Merging Two Sorted Runs with a Block Buffer

Consider two contiguous sorted runs in an out-of-RAM dataset:

```text
Run A: [1,4,7,10,13,16,19,22]
Run B: [2,3,8,9,14,15,20,21]
```

Suppose each block holds 4 numbers:

```text
Input disk:
  Block 0: [1,4,7,10]
  Block 1: [13,16,19,22]
  Block 2: [2,3,8,9]
  Block 3: [14,15,20,21]
```

To merge the two runs:

- Hold **one input block of Run A**.
- Hold **one input block of Run B**.
- Hold **one output block**.
- Compare the first unused element of each run, pick the smaller, and append it to the output buffer.
- When an input buffer is exhausted, read the next block of that run.
- When the output buffer is full, write the new block to the output device.
- At the end, the output is a single sorted run.

### 7.1. Number of Block Transfers for Two-Run Merge

With total N=16, B=4, assuming each input block is read once and each output block is written once:

```text
Q_read  = 16/4 = 4
Q_write = 16/4 = 4

Q_total = 8 block transfers.
```

Output:

```text
[1,2,3,4,7,8,9,10,13,14,15,16,19,20,21,22]
```

**Important:** This merge requires at least **3 block frames** when keeping one block per input run and one output block. That is **M>=3B** under this layout. It is a **different configuration** from the two-frame LRU cache in section 2: with only `M=2B`, we cannot simultaneously retain three full B-record buffers as shown above.

### 7.2. Proof of Merge Correctness

Invariant after producing p output elements:

```text
Output[0..p-1] consists of the p smallest elements
taken from the two consumed prefixes,
in nondecreasing order.
```

Because each run is already sorted, the smallest untaken element of a run sits at its remaining head position. Taking the minimum of the two run heads yields the smallest element among all unused elements. Induction on p proves that the final output is the correctly sorted union of the two runs, preserving the element multiset.

**Memory** for two input blocks and one output block is `O(B)` records (a constant three blocks). **Number of comparisons** is `O(N)`, while **I/O** is `O(N/B)` reads and `O(N/B)` writes. This is a classic example showing that I/O can be substantially lower than the number of records processed.

### 7.3. Does the Output Need to Re-Read Old Blocks?

No, because the code constructs **an entire output block from scratch** and then calls `writeBlock(blockId,values)` to write directly. If instead we modified individual records of an existing output block using a read-modify-write API, unnecessary reads could occur. **Choosing the right I/O primitive** is part of external-memory algorithm design.

## 8. Multiway Merge and Utilizing M/B Frames

Given many sorted runs, instead of merging two runs at a time, we can merge **F runs simultaneously** if RAM has enough room:

```text
F input buffers: one block of B records each.
1 output buffer: one block of B records.

(F+1)*B <= M.
```

Therefore, in the simple buffer model:

```text
F <= floor(M/B)-1.
```

If M=12B, we can allocate 11 input buffers and 1 output buffer, i.e., merge **11 runs in one pass**. If only 10 runs are needed, not all 11 input buffers have to be used. For M<3B, two-way merging with an output buffer requires a different design or reduced buffer requirements; the multiway formulas below assume **at least three block frames**.

### 8.1. How Much I/O Does One F-Way Merge Pass Cost?

If a total of N records reside across F sorted runs, each record is written to the output exactly once:

```text
Q_read  ≈ ceil(N/B)
Q_write ≈ ceil(N/B)
Q_pass  ≈ 2*ceil(N/B)
```

Ignoring partial trailing blocks and bookkeeping, we write:

```text
Theta(N/B) block transfers per merge pass.
```

The CPU must also select the smallest element among the F run heads, which can use a **priority queue / loser tree** to reduce selection cost to `O(log F)` comparisons per record. That affects **CPU**, without changing the I/O order of a merge pass when input buffers are properly managed.

### 8.2. Why Does a Large Merge Fan-In Reduce the Number of Passes?

If there are R initial runs, each pass merges F runs into one:

```text
R -> ceil(R/F) -> ceil(R/F^2) -> ...
```

Number of merge passes:

```text
ceil(log_F R)
```

for F≥2, with the convention that no pass is needed when R=1. Because each pass scans and rewrites all N elements, **reducing the number of passes** is a primary goal in external-memory sorting.

## 9. External Merge Sort

When `N>>M`, we cannot load the entire dataset into RAM and call `Arrays.sort`. A familiar strategy:

**Phase 1 — Run generation:**

1. Read at most M records from disk.
2. Sort them completely in RAM with a suitable algorithm.
3. Write the sorted run out to external memory.
4. Repeat until all N records are processed.

Number of runs is approximately:

```text
R = ceil(N/M).
```

Run-generation I/O when all input/output resides outside RAM:

```text
Q_read  ≈ N/B
Q_write ≈ N/B
Q_run   ≈ 2N/B.
```

**Phase 2 — Multiway merging:** Keep F input blocks plus one output block in RAM. Each merge pass takes roughly:

```text
Q_mergePass ≈ 2N/B.
```

Approximately `ceil(log_F R)` passes are needed. Total I/O for a straightforward implementation:

```text
Q_sort ≈ 2(N/B) * [1+ceil(log_F ceil(N/M))],
F=floor(M/B)-1, F>=2.
```

This expression omits partial-block overhead, file management, and **eliminating a read/write** in certain pipelined optimizations. It remains a useful high-level design model.

### 9.1. Key Big-O Bounds

In the external-memory model with appropriate assumptions that `M/B` is large enough for multiway merging, comparison-based sorting has the classic I/O bound:

```text
Sort(N) =
  Theta((N/B) *
    (1 + log_{M/B}(N/B)))
```

for the regime N larger than M under standard model conditions (a clamped logarithm can be used to avoid negative values when N<=B). When `N<=M`, the data can be read into RAM, CPU-sorted, and written out using **Theta(1+N/B)** I/O, if the result must be stored in external memory.

Another common notation:

```text
O((N/B) * log_{M/B}(N/B))
```

in the truly external-memory regime, when the logarithm is sufficiently large and asymptotic assumptions apply. **Do not drop the minimum input read/write term** when N is small or data already resides in RAM.

### 9.2. Example with N=1,000,000, B=1,000, M=100,000

```text
N = 1,000,000 records.
B = 1,000 records / block.
M = 100,000 records RAM.

N/B = 1000 disk blocks.
M/B = 100 input/output block frames.
R = ceil(N/M) = 10 sorted runs.
F = floor(M/B)-1 = 99 possible input runs.
```

Only **one merge pass** is needed because `R=10<=F=99`:

```text
Create runs:
  1000 block reads + 1000 block writes = 2000 I/O.

Merge 10 runs:
  1000 block reads + 1000 block writes = 2000 I/O.

TOTAL ≈ 4000 block transfers.
```

This is an **estimate for a specific sorting plan**, not equivalent to 4000 Java statements, and excludes logging, metadata, extra paging, filesystem cache, or practical optimizations like in-place final output.

### 9.3. Why Not Call In-RAM Sort on All N?

If `Arrays.sort` is used on an array of N records when RAM only provides M < N, the program cannot hold the entire array by assumption. The OS may swap/page, but the resulting I/O is uncontrolled compared to an out-of-core strategy with **explicit buffering**. External merge sort guarantees sequential scan patterns and a working set within the M limit.

### 9.4. CPU Time vs. I/O Time of External Sort

Sorting each run in RAM can take `O(M log M)` comparisons, totaling around `O(N log M)`; an F-way merge using a priority queue or loser tree adds `O(N log F)` comparisons per pass, so CPU cost remains significant. Nevertheless, block transfers are structured around sequential passes. One must not call an algorithm "better" solely because of fewer I/Os if CPU, disk write bandwidth, or real parallelism changes the outcome; **multi-objective evaluation** is required.

## 10. B-Trees, B+Trees, and Query I/O Count

An ordinary binary search tree has height `O(log_2 N)`, but if each node resides in a different disk block, a single search can traverse **many blocks**.

**B-trees / B+trees** place multiple related keys and pointers into **each node sized near one page**, yielding a fan-out of roughly Theta(B) in a fixed key/record model. For a balanced tree, the height in blocks is typically:

```text
O(log_B N)
```

or more precisely expressed in terms of the number of keys/entries per node and tree fill factor.

### 10.1. Why Base B Appears

In a binary BST, each node has at most two branches, so path lengths are roughly log base 2 of N.

In a well-packed page-oriented B-tree, one node can point to **many child blocks**. With fan-out F:

```text
level 0: 1 node/page
level 1: F pages
level 2: F^2 pages
...
```

The minimum height needed to cover N keys is around `log_F N`. Since each level may read one page, search cost is `O(log_F N)` I/O, commonly written `O(log_B N)` when F=Theta(B).

**Do not assume** a B-tree search necessarily requires `log_B N` physical I/Os on every query: the root and upper-level nodes may be cached, recent data may already be in RAM, or an index may store only pointers, requiring an extra page read to fetch the record.

### 10.2. Index Access vs. Full Scan

When querying for a key:

- A full scan without an index can cost `Theta(N/B)` I/O.
- A balanced B-tree can cost `O(log_B N)` I/O to search the index, plus I/O to fetch the record if it resides outside the leaf.
- A hash index can approach `O(1)` average I/O for exact-key lookups under good distribution/load-factor assumptions, but does not natively support ordered range queries.
- If a query needs to retrieve **a large fraction of the entire table**, sequential scanning can beat traversing an index and reading scattered pages.

Data structure selection must be based on **access patterns**: point lookup, range scan, append/update, batch processing, or sort/merge.

## 11. Blocked Binary Search and Out-of-RAM Search Trees

Suppose a file is sorted contiguously. Binary search on record positions takes `O(log_2 N)` comparisons. However, if each comparison requires fetching a record from an uncached block, the number of block I/Os can exceed that of a page-designed algorithm.

### 11.1. Why Counting Comparisons Is Not Enough

Two layouts:

```text
A. sorted array on disk:
   check middle of range, then middle of remaining half...
   Positions may fall into different blocks.

B. B-tree with page-sized nodes:
   each page read yields multiple partition keys;
   choose one of many branches immediately while the page is in RAM.
```

Both may use O(log N) CPU comparisons, yet block I/O counts differ. A B-tree organizes search pivots to carry **many keys per block**, reducing the number of levels that must be loaded.

### 11.2. Are There Cases Where Binary Search Is Already Good?

Yes. If the entire array fits in RAM, binary search needs no I/O after the initial load. If the index is small and well-cached, physical cost is very low. The block model is valuable for clarifying the **conditions** that trigger I/O, not for forbidding binary search on files.

## 12. Block-Aware, Cache-Aware, and Cache-Oblivious

A **cache-aware algorithm** knows or uses parameters M and B to pick run size, block buffers, branching factor, and scan strategy.

For example, external merge sort computes from M and B:

```text
runSize ≈ M
fanIn   ≈ floor(M/B)-1.
```

A **cache-oblivious algorithm** does not hardcode M and B in its partitioning logic, yet can achieve good cache-miss bounds in an ideal cache model under suitable assumptions. It often relies on recursive structure and natural locality; simply writing recursive code does not make an algorithm "cache-oblivious," nor does it mean the algorithm avoids using real caches.

Distinguish clearly:

- **Cache-aware:** algorithm actively sizes blocks/buffers.
- **Cache-oblivious:** algorithm is parameter-independent but analyzed for I/O under an ideal cache model.
- **Cache-unfriendly:** scattered accesses lacking locality, even with good CPU complexity.
- **Cache simulation:** like the Java demo code, simulates an LRU mechanism itself; it demonstrates cache behavior rather than performing real I/O.

## 13. Write-Heavy Structures: Why LSM-Trees Are Mentioned

Some storage systems must ingest very many small updates. If every update modifies scattered pages of an on-disk index, frequent random I/O can be expensive. The idea of a **Log-Structured Merge Tree (LSM-tree)** is to accumulate updates in RAM and flush them as large **sorted runs/files**, periodically **merging/compacting** them.

This converts part of the workload from random writes into sequential writes, often improving write throughput in many scenarios. However, compaction may read and rewrite data multiple times, producing **write amplification**. Number of passes, compaction policy, data levels, query amplification, and filters all affect the result.

**Do not equate an LSM with the external merge sort in this lesson:** both share the idea of runs and merging, but their goals and write schedules differ. Analyzing an LSM requires specifying its level/size ratio, buffers, flushes, compaction, and workload; one cannot mechanically apply `2N/B` to an LSM's entire lifecycle.

### 13.1. What Is Write Amplification?

A record may be written multiple times across levels or compaction rounds. A simple ratio:

```text
write amplification =
    bytes actually written by storage engine /
    logical bytes inserted or updated.
```

The actual ratio depends on measurement definition, metadata writes, WAL, compaction, compression, and repeated rewriting of data. In the block model, a workload that repeatedly evicts dirty pages and reloads them also exhibits **more block writes than unique data blocks**.

## 14. Asymmetric Read/Write Cost and Real-World Models

The basic I/O model treats a block read and a block write as one transfer. Yet devices and systems can assign them very different costs:

- HDDs can suffer large **seek/rotation** penalties on random access; sequential reading generally utilizes bandwidth better.
- SSDs eliminate much mechanical seek cost, but random vs. sequential I/O still differs in request size, queue depth, caching, and write amplification.
- The OS page cache layer can serve a logical read entirely from RAM without touching the physical device.
- Write-back often introduces latency at a time later than the logical record edit.
- Systems can use DMA, batching, prefetching, or asynchronous I/O; **total latency does not equal the sequential sum of all requests** when overlap/parallelism occurs.

Therefore, when benchmarking real systems, record:

```text
N, M, B, record size
access sequence
page faults / cache hits
logical reads / writes
physical reads / writes
bytes read / written
latency / throughput
hardware, filesystem, cache state
```

For instance, do not compare "4 block reads" from the simulator with "8 page faults" from the JVM as the same unit when the two systems are measuring different events. The simulator has blocks of B fixed integers; the JVM and OS have their own caches and page sizes.

### 14.1. Data May Be Compressed

If external data is compressed, a physical block can hold a variable number of records. The CPU must decompress before accessing records; I/O efficiency may improve because fewer bytes are transferred, at higher CPU cost. The fixed-size B-record model serves as the analytical baseline, while compressed systems require measuring the extra overhead.

### 14.2. Random Writes Can Become Sequential Writes Below

Caches, filesystems, or storage engines may coalesce and sort dirty pages before writing. Thus, from code issuing random updates, one **cannot assume** the physical device receives as many random writes as logical updates. The block model highlights coalescing opportunities rather than predicting every lower-layer optimization.

## 15. Java 17+: Block Device, LRU Cache, and Merge

The file **`ExternalMemoryBlockCostDemo.java`** contains a **purely in-RAM JVM simulation**, with two logical layers `BlockDevice` and `LruBuffer`. There are no real files, no `FileChannel`, and no actual seek/SSD timing. It intentionally counts **logical block transfers** so the examples have deterministic, easily verifiable stdout.

Components:

- `BlockDevice`: holds the record array, `blockSize`, and `reads`, `writes` counters; only loads/writes **whole blocks**.
- `LruBuffer`: caches up to a fixed number of frames. On a miss, reads a block; on evicting a dirty page, writes the block before removal; `flush()` writes all remaining dirty pages in the cache.
- `RunCursor`: holds one block of a sorted run, calling `readBlock` when the cursor crosses into a new block.
- `mergeTwoSortedRuns`: keeps two input buffers and one output buffer; directly writes each full output block, **without reading old output**.
- `example`: sequential scan, alternating accesses causing thrashing, scattered writes, multiple edits in one block, and merging two runs.
- `randomOracleTests`: **500 cache workloads**, each with **120 record operations** verified against an exact array, totaling 60,000 operations; **300 two-run merges** verified against `Arrays.sort`, including exact block read/write counts.
- `check`: fails immediately if any invariant is violated.

**Simplifying assumptions:** Input is non-empty, record count is divisible by B, blocks hold `int` integers, and the cache is single-threaded without synchronization. Data is copied on block transfers. This is a **block model**, not external sort code using real files. To apply it to large files, replace `BlockDevice` with page reads/writes via `FileChannel` or an appropriate mechanism, handling partial trailing blocks, I/O errors, crash recovery, and durability separately.

### 15.1. Complete Java Code

```java
import java.util.*;

public class ExternalMemoryBlockCostDemo {
    static final class BlockDevice {
        final int[] data;
        final int blockSize;
        long reads, writes;

        BlockDevice(int[] values, int blockSize) {
            Objects.requireNonNull(values);
            if (blockSize <= 0 || values.length == 0
                    || values.length % blockSize != 0) {
                throw new IllegalArgumentException(
                        "Nonempty data size must be divisible by block size");
            }
            data = values.clone();
            this.blockSize = blockSize;
        }

        int blocks() {
            return data.length / blockSize;
        }

        int[] readBlock(int blockId) {
            checkBlock(blockId);
            reads++;
            return Arrays.copyOfRange(data,
                    blockId * blockSize, (blockId + 1) * blockSize);
        }

        void writeBlock(int blockId, int[] block) {
            checkBlock(blockId);
            if (block == null || block.length != blockSize) {
                throw new IllegalArgumentException("Wrong block length");
            }
            System.arraycopy(block, 0,
                    data, blockId * blockSize, blockSize);
            writes++;
        }

        void checkBlock(int blockId) {
            if (blockId < 0 || blockId >= blocks()) {
                throw new IndexOutOfBoundsException(
                        "Block index out of bounds");
            }
        }

        int[] snapshot() {
            return data.clone();
        }
    }

    static final class Page {
        final int[] values;
        boolean dirty;

        Page(int[] values) {
            this.values = values;
        }
    }

    static final class LruBuffer {
        final BlockDevice device;
        final int capacityBlocks;
        final LinkedHashMap<Integer, Page> pages =
                new LinkedHashMap<>(16, 0.75f, true);
        long evictions;

        LruBuffer(BlockDevice device, int capacityBlocks) {
            this.device = Objects.requireNonNull(device);
            if (capacityBlocks < 1) {
                throw new IllegalArgumentException(
                        "Need at least one buffer frame");
            }
            this.capacityBlocks = capacityBlocks;
        }

        Page page(int blockId) {
            Page found = pages.get(blockId);
            if (found != null) return found;
            if (pages.size() == capacityBlocks) {
                Iterator<Map.Entry<Integer, Page>> it =
                        pages.entrySet().iterator();
                Map.Entry<Integer, Page> eldest = it.next();
                if (eldest.getValue().dirty) {
                    device.writeBlock(
                            eldest.getKey(), eldest.getValue().values);
                }
                it.remove();
                evictions++;
            }
            Page loaded = new Page(device.readBlock(blockId));
            pages.put(blockId, loaded);
            return loaded;
        }

        int read(int index) {
            checkIndex(index);
            Page p = page(index / device.blockSize);
            return p.values[index % device.blockSize];
        }

        void set(int index, int value) {
            checkIndex(index);
            Page p = page(index / device.blockSize);
            p.values[index % device.blockSize] = value;
            p.dirty = true;
        }

        void checkIndex(int index) {
            if (index < 0 || index >= device.data.length) {
                throw new IndexOutOfBoundsException(
                        "Record index out of bounds");
            }
        }

        void flush() {
            for (Map.Entry<Integer, Page> entry : pages.entrySet()) {
                if (entry.getValue().dirty) {
                    device.writeBlock(
                            entry.getKey(), entry.getValue().values);
                    entry.getValue().dirty = false;
                }
            }
        }
    }

    static final class RunCursor {
        final BlockDevice disk;
        final int endExclusive;
        int position;
        int loadedBlock = -1;
        int[] buffer;

        RunCursor(BlockDevice disk, int begin, int end) {
            this.disk = disk;
            position = begin;
            endExclusive = end;
        }

        boolean hasNext() {
            return position < endExclusive;
        }

        int peek() {
            if (!hasNext()) throw new NoSuchElementException();
            int blockId = position / disk.blockSize;
            if (blockId != loadedBlock) {
                buffer = disk.readBlock(blockId);
                loadedBlock = blockId;
            }
            return buffer[position % disk.blockSize];
        }

        int take() {
            int result = peek();
            position++;
            return result;
        }
    }

    // Input: two individually sorted contiguous runs.
    // Boundaries must align to B and output has its own device.
    static void mergeTwoSortedRuns(
            BlockDevice source, int split, BlockDevice output) {
        Objects.requireNonNull(source);
        Objects.requireNonNull(output);
        int b = source.blockSize;
        if (output.blockSize != b
                || source.data.length != output.data.length
                || source == output
                || split <= 0 || split >= source.data.length
                || split % b != 0) {
            throw new IllegalArgumentException(
                    "Require aligned independent input/output");
        }
        RunCursor left = new RunCursor(source, 0, split);
        RunCursor right = new RunCursor(
                source, split, source.data.length);
        int[] out = new int[b];
        int used = 0, outBlock = 0, produced = 0;

        while (left.hasNext() || right.hasNext()) {
            int value;
            if (!right.hasNext()
                    || left.hasNext()
                    && left.peek() <= right.peek()) {
                value = left.take();
            } else {
                value = right.take();
            }
            out[used++] = value;
            produced++;
            if (used == b) {
                output.writeBlock(outBlock++, out);
                used = 0;
                out = new int[b];
            }
        }
        if (produced != source.data.length || used != 0) {
            throw new AssertionError("Incomplete merged run");
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static final int[] SAMPLE = {
            8, 3, 7, 1, 6, 2, 5, 4,
            13, 11, 15, 9, 10, 16, 12, 14
    };

    static void example() {
        BlockDevice scanDisk = new BlockDevice(SAMPLE, 4);
        LruBuffer scan = new LruBuffer(scanDisk, 2);
        int sum = 0;
        for (int i = 0; i < SAMPLE.length; i++) {
            sum += scan.read(i);
        }
        check(sum == 136 && scanDisk.reads == 4
                && scanDisk.writes == 0,
                "Sequential scan has one transfer per block");
        System.out.println("Sequential scan: sum=" + sum
                + ", blockReads=" + scanDisk.reads
                + ", blockWrites=" + scanDisk.writes);

        BlockDevice randomDisk = new BlockDevice(SAMPLE, 4);
        LruBuffer random = new LruBuffer(randomDisk, 2);
        int randomSum = 0;
        for (int index : new int[] {0, 4, 8, 12, 0, 4, 8, 12}) {
            randomSum += random.read(index);
        }
        check(randomSum == 74 && randomDisk.reads == 8,
                "Round-robin working set thrashes 2 frames");
        System.out.println("Round-robin reads: sum=" + randomSum
                + ", blockReads=" + randomDisk.reads
                + ", evictions=" + random.evictions);

        BlockDevice writeDisk = new BlockDevice(SAMPLE, 4);
        LruBuffer writeBack = new LruBuffer(writeDisk, 2);
        for (int index : new int[] {0, 4, 8, 12}) {
            writeBack.set(index, writeBack.read(index) + 100);
        }
        writeBack.flush();
        int[] changed = {
                108, 3, 7, 1, 106, 2, 5, 4,
                113, 11, 15, 9, 110, 16, 12, 14
        };
        check(Arrays.equals(writeDisk.snapshot(), changed)
                && writeDisk.reads == 4 && writeDisk.writes == 4
                && writeBack.evictions == 2,
                "Dirty pages require write-back on eviction/flush");
        System.out.println("Write-back: blockReads="
                + writeDisk.reads + ", blockWrites="
                + writeDisk.writes + ", evictions="
                + writeBack.evictions);
        System.out.println("Write-back data: "
                + Arrays.toString(writeDisk.snapshot()));

        BlockDevice localDisk = new BlockDevice(SAMPLE, 4);
        LruBuffer local = new LruBuffer(localDisk, 2);
        for (int i = 0; i < 4; i++) {
            local.set(i, local.read(i) + 1);
        }
        local.flush();
        check(localDisk.reads == 1 && localDisk.writes == 1,
                "Four record writes share one dirty disk block");
        System.out.println("Four edits in one block: blockReads="
                + localDisk.reads + ", blockWrites=" + localDisk.writes);

        int[] runs = {
                1, 4, 7, 10, 13, 16, 19, 22,
                2, 3, 8, 9, 14, 15, 20, 21
        };
        BlockDevice input = new BlockDevice(runs, 4);
        BlockDevice output = new BlockDevice(new int[16], 4);
        mergeTwoSortedRuns(input, 8, output);
        int[] merged = output.snapshot();
        int[] expected = runs.clone();
        Arrays.sort(expected);
        check(Arrays.equals(merged, expected)
                && input.reads == 4 && input.writes == 0
                && output.reads == 0 && output.writes == 4,
                "Two-way merge must read/write each block once");
        System.out.println("Two-run merge: readBlocks=" + input.reads
                + ", writtenBlocks=" + output.writes
                + ", sorted=" + Arrays.toString(merged));
    }

    static void randomOracleTests() {
        SplittableRandom rng = new SplittableRandom(20261110L);
        for (int trial = 0; trial < 500; trial++) {
            int[] seedData = new int[32];
            for (int i = 0; i < seedData.length; i++) {
                seedData[i] = rng.nextInt(-1000, 1001);
            }
            int[] oracle = seedData.clone();
            BlockDevice disk = new BlockDevice(seedData, 4);
            LruBuffer cache = new LruBuffer(disk, 1 + rng.nextInt(4));
            for (int step = 0; step < 120; step++) {
                int index = rng.nextInt(oracle.length);
                if (rng.nextBoolean()) {
                    int value = rng.nextInt(-5000, 5001);
                    cache.set(index, value);
                    oracle[index] = value;
                } else {
                    check(cache.read(index) == oracle[index],
                            "Cache returned stale data");
                }
                if (step % 17 == 0) cache.flush();
            }
            cache.flush();
            check(Arrays.equals(disk.snapshot(), oracle),
                    "Flushed disk differs from independent array");
        }

        for (int trial = 0; trial < 300; trial++) {
            int[] values = new int[16];
            for (int i = 0; i < values.length; i++) {
                values[i] = rng.nextInt(-100, 101);
            }
            Arrays.sort(values, 0, 8);
            Arrays.sort(values, 8, 16);
            BlockDevice input = new BlockDevice(values, 4);
            BlockDevice output = new BlockDevice(new int[16], 4);
            mergeTwoSortedRuns(input, 8, output);
            int[] oracle = values.clone();
            Arrays.sort(oracle);
            check(Arrays.equals(output.snapshot(), oracle),
                    "Random merge mismatches Array.sort");
            check(input.reads == 4 && output.writes == 4
                    && input.writes == 0 && output.reads == 0,
                    "Unexpected transfer count");
        }
        System.out.println(
                "Oracle QA: PASS (500 cached workloads, "
                + "60000 record operations, 300 merges)");
    }

    public static void main(String[] args) {
        example();
        randomOracleTests();
    }
}
```

### 15.2. Running with JDK 17+

Save with the exact filename and run:

```bash
javac ExternalMemoryBlockCostDemo.java
java ExternalMemoryBlockCostDemo
```

**Exact stdout with the program's seed:**

```text
Sequential scan: sum=136, blockReads=4, blockWrites=0
Round-robin reads: sum=74, blockReads=8, evictions=6
Write-back: blockReads=4, blockWrites=4, evictions=2
Write-back data: [108, 3, 7, 1, 106, 2, 5, 4, 113, 11, 15, 9, 110, 16, 12, 14]
Four edits in one block: blockReads=1, blockWrites=1
Two-run merge: readBlocks=4, writtenBlocks=4, sorted=[1, 2, 3, 4, 7, 8, 9, 10, 13, 14, 15, 16, 19, 20, 21, 22]
Oracle QA: PASS (500 cached workloads, 60000 record operations, 300 merges)
```

### 15.3. Explaining the Java Output

**Sequential scan:** Scanning 16 records across four blocks, each block B=4 is read once. The sum 136 confirms the returned data is correct.

**Round-robin reads:** Eight accesses to blocks 0, 1, 2, 3, 0, 1, 2, 3. With an LRU cache holding only two blocks, all accesses miss, resulting in 8 reads and 6 evictions. These evictions are clean, so **no writes occur**.

**Write-back:** Each of the four blocks is modified exactly once. The first two dirty blocks are written on eviction, and the last two dirty blocks are written on flush. Four block reads and four block writes occur, and the final data matches the expected array. Without flushing, the last two pages would remain only in simulated RAM.

**Four edits in one block:** Four read-modify-write operations on the same block incur only one block read and one block write on flush. This demonstrates the benefit of locality and write coalescing.

**Two-run merge:** Two sorted runs totaling 16 elements. The algorithm uses two input buffers and one output buffer, reading each input block once and writing each output block once. The result is sorted identically to `Arrays.sort` over the entire array, totaling 4 reads + 4 writes.

**Oracle QA:** 500 workloads × 120 accesses = **60,000 record operations** checked against an exact reference array, with random cache frame counts from 1 to 4. In addition, 300 randomly generated pairs of sorted runs are merged and compared completely against `Arrays.sort`. Block counts are tested alongside content invariants. These results verify the **simulation code**, not real SSD timing or performance across arbitrary external workloads.

## 16. Proving Cache and I/O Invariants

### 16.1. Invariant: "Every Block in Cache Holds the Latest Logical Content"

For any block b:

- If it is not in the cache, the latest committed version after the last eviction/flush resides in `BlockDevice`.
- If it is in the cache and clean, cache content equals device content.
- If it is in the cache and dirty, the cache holds edits not yet written to the device.
- On dirty eviction, the entire block is written back to the device before removing the page.
- On flush, all remaining dirty pages are written and marked clean.

By induction over `read`, `set`, eviction, and `flush`, every `read(index)` through the cache sees **the latest logical value in the single-threaded operation sequence**. After a successful `flush`, `snapshot()` of the simulated disk matches the oracle array.

**Note:** If a `writeBlock` fails due to a real I/O error, error handling and recovery policies are needed; `BlockDevice` is just an array without device faults. The proof above does not automatically apply when multiple concurrent threads mutate data without synchronization.

### 16.2. Counting Reads in Merge

Each `RunCursor` holds one block at a time. When the cursor position advances to a new block, it calls `readBlock` once. Because the cursor only **advances forward** and never moves backward, each block belonging to that run is read at most once. The two runs cover all N records without overlap and align to block boundaries, so:

```text
Q_read = N/B.
```

The output buffer writes once every B records; total N is divisible by B in the code, so:

```text
Q_write = N/B.
```

Since the two runs are merged correctly without dropping or adding records:

```text
Q_total = 2N/B.
```

This is an **equality for an example designed with full blocks**, not a promise for unaligned files or read/write pipelines with compression or caching.

## 17. Common Mistakes

1. Counting only CPU comparisons when data exceeds RAM.
2. Equating one record read with one block read.
3. Treating every access `a[i]` on disk as having equal cost.
4. Failing to define N, M, B, and **record/byte** units clearly.
5. Taking `N/B` and forgetting to round up when the last block is partial.
6. Assuming data is already in RAM while still counting initial disk loads as guaranteed misses.
7. Assuming re-scanning data always requires N/B I/Os even when all N may remain in cache.
8. Treating random access as having the same locality as sequential scanning.
9. Failing to account for a working set larger than RAM frames.
10. Assuming LRU is always optimal for every access sequence.
11. Confusing a cache hit with a block read.
12. Confusing clean page eviction with a block write.
13. Forgetting to write a dirty page before eviction.
14. Forgetting `flush` and assuming disk data reflects all RAM updates.
15. Counting one write per `set` operation under a write-back mechanism.
16. Failing to coalesce multiple edits within the same block before writing.
17. Overwriting an entire new block while needlessly reading the old output block.
18. Modifying part of a block without preserving unchanged records.
19. Treating a simulated flush as equivalent to a durable `fsync` on SSD.
20. Treating I/O counts as exact wall-clock time.
21. Assuming a block read and block write always have the same real-world latency.
22. Claiming SSDs have no difference between random and sequential I/O.
23. Ignoring write amplification or compaction costs in storage engines.
24. Merging two runs with only one input buffer without managing alternating pages.
25. Allocating two input blocks plus one output block when M<3B.
26. Forgetting each run must be sorted before applying merge logic.
27. Forgetting to write the final partial output block when record count is not divisible by B.
28. Labeling a merge result correct while dropping or duplicating elements with equal keys.
29. Failing to distinguish block transfers from priority queue comparisons.
30. Increasing fan-in while forgetting RAM must hold at least one output buffer.
31. Using `log_F R` when F=1, which is an invalid logarithm base and fails to reduce run count.
32. Calling sorting a million elements outside RAM O(N log N) I/O without analyzing B and M.
33. Omitting the run-generation phase I/O when analyzing external merge sort.
34. Counting a merge pass as N/B reads while forgetting N/B output block writes.
35. Ignoring the difference between an index lookup and reading the record data page.
36. Assuming a B-tree always needs exactly one page read for the entire lookup.
37. Treating binary search on disk as identical to binary search in RAM.
38. Ignoring cached root/index pages when estimating real lookup costs.
39. Labeling code "cache-oblivious" merely because it uses recursion.
40. Treating a benchmark with a warm OS page cache as cold disk I/O cost.
41. Comparing a simulated I/O counter with hardware cache misses as the same unit.
42. Measuring block capacity in bytes while plugging B directly as a fixed record count.
43. Ignoring compression/decompression or serialization costs when moving to a real system.
44. Designing an out-of-core algorithm that first holds all N elements in a RAM array before starting.
45. Failing to test random reads/writes, dirty evictions, flush, and merge against an independent oracle.

## 18. Practice Exercises with Answers

**Exercise 1.** What do N, M, and B represent respectively?

**Answer:** N is the number of input records; M is the RAM capacity allocated to the algorithm; B is the number of records per I/O block in the simplified model.

**Exercise 2.** If N=1000, B=100, how many block reads does a full scan from a cold disk require?

**Answer:** 10.

**Exercise 3.** What if N=1001, B=100?

**Answer:** `ceil(1001/100)=11`.

**Exercise 4.** For N=16, B=4, M=8, how many disk blocks and RAM frames are there?

**Answer:** 4 disk blocks and 2 RAM frames.

**Exercise 5.** Reading indices 0, 1, 2, 3 with B=4 and an empty cache requires how many block reads?

**Answer:** 1, if block 0 is not evicted between reads.

**Exercise 6.** Reading indices 0, 4, 8, 12 with B=4 and a cold 2-frame cache requires how many reads?

**Answer:** 4 block reads.

**Exercise 7.** Repeating the sequence 0, 4, 8, 12 twice on a 2-frame LRU cache requires how many reads?

**Answer:** 8 block reads; 6 evictions.

**Exercise 8.** Does evicting a clean page produce a block write?

**Answer:** No, because the data has not changed relative to the device.

**Exercise 9.** Does evicting a dirty page under write-back produce a write?

**Answer:** Yes, unless another write mechanism has already persisted the changes; the demo model writes before eviction.

**Exercise 10.** Editing four records in the same block and then flushing causes how many block reads/writes?

**Answer:** If the block is initially not in cache, 1 read and 1 write.

**Exercise 11.** Editing one record in each of four blocks with a 2-frame LRU cache, then flushing?

**Answer:** 4 reads, 4 writes, 2 dirty evictions.

**Exercise 12.** Does an algorithm performing 1 million additions on data already in cache require 1 million I/Os?

**Answer:** No. I/O counts block transfers, not internal arithmetic operations.

**Exercise 13.** When does scanning N records have Theta(N/B) I/O?

**Answer:** When all data must be read from external memory and records are stored sequentially in blocks of size B.

**Exercise 14.** Two runs totaling N=16, B=4; how many blocks does one merge pass read?

**Answer:** 4.

**Exercise 15.** For the same merge, if output is written in full blocks, how many block writes are needed?

**Answer:** 4.

**Exercise 16.** How much minimum RAM does a two-run merge buffering one block per input and one output need?

**Answer:** 3B records.

**Exercise 17.** Why can two-way merge achieve O(N/B) I/O despite doing O(N) comparisons?

**Answer:** Because each input block is read only once and each output block is written only once, while comparisons happen in RAM.

**Exercise 18.** With M/B=10 frames and 1 output frame needed, what is the maximum fan-in?

**Answer:** 9 input runs in the simple buffer model.

**Exercise 19.** Given R=81 runs and fan-in F=3, how many merge passes are needed?

**Answer:** `ceil(log_3 81)=4`.

**Exercise 20.** Creating runs from N records when each run is sorted in RAM requires roughly how much I/O?

**Answer:** About N/B reads + N/B writes, totaling 2N/B.

**Exercise 21.** Why does a merge pass incur write cost?

**Answer:** Because the merged output run must be written out to external memory, not just reading the inputs.

**Exercise 22.** With N=1,000,000, B=1,000, M=100,000, how many initial runs are there?

**Answer:** 10 runs.

**Exercise 23.** What is the maximum fan-in under the simple buffer model in Exercise 22?

**Answer:** `floor(100000/1000)-1=99`.

**Exercise 24.** With 10 runs and fan-in 99, how many merge passes are required?

**Answer:** 1.

**Exercise 25.** What is the estimated total I/O in Exercises 22–24?

**Answer:** 2000 block transfers for run creation + 2000 block transfers for merging = roughly 4000.

**Exercise 26.** Why does a B-tree incur fewer I/Os than a node-per-page BST in many cases?

**Answer:** A B-tree stores many keys/pointers per page, yielding a large fan-out and reducing height measured in pages.

**Exercise 27.** How is the block-transfer complexity of B-tree search usually written?

**Answer:** O(log_B N), assuming Theta(B) fan-out and a balanced structure.

**Exercise 28.** Does a B-tree guarantee needing exactly O(log_B N) pages from cold disk for every query?

**Answer:** That is an asymptotic bound; cached pages and data layout can reduce actual I/O.

**Exercise 29.** When can a full scan beat an index?

**Answer:** When a query retrieves a large portion of contiguous data, an index may cause many scattered record reads.

**Exercise 30.** Distinguish cache-aware from cache-oblivious.

**Answer:** Cache-aware uses M and B in configuration/algorithm logic; cache-oblivious does not hardcode them but is analyzed in a suitable cache model.

**Exercise 31.** Under write-back, why can multiple nearby edits incur less I/O than scattered edits?

**Answer:** Because edits sharing a block can be coalesced before a single write.

**Exercise 32.** Does writing 1 logical record always equal 1 physical SSD write?

**Answer:** No; buffer caches, filesystems, WALs, compaction, and devices can change actual physical writes.

**Exercise 33.** Can an algorithm that compares only 100 keys—but loads a new block every time—cost more than scanning 1000 keys?

**Answer:** Yes, if the scan has locality and B is sufficiently large; block I/O must be compared, not just comparison counts.

**Exercise 34.** Does the Java program in this lesson measure real SSD latency?

**Answer:** No; `BlockDevice` uses an in-RAM array and counts logical block transfers.

**Exercise 35.** State two important QA criteria for a write-back buffer.

**Answer:** Reads always return the latest logical data, and after flushing, the device contents match the oracle; additionally, read/write and dirty eviction counts must be accurate.

## 19. Implementation Checklist

- [ ] Have N, M, B, and record/byte units been defined?
- [ ] Does N exceed RAM; which data actually resides in RAM?
- [ ] Are record operations distinguished from block transfers?
- [ ] Is `ceil(N/B)` accounted for when the final block is partial?
- [ ] Have access sequence and locality been identified?
- [ ] Are there enough RAM frames `floor(M/B)` for input/output buffers?
- [ ] Are cache hits/misses and evictions considered when the working set exceeds RAM?
- [ ] Are dirty pages written properly before replacement?
- [ ] Is flushing performed and durability verified per the system contract?
- [ ] Can edits to the same block be coalesced before writing?
- [ ] Can fresh output blocks be written whole without re-reading?
- [ ] For merging, is each run sorted and does output avoid dropping/duplicating records?
- [ ] For external sort, are **both run generation and all merge passes** accounted for?
- [ ] Is fan-in F≥2 and within RAM frames minus the output buffer?
- [ ] Is CPU complexity analyzed separately from I/O complexity?
- [ ] If using a B-tree/index, are index pages distinguished from data pages?
- [ ] If using an LSM/compaction, is write amplification accounted for?
- [ ] Is it specified whether reads/writes represent logical blocks or physical device I/O?
- [ ] Do benchmarks control for warm/cold page cache and record size?
- [ ] Are there oracle tests for scan, random access, dirty eviction, flush, and merge?

## Conclusion

In the external-memory model, **the primary cost unit is one transfer of a block of B records** between RAM of capacity M and a dataset of N records in external memory:

```text
Q_total = Q_read + Q_write.

Scan(N) = Theta(1+N/B).

Two-way block merge:
  ~N/B reads + N/B writes.

External comparison sorting, N>>M:
  O((N/B)*(1+log_{M/B}(N/B))) I/Os
  under appropriate model assumptions.

B-tree point lookup:
  O(log_B N) I/Os in a balanced page-oriented layout.
```

For the same number of record operations, algorithms that **scan sequentially, utilize blocks, and coalesce writes** typically require fewer block transfers than algorithms with scattered access or frequent cache evictions. Structuring data in blocks, buffering deliberately, choosing fan-in to fit RAM, and separating **I/O counts** from **CPU/real-device time** form the foundation of external-memory algorithms.

The Java program demonstrated these differences with exact counters, proofs of read/write-back invariants, and oracle-based verification. When moving to a real system, real I/O, device faults, concurrency, and durability must be added; the block model itself is an **algorithmic analysis tool**, not a guarantee of speed or data safety for a specific storage system.
