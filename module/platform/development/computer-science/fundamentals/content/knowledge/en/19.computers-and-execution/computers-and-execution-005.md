# Registers, Caches, and the Memory Hierarchy

## 1. Why can two data reads be dramatically faster or slower?

Consider two programs summing one million integers. Both may perform roughly the same number of additions, yet actual runtime differs markedly if one program reads data **sequentially** while the other accesses elements **scattered** across a large memory region.

The reason is that the CPU does not work with a single uniform-speed "memory". Computers use a **memory hierarchy** consisting of tiers with different sizes, costs, speeds, and functions:

~~~text
           Closer to execution units, typically smaller
                         +-----------------+
                         | CPU Registers   |
                         +-----------------+
                                 |
                         +-----------------+
                         | L1 Cache        |
                         +-----------------+
                                 |
                         +-----------------+
                         | L2 Cache        |
                         +-----------------+
                                 |
                         +-----------------+
                         | L3 / LLC Cache  |
                         +-----------------+
                                 |
                         +-----------------+
                         | Main RAM        |
                         +-----------------+
                                 |
                         +-----------------+
                         | SSD / HDD       |
                         +-----------------+
           Farther from CPU, typically larger capacity
~~~

This is a **conceptual diagram**, not a guarantee that every CPU has exactly three cache levels, that every level is always queried in the same strict order, or that SSD/HDD is read directly by the CPU like RAM. On many systems, CPUs also have separate instruction and data caches, shared caches, write buffers, TLBs, graphics memory, and paging/restoration mechanisms from storage.

This lesson belongs to the **Computers and Execution** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. The topic connects algorithmic thinking, data structures, and cost analysis with how real programs run on CPUs, operating systems, networks, databases, and data-processing workloads.

### 1.1. Questions this lesson answers

- How do registers differ from variables in programming languages?
- Why does a CPU need L1, L2, and L3 caches when it already has RAM?
- What do *cache hit*, *cache miss*, *cache line*, and *locality* mean?
- How can two algorithms with the same O(n) complexity differ in speed?
- How does *latency* differ from *bandwidth*?
- Why can multiple cores contend on the same cache line even when updating two different variables?
- Where do TLBs, virtual addresses, page faults, and the OS page cache fit in the picture?
- When should we choose arrays, linked lists, data blocking, or changed struct layouts?
- How do we test a cache optimization hypothesis without misleading ourselves with flawed benchmarks?

### 1.2. Goals after this lesson

Learners will be able to:

1. Distinguish **registers, CPU caches, RAM, and persistent storage**.
2. Explain the roles of **capacity, latency, bandwidth, and access locality**.
3. Simulate lookups in a simple cache using **tag, index, and offset**, identifying hits/misses.
4. Compute **hypothetical average memory access time** using a simple model.
5. Read examples of **row-wise vs. column-wise array traversal**, **pointer chasing**, and **blocking/tiling**.
6. Distinguish **cache coherence** from **program synchronization**.
7. Describe **TLB, page faults, page cache, and NUMA** conceptually.
8. Design trustworthy performance measurements before concluding which algorithm is faster.

## 2. A hierarchy: fast, small, expensive vs. slow, large, cheap

No single memory technology simultaneously optimizes every factor: **speed, capacity, cost per bit, power consumption, persistence, and physical distance**.

Typically, tiers closer to the CPU have smaller capacity yet faster access times; lower tiers have larger capacity and lower cost per byte, in exchange for higher latency.

| Tier | Common role | Dominant properties |
| --- | --- | --- |
| **Registers** | Hold operands, intermediate results, addresses, CPU state | Closest to execution units; finite count/ports |
| **L1 cache** | Stores recently used data and/or instructions | Small, prioritizes low latency; usually close to each core |
| **L2 cache** | Stores a larger working dataset than L1 | Typically larger capacity and higher latency than L1 |
| **L3 / LLC** | Larger cache level, often shared across cores | Reduces RAM accesses; sharing architecture varies by CPU |
| **RAM / DRAM** | Holds active process data and code | Larger than caches, yet accesses are much slower |
| **SSD / HDD** | Stores files, programs, persistent data | Large capacity, accessed through storage/I/O layers |
| **Remote storage** | Networked data, objects, remote databases | Adds network protocols, queues, services, and variable latency |

**No single nanosecond figure or fixed size applies to every machine.** Mobile CPUs, servers, GPUs, embedded CPUs, or newer architectures vary widely. When optimizing for a specific machine, consult hardware documentation and appropriate measurements.

### 2.1. A read may be served from multiple tiers

Suppose the CPU needs the value `a[i]`:

1. The CPU computes the effective address from the access expression.
2. Hardware looks up where the data lives, potentially checking L1 and lower cache levels.
3. If a valid copy is already close to the CPU, data is supplied without accessing RAM.
4. If absent in appropriate cache levels, the request may go to DRAM.
5. If the virtual address page is not yet accessible, the OS may have to handle a page fault; in some cases data must be loaded from storage.

Not all steps happen **strictly sequentially in a simple way** inside modern CPUs. Processors can execute out of order, issue multiple concurrent memory requests, speculate, prefetch, and use buffers. Nevertheless, the tiered model explains why **the exact same load instruction** has a cost depending on data location and state.

### 2.2. The hierarchy hides speed disparities

A major goal is creating the illusion for programs that they can access **a large address space**, while hardware keeps hot subsets of data in fast tiers. When a dataset has good locality, a small cache can serve most accesses.

If every read went straight to RAM or SSD, the CPU would spend huge amounts of time waiting, reducing utilization of compute units.

## 3. CPU registers: where operands and execution state are used

**Registers** are storage cells inside the CPU's execution architecture. They hold numbers, addresses, status bits, vector data, and intermediate results for instructions.

Simulated example:

~~~text
R1 = 7
R2 = 5
R3 = R1 + R2
=> R3 = 12
~~~

This is **illustrative code**, not the official instruction set of any specific CPU. The idea is that an addition can take operands from registers and write the result back to a register.

### 3.1. Architectural registers vs. physical registers

Processors typically distinguish:

- **Architectural registers:** registers defined by the ISA that machine-code programs can name per architectural rules.
- **Physical registers:** internal resources the microarchitecture uses to carry out execution, especially with *register renaming*.
- **Special-purpose registers:** e.g., instruction pointer / program counter, stack pointer, or status register per architecture.
- **Vector/SIMD registers:** hold a group of elements to execute data-parallel operations in a single instruction, depending on ISA.

Do not take the number of registers visible in assembly as **all** physical storage cells inside the CPU.

### 3.2. High-level language variables are not synonymous with registers

~~~c
int a = 7;
int b = 5;
int result = a + b;
~~~

Depending on the compiler, optimization level, and context, `a`, `b`, `result` might:

- Be kept in registers.
- Have storage on the stack or elsewhere.
- Be replaced by constants or computed directly.
- Have no separate physical storage in the optimized machine code.

A variable in source code is a **language** concept, whereas a register is an **execution machine** resource.

### 3.3. Load/store architectures and memory-access instructions

Some **load/store** ISAs require data from memory to be loaded into registers before most arithmetic instructions can use it:

~~~text
LOAD  R1, [address_of_a]
LOAD  R2, [address_of_b]
ADD   R3, R1, R2
STORE [address_of_result], R3
~~~

Other ISAs support instructions combining memory operands; microarchitectures can also break instructions into internal operations. Thus this model explains **the role of registers**, not an exact description of every x86/ARM/RISC-V CPU.

### 3.4. Are registers infinitely fast?

No. Reading/writing registers still incurs costs depending on data paths, read/write ports, instruction dependencies, pipelines, and operand types. Vector operations or sequential dependent instructions remain bounded by throughput and latency.

A sound statement is: **registers are working storage very close to execution units**, not "zero-cycle access".

## 4. Why registers are not enough: register pressure and spilling

Suppose a loop needs to keep many intermediate variables alive simultaneously. The CPU only has a finite number of suitable registers, so the compiler must allocate them.

**Register pressure** is the pressure when the number of simultaneously live values is large relative to available register resources.

### 4.1. Spilling

If all values cannot fit in registers, the compiler may have to **spill** some values to temporary memory, typically on the stack per the ABI/implementation:

~~~text
Intermediate value V
       |
       | lack of suitable registers
       v
Save V to a stack slot (spill)
       |
       | V needed later
       v
Reload V into a register (reload)
~~~

Spilling adds memory operations. Yet one must not conclude every spill forces a DRAM access: the stack area used often resides in cache.

### 4.2. Intuitive example

~~~c
double f(double a, double b, double c, double d) {
    double x = a + b;
    double y = c + d;
    return x * y;
}
~~~

This small snippet easily keeps values in registers, though there is no **guarantee** every compiled output will do so.

In a function with hundreds of live values and many vector expressions, spilling becomes much more relevant. Compilers can apply optimizations such as **lifetime analysis, register reuse, vectorization, or recomputation**.

### 4.3. Call stack and calling conventions

On a function call, the **calling convention/ABI** specifies which arguments and return values pass via which registers, which registers must be preserved across calls, and when to use the stack.

It is not true that "every parameter is definitely pushed onto the stack". Many modern ABIs pass several arguments in registers to reduce memory operations.

### 4.4. Connection to algorithm design

Splitting an algorithm into many small functions improves clarity, yet can add call overhead if not inlined. Conversely, merging a massive block into one function can raise register pressure and hinder compiler optimization.

**Before measuring, one cannot claim** which variant is faster. Understanding registers helps form hypotheses, while compiler output and benchmarks test them on real workloads.

## 5. L1, L2, L3: caches close to the CPU

A **cache** is a tier holding **copies of data or instructions** from another tier to serve future accesses faster.

A common breakdown:

- **L1:** small, close to the core, typically split into separate L1D (*data cache*) and L1I (*instruction cache*).
- **L2:** larger than L1, may be a unified data/instruction cache depending on architecture.
- **L3 or last-level cache (LLC):** usually large and may serve multiple cores, though physical sharing varies by processor.

Not every CPU has L3. Some have L4, multi-level on-chip caches, or specialized structures for GPUs/accelerators.

### 5.1. A conceptual multi-core CPU diagram

~~~text
           CPU / SoC
+-----------------------------------+
| Core 0          Core 1            |
| +------------+  +------------+    |
| | Registers  |  | Registers  |    |
| | L1I / L1D  |  | L1I / L1D  |    |
| | L2         |  | L2         |    |
| +------------+  +------------+    |
|           \        /              |
|        LLC (possibly shared)      |
+-------------------+---------------+
                    |
            Memory controller
                    |
                   DRAM
