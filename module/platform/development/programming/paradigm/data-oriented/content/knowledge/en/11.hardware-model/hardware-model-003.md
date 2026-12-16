# Cache Lines and Units of Memory Data Exchange

> **Chapter:** Hardware Model  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Understand why the CPU requests a few bytes while the cache subsystem typically loads, writes back, and maintains coherence in larger blocks; and use that to design data layouts and loops that align with real memory behavior.

Imagine a program reading exactly **4 bytes** to fetch the floating-point `positionX` of an entity. When that data is not yet in a cache close to the CPU, the hardware may have to bring **an entire cache line** containing those 4 bytes into the cache. If the remaining bytes are never used, most of the transferred data is moved just to serve one small request. Conversely, if the program sequentially reads several numbers on the same line, a single load can serve many calculations.

This is one major reason two algorithms with identical \(O(n)\) complexity can run at very different speeds. **Operation count alone is not enough to predict performance**; a program also pays the cost of moving data to the execution units.

In **Data-Oriented Programming (DOP)**, we define clear data representations and contracts, separate processing from the data model, and limit hard-to-control mutable state. When optimization is needed, **Data-Oriented Design (DOD)** helps choose layouts like Structure of Arrays (SoA), batch processing, and SIMD to improve locality. This lesson builds the hardware foundation for those decisions: **what a cache line is, what units data actually moves in, and why accessing "adjacent" bytes matters**.

> **Scope limit:** Examples commonly assume a 64-byte cache line for calculations, as this is widespread on modern CPUs. **There is no rule that every CPU, every cache level, or every data-transfer mechanism uses exactly 64 bytes.** Actual sizes, cache structures, memory hierarchies, and write policies depend on architecture and microarchitecture.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **the bytes/words accessed by CPU instructions**, **cache lines**, **transfer units at various cache/memory levels**, and **memory pages**.
2. Describe **cache hit**, **cache miss**, **line fill**, **write-back**, and the effect of **write allocate** without equating every byte read to a DRAM read.
3. Calculate how many cache lines a data region may touch, the percentage of useful bytes, and the cost of **strided** access.
4. Recognize the benefits of **spatial locality**, **temporal locality**, sequential scanning, and batch processing; and understand the limits of hardware prefetching.
5. Distinguish cache miss causes and explain why a layout can cause **cache pollution** or cache-set conflicts.
6. Explain **false sharing** when multiple threads write to different variables that reside on the same cache line.
7. Design AoS/SoA, row-major/column-major, and chunk-processing examples while distinguishing model explanations from results requiring benchmarks.
8. Propose controlled measurements for cache misses, useful bandwidth, latency, and throughput instead of inferring performance purely from syntax.

## 2. Which Layers Does a Small Read Pass Through?

A CPU executing an instruction may request a 4-byte `float32` value. If the value is already in a cache near the core, the load typically completes without accessing DRAM. If absent, the request may traverse other cache levels or external memory.

Conceptual model:

```mermaid
flowchart TD
    A["CPU instruction needs 4 bytes"] --> B{"Line containing address already in L1?"}
    B -->|Yes| C["Take required 4 bytes from data in L1"]
    B -->|No| D["Check next cache level / cache interconnect"]
    D --> E{"Line found?"}
    E -->|Yes| F["Transfer or supply needed part per policy"]
    E -->|No| G["Request from external memory subsystem"]
    G --> H["Place data into buffers/caches per design"]
    F --> H
    H --> I["Complete read instruction"]
    C --> I
```

Names like **L1, L2, and L3/LLC (last-level cache)** describe common cache levels, though not every system has exactly three levels or the same inclusion relationship across levels. Buffers, data sourced from other CPU cores, and memory interconnects make the real journey more intricate than the diagram.

Key points to remember:

- Instructions **request values of a specific size**: 1, 2, 4, 8, 16 bytes, or vector-sized depending on the ISA.
- Caches manage data in **multi-byte lines**, rather than tracking every individual byte separately.
- A **cache miss** can cause a line to be loaded into cache; subsequent nearby accesses may be served by that line.
- Not every 4-byte read causes a 64-byte DRAM transfer: the data may already reside in another cache, may have been prefetched, or internal buses may have distinct transfer granularities.
- Single-access latency and bulk-transfer bandwidth are **two different quantities**. Multiple independent requests or prefetching can hide some latency, yet they do not make unused bytes free.

## 3. What Is a Cache Line?

A **cache line** is a contiguous block of addresses serving as the basic organizational unit of many CPU caches. Assuming a 64-byte line:

```text
Byte addresses:
... 0x1000                                               0x103F
    |---------------------------------------------------------|
                  64-byte cache line

    +----+----+----+----+----+----+----+----+----+----+ ...
    | 4B | 4B | 4B | 4B | 4B | 4B | 4B | 4B | 4B | 4B |
    +----+----+----+----+----+----+----+----+----+----+ ...
      16 float32 values can fit in 64 bytes
```

If a `Float32Array` has 4-byte elements and a cache line is completely filled with array elements, that line can hold **16 values**. When a loop reads 16 consecutive values, a single loaded line can serve multiple reads.

However:

- **An array's starting address does not necessarily align with a 64-byte boundary.** A slice of 16 values may span two lines if it starts mid-line.
- Other data or metadata may sit adjacent to the array region.
- Caches may manage coherence at cache-line granularity while transfers between certain cache levels use sectors/bursts or finer units.
- `float32` takes 4 bytes in a typed array, whereas ordinary JavaScript objects are not necessarily laid out as contiguous `float32` sequences.

### 3.1. A Line Differs from the Bytes One Instruction Needs

Example:

```text
Read instruction:  needs 4 bytes at address A
Line containing A: 64 bytes (assumed)
Instruction out:   4 bytes delivered to register / instruction datapath
```

The CPU does not "arbitrarily turn a 4-byte read into a 64-byte arithmetic operation." It still returns a value matching the instruction's type and size. **Cache management and provisioning** simply happen in blocks larger than the operand size.

### 3.2. Cache Line Boundaries

Given line size \(L\), a byte address \(a\) belongs to line index:

