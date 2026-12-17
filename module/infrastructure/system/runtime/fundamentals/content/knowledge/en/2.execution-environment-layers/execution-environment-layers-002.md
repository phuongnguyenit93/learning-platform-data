# Roles of CPU, Registers, Main Memory, and Cache

## 1. Four Components Participating Together in Program Execution

A running program is not merely an executable file on disk. The operating system creates or manages a **process**, providing the necessary address space and resources; the **threads** of the process are scheduled onto CPU cores to execute machine instructions. During that process, the CPU continuously works with registers, cache, and main memory.

These are components of the **runtime of programs and software in general**: regardless of the language a program is written in, ultimately the operations that actually run on the processor must follow the machine architecture and memory mechanisms of the system. A language may use a compiler, an interpreter, or a virtual machine, but that does not change the foundational role of the CPU and the memory hierarchy.

| Component | Primary Role | Key Characteristics |
|---|---|---|
| **CPU (Central Processing Unit)** | Fetches, decodes, and executes machine instructions; computes, branches, controls execution flow | A CPU may consist of multiple cores; it is not always computing at every moment because it may have to wait for data or events |
| **Register** | Holds values, addresses, and state that the CPU core is directly manipulating | Very fast, small in count and capacity; part of the register set is defined by the Instruction Set Architecture (ISA) |
| **CPU cache** | Holds copies of data/instructions likely to be reused to reduce the number of RAM accesses | Typically has L1, L2, and L3 levels; mostly hardware-managed, smaller capacity than RAM |
| **Main memory (RAM)** | Holds data, machine code, and process memory pages currently needed for use | Larger capacity than cache, typically higher latency; data is lost on power loss unless persisted to durable storage |

As a general trend, capacity increases from registers → cache → RAM, while access time generally increases in the opposite direction. That is the **memory hierarchy**: placing a small amount of data close to where computation happens to reduce the cost of accessing larger blocks of data farther away.

```mermaid
flowchart TB
    subgraph CPU["CPU — an illustrative model"]
        C["Processing core: fetch, decode, execute instructions"]
        R["Core registers"]
        L1["L1 Cache: data / instructions"]
        L2["L2 Cache"]
        L3["L3 Cache — may be shared across multiple cores"]
        C <--> R
        C <--> L1
        L1 <--> L2
        L2 <--> L3
    end
    L3 <--> M["RAM: main memory"]
    M -. "Page loading, data read/write via OS and I/O" .-> S["Storage device: SSD / HDD"]
```

The diagram only shows conceptual relationships. Specific cache organization varies by CPU: there may be separate caches for instructions and data, L3 may or may not exist, and cache levels are not necessarily accessed strictly sequentially like the boxes in the diagram. SSDs/HDDs are **persistent storage devices**, not a level of CPU cache. I/O flows may use mechanisms such as DMA, so not every data transfer is copied by the CPU core itself.

## 2. The CPU: Where Machine Instructions Are Executed

### 2.1. What Does the CPU Do When a Thread Runs?

The operating system schedules a thread onto a **CPU core**. That core executes the thread's stream of machine instructions. The basic cycle can be envisioned as follows:

1. **Fetch:** uses the next instruction address to retrieve instruction bytes, usually served from the instruction cache if available.
2. **Decode:** identifies the operation to perform, such as add, compare, read/write memory, or jump to another address.
3. **Execute:** arithmetic, logic, load/store, and control-flow units perform the work; operands typically pass through registers.
4. **Complete and update state:** results become part of the observable architectural state of the thread; the next instruction continues processing.

This is a logical model for learning how programs run. Modern CPUs can **pipeline**, predict branches, and execute multiple operations in parallel or out of order, then commit/retire them according to architectural rules; therefore, the four steps above do not mean each instruction must wait for the previous one to finish completely.

Instructions can be:

- **Computational:** addition, subtraction, multiplication, comparison, bit manipulation, vector processing.
- **Data transfer:** reading a value from memory into a register (*load*) or writing from a register to memory (*store*).
- **Control:** function call, return, branching, interrupt handling, or transferring execution control into the OS kernel via a system call.

