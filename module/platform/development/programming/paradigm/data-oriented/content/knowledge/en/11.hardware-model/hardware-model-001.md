# From Program Instructions to Data Read and Written by the CPU

## Lesson Objectives

In **Data Oriented Programming**, deciding which fields to place next to each other is not only about data types or code aesthetics. It is about a very concrete question: **what data does the CPU actually have to fetch, from where, how many times, and in what order to complete the work?**

The **Hardware Model** chapter provides the bridge between language-level algorithms and actual operations on the machine. A seemingly simple statement such as `total += items[i].price` may involve bounds checking, address calculation, memory reads, loading data into registers, addition, and storing results. However, these steps **do not have a fixed one-to-one mapping** in every program: compilers, JITs, and CPUs can optimize, reschedule, or eliminate operations as long as observable semantics are preserved.

After this lesson, you will be able to:

1. Distinguish between **values in source code**, **machine instructions**, **registers**, **virtual memory**, and **data in cache/DRAM**.
2. Describe the meaning of **load/store** operations, address calculation, cache lines, cache hits/misses, and access latency.
3. Explain why **sequential**, **strided**, or **pointer-chasing** access patterns often have different performance characteristics.
4. Relate **Array of Structures (AoS)** and **Structure of Arrays (SoA)** data layouts to locality and batch/SIMD processing potential.
5. Recognize issues of **multi-core execution, cache coherence, memory ordering, and synchronization**, avoiding the misconception that coherent caches automatically make a program thread-safe.
6. Measure a transformation with representative data, distinguishing real gains from intuition or overly simplistic benchmarks.

> The examples use TypeScript/JavaScript, machine-instruction-level pseudocode, and a short C snippet to clarify contiguous memory regions. All numbers such as cache line size, CPU cycles, and memory page size **depend on the architecture and environment**; examples will explicitly note when illustrative assumptions are used rather than treating them as universal laws.

## 1. From Source Code to Machine Operations

Consider a function that computes the sum of an array of numbers:

```ts
function sum(values: Float64Array): number {
  let total = 0;
  for (let i = 0; i < values.length; i++) {
    total += values[i]!;
  }
  return total;
}
```

To the programmer, this function consists of a loop, an element read, and accumulation. To the execution environment, the work may pass through the following layers:

```mermaid
flowchart TD
    A["TypeScript source code"] --> B["Transpiled to JavaScript"]
    B --> C["JavaScript engine: parsing, interpretation / JIT"]
    C --> D["Machine instructions for target CPU architecture"]
    D --> E["CPU: fetch, decode, execute instructions"]
    E --> F["Registers and arithmetic operations"]
    E --> G["Data access instructions: load / store"]
    G --> H["Cache, virtual memory, RAM"]
    H --> G
```

There are three important points:

- **TypeScript does not run directly as CPU instructions.** In common workflows, TypeScript code is transpiled to JavaScript; the JavaScript engine decides how to execute it, potentially using interpretation and JIT compilation. Different engines and versions can emit different machine code.
- **The same high-level operation has multiple valid execution strategies.** The engine may keep the accumulator variable in a register, eliminate certain checks once proven safe, vectorize certain operations, or deoptimize when type assumptions no longer hold.
- **Machine instructions and DRAM accesses are two different levels.** A load instruction may be served by a cache close to the CPU; the data may already be in a register; or the CPU may have to wait across multiple memory levels. Not every `values[i]` in source code turns into a DRAM read.

With ahead-of-time compiled languages such as C/C++ or Rust, many decisions mapping down to machine code are made by the compiler before the program runs. Even so, the CPU still performs microarchitectural execution underneath, including instruction prefetching, branch prediction, and out-of-order execution within the bounds permitted by the architectural model.

## 2. Load, Store Instructions, and Registers

The CPU computes primarily on data residing in **registers** or operands supported by the instruction set architecture. In a typical program, data larger than register capacity must reside in some memory region.

- **Load:** brings a value from a memory address the program is permitted to access into a location where the CPU can compute on it, typically a register.
- **Arithmetic/logic:** adds, multiplies, compares, or performs vector operations.
- **Store:** writes a value from the CPU back to a memory address according to the rules of the architecture and memory subsystem.

A C example helps illustrate contiguous array element addressing:

```c
#include <stddef.h>
#include <stdint.h>

int32_t add_one(const int32_t *a, size_t i) {
    return a[i] + 1;
}
```