\[
\operatorname{lineIndex}(a)=\left\lfloor\frac{a}{L}\right\rfloor
\]

Starting address of that line:

\[
\operatorname{lineStart}(a)=
\left\lfloor\frac{a}{L}\right\rfloor L
\]

Example with \(L=64\):

| Byte Address | Line Containing Byte | Offset Within Line |
| ---: | --- | ---: |
| 0 | 0–63 | 0 |
| 4 | 0–63 | 4 |
| 60 | 0–63 | 60 |
| 63 | 0–63 | 63 |
| 64 | 64–127 | 0 |
| 130 | 128–191 | 2 |

In this table, addresses are measured from a zero-based coordinate space for illustration. Real caches also involve physical/virtual address mapping, sets, and tags.

## 4. A Value Can Span Two Lines

Suppose an instruction needs to read an 8-byte value starting at offset 60 of a 64-byte line.

```text
Cache line A: bytes 0 .................................... 63
                                                   [60 61 62 63]
Cache line B: bytes 64 .................................. 127
              [64 65 66 67]

An 8-byte value starting at byte 60:
  last 4 bytes belong to line A
  first 4 bytes belong to line B
```

The value **crosses a line boundary** (*split-line access*). Depending on the CPU, cache state, and instruction type, the access may require data from two lines and incur a different cost than a value contained wholly within one line.

For a span of \(S\) bytes starting at address \(a\), in a fixed contiguous-line model, the number of lines touched is:

\[
N_{\mathrm{lines}}
=
\left\lfloor\frac{a+S-1}{L}\right\rfloor
-
\left\lfloor\frac{a}{L}\right\rfloor
+1
\]

for \(S>0\). If \(S=0\), the number of lines touched is 0.

### 4.1. Alignment Is Related but Not Identical

**Alignment** typically means the starting address of a value/chunk is a multiple of a specified size, such as 4, 8, 16, 32, or 64 bytes.

- An address divisible by 8 is **8-byte aligned**.
- An address divisible by 64 is **64-byte aligned**.
- 8-byte data-type alignment **does not mean** 64-byte cache-line alignment.

For a 64-byte data region:

- If it starts on a 64-byte line boundary, it can sit in **one line**.
- If it starts at offset 4, it spans **two lines**.

Alignment optimizations can help certain workloads and vector instructions, yet they can also introduce padding and consume more RAM. You should not align every object to 64 bytes merely to "use the cache faster."

### 4.2. Do Typed Arrays Guarantee Cache-Line Alignment?

`Float64Array` requires the view's byte offset to be a multiple of 8 bytes per element type; that **does not guarantee the buffer starts on a 64-byte cache-line boundary**. Never infer a buffer's physical address solely from `byteOffset` in JavaScript.

`DataView` supports reading numeric values at arbitrary byte offsets per its API; it can illustrate unaligned data **in terms of buffer format**, yet it does not let pure JavaScript code directly measure physical alignment against CPU cache-line boundaries.

## 5. Units of Data Exchange: Byte, Line, Burst, and Page

"Unit of memory exchange" is an easily misunderstood phrase because **each layer has a different granularity**.

| Unit | Typical Meaning | What Not to Confuse It With |
| --- | --- | --- |
| **Byte / element** | The value the program wants to read/write | Every byte traveling individually to DRAM |
| **Instruction operand** | Scalar or vector load/store of a defined size | Operand size equaling cache-line size |
| **Cache line** | Block for identification, loading, replacement, and usually coherence granularity | Every interconnect transferring a whole line in one cycle |
| **Sector / transfer beat / burst** | Unit of transfer on a specific bus or device | Always equaling cache line on every machine |
| **Page** | Virtual–physical memory mapping unit, typically KiB or larger | Unit loaded on a typical cache miss |
| **Allocation block** | Size carved out by an allocator | Matching line or page in all cases |

For instance, on a system with 4 KiB pages and 64-byte lines, one page spans 64 lines. That is a model division; **4 KiB is not a universal page size**, as operating systems and architectures support multiple page sizes.

### 5.1. Cache Line and DRAM Burst Are Not the Same Concept

Memory controllers, DRAM, internal buses, and interconnects transfer data in bursts, beats, or sectors. A CPU may organize caches in 64-byte lines yet exchange data across a bus in smaller chunks, or satisfy a request from another core's cache.

Hence, a responsible statement is:

> When a miss occurs and the system needs the data line, filling the cache typically involves **an organizational unit larger than the requested byte**; exact physical transfer sizes and counts depend on the architecture.

You should neither say "every 4-byte read reads exactly 64 bytes directly from RAM" nor deduce "every cache miss produces exactly one DRAM transaction."

### 5.2. Cache Lines and Memory Pages

The **TLB (Translation Lookaside Buffer)** caches virtual-to-physical address translations. If accesses scatter across many pages, a program can also pay **TLB miss** costs, even when two scenarios touch a similar number of bytes at the cache-line level.

Two distinct optimization axes:

- **Cache locality:** pack bytes used together to utilize cache lines well.
- **TLB locality:** keep accesses within fewer pages or plan layout/large pages appropriately.

Good data layout often improves both, though they are not identical. Using huge pages carries trade-offs in memory management, fragmentation, and deployment privileges; never treat it as the automatic first step when a program seems slow.

## 6. Cache Hit, Cache Miss, and Line Fill

### 6.1. Cache Hit

When the line containing the target address is already in the relevant cache in a usable state, the CPU can retrieve the data from cache rather than reaching slower tiers. Typically L1 has lower latency than farther caches and DRAM, yet **there is no fixed cycle count true for all CPUs and all instructions**.

### 6.2. Cache Miss

Common reasons for a miss:

- The line has never been loaded into the cache within the active working window.
- The line was previously present but was evicted to make room for other data.
- Multiple addresses contend for the same cache sets.
- The line is no longer in a coherence state suitable for the current operation.

After a miss, the system can trigger a **line fill**, fetching the needed data into caches/buffers per cache design. Hardware may service multiple requests concurrently, prefetch ahead, or deliver the critical word first depending on the microarchitecture.

### 6.3. Three Classical Miss Models

