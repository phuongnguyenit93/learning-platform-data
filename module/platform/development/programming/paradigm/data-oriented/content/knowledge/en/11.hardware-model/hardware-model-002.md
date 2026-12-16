# Registers, Multi-Level Caches, and Main Memory

## Learning Objectives

After this lesson, you will be able to:

1. Describe the path of data through **CPU registers**, **L1/L2/L3 caches**, and **main memory (RAM/DRAM)** when a program reads and writes data.
2. Explain why **access latency**, **bandwidth**, **cache hit/miss**, **cache lines**, and **locality** affect performance, even when two algorithms share the same Big-O complexity.
3. Distinguish **virtual addresses, memory pages, and the TLB** from data caches, and understand **cache coherence, false sharing, and NUMA** at a design level.
4. Relate sequential, *strided*, random, and pointer-chasing access patterns to choosing **arrays, objects, AoS, SoA, and typed arrays**.
5. Organize processing into **batches**, reduce scans/allocations, and evaluate **SIMD and ECS** while protecting data contracts, precision, and ownership.
6. Write TypeScript examples illustrating contiguous data regions, controlled updates, two matrix traversal orders, and benchmark experiments.
7. Formulate measurable hypotheses verified with a profiler/benchmark before optimizing, without claiming any single memory layout is fastest across all CPUs, runtimes, and workloads.

---

## 1. Same \(O(N)\) Algorithm, Yet Why Do Speeds Differ?

Suppose you need to sum one million values. Two data representations:

- A contiguous sequence of numbers in a typed memory region, read in order.
- One million separate objects, each holding a number and a reference to the next object.

Both require reading \(N\) values, so both have **\(O(N)\)** complexity. Yet actual execution time can differ because of **where the CPU must fetch the data from**, whether it must wait for data to arrive, and whether upcoming data sits near the data just read.

A simple addition executes very fast once its operands are ready in registers. However, if an operand is not yet in cache, the processor must wait on farther memory tiers. In a large loop, **time spent waiting for data** can dominate the time spent performing the addition.

That is why Data-Oriented Programming (DOP) and Data-Oriented Design (DOD) often ask:

- What data is genuinely required for the computation?
- What structure holds it, and in what order is it traversed?
- Does it require traversing many objects or references?
- Is a loop reusing recently loaded data, or continually demanding fresh data?
- Is it creating many copies or temporary objects?
- Can work be batched to reduce overhead while keeping business semantics intact?

**The starting point is not "pick SoA or ECS."** Measure or identify the bottleneck first, then choose a structure suited to the hot access path.

## 2. The Big Picture: Storage Tiers Near and Far from the CPU

A simplified model of a modern computer system:

```mermaid
flowchart TD
    I["CPU instructions and execution units"] <--> R["CPU registers<br/>Values actively operated on"]
    R <--> L1["L1 cache<br/>Very close to the core"]
    L1 <--> L2["L2 cache<br/>Typically larger than L1"]
    L2 <--> L3["L3 / LLC cache if present<br/>May be shared across multiple cores"]
    L3 <--> M["Main memory RAM / DRAM"]
    M <--> S["SSD / storage subsystem<br/>Not part of the usual CPU cache path"]
```

**This diagram is a conceptual model**, not a mandatory physical description. On real CPUs:

- L1 is commonly split into an instruction cache and a data cache.
- L1/L2 are typically attached to a core or core cluster; L3/LLC may be shared or partitioned.
- Some CPUs have no L3, have different tier counts, or use cache topologies that do not follow a simple linear path.
- Memory controllers, prefetchers, core interconnects, and TLB levels can significantly affect performance.
- Data may be sourced from another core's cache depending on the coherence protocol; not every cache miss goes straight to DRAM.

Despite exceptions, the general principles are:

1. **Tiers closer to the CPU** have smaller capacity, typically lower latency, and are optimized for near-term reuse.
2. **Farther tiers** hold more data but are typically more expensive in access time.
3. Programs run well when they **capitalize on values already brought to closer tiers**, reducing waits on farther tiers.

### 2.1. Qualitative Comparison

| Tier | Typical Data | Scale / Characteristics | Notes |
|---|---|---|---|
| **Registers** | Operands, temporaries, addresses, SIMD results | Very few, tied to core and execution context | Compiler/CPU allocate them; subject to spilling |
| **L1 cache** | Recently used instructions/data | Small, very low latency | Commonly split into L1D and L1I |
| **L2 cache** | Larger working dataset | Larger than L1 on many CPUs, typically higher latency | Specific organization varies by CPU |
| **L3/LLC** | Data reused across cores or larger working sets | May be shared; not all CPUs have one | Sharing and inclusive/exclusive policies vary |
| **DRAM** | Heap, stack, application data, memory pages | Large capacity, higher latency than cache | Subject to bandwidth limits and page placement |
| **SSD** | Files, databases, durable data | Large capacity, fundamentally different from RAM | Not a CPU "cache level" |

**Do not pin a fixed nanosecond number to every tier.** Latency varies by architecture, clock frequency, power state, sequential vs. random access, contention, core count, and measurement method. For concrete optimization, consult CPU documentation and measurements on the deployment machine.

### 2.2. Distinguishing CPU Caches from Application Caches

Two meanings of "cache" are often mixed up:

- **CPU cache:** hardware holding copies of data/instructions close to the CPU; programs normally do not directly specify which cache line lives where.
- **Application cache:** a `Map`, Redis, or RAM-resident data avoiding external queries; the application designs expiration, refresh policies, and access control.

A `Map` used as a product cache **still has to be read by the CPU through the hardware memory hierarchy**. Reducing database calls via an application cache does not mean every `Map` lookup is an L1 cache hit.

## 3. Registers: Where Computations Use Operands

**Registers** are tiny, ultra-fast storage locations attached to the CPU's execution units. Arithmetic instructions typically operate on operands in registers, after which results may be kept there or stored back to memory.

Pseudocode example resembling a load/store architecture:

```text
load  r1, [address_x]    ; read x from memory into register r1
load  r2, [address_vx]   ; read vx into r2
mul   r3, r2, dt        ; multiply velocity by time step
add   r1, r1, r3        ; compute new position
store [address_x], r1   ; write result back to memory
```

This is **not assembly syntax for a specific ISA**. Many architectures also have vector instructions, fused multiply-add (*FMA*), and more complex operation encodings. The sole aim here is to show that **data must be brought to the compute unit**.

### 3.1. Registers Are Not Source-Code Local Variables

```typescript
function nextPosition(x: number, velocity: number, dt: number): number {
  return x + velocity * dt;
}
```

Having `x` and `velocity` as parameters **does not prove** they stay in registers at every moment. The compiler/JIT and CPU can:

- Keep values in registers across multiple instructions.
- Reload values from cache when needed.
- Compute and temporarily store values in another form after optimization.
- Fail to keep all values in registers if **register pressure** is too high.