If `sizeof(int32_t) == 4`, the address of the `i`-th element is logically computed as:

```text
address(a[i]) = base_address(a) + i × 4 bytes
```

A **pseudocode** instruction sequence, not a guaranteed compilation output for a specific CPU:

```text
LOAD    r1, [base + index * 4]   ; read a[i]
ADD     r1, r1, 1                ; add 1
RETURN  r1                       ; result may reside in a register
```

In a function that only returns a value, there is **no need** to write the incremented element back to the array. If the intent is to modify the array, the source code must state that explicitly:

```c
void increment_at(int32_t *a, size_t i) {
    a[i] += 1;
}
```

In that case, typical execution also includes a **store** operation to the address of `a[i]`. The compiler may choose an architecture-specific read-modify-write instruction or another instruction sequence. You must not infer atomicity or thread safety under concurrent writes merely from seeing a `+=` operation in source code.

### Registers Are Not Synonymous with Source Variables

A variable `total` may be kept in a register throughout a loop; sometimes the compiler must temporarily move it out to memory (*spill*) if registers are scarce or due to other constraints. CPUs have integer, floating-point, and/or vector registers depending on the architecture. Programmers usually do not directly mandate which variables must go into registers; that decision belongs to the compiler toolchain, ABI, and execution context.

**Conclusion:** looking at the number of lines of code is not enough to know how much data a program must load. You need to examine the accessed data, its layout, the compiler/runtime, and the actual number of operations.

## 3. Virtual Addresses, Memory Pages, and the TLB

When running under a general-purpose operating system, programs typically work with **virtual addresses**. These addresses are not necessarily physical addresses in DRAM.

The operating system and hardware manage the mapping from virtual address pages to physical pages. A common page size on many systems is **4 KiB**, though page sizes vary and large pages also exist.

```text
CPU generates virtual address
       │
       ▼
TLB looks up recent address translation
       │
       ├── TLB hit ──► mapping information already available
       │
       └── TLB miss ─► page table lookup (page walk)
                         │
                         ▼
               physical address / permission check
                         │
                         ▼
               access cache/memory hierarchy
```

The **TLB (Translation Lookaside Buffer)** caches address translation information. If the working set spans too many pages and the access pattern is scattered, the TLB miss rate can rise. The CPU may then have to perform additional page-table lookups; some structures supporting address translation also have their own caches.

Not every TLB miss triggers a DRAM read: page-table data may already reside in cache. Conversely, a **page fault** differs from a TLB miss: a page fault occurs when translation or access permissions require operating system handling, for example when a page is not yet mapped appropriately. These two terms should not be used interchangeably.

### Why Does This Matter for Data Oriented Programming?

A loop stepping sequentially through a contiguous numeric array typically traverses pages in a regular manner. A scattered graph of objects can send the CPU across many different pages and increase address translation overhead. However, you cannot conclude the exact penalty from a data diagram alone: allocation, the memory allocator, page size, and the actual system's caches all have an effect.

## 4. The Memory Hierarchy: Fast, Close, and Bounded

To reduce waiting on off-chip memory, modern CPUs typically have multiple storage levels close to the execution units:

| Component | General Role | Notes |
| --- | --- | --- |
| **Registers** | Hold operands and active computation results | Very small capacity; fast but depends on instructions and dataflow |
| **L1 cache** | Cache closest to the CPU core, often split into instruction and data | Small, prioritizes low latency |
| **L2 cache** | Intermediate cache, typically larger than L1 | Size and sharing vary by CPU |
| **L3 / Last-Level Cache** | Final cache level before main memory, may be shared | Not every CPU has the same number of levels |
| **DRAM** | Holds most active application data | Large capacity; latency is typically higher than cache |
| **SSD / storage** | Persistent data, not a CPU cache | Loaded into memory by the OS/application before typical CPU processing |

Mental diagram:

```text
         CPU
      Registers
          ⇅
       L1 cache
          ⇅
       L2 cache
          ⇅
   L3 / last-level cache
          ⇅
         DRAM
          ⇅
  Storage via OS
```

A **cache hit** occurs when an access request is satisfied at the cache level being examined. A **cache miss** occurs when that level does not hold the data and must fetch it from a lower level or elsewhere in the system. Data may be transferred between levels in blocks rather than individual object fields according to application semantics.