~~~

This is **one illustrative design**. On real machines, L2 may be shared across cores, LLC may be *sliced*, and caches are not necessarily inclusive or exclusive under a single universal rule.

### 5.2. Instruction cache and data cache

**L1I** holds recently executed instruction blocks; **L1D** holds read/written data. Separating the two can reduce access-port contention between instruction fetching and data loads/stores.

Small loops exploit **instruction locality**. A program with a huge code footprint or scattered branches can suffer instruction-cache pressure even when its data is tiny.

### 5.3. Inclusion between levels is not a universal law

Some designs use **inclusive** (data in a closer tier also has a copy in a farther tier), **exclusive** (reduces duplication), or **non-inclusive/non-exclusive** policies. This affects usable capacity, coherence, and eviction.

For beginners, the important point is that multi-level caches **cooperate to cut slow accesses**, rather than assuming L1/L2/L3 all hold identical copies under one fixed scheme.

## 6. Cache lines: the CPU fetches a block, not just one byte

When a program reads one byte or one `int`, many CPU caches operate in management units called **cache lines**: a contiguous block of bytes of fixed size for that tier/architecture.

**64 bytes** is a very common cache line size on modern CPUs, yet **it is not a constant across all devices**.

Hypothetical 64-byte cache line example:

~~~text
Line starting at byte address 0x1000
+---------------------------------------------------------------+
| byte 0 ... byte 63                                            |
+---------------------------------------------------------------+
  ^                 ^                     ^
  |                 |                     |
  address 0x1000    0x1010                0x103F
~~~

If the CPU reads one element in the line, it can load the **entire line** into cache. Neighboring elements then have a chance to be served quickly, creating the benefit of **spatial locality**.

### 6.1. Which line does an address belong to?

With line size `L` bytes, byte address `A` belongs to line number:

\[
line(A)=\left\lfloor\frac{A}{L}\right\rfloor.
\]

The offset within the line is:

\[
offset(A)=A\bmod L.
\]

Example `L=64`, `A=136`:

\[
line(136)=\lfloor136/64\rfloor=2,
\qquad offset(136)=8.
\]

Line 2 in 0-based addressing covers bytes 128 through 191; address 136 is at byte offset 8.

### 6.2. One line can hold multiple elements

If `sizeof(int)=4` bytes and elements are aligned inside the line, a 64-byte line can hold at most:

\[
64/4=16
\]

consecutive `int` elements, assuming no line boundary split and no padding in between.

A single line fetch can serve many element reads when scanning an array sequentially. Conversely, using only one `int` per line and skipping the other 60 bytes wastes most of the line's transferred bandwidth on unused data.

### 6.3. Lines are the unit of sharing and coherence

In many CPU systems, coherence protocols track state at the **cache line level**, not per individual variable. That is why two adjacent variables can contend over a cache line even when two threads never write the same variable (*false sharing*).

## 7. Locality: what makes caches truly useful?

**Locality** describes the tendency of programs to reuse recently accessed data/instructions or access nearby addresses.

Two fundamental types:

- **Temporal locality:** reusing the same data within a short time window.
- **Spatial locality:** accessing data located near recently accessed addresses in the address space.

### 7.1. Temporal locality

~~~python
weights = [2, 3, 5, 7]
for _ in range(1000):
    total = weights[0] + weights[1]
~~~

Logically, the program reads the first two elements repeatedly. Under suitable conditions and without eviction, subsequent accesses are likely to hit **cache hits**.

Note that Python code has interpreter/object overhead and may be optimized or scheduled differently; this example illustrates only the **access pattern**, not a direct measurement of L1 hits.

### 7.2. Spatial locality

~~~c
long long sum(const int *a, size_t n) {
    long long result = 0;
    for (size_t i = 0; i < n; ++i) {
        result += a[i];
    }
    return result;
}
~~~

The read pattern `a[0],a[1],a[2],...` is contiguous. When the cache loads one line, many subsequent elements may already be inside that line.

The function assumes `a` points to at least `n` valid `int` elements. On some platforms `long long` can overflow if data/sums are large enough; this lesson assumes the sum stays within representable range to focus on access patterns.

### 7.3. A pattern with poor locality

~~~text
Read a[0]
Read a[500000]
Read a[17]
Read a[900000]
Read a[3]
...
~~~

If elements are scattered across different cache lines and rarely reused, each access can force loading a new line. **Logically adjacent items** (such as consecutive nodes in a linked list) are not necessarily adjacent **in physical/virtual addresses**.

### 7.4. Instruction locality

A loop using a few instructions repeatedly enjoys good **instruction locality**. A program jumping across distant code segments or calling scattered polymorphic functions can cause more instruction cache misses.

Traditional algorithmic complexity does not automatically capture all **instruction fetch** and **data movement** costs.

## 8. Cache hit, cache miss, and average access time models

A cache access can be:

- **Hit:** the needed data/instruction is already in the relevant cache level and valid.
- **Miss:** that cache level cannot satisfy the request, requiring lookup in another level or extra handling.

Key metrics:

\[
hitRate=\frac{hits}{accesses},
\qquad
missRate=\frac{misses}{accesses}.
\]

In a simple classification without secondary categories:

\[
hitRate+missRate=1.
\]

Always specify **which tier**: L1D miss rate differs from LLC miss rate; an L1 miss can still be served by L2 much faster than DRAM.

### 8.1. AMAT: Average Memory Access Time

An introductory model:

\[
AMAT=HitTime+MissRate\times MissPenalty.
\]

where:

- `HitTime` is the lookup/hit time of the tier under consideration.
- `MissRate` is the miss ratio at that tier.
- `MissPenalty` is the **additional time** to handle a miss in the model.

**Hypothetical example**, not specifications of any real CPU:

- L1 hit time = 1 ns.
- L1 miss rate = 5%.
- Average miss penalty = 20 ns.

Then:

\[
AMAT=1+0.05\times20=2\text{ ns}.
\]

Even though 95% of accesses hit in L1, the small fraction of misses contributes substantially to average time.

### 8.2. Multi-level AMAT

A simple hierarchical model can be written:

\[
AMAT=t_{L1}+m_{L1}\bigl(t_{L2}+m_{L2}P_{L2}\bigr).
\]

Here `m_{L2}` is understood as the **conditional miss rate upon reaching L2** (local miss rate). If `m_{L2}` were the miss rate over **all** CPU requests, it could not be plugged into that expression directly without changing the definition.

Hypothetical example:

- `t_{L1}=1` ns.
- `m_{L1}=0.10`.
- `t_{L2}=4` ns.
- `m_{L2}=0.20` on requests reaching L2.
- `P_{L2}=50` ns.

Then:

\[
AMAT=1+0.10(4+0.20\times50)=2.4\text{ ns}.
\]

This is a **sequential, averaged, non-overlapping access** model used for reasoning practice. Real CPUs have memory-level parallelism, prefetchers, pipelines, write buffers, and concurrent requests; AMAT alone does not accurately predict program runtime.

### 8.3. Low miss rate does not guarantee a fast program

A program with a 1% miss rate where each miss stalls a long dependency chain can be slower than a program with a higher miss rate that loads data **in parallel** and overlaps useful work.

Therefore, distinguish **miss count**, **per-miss cost**, **concurrent requests**, and **data dependency chains**.

## 9. Inside a cache: tag, set, way, and offset

A cache must answer: **is the memory block containing address A currently in the cache, and if so, where?**

A common model is a **set-associative cache**:

- The cache is divided into multiple **sets**.
- Each set contains a number of **ways** (slots).
- Each way can hold one **cache line** along with metadata such as tag, valid bit, and control state.
- An address maps to one set; within that set, tags identify the matching line.

### 9.1. Address decomposition

In a simple example using byte addresses and a power-of-two number of sets:

~~~text
Byte address
+--------------------+-------------+------------+
|        TAG         | SET INDEX   | BYTE OFFSET|
+--------------------+-------------+------------+
                     select set     pos in line
~~~

If:

- Line size `L=64=2^6` bytes ⇒ offset needs 6 bits.
- Cache has `S=64=2^6` sets ⇒ index needs 6 bits.
- Remaining bits in the cache's address model ⇒ tag.

With **block address** `block=floor(A/L)`:

\[
set(A)=block\bmod S,
\]

\[
tag(A)=\left\lfloor\frac{block}{S}\right\rfloor.
\]

In this example, the decoder determines the set from the block index, then compares tags of valid ways in that set. **In practice, some CPUs use more complex indexing/hashing**, especially in LLC and with virtual/physical addresses.

### 9.2. Example calculating capacity and set count

Suppose a cache has:

- **Data** capacity: 32 KiB.
- Line size: 64 B.
- *Associativity*: 8-way.

Number of data lines:

\[
N_{lines}=\frac{32\times1024}{64}=512.
\]

Number of sets:

\[
S=\frac{512}{8}=64.
\]

Note this counts only **data storage capacity**, excluding metadata (tags, status bits), comparators, and hardware overhead.

### 9.3. Computing set and tag for two addresses

Under the simple mapping above:

- `A=0`: block 0, set 0, tag 0.
- `B=32768`: block 512, set `512 mod 64=0`, tag 8.

Two lines at addresses 32 KiB apart **map to the same set 0**. In an 8-way cache, at most eight distinct lines in that set can coexist simultaneously in the model; a ninth line mapping to that set forces an existing line to be evicted per the replacement policy.

### 9.4. Direct-mapped and fully associative

| Configuration | Where can a block be placed? | Trade-off |
| --- | --- | --- |
| **Direct-mapped (1-way)** | One slot in exactly one set | Simple lookup, prone to conflicts |
| **N-way set associative** | One of N ways in the corresponding set | Balances flexibility, power, and cost |
| **Fully associative** | Any line in the cache | Reduces certain conflicts, yet lookup/replacement is more complex |

Increasing associativity does not mean a cache is always faster for every problem: lookup latency, energy consumption, pipelining, and scalability also matter.

## 10. The classic three C's of cache misses and other causes

A textbook classification often called the **3Cs**:

1. **Compulsory miss (cold miss):** the first access to a data block not yet brought into the cache under consideration.
2. **Capacity miss:** the cache lacks enough space to hold the entire working dataset needed for reuse.
3. **Conflict miss:** even if total capacity might suffice, multiple blocks map to limited slots/sets and evict each other.