When the number of simultaneously live values exceeds available registers, the compiler may **spill** some values to memory (typically in a stack frame or equivalent region), generating extra loads/stores. Therefore, "unrolling a loop into a giant expression with dozens of variables" is not automatically faster.

### 3.2. Scalar Registers and Vector Registers

CPUs may provide:

- **Scalar registers:** holding integer, address, or floating-point values depending on the ISA.
- **Vector/SIMD registers:** holding multiple elements to apply the same operation across a group of elements.

SIMD is worth considering when an algorithm performs **the same computation across many independent data items**. However, it requires suitable data layout, compatible numeric types, and compiler/runtime support. Packing more elements into a register will not solve bottlenecks if data is still waiting on DRAM or the algorithm has sequential dependencies between elements.

### 3.3. Do Not Assume Pure Transformations Are "Free"

Extracting small functions in DOP makes contracts clear and testable. Compilers can inline simple functions, yet there is no guarantee every call loses all overhead. Measure the actual execution path; prioritize correct design first, and optimize later if a profiler proves call overhead is significant.

## 4. L1, L2, and L3 Caches: The Active Working Dataset

**CPU caches** store copies of data or instructions from lower tiers. When a program requests an address, hardware attempts to serve it from an appropriate cache. If the data is already present in that cache at lookup time, it is a **cache hit**; if absent and needing retrieval elsewhere, it is a **cache miss**.

### 4.1. Cache Hit and Miss

A simplified path:

```mermaid
flowchart TD
    A["CPU needs data at address X"] --> B{"Is data already<br/>in a nearby cache?"}
    B -->|Hit| C["Return data to read instruction"]
    B -->|Miss| D["Search other caches / DRAM"]
    D --> E["Bring data block in<br/>per hardware policy"]
    E --> C
```

This model omits many details such as TLB, cache coherence, out-of-order execution, hardware prefetching, and concurrent outstanding memory requests. In practice, a miss can overlap with other work; **you cannot multiply the miss count by a fixed latency** and call that total runtime.

### 4.2. Why Have Multiple Levels?

You cannot build a single storage unit that is simultaneously huge, right next to the core, and ultra-low-latency at reasonable hardware cost. A multi-level hierarchy balances:

- **L1:** prioritizes low access time for the hottest data and instructions.
- **L2:** holds a larger working set, reducing trips to farther tiers.
- **L3/LLC:** can hold shared data or data reused across multiple cores.
- **DRAM:** holds most of the application's working memory.

Do not assume L3 is always shared across **the entire socket**, or that data in L1 is always duplicated in L2/L3. Inclusive, exclusive, and non-inclusive cache designs vary across microarchitectures.

### 4.3. Cache Lines: Hardware Usually Fetches in Blocks

Many common CPUs use **64-byte cache lines**, though this size is **not a universal rule**. We use 64 bytes as a conditional example.

If a loop uses a `Float32Array` (4 bytes per element), **a contiguous 64-byte region holds 16 float32 values**:

\[
64\ \text{bytes} \div 4\ \text{bytes/element} = 16\ \text{elements}
\]

When the CPU loads the block containing `x[0]`, nearby elements may reside in the same brought-in cache line. If the loop reads `x[1]`, `x[2]`, ..., the data is likely already in a close tier, depending on cache state and alignment.

If it reads `x[0]` and then jumps to a value 64 bytes away, each request may use very little data from a cache line. That is a sign of **poor spatial locality** when data is not already cached.

### 4.4. Placement in Cache and Eviction

Caches have finite capacity. When a large dataset is scanned, older cache lines can be evicted. In particular:

- **Capacity miss:** the working dataset exceeds the cache's useful retention capacity.
- **Conflict miss:** multiple addresses compete for the same cache locations due to mapping rules.
- **Compulsory/cold miss:** first access to data not yet brought into the cache.

These three categories are an **analytical model**, not three hardware counters guaranteed to be reported separately. Profilers typically report cache misses, stalls, or related counters; inferring the cause requires correlating with the workload.

Whether a cache line stays or gets evicted also depends on *associativity*, replacement policy, and specific architecture. You do not need to simulate the exact cache replacement algorithm to decide whether a loop should traverse sequentially or randomly.

### 4.5. Reading and Writing to Cache

Caches do not only serve reads. A store instruction may update a cache line, marking it **dirty** to be written back to a lower tier under a **write-back** policy, or follow another mechanism such as write-through. Writing to a region not currently cached may trigger **write-allocate**, depending on the design and access type.

Therefore, do not estimate DRAM traffic by naively counting "one write = one transfer of the element's byte size." Cache-line granularity, coherence, write allocation, evictions, and streaming stores can make actual traffic differ from program-level bytes read/written.

## 5. Main Memory (RAM/DRAM): Large, Not Free

**DRAM** holds most active application data: objects, arrays, thread stacks, runtime heaps, buffers, and mapped memory pages. RAM is substantially faster than persistent storage for many workloads, yet **dramatically slower than using data already in registers or nearby caches**.

Two key limits:

- **Latency:** how long a dependent request must wait for data when there is no independent work to hide the delay.
- **Bandwidth:** how many bytes can be transferred per unit time when many requests are issued and served continuously.

### 5.1. Latency Differs from Bandwidth

Imagine a transport highway:

- **Latency** is the time one truck takes to travel from point A to B.
- **Bandwidth** is the volume of cargo moved along the route per second when many trucks are running.

A highway can have high bandwidth while a single trip remains slow. Conversely, a very fast cache for small accesses may lack the capacity to hold a large dataset.

Examples:

- Scanning a large array sequentially can exploit concurrent memory requests and prefetching, becoming **memory-bandwidth-bound**.
- Traversing a linked list where the next node's address is known only after reading the current node creates a **dependent load chain**, easily becoming **latency-bound**.
- An algorithm performing heavy arithmetic on already-ready data can be **compute-bound**, not DRAM-bound.

Do not label every slow program operating on large data as "memory-bound" without checking.

### 5.2. Virtual Memory, Memory Pages, and the TLB

Applications typically operate with **virtual addresses**. The OS and hardware manage mappings from the virtual address space to usable physical frames.

The **TLB (Translation Lookaside Buffer)** caches virtual → physical address translation info. It **is not an application data cache**, even though it affects memory access performance.

```mermaid
flowchart LR
    V["Virtual address used by program"] --> T["Address translation<br/>TLB / page table"]
    T --> P["Physical address<br/>or mapping info"]
    P --> C["Data cache hierarchy"]
    C --> M["RAM when needed"]
```

This diagram illustrates logical dependencies; physical lookup steps may overlap, and how virtual vs. physical addresses are used across cache levels varies by CPU.