Illustrative example of adding two values located in memory using **assembly-style pseudocode**:

```asm
LOAD  R1, [addr_a]    ; bring value a from memory into R1
LOAD  R2, [addr_b]    ; bring value b from memory into R2
ADD   R3, R1, R2      ; compute a + b in registers
STORE [addr_c], R3    ; write result back to memory
```

`R1`, `R2`, `R3`, and the syntax here are merely illustrative notation, **not valid machine code across all CPUs**. On a real machine, the compiler or execution system generates instructions matching the ISA, and the CPU may optimize internal processing order. The main point is that addition occurs in the execution unit, while data may need to be brought in from the memory hierarchy.

### 2.2. What Does a Multi-Core CPU Mean?

A **core** can maintain and execute an instruction stream. A multi-core CPU can genuinely process multiple threads concurrently; some cores also support multiple hardware threads, though hardware thread count is not equivalent to independent core count. The operating system can pause a thread, save required state, and switch the core to another thread (**context switch**).

Therefore, a process with many threads does not guarantee all threads always run in parallel. Performance depends on available cores, scheduling, parallelizable work, and data delivery capacity. A high-clock CPU also does not guarantee a fast program if most of the time is spent stalled on memory or I/O.

## 3. Registers: Immediate Working State of the CPU Core

### 3.1. What Do Registers Store?

**Registers** are very small storage areas attached to the processing core, allowing execution units to access operands and state at low cost. Depending on CPU architecture, important register groups include:

| Register Group | Typical Contents / Role |
|---|---|
| General-purpose registers | Integer values, addresses, function arguments, intermediate results |
| Floating-point / vector registers | Real-number values or multiple elements processed in a single SIMD instruction |
| **Program counter / instruction pointer (PC/IP)** | Address of the instruction to be executed according to the thread's architectural state |
| **Stack pointer (SP)** | Address of the current position of the call stack in the thread's memory space |
| Flag / status registers | Condition flags or control bits, depending on ISA |

Specific names, counts, and usage rules differ across ISAs such as x86-64, ARM, or RISC-V. Beyond software-visible registers defined by the ISA, modern CPUs may have **internal physical registers** for register renaming and out-of-order execution; the two concepts should not be conflated.

A variable in source code **does not necessarily** correspond to a dedicated register. A compiler or execution engine may keep a value in a register, move it out to memory (*spill*) when registers are scarce, optimize the variable away, or recompute it when needed. These decisions depend on the program, optimization level, and execution environment.

### 3.2. How Do Registers Differ from the Stack?

The `SP` register only **holds an address**. Meanwhile, a thread's **stack** is a region in the **process's memory address space** used to manage function calls, return addresses, and local data depending on the calling convention. The stack is not a type of register or a physical memory tier faster than RAM. Stack data, like heap data, can still pass through CPU cache and reside in RAM pages.

When the operating system switches threads, it must preserve the architectural state that the thread must continue to observe, including the necessary registers; saving/restoring is coordinated by the OS and hardware. That also shows registers are **execution state**, not a place holding all long-lived data of the process.

## 4. RAM: Where Code and Data Pages Are Used

### 4.1. How Does RAM Participate in Runtime?

When a program is launched, the operating system sets up memory mappings for executable code, data, libraries, and other required regions. Pages can be loaded on demand when used; one should not assume the entire executable file is always copied into RAM immediately. During execution, RAM typically holds the currently **resident** pages of:

- **Code instructions** of the program and libraries.
- **Static and dynamic data**, including objects allocated from the heap.
- **Thread stacks**, I/O buffers, and mapped data structures.
- **OS-managed pages and buffers**, such as file data cached at the OS level.

Each process usually works with its own **virtual address space**. Addresses used by the program are translated to physical memory by the hardware memory management unit (**MMU**) in coordination with the operating system, with corresponding access permissions. The **TLB (Translation Lookaside Buffer)** speeds up address translation lookups; the TLB caches **address translations**, not copies of application data like L1/L2/L3 caches.