Latency, bandwidth, and cache sharing topology depend on the CPU. You should not memorize a table saying "L1 is always N cycles, RAM is always M cycles" and treat it as a universal constant across all platforms.

### Cache Lines: CPUs Typically Transfer Data in Blocks

On **many** common CPUs, a cache line is **64 bytes**. Using that assumption for an example, if a `Float64Array` contains contiguous 64-bit numbers, one 64-byte line holds:

\[
64\ \text{bytes} \div 8\ \text{bytes/element} = 8\ \text{elements}.
\]

```text
Assumption: 1 cache line = 64 B, array aligned to line boundary

Address ...       line 0
                 ┌──────────────────────────────────────┐
Float64Array:    │ v0 v1 v2 v3 v4 v5 v6 v7              │
                 └──────────────────────────────────────┘
                   8 B per element

                 line 1
                 ┌──────────────────────────────────────┐
                 │ v8 v9 v10 v11 v12 v13 v14 v15         │
                 └──────────────────────────────────────┘
```

When reading `v0`, the hardware may load the line containing `v0 ... v7` into cache. If the loop continues reading `v1` through `v7`, many accesses may be served from the recently loaded line, depending on cache state and contention with other data.

The example above **does not** guarantee that every 8 elements incur exactly one physical memory access: alignment, prefetching mechanisms, cache levels, write permissions, multi-core sharing, and line eviction can all complicate the picture.

## 5. Temporal and Spatial Locality

Two concepts frequently appear when explaining access speed:

- **Spatial locality:** if an address is read, the program will soon read nearby addresses.
- **Temporal locality:** if a value is read, the program will soon read that same value again.

Sequential read example:

```ts
function sumSequential(values: Float64Array): number {
  let total = 0;
  for (let i = 0; i < values.length; i++) {
    total += values[i]!;
  }
  return total;
}
```

Strided read example:

```ts
function sumWithStride(
  values: Float64Array,
  stride: number
): number {
  if (!Number.isSafeInteger(stride) || stride <= 0) {
    throw new Error("stride must be a positive integer");
  }

  let total = 0;
  for (let i = 0; i < values.length; i += stride) {
    total += values[i]!;
  }
  return total;
}
```

If `stride = 1`, both functions scan every element. If `stride = 16`, the second function **only samples a small fraction of the dataset**, so its runtime cannot be compared against `sumSequential` to declare it faster or slower for the same work. To study the effect of locality, you must design workloads with the same amount of computation and a comparable set of elements, such as visiting the entire dataset in different orders.

In code with nested objects, an operation like `order.lines[i].unitPriceVnd` may need to follow one or more references before retrieving the value. With a contiguous numeric array, a loop can read through memory more regularly. However, a JavaScript engine may optimize object shapes and property accesses; object data is not necessarily scattered completely in the exact way we draw it on paper.

### Random Access and Data Dependencies

A linked chain can force each step to wait for the load result of the previous step:

```text
read node A.next
      ↓
learn address of node B
      ↓
read node B.next
      ↓
learn address of node C
```

This is a **data dependency**. It is difficult for the CPU to issue the next load early when it does not yet know its address. In a sequential array scan, the addresses of subsequent elements are easier to predict; the hardware can prefetch or keep multiple memory requests in flight, depending on the architecture.

Outcomes depend on dataset size. A small linked list that fits entirely in cache can respond very quickly; a huge array with complex access patterns is not guaranteed to be better for every operation.

## 6. Reading Data Is Part of Algorithmic Cost

`O(n)` complexity states that the number of operations grows proportionally with `n` in the analytical model. It **does not** tell you how many bytes each operation moves or how long it waits.

Two algorithms with the same `O(n)` complexity can differ in:

- **Actual data read:** only one needed field, or unused fields as well?
- **Number of cache lines / memory pages touched:** contiguous or scattered data?
- **Number of dependent accesses:** can the CPU overlap loads?
- **Allocations, type checks, or property lookups:** runtime overhead.
- **Memory writes and regions kept coherent:** especially important across multiple cores.

The **working set** is the portion of data a program actively uses over a period of time. If the working set fits comfortably within a cache level, the program can run faster than when data is continually evicted and reloaded at that level. However, nominal cache capacity does not mean the entire cache is dedicated to a single function; the operating system, other threads, and other applications share the resource.

### A Conditional Quantitative Example

Suppose a task only needs to read an 8-byte `price` field across **1,000,000 rows**. If stored as a contiguous column:

```text
1,000,000 × 8 B = 8,000,000 B ≈ 7.63 MiB
```

That is the **minimum element payload of the column** (excluding overhead and intermediate cache levels); it is not a guarantee of the exact bytes moved between CPU and DRAM. In a row-based structure containing multiple fields, the amount of data brought into cache may be larger if unneeded fields share the same cache line or if retrieving the price requires following multiple references. To know the real difference, you must measure on the chosen representation.

## 7. AoS and SoA: Changing Which Bytes the CPU Touches

**Array of Structures (AoS)** groups the fields of the same record together. **Structure of Arrays (SoA)** groups the values of the same field together.

Motion simulation example: each entity has coordinates `x`, `y` and velocities `vx`, `vy`. The task only needs to update `x += vx * deltaTime`.

Conceptually, AoS:

```text
entity 0: x0 y0 vx0 vy0
entity 1: x1 y1 vx1 vy1
entity 2: x2 y2 vx2 vy2
...
```

SoA:

```text
x:  [x0, x1, x2, ...]
y:  [y0, y1, y2, ...]
vx: [vx0, vx1, vx2, ...]
vy: [vy0, vy1, vy2, ...]
```

In SoA, a scan loop only needs to read `x` and `vx` contiguously; it may avoid loading `y` and `vy` into cache for this task.

### Runnable TypeScript Example Comparing Correctness

```ts
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

function stepAoS(
  particles: readonly Particle[],
  dt: number
): Particle[] {
  return particles.map((p) => ({
    ...p,
    x: p.x + p.vx * dt,
  }));
}

type ParticlesSoA = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function stepSoA(
  p: ParticlesSoA,
  dt: number
): ParticlesSoA {
  const n = p.x.length;
  if (
    p.y.length !== n ||
    p.vx.length !== n ||
    p.vy.length !== n
  ) {
    throw new Error("Columns must have the same length");
  }

  const nextX = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    nextX[i] = p.x[i]! + p.vx[i]! * dt;
  }

  // Unchanged columns are intentionally shared.
  // Callers must uphold the contract not to write to these columns.
  return { ...p, x: nextX };
}

const aoS: readonly Particle[] = [
  { x: 1, y: 2, vx: 3, vy: 0 },
  { x: 5, y: 6, vx: -1, vy: 2 },
];

const soA: ParticlesSoA = {
  x: new Float64Array([1, 5]),
  y: new Float64Array([2, 6]),
  vx: new Float64Array([3, -1]),
  vy: new Float64Array([0, 2]),
};

const afterAoS = stepAoS(aoS, 2);
const afterSoA = stepSoA(soA, 2);

console.log(afterAoS.map((p) => p.x)); // [7, 3]
console.log(Array.from(afterSoA.x));   // [7, 3]
```

Both functions produce the same result for `x` on the illustrative input. Both create new results without mutating the original coordinates. `stepAoS` allocates a new object for **every** particle; `stepSoA` allocates one new `x` buffer and reuses the `y`, `vx`, and `vy` buffers. Those are two different allocation policies, not just different byte layouts.

If the task is granted exclusive ownership of the buffers and does **not** need to retain the old version, an in-place SoA update can be used:

```ts
function stepXInPlace(
  x: Float64Array,
  vx: Float64Array,
  dt: number
): void {
  if (x.length !== vx.length) {
    throw new Error("Length mismatch");
  }

  for (let i = 0; i < x.length; i++) {
    x[i] = x[i]! + vx[i]! * dt;
  }
}
```

This function **mutates the input data**, so it should only be used when the contract explicitly establishes write ownership, buffer lifetime, and that no reader requires the previous snapshot. This is why memory optimization must go hand-in-hand with ownership/aliasing analysis; `subarray()` creates a view over the same buffer, whereas `TypedArray.prototype.slice()` copies elements.

### Do Not Treat AoS/SoA as an Absolute Rule

| Question | AoS May Fit Better | SoA May Fit Better |
| --- | --- | --- |
| What does the read path need? | Reading many fields of each entity | Scanning a few fields across many entities |
| Need to add/remove entities? | Can be represented conveniently with objects | Requires updating the same position across multiple columns |
| Random access to a single entity? | Easy to fetch all related data | May require multiple accesses across columns |
| Repeated numerical loops? | May still be fast enough | Worth testing due to contiguous data and uniform types |
| Source from JSON / DB? | May closely match the initial shape | Has conversion and synchronization cost |
| Need SIMD? | Depends on actual layout | Contiguous numeric columns are often more favorable |