When accesses span many pages, **TLB misses** and page-table walks can create extra work. Base page sizes vary across OSes and architectures; *huge pages / large pages* can sometimes reduce translation overhead, though they come with memory footprint, fragmentation, and operational trade-offs.

### 5.3. A Page Fault Is Not a Cache Miss

- **Cache miss:** a data cache lacks the needed line; it may be fetched from another cache or RAM.
- **TLB miss:** translation entry missing from the TLB; requires looking up translation metadata.
- **Page fault:** virtual memory management requires OS intervention for a page-related condition; there are minor page faults and cases requiring disk I/O depending on the system.

Do not treat every cache miss as an SSD read. Most RAM data is brought into CPU caches without touching disk.

### 5.4. Stack and Heap Are Not Two Cache Levels

In programming, the **stack** is associated with call frames and runtime-managed locals; the **heap** is used for objects with flexible lifetimes. Both stack and heap are **mapped memory regions** and both can be cached in hardware caches.

Do not state "stack is fast because it is in L1, heap is slow because it is in DRAM" as a rule. More important differences are **lifetime, allocation overhead, contiguity, aliasing, access frequency, and compiler optimization opportunities**.

## 6. Locality: Making Better Use of Caches

**Locality** describes the likelihood that data currently used relates to data used soon afterward.

### 6.1. Spatial Locality: Closeness in Address Space

A sequential read loop:

```typescript
function sumSequential(values: Float64Array): number {
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }
  return sum;
}
```

has a predictable sequential access pattern. If the dataset is large enough to mostly live outside cache, sequential reading typically utilizes cache lines better than jumping to distant locations.

By contrast:

```typescript
function sumWithStride(
  values: Float64Array,
  stride: number
): number {
  if (!Number.isSafeInteger(stride) || stride <= 0) {
    throw new Error("stride must be a positive integer");
  }

  let sum = 0;
  for (let i = 0; i < values.length; i += stride) {
    sum += values[i];
  }
  return sum;
}
```

If `stride = 8` on a `Float64Array`, reads are **64 bytes** apart. In a 64-byte cache line model, each read may touch a distinct cache line. Note, however, that **the two functions above do not compute the same sum when `stride > 1`**; this illustrates access patterns, not an algorithmic comparison producing identical work.

To fairly benchmark the same set of numbers, you must vary traversal order while visiting **all of the same indices** and preserving correctness and precision.

### 6.2. Temporal Locality: Reusing Data Within a Short Window

Suppose a filter applies 10 rules to the same 100 elements. Iterating over those 100 elements and applying multiple rules while the data is still hot can sometimes require fewer reloads than having each rule scan a large dataset from the beginning.

However, do not reorder arbitrarily if rules have dependencies or side effects. Locality optimizations are valid only when **business results are preserved**.

### 6.3. Working Set: The Active Dataset

The **working set** is the subset of data a program actively uses during a processing window. If the working set fits in a nearby cache, many accesses are fast; if it significantly exceeds it, the cache must continually swap data in and out.

A useful pattern is processing **in chunks/batches** so data for each step can be reused before moving to the next chunk. Optimal chunk size depends on field count, threads, cache topology, and temporary memory; there is no universal magic number for every program.

### 6.4. Pointer Chasing: Following References

A typical linked list:

```text
Node A ---> Node B ---> Node C ---> Node D
   |           |           |
  at X        at Y        at Z   (not guaranteed adjacent)
```

To know Node B's address, you must read Node A; to know Node C, you must read Node B. Loads are **sequentially dependent**, and nodes can be scattered. The CPU cannot prefetch as effectively as when scanning a contiguous array.

This is why an `Array` can iterate faster than a linked list even though both are \(O(N)\). Still, if the problem frequently inserts/deletes at nodes with existing handles, a list may still fit. Always measure **the entire sequence of operations**, not just one traversal.

## 7. Reading Only Needed Fields: AoS, SoA, and Hot/Cold Data

A record-oriented layout (**Array of Structures – AoS**) is convenient for per-entity operations. A field-oriented layout (**Structure of Arrays – SoA**) is convenient when scanning a few fields across many entities.

### 7.1. AoS in a Particle Model

```typescript
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const particles: ReadonlyArray<Particle> = [
  { x: 1, y: 2, vx: 0.1, vy: 0.2 },
  { x: 3, y: 4, vx: 0.3, vy: 0.4 }
];
```

Reading `particle.x` and `particle.vx` on a record is straightforward. Yet with `ReadonlyArray<Particle>` in TypeScript/JavaScript, elements are **runtime-managed objects**, with no guarantee that their physical layout is a contiguous sequence of 16-byte C structs.

### 7.2. SoA with Typed Arrays

```typescript
type ParticleColumns = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

const columns: ParticleColumns = {
  x: new Float64Array([1, 3]),
  y: new Float64Array([2, 4]),
  vx: new Float64Array([0.1, 0.3]),
  vy: new Float64Array([0.2, 0.4])
};
```

`Float64Array` uses 8 bytes per number. Each column has contiguous element storage under the typed array contract; the CPU can scan `x` and `vx` without pulling `y` and `vy` into the application's active access path.

This is advantageous **when processing only needs a few attributes**. If all attributes of a particle are routinely needed together, AoS or a chunked/grouped layout may be better. SoA data must also guarantee **every column has the same length and the same indexing convention**.

### 7.3. Size Estimation Calculations

With \(N = 1,000,000\) particles and four fields `x`, `y`, `vx`, `vy`:

- Using **float32 (4 bytes)** per field, total numeric payload is \(1,000,000 \times 4 \times 4 = 16,000,000\) bytes, about **16 MB (decimal)**.
- Using **float64 (8 bytes)** per field, total numeric payload is \(1,000,000 \times 4 \times 8 = 32,000,000\) bytes, about **32 MB (decimal)**.
- Using one million JavaScript objects adds object overhead, pointers/references, heap management, and engine-defined layout beyond the raw numeric payload; you cannot assume size is just 16 or 32 MB.

Using `Float32Array` cuts byte count relative to `Float64Array`, but also alters **precision and rounding**. The two representations cannot be assumed to produce bit-identical arithmetic results.

### 7.4. Separating Hot Data and Cold Data

Suppose an entity record contains:

- `x`, `vx` used every frame.
- `displayName`, `description`, `imageUrl` used only when opening UI.
- `auditTrail` inspected only when viewing history.

Carrying rarely used fields along a scan of millions of entities can drag in unneeded data. One organization keeps **hot data** in the compute loop and **cold data** in a separate structure looked up by ID when needed.

```text
Hot:
entityId[] | x[] | vx[]

Cold:
Map<entityId, { displayName, description, imageUrl }>
```

Thus, computation reads only necessary data. However, you must ensure **IDs match, entity lifecycles are managed, and deletions leave no orphaned references**. Splitting columns does not automatically provide data integrity.

## 8. TypeScript Practice: Updating Numeric Arrays with Clear Contracts