In multi-core machines there are also **coherence invalidation** misses, and hardware performance counters may categorize misses differently from the idealized 3C model.

### 10.1. Compulsory miss

Scanning a large array for the first time must load lines not yet in cache. If read once and never revisited, enlarging the cache may not greatly reduce transferred data volume, though prefetchers can hide part of the latency.

### 10.2. Capacity miss

Suppose the reusable dataset is 64 MiB while the cache being analyzed has only a few MiB of usable data space. Looping repeatedly over the entire dataset, one cannot expect **every line of the dataset** to remain in that cache simultaneously.

Note that nominal cache size does not equal usable *working set*: metadata, set mapping, sharing with other tasks, and replacement policy all matter.

### 10.3. Conflict miss

Suppose a direct-mapped cache has two continuously accessed regions whose addresses always map to the same set. The two lines can **chase each other out of cache**:

~~~text
A (set 0) -> cache holds A
B (set 0) -> B replaces A
A (set 0) -> A replaces B
B (set 0) -> B replaces A
...
~~~

This is **conflict thrashing** in the simple model. Changing layout/stride, adding appropriate padding, or increasing associativity can mitigate certain conflicts.

### 10.4. Coherence miss

Another core may write to a line, invalidating the local core's copy. The next access must obtain a valid copy under the coherence protocol, even if the program read that line recently.

Do not force every multi-core communication miss into one of the 3C buckets without stating the classification model.

## 11. Replacement policies: which line gets evicted?

When a set is full and needs to accept a new line, the cache selects an existing line for *eviction*.

Conceptual policies include:

- **LRU (least recently used):** prioritizes evicting the line used longest ago.
- **Pseudo-LRU:** approximates LRU with less complex control hardware.
- **FIFO:** replaces in arrival order, regardless of recent reuse.
- **Random / adaptive policies:** chooses randomly or uses sampling/signals to optimize specific workloads.

### 11.1. Hypothetical LRU example

A cache holds only two lines. Access sequence:

~~~text
A, B, A, C, B
~~~

If the cache starts empty and uses LRU replacement:

| Access | Hit/miss | Cache contents after access | Explanation |
| --- | --- | --- | --- |
| A | Miss | A | Load A |
| B | Miss | A, B | Load B |
| A | Hit | B, A | A becomes most recently used |
| C | Miss | A, C | Evict B (least recently used) |
| B | Miss | C, B | Evict A |

Total: **1 hit, 4 misses**. This is a fully associative 2-line exercise model; do not assume every real CPU cache implements exact LRU.

### 11.2. Why are replacement policies complex?

Small buffers can track approximate recency fairly easily. For large caches with many ways, hardware must balance **latency, silicon area, power, and hit rate**. Sequential scans can cause pure LRU to evict reusable hot data; adaptive policies can perform better.

Therefore, cache benchmarks must consider **access patterns and microarchitecture**, not just assume "LRU is optimal".

## 12. Prefetching: bringing data in before the program asks

**Prefetching** is the process of attempting to bring data/instructions into a faster storage tier **before they are actually needed**.

### 12.1. Hardware prefetchers

If the CPU recognizes a read pattern:

~~~text
A[0], A[1], A[2], A[3], A[4], ...
~~~

it can predict the next line needed and issue an advance fetch. When the program reaches that line, data may already be in cache, hiding wait time.

Real prefetchers use various algorithms: sequential, stride, stream, or processor-specific methods. Not every CPU supports the same kinds.

### 12.2. Prefetching is not free

Inaccurate prefetching can:

- Consume memory bandwidth.
- Evict useful lines from cache.
- Increase hardware activity and energy draw.
- Issue unused memory requests.

Random access patterns with dependencies like pointer chasing are usually harder to predict than linear array scans.

### 12.3. Software prefetch

Some compilers/ISAs provide instructions or intrinsics letting software hint that an address may be needed soon. These instructions are typically **hints** with architecture-dependent details; they are not a cure-all for cache misses.

Before adding manual prefetches, check what the compiler and hardware prefetcher already do and whether manual hints actually improve **real wall-clock time**.

## 13. Write policies: write-through, write-back, and write-allocate

Caches do not serve reads alone. When the CPU **writes** to an address, copies may exist across multiple tiers, requiring update policies.

### 13.1. Write-through

In a **write-through** model, a write updates the cache copy and is also propagated to the next tier per design policy.

Commonly noted advantage: easier consistency across involved tiers; trade-off: higher write traffic to lower tiers, though write buffers can help hide latency.

### 13.2. Write-back

In a **write-back** model, the cache can hold a modified line in a *dirty* state and push modifications to lower tiers only when needed, such as upon eviction or coherence requests.

~~~text
CPU STORE
    |
    v
Line in cache: dirty
    |
    | later, per write-back policy
    v
Lower tier receives updated data
~~~

This reduces RAM writes when a line is modified repeatedly. It also shows why **a store instruction completing from the CPU's perspective does not mean that byte is durably written to the SSD**.

### 13.3. Write-allocate and no-write-allocate

On a **write miss**, a cache may:

- **Write-allocate:** bring the line into cache and perform the write.
- **No-write-allocate:** forward the write to the appropriate tier without necessarily allocating a new line in that cache.

Some CPUs also offer **non-temporal stores** to reduce cache pollution during streaming workloads. Exact guarantees and impacts depend on the ISA.

### 13.4. Cache policies differ from data durability

These policies manage data transfers across hardware tiers. They **do not replace** file write protocols or database transactions.

A value in CPU cache, OS page cache, or SSD controller buffer may not survive power loss. Saying data is safely saved requires **fsync/flush/barrier/transaction** contracts appropriate to the system, not just knowing "the cache hit".

## 14. RAM / DRAM: main memory has its own structure

**RAM** in most modern computers is DRAM holding active process data. The CPU typically accesses it through a **memory controller**, memory channels, chips, banks, and rows per hardware organization.

### 14.1. RAM is not a uniform-latency array of cells

A DRAM access can depend on:

- Whether the target DRAM row/page is already open or requires a row switch.
- Other queued memory requests.
- Distribution across channels/banks.
- Memory speed and timings.
- Memory controller scheduling policies.
- Contention across cores and devices.

Some models distinguish a **row buffer hit** from an access needing a new row activation. Thus, even when **both accesses miss all caches and go to RAM**, their latencies can differ.

### 14.2. RAM capacity differs from RAM bandwidth

More RAM lets a larger dataset stay in main memory instead of paging or re-reading storage. It **does not automatically** increase RAM bandwidth or cut single-access latency if the CPU, memory controller, and configuration remain unchanged.

Conversely, adding memory channels or faster RAM can increase bandwidth, yet **cannot solve** every bottleneck caused by sequential chains of random accesses.

### 14.3. Volatile RAM vs. persistent storage

Ordinary DRAM is **volatile** memory: it loses contents without sustained power. SSD/HDD aim at persistent storage. Programs normally manipulate files through OS APIs; file contents move through RAM buffers and memory pages rather than being loaded straight into registers like an ordinary DRAM cell.

## 15. Latency and bandwidth: two axes that cannot replace each other

**Latency** is the time from requesting a piece of data until that needed data is ready for the requester, under a defined measurement model.

**Bandwidth** is the volume of data transferable per unit of time, typically expressed in bytes/s or GB/s.

### 15.1. Intuitive analogy: cargo trucks

- **Latency:** how long until the first truck arrives.
- **Bandwidth:** how much cargo the convoy delivers per second once flowing steadily.

A system can have high initial latency yet huge throughput/bandwidth if transferring data in continuous batches. Conversely, a short local path can have tiny latency yet transfer few bytes per second.

### 15.2. Latency-bound workloads

~~~text
Read node A
   |
   +-- from A learn address of node B
          |
          +-- from B learn address of node C
                 |
                 +-- ...
~~~

This is **pointer chasing**: the next read's address depends on the previous read's result. If each node sits in a different line and misses frequently, the CPU struggles to issue multiple independent requests in parallel.

The program can spend its time **waiting on each individual result**, even while total RAM bandwidth remains mostly unused.

### 15.3. Bandwidth-bound workloads

~~~text
Scan 1 GiB of contiguous data,
performing very little computation per byte.
~~~

When the CPU can issue many independent loads and prefetch effectively, runtime can be dominated by **bytes transferred per second**.

Idealized example:

\[
time\ge\frac{bytesTransferred}{effectiveBandwidth}.
\]

If a workload must transfer 1 GiB (with convention `1\ GiB=2^{30}` bytes) and **effective** bandwidth is 20 GiB/s, the pure transfer bound is:

\[
time\ge\frac{1}{20}\text{ s}=0.05\text{ s}.
\]

Actual runtime also includes computation, startup, writes, CPU limits, contention, and whether effective bandwidth is actually sustained.

### 15.4. Memory-level parallelism (MLP)

CPUs can manage **multiple independent memory requests** simultaneously to hide part of latency. Loops reading known addresses can generate MLP; dependent pointer-chasing chains usually have far fewer opportunities.

Do not compute program runtime as `RAM latency × read count` when reads can overlap. This is also why single-access AMAT is insufficient to predict whole-program runtime.

## 16. Locality and traversing two-dimensional arrays in C

A C array:

~~~c
int matrix[ROWS][COLS];
~~~

is stored in **row-major order**: elements of the same row lie contiguously by column index, followed by the next row.

Element address model:

\[
addr(matrix[i][j])=B+(i\cdot COLS+j)\cdot sizeof(int)
\]

for valid `i,j` and appropriate layout conditions.

### 16.1. Row-wise traversal

~~~c
long long total = 0;

for (size_t i = 0; i < ROWS; ++i) {
    for (size_t j = 0; j < COLS; ++j) {
        total += matrix[i][j];
    }
}
~~~

The inner loop increments `j`, so accesses walk **contiguous** addresses. This pattern favors spatial locality and hardware prefetching.

### 16.2. Column-wise traversal

~~~c
long long total = 0;

for (size_t j = 0; j < COLS; ++j) {
    for (size_t i = 0; i < ROWS; ++i) {
        total += matrix[i][j];
    }
}
~~~

The inner loop increments `i`, jumping roughly `COLS*sizeof(int)` bytes per step. If rows are wide enough and the dataset is large, each step can touch a different cache line, degrading locality.

### 16.3. Same Big-O, different memory behavior

Both loops visit `ROWS×COLS` elements, so **element-count time complexity** is:

\[
O(ROWS\cdot COLS).
\]

Yet cache cost can differ depending on **access order**, matrix size, cache lines, prefetching, and optimization level.

**Do not assert rigidly that row-wise loops are always faster in every case.** For tiny matrices fitting in cache, or when the compiler vectorizes/interchanges loops or removes unused computations, differences may shrink or vanish. Benchmark real code with observable outputs.

### 16.4. Languages/libraries with different layouts

Some libraries support **column-major**, tiled layouts, or views with arbitrary strides. Before optimizing, verify the **physical data layout and strides**, not just the visual syntax of two indices in code.

## 17. Arrays vs. linked lists: same O(n), different access costs

Consider two ways to store `n` numbers:

- **Contiguous array:** elements sit side by side per array layout.
- **Linked list:** nodes contain a value and a pointer to the next node; node locations can be scattered.

### 17.1. Array

~~~text
A: [10][20][30][40][50]...
     ↑   ↑   ↑   ↑
   Adjacent elements in array memory
~~~

Traversing start to end has good spatial locality, is prefetch-friendly, and has minimal per-element pointer overhead.

### 17.2. Linked list

~~~text
Node A(value=10, next) --+
                          v
                     Node B(value=20, next) --+
                                               v
                                          Node C(value=30)
~~~

The next node's address is known only after reading the current node's `next` pointer, and nodes need not lie adjacent.

### 17.3. Two-level analysis

In the algorithmic model:

- Traversing the array: O(n).
- Traversing the linked list: O(n).

In the hardware model:

- Arrays usually achieve good **line utilization** and independent prefetch/read requests.
- Linked lists can suffer **pointer chasing**, many cache misses, and pointer/allocator overhead.
- A linked list allocating nodes in nearby arenas or unrolled blocks can improve locality.
- If operations require splicing/deleting after a known node, linked lists can have advantages in structural update steps, despite different memory costs.

**Choosing a data structure** requires weighing both algorithmic complexity and real memory costs.

## 18. Working set: what dataset actually needs to stay near the CPU?

The **working set** is the set of data/instruction blocks a program accesses frequently within a **time window** or processing phase. This concept explains why performance can drop sharply once dataset size exceeds a cache tier.

### 18.1. A reuse example

Suppose a loop repeatedly reads an entire array:

~~~text
Array A: 16 KiB
Usable L1D for workload: hypothetically 32 KiB
=> A can fit inside the cache if mapping conditions allow.

Array B: 64 MiB
Usable LLC: hypothetically 8 MiB
=> Cannot keep all of B in LLC simultaneously.
~~~

These are **hypothetical numbers** for reasoning practice. In reality, caches also serve the stack, other variables, instructions (in unified tiers), and other cores, and may not deliver full nominal capacity to one app.

### 18.2. Working set is not total allocated memory

An app allocating 1 GiB that repeatedly accesses only a 16 KiB window at a time can utilize caches very well. Conversely, an app allocating just a few MiB that jumps across set-conflicting addresses can suffer high miss rates.

**The dataset actually touched and reused** matters more than total allocated RAM.

### 18.3. Phase-dependent locality

An algorithm may pass through several phases:

1. Read input data sequentially.
2. Build a lookup table.
3. Query the table randomly.
4. Write results sequentially.

Each phase has a different working set and access pattern. When benchmarking, identify which phase dominates runtime; optimizing sequential reads may barely help if random lookups are the bottleneck.

## 19. Blocking / tiling: dividing the problem to reuse data in cache

**Blocking** or **tiling** splits data/loops into moderately sized chunks to **increase data reuse before lines leave cache**.

### 19.1. Matrix intuition

A large matrix computation may revisit the same rows or columns many times. Unfavorable traversal orders can repeatedly reload the same cache lines across passes.

Splitting into small **tiles**:

~~~text
Large matrix
+---------+---------+---------+
| Tile 0  | Tile 1  | Tile 2  |
+---------+---------+---------+
| Tile 3  | Tile 4  | Tile 5  |
+---------+---------+---------+
| Tile 6  | Tile 7  | Tile 8  |
+---------+---------+---------+
~~~

For many algorithms, finishing one tile before moving to the next lets active lines be reused repeatedly within a short interval.

### 19.2. Blocked matrix transpose example

Suppose an `N×N` square matrix is stored row-major in a contiguous `float` array and the output writes to a **separate, non-aliased** buffer:

~~~c
#include <stddef.h>

void transpose_blocked(
    size_t n,
    size_t block,
    const float *src,
    float *dst
) {
    if (block == 0) {
        return;
    }

    for (size_t i0 = 0; i0 < n; i0 += block) {
        size_t iEnd = n - i0 < block ? n : i0 + block;

        for (size_t j0 = 0; j0 < n; j0 += block) {
            size_t jEnd = n - j0 < block ? n : j0 + block;

            for (size_t i = i0; i < iEnd; ++i) {
                for (size_t j = j0; j < jEnd; ++j) {
                    dst[j * n + i] = src[i * n + j];
                }
            }
        }
    }
}
~~~

This is **illustrative code for controlled sizes**: assuming `n*n*sizeof(float)` does not overflow `size_t`, `src` and `dst` are valid non-overlapping buffers, `block>0`, and incrementing `i0 += block`, `j0 += block` does not overflow. When accepting untrusted external sizes, real APIs must validate overflow and buffer bounds completely. One can write safer step increments or specify `block≤n` by contract.

**Locality idea:** processing nearby index groups restricts the active data footprint in each phase. In naive transpose, reads walk rows contiguously while writes stride down columns; tiling can reduce lines evicted before their neighbors are used.

### 19.3. Block size has no single universal optimum

If tiles are too small, loop overhead rises and vector/access units may be underutilized. If tiles are too large, the working set spills out of cache, losing the benefit.

A good tile size depends on:

- Cache size and associativity.
- Element size, stride, and alignment.
- Thread count and data distribution across cores.
- Compiler optimizations, vectorization, and prefetching.
- Matrix dimensions and operation type.

**Measure multiple tile sizes** on representative data instead of hardcoding "32 is always fastest" or "set equal to full L1 size".

### 19.4. Computational complexity may stay unchanged

Transpose still touches roughly `N²` elements, so primary work remains O(N²). Tiling primarily alters **data movement patterns across tiers**, without turning an N² operation into O(N).

This is an important illustration: data layout optimization can substantially boost performance even without changing Big-O.

## 20. Array of Structures vs. Structure of Arrays

How **fields are laid out** in memory affects how many cache lines must be fetched.

Suppose each student has an ID, a score, and a completion flag.

### 20.1. Array of Structures (AoS)

~~~c
struct Student {
    int id;
    float score;
    int completed;
};

struct Student students[1000];
~~~

Conceptual layout:

~~~text
[id0 score0 completed0][id1 score1 completed1][id2 score2 completed2]...
~~~

AoS is convenient when typically processing **all fields of each record together**. A student's fields sit relatively close together, though structs may contain ABI padding.

### 20.2. Structure of Arrays (SoA)

~~~c
struct Students {
    int id[1000];
    float score[1000];
    int completed[1000];
};
~~~

Layout:

~~~text
id:        [id0][id1][id2]...
score:     [s0 ][s1 ][s2 ]...
completed: [c0 ][c1 ][c2 ]...
~~~

If an algorithm only computes the **average `score`** across many students, SoA allows scanning a contiguous score region without dragging unneeded fields into cache lines as AoS would.

### 20.3. Design trade-offs

| Access pattern | AoS often helps when | SoA often helps when |
| --- | --- | --- |
| Processing a full record | Needed fields sit near each other | May need fetches from multiple arrays |
| Scanning a single attribute | Can load unused fields too | Attribute values are contiguous |
| SIMD/vectorization | Depends on layout and gather/scatter | Usually easier to vectorize per field |
| Inserting/deleting records | One struct is easy to manage as an object | Must keep parallel arrays index-synchronized |
| Complex conditional logic | Can be easier to express logically | Can favor columnar/batch processing |

Neither choice is universally optimal. Databases face an analogous trade-off with **row stores vs. column stores**, compounded by indexes, compression, I/O, and query patterns.

## 21. SIMD, vectorization, and locality

**SIMD (Single Instruction, Multiple Data)** allows certain instructions to process multiple data elements in vector units per appropriate ISA.

Conceptual example:

~~~text
A:      [1, 2, 3, 4]
B:      [5, 6, 7, 8]
          vector add
Result: [6, 8, 10, 12]
~~~

A loop over a contiguous array is generally much easier to vectorize than one chasing pointers across scattered nodes.

### 21.1. Vectorization does not depend on caches alone

For a compiler to vectorize safely and efficiently, it must also check:

- Loop-carried data dependencies.
- Aliasing between read and write regions.
- Data types and arithmetic precision rules.
- Alignment, stride, array length, and remainder handling.
- ISA, compiler, and optimization flags.

Good locality **does not guarantee** a loop gets vectorized. Conversely, effective vectorization can raise bandwidth demand, shifting a workload from compute-bound to memory-bound.

### 21.2. Arithmetic intensity

A useful metric in the *roofline* model:

\[
AI=\frac{\text{number of arithmetic operations}}
          {\text{bytes of data transferred at the analyzed tier}}.
\]

If a kernel performs very few operations per byte read/written, it may be bandwidth-bound; if it reuses data well and performs many operations per byte, it has a chance to be compute-throughput-bound.

**AI depends on the tier and byte-counting definition:** bytes between DRAM and LLC need not equal bytes between L1 and registers. Operation counts must also be consistent, such as floating-point operations in a numeric kernel.

## 22. Virtual memory and the TLB: CPU addresses must still be translated

User programs typically use **virtual addresses**. The OS and hardware manage mappings to physical memory pages/frames along with access permissions.

~~~text
Virtual address used by program
            |
            v
   TLB / translation mechanism
            |
            v
       Page tables
            |
            v
 Physical address / permissions
            |
            v
       Cache / DRAM
~~~

This simplified diagram does not assert that TLB lookup must always complete before every cache operation on all CPUs; some designs overlap steps and use **virtually indexed, physically tagged** caches.

### 22.1. TLB is a cache of address translations

The **TLB (Translation Lookaside Buffer)** caches recently used virtual-to-physical translations to avoid repeatedly walking page-table structures.

- **TLB hit:** the required translation is already present.
- **TLB miss:** extra translation work is needed, such as a hardware page-table walk or architecture/OS-specific handling.