In JavaScript, an array of objects **is not guaranteed** to have a physical layout like a C `struct[]`. It is an AoS representation at the logical level; the runtime may place metadata, elements, and objects in different memory regions. By contrast, `Float64Array` stores numeric elements in a contiguous memory region with fixed element size, though access costs still depend on the engine and architecture.

## 8. Control Instructions: Branches, Dependencies, and SIMD

It is not only cache that affects performance. The CPU also has to execute branches, arithmetic operations, and dependency chains.

### Branching and Branch Prediction

```ts
function sumPositive(values: Float64Array): number {
  let total = 0;
  for (let i = 0; i < values.length; i++) {
    if (values[i]! > 0) {
      total += values[i]!;
    }
  }
  return total;
}
```

A CPU can perform **branch prediction** to continue executing before the branch condition outcome is known. If it mispredicts, part of the speculative work must be discarded and the instruction stream redirected. Data patterns with hard-to-predict conditions sometimes slow down a loop; however, a compiler may convert conditions into branchless selection operations depending on the case.

You should never "optimize" by removing business checks or altering the algorithm without verifying correctness and measuring effectiveness. The number of branches in source code does not correspond directly to the number of actual machine branch instructions.

### Data Dependencies and Instruction-Level Parallelism in the CPU

An accumulation loop:

```text
total_1 = total_0 + v0
total_2 = total_1 + v1
total_3 = total_2 + v2
```

There is a dependency chain across results. A compiler may use multiple accumulators, unroll the loop, or vectorize when numerical semantics permit. With floating-point numbers, changing addition order can alter bit-level results due to rounding; the language and compiler flags determine which transformations are valid.

### SIMD: One Instruction Operating on Multiple Elements

**SIMD (Single Instruction, Multiple Data)** executes one operation across multiple data elements in the lanes of a vector register. Conceptually, a vector register holding four numbers:

```text
a = [1, 2, 3, 4]
b = [5, 6, 7, 8]
a+b → [6, 8, 10, 12]
```

Lane count, vector width, and instruction sets depend on the CPU. SoA often helps keep processed elements adjacent, creating favorable conditions for the compiler to emit vector loads or auto-vectorize. However, **merely using a `TypedArray` does not guarantee the JavaScript engine emits SIMD instructions**, and not every loop is easy to vectorize (data dependencies, branches, numeric types, alignment conditions, or arithmetic rules can get in the way).

**ECS (Entity–Component–System)** and **batch processing** often organize systems around component groups and the datasets they scan. Those access patterns can support cache efficiency and SIMD, but an architecture name alone does not produce speedup. You must examine which fields each system actually reads and inspect every data transfer.

## 9. Multi-Core Reads and Writes: Cache Coherence Is Not a Lock

When multiple CPU cores share memory, each core may have its own private cache. The hardware requires a **cache coherence protocol** so cores coordinate ownership/versions of cache lines during reads and writes.

This does not mean every thread automatically sees all operations in the same order, nor does it make multi-step read-modify-write sequences atomic.

Suppose two threads both want to add 1 to a counter:

```text
Initial value count = 0

Thread A: read count = 0
Thread B: read count = 0
Thread A: compute 1
Thread B: compute 1
Thread A: write 1
Thread B: write 1

The result may be 1 instead of 2 without coordination.
```

To guarantee the right result, you need language/runtime synchronization mechanisms such as mutexes, atomic read-modify-write operations, or a single-writer-per-datum architecture.

In JavaScript, synchronous code on a single event loop does not mean all concurrency cases are solved: asynchronous operations can interleave across `await`; when using Workers and `SharedArrayBuffer`, memory regions can actually be shared between agents.

### Atomic Example with SharedArrayBuffer

```ts
// In an environment supporting SharedArrayBuffer and Atomics.
// An Int32Array can be accessed by multiple workers over the same buffer.
const shared = new SharedArrayBuffer(4);
const counter = new Int32Array(shared);

Atomics.add(counter, 0, 1);
Atomics.add(counter, 0, 1);

console.log(Atomics.load(counter, 0)); // 2
```

`Atomics.add` guarantees an atomic read-modify-write under JavaScript's memory model for supported elements. The example above only runs two sequential additions to illustrate the API; a real multi-worker test also needs to spawn workers, share the buffer, and await their completion.