Here is an example of an iterative transformation with two ways of publishing results: **in-place update within exclusively owned storage** and **creating a new output snapshot**.

### 8.1. Data Representation and Contract Validation

```typescript
type ParticleFrame = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function validateFrame(frame: ParticleFrame, dt: number): void {
  const count = frame.x.length;

  if (
    frame.y.length !== count ||
    frame.vx.length !== count ||
    frame.vy.length !== count
  ) {
    throw new Error("Particle columns must have the same length");
  }

  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("dt must be finite and non-negative");
  }
}
```

**Assumption:** columns already hold finite numbers within the valid domain. If ingesting raw data from network or files, validate boundary values before computing. `Readonly` on the wrapper **does not prevent** mutating elements of the `Float64Array`.

### 8.2. In-Place Update Under Exclusive Ownership

```typescript
function advanceOwnedFrame(
  frame: ParticleFrame,
  dt: number
): void {
  validateFrame(frame, dt);

  for (let i = 0; i < frame.x.length; i++) {
    frame.x[i] += frame.vx[i] * dt;
    frame.y[i] += frame.vy[i] * dt;
  }
}

const owned: ParticleFrame = {
  x: new Float64Array([1, 3]),
  y: new Float64Array([2, 4]),
  vx: new Float64Array([0.1, 0.3]),
  vy: new Float64Array([0.2, 0.4])
};

advanceOwnedFrame(owned, 10);
console.log(Array.from(owned.x)); // [2, 6]
console.log(Array.from(owned.y)); // [4, 8]
```

This function **has side effects on the buffers**; it is suitable only if memory has clear ownership and no reader expects those buffers to remain immutable.

In practice, floating-point operations incur representation error. The example chooses simple numbers for readability, whereas scientific tests may require tolerance-based comparisons rather than exact equality.

### 8.3. Producing a New Result While Preserving the Input Snapshot

```typescript
function advanceImmutableFrame(
  frame: ParticleFrame,
  dt: number
): ParticleFrame {
  validateFrame(frame, dt);

  const nextX = new Float64Array(frame.x.length);
  const nextY = new Float64Array(frame.y.length);

  for (let i = 0; i < frame.x.length; i++) {
    nextX[i] = frame.x[i] + frame.vx[i] * dt;
    nextY[i] = frame.y[i] + frame.vy[i] * dt;
  }

  return {
    x: nextX,
    y: nextY,
    vx: frame.vx,
    vy: frame.vy
  };
}
```

This function allocates two new position buffers and **does not write to `frame.x` or `frame.y`**. Velocity buffers are **shared** between frames. Snapshot immutability depends on nobody writing to those shared buffers.

If multiple readers retain the old frame, an option is double buffering or a reference/ownership protocol. **Never reuse an old buffer for writing** while readers still need its prior contents.

### 8.4. Why Might the Two Approaches Differ in Performance?

- **In-place:** allocates no new position arrays; reduces allocations at the cost of mutation.
- **Snapshot creation:** cleanly provides independent before/after data, at the cost of allocating and writing new regions.
- Both index into data and read columns contiguously.
- Read/write bandwidth, cache behavior, GC, and version-retention requirements can determine which is appropriate.

Do not pick mutation automatically just for speed, nor copy-on-write just for "safety." For financial data, access control, or parallel systems, **version semantics and ownership** can outweigh a few percent of throughput.

## 9. Matrix Traversal Order: Same Big-O, Different Access Pattern

For a matrix flattened into a 1D array in **row-major order**:

\[
\operatorname{offset}(r,c)=r\times C+c
\]

where \(C\) is the number of columns, \(r\) is the row, and \(c\) is the column. Elements in the same row sit side by side; elements in the same column sit \(C\) positions apart.

### 9.1. Row-Major Traversal

```typescript
function sumRowMajor(
  data: Float64Array,
  rows: number,
  cols: number
): number {
  if (
    !Number.isSafeInteger(rows) ||
    !Number.isSafeInteger(cols) ||
    rows < 0 ||
    cols < 0 ||
    rows * cols !== data.length
  ) {
    throw new Error("Invalid matrix dimensions");
  }

  let sum = 0;
  for (let r = 0; r < rows; r++) {
    const base = r * cols;
    for (let c = 0; c < cols; c++) {
      sum += data[base + c];
    }
  }

  return sum;
}
```

Positions read: `0, 1, 2, ..., C-1, C, ...`. This is **address-sequential** traversal, generally favorable for spatial locality.

### 9.2. Column-First Traversal

```typescript
function sumColumnFirst(
  data: Float64Array,
  rows: number,
  cols: number
): number {
  if (
    !Number.isSafeInteger(rows) ||
    !Number.isSafeInteger(cols) ||
    rows < 0 ||
    cols < 0 ||
    rows * cols !== data.length
  ) {
    throw new Error("Invalid matrix dimensions");
  }

  let sum = 0;
  for (let c = 0; c < cols; c++) {
    for (let r = 0; r < rows; r++) {
      sum += data[r * cols + c];
    }
  }

  return sum;
}
```

Both methods read all elements in one pass, yet the second steps with a stride of `cols` values. If `cols` is large and data no longer fits in cache, cache-line utilization can degrade.

**Do not assume two floating-point sums always match down to the last bit.** Floating-point addition is not strictly associative: changing summation order can introduce rounding differences. If business rules require deterministic or exact calculations (such as money), choose an appropriate numeric representation or summation algorithm before reordering.

### 9.3. Verification Example

```typescript
const matrix = new Float64Array([
  1, 2, 3,
  4, 5, 6
]);

console.log(sumRowMajor(matrix, 2, 3));    // 21
console.log(sumColumnFirst(matrix, 2, 3)); // 21
```

Results match on this small dataset. On large matrices, benchmark both **elapsed time and numerical correctness**, not just a single output.

## 10. Cache Lines and Quantitative Calculations

Assume a CPU with **64-byte** cache lines and a numeric array using `Float64Array` (**8 bytes/element**). One cache line can hold:

\[
64/8=8\ \text{float64 elements}
\]

If a program uses all eight elements sequentially, conceptually it utilizes most of the data just brought in. If it uses only one element and jumps to another cache line, many loaded bytes may go unused before eviction.

### 10.1. Example Stepping Every 64 Bytes

```text
Cache line 0: [a0][a1][a2][a3][a4][a5][a6][a7]
Cache line 1: [b0][b1][b2][b3][b4][b5][b6][b7]
Cache line 2: [c0][c1][c2][c3][c4][c5][c6][c7]

Sequential access:
a0 a1 a2 ... a7 b0 b1 ... b7 c0 ...

Stride-8 float64 access:
a0 b0 c0 ...
```

With stride 8, you **may use only 8/64 bytes = 12.5%** of each loaded line's payload during the scan, if each line must be loaded afresh and the other elements go unused. This is a **model estimate of cache-line utilization**, not a measured cache miss rate. Hardware prefetch, cache state, and other access streams can alter the result.