**A TLB miss differs from a data-cache miss.** The TLB serves **address translation**; L1D/L2/LLC serve **data contents**.

### 22.2. Pages and page offsets

With a hypothetical page size `P=4096` bytes, address `A` has:

\[
pageNumber=\left\lfloor\frac{A}{4096}\right\rfloor,\quad
pageOffset=A\bmod4096.
\]

Example `A=5000`:

\[
pageNumber=1,\qquad pageOffset=904.
\]

**4 KiB** is a common page size, though not a constant across all environments. Systems may support larger pages (*huge pages*) depending on architecture and OS conditions.

### 22.3. TLB reach and datasets

If a TLB holds `N` translations of pages of size `P`, an intuitive metric called **TLB reach** is:

\[
reach\approx N\cdot P.
\]

Hypothetical example with a 64-entry TLB for 4 KiB pages:

\[
reach=64\times4\text{ KiB}=256\text{ KiB}.
\]

This is merely an ideal mapping-capacity calculation; real behavior depends on associativity, additional TLB levels, permissions, page types, and access patterns.

### 22.4. Scattered access across many pages

A program reading one element on **each different page** across a huge dataset can suffer TLB pressure compared to scanning a contiguous region, even when each element requires minimal computation.

Locality thus operates at multiple levels: **locality within a cache line**, **locality within a page**, and **locality across storage tiers**.

## 23. Page faults: from allocating pages to loading from storage

A **page fault** is an event raised when a virtual address access requires additional handling by the paging system: for example, the page lacks a valid mapping at that moment or the access violates permissions.

Not every page fault is a program bug.

### 23.1. Minor and major faults in common OS models

- A **minor page fault** can be resolved without reading data from a storage device, such as establishing a mapping to an already-resident page or allocating a fresh zeroed page per OS policy.
- A **major page fault** typically requires I/O to obtain page data, such as from a file or swap.

Exact names and accounting depend on the OS. Not every major fault necessarily comes from an SSD, and no single fixed latency number applies.

### 23.2. Memory-mapped file access model

A program can map a file into its virtual address space. When accessing a non-resident page:

~~~text
CPU reads virtual address of mapped file
                |
                v
       No suitable page ready
                |
                v
           Page fault
                |
                v
      OS loads/accesses data
                |
                v
       Page mapped validly
                |
                v
    Instruction can continue
~~~

Data may already sit in the page cache or require I/O. Read time can be vastly higher than an ordinary L1 miss if storage must be accessed.

### 23.3. Valid page fault vs. segmentation fault

A **page fault** can be handled normally by the OS. A **segmentation fault** is an error notification delivered by the OS on many Unix-like systems when an unauthorized memory access cannot be recovered validly.

Sharing the word "fault" does not make the two phenomena identical. Moreover, an invalid access under C/C++ semantics does not always trigger a segmentation fault; undefined behavior might not crash immediately.

## 24. CPU caches differ from the OS page cache

Two concepts share the word **cache** yet serve very different layers:

| Concept | What is cached | Primary manager | Typical unit |
| --- | --- | --- | --- |
| **CPU cache (L1/L2/L3)** | Cache lines holding memory instructions/data | CPU hardware, coherence protocol | Lines, typically tens of bytes |
| **TLB** | Virtual-to-physical address translations | Hardware/OS cooperation | Page mapping entries |
| **OS page cache** | File page contents and related I/O data | Kernel / OS mechanisms | Pages, typically KiB |
| **Application cache** | Computed/queried results retained by app | Application/libraries | Objects, key-values, records... |
| **Database buffer pool** | DB data/index pages | Database management system | DB pages per design |
| **SSD controller cache** | Data/metadata inside device | Firmware/device | Device-specific units |

### 24.1. Example: reading the same file twice

On the first read of a large file, the OS may read from SSD/HDD and keep part of the contents in the page cache. On the second read, it can be served from **RAM via the page cache**, avoiding storage device access.

However, the CPU still must bring lines from those RAM pages into CPU caches when the program executes loads. **A page-cache hit does not mean all data is already in L1.**

### 24.2. `fsync` is not "flushing CPU cache"

File writes from an app may be buffered by the OS in RAM. APIs like `fsync` on supporting systems request synchronizing file data/metadata under OS, filesystem, and device contracts.

This concept differs from **CPU cache hits/misses**. Ensuring durable persistence requires considering OS, filesystem, device, power-loss protection, and transaction protocols; do not equate a store instruction returning with data surviving power failure.

### 24.3. Database cache is yet another layer

A DBMS can hold data pages in its own buffer pool. A query might:

1. Hit an application result cache.
2. Otherwise query the DB.
3. DB hits its buffer pool or reads pages from OS/storage.
4. CPU still uses L1/L2/L3 caches when processing results.

These layers have distinct policies, scopes, and goals. When observing performance, determine **which cache is hitting/missing** to avoid optimizing the wrong layer.

## 25. SSD/HDD, swap, and the gap between RAM and storage

**SSD** and **HDD** store data persistently under normal operating conditions, yet their access methods differ from RAM:

- Devices have command queues, controllers, and I/O protocols.
- SSDs generally have better random access than mechanical HDDs, though latency/throughput depend on technology and load.
- HDDs incur seek times and rotational latency for physical accesses.
- The OS may use **swap** or equivalent mechanisms to move inactive memory data to storage under high RAM pressure.

### 25.1. Swap is not just an ordinary L4 cache

In some popularized diagrams, SSD/HDD is drawn beneath RAM as the bottom tier. That **does not mean the CPU automatically reads the SSD on an ordinary load instruction** the way it checks L1→L2→L3→RAM.

To retrieve data from a device, the OS, drivers, controllers, DMA, and I/O subsystem play dedicated roles. Swap/page faults can give the illusion of memory pages being "reloaded", yet the cost and semantics differ vastly from cache lines.

### 25.2. Paging thrashing

If the page working set of active processes exceeds usable RAM and the OS constantly swaps pages in and out of storage, the system can enter **page thrashing**.

This **differs** from L1/L2 cache conflict thrashing: both involve continuous eviction/reloading, yet the layers, data units, and latency scales differ enormously.

### 25.3. More storage capacity does not make RAM algorithms faster

A larger SSD holds more data, yet does not enlarge L1 cache or reduce DRAM misses of an algorithm. Identify where the bottleneck occurs: CPU, cache, RAM, page cache, SSD, network, or DB.

## 26. Cache coherence: multiple cores holding copies of data

In a multi-core CPU, each core can hold **a copy of the same cache line** in its private cache. When core A writes a value, copies in core B may have their status updated or invalidated per the **coherence protocol**.

~~~text
Initial RAM: x = 10

Core A                         Core B
Read x=10                      Read x=10
L1A holds copy                 L1B holds copy

Core A writes x=20
          |
          v
   Coherence protocol
          |
    B's copy may be invalidated
          |
    Core B reads again per protocol
          v
    Receives valid copy
~~~

Simplified diagram: data can move between core caches or via intermediate tiers without necessarily writing down to DRAM after every store.

### 26.1. The MESI model

A well-known model has four states for a **cache line**:

| State | High-level meaning |
| --- | --- |
| **M — Modified** | Copy modified, not necessarily written back to lower tier yet |
| **E — Exclusive** | Clean copy held exclusively |
| **S — Shared** | Clean copy potentially present in multiple caches |
| **I — Invalid** | Copy must not be used as valid data |

CPUs may use **MESI, MOESI, MESIF**, or other protocols. The table above is an introductory model, not a predictor of every bus message in every architecture.

### 26.2. Coherence differs from memory consistency

- **Coherence** coordinates copies of **the same location/line**.
- **Memory consistency / ordering** defines which **read–write orderings** across multiple addresses threads may observe.

Coherence does not automatically make `x += 1` atomic or prove a multi-threaded program correct. Synchronization still requires **atomics, mutexes, and happens-before** under the language model.

### 26.3. Coherence misses

If another core writes a line, a core that previously read it may need to fetch valid data again on its next access. This is a **coherence-related** miss/transfer source, distinct from compulsory/capacity/conflict misses in a simple single-core cache model.

## 27. False sharing: two different variables contending on one cache line

**False sharing** occurs when two cores write **logically distinct variables** that happen to lie in the same cache line managed by the coherence protocol.

~~~text
A hypothetical 64 B line:
+-------------------------+-------------------------+
| counter_A               | counter_B               |
+-------------------------+-------------------------+
          ^                           ^
          |                           |
     Core 0 writes               Core 1 writes
~~~

Even though `counter_A` and `counter_B` are separate variables, each write can bounce line ownership between cores, increasing coherence traffic and hurting throughput.

### 27.1. C++ example with two separate atomics

~~~cpp
#include <atomic>
#include <cstdint>

struct Counters {
    std::atomic<std::int64_t> a{0};
    std::atomic<std::int64_t> b{0};
};

// Suppose:
// Thread A only runs a.fetch_add(1, std::memory_order_relaxed);
// Thread B only runs b.fetch_add(1, std::memory_order_relaxed).
~~~

Two separate atomics avoid a data race on the two counters, **yet do not eliminate false sharing** if they sit on the same cache line.

### 27.2. Padding and alignment

A design approach when lines need separation:

~~~cpp
struct alignas(64) PaddedCounter {
    std::atomic<std::int64_t> value{0};
};

struct SeparateCounters {
    PaddedCounter a;
    PaddedCounter b;
};
~~~

`alignas(64)` illustrates the idea of **spacing data farther apart**. It does not guarantee line separation on every machine if actual line size differs or layout constraints apply. C++ offers `std::hardware_destructive_interference_size` where supported; always measure and verify.

### 27.3. False sharing vs. true sharing

- **True sharing:** multiple threads genuinely need to read/modify the same logical data.
- **False sharing:** logically distinct variables share a coherence unit.

Padding costs memory and can hurt spatial locality during sequential scans. Add padding only when **measured evidence of significant false sharing** exists, not indiscriminately.

### 27.4. Thread-local accumulation instead of a shared counter

A typically more effective parallel strategy gives each thread a private counter and **merges at the end**. This reduces both contention and false sharing when counters are placed sensibly, though merge overhead and correctness must still be evaluated.

## 28. Atomics, locks, and multi-threaded correctness

A cache optimization is useful only if the program remains **correct**.

### 28.1. Read–modify–write can interleave

~~~text
counter = 0
Thread A reads 0
Thread B reads 0
Thread A writes 1
Thread B writes 1
~~~