| Type | Conceptual Description | Example |
| --- | --- | --- |
| **Compulsory / cold miss** | First touch of a line within the observation window | Scanning a brand-new array |
| **Capacity miss** | Working set exceeds the cache's useful retention capacity | Two large arrays alternating until old data is evicted |
| **Conflict miss** | Lines compete for mapping slots in the same cache sets | A specific stride repeatedly hits addresses mapped to the same set |

This is an **explanatory model**, not three separate hardware counters always measurable cleanly. Modern caches feature replacement policies, prefetching, coherence, and much more; real-world behavior is more intricate.

## 7. Spatial Locality: Capitalizing on Adjacent Bytes

**Spatial locality** means that after reading one location, the program is likely to soon access nearby locations.

Suppose we have 1,024 contiguous `float32` values: a 4,096-byte payload. With 64-byte lines and alignment on a line boundary, the data spans:

\[
4096 / 64 = 64\text{ lines}
\]

A loop reading each element in order:

```typescript
function sumSequential(values: Float32Array): number {
  let sum = 0;

  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }

  return sum;
}
```

Each read requests 4 bytes at the instruction level, yet adjacent reads can utilize data already on the loaded line.

**What you must not infer:** that the loop will cause exactly 64 cache misses, exactly 64 DRAM reads, and nothing else. Actual misses depend on alignment, initial cache state, cache levels, prefetching, and other accesses. The calculation 64 is merely **the minimum number of lines spanning the payload** under the stated alignment assumption.

### 7.1. Stride: Jump Distance Between Reads

If we replace the loop with:

```typescript
function sumStride16(values: Float32Array): number {
  let sum = 0;

  for (let i = 0; i < values.length; i += 16) {
    sum += values[i];
  }

  return sum;
}
```

Each step jumps 16 `float32` elements, or **64 bytes**. Assuming 64-byte alignment, each subsequent 4-byte read touches a fresh line, skipping the remaining 60 bytes of the line.

In this simple model, the ratio of useful value bytes to cache-line payload bytes touched is:

\[
u = \frac{4}{64} = 6.25\%
\]

We can say **cache-fill data amplification** reaches roughly \(64/4 = 16\times\) the bytes actually used, if each line must be loaded afresh and unused elements are not needed elsewhere.

**Important:** `sumStride16` performs fewer additions than `sumSequential`. You must not time both functions and declare one faster or slower "for the same work"; they **read different element sets**. To compare performance on the same problem, ensure the results and number of genuinely needed elements remain equivalent.

### 7.2. Strides Are Not Always Equally Bad

Hardware prefetchers can detect some regular strided access patterns and request data ahead of time. However, prefetching does not make data free: if most bytes go unused, the program can still waste bandwidth and cache capacity. Moreover, some CPUs or access patterns are not prefetched effectively.

Stride also interacts with cache set mapping and memory pages. A very large stride can incur both **cache misses** and **TLB misses**.

## 8. Temporal Locality: Reusing Data While Still Cached

**Temporal locality** means recently used data is likely to be used again quickly enough that it still resides in cache.

Example:

```text
Option A:
  Scan positions array
  Scan velocities array
  Scan positions array again after lots of other work

Option B:
  Within a chunk:
    read chunk positions
    read chunk velocities
    update and reuse chunk positions
  Move to next chunk
```

If a chunk is small enough that required data coexists in the target cache level, chunked processing can increase reuse.

However, **"fits in cache"** does not simply mean total bytes are smaller than the L1/L2 capacity listed on a CPU datasheet. You must also account for:

- Whether the cache is shared or private per core.
- Associativity and set mapping.
- Other data used by the program/runtime.
- Input buffers, output buffers, and temporary data.
- How the loop accesses each column.
- Replacement and prefetching.

### 8.1. Working Set

The **working set** is the dataset a program genuinely needs during a processing interval. If the working set routinely exceeds useful cache capacity with little reuse, the program can suffer heavy line eviction.

A problem with 100 MB of total data that processes a 64 KiB chunk at a time can utilize cache better than a 1 MB problem jumping randomly and contending on sets. **Total dataset size is not the sole measure of locality.**

## 9. Row vs. Column Example: Same Data, Different Access Order

A 2D array can be stored in a 1D buffer in **row-major** order. With \(R\) rows and \(C\) columns:

\[
\operatorname{index}(r,c)=rC+c
\]

With `Float64Array`, each element takes 8 bytes. Row-major traversal typically accesses consecutive indices:

```typescript
function sumRowMajor(
  data: Float64Array,
  rows: number,
  cols: number
): number {
  if (data.length !== rows * cols) {
    throw new Error("Matrix dimensions mismatch");
  }

  let sum = 0;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      sum += data[r * cols + c];
    }
  }
  return sum;
}
```

Swapping the two loops:

```typescript
function sumColumnOrder(
  data: Float64Array,
  rows: number,
  cols: number
): number {
  if (data.length !== rows * cols) {
    throw new Error("Matrix dimensions mismatch");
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

The second loop jumps by a stride of `cols × 8` bytes as `r` increments, so spatial locality may suffer when the column count is large.

### 9.1. Same Values, Not Necessarily Bit-for-Bit Identical Float Sums

Both functions read the exact same elements, yet **addition order differs**. Binary floating-point numbers suffer rounding error, so sums may not match bit for bit.

For benchmarks comparing **the same work**, check outputs within a defined tolerance, or use an operation/numeric type with suitable associativity guarantees. Never change traversal order and declare two functions arithmetically identical merely because they visit every cell.

### 9.2. Loop Interchange Is Not Always Permitted

If an algorithm has data dependencies—such as updating cell `(r,c)` based on a **newly written** result in a prior cell—reordering loops can alter semantics. Locality optimization is valid only when invariants and computation dependencies are proven preserved.

## 10. AoS and SoA Viewed Through a Cache Line

Suppose each particle has four fields `x`, `y`, `vx`, `vy`, all `float32`, 4 bytes each. In a packed binary **Array of Structures (AoS)** representation, each particle takes 16 bytes:

```text
AoS, each Particle = 16 bytes:

64-byte cache line:
[x0 y0 vx0 vy0][x1 y1 vx1 vy1][x2 y2 vx2 vy2][x3 y3 vx3 vy3]
```

If a task only sums `x`, it uses 4 bytes of `x` out of every 16-byte particle; the remaining fields are loaded on the same line without serving this computation. The ideal useful-byte ratio is roughly 25%, considering only the values read in that task.

With **Structure of Arrays (SoA)**:

```text
posX: [x0 x1 x2 x3 x4 x5 ...]
posY: [y0 y1 y2 y3 y4 y5 ...]
velX: [vx0 vx1 vx2 vx3 vx4 ...]
velY: [vy0 vy1 vy2 vy3 vy4 ...]

One cache line in posX can hold:
[x0 x1 x2 x3 x4 x5 x6 x7 x8 x9 x10 x11 x12 x13 x14 x15]
```

If the loop reads only `x`, SoA uses most of the loaded bytes. If the loop updates both `x` and `y` from `vx` and `vy`, the arrays can be scanned sequentially.

### 10.1. Illustrative Code

```typescript
type ParticleColumns = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

function advanceSoA(
  data: ParticleColumns,
  dt: number
): void {
  const n = data.x.length;

  if (
    data.y.length !== n ||
    data.vx.length !== n ||
    data.vy.length !== n ||
    !Number.isFinite(dt)
  ) {
    throw new Error("Invalid data");
  }

  for (let i = 0; i < n; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}
```

This code assumes all coordinate/velocity elements have been validated as domain-appropriate values. With `Float32Array`, arithmetic may round when stored back as float32 and can produce infinities if values overflow range. Arithmetic invariants should be checked separately when required.

**Note:** `Readonly<ParticleColumns>` only prevents reassigning object properties at the TypeScript type level; the underlying typed arrays remain mutable. The function above **intentionally writes** to `x` and `y`, so it needs an exclusively owned workspace to prevent two tasks from modifying buffers simultaneously.

### 10.2. When Can AoS Still Be Better?

If a task regularly processes **all fields of one particle** at once before moving to the next, packed AoS can exhibit good locality. SoA creates multiple parallel access streams; its net benefit depends on caches, compiler, vectorization level, and how many columns are used.

Specifically in JavaScript, `Array<{x,y,vx,vy}>` is not equivalent to 16-byte packed binary AoS: each element can be a separately allocated object. To compare AoS vs. SoA at the memory level, use **representations with well-defined layouts**, such as `ArrayBuffer`/`DataView`/typed arrays or a language offering explicit struct layout control.

## 11. Useful Bandwidth vs. Transferred Data Bandwidth

An application needs to compute on \(N\) `float32` numbers, 4 bytes each. The **useful bytes** for one read pass is:

\[
B_{\text{useful}}=4N
\]

If the layout places each useful number on a separate cache line and no other data on those lines is used, the 64-byte line-fill model gives:

\[
B_{\text{line}} \approx 64N
\]

Useful fraction:

\[
\eta=\frac{B_{\text{useful}}}{B_{\text{line}}}
=\frac{4}{64}=6.25\%.
\]

We call the data fetched beyond actual need **read amplification** within the model's scope.

### 11.1. An Example with One Million Values

Suppose we need to read 1,000,000 `float32` values:

- Useful value payload: \(1,000,000 \times 4 = 4,000,000\) bytes, about **4 MB** decimal.
- Sequential access, aligned region, and every line serving multiple elements: line bytes containing data total close to **4 MB**.
- Accessing one value per distinct line: total line fills could approach **64 MB** if no line is already cached and none is reused.

Assuming effective transfer bandwidth \(W\) bytes/second, a very rough lower bound from data transfer alone is:

\[
T_{\text{transfer}}\gtrsim \frac{B_{\text{line}}}{W}
\]

This formula is helpful only when the workload is genuinely **bandwidth-bound** and \(B_{\text{line}}\) accurately represents traffic at the measured tier. If the program is bound by latency, multiplication, branches, TLB, or synchronization, dividing bytes by peak bandwidth mispredicts runtime.

### 11.2. Do Not Arbitrarily Double-Count Bytes

An L1 cache miss does not equal a DRAM read. If the line is in L2, data can be served from L2. If shared across cores, cache-to-cache transfers may occur. Therefore, when estimating **DRAM bandwidth**, never multiply L1 misses by 64 and call it real DRAM bytes.

Choose the metric matching your question:

- **L1 misses:** data absent from L1 when needed.
- **LLC misses:** data not found in the corresponding last-level cache per hardware counters.
- **Memory controller bytes:** actual traffic to DRAM reported by system tooling.
- **Application useful bytes:** value bytes the algorithm actually requires.

These metrics can differ substantially.

## 12. Writing Data: Store, Write Allocate, and Write-Back

Reads and writes do not share identical optimization mechanics. A `store` writing a few bytes to an address can interact with a cache line in different ownership states.

### 12.1. Write Hit

If the line already resides in cache in a writable state, the CPU can modify the needed bytes in cache. With a **write-back cache**, the line is marked *dirty* and written to lower tiers only when policy demands, such as on eviction or explicit synchronization.

With **write-through**, updates propagate to lower tiers per policy. Many modern CPUs use write-back variants at appropriate cache levels, though not all memory regions and devices share identical policies.

### 12.2. Write Miss and Read For Ownership (RFO)

On many caches using a **write-allocate** policy, a store to a line not present with write permission can cause the CPU to request line ownership, commonly called **Read For Ownership (RFO)**. The line's data is brought into the cache hierarchy before modifying the target bytes.

Model:

```text
CPU wants to write 4 bytes to a line not ready for writing
  └─ request ownership of the line
      └─ may have to fetch line data / change coherence state
          └─ modify 4 bytes in the line
              └─ later may write back the dirty line
```

Thus, an operation that looks like a pure **write** can generate **read traffic to obtain ownership**, followed by **write-back traffic**. This is a source of **write amplification** often overlooked in bandwidth estimates.

Do not assume every store triggers RFO: the line may already be cached with write permission; store buffers, write combining, non-temporal stores, or other memory policies can alter the path.

### 12.3. Non-Temporal Stores and Streaming Writes

Some ISAs and compilers provide **non-temporal stores** or streaming-write hints to limit cache pollution when writing large amounts of data unlikely to be read back soon. This can reduce overhead in bulk workloads, depending on alignment, size, buses, and whether the data is read shortly afterward.

This is a low-level optimization tool: do not assume every large write loop needs non-temporal stores. In pure JavaScript/TypeScript, authors typically have no direct control over emitting such instructions.

## 13. Cache Coherence: Same Line, Multiple Cores

When multiple CPU cores have private caches while accessing shared memory, hardware must maintain **cache coherence** under the architecture's model.

Protocols such as variants of **MESI/MOESI** use states to track whether a line may be shared, owned for writing, modified, or needs invalidation in other caches. Exact state meanings and transfer mechanisms vary by implementation.

A common rule is: for a core to modify a cache line that might be shared, it needs appropriate write permission, and invalid copies in other caches must be handled.

**Coherence granularity is typically a cache line or an architecture-defined unit, not necessarily the exact named variable declared by the programmer.**

### 13.1. True Sharing and False Sharing

**True sharing:** two threads genuinely read/write the same value or dependent data—for example, both incrementing `counter`. Proper synchronization and conflict management are required.

**False sharing:** two threads modify **two different variables** residing in **the same coherence unit**. Logically they share no variable; in hardware, both contend for write ownership of the same line.

Illustrative example with a 64-byte line:

```text
One cache line:
+-------------------------------+-------------------------------+
| counterA (8 bytes)            | counterB (8 bytes)            |
+-------------------------------+-------------------------------+
| ........... other bytes on the same cache line .............  |
+---------------------------------------------------------------+

Core 0: repeatedly writes counterA
Core 1: repeatedly writes counterB

Two distinct variables, yet line write ownership may bounce back and forth.
```

False sharing can force a line to repeatedly change state or invalidate, creating coherence traffic and dropping throughput.

### 13.2. Atomics Do Not Eliminate False Sharing

`Atomics.add` or `std::atomic` satisfies atomic update semantics under the language memory model, yet **does not guarantee two distinct atomics sit on separate cache lines**.

Two independent counters updated via atomics can still contend on the same line if placed adjacent to each other. Conversely, placing two variables on separate lines does not make concurrent writes to **one shared variable** safe.

### 13.3. Padding and Alignment for Independently Written Data

In C++, alignment can be illustrated as:

```cpp
#include <atomic>
#include <cstddef>
#include <cstdint>

struct alignas(64) CounterSlot {
    std::atomic<std::uint64_t> value{0};
};

static_assert(alignof(CounterSlot) >= 64);
static_assert(sizeof(CounterSlot) % 64 == 0);
```

Under an appropriate ABI, an array of `CounterSlot` is 64-byte aligned, spacing consecutive slots by multiples of 64 bytes. This **can reduce false sharing** between counters when coherence granularity is 64 bytes and write ownership is separated as intended.

Yet this is not a universal recipe:

- Line/coherence size may differ from 64 bytes.
- Padding **expands working-set size** and can hurt read locality.
- Two counters that are rarely written or always updated by the same core do not necessarily need line separation.
- Multi-field data types or other layouts may require separate analysis.

Use padding only when there is evidence of false sharing or a workload with substantial risk of it.

## 14. JavaScript SharedArrayBuffer Example and Model Limits

In environments permitting `SharedArrayBuffer`, multiple workers can share memory and use `Atomics`. Example setting up two counters:

```javascript
const shared = new SharedArrayBuffer(256);
const counters = new Int32Array(shared);

// Two adjacent positions (4 bytes per element):
const nearA = 0;
const nearB = 1;

// Two positions 64 bytes apart in the view:
const farA = 0;
const farB = 16;

// Within respective workers, one can use:
Atomics.add(counters, nearA, 1);
Atomics.add(counters, nearB, 1);
```

This code **merely illustrates relative positions in a buffer**; it is not a complete benchmark and proves no performance claim. Indices `0` and `16` are 64 bytes apart, yet the buffer's starting address cannot be proven 64-byte aligned via the JavaScript API. Two positions 64 bytes apart definitely cannot lie on **one** 64-byte line in the linear address model, though they may still encounter other resource contention.

To genuinely measure false sharing, you need:

1. Separate workers, never running both increments sequentially inside one worker.
2. Confirmation that workers run on cores/CPUs with relevant cache topology.
3. Synchronized start timing and identical update counts.
4. Multiple timed runs, separating worker startup overhead from the loop.
5. Proper baselines and validation of all final counter values.
6. Not attributing any timing difference solely to false sharing when scheduler/JIT/Atomics also play a role.

`SharedArrayBuffer` also depends on environment configuration and platform security requirements, especially on the web. Do not introduce it solely for benchmark examples if the product environment does not require shared memory.

## 15. Cache Pollution and Data Lifetime

**Cache pollution** happens when lines unlikely to be reused are brought into cache, evicting important hot data.

For instance, an algorithm scanning a huge table once can degrade the hit rate of a small structure reused repeatedly. In systems handling multiple data types, coordinating phase scheduling can matter as much as individual data-structure layout.

Mental model:

```text
Working set A: 64 KiB lookup table, read very frequently
Working set B: 200 MiB report output buffer, written once and discarded

If B displaces A in useful cache levels,
subsequent lookups may suffer higher cache misses.
```

Mitigations include batching, limiting unnecessary data passing through caches, or on some platforms using streaming/non-temporal mechanisms. Still, **optimizing cache pollution must be guided by access order and measurement**, not merely by listing array sizes.

## 16. Cache Sets, Associativity, and Conflict Misses

A cache does not necessarily permit any memory line to sit in any slot. Many designs divide a cache into **sets**, each containing a fixed number of **ways**.

Conceptual example:

```text
Cache composed of multiple sets:
  Set 0: Way 0 | Way 1 | ... | Way W-1
  Set 1: Way 0 | Way 1 | ... | Way W-1
  ...
```

An address maps to a set according to the cache's indexing scheme. If multiple actively needed lines map to the same set and exceed available ways, they can continuously evict one another even when total data size is far smaller than nominal cache capacity.

**Conflict misses** explain why a specific stride or pair of arrays at particular addresses can perform unexpectedly poorly.

However, set mapping on modern CPUs may employ hashing or complex schemes; never guess a simple set-index formula for a specific chip without verifying its architecture. In practice, it is usually better to:

- Test multiple sizes and strides rather than a single number.
- Avoid designing loops around address "tricks" without evidence.
- Favor general locality-friendly layouts and chunking before tuning for cache sets.

## 17. Hardware Prefetch: Automatic Optimization with Limits

CPUs can anticipate access patterns and fetch data ahead of instructions, cutting wait times for certain sequential or regular-strided streams.

Example:

```text
Accessed addresses:
A, A+64, A+128, A+192, ...

Some prefetchers can detect the regular stride and request upcoming lines.
```

Yet hardware prefetching:

- Cannot reliably predict addresses that depend on a previous lookup (*pointer chasing*).
- Can fall behind when multiple streams compete for bandwidth or too many lines are in flight.
- Does not eliminate wasted bytes transferred when lines only yield a few useful bytes.
- Can consume cache/bandwidth on mispredicted data.
- Behaves differently across CPUs and access patterns.

Therefore, developers should prioritize **layouts suited to sequential traversal and reduced indirection**, rather than relying on the prefetcher to fix everything.

### 17.1. Memory-Level Parallelism and Latency Hiding

A CPU can keep multiple memory requests in flight simultaneously; if a loop generates independent addresses, hardware can overlap request handling. Conversely, a pointer-chasing chain like:

```text
node = load(head)
node = load(node.next)
node = load(node.next)
...
```

has a dependency: the next node's address is unknown until the current node is loaded. This hides latency far worse than reading independently computed addresses.

Consequently, **two structures reading the exact same byte count can show vastly different latencies** due to memory-level parallelism, not solely cache-line utilization.

## 18. Blocking / Tiling to Reuse Cache Lines

A common matrix technique is **blocking** or **tiling**: partition data into blocks that fit cache reuse capacity, finish each block, and move on.

Conceptual example:

```text
Large matrix:
+------+------+------+
|Tile A|Tile B|Tile C|
+------+------+------+
|Tile D|Tile E|Tile F|
+------+------+------+
|Tile G|Tile H|Tile I|
+------+------+------+

Instead of scanning distant regions repeatedly:
  process required data within one tile,
  reuse lines still in cache,
  then move to the next tile.
```

Tiling helps especially when an algorithm reuses values within a neighborhood many times, such as matrix multiplication, stencils, or image filters. If each element is read only once in a single sequential stream, tiling may bring negligible gain.

### 18.1. Estimating Working Set for a Tile

Suppose one step needs three `float32` regions simultaneously, `T` elements each. Combined payload is:

\[
B_{\mathrm{tile}} \approx 3 \times T \times 4 = 12T\text{ bytes}
\]

If we budget payload to stay within roughly 24 KiB:

\[
T \le \frac{24\times1024}{12}=2048.
\]

This is a **starting estimate**, not proof that 2,048 elements is optimal. The cache also needs space for stack, metadata, lookup tables, and other tasks' working sets; associativity and compiler codegen also matter.

### 18.2. Chunk Processing Code

```typescript
function advanceInChunks(
  positions: Float32Array,
  velocities: Float32Array,
  dt: number,
  chunkSize: number
): void {
  if (
    positions.length !== velocities.length ||
    !Number.isFinite(dt) ||
    !Number.isSafeInteger(chunkSize) ||
    chunkSize < 1
  ) {
    throw new Error("Invalid parameters");
  }

  for (let start = 0; start < positions.length; start += chunkSize) {
    const end = Math.min(start + chunkSize, positions.length);

    for (let i = start; i < end; i++) {
      positions[i] += velocities[i] * dt;
    }
  }
}
```

For a simple loop reading two arrays and writing one like this, an **unchunked** version may be equally fast or faster due to lower loop overhead. This example illustrates chunking mechanics; it does not claim tiling always helps. Benefits typically appear when each chunk is **reused across multiple passes**, or when partitioning write ownership across workers.

## 19. When Locality Meets ECS, Sparse Sets, and Large Data Structures

In Entity–Component–System (ECS), components of the same kind can live in dense arrays for fast system scans. Yet a system often needs **multiple components**.

Example:

```text
Position IDs: [E-1, E-2, E-5, E-8]
Velocity IDs: [E-2, E-5]

Position values: [p1, p2, p5, p8]
Velocity values: [v2, v5]
```

You must not pair `Position[i]` with `Velocity[i]` merely because both are at index `i`. You must join by ID or maintain a layout/chunk guaranteeing columns at the same index belong to the same entity.

Regarding locality:

- **Sparse set:** provides a dense array favorable for scanning one component type; accessing another component may require ID-to-index lookup and cause indirect access.
- **Archetype/chunk:** groups entities sharing the exact same component set; a system typically reads only needed columns within the chunk. Can boost locality when workloads are stable.
- **Frequent structural changes:** adding/removing components may move entities across groups or update indices. Count that cost too.
- **SIMD:** easier to exploit when homogeneous numeric data has suitable layout and access streams; dense arrays alone do not guarantee auto-vectorization.

Identity and data ownership must remain correct before optimizing. When a system deletes an entity via swap-and-pop, another entity's dense position changes; cache lines are not responsible for keeping business IDs or handles consistent.

## 20. When to Prioritize Fewer Bytes vs. Less Indirection?

There are at least three distinct bottlenecks:

1. **Bandwidth-bound:** the program must transfer huge byte volumes, and the CPU computes faster than data arrives. Cutting loaded bytes, choosing SoA, or suitable compression can help.
2. **Latency-bound:** dependent access chains or non-overlapping misses stall the CPU. Cutting pointer chasing and placing indexed/packed data close together can help.
3. **Compute-bound:** arithmetic, branches, or type conversions dominate time. Cache optimizations may yield little compared to algorithmic improvements and vectorization.

A workload can also shift bottlenecks across dataset sizes or CPUs.

Examples:

| Workload | Notable Risk | Experiment Direction |
| --- | --- | --- |
| Sequential scan of hundreds of MB of numbers | Bandwidth / cache capacity | SoA, drop unused fields, batching, compression if warranted |
| Random linked-list traversal | Latency and pointer chasing | Indices / packed vectors, reduce hop count |
| Multiple workers updating adjacent counters | Coherence / false sharing | Partitioning, local counters, padding if measured |
| Matrix multiplication | Data reuse and compute | Tiling, loop ordering, platform SIMD/BLAS |
| Iterating sparse entities | Scanning empty slots or cross-lookups | Packed active sets, sparse indices/chunks |
| Single-pass scan of a huge table | Cache pollution | Streaming access, scheduling, chunking if reused |

## 21. Measurement Methodology: Proving Instead of Guessing

A benchmark can mislead if it compares two functions doing **different amounts of work**, or if the compiler/runtime optimizes away the computed result.

Practical workflow:

1. **Define a real task:** e.g., sum one million numbers, update positions, or read one field across all records.
2. **Create semantically equivalent representations:** packed AoS and SoA, or two traversal orders of the same matrix.
3. **Keep data identical and verify outputs:** distinguish layout bugs from floating-point rounding differences due to order.
4. **Warm up and run many iterations:** JIT and memory allocators can skew initial runs.
5. **Sweep dataset sizes:** fitting in cache, near cache boundaries, larger than LLC, and larger than the test's working RAM (within safe bounds).
6. **Measure both memory and CPU:** time, throughput, allocations/GC, and hardware counters when available.
7. **Control the environment:** CPU scaling, core affinity if available, background processes, thermals, thread counts, and allocation strategy.
8. **Test on representative workloads:** reads, writes, joins, insertions/deletions, and realistic data densities.
9. **Interpret results strictly within the evidence:** fewer misses alone do not prove the whole application is faster.

### 21.1. Illustrative JavaScript Benchmark Skeleton

```typescript
function timeRun(
  label: string,
  run: () => number,
  repetitions: number
): void {
  if (!Number.isSafeInteger(repetitions) || repetitions < 1) {
    throw new Error("Invalid repetitions");
  }

  // Warm up the code path before timing.
  let checksum = run();
  checksum += run();

  const start = performance.now();
  for (let i = 0; i < repetitions; i++) {
    checksum += run();
  }
  const elapsed = performance.now() - start;

  console.log({
    label,
    milliseconds: elapsed,
    checksum,
  });
}

const cols = 1024;
const rows = 1024;
const matrix = new Float64Array(rows * cols);

for (let i = 0; i < matrix.length; i++) {
  matrix[i] = (i % 127) / 127;
}

timeRun(
  "row-order",
  () => sumRowMajor(matrix, rows, cols),
  20
);

timeRun(
  "column-order",
  () => sumColumnOrder(matrix, rows, cols),
  20
);
```

This code uses `performance.now()` in a JavaScript environment supporting that API. This is **not a standardized benchmark**: two warm-up runs are rarely enough, and you need multi-sample distributions, noise control, and tolerance-checked checksums. Results depend on machine, runtime, JIT, and data placement.

More importantly, this benchmark measures only **observed elapsed time**; it **does not directly measure cache lines or DRAM bytes transferred**. To conclude a change reduced misses or bandwidth, pair it with profiling tools and hardware counters suited to your OS and CPU.

### 21.2. Target Measurement Table

| Metric | Meaning | What to Check |
| --- | --- | --- |
| Time per iteration | Real task performance | P50/P95, variance, and repetition count |
| Throughput | Useful elements or bytes/s | Is work equivalent across variants? |
| L1/LLC misses | Missing lines at measured cache level | Counter names/scopes vary by CPU |
| DRAM read/write bytes | Traffic at memory controller | Do not extrapolate from L1 misses × 64 |
| Instructions/cycles | Execution cost | IPC is affected by both branches and dependencies |
| Cache-to-cache transfers | Hint of coherence traffic | False sharing needs corroborating evidence |
| Memory allocation & GC | Runtime cost | Object layout differs from typed arrays |
| Cache/TLB misses across sizes | Working-set and page impact | Never conflate the two miss types |

## 22. Common Misconceptions

**"The CPU reads just 4 bytes, so accessing one `float32` is super cheap."** The CPU may need to load a larger line on a cache miss; consider locality and cache tiers.

**"Every 4-byte read triggers a 64-byte read from DRAM."** False. Cache hits, prefetching, other cache levels, cache-to-cache transfers, and internal buses can participate; 64 bytes is also not universal.

**"Cache lines and pages are the same thing."** No. Cache lines are much smaller and serve a different purpose than pages/TLB.

**"8-byte alignment means cache-line alignment."** No. The two conditions have different sizes.

**"Cache misses equal DRAM accesses."** No. A miss at one cache level can be served by a lower cache level.

**"AoS is always slower than SoA."** No. Depends on fields used per task, actual language layout, access pattern, and CPU.

**"`Float32Array` is always aligned to 64-byte boundaries."** The API does not guarantee 64-byte alignment solely from element type.

**"Sequential traversal has zero misses."** First-time scans of large arrays still incur cold misses; data exceeding cache or set conflicts still miss. Sequentiality mainly increases **useful utilization of loaded bytes** and helps prefetching.

**"A loop with fewer instructions is always faster."** If each instruction touches a different line or hits dependent memory chains, wait time can outweigh instruction cost.

**"Writes only write, so there is no read traffic."** Under write-allocate/RFO and certain coherence states, writes may need to fetch line ownership/data first.

**"Using atomics eliminates false sharing."** Atomics do not place variables on separate cache lines; they address a different synchronization problem.

**"64-byte padding is always optimal."** No. Padding enlarges the working set, can hurt locality, and real coherence granularity may differ.

**"Cache lines determine whether a program is right or wrong."** Cache lines affect performance and coherence, not logical identity, data invariants, or transactions. Correctness remains the responsibility of data contracts and synchronization.

## 23. Hands-On Exercises

### Exercise 1: Count Values per Line

Assume a 64-byte cache line.

**Task:** How many 4-byte `float32`, 8-byte `float64`, and 16-byte fixed binary records fit in one line if contained wholly within the line and packed contiguously?

**Hint:** 16, 8, and 4 values, respectively. These are theoretical counts given suitable alignment; a record can straddle a line boundary.

### Exercise 2: Value Straddling Two Lines

With a 64-byte cache line, an 8-byte value starts at address 124.

**Task:** How many lines does it span? Identify the address ranges of those lines.

**Hint:** The value spans 124 to 131; it touches lines 64–127 and 128–191.

### Exercise 3: Estimate Read Amplification

A task needs one 4-byte `float32` from each 64-byte record, stored contiguously with each line holding exactly one record.

**Task:** Compute the useful-byte ratio if every record genuinely forces a 64-byte line load and remaining fields go unused.

**Hint:** \(4/64 = 6.25\%\). This is a model payload ratio, not measured DRAM traffic if data is already cached.

### Exercise 4: Loop Order Analysis

A `Float64Array` matrix is stored row-major with 4,096 rows and 512 columns.

**Task:** Compare the byte stride when iterating `row` in the outer loop and `column` in the inner loop versus swapping the two loops.

**Hint:** In row-major order, each column step advances 8 bytes. In column-first order, each row step advances \(512 \times 8 = 4096\) bytes. Also analyze TLB/page effects over large step counts.

### Exercise 5: Distinguish Cache Line and Page

A hypothetical system uses 64-byte cache lines and 4 KiB pages.

**Task:** How many lines fit in one page? If a program touches just one byte per page, why can it suffer both cache misses and TLB pressure?

**Hint:** \(4096/64 = 64\) lines/page. The program uses very few bytes per page while spreading accesses across many address translations.

### Exercise 6: Identify False Sharing

Two workers each update their own 8-byte counter. Both counters reside in the same 64-byte cache line.

**Task:** Explain why coherence traffic can arise despite independent variables. Choose two solutions to consider and state their trade-offs.

**Hint:** Separate lines/padding or accumulate in local counters and merge in batches; trade-offs include extra RAM or a merge/consistency step.

### Exercise 7: Design Data Layout for ECS

A `MovementSystem` reads only `positionX` and `velocityX` for 300,000 entities per frame, while UI systems occasionally read all fields of a single entity.

**Task:** Propose AoS, SoA, or a hybrid layout. Specify how to join by ID and the policy for keeping structures valid when entities are deleted.

**Hint:** SoA for hot columns can cut unused byte loads. Single-entity lookups should use a handle/ID rather than an unstable dense slot. Deletion must update all columns and indices.

### Exercise 8: Optimize Without Changing Results

You are tasked with optimizing a matrix traversal function by swapping loop order.

**Task:** Write tests validating outputs, describe cases where reordering is forbidden due to data dependencies, and define acceptance criteria for floating-point differences if any.

**Hint:** Test varied matrices, edge values, and algorithms with in-place updates. Floating-point addition is not strictly associative, so pick tolerances suited to the domain.

### Exercise 9: Design a Controlled Microbenchmark

You want to test whether placing two counters on separate cache lines improves performance.

**Task:** Describe the control setup, how to exclude worker startup cost, how to verify update counts, repetition counts, and what cannot be concluded from elapsed time alone.

**Hint:** Two workers genuinely running concurrently, same iteration counts and atomic mechanism; vary only layout while holding everything else equal. Use profilers/coherence counters when available.

### Exercise 10: Chunking Problem

A compute step requires two source arrays and one output array, each `float32`. We want the combined payload of the three active chunks not to exceed 48 KiB.

**Task:** Compute the maximum elements per chunk under the payload model and explain why that is not guaranteed to be the optimal tile size.

**Hint:** \(3 \times 4 \times T \le 48 \times 1024\), so \(T \le 4096\). Working sets also include temporaries, cache conflicts, other compute steps, and overhead.

## 24. Checklist When Choosing a Cache-Line-Friendly Layout

- **Required data:** which fields does the loop actually read/write, and how many bytes per element?
- **Physical layout:** do you know the real layout, or are you guessing from language-level objects/types?
- **Granularity:** how many bytes per load/store instruction, what is the cache-line size, and what is the page size?
- **Spatial locality:** after a read, are adjacent bytes used soon?
- **Temporal locality:** is data reused before eviction from cache?
- **Stride and alignment:** does it split lines, jump far, or cause frequent set conflicts?
- **Write path:** are there notable write-allocate/RFO, write-back, or coherence costs?
- **Concurrency:** do write regions of two workers overlap or cause false sharing?
- **Working set:** do layout and tiling fit the operation's useful cache?
- **Correctness:** does changing layout/order preserve IDs, units, business order, and outputs?
- **Metrics:** have you measured elapsed time, throughput, cache/TLB events, or memory traffic with suitable tools?
- **Replaceability:** are business contracts separated from internal layout so hardware tuning remains reversible?

## 25. Key Takeaways

**The cache line is a fundamental unit of organization and movement in many CPU caches; it is larger than most individual values read or written by single instructions.** When a line is absent from the appropriate cache level, loading it generally serves the surrounding address neighborhood. When a program uses adjacent bytes, the transfer cost is amortized across many operations; when it touches a few bytes and moves on, layout can waste cache and bandwidth.

Three takeaways to carry into lessons on locality, SoA, ECS, and SIMD:

1. **Place adjacent data intentionally:** favor sequential/chunked scans for hot fields, choosing AoS/SoA by operation rather than habit.
2. **Distinguish levels and units:** a 4-byte instruction operand, an assumed 64-byte cache line, transfer bursts, and pages/TLBs are distinct layers; an L1 miss does not automatically equal a DRAM read.
3. **Measure in real workloads:** cache hits, bandwidth, latency, prefetching, false sharing, and computation can each be separate bottlenecks.

Data should have explicit contracts and clear write ownership; physical layout can then be tuned independently. That is the essence of **DATA_ORIENTED_PROGRAMMING**: let the hardware model guide how data is arranged and processed, while keeping correctness, reasonability, and empirical measurements as the standard.