### 10.2. Example Estimating Minimum Logical Data Traffic

One million elements with two float32 columns `x` and `vx`, each column \(4\) MB (decimal). One computation step:

```text
x[i] = x[i] + vx[i] * dt
```

Looking at **element-level data volume**:

- Read `x`: ~4 MB.
- Read `vx`: ~4 MB.
- Write `x`: ~4 MB.

Total is **around 12 MB of logical data operations** per pass, excluding metadata and other fields. Actual traffic between cache and DRAM can be **less or more** than this model depending on cache residency, write-allocate, dirty evictions, and hardware optimizations.

If we assume the DRAM read/write path is capped at **40 GB/s** and all 12 MB actually traverse that path, an **ideal lower bound** for the transfer alone is:

\[
12\times10^6/(40\times10^9)
=0.0003\ \text{seconds}
=0.3\ \text{ms}
\]

This is **not a runtime prediction or benchmark**. It ignores latency, computation, multi-level caches, write protocols, contention, request distribution, and achievable peak bandwidth. Its purpose is to show that **bandwidth imposes a limit** when transfer volume is large.

## 11. Arithmetic Intensity and Roofline Intuition

**Arithmetic intensity** describes the number of operations performed per byte of data transferred between a given memory tier and the processor:

\[
I = \frac{\text{number of operations}}{\text{bytes transferred}}
\]

In a simplified model, performance may be bounded by:

\[
P \le \min(P_{\text{compute}},\ B_{\text{memory}}\times I)
\]

where \(P_{\text{compute}}\) is peak compute capability, \(B_{\text{memory}}\) is usable bandwidth, and \(I\) is arithmetic intensity in consistent units. This is the **intuition of the Roofline model**, not an exact predictive formula for every language, CPU, and application.

### 11.1. When Is It Memory-Bound?

A loop performing just one addition per newly read value from DRAM typically has **few operations per byte**, easily bounded by how fast data reaches the CPU. Optimizing the addition instruction alone may make little difference.

Conversely, matrix multiplication structured to reuse blocks of data many times performs many operations on the same loaded bytes, raising arithmetic intensity. In that regime, vectorization and compute capacity can become more important.

### 11.2. When Is It Latency-Bound?

A processing chain that must obtain the next node from a pointer inside the current node has a **data dependency**: it cannot know the next address before finishing the current node's read. Even with low total bytes, serial cache misses can leave the program **waiting on latency**.

Hence there are at least three distinct questions:

1. **Compute-bound?** Is the CPU busy executing required arithmetic?
2. **Bandwidth-bound?** Does the CPU demand too many bytes per second?
3. **Latency-bound?** Can the CPU not issue enough independent memory requests to hide wait times?

In web applications, there are also **database-bound, network-bound, lock-bound**, and many other bottleneck types. Never conclude "CPU cache is the problem" solely from high total request latency.

## 12. Prefetching, Striding, and Random Access

A **hardware prefetcher** attempts to predict upcoming read addresses and bring data into cache before instructions actually need it. Sequential loops or steady-stride patterns tend to fare better than unpredictable access paths.

However:

- Prefetchers are not guaranteed to detect every pattern.
- Excessive prefetching can also waste bandwidth or alter cache state.
- Random access inside a small working set can still hit cache well.
- A sequential loop over massive data can still hit a bandwidth limit.

### 12.1. Random Reads via Index

```typescript
function sumByIndex(
  values: Float64Array,
  indices: Uint32Array
): number {
  let sum = 0;

  for (let i = 0; i < indices.length; i++) {
    const index = indices[i];
    if (index >= values.length) {
      throw new RangeError("Index exceeds data length");
    }
    sum += values[index];
  }

  return sum;
}
```

Here `indices` may hold out-of-order positions, creating a **gather** pattern. The function is not wrong; many applications need it for indexing, graphs, or joins. Still, if an algorithm can traverse sequentially without changing semantics, check whether doing so reduces dependent cache misses.

### 12.2. Optimization Must Preserve Order When Order Matters

Do not arbitrarily sort `indices` before processing if:

- The result depends on update order.
- Floating-point operations require bitwise reproducibility.
- There are rules like "first match wins."
- There are external side effects or non-commutative additions.

One strategy is sorting by key **only when** the operation is proven independent/commutative by contract; or separating the read path from the result-publication path.

## 13. Concurrency: Cache Coherence, False Sharing, and NUMA

When multiple cores process data concurrently, each core may have private caches. Hardware needs a **cache coherence** mechanism to maintain memory consistency guarantees according to the system's memory model.

### 13.1. Cache Coherence Does Not Mean Data Races Are Solved

If two threads modify a shared variable without required synchronization, the program can suffer a **data race** or undefined results under the language memory model. Coherence coordinates cached data in hardware, yet **it does not turn a multi-step read–modify–write into an atomic transaction**.

For example, incrementing a counter may involve:

```text
read counter
add 1
write counter
```

Two threads incrementing concurrently can read the same value and overwrite each other's updates unless atomics, locks, or proper data ownership are used.

### 13.2. False Sharing: Different Variables, Same Cache Line

**False sharing** occurs when different cores repeatedly write to **logically distinct variables that happen to sit on the same cache line**. Ownership/coherence transfers of the line can generate traffic and degrade performance, even though threads are not intending to write the same variable.

```text
One cache line (64-byte model):
| counter A | counter B | ... padding ... |

Core 0 writes only counter A
Core 1 writes only counter B
        -> may still contend over the physical cache line
```

Mitigations include:

- Splitting data by **chunks**, with each worker owning its own region.
- Using **local counters** and aggregating afterward.
- Aligning or padding hot write locations if false sharing is measured.
- Avoiding interleaved writes by multiple workers at nearby offsets when partitioning is possible.

**Padding is not free**: it increases memory usage and can reduce read locality. Apply it only after confirming false sharing is an issue. In JS/TypeScript, object layout is controlled by the runtime; do not assume property order alone controls alignment.

### 13.3. NUMA: Near and Far Memory Across Hardware Domains

On multi-socket machines or multi-domain CPU/memory systems, RAM access time also depends on **NUMA (Non-Uniform Memory Access)**: the running core may access a RAM region that is "near" or "far" across interconnects.

This especially affects:

- Large workloads exceeding cache.
- Multiple workers reading/writing large memory regions.
- Allocating data on one NUMA node while executing on another.
- Aggregate bandwidth when multiple sockets are active simultaneously.

Even so, **do not begin optimizing with thread pinning or NUMA affinity** for a small service. That is a late-stage refinement after identifying a bottleneck and understanding machine topology. The OS, scheduler, and runtime may already provide adequate defaults.

## 14. JavaScript/JVM and the Runtime Abstraction Layer