This composite operation illustrates a **lost update**. In C/C++, if threads race on a non-atomic variable without synchronization, the program has **undefined behavior**, not merely ending with 1 or 2.

### 28.2. Mutex

~~~cpp
#include <mutex>

std::mutex mu;
int counter = 0;

void increment() {
    std::lock_guard<std::mutex> guard(mu);
    ++counter;
}
~~~

If every racing access path to `counter` acquires the same mutex, updates are synchronized per contract. Do not protect one function while leaving other unsynchronized read/write paths open.

### 28.3. Atomic

~~~cpp
#include <atomic>

std::atomic<int> counter{0};

void increment() {
    counter.fetch_add(1, std::memory_order_relaxed);
}
~~~

For an independent counter not used to **publish other data**, `memory_order_relaxed` can fit because it guarantees atomic updates. If the counter participates in a protocol coordinating other fields, choose appropriate **memory ordering**, rather than using relaxed blindly.

### 28.4. `volatile` does not replace atomics/mutexes

In C/C++, `volatile` serves specialized purposes and **is not a general multi-threaded synchronization mechanism**. Hardware cache coherence also cannot rescue a program that violates the language's memory model.

## 29. NUMA: distance to RAM is not always uniform

**NUMA (Non-Uniform Memory Access)** is a machine architecture where RAM latency/bandwidth depends on which CPU core runs and which node holds the allocated RAM.

~~~text
NUMA node 0                        NUMA node 1
+--------------------+             +--------------------+
| CPU cores          |             | CPU cores          |
| Local RAM          |             | Local RAM          |
+---------+----------+             +---------+----------+
          |                                  |
          +--------- Interconnect -----------+
                       |
                  remote access
~~~

### 29.1. Local vs. remote memory

A thread on node 0 can read local RAM more favorably than RAM belonging to node 1. Actual behavior depends on topology and load. Some machines lack pronounced NUMA effects; do not apply multi-socket server NUMA tuning blindly to every laptop.

### 29.2. Data placement and first touch

Some operating systems allocate physical pages based on **first touch**. If a thread on node 0 initializes an entire array while threads on node 1 primarily process it, many remote accesses can occur.

Conditional optimization directions:

- Partition data across threads/nodes that use it.
- Initialize data on the worker threads that will process it.
- Reduce cross-node thread migration if measured to matter.
- Consider CPU affinity / memory policies on supporting platforms.

### 29.3. Big-O does not reflect NUMA automatically

Scanning `n` elements remains O(n) even if many pages sit on a remote node. However, **constant factors, bandwidth, and multi-thread scaling** can change.

## 30. Measuring performance: don't watch only the wall clock

Common metrics for finding bottlenecks:

| Metric | What question does it help ask? |
| --- | --- |
| Wall-clock time | How long did the user wait? |
| CPU cycles | How many cycles per the chosen counter? |
| Instructions retired | How many architectural instructions completed? |
| IPC / CPI | How many instructions did the CPU complete per cycle? |
| L1D cache misses | Which data loads were not served by L1D? |
| LLC misses | Which loads bypassed/missed the last-level cache? |
| Memory bandwidth | How many bytes/s crossed the measured memory tier? |
| TLB misses | Were address translations missing? |
| Page faults / swap I/O | Did the OS handle many page events / storage reads? |
| Branch misses | Were many branch predictions wrong? |
| Context switches | Did the OS switch tasks frequently? |
| Allocation count | Are too many small objects being allocated? |

### 30.1. CPI and IPC

\[
CPI=\frac{cycles}{instructions},
\qquad
IPC=\frac{instructions}{cycles}.
\]

If both counters share the **same scope and definition**, `CPI×IPC≈1`. Yet cycles might be core cycles or reference cycles, and comparing directly across different CPU architectures requires care.

### 30.2. High cache misses do not automatically mean slow

A streaming workload can have many LLC misses yet saturate RAM bandwidth efficiently thanks to prefetching and MLP. Conversely, a linked list may have fewer misses yet stall on dependent serial loads.

Examine **stall cycles, bandwidth, parallelism, and workload type** together. A single generic "cache misses" counter is not enough to draw conclusions.

### 30.3. Hardware counters depend on the CPU

PMU events differ in definitions, scopes, and counting rules across microarchitectures. Tools may also multiplex counters when monitoring more events than hardware registers allow simultaneously. Always record **CPU, OS, event definitions, and measurement method**.

## 31. Controlled benchmarks: from hypothesis to conclusion

Before optimizing caches, state a **testable hypothesis**, e.g.:

> "For a matrix larger than LLC with the same data type, row-major row-wise traversal may run faster than column-wise traversal on the tested CPU."

### 31.1. Verify both versions compute the same result

- Compare checksums/final results.
- Check for integer overflow or floating-point differences from reordered arithmetic.
- Verify loops process the exact same elements.
- Prevent the compiler from optimizing away dead work whose result goes unused.
- Hold compiler version, flags, and platform constant.

### 31.2. Warm cache and cold cache answer different questions

- **Warm:** data may already sit in cache tiers from a prior run.
- **Cold:** examines behavior when data is not yet resident in the studied tier.

A speed comparison should never accidentally measure one variant warm and the other cold. Artificially "cooling" caches also has side effects and alters the environment, requiring explicit methodology.

### 31.3. Repeat runs and report distributions

Common noise sources: background tasks, CPU frequency scaling, thermal throttling, JIT warm-up, GC, allocators, NUMA, page faults, OS caches, DBs, and I/O.

Run **multiple iterations**, report medians/spreads, input sizes, and variance rather than cherry-picking the fastest run.

### 31.4. Benchmarking is an experiment

~~~text
Hypothesis: access pattern A is faster than B.

Design:
  1. Ensure equivalent inputs and outputs.
  2. Test small, medium, and large sizes.
  3. Compile both variants identically.
  4. Measure warm/cold separately as needed.
  5. Observe results to prevent dead-code elimination.
  6. Record wall time and relevant counters.
  7. Repeat to inspect distribution.
  8. Report configuration and conditions.
  9. Conclude only for the tested workload.
~~~

**Do not claim** a loop order or tile size is always faster simply because it sounds reasonable. Actual data layout, compiler, and CPU determine the outcome.

## 32. Inspection tools and their limits

Common categories of observation tools:

- **Hardware profilers / PMUs:** `perf` (on supported Linux), OS or vendor CPU profilers.
- **Disassemblers / compiler reports:** inspect vectorization, loads/stores, register allocation, and spills.
- **Memory profilers:** heap allocations, object lifetimes, fragmentation.
- **OS monitoring:** page faults, RSS, swap, scheduler, I/O.
- **DB diagnostics:** buffer pool, index usage, pages read, query plans.
- **Network diagnostics:** latency, retransmissions, bandwidth, queues.
- **Benchmark harnesses:** warm-up, repeated runs, statistics.

### 32.1. Observation patterns and follow-up hypotheses

| Symptom | Hypothesis to test next |
| --- | --- |
| High L1 misses, low LLC misses | Working set may fit in L2/LLC but exceeds L1 |
| High LLC misses, high DRAM bandwidth | May be bounded by data volume transferred from RAM |
| Low bandwidth, slow pointer chasing | May be latency-bound due to address dependencies |
| Spike in page faults / swap | Possible RAM pressure or paging issues |
| Multi-threaded slower than single-threaded | Contention, false sharing, NUMA, or overhead |
| CPU idle, requests slow | Likely waiting on DB/network/I/O instead of CPU cache |

These rows are **diagnostic leads**, not certainties from a single counter reading.

### 32.2. Caches and side channels

Access timing can leak **behavioral traces** via *side channels* in certain contexts. Cryptographic or sensitive systems may require designs that avoid leaking secrets through access patterns or timing.

At a foundational level, remember **optimizing hit rates does not guarantee information security**. Use specialized libraries and proper security reviews when handling secrets.

## 33. Synthesis case: why is processing learner scores slow?

Suppose a learning platform computes the average score across millions of records daily. The service receives a network request, queries records from the DB, computes, and returns the result.

Simplified path:

~~~text
Client requests statistics
          |
          v
 Network stack + API handler
          |
          v
  Database query / buffer pool
          |
          v
  Results in service RAM
          |
          v
  CPU scans data, uses cache
          |
          v
  Serialize + send response
~~~

A slow request can stem from **any layer**: network, DB query, SSD read, excessive object allocations, page faults, TLB, CPU cache, heavy arithmetic, or concurrency locks.

### 33.1. Version A: list of multi-field objects

Suppose application data is stored as:

~~~python
records = [
    {"id": "S1", "name": "An", "score": 7.5, "completed": True},
    {"id": "S2", "name": "Binh", "score": 8.0, "completed": False},
    # ... very many records
]
~~~

To average scores:

~~~python
def average_score(records):
    total = 0.0
    for row in records:
        total += row["score"]
    return total / len(records) if records else None
~~~

Readable and suitable for many problems. Yet each Python item is a dictionary with pointers to child objects and runtime metadata. At very large record counts, this representation incurs **many indirect accesses and memory overhead** compared to a contiguous float array.

**Do not assume a Python list of dicts is always slower than every alternative.** It offers flexibility and may be plenty fast for actual workloads. Optimizing requires knowing the data representation, DB/network time share, and libraries in use.

### 33.2. Version B: operating on a contiguous score column

A system might use a **contiguous floating-point array** or columnar format to compute scores without touching unneeded fields:

~~~text
AoS: [id,name,score,completed][id,name,score,completed]...
SoA: scores = [7.5][8.0][...]
~~~

Potential benefits:

- Higher **spatial locality** for the score column.
- Fewer bytes from irrelevant fields pulled into cache.
- Friendlier to SIMD/vectorization on supporting CPUs.
- Lower object overhead if using native numeric arrays.

However, converting DB records into a new array has **conversion cost**. If each request sums a small dataset once, conversion overhead may outweigh gains.

### 33.3. Version C: reducing data transferred

If the DB supports suitable aggregations, instead of pulling millions of records to the app:

~~~sql
SELECT AVG(score)
FROM lesson_result
WHERE course_id = ?;
~~~

the DB can aggregate using its query plan and data types, returning **one small result** over the network rather than all rows.

This changes **where computation runs and how much data moves**, not just CPU caches. Depending on indexes, partitioning, statistics, and buffer pool, the DB still reads substantial data; actual plans must be checked.

### 33.4. Bottleneck identification table