If a page does not yet have a valid mapping or is not yet resident, an access can trigger a **page fault**. The operating system handles it according to the situation: allocating a page, fetching data from a file or swap, performing copy-on-write, or raising an invalid-access fault. Hence, a *page fault* does not always mean a program bug, though some page faults require I/O and incur very high cost.

### 4.2. Capacity, Volatility, and "Running Out of RAM"

RAM supports much larger data volumes than registers and CPU caches, but standard RAM is **volatile memory**: when power is lost, data is no longer guaranteed to remain. Long-term persistence requires storage mechanisms such as file systems, databases, or durable storage devices.

The amount of **virtual** memory a process has reserved, the amount committed/allocated, and the amount of pages **actually resident in RAM** are not always equal. When memory pressure increases, the operating system may reclaim cache pages, move some pages to swap if configured, or deny allocations/terminate processes depending on system policy. Therefore, "how much RAM a program uses" must be understood according to a **specific measurement metric**.

## 5. CPU Cache: Reducing Time Spent Waiting for Data and Instructions

### 5.1. Why Not Access RAM for Every Operation?

A CPU core can execute many operations during the time a single request to RAM has not yet completed. If it constantly had to wait for data, the computational units would not be utilized efficiently. **CPU cache** keeps frequently accessed copies close to the CPU core so subsequent accesses can be served faster.

Common cache levels:

| Level | Typical Location / Organization | Role |
|---|---|---|
| **L1** | Small, close to each core; often split into **L1I** (instructions) and **L1D** (data) | Serves very fast accesses by the core |
| **L2** | Typically larger than L1; may be private to a core or shared by a group of cores | Holds additional data/instructions no longer available in L1 |
| **L3** | Typically larger than L2; on many CPUs shared across cores | Reduces trips out to RAM and facilitates data sharing between cores |

The latency order is generally **register → L1 → L2 → L3 → RAM**, though exact numbers depend on CPU architecture, data placement, resource contention, and measurement conditions. Some CPUs have fewer or more cache levels than this three-level model.

### 5.2. Cache Line, Cache Hit, and Cache Miss

Caches usually manage data in **blocks (cache lines)** rather than individual independent variables. A 64-byte size is a common example on many modern systems, though **not a rule for all CPUs**.

Suppose an array holds 8-byte elements placed contiguously and aligned on a 64-byte cache line boundary. When the CPU needs the first element and the data is not yet in cache, the hardware may fetch the entire block containing **8 consecutive elements**. Subsequent elements, when read, have an opportunity to be served from cache without accessing RAM again.

- **Cache hit:** the requested data is present at the cache level under consideration; retrieving the data is usually faster.
- **Cache miss:** the data is not in that cache level; hardware must look in another appropriate level or main memory, potentially evicting an old cache line.
- **Temporal locality:** recently used data is likely to be used again soon.
- **Spatial locality:** after accessing an address, a program is likely to access nearby addresses.

On writes, cache policies may be *write-back*, *write-through*, or other variants depending on the level and architecture. Thus, **a store instruction completing does not mean the written byte has immediately reached physical DRAM**. What matters to a program are the memory visibility rules specified by the ISA, operating system, and synchronization model; hardware maintains the mechanisms needed to uphold those rules.

### 5.3. Who Manages the Cache?

L1/L2/L3 are primarily managed **automatically by hardware**. Normal program code cannot reliably "place object X in L1", nor does it need to manually copy every element between cache and RAM. However, software can **influence cache effectiveness** through data structure selection, access patterns, work partitioning, and reducing contention. Some platforms have specialized cache-control instructions or mechanisms, but they do not change the general principle.

Distinguish four "caches" that are easily confused:

| Concept | What Does It Cache? | Who Primarily Manages It? |
|---|---|---|
| **CPU cache** | Lines containing instructions/data near CPU cores | Hardware |
| **TLB** | Mappings from virtual address to physical address, with related attributes | Hardware in coordination with OS |
| **OS page cache** | File/block I/O contents residing in RAM pages | Operating system |
| **Application cache** | Computed results, objects, query data, etc., per application logic | Application or library |