**Atomics do not automatically protect every related structure.** If a business decision needs to inspect two fields and update three fields as a transaction, a single `Atomics.add` on one slot is not enough. You must choose appropriate boundaries and synchronization protocols.

### False Sharing

Two threads may write to **two different variables** that happen to sit on the same cache line. As each core writes repeatedly, the line may have to transfer ownership or be invalidated multiple times even though the two threads do not contend on the same logical value. This phenomenon is called **false sharing**.

Solutions may include partitioning data per thread, working on private buffers and merging afterward, or aligning/padding write regions in environments that allow layout control. In return, padding increases memory footprint and may hurt locality for other reads; you must measure before applying it.

## 10. Intersection Between Immutable Data and Cache Utilization

Immutability helps programmers know which version a reader is using. However, "immutability" is not a direct hardware effect:

- **Immutable snapshots** allow multiple readers to share the same data without a writer modifying it mid-read, provided the contract is enforced.
- **Copy-on-write / structural sharing** creates new copies for changed parts while keeping unchanged parts. That reduces the number of objects copied, though node locality must also be considered.
- **A mutable buffer exclusively owned by one task** can be faster and simpler when processing a large batch. Once completed and published, readers can treat it as a read-only snapshot by contract.
- **Persistent data structures** preserve multiple versions but can introduce extra levels of indirection. Their cache impact must be weighed against history retention needs.

Example pipeline:

```text
Input data with contract
      │
      ▼
Convert to numeric columns when needed
      │
      ▼
Task A exclusively owns output buffer
      │  writes in one pass by batch
      ▼
End write phase, publish version
      │
      ├── Reporting reader scans data
      └── Simulation / display reader
```

The key point is **ownership transfer boundaries and publication timing**, not turning every operation into a new allocation. If buffers are actually shared concurrently across workers, publishing data also requires proper memory synchronization according to the execution environment.

## 11. How to Measure to Avoid Intuition-Driven Optimization

A useful benchmark does more than time a loop. It must reflect **the workload the real application actually has to perform**.

### Step 1 — Preserve Correctness and Equivalent Work

Before comparing AoS and SoA, run with the same data, same formulas, and same numeric rules, and verify that results match. For floating-point numbers, define an acceptable tolerance if one version alters addition order; never use a benchmark as an excuse to ignore business discrepancies.

If one version reads only 1/16 of the elements, it cannot be compared directly against a version that reads the entire dataset.

### Step 2 — Measure Both Conversion and Usage

```text
Option A: construct AoS → process AoS N times
Option B: construct AoS → convert to SoA → process SoA N times

Total time = construction/normalization + conversion + processing + synchronization cost
```

If the data is already stored natively in columnar form, conversion cost may not appear in the measured runtime. Conversely, if every request receives JSON objects, omitting the cost of building SoA from the measurement will yield overly optimistic conclusions.

### Step 3 — Control Confounding Variables

- Warm up the JIT engine appropriately; do not treat the first run as representative.
- Run multiple iterations and report the distribution of results rather than a single best number.
- Use sufficiently large datasets and realistic value distributions; test both cache-resident and cache-exceeding sizes.
- Check the impact of garbage collection, allocations, memory footprint, and other tasks running on the same machine.
- Ensure results are actually consumed so optimizers do not eliminate computations with no observable effect.
- Compare on the same runtime, CPU architecture, and environmental conditions; record key versions.
- When suitable tools exist, use profilers and hardware performance counters to observe cache misses, branches, bandwidth, or allocation costs. Pay attention to sampling methods and tool permission limits.

### Step 4 — Ask Specific Hardware Questions

| Practical Observation | Hypothesis to Verify | Direction to Test |
| --- | --- | --- |
| Scanning one column across many objects is slow | Loading unused data or chasing multiple references | Try a SoA column projection and measure conversion too |
| Time jumps sharply on larger data | Working set exceeds cache or many page/TLB misses | Test varying array sizes, profiler |
| Random pointer traversal is slow | Dependent loads and cache misses | Try contiguous indices/arrays while preserving algorithm correctness |
| Multiple workers writing nearby regions are slow | False sharing or bandwidth contention | Try separating write regions and merging later |
| Loop has many hard-to-predict branches | Branch misprediction | Try grouping data without changing algorithm semantics |
| SoA is fast in the loop but slower overall | High conversion/allocation cost | Measure the full pipeline and scan count |