| Observation | What to inspect |
| --- | --- |
| Time mostly spent waiting on query | Query plan, indexes, DB buffer pool, locks, I/O |
| Network transfers huge record sets | Aggregate/filter in DB beforehand |
| High app CPU, high RAM bandwidth | Data layout, streaming, SIMD, fewer bytes read |
| App CPU stalled on loads with low bandwidth | Pointer chasing, object layout, cache/TLB misses |
| Degradation under concurrent requests | Lock contention, false sharing, NUMA, DB pool |
| First run slow, subsequent runs fast | Page cache / DB buffer pool / JIT / warm-up |
| RAM grows after requests finish | Retained caches/objects, logical memory leaks |

### 33.5. Experimental workflow

1. Measure end-to-end request latency.
2. Break down network, DB, and app processing times.
3. Verify two variants preserve the **same business rules**, data, and precision.
4. If CPU processing dominates, test a new data layout.
5. If DB/network dominates, reduce transferred data.
6. Repeat measurements across relevant warm/cold states.
7. Use performance counters to test cache hypotheses rather than guessing from code.

**Lesson:** the memory hierarchy is part of the system's execution path. Optimizing at the right tier can outperform micro-optimizing a small loop inside a negligible fraction of runtime.

## 34. Exercises with solutions

Exercises below use **explicitly stated assumptions**, without citing fixed specifications of any real CPU.

### Exercise 1. Ordering the tiers

**Prompt:** Order registers, L1, L2, RAM, and SSD in a conceptual hierarchy from closest to execution units to persistent storage.

**Solution:** Registers → L1 → L2 → RAM → SSD. This is a **simplified** model; CPUs can have L3/LLC and other tiers. SSD is not queried directly by the CPU on an ordinary L1 miss.

### Exercise 2. Register or variable?

**Prompt:** Given `int x=7;` in C, can we conclude `x` definitely lives in a register?

**Solution:** No. The compiler may use a register, stack slot, constant folding, or optimize it away depending on semantics and context.

### Exercise 3. Cache line size

**Prompt:** A line is 64 B, and each `int` is assumed to be 4 B. At most how many contiguous `int` elements fit completely inside one line if aligned at the boundary?

**Solution:**

\[
64/4=16.
\]

Elements must fit entirely in the line without padding and with matching layout.

### Exercise 4. Line and offset

**Prompt:** With 64 B line size, which line number (0-indexed from address 0) and offset does byte address 150 belong to?

**Solution:**

\[
line=\lfloor150/64\rfloor=2,\quad offset=150\bmod64=22.
\]

Line 2 covers bytes 128–191.

### Exercise 5. Number of lines

**Prompt:** A cache has 32 KiB data capacity and 64 B lines. How many data lines does it have?

**Solution:**

\[
32\times1024/64=512.
\]

Excludes tags and metadata.

### Exercise 6. Number of sets

**Prompt:** Same 32 KiB cache, 64 B lines, 8-way associative. How many sets does it have?

**Solution:**

\[
512/8=64.
\]

Each set has up to 8 ways to hold lines mapped to it in the model.

### Exercise 7. Set index

**Prompt:** 64-set cache, 64 B lines. What is the set index of address 32768 in the simple modulo model?

**Solution:** `block=32768/64=512` and `set=512 mod 64=0`. It can conflict with the line at address 0 because both blocks map to the same set under the stated model.

### Exercise 8. Compulsory miss

**Prompt:** The first read of an array not yet in the analyzed cache experiences what type of miss?

**Solution:** **Compulsory/cold miss**. Hardware prefetching may bring lines in before the load instruction, so real counters might record a hit; the simple 3C model classifies the cause of needing to load data into cache for the first time.

### Exercise 9. Conflict miss

**Prompt:** A 2-slot direct-mapped cache where A and B always map to the same slot. Scanning `A,B,A,B` starting empty with no prefetch gives how many hits?

**Solution:** **0 hits, 4 misses** in the model. The two lines continuously evict each other.

### Exercise 10. LRU

**Prompt:** Fully associative 2-line cache, LRU policy, initially empty. How many hits does `A,B,A,C,B` produce?

**Solution:** `A` miss, `B` miss, `A` hit, `C` miss evicts B, `B` miss evicts A. Total **1 hit, 4 misses**.

### Exercise 11. Hit rate

**Prompt:** A cache level sees 950 hits out of 1000 accesses. What are the hit rate and miss rate?

**Solution:** Hit rate = `950/1000=95%`, miss rate = `5%` in a model classifying each access as hit or miss.

### Exercise 12. Single-level AMAT

**Prompt:** `HitTime=1 ns`, `MissRate=0.05`, `MissPenalty=20 ns`. What is AMAT?

**Solution:**

\[
AMAT=1+0.05\cdot20=2\text{ ns}.
\]

Numbers are hypothetical.

### Exercise 13. Two-level AMAT

**Prompt:** `tL1=1 ns`, `mL1=0.1`, `tL2=4 ns`, `mL2=0.2` conditional miss rate at L2, `P_L2=50 ns`. Compute AMAT in the sequential access model.

**Solution:**

\[
1+0.1(4+0.2\cdot50)=2.4\text{ ns}.
\]

If `mL2` is defined differently, the formula must be adjusted.

### Exercise 14. Temporal locality

**Prompt:** A loop reuses the same 1 KiB array many times; what kind of locality is that?

**Solution:** **Temporal locality**, because the same addresses are reused closely in time. Sequential array scans also exhibit **spatial locality**.

### Exercise 15. Spatial locality

**Prompt:** Scanning `a[0],a[1],a[2],...` in a contiguous C array typically exploits what kind of locality?

**Solution:** **Spatial locality**, because nearby addresses let one cache line serve multiple consecutive reads.

### Exercise 16. Row-major and column-major

**Prompt:** In C, for a row-major matrix `matrix[R][C]`, does an inner loop incrementing `j` or `i` better favor contiguous address traversal?

**Solution:** Usually incrementing **`j`** when accessing `matrix[i][j]`, because elements in the same row are adjacent. Yet final performance still depends on compiler, caches, and dataset size.

### Exercise 17. Same Big-O

**Prompt:** Two matrix traversals both visit `R×C` elements. If one has worse locality, can they still both be O(RC)?

**Solution:** **Yes.** Big-O counts asymptotic work growth; cache misses change real elapsed time, constant factors, and data movement costs.

### Exercise 18. Linked lists

**Prompt:** Why can traversing a linked list be slower than an array despite both being O(n)?

**Solution:** Nodes may be scattered and require reading the `next` pointer before knowing the next node's address. This lowers spatial locality, adds pointer overhead, and limits memory-level parallelism.

### Exercise 19. Tiling

**Prompt:** Does blocking reduce the Big-O order of multiplications/additions or primarily reduce data movement costs?

**Solution:** It primarily improves **locality and data reuse**, without changing the asymptotic count of core operations. For example, transpose still processes roughly N² elements.

### Exercise 20. AoS and SoA

**Prompt:** When summing only the score column across millions of multi-field records, what advantage does SoA have?

**Solution:** Scores can lie **contiguously**, reducing bytes of unused fields pulled into cache lines and aiding vectorization; however, layout conversion has a cost and is not always faster for every query.

### Exercise 21. Latency and bandwidth

**Prompt:** Why can a pointer-chasing program be slow even when measured RAM bandwidth is low?

**Solution:** Each address depends on previously read data, preventing the CPU from issuing many independent requests. The workload can be **latency-bound** rather than bandwidth-bound.

### Exercise 22. Ideal bandwidth bound

**Prompt:** Transferring 1 GiB of data at 20 GiB/s effective bandwidth. What is the minimum pure transfer time in the model?

**Solution:**

\[
1/20=0.05\text{ s}.
\]

This does not mean the overall program definitely finishes in 0.05 seconds.

### Exercise 23. TLB

**Prompt:** A TLB caches page translations. Is a TLB miss the same as a data cache miss?

**Solution:** No. A **TLB miss** needs further address translation; a **data cache miss** needs to locate/load data contents from another tier. The two can occur independently or together.

### Exercise 24. TLB reach

**Prompt:** A 64-entry TLB mapping 4 KiB pages. What is the ideal reach?

**Solution:** `64×4 KiB=256 KiB` in the simple model. Actual usable reach depends on mapping, associativity, page sizes, and additional TLB levels.

### Exercise 25. Page faults

**Prompt:** Does every page fault mean the program suffered a segmentation fault?

**Solution:** **No.** The OS regularly handles valid page faults to allocate/load pages; permission violations can lead to process errors.

### Exercise 26. Page cache

**Prompt:** A file is read a second time from the OS page cache. Can we conclude all bytes of the file are already in L1D?

**Solution:** No. The OS page cache usually keeps file pages in **RAM**; the L1D CPU cache has small capacity and separate hardware management.

### Exercise 27. Write-back

**Prompt:** A store completing into a write-back CPU cache proves the data is durable on the SSD?

**Solution:** No. Write-back CPU cache is just one hardware tier. Durability requires OS/filesystem/device contracts and appropriate sync or transaction operations.

### Exercise 28. False sharing

**Prompt:** Two threads write two distinct atomic variables sitting in the same cache line. Can coherence slow them down?

**Solution:** Yes, due to **false sharing**. Avoiding data races on each variable does not eliminate line-ownership bouncing costs.

### Exercise 29. NUMA

**Prompt:** A thread runs on node 1 while all data is allocated in node 0's RAM. What can happen?

**Solution:** Increased **remote accesses**, higher latency, or interconnect contention compared to local memory. Impact depends on topology and workload; measure to verify.

### Exercise 30. Benchmarking

**Prompt:** One version runs faster in a single run, yet its output is never used anywhere. Can we conclude it is better?

**Solution:** Not yet. The compiler may have eliminated the computation; keep outputs observable, verify correctness, repeat runs, and control warm/cold state, compiler, CPU, and input sizes.