They are all named "cache" because they exploit data reuse, but **what is stored, the management layer, and how they are measured** differ.

## 6. Tracing a Read, Computation, and Write Operation

Consider the abstract expression `total = a + b`, where `a`, `b`, and `total` are associated with necessary storage locations in memory. A typical execution might proceed as follows:

1. **The thread is executed by the CPU.** The core fetches compiled instructions, possibly from the instruction cache; the next instruction address is managed by CPU state.
2. **The instruction needs values `a` and `b`.** If operands are not yet in registers, load instructions request reading a virtual address. The MMU/TLB assists with address translation and permission checks; when needed, the OS handles a page fault.
3. **The cache hierarchy serves the read.** The access may hit in L1, another cache level, or miss and require RAM. The memory controller and data bus bring the content close to the core; hardware prefetching may help reduce waiting time.
4. **The CPU adds the operands.** Once operands are ready in registers/execution units, the result is produced. If the program uses the result immediately, it may not need to write it back to RAM between two operations.
5. **When `total` needs to be stored,** a store instruction updates memory state according to ISA rules. Data may stay in cache before being written to RAM; another thread is only allowed to rely on the result according to proper synchronization mechanisms.

The actual path depends on the CPU, optimizations, and where data resides; this is a **chain of causal relationships**, not a guarantee that every load sequentially traverses L1, then L2, then L3, then RAM. An operation may reuse a value already in a register, be optimized away, or overlap with other operations.

```mermaid
flowchart LR
    A["Thread instruction"] --> B["CPU core / registers"]
    B -->|"Needs load / store"| D{"Data already in cache?"}
    D -->|"Hit"| E["Data served near CPU"]
    D -->|"Miss"| F["Search other cache level or RAM"]
    F --> E
    E --> G["Compute on operands"]
    G --> H["Keep result in register or store"]
```

## 7. Two Examples Showing How Memory Access Structure Affects Speed

### 7.1. Traversing a Matrix According to How Data Is Laid Out

Suppose there is an `N × N` matrix `M` of numbers, **stored contiguously by row (row-major)**. Both pseudocode snippets below compute the sum of `N²` elements and both have algorithmic complexity `O(N²)`:

```text
# A: step through adjacent elements within the same row
sum = 0
for row = 0 .. N-1:
    for col = 0 .. N-1:
        sum += M[row][col]

# B: jump across rows before reading the neighboring element
sum = 0
for col = 0 .. N-1:
    for row = 0 .. N-1:
        sum += M[row][col]
```

Given the assumed row-major storage, **A usually has better spatial locality**: one fetched cache line can supply multiple consecutive elements. **B** has large address strides, easily causing many cache line fetches and reducing cache efficiency, especially when the matrix exceeds useful cache capacity.

Measured results still depend on matrix size, data type, cache, hardware prefetching capability, and compiler optimizations. If the data structure is stored column-major, the conclusion about traversal order can reverse. This is a lesson about **data layout and access patterns**, not a syntax rule for a specific language.

### 7.2. Multiple Threads Updating Nearby Data

Suppose two threads run on two different cores. Each thread increments its own separate counter; logically, they do not need to modify the same variable. However, if the two counters sit within the **same cache line**, each write can force the cores to exchange ownership of the cache line and invalidate the old copy. That phenomenon is called **false sharing**.

```text
One cache line (illustrative):
+-----------------------------------------+
| counter_of_thread_A | counter_of_thread_B |
+-----------------------------------------+
       core A writes         core B writes
```

False sharing can degrade performance even though each counter has its own owning thread. Some mitigations include aggregating updates locally, placing counters on separate cache lines when worthwhile, or reducing write frequency. One must weigh the increased memory cost; **do not add padding arbitrarily** without confirming the cause via measurement.

### 7.3. Synchronization Across Cores Is Not Just "Data Has Entered Cache"