The examples use TypeScript, yet **TypeScript's execution machine is the JavaScript runtime** (or an appropriate compiled target). Going from a high-level language to machine instructions passes through many optimization and memory-management layers.

### 14.1. What Not to Assume When Reading Code

- `const value = 5` does not guarantee `value` lives in a register.
- `Array<number>` does not guarantee a physical layout like `double[]` in C.
- A `Map` does not correspond to a specific hash-table implementation of your choosing.
- `Readonly<T>` does not freeze an object or buffer at runtime.
- `Object.freeze` by default freezes only the shallow object, not nested objects.
- A pure function in source code is not guaranteed to be inlined or vectorized.
- A Java object may be relocated in the heap by the garbage collector; the JVM memory model also differs from C/C++ and JavaScript.

### 14.2. Allocation, GC, and Cache

Allocating many temporary objects in a loop can force the runtime to:

1. Allocate objects.
2. Manage metadata and references.
3. Read objects scattered across cache tiers.
4. Reclaim dead objects, potentially incurring GC work/pauses depending on the runtime.

Not every object allocation is expensive, and not every GC cycle causes large pauses. Modern runtimes employ optimizations such as escape analysis, scalar replacement, generational GC, or compacting GC depending on the platform. Use an appropriate profiler to measure **allocation rate, retained size, heap footprint, and GC impact** on the processing path.

### 14.3. What Do Typed Arrays Help With?

`Float64Array`, `Float32Array`, `Int32Array`, and other typed arrays have **fixed element types and byte widths**, storing numeric data in a well-defined buffer format. They are useful when:

- Interfacing with binary APIs or GPUs.
- Scanning large counts in order.
- Controlling numeric payload size.
- Avoiding allocating a separate object per number.

However, typed arrays do not automatically solve:

- Numeric domain correctness or currency units.
- Concurrent ownership or data races on shared buffers.
- Cache locality if indices jump randomly.
- Bandwidth if the workload requires reading hundreds of gigabytes per second.
- Gaps between microbenchmarks and end-user latency.

## 15. Connections to ECS, Batching, and SIMD

Data-Oriented Design techniques make sense once you understand how data travels through CPU and memory.

### 15.1. ECS and Archetypes/Chunks

In **Entity–Component–System (ECS)**:

- Entities are typically identified by ID/handle.
- Components hold data, such as `Position` and `Velocity`.
- Systems iterate over entities having the required components.

A movement system needs **Position + Velocity**, not necessarily `Inventory`, `DisplayName`, or `AudioState`. When data is grouped into suitable archetypes/chunks, the loop can access relevant columns in relatively contiguous regions.

**ECS is not fast by default:** grouping overhead, archetype migrations, random component lookups, entity handle management, and structural changes all affect performance. If a system simply processes a few CRUD orders, ECS usually adds needless complexity.

### 15.2. Batch Processing and Reuse

Batching can:

- Reuse a single catalog snapshot across many data rows.
- Limit I/O calls compared to per-item processing.
- Create a contiguous data region for processing.
- Reduce per-element dispatch overhead.
- Expose opportunities for vectorization and prefetching.

However, large batches can increase **queue wait**, **peak memory**, latency for the first item, and blast radius of errors/retries. For interactive APIs, a moderately sized batch is often preferable to unbounded batching aimed purely at peak throughput.

### 15.3. SIMD Requires the Right Conditions

Suppose you need to multiply every element of a velocity column by `dt`. Conceptually, SIMD can perform multiple multiplications in a single vector instruction if hardware and compiler support it.

Common barriers:

- Data is not contiguous or requires many random gathers.
- Computation has complex per-element branching.
- Loop-carried data dependencies exist between iterations.
- Numeric types or precision rules are incompatible.
- Layout conversion cost exceeds vectorization gains.
- The compiler or runtime does not select a vectorized path.

**SIMD accelerates processing of already-ready data**; it does not replace algorithmic, locality, or bandwidth optimizations. To verify vectorization occurred, inspect benchmarks, profilers, or emitted machine code appropriate to the environment.

### 15.4. Copy-on-Write and Hot Data

If every simulation frame copies all positions before updating a small subset, copying and allocations can become the bottleneck. Consider:

- A mutable buffer **owned by a single worker** during the compute phase.
- **Double buffering** to preserve before/after snapshots.
- **Chunk-level** copy-on-write rather than copying the entire array.
- Structural sharing when access is oriented toward entities or persistent structures.

Still, if a reader retains the old buffer, **never reuse that buffer for writes** until lifecycle and ownership allow it. Trading safety for broken aliasing can make the system nondeterministic.

## 16. Measurement: Proving Hypotheses Instead of Guessing

A hardware model is useful when it leads to measurable questions.

### 16.1. Diagnostic Order

1. **Define the workload:** \(N\), read/write frequency, data types, concurrency level, and working-set size.
2. **Measure end-to-end latency:** for APIs, inspect the time breakdown to see whether CPU is truly the bottleneck.
3. **CPU profiling:** which functions dominate time; are there memory stalls or branch misses?
4. **Memory profiling:** allocation rate, heap/RSS, long-lived objects, GC pauses, and temporary buffers.
5. **Identify access patterns:** sequential, strided, random, pointer chasing, or scanning many unused columns?
6. **Form a hypothesis:** e.g., "replacing an object array with two typed arrays will reduce bytes read and object count in the compute loop."
7. **Build a small variant:** preserve exact outputs, test on the same data.
8. **Remeasure:** throughput, latency, memory, and correctness.
9. **Decide against real goals:** never sacrifice accuracy, access control, or consistency for a microbenchmark win.

### 16.2. Which Metrics Should You Watch?

| Symptom | Metrics to Inspect | Testable Hypothesis |
|---|---|---|
| High CPU busy time with low IPC | CPU cycles, instructions, IPC, stall counters | Likely waiting on data or branches |
| Traversing an object graph is slow | Cache misses, memory stalls, allocations | Pointer chasing / large working set |
| Scanning a large array is slow | Memory bandwidth, cache misses, throughput | Bandwidth limit or layout issue |
| Large batches increase latency | p95/p99, queue wait, peak RAM | Batch size too large or backlog |
| Many short-lived objects | Allocation rate, GC, heap | Unnecessary temporary arrays/objects |
| Multiple workers writing slowly | Coherence traffic, cache-line contention | False sharing or lock contention |
| Sharp slowdown as data size grows | Working set, LLC misses, TLB behavior | Exceeded cache/TLB coverage |
| Slow API with idle CPU | Distributed tracing, DB/network latency | Not a CPU cache bottleneck |

Not every environment exposes full hardware counters. Browsers, VMs, and containers may restrict reliability or counter access. When counters are unavailable, use controlled benchmarks and draw conclusions strictly **within the evidence**.

### 16.3. Illustrative TypeScript Benchmark Harness