## 35. Common misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "Computers only have RAM and disk." | CPUs also have registers, multiple cache tiers, TLBs, and other buffers. |
| "Registers are C/Python variable names." | Registers are CPU resources; compilers decide how source values map to them. |
| "All local variables are always pushed onto the stack." | Compilers can keep them in registers, optimize them away, or lay them out differently. |
| "L1, L2, and L3 always follow one identical diagram on every CPU." | Tier counts, sizes, inclusion policies, and sharing vary by architecture. |
| "Reading one byte brings only one byte into cache." | Many caches manage data in **lines**, loading whole blocks. |
| "Cache lines are always 64 B." | 64 B is common yet not universal across every processor. |
| "Having 32 KiB L1 means a program can freely use all 32 KiB." | Set mapping, associativity, other data, and replacement reduce usable space. |
| "A cache miss always reads from RAM." | L1 misses can hit L2/LLC; on some architectures data transfers from another core's cache. |
| "High cache hit rate proves a program is always fast." | Miss latency, MLP, instruction throughput, branches, and I/O tiers also matter. |
| "A single AMAT number gives exact runtime." | AMAT is a model; CPUs overlap accesses and execute out of order. |
| "Exact LRU is used in every CPU cache." | Many policies exist, including pseudo-LRU and adaptive schemes. |
| "Prefetching always speeds things up." | Bad prefetches waste bandwidth and evict useful data from cache. |
| "Write-back means written to the SSD." | CPU write-back differs from file/DB persistence guarantees. |
| "Low latency and high bandwidth are the same metric." | Latency measures single-request wait; bandwidth measures bytes/second. |
| "Two O(n) algorithms must be equally fast." | Constants, locality, vectorization, and cache misses differ. |
| "Two nested loops are always O(n²)." | Count total steps; two monotonic pointers can sum to O(n). |
| "C matrices should always be traversed column-wise." | Row-major C arrays typically favor row-wise scans for contiguous reads. |
| "Linked lists find the i-th node in O(1) because every node has a pointer." | One must usually follow links to position i, taking O(i). |
| "Blocking removes the O(n²) complexity of processing n² elements." | Tiling improves data movement, not the number of elements processed. |
| "AoS is always slower than SoA." | Depends on fields used and access patterns; AoS works well when most fields per record are needed. |
| "Having a TLB means all data is in CPU cache." | TLB caches **address translations**, not data contents. |
| "A TLB miss always reads the SSD." | A TLB miss may simply walk page tables in RAM. |
| "Page faults are always program bugs." | OS regularly resolves valid page faults, such as allocating/loading pages. |
| "OS page cache and L1D are the same." | OS caches file pages in RAM; L1D manages cache lines near the CPU. |
| "More SSD space speeds up every application." | Does not replace caches, DRAM bandwidth, or algorithms. |
| "Cache coherence makes `counter++` thread-safe." | Atomics, locks, and appropriate memory ordering are required. |
| "Two distinct atomic variables cannot contend." | False sharing can still occur at the cache-line level. |
| "64 B padding is always good." | Costs RAM, can hurt locality, and may not match every line size. |
| "Local and remote RAM always have equal access time." | NUMA can create differing latencies and bandwidths. |
| "High cache misses alone identify the bottleneck." | Examine latency, bandwidth, parallelism, and counter/miss definitions. |
| "One faster trial proves an optimization." | Verify correctness and run repeated controlled benchmarks. |
| "Optimizing CPU caches fixes slow requests caused by DB/network." | Identify the tier dominating end-to-end time first. |

## 36. Performance analysis checklist across the memory hierarchy

When part of a program is slow, walk through this checklist:

1. **What is the goal?** Cut single-request latency, raise throughput, save RAM, or save energy?
2. **Is correctness verified?** Do both variants give identical outputs and edge-case behavior?
3. **Which tier is being measured?** CPU, cache, DRAM, page faults, SSD, DB, or network?
4. **Are inputs/workloads representative?** What are small, medium, large sizes and data distributions?
5. **Is the CPU genuinely busy?** Or is most time spent waiting on I/O?
6. **Is the workload latency-bound or bandwidth-bound?** Dependent load chains or large streams?
7. **How big is the working set?** Does it fit in L1, L2/LLC, or exceed RAM?
8. **Are cache lines used efficiently?** Contiguous reads or wasting most of each line?
9. **Is there temporal locality?** Is data reused while likely still resident?
10. **Is there spatial locality?** Are accessed addresses close together?
11. **Are there significant conflict or capacity misses?** Does layout/stride cause set conflicts?
12. **Is there false sharing?** Threads writing different variables on the same line?
13. **Is there true contention?** Multiple threads actually contending on one counter or lock?
14. **Do data structures/layouts fit?** AoS, SoA, array, linked list, pointer chasing?
15. **Can blocking/tiling apply?** Would cache-sized blocks increase reuse?
16. **Did the compiler vectorize?** Any data dependencies or aliasing blocking it?
17. **Is there register pressure/spilling?** Check compiler reports or disassembly?
18. **Is there TLB/page-fault pressure?** Scattered accesses across many pages?
19. **Are there NUMA effects?** Are threads and RAM pages colocated?
20. **Is prefetching helping?** Do manual hints actually help or pollute cache?
21. **Did we separate OS page cache from CPU cache?**
22. **Are DB buffer pools, file caches, or app caches involved?**
23. **Are bandwidth and counters measured alongside runtime?** Are events reliable on this CPU?
24. **Are warm/cold states cleanly separated?** Did we accidentally measure a warmed cache?
25. **Is there OS, thermal, JIT, GC, or allocator noise?** Repeated enough runs?
26. **Are results kept observable?** Did the compiler eliminate dead computations?
27. **Is data durability preserved?** Never drop flushes/transactions just for speed.
28. **Is synchronization still sound?** Never replace atomics/locks with plain reads/writes.
29. **What are the scope limits of the conclusion?** Which CPUs, inputs, compilers, and loads?
30. **Are we optimizing the dominant tier?** Cutting network/DB trips often beats saving a few app cache misses.

## 37. Core glossary

| Term | Short definition |
| --- | --- |
| **Memory hierarchy** | Multi-tier storage organization with differing costs, capacities, and speeds |
| **Register** | Storage resource very close to CPU execution units |
| **ISA** | Architectural instruction set visible to machine-level software |
| **Register allocation** | Assigning program values to suitable registers |
| **Register pressure** | Pressure when more values must remain live than available register slots |
| **Spilling** | Moving temporary values out of registers, usually to memory, and reloading when needed |
| **Cache** | Tier storing copies of data/instructions to serve accesses faster |
| **L1I/L1D** | Level-1 instruction cache / data cache |
| **L2 / L3 / LLC** | Cache levels beyond L1, organized per microarchitecture |
| **Cache line** | Block unit managed/transferred by a cache |
| **Tag** | Identifier metadata matching a block inside a cache slot/set |
| **Set** | Group of ways to which a block maps |
| **Way** | One line slot within a set of a set-associative cache |
| **Associativity** | Number of ways that can hold blocks mapping to the same set |
| **Cache hit** | The queried cache tier can serve the request |
| **Cache miss** | The queried cache tier cannot serve the request directly |
| **Miss rate** | Fraction of requests that miss over a defined set of accesses |
| **AMAT** | Average memory access time in a specific model |
| **Compulsory miss** | Miss because a block has not yet been brought into cache (cold state) |
| **Capacity miss** | Miss due to cache size limits |
| **Conflict miss** | Miss because blocks contend for mapped slots/sets |
| **Coherence miss** | Miss/invalidation related to multi-core cache coordination |
| **Eviction** | Removing a line from cache per replacement policy |
| **LRU** | Replacing the least recently used line in the model |
| **Prefetch** | Loading predicted future data/instructions in advance |
| **Write-through** | Writes propagate through cache to lower tier per policy |
| **Write-back** | Cache retains modified copies and writes to lower tier later |
| **Dirty line** | Cache line holding changes not yet synced to lower tier per policy |
| **Temporal locality** | Reusing the same data closely in time |
| **Spatial locality** | Accessing nearby addresses closely in space |
| **Working set** | Set of data/instructions actively used during a phase |
| **Latency** | Time a request waits until needed data is ready |
| **Bandwidth** | Amount of data transferable per unit time |
| **MLP** | Memory-level parallelism: number of independent memory requests overlapped |
| **DRAM** | Dynamic main memory in most modern systems |
| **Row-major** | Multi-dimensional array layout storing elements of the same row contiguously |
| **Stride** | Index/address distance between consecutive accesses |
| **Blocking / tiling** | Splitting computation into blocks to raise data reuse near CPU |
| **AoS / SoA** | Array of Structures / Structure of Arrays |
| **SIMD** | Single instruction operating on multiple data elements |
| **Arithmetic intensity** | Operations performed per byte of data transferred at the measured tier |
| **TLB** | Cache of virtual-to-physical address translations |
| **Page table** | Structure supporting virtual-to-physical page mapping and permissions |
| **Page fault** | Event requiring additional paging-system handling |
| **Page cache** | Cache of file/page contents managed by the OS |
| **Swap** | Mechanism using storage for part of memory data per OS policy |
| **Cache coherence** | Coordinating validity of data copies across caches |
| **Memory consistency** | Rules governing observable read/write orderings across tasks |
| **MESI** | Modified, Exclusive, Shared, Invalid coherence model |
| **False sharing** | Coherence contention when threads modify distinct variables on the same line |
| **Atomic operation** | Operation guaranteed indivisible within the stated model |
| **NUMA** | Memory architecture where RAM access cost depends on CPU/memory node locality |
| **PMU** | Hardware unit providing performance event counters |
| **CPI / IPC** | Cycles per instruction / instructions per cycle |
| **Benchmark** | Performance measurement following a controlled workload and procedure |

## 38. Summary: algorithms run on real machines, not just the RAM model

**Registers** hold operands and active state right next to execution units. **L1/L2/L3 caches** keep recently used or soon-to-be-used blocks of data/instructions close. **RAM** provides a larger working space at higher access cost, while **SSD/HDD** handles persistent storage through the I/O subsystem and page management.

Three main ideas to remember:

- **Locality matters:** sequential accesses and reuse exploit cache lines far better than scattered pointer chasing.
- **Latency differs from bandwidth:** dependent load chains stall waiting on each result; streaming loops can be bounded by bytes transferred per second.
- **Optimize at the right tier:** CPU caches, TLBs, RAM, OS page cache, SSDs, DB buffer pools, and networks are distinct stages of a data's journey. Reorganizing an array layout helps little if requests spend most of their time waiting on the database.

**Big-O** analysis remains the foundational tool for understanding algorithm scaling, yet predicting performance on real hardware also requires **cache lines, working sets, locality, data layout, parallelism, coherence, NUMA, and controlled empirical measurement**.

A closing principle for this lesson: **optimize the volume of data moved, where data is reused, and the work actually on the critical wait path — while always preserving correctness, concurrency safety, and system durability contracts**.