**Every row is a hypothesis**, not a guaranteed diagnosis. Profiling and measurements must confirm the root cause before changing architecture.

## 12. End-to-End Exercise: Processing One Million Data Units

Suppose a simulation system has **1,000,000 particles**. Each particle holds `x`, `y`, `vx`, `vy` as four 64-bit numbers. Each tick updates `x` and `y`.

### Numeric Data Estimate

**Raw element payload**, ignoring object headers and alignment:

\[
1{,}000{,}000 \times 4 \times 8
= 32{,}000{,}000\ \text{bytes}
\approx 30.5\ \text{MiB}.
\]

This is the payload of four `Float64Array` columns. One million JavaScript objects may require more because of references, headers, and how the engine stores objects; you cannot deduce the exact size of AoS objects from the 32 MB calculation.

If only updating `x`, SoA lets the loop focus on the `x` and `vx` columns. If updating both `x` and `y`, all four columns may be used. SoA's advantage varies with **which fields are actually read and written**.

### Questions Before Optimizing

1. Is the previous tick's `x` needed for another system to read? If so, double buffering, snapshots, or a versioning policy is required.
2. Are particles processed independently or do they interact with one another? Proximity interactions and neighbor searches can create access patterns very different from contiguous column scans.
3. Can batches be split into non-overlapping index ranges? If so, each task can write to its own region.
4. Which components are read by ECS systems? If rendering only needs positions, there is no need to feed all physics data into the render pipeline.
5. How often does the cost of converting data from storage/API into numeric buffers occur?
6. Have you tested correctness before and after moving to SIMD operations, especially with floating-point arithmetic rules?

This is an example for forming memory hypotheses; without benchmark data, you **cannot conclude** that SoA is faster by a fixed multiple.

## 13. Self-Study Exercises and Reflection Questions

**Exercise 1 — Load/store.** For `a[i] += 1` in C, explain what read and write operations can occur. Compare with `return a[i] + 1`. Why can you not conclude that one C statement maps to exactly three machine instructions in every compilation?

**Exercise 2 — Cache line.** Assume a 64-byte line, each `Float64Array` element is 8 bytes, and the array is aligned to a line boundary. How many elements fit in one line? How many payload bytes does a 1,024-element array occupy, and what is the ideal minimum number of lines if scanning the entire array? *Verification answer:* 8 elements/line, 8,192 bytes, 128 lines (counting payload and the stated alignment assumption only).

**Exercise 3 — Address translation flow.** Distinguish **TLB miss**, **cache miss**, and **page fault**. Why can these three phenomena not be lumped together as "the CPU must read RAM"?

**Exercise 4 — AoS/SoA.** Consider a set of particles with `x`, `y`, `vx`, `vy`. Write two variants that update only `x`: one using an array of objects, one using `Float64Array`. State the rules for keeping the same index across columns belonging to the same particle and buffer ownership.

**Exercise 5 — Conditional byte counting.** With 1,000,000 `Float64` elements, how many payload bytes does column `x` have? If scanning `x` and `vx`, what is the total payload of the two columns? *Answer:* 8,000,000 bytes per column; 16,000,000 bytes for two columns, not an actual measured DRAM bandwidth number.

**Exercise 6 — Concurrency.** Two workers want to increment two different counters on the same `SharedArrayBuffer`. Distinguish logical contention, lost updates, and false sharing. When is `Atomics` needed, and when should you partition or use separate buffers?

**Exercise 7 — Performance measurement.** Design a benchmark to test the claim "SoA is better than AoS when processing two fields repeatedly." Specify the data volume, equivalent computation, number of scans, warm-up, conversion cost, and how output is verified. What measurement result would make you decide **not** to switch to SoA?

## Key Takeaways

A line of source code does not correspond to a single DRAM access. The path from code to the values the CPU processes passes through **the runtime/compiler, machine instructions, registers, virtual addresses, TLB, cache levels, and main memory**. Performance depends on which bytes are touched, access patterns, data dependencies, branches, bandwidth, write permissions, and multi-core sharing.

**Data Oriented Programming** thinking helps choose representations based on usage contracts: data should be laid out so important operations can read and write the necessary fields conveniently, consistently, and measurably. **AoS, SoA, ECS, batching, and SIMD are tools, not ends in themselves.** Ensure correctness and data ownership first, formulate hardware hypotheses second, and measure the entire pipeline to decide whether to optimize.