```typescript
type BenchResult = Readonly<{
  elapsedMs: number;
  checksum: number;
}>;

function benchmarkSum(
  values: Float64Array,
  repetitions: number
): BenchResult {
  if (!Number.isSafeInteger(repetitions) || repetitions <= 0) {
    throw new Error("repetitions must be a positive integer");
  }

  let checksum = 0;
  const started = performance.now();

  for (let round = 0; round < repetitions; round++) {
    checksum += sumSequential(values);
  }

  const elapsedMs = performance.now() - started;

  return { elapsedMs, checksum };
}

// Illustrative call; no empirical measurements attached.
const data = Float64Array.from(
  { length: 100_000 },
  (_, i) => i % 101
);

const measurement = benchmarkSum(data, 10);
console.log(measurement);
```

**This is an experimental harness, not a benchmark executed in this lesson.** By itself it does not guarantee a rigorous benchmark, as JIT compilation, garbage collection, CPU frequency, thermals, background tasks, and compiler optimizations can skew results.

To measure better:

- Warm up code paths before recording results.
- Run multiple independent trials and report distributions/medians instead of a single number.
- Verify checksums and correctness across variants.
- Use representative datasets, including both cache-resident and cache-exceeding sizes.
- Vary sizes, strides, access orders, and read/write ratios systematically.
- When comparing, do not saddle one variant with preparation steps while skipping costs required by the real use case in the other.
- In browsers, `performance.now()` and timer resolution may be coarsened; very short benchmarks are unstable.
- Never compare a database-bound feature's time directly against a tight loop microbenchmark.

### 16.4. Fair Benchmark Checklist

Suppose you want to compare AoS and SoA in a simulation:

| Item | Must Keep Equal |
|---|---|
| Element count | Same \(N\) and same data distribution |
| Operations | Same computations and arithmetic rules |
| Precision | Compare Float64 vs. Float64, or explicitly note Float32 contract changes |
| Memory | Measure both data footprint and conversion overhead |
| Access | Same logical output order, no skipped elements |
| Warm-up | Same JIT warm-up policy |
| Load | Same iteration count, concurrency, and environment |
| Results | Verify correctness before comparing speed |
| Distribution | Enough repetitions; inspect variance |
| System impact | Measure API/frame latency and peak RAM, not just one function's time |

If SoA is faster only when **omitting conversion from objects into columns**, yet the real use case converts on every request, such a benchmark is insufficient for making a decision.

## 17. End-to-End Design Scenario

Suppose a system updates positions of one million simulated actors each frame. Each actor has:

- `positionX`, `positionY`.
- `velocityX`, `velocityY`.
- `displayName` and `metadata` for UI, rarely needed inside the loop.
- A requirement allowing another component to read a snapshot of the previous frame's positions.

### 17.1. Initial Straightforward Version

Use an array of objects and update by creating a new array of objects each frame:

```typescript
type Actor = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
  displayName: string;
}>;

function stepActors(
  actors: ReadonlyArray<Actor>,
  dt: number
): ReadonlyArray<Actor> {
  return actors.map(actor => ({
    ...actor,
    x: actor.x + actor.vx * dt,
    y: actor.y + actor.vy * dt
  }));
}
```

Pros: clear meaning, simple, input is untouched by contract. Potential drawbacks: repeated object and array allocations; the compute loop reads through many objects and carries unused fields.

**There is no mandatory reason to change this** if the workload is small and the profiler shows no bottleneck.

### 17.2. Hardware-Grounded Optimization Hypothesis

If the profiler shows:

- The compute loop consumes most of the frame's CPU time.
- Allocation and GC grow with actor count.
- Memory stalls/cache misses are high when scanning objects.
- Each calculation only needs `x, y, vx, vy`.

We can test:

1. Moving the four numeric fields into separate **typed array** columns.
2. Moving names and metadata to a cold region indexed by ID.
3. Iterating by index instead of chasing object pointers per numeric component.
4. Using double buffering or separate snapshots if readers need the prior frame.
5. Re-verifying results with the same precision and time step.
6. Benchmarking initial conversion, frame update, snapshot publication, and buffer release together.

### 17.3. Bugs That Can Appear During Optimization

- **Mismatched ID/index:** `x` of entity A paired with `vx` of entity B.
- **Broken lifecycle:** deleted entity's slot reused by a stale handle.
- **Wrong precision:** switching Float64 to Float32 alters simulation outcomes.
- **Broken snapshot:** an old reader still holds a buffer that the writer overwrote.
- **Concurrency bug:** two workers mutate a column without partitioning or synchronization.
- **Broken semantics:** arbitrarily altering processing order in an order-dependent algorithm.

Data-oriented does not mean ignoring contracts. **Separating data from processing** helps clarify **who may write where, when, and under what conditions**.

### 17.4. When Should You Not Optimize with SoA?

If the target is an API fetching a five-line order where 95% of wait time sits in the database, replacing DTOs with numeric columns and adding ECS will complicate architecture with negligible impact on end-to-end latency.

Changes like **proper query indexing, fewer round-trips, or field projections** can have far greater impact. The register/cache model is an analytical tool, not a mandate that every service look like a game engine.

## 18. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "L1, L2, and L3 are identical compartments across all CPUs." | Topology, sizes, sharing, and cache policies depend on the CPU. |
| "A local variable is guaranteed to sit in a register." | The compiler/JIT allocates registers; register pressure can cause spills. |
| "Every cache miss reads from SSD." | Cache misses are typically served from lower caches or RAM; page faults are distinct. |
| "RAM is slow only because of latency; bandwidth doesn't matter." | Large stream scans are often bandwidth-bound. |
| "Same O(N) means same speed." | Constants, cache lines, pointer chasing, allocations, and runtime behavior differ. |
| "JS arrays are like C struct arrays." | Object/array layout is engine-controlled; typed arrays give clearer numeric structure. |
| "SoA is always faster than AoS." | Depends on accessed fields, conversion cost, size, and compiler behavior. |
| "Using SIMD eliminates cache misses." | SIMD does not replace bringing data from memory. |
| "`Readonly` guarantees a buffer cannot be mutated." | TypeScript does not freeze `Float64Array` contents at runtime. |
| "Changing loop order cannot alter results." | Floating-point arithmetic and side effects can change outputs. |
| "Cache coherence solves all data races." | Coherence does not replace atomics, locks, or ownership models. |
| "Adding padding against false sharing is always good." | Padding consumes memory; apply only when profiling proves a benefit. |
| "Heap always lives in RAM and stack always lives in L1." | Stack/heap are memory-region management concepts, not cache levels. |
| "A single benchmark run proves an optimization." | Requires controlled environment, warm-up, repetitions, and correctness checks. |
| "Data-oriented forces you to use ECS or SoA." | DOP first clarifies data contracts and processing; layout techniques must fit the workload. |