CPU cores need **cache coherence** mechanisms to maintain appropriate consistency between copies of cache lines. However, coherence **does not automatically replace** mutexes, atomics, or *memory ordering* rules that multithreaded programs must follow. Two reads/writes to the same data without synchronization can cause data races under the relevant execution model, even when hardware provides coherence.

Two questions should be separated: **"Where is the data, and how fast does it reach the CPU?"** belongs to the memory hierarchy; **"Which value is another thread allowed to observe, and in what order?"** belongs to consistency and synchronization mechanisms. Confusing these two problems often leads to hard-to-reproduce concurrency bugs.

## 8. Connection to the Operating System and Runtime Behavior

These four components explain many phenomena observed while software is running:

| Phenomenon | Related Mechanisms | Analysis Direction |
|---|---|---|
| CPU continuously busy computing | Instruction execution, CPU core resources, thread count | Examine algorithm, workload volume, core utilization, parallelizability |
| CPU frequently waiting for data | Cache misses, RAM latency, memory bandwidth | Examine data layout, access order, working set, and cache miss metrics if available |
| Process memory grows, stuttering occurs | Page allocation, page reclamation, page faults, swap | Check resident memory, RAM pressure, page fault counts, and I/O |
| Excessive thread switching | OS must schedule and preserve execution state | Check contention, thread count, context switch count; cache/TLB may also be affected |
| More cores, but performance does not scale | Sequential work, synchronization, cache/bandwidth contention | Analyze parallelism, locks, false sharing, and shared resources |

Distinguish three cases often lumped together as "CPU is slow":

- **CPU-bound:** speed is limited primarily by the capacity to execute computations or instructions.
- **Memory-bound:** speed is limited primarily by latency/bandwidth in delivering data to the processor.
- **I/O-bound:** the program is waiting on devices, network, or I/O operations; increasing CPU clock speed may not help.

These categories are **diagnostic labels for the dominant bottleneck**, not immutable labels of a program. An application can shift from CPU-bound to memory-bound when changing data size or machine configuration. When optimizing, measure actual workload; low CPU utilization does not by itself prove the application is waiting on RAM, because it could also be waiting on locks, I/O, or scheduling.

## 9. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "The CPU only does math; RAM runs the program itself." | The CPU executes instructions; RAM holds contents to be accessed and does not execute program code on its own. |
| "A variable always resides in RAM." | A value may be in a register or cache, or may be optimized away; addressed data still belongs to the program's memory model. |
| "The stack is in registers; the heap is in RAM." | Stack and heap are both logical regions in the address space; `SP` is merely a register holding the stack pointer. |
| "A cache miss means having to read from SSD." | A CPU cache miss can be resolved by another cache level or RAM; SSD access belongs to I/O cases such as a page fault requiring data load. |
| "Every CPU has exact L1, L2, L3 levels and a 64-byte cache line." | That is a common configuration, not a mandatory standard. |
| "Memory has cache coherence, so locks or atomics aren't needed." | Coherence and synchronization/memory ordering solve different requirements. |
| "A context switch always clears the entire CPU cache." | Context switching swaps required thread state; cache contents may remain or be replaced by system activity, and are not wiped completely by default. |
| "More RAM or more CPU cores always makes every program faster." | Benefit only occurs when RAM capacity, parallelism, or the corresponding resource is the actual bottleneck. |

## 10. Connecting the Layers into a Unified Picture

When a program runs, the operating system organizes **processes, threads, and address spaces**; CPU cores execute the **machine instructions** of threads; **registers** hold immediate state/operands; **CPU cache** helps reuse instructions and data near the core; **RAM** holds code and data pages the system needs. When data is unavailable at one level, hardware or the OS must handle fulfilling the request, and that cost can dominate performance.

When reading a symptom such as "the program is slow", determine whether it is **computing**, **waiting on memory**, **waiting on I/O**, or **waiting on concurrency resources** before optimizing. Correctly understanding the roles of the CPU, registers, RAM, and cache is the foundation for explaining the runtime behavior of any program or software, independent of the programming language that produced it.