## 19. Self-Study Exercises

### Exercise 1 — Place Data in the Right Tier

Given: CPU registers, L1 cache, L2 cache, L3/LLC, RAM, SSD.

**Task:** Explain each tier's role and give at least two exceptions why a simple linear hierarchy diagram does not accurately describe every CPU.

**Hint:** L3 may be absent or not shared across all cores; caches differ in inclusive/exclusive policies; data can also be fetched via cache coherence or impacted by the TLB.

### Exercise 2 — Count Elements per Cache Line

Assume a 64-byte cache line. One sequence uses float32 (4 bytes) and another uses float64 (8 bytes).

**Task:** How many elements fit in one cache line, assuming the line is packed with that type and ignoring alignment?

**Hint:** 16 and 8 elements, respectively. Explain why this number **does not guarantee every read is a cache hit**.

### Exercise 3 — Distinguish Latency and Bandwidth

Two workloads:

- A: scan one million contiguous float32 values to compute a sum.
- B: traverse one million nodes via `next` references, where each next node address is known only after reading the current node.

**Task:** Which workload is more amenable to memory-level parallelism/prefetching? Which is easily bounded by a dependent latency chain?

**Hint:** A generally favors prefetching and throughput; B has sequential address dependencies. Still, verify on actual hardware, cache sizes, and node placement.

### Exercise 4 — Calculate Particle Data Size

There are two million particles, each with `x, y, vx, vy`.

**Task:** Compute the numeric payload in decimal MB using four float32 columns and four float64 columns. Why can that figure not be used as an accurate size estimate for an array of two million JS objects?

**Hint:** float32: \(2,000,000 \times 4 \times 4 = 32\) MB; float64: \(2,000,000 \times 4 \times 8 = 64\) MB. JS objects carry overhead and different runtime layout.

### Exercise 5 — Matrix Traversal Order

A 10,000 × 1,000 matrix of float64 elements is stored row-major.

**Task:** Analyze the accessed addresses of `sumRowMajor` and `sumColumnFirst`. Which favors spatial locality? Can you reorder floating-point additions while guaranteeing bit-identical results?

**Hint:** Row-major reads contiguously; column-first steps by column count. Floating-point is not strictly associative, so check precision and reproducibility requirements.

### Exercise 6 — Registers and Spilling

A processing function holds many temporary vectors simultaneously. After optimizing by aggressively inlining operations, the profiler shows extra loads/stores and lower speed.

**Task:** Formulate a hypothesis about register pressure and spilling. State how to verify it instead of guessing from source line count.

**Hint:** Inspect emitted machine code/IR or an appropriate profiler, load/store counts, occupancy/throughput, and benchmark results. Never infer register usage solely from source variable count.

### Exercise 7 — False Sharing

Two workers sum independent data ranges but continually update two counters placed adjacent to each other in shared memory.

**Task:** Why can contention still arise? Propose one mitigation and one trade-off introduced by it.

**Hint:** A cache line may be shared even for two logically separate variables. Use local counters and reduce afterward, or align/pad; trade-offs include extra memory or an aggregation step.

### Exercise 8 — Read Only Needed Fields

An event table has 40 fields, yet analytics only needs `timestamp` and `amount` across 50 million rows.

**Task:** Before rewriting code with SIMD, propose at least three ways to reduce bytes read or scan count.

**Hint:** Query projection, batch/streaming processing, columnar layout, time-range indexing/filtering, and semantically valid loop fusion.

### Exercise 9 — Estimate Ideal Bandwidth

With the one-million float32 `x` and `vx` example, one update pass has about 12 MB of logical data operations. Assume all traffic traverses a path achieving 60 GB/s.

**Task:** Compute the ideal decimal transfer time and explain why actual runtime can differ.

**Hint:** \(12 \times 10^6 / (60 \times 10^9) = 0.0002\) seconds = **0.2 ms**. Cache hits, write allocation, computation, scheduling, contention, and real bandwidth all affect execution.

### Exercise 10 — Choose Structure by Use Case

You have two features:

- An API checking one order's status and reading 5 related lines.
- A simulation engine scanning 5 million entities every frame to update `Position` from `Velocity`.

**Task:** Explain why you should not apply the same data-layout choice to both. Propose metrics to measure and one small experimental change for each feature.

**Hint:** The API may be database/network-bound, needing indexes/projections and consistency checks. The engine may be memory/cache/bandwidth-bound, suited to testing SoA/typed arrays/chunks and measuring frame time, GC, and correctness.

## 20. Decision Workflow Grounded in the Hardware Model

1. **Define the task and contract:** which elements are processed, which fields read, which written, and what correctness and precision rules apply?
2. **Define the goal:** latency, throughput, peak memory, deadline, or frames per second.
3. **Measure first:** tracing, CPU/memory profiling, allocations, and query stats to confirm whether it is truly memory-bound.
4. **Map the data path:** object graphs, arrays, Maps, typed arrays, hot/cold data, and working-set size.
5. **Isolate the limit:** compute, bandwidth, dependent-load latency, TLB, GC, locks, I/O, or network.
6. **Form one hypothesis:** reduce fields read, change traversal order, chunking, batching, typed arrays, or hot/cold splitting.
7. **Smallest change:** preserve API/contracts, test aliasing, overflow, precision, and concurrency.
8. **Benchmark on the same workload:** measure time, distribution, allocations/bytes, peak memory, checksums, and correctness.
9. **Check off-hot-path impact:** layout conversion cost, index building, snapshot copying, and serialization.
10. **Record findings:** keep the optimization only if it improves real goals without maintenance cost exceeding the benefit.

## 21. Key Takeaways

- **Registers** hold operands near execution units; the compiler/JIT and register pressure govern whether values stay there or spill.
- **L1/L2/L3 caches** cut access latency by keeping recently used data/instructions close; cache topology varies by CPU.
- **DRAM** is larger but incurs latency and bandwidth limits; *latency-bound* and *bandwidth-bound* are distinct issues.
- **Cache lines and locality** explain why sequential access, data reuse, and minimizing pointer chasing can outperform random scans.
- **TLBs, pages, and caches** are not synonymous; stack and heap are not separate CPU cache levels either.
- **AoS/SoA, typed arrays, ECS, batching, and SIMD** are techniques serving suitable access patterns; none is universally fastest for every workload.
- **Immutability and ownership** must still be protected when optimizing memory, double buffering, or parallelizing.
- **Benchmarks must verify correctness** and include real costs: index building, layout conversion, GC, peak memory, and end-to-end latency.

When reviewing a data-oriented transformation, ask yourself: **"Can the CPU use the needed data immediately, or through which memory tiers must it wait to fetch it?"** That question turns registers, caches, and RAM into concrete design decisions: read only needed fields, organize data around access patterns, batch sensibly, and use measurements to prove optimizations without trading away correctness.
