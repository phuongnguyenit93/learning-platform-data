# Sequential Scans Over Random Access When the Problem Allows

## Learning Objectives

After this lesson, you will be able to:

1. Explain **spatial locality** and **temporal locality**, and how cache lines, hardware prefetching, and the TLB affect memory access.
2. Recognize **sequential scan**, **strided access**, **random access**, **gather/scatter**, and **pointer chasing** patterns; distinguish algorithmic cost from hardware execution cost.
3. Know **when changing access order is permitted** while preserving business contracts, output order, reproducibility, and error-handling semantics.
4. Compare **row-major/column-major** traversal, AoS/SoA, typed arrays, per-record filtering, and batch/chunk processing to utilize cache-loaded data.
5. Write TypeScript examples for sequential computation, permutation-based traversal, sorting accesses for better locality, and **restoring output order**.
6. Analyze cases where **random access is the right choice**: sparse key lookups, graph traversal, point queries, ordering constraints, or datasets exceeding RAM.
7. Design fair measurements covering latency, throughput, cache/memory behavior, GC, preparation cost, and correctness, rather than assuming sequential scans are always faster.

---

## 1. The Core Question: Which Addresses Will the CPU Read, and in What Order?

Suppose an order analytics system needs to sum one million numeric values. Over the same dataset, you can traverse from the first element to the last, or read elements according to a shuffled list of indices.

Mathematically, both may require \(N\) additions, i.e., the same \(O(N)\) complexity. However, a computer does not perform additions in the abstract: **the CPU must bring data to where computation happens**. When data is contiguous, hardware generally has better opportunities to fetch in blocks and predict upcoming addresses. With random addresses, caches and prefetchers may be less effective.

In **Data-Oriented Programming (DOP)**, data is described via clear contracts and processed with explicit transformations. When performance matters, the follow-up question in **Data-Oriented Design (DOD)** is:

> "Which operation runs most frequently, and can it read the required values along a simpler, more contiguous access path **without changing the correct result**?"

The phrase **"when the problem allows"** is just as important as "sequential scan." A pathfinding algorithm must follow graph edges; an API looking up a single SKU among millions of products should not scan the entire catalog just to get sequential access. Computation order can carry business semantics or affect floating-point rounding error.

### 1.1. Real-World Scenario Example

A service has four tasks:

| Task | Natural access pattern | Priority |
|---|---|---|
| Sum total daily revenue | Scan required rows or columns | Projection, sequential traversal, fewer passes |
| Look up a single order by ID | Key/index access | Avoid reading millions of unrelated orders |
| Simulate positions of one million entities | Scan numeric components per frame | SoA/typed arrays, chunks, reuse |
| Traverse dependencies from a job | Follow graph edges | Suitable adjacency structure, visited tracking, correctness |

All four tasks process data, yet the best layout for each may differ. **Do not optimize one access pattern by slowing down or breaking another** if that path is critical.

## 2. What Is Locality?

### 2.1. Spatial Locality

**Spatial locality** is the tendency for a program, after accessing an address, to soon access nearby addresses.

Example traversing a typed array:

```typescript
function sumSequentialIntro(values: Float64Array): number {
  let sum = 0;

  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }

  return sum;
}
```

A `Float64Array` stores 8-byte elements consecutively inside the typed array's backing buffer. When the CPU reads `values[i]`, `values[i + 1]` typically sits right next to it. Steady access like this can make good use of cache lines and prefetching.

**This does not mean** the whole array fits in L1 or that every read is a cache hit. If the array exceeds cache working set capacity, the CPU still needs to bring new data from farther memory tiers.

### 2.2. Temporal Locality

**Temporal locality** is the likelihood that recently read data will be reused shortly.

For instance, an operation needs to compute several attributes from the same record. If the record is read once and its related fields are used immediately, the data may still reside in cache instead of requiring multiple passes over a large collection.

```typescript
type OrderMetric = Readonly<{
  quantity: number;
  unitPriceVnd: number;
  discountVnd: number;
}>;

function summarizeOrders(
  rows: ReadonlyArray<OrderMetric>
): Readonly<{ grossVnd: number; discountVnd: number }> {
  let grossVnd = 0;
  let discountVnd = 0;

  for (const row of rows) {
    grossVnd += row.quantity * row.unitPriceVnd;
    discountVnd += row.discountVnd;
  }

  return { grossVnd, discountVnd };
}
```

This illustrates **combining operations in a single pass**. Because it performs no overflow checks, it is not production-ready monetary arithmetic; real money requires explicit units, numeric bounds, and exact rounding policies.

### 2.3. Instruction Locality

Besides data caches, CPUs also have an **instruction cache** and optimizations around repeated execution paths. A loop with simple code and predictable branches can take good advantage of instruction locality.

However, this lesson focuses on the **data read path**: which fields are selected, at which locations, and how they are reused.

## 3. How Do Cache Lines, DRAM, TLB, and Prefetch Relate?

A conceptual model:

```mermaid
flowchart LR
    L["CPU loop"] --> C1["L1 data cache"]
    C1 --> C2["L2 cache"]
    C2 --> C3["Last-level cache if present"]
    C3 --> D["DRAM / RAM"]
    L -.-> T["TLB<br/>address translation"]
    T -.-> C1
```

Memory has multiple tiers; the CPU generally keeps recently used data regions in cache. Cache and TLB serve different roles: data caches hold bytes to be read; **the TLB caches virtual-to-physical address translations**.

### 3.1. Cache Lines and Block Access

Many common CPUs have a **64-byte cache line**. This number is an illustrative assumption; other architectures may differ.

With a `Float64Array` of 8-byte elements, a 64-byte region can hold:

\[
64/8=8\ \text{float64 elements}.
\]

If a loop reads `x[0], x[1], ..., x[7]`, neighboring elements can benefit from the same line already in cache. If it reads `x[0], x[8], x[16], ...`, under a 64-byte line model each step may use only 8 bytes from each line.

That **is not equivalent** to claiming "stride 8 has a 100% cache miss rate": already-cached data, alignment, hardware prefetching, and revisited elements all affect the outcome.

### 3.2. A Cache Miss Does Not Automatically Mean an SSD Read

An access missing in L1 may be served from L2, LLC, another core's cache, or RAM. **Page faults** and storage I/O are separate mechanisms.

With data scattered across many memory pages, a program may also incur **TLB misses**; the hardware then has to perform additional address translation work. Do not infer TLB misses from a single latency metric: inspect appropriate counters/profilers.

### 3.3. Hardware Prefetch

The **hardware prefetcher** attempts to predict upcoming addresses and load data ahead of time. A steadily increasing address sequence or constant stride is typically easier to detect than random data-dependent addresses.

For example:

```text
Sequential: 0, 1, 2, 3, 4, 5, 6, 7 ...
Stride 4:   0, 4, 8, 12, 16, 20 ...
Random:     8, 1, 7, 2, 0, 6, 3, 5 ...
```

Sequential access has both **spatial locality** and a **predictable pattern**. A fixed stride can also be prefetched, even if it uses cache lines less efficiently when the gap is wide.

### 3.4. Latency and Bandwidth Are Not the Same

- **Latency:** the time spent waiting for a dependent memory request to complete.
- **Bandwidth:** the volume of bytes transferred per unit time when the system issues many continuous requests.

Scanning a very large contiguous region tends to be **bandwidth-bound**. Following a chain of pointers where each step's address only becomes known after the previous step risks becoming **latency-bound**.

Real workloads can also be compute-bound, lock-bound, or database/network-bound. Before changing data layout, verify that the CPU/memory path is the actual bottleneck.

## 4. Recognizing Access Patterns in Code

| Pattern | Example | Expected impact | Questions to ask |
|---|---|---|---|
| **Sequential scan** | `for i = 0..N-1: a[i]` | Contiguous addresses, good for spatial locality | Do we really need to traverse everything? |
| **Fixed stride** | `a[i * stride]` | Regular addresses, but may load unused parts of lines | How many bytes is the stride? |
| **Random gather** | `a[indices[i]]` | Unpredictable addresses; cache hits depend on working set | Can accesses be grouped or sorted? |
| **Random scatter** | `output[indices[i]] = value` | Scattered writes, potential cache-line traffic | Are there write conflicts on the same index? |
| **Pointer chasing** | `node = node.next` | Dependent load chain | Can contiguous indices/adjacency be used? |
| **Row-major nested loop** | `a[row * cols + col]` row by row | Favorable for row-major matrices | Are operations order-dependent? |
| **Hash lookup** | `byId.get(id)` | Sparse lookups often win on total cost | How many lookups? How long does the index live? |

Two common pitfalls:

1. **Sequential scan is not the optimal algorithm for every query:** if only one record is needed, scanning \(N\) elements is wasteful even if cache-friendly.
2. **Big-O complexity does not determine constant factors:** two \(O(N)\) traversals can still differ greatly in cache misses, loop count, branches, and allocations.

## 5. "When the Problem Allows" Is a Mandatory Contract

Switching from random access to a sequential scan can change **observable order**. Before optimizing, clarify what may change and what must stay fixed.

### 5.1. Operations That Commonly Allow Reordering

- Reading elements independently to produce results **keyed to their source positions** and writing back to the exact positions.
- Computing statistics with associative/commutative operations valid **for the numeric type and stated precision requirements**.
- Reading multiple records by ID, sorting the **reads**, and restoring the request's response order.
- Processing independent objects without side effects when all read from the same snapshot.

### 5.2. Operations That Must Not Be Arbitrarily Reordered

- Events that must execute in chronological order.
- "First match wins" or selecting the first occurring element.
- `set`, `delete`, and `increment` commands targeting the same object.
- Floating-point summations requiring **bitwise reproducibility**.
- Multi-step transactions with ordering invariants.
- Logging, sending emails, placing orders, DB writes, inventory deductions — side effects whose order matters.
- Processing that depends on state produced by an earlier element.

Example:

```typescript
const commands = [
  { type: "set", value: 2 },
  { type: "multiply", value: 3 }
] as const;

let state = 1;

for (const command of commands) {
  if (command.type === "set") state = command.value;
  else state *= command.value;
}

console.log(state); // 6

// Reordered: multiply first, set second -> 2.
```

You cannot say "scan by SKU to boost locality" and arbitrarily reorder commands acting on the same state. Only reorder when you have **proof of independence or commutativity**.

### 5.3. Mathematically Equivalent Does Not Guarantee Floating-Point Equivalence

Floating-point addition is not strictly associative:

\[
(a+b)+c\ne a+(b+c)
\]

under finite precision.

```typescript
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0 in standard double precision
```

In this example, changing summation order yields different results. If software handles money, use contractual monetary units and exact numeric types (such as safe integers, bigint, or an appropriate decimal type); do not invoke "addition is mathematically commutative" to ignore precision.

## 6. Practice 1: Sequential Scan vs. Traversal via Permutation

We use a `Float64Array` and a `Uint32Array` index list.

### 6.1. Sequential Scan

```typescript
function sumSequential(values: Float64Array): number {
  let sum = 0;

  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }

  return sum;
}
```

### 6.2. Scan by Permutation

```typescript
function sumInIndexOrder(
  values: Float64Array,
  order: Uint32Array
): number {
  let sum = 0;

  for (let k = 0; k < order.length; k++) {
    const index = order[k];

    if (index >= values.length) {
      throw new RangeError("Index out of data bounds");
    }

    sum += values[index];
  }

  return sum;
}
```

**Important:** for both functions to read the **exact same multiset of elements**, `order` must be a **permutation** of indices from 0 to \(N-1\) with length exactly \(N\). If indices are missing or duplicated, the two computations no longer cover the same data. With floating-point values, even a valid permutation can alter rounding error.

### 6.3. Generating a Permutation with Fisher–Yates

```typescript
function makeShuffledIndices(length: number): Uint32Array {
  if (
    !Number.isSafeInteger(length) ||
    length < 0 ||
    length > 0xffffffff
  ) {
    throw new Error("Invalid length for Uint32Array index");
  }

  const indices = new Uint32Array(length);

  for (let i = 0; i < length; i++) {
    indices[i] = i;
  }

  for (let i = length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    const tmp = indices[i];
    indices[i] = indices[j];
    indices[j] = tmp;
  }

  return indices;
}
```

`Math.random()` works for illustrative experiments but must not be used as a cryptographically secure random generator. For reproducible benchmarks, use a seeded PRNG with known properties or pre-generate the permutation once and reuse it across variants.

### 6.4. Verifying Output on Small Data

```typescript
const values = new Float64Array([10, 20, 30, 40]);

const order = new Uint32Array([2, 0, 3, 1]);

console.log(sumSequential(values));           // 100
console.log(sumInIndexOrder(values, order));   // 100
```

On small data with exactly representable integer values, both return 100. On large floating-point datasets, check error tolerances per the contract rather than assuming bitwise equality.

### 6.5. Three Coexisting Costs

`sumSequential` reads a single numeric column sequentially. `sumInIndexOrder`:

1. Reads an extra element from `order`.
2. Determines the next position in `values`.
3. Performs a potentially non-sequential data access.

Hence timing differences do not stem solely from cache: there are also **index reads, bounds checks, and differing execution paths**. To isolate locality specifically, use controlled variants and hardware profilers; in applications, you only need to establish which approach is **better for the real workload**.

## 7. Quantifying Cache Lines and Working Set

Assume:

- 64-byte cache line.
- `Float64Array` with 8 bytes/element.
- Dataset of \(N=1,000,000\) numbers.

Array payload:

\[
M = 1,000,000\times8
  =8,000,000\ \text{bytes}
  =8\ \text{MB (decimal)}.
\]

Theoretically, one 64-byte line holds **8 float64 values** if the read region aligns to the line. A sequential scan uses consecutive bytes within the line, whereas stepping by 8 elements may use only 1/8 of a line's payload per access if the line is not yet cached.

### 7.1. Cache Line Utilization Is Not Cache Miss Rate

These are two distinct concepts:

- **Cache line utilization:** how many bytes in a loaded line the operation actually uses.
- **Cache miss rate:** the fraction of accesses that miss at a specific cache level.

Even if a pass uses only 1/8 of the payload, lines may already sit in a nearby cache from a prior pass, or the prefetcher may bring lines in early. Do not call **12.5% payload utilization** an "87.5% cache miss rate."

### 7.2. The Index Array Also Uses Memory

If a permutation over one million elements uses `Uint32Array`, `order` alone has payload:

\[
M_{\text{indices}} = 1,000,000\times4
=4\ \text{MB}.
\]

Together, both numeric buffers total roughly 12 MB decimal, excluding buffer metadata and runtime overhead. Permutation-based access can consume extra bandwidth for `order`; peak memory calculations for a benchmark must include original data, permutations, and temporary outputs.

### 7.3. Working Set Changes the Outcome

With only 100 numbers, both array and indices may fit inside cache; differences due to cache misses may be tiny or drowned in loop overhead.

When the array exceeds cache size and accesses are nearly random, loaded lines can be evicted before reuse. Sequential access typically achieves steadier throughput. To identify whether the limit is **bandwidth, latency, or TLB**, measure on real hardware.

## 8. Practice 2: Row-Major Matrix Traversal Order

An \(R\times C\) matrix can be stored in a typed array using **row-major layout**:

\[
\operatorname{offset}(r,c)=r\times C+c.
\]

Both operations can compute the exact same value at every cell, yet their read/write address orders differ.

### 8.1. Validating Matrix Dimensions

```typescript
function validateMatrix(
  input: Float64Array,
  rows: number,
  cols: number,
  factor: number
): void {
  if (
    !Number.isSafeInteger(rows) ||
    !Number.isSafeInteger(cols) ||
    rows < 0 ||
    cols < 0 ||
    !Number.isSafeInteger(rows * cols) ||
    rows * cols !== input.length ||
    !Number.isFinite(factor)
  ) {
    throw new Error("Invalid dimensions or factor");
  }
}
```

Here multiplying by `factor` can still overflow to `Infinity` if input elements are very large; the example focuses on **access order**, while real systems must enforce data bounds beforehand.

### 8.2. Row-First Traversal — Contiguous

```typescript
function scaleRowFirst(
  input: Float64Array,
  rows: number,
  cols: number,
  factor: number
): Float64Array {
  validateMatrix(input, rows, cols, factor);

  const output = new Float64Array(input.length);

  for (let row = 0; row < rows; row++) {
    const base = row * cols;

    for (let col = 0; col < cols; col++) {
      const i = base + col;
      output[i] = input[i] * factor;
    }
  }

  return output;
}
```

Accessed addresses follow `0, 1, 2, ..., R*C-1`. Each consecutive read and write touches the adjacent element. This pattern generally works well with cache lines and prefetchers.

### 8.3. Column-First Traversal — Strided

```typescript
function scaleColumnFirst(
  input: Float64Array,
  rows: number,
  cols: number,
  factor: number
): Float64Array {
  validateMatrix(input, rows, cols, factor);

  const output = new Float64Array(input.length);

  for (let col = 0; col < cols; col++) {
    for (let row = 0; row < rows; row++) {
      const i = row * cols + col;
      output[i] = input[i] * factor;
    }
  }

  return output;
}
```

Each cell is **multiplied once** and written back to its exact index in the output array. Because this transformation is **element-independent**, changing traversal order does not change any cell's formula. When `cols` is large, the inner loop steps by `cols * 8` bytes between elements.

```typescript
const matrix = new Float64Array([
  1, 2, 3,
  4, 5, 6
]);

const byRow = scaleRowFirst(matrix, 2, 3, 2);
const byColumn = scaleColumnFirst(matrix, 2, 3, 2);

console.log(Array.from(byRow));    // [2, 4, 6, 8, 10, 12]
console.log(Array.from(byColumn)); // [2, 4, 6, 8, 10, 12]
```

**Why use per-cell multiplication instead of summation?** Floating-point sums are sensitive to addition order; multiplying each cell individually by the same factor avoids altering summation order. If you optimize a summation, you must maintain determinism and error bounds per the contract.

### 8.4. What If the Data Is Stored Column-Major?

Not all matrices are row-major. Under **column-major layout**:

\[
\operatorname{offset}(r,c)=c\times R+r.
\]

In that case, column-wise traversal becomes contiguous. Never apply a rule like "row-first loops are always better" without knowing the **actual memory layout**.

## 9. Practice 3: Grouping Accesses by Position While Restoring Output Order

An API receives a list of positions to read from a table of values, for example:

```text
Request indices: [8, 2, 7, 2, 4]
Expected output: [value[8], value[2], value[7], value[2], value[4]]
```

The output order **must match the request order**, and position `2` appearing twice must be returned twice. However, if this is a **pure read over a stable snapshot**, the system can read in ascending position order to improve locality, then scatter results back to their original positions.

### 9.1. Direct Version: Gather in Input Order

```typescript
function gatherDirect(
  values: Float64Array,
  indices: ReadonlyArray<number>
): Float64Array {
  const output = new Float64Array(indices.length);

  for (let i = 0; i < indices.length; i++) {
    const index = indices[i];

    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      index >= values.length
    ) {
      throw new RangeError("Invalid index");
    }

    output[i] = values[index];
  }

  return output;
}
```

### 9.2. Position-Grouped Version — Sort/Gather/Scatter

```typescript
type ReadRequest = Readonly<{
  outputPosition: number;
  sourceIndex: number;
}>;

function gatherSorted(
  values: Float64Array,
  indices: ReadonlyArray<number>
): Float64Array {
  const requests: ReadRequest[] = [];

  for (let i = 0; i < indices.length; i++) {
    const index = indices[i];

    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      index >= values.length
    ) {
      throw new RangeError("Invalid index");
    }

    requests.push({
      outputPosition: i,
      sourceIndex: index
    });
  }

  requests.sort(
    (a, b) => a.sourceIndex - b.sourceIndex
  );

  const output = new Float64Array(indices.length);

  for (const request of requests) {
    // Source is read in ascending position order; output preserves request order.
    output[request.outputPosition] =
      values[request.sourceIndex];
  }

  return output;
}
```

Example:

```typescript
const source = new Float64Array([
  100, 200, 300, 400, 500,
  600, 700, 800, 900
]);

const query = [8, 2, 7, 2, 4];

console.log(Array.from(gatherDirect(source, query)));
// [900, 300, 800, 300, 500]

console.log(Array.from(gatherSorted(source, query)));
// [900, 300, 800, 300, 500]
```

**Why is `outputPosition` needed?** If you simply sort indices and return the sorted values, you alter the response order — an API contract bug. `outputPosition` remembers the original slot to **scatter results back into their proper places**.

### 9.3. Trade-Offs: This Is Not a Free Optimization

- The direct version takes \(O(Q)\) lookups for \(Q\) positions.
- The sorted version costs **\(O(Q\log Q)\)** expected/typical time for comparison sorting, allocates request entries, and writes `output` in a potentially scattered order.
- Reading `values` becomes more locality-friendly, yet **writing `output` can become scattered**.
- When `Q` is small, all indices sit in cache, or target values are already nearby, sorting can often be **slower**.
- When accessing the source involves much higher I/O cost than RAM, grouping by position can be far more worthwhile.
- With many duplicate indices, you can read each unique position once and fan out the results, weighing grouping overhead.

**Preconditions:** the source is a stable snapshot throughout the read, lookups have no side effects, and writing results back to original positions is allowed. If values change between reads, the two strategies may observe different versions; consistency semantics must be defined.

## 10. Full Scan or Indexed Access?

This is a **different** choice from reordering traversal over the same dataset.

Suppose there are \(N=1,000,000\) products and you only need to look up a single SKU.

- **Scanning the entire array:** linear search cost \(O(N)\).
- **Looking up a `Map` by SKU:** typically expected near \(O(1)\) per lookup once built, trading off build cost and RAM.
- **Querying an indexed database:** can avoid loading the entire table into the process.

**Indexed random access is the right choice** when only a tiny fraction of elements is needed. Scan locality cannot compensate for reading **millions of irrelevant elements**.

### 10.1. Simple Cost Model

Let:

- \(N\): number of records.
- \(Q\): number of lookups.
- \(T_{\text{build}}\): index construction cost.
- \(T_{\text{scan}}\): cost of one full scan.
- \(T_{\text{lookup}}\): cost of looking up one key.

Then:

\[
T_{\text{scan-all}}\approx Q\times T_{\text{scan}},
\]

\[
T_{\text{indexed}}\approx T_{\text{build}}+Q\times T_{\text{lookup}}.
\]

If an index already exists and is reused heavily, keyed lookups can offer clear savings. If data is only used in a single pass to compute a sum, **do not build a map of every element just to traverse them again**.

### 10.2. Match the Shape of the Question

| Question | Data approach to consider |
|---|---|
| "What is the value for this ID?" | Index/Map or keyed query |
| "What is the sum of all values today?" | Scan/projection/aggregation |
| "Top 20 most recent?" | Appropriate ordering/index, limit and pagination |
| "For 100,000 IDs, get attribute A" | Batch lookup, sorted IDs, or database join |
| "All rows matching a condition on one numeric column" | Column scan/columnar layout if cost-effective |
| "Visit nodes reachable from node X" | Adjacency/graph traversal, not a full node scan by default |

Do not mistakenly optimize **reading the right data** into **reading unnecessary data contiguously**.

## 11. AoS and SoA: Which Fields Are Accessed?

**Array of Structures (AoS)** organizes data record by record:

```typescript
type Particle = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  displayName: string;
}>;

const particles: ReadonlyArray<Particle> = [
  { id: 1, x: 1, y: 2, vx: 0.5, vy: 0.1, displayName: "A" },
  { id: 2, x: 3, y: 4, vx: 0.2, vy: 0.3, displayName: "B" }
];
```

In JavaScript, an array of objects **does not guarantee** that fields across objects sit contiguously like a C struct array. Traversing one million objects may dereference many pointers.

**Structure of Arrays (SoA)** splits by column:

```typescript
type ParticleSoA = Readonly<{
  entityIds: Uint32Array;
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

const columns: ParticleSoA = {
  entityIds: new Uint32Array([1, 2]),
  x: new Float64Array([1, 3]),
  y: new Float64Array([2, 4]),
  vx: new Float64Array([0.5, 0.2]),
  vy: new Float64Array([0.1, 0.3])
};
```

If a system only updates `x` from `vx`, it can read two contiguous columns:

```typescript
function advanceXOwned(data: ParticleSoA, dt: number): void {
  const n = data.x.length;

  if (
    data.entityIds.length !== n ||
    data.y.length !== n ||
    data.vx.length !== n ||
    data.vy.length !== n ||
    !Number.isFinite(dt)
  ) {
    throw new Error("Column length mismatch or invalid dt");
  }

  for (let i = 0; i < n; i++) {
    data.x[i] += data.vx[i] * dt;
  }
}
```

**Immutability note:** `Readonly<ParticleSoA>` does not prevent mutating elements inside `Float64Array`. This function is only appropriate when the caller owns the buffers and no reader requires the prior snapshot to remain intact.

### 11.1. Hot/Cold Data Splitting

When only a few fields are used continuously:

```text
Hot:
entityId[] | x[] | vx[]

Cold:
Map<entityId, { displayName, description, auditInfo }>
```

Locality can improve by **excluding rarely used fields from the hot scan path**. However, every split must keep the `entity ID ↔ column index` mapping consistent across insertions, deletions, and reorders. You must never accidentally mix entity A's `x` with entity B's `vx`.

### 11.2. When Does AoS Make More Sense?

If each request processes **a single entity** and needs nearly all its attributes, AoS can be clearer and avoid multi-column lookups. When data is small, setting up SoA may not improve overall latency.

A system can use both: **DTO/AoS at API boundaries**, **SoA inside heavy numeric loops**, separated by a clear conversion boundary. Conversion costs and the memory footprint of holding both representations must be factored in.

### 11.3. Numeric Type Selection Is Also a Contract

`Float32Array` uses 4 bytes/element but has lower precision than 8-byte `Float64Array`. `Int32Array` has a 32-bit signed integer range.

Do not swap typed arrays solely for throughput at the expense of monetary semantics, identifiers, or calculation validity. For money, use exact representations and rounding per contract. "Reading fewer bytes" is not a justification for **losing correctness**.

## 12. Graph Traversal and Pointer Chasing

Graphs typically have data-driven edges: only from the current node do you discover where the next node is.

```typescript
type GraphNode = Readonly<{
  id: string;
  value: number;
  next: ReadonlyArray<GraphNode>;
}>;
```

When traversing `node.next`, the application may read a reference array and then read the target objects' payloads. Objects can be scattered across the heap; this is **pointer chasing**, which does not benefit from prefetching like a sequential loop over a typed array.

### 12.1. Flat Adjacency

For a directed graph with \(V\) nodes and \(E\) edges, **Compressed Sparse Row (CSR)** can use:

- `offsets` of length \(V+1\).
- `neighbors` of length \(E\), storing target indices contiguously per node.
- `values` for node attributes.

```text
A -> B, C
B -> C
C -> A

Index A=0, B=1, C=2
offsets:   [0, 2, 3, 4]
neighbors: [1, 2, 2, 0]

Edges of B:
neighbors[offsets[1] .. offsets[2]) = [2]
```

CSR makes a node's edge list **contiguous**, though following destination nodes may still result in random accesses into `values[neighbor]`. Thus one cannot claim "CSR eliminates all cache misses."

### 12.2. Graphs Can Mandate Non-Sequential Access

If BFS/DFS from a node is required, the algorithm must follow actual edges. You cannot replace it with a sequential scan over all indices and claim equivalence if doing so alters the reachable node set or meaningful traversal order.

Valid optimizations can include:

- Iterating each node's adjacency list contiguously.
- Using a bitset/typed-array visited set with dense indices.
- Numbering nodes per snapshot and considering reordering if IDs have a clear mapping.
- Using a queue with a head index to avoid `Array.shift` overhead.
- Partitioning/chunking the graph if traversal volume is large.

If graph edges change constantly, CSR can be very expensive to update; adjacency lists or small object graphs may still be better.

## 13. Chunking, Blocking, and Batch Processing

**Blocking/tiling** divides a computation into blocks to reuse data within one block multiple times before moving to another. It is especially useful for operations like matrix multiplication, convolution, or multi-step analytics over the same set.

### 13.1. Data Chunks and Working Set

Suppose an analysis needs three float64 columns, one million elements each. Total numeric payload is:

\[
3\times1,000,000\times8=24\ \text{MB}.
\]

If a scan only needs three columns, sharing an index `i` may beat scattering fields across objects. If a chain of transformations only depends on data within a chunk, processing chunk by chunk can increase reuse.

### 13.2. Chunk-by-Chunk Processing Preserving Results

```typescript
function transformByChunks(
  input: Float64Array,
  chunkSize: number,
  factor: number
): Float64Array {
  if (
    !Number.isSafeInteger(chunkSize) ||
    chunkSize <= 0 ||
    !Number.isFinite(factor)
  ) {
    throw new Error("Invalid chunk size or factor");
  }

  const output = new Float64Array(input.length);

  for (let begin = 0; begin < input.length; begin += chunkSize) {
    const end = Math.min(begin + chunkSize, input.length);

    for (let i = begin; i < end; i++) {
      output[i] = input[i] * factor;
    }
  }

  return output;
}
```

This returns the exact same elementwise transformation as a single-level sequential loop. **Chunking alone does not automatically make things faster**: without reuse inside the chunk or overlap with I/O, the outer loop may only add overhead.

### 13.3. Batching with Database Reads

An API needing attributes for 1,000 IDs can:

- Send 1,000 individual queries.
- Use one or a few batch queries `WHERE id IN (...)` with suitable database indices/joins.
- Read a projection of needed fields and materialize an in-RAM snapshot.
- Restore response order to match the request if required by the API.

In this situation, **reducing I/O round-trips** can outweigh CPU cache tuning. Do not confuse "data scattered across the heap" with "data across services": the two cost profiles are vastly different.

### 13.4. Batch Size Trade-Offs

| Batch | Common advantages | Risks |
|---|---|---|
| Small | Early responses, little temporary memory | High per-element overhead |
| Medium | Balances throughput and latency | Needs clear flush thresholds |
| Very large | Can cut overhead/round-trips further | Peak memory, wait time, rollback/retry cost rise |

An interactive system can flush when **hitting a count threshold or a timeout**. Unbounded batching grows backlogs and misses deadlines. In streaming, apply backpressure when downstream falls behind.

## 14. SIMD, ECS, and Independent Element Processing

### 14.1. SIMD and Contiguous Data

**SIMD (Single Instruction, Multiple Data)** performs the same operation across multiple elements in one vector instruction, where supported by CPU/compiler/runtime. Contiguous numeric arrays are generally more amenable to vector loads/stores.

However:

- Contiguous data does not guarantee a loop **gets vectorized**.
- Complex branches or cross-element dependencies can impede vectorization.
- Gather/scatter accesses can still be costly depending on the CPU.
- If the program is DRAM-bandwidth bound, doing more operations per instruction may not raise throughput.
- Floating-point precision and summation order can shift if arithmetic is restructured.

To know whether a code path uses SIMD, inspect machine code, use a profiler, or run runtime-appropriate benchmarks; do not infer it merely from switching to `Float32Array`.

### 14.2. ECS and Component-Scanning Systems

In **Entity–Component–System (ECS)**, an entity is an ID/handle; components hold data like Position and Velocity; systems query and process entities possessing the required components.

A physics system can scan **Position and Velocity** for millions of entities. If component storage is well organized by chunks/archetypes, the system can read many elements contiguously.

Yet ECS is not mandatory for locality. It adds entity/component management, archetype migration, and ID mapping costs. For simple CRUD or a few dozen objects, ECS is usually unnecessary.

### 14.3. Partitioning Across Workers

For parallel execution, each worker can be assigned a **contiguous, non-overlapping index range** to avoid conflicting writes:

```text
Worker 0: [0 ................ 249999]
Worker 1: [250000 .......... 499999]
Worker 2: [500000 .......... 749999]
Worker 3: [750000 .......... 999999]
```

Watch out for:

- **Data races** when two workers mutate the same element or buffer region.
- **False sharing** when two workers write distinct positions on the same cache line.
- **NUMA** on multi-socket/multi-domain CPU/RAM machines, where memory placement near or far from cores affects latency/bandwidth.
- Floating-point reduction results may depend on cross-worker merge order.

Sequential processing can be easier to keep correct; parallelize only when workload size justifies it and ownership/synchronization are clear.

## 15. Sequential Scans in Immutable Systems

In DOP, we often want a transformation that never mutates the original snapshot:

```typescript
function doubleValues(source: Float64Array): Float64Array {
  const result = new Float64Array(source.length);

  for (let i = 0; i < source.length; i++) {
    result[i] = source[i] * 2;
  }

  return result;
}
```

The function allocates a new buffer and does not write to `source`. Both input and output are traversed **sequentially**. Having immutability at boundaries **does not require an object graph**.

### 15.1. Immutability Is a Contract, Not a TypeScript Type

`Readonly<{ values: Float64Array }>` does not stop a caller from mutating `values[0]` through an alias. To preserve prior snapshots:

- Encapsulate buffers inside a module and expose no mutation paths.
- Copy untrusted inputs upon ingestion if needed.
- Allocate new output buffers when readers hold older versions.
- Use double buffering with a clear lifecycle protocol; never overwrite a buffer currently read by an older consumer.

### 15.2. Local Mutation Remains Compatible with Pure Transformations

A builder creating a fresh array and calling `push` inside a function **does not make the overall transformation impure**, provided the array is unshared and external data is untouched.

For instance, `gatherSorted` mutates `requests` and `output` internally, yet leaves the source unmodified and returns the same result for the same snapshot. This balances **clear contracts with reasonable allocation cost**.

### 15.3. Copy-on-Write and Locality

Updating a single element in a huge typed array via `slice()` every time copies a large numeric region. Chunked buffers, persistent structures, or uniquely owned update regions may be needed.

**Structural sharing** shrinks copying at the cost of added indirection, sacrificing some locality. Measure end-to-end when designing immutability over large datasets.

## 16. Conditions to Verify Before Reordering

Use this checklist before reordering access indices:

1. **Element multiset:** is every required element still processed the exact number of times?
2. **Dependencies:** does processing a later element require state from an earlier one?
3. **Output order:** must results match input order, chronological order, ID order, or priority?
4. **Uniqueness:** are duplicate IDs allowed or an error?
5. **Errors:** in what order does fail-fast surface the first error? Does reordering change the user-visible error?
6. **Precision:** are there floating-point additions or non-associative operations?
7. **Side effects:** are there DB writes, API calls, inventory deductions, or notifications?
8. **Consistency:** is the source held as a stable snapshot throughout processing?
9. **Latency:** does sorting/batching make the first request wait too long?
10. **Memory:** how much space do index arrays, permutation tables, output buffers, or copies require?
11. **Reproducibility:** must results stay deterministic across replays and multithreaded runs?
12. **Data policy:** could grouping/sorting leak or mix data across users/tenants?

If you cannot establish these conditions, **do not reorder** merely hoping for better cache hits.

## 17. Testing Correctness When Changing Layout or Access Order

Switching from random access to a sequential scan must never be tested on speed alone. You must verify **result equivalence**.

### 17.1. Test Matrix

| Case | What to verify |
|---|---|
| Empty array | Function returns valid output with no out-of-bounds access |
| Single-element array | Both execution paths produce the same result |
| Complete permutation without duplicates | Every element is read accurately |
| Repeated indices | Duplicates are preserved when the contract requires |
| Out-of-range indices | Deterministic error is thrown |
| Random access on a stable snapshot | Values and positions are accurate |
| Non-square \(R\times C\) matrix | Offset formula does not confuse rows and columns |
| Very large/small floats | Tolerance or bitwise check per contract |
| Two workers splitting ranges | No overlapping writes or severe false sharing |
| Source changes between passes | Snapshot/version guard or explicitly specified behavior |

### 17.2. Checking Both Gather Implementations

```typescript
function sameFloat64Array(
  a: Float64Array,
  b: Float64Array
): boolean {
  if (a.length !== b.length) return false;

  for (let i = 0; i < a.length; i++) {
    if (!Object.is(a[i], b[i])) return false;
  }

  return true;
}

const inputValues = new Float64Array([4, 2, 9, 2, 6]);
const wanted = [4, 0, 2, 0];

const direct = gatherDirect(inputValues, wanted);
const sorted = gatherSorted(inputValues, wanted);

if (!sameFloat64Array(direct, sorted)) {
  throw new Error("Access sorting altered the output");
}
```

For **independent value-copying operations** like gather, both functions must yield elementwise identical results on the same snapshot, including duplicate indices.

For floating-point sums, choose another comparison rule: appropriate absolute/relative tolerance or preserving addition order for bitwise equality.

### 17.3. Property-Based Testing

Invariants you can check against generated inputs:

- `gatherSorted(values, indices)` equals `gatherDirect(values, indices)` for all valid `indices`.
- `scaleRowFirst` equals `scaleColumnFirst` cell by cell for independent operations with matching precision and factor.
- Transformations leave `input` unmodified.
- Each output index corresponds to the right input index.
- Under a permutation, each logical element is read exactly once.
- When arrays exceed limits, code throws or caps memory rather than silently wrapping or truncating indices.

Add integration tests along I/O paths if reordering also touches databases, queues, or events.

## 18. Measuring Performance: A Controlled Experiment

To compare sequential and random traversals, define precisely **what is being measured**.

### 18.1. TypeScript Microbenchmark Harness

```typescript
type TimedValue = Readonly<{
  elapsedMs: number;
  checksum: number;
}>;

function timeOperation(
  repetitions: number,
  operation: () => number
): TimedValue {
  if (
    !Number.isSafeInteger(repetitions) ||
    repetitions <= 0
  ) {
    throw new Error("Invalid repetition count");
  }

  let checksum = 0;
  const start = performance.now();

  for (let i = 0; i < repetitions; i++) {
    checksum += operation();
  }

  return {
    elapsedMs: performance.now() - start,
    checksum
  };
}

// Illustrative data, not published measurements.
const data = Float64Array.from(
  { length: 100_000 },
  (_, i) => i % 97
);

const randomOrder = makeShuffledIndices(data.length);

const linearTime = timeOperation(
  10, () => sumSequential(data)
);

const randomTime = timeOperation(
  10, () => sumInIndexOrder(data, randomOrder)
);

console.log({ linearTime, randomTime });
```

This snippet **does not provide pre-baked benchmark results**. Timers, JIT, GC, CPU frequency, warm cache state, and the execution environment introduce variance.

**Fairness note:** the random variant also reads `randomOrder`. Thus this compares **two implementations achieving the same overall goal**, rather than isolating cache effects alone. To study memory behavior deeply, add controlled variants, hardware counters, and measurements of bandwidth/index overhead.

### 18.2. How to Structure a Better Benchmark

1. Create the exact same dataset and verify result correctness.
2. Run **warm-up** on both paths before recording numbers.
3. Vary sizes to test sets **fitting inside cache** and sets **larger than cache**.
4. Repeat multiple independent runs; report median and dispersion.
5. Alternate execution order so the trailing path does not always enjoy a pre-warmed cache.
6. Track a checksum so dead-code elimination does not strip away work.
7. Measure peak RAM, allocations, and GC when introducing index arrays or sorting.
8. Where available, read cache misses, memory stalls, TLB misses, and memory bandwidth using an appropriate profiler.
9. Compare **preparation time** as well, such as building permutations, sorting, and converting to SoA.
10. Check **end-to-end latency** if the optimization serves a real application.

### 18.3. Metrics to Track

| Metric | What question does it answer? |
|---|---|
| Per-pass execution time | Did actual CPU time decrease? |
| Throughput | How many elements/tasks are processed per second? |
| p50/p95/p99 | Did the optimization worsen tail latency? |
| Cache miss / memory stall | Did the new access pattern reduce waiting for data? |
| Memory bandwidth | Is execution hitting the memory bus ceiling? |
| TLB misses | Are page footprint and access pattern causing translation misses? |
| Allocation/GC | Do sorting/indexing/builders create extra overhead? |
| Peak heap/RSS | Is there enough RAM for source, permutations, and outputs? |
| Build/sort time | Is it amortized by repeated uses? |
| Correctness / reproducibility | Do outputs preserve the contract? |

Not every runtime exposes all hardware counters. If those metrics are unavailable, state the limits of your evidence instead of claiming "cache misses were reduced."

## 19. Case Study: Event Log Processing and Access Indices

Suppose a system needs to analyze 20 million events. Each event has:

- `eventId`, `timestamp`, `userId`.
- `amount`, `currency`.
- Large JSON `payload` only needed for detail inspection.
- Daily aggregation queries and single-event ID lookups.

### 19.1. Initial Design

All events reside in an array of objects. To sum daily `amount`, the code:

1. Traverses the whole array.
2. Reads `timestamp` and `amount` from each object.
3. Uses `filter` to build an intermediate array, `map` to extract amounts, and `reduce`.

Potential costs: multiple scan passes, intermediate arrays, cold payload objects, GC, and cache misses from pointer indirection.

### 19.2. Controlled Improvement Proposal

Do not rewrite the whole system at once. First:

- Use **projection** so queries fetch only the two fields needed for statistics.
- **Filter by time at the database/storage layer** if suitable indices or partitions exist.
- If repeated in-RAM processing is required, consider two columns `timestamps` and `amounts` (using an appropriate numeric type).
- Scan sequentially once or by chunk, avoiding three intermediate arrays when profiling shows they are costly.
- Maintain `eventId → position` for point lookups, since scanning 20 million events to fetch one is unreasonable.

### 19.3. Separating the Two Access Paths

```mermaid
flowchart TD
    S["Event source"] --> Q["Projection/filter per need"]
    Q --> A["Large aggregation path<br/>contiguous column scan / streaming"]
    Q --> B["Single-ID lookup path<br/>direct index / lookup"]
    A --> R1["Aggregated statistics"]
    B --> R2["Single event details"]
```

The two paths serve two distinct access patterns. They do not have to share a single data layout.

### 19.4. Invariants to Preserve

- Accurate currency units and rounding.
- Never mix data across different tenants.
- Timestamps and timezones adhere to the contract.
- Reproducible outputs once a data version is pinned.
- Loops over untrusted input enforce limits and resource controls.
- Indices and projections must never become conflicting sources of truth against the primary data.

### 19.5. Metrics That Guide the Decision

If aggregations wait primarily on SQL or network, tuning CPU caches may yield minimal gains. If jobs read columnar files and spend most of their time in CPU scan loops, projection, chunking, and locality can matter significantly.

**Focus on the measured bottleneck**, not on techniques that merely sound "data-oriented."

## 20. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Sequential scans are always faster than index lookups." | Scanning \(N\) elements is wasteful when only a few keys are needed. |
| "Same Big-O means same speed." | Caching, prefetching, bandwidth, branches, and allocations differ. |
| "Changing access order never alters results." | It can affect side effects, fail-fast errors, output order, and rounding. |
| "Constant stride is always as fast as sequential." | Large strides can waste most bytes of each cache line. |
| "Random access always causes cache misses." | Small datasets fit in cache; behavior depends on the working set. |
| "A cache miss means reading from SSD." | It may be served by another cache level or DRAM; page faults are separate. |
| "Sorting indices for contiguous reads is always profitable." | Sort cost, temporary arrays, and scattered output writes can exceed savings. |
| "SoA is always faster than AoS." | Depends on accessed fields, data types, and conversion cost. |
| "Typed arrays make arithmetic exact." | Precision and overflow remain domain contracts. |
| "SIMD happens automatically with `Float32Array`." | Requires compiler/runtime support, compatible operations, and benchmark verification. |
| "ECS is mandatory for large datasets." | ECS fits specific entity/component patterns, not every API. |
| "`Readonly` protects buffers at runtime." | TypeScript does not prevent mutation through aliases. |
| "An index `Map` guarantees fresh data." | Caches/indices need versioning and invalidation policies. |
| "Improving locality fixes N+1 SQL queries." | N+1 is I/O overhead; use batch fetching/queries/projections. |
| "One benchmark run is enough." | JIT, GC, warm caches, clocks, and background load create variance. |
| "Every addition can be reordered." | Floating-point addition is not strictly associative; money requires exact types. |

## 21. Practice Exercises

### Exercise 1 — Identifying Access Patterns

Consider four snippets:

```typescript
// A
for (let i = 0; i < x.length; i++) consume(x[i]);

// B
for (let i = 0; i < index.length; i++) consume(x[index[i]]);

// C
for (let i = 0; i < x.length; i += 16) consume(x[i]);

// D
while (node !== null) {
  consume(node.value);
  node = node.next;
}
```

**Task:** classify each as sequential scan, gather, stride, or pointer chasing. On very large data, which one typically favors hardware prefetching the most?

**Hint:** A is sequential, B is gather, C is stride 16, D is pointer chasing. A is typically easiest to predict and uses cache lines well; still measure across working sets and cache states.

### Exercise 2 — Computing Cache-Line Utilization

Assume a 64-byte cache line and a `Float64Array` with 8 bytes/element.

**Task:** compute elements per line and the fraction of payload utilized in a model that reads one element and jumps to the next line. Why can this number not be converted directly into a cache miss rate?

**Hint:** 8 elements/line, 1/8 = 12.5% payload/line utilized in the model. Cache miss rate also depends on data already cached, prefetching, and subsequent reuse.

### Exercise 3 — Preserving Response Order

An API receives `indices = [7, 1, 4, 1]` on a snapshot.

**Task:** describe how to sort requests by index for locality-friendly reads while returning outputs in exact input order, including the repeated index 1.

**Hint:** store `{outputPosition, sourceIndex}` pairs, sort by `sourceIndex`, read, and write `output[outputPosition]`.

### Exercise 4 — Finding a Counterexample to Reordering

Three commands act on a numeric variable: `set(5)`, `multiply(2)`, `add(1)`.

**Task:** compute the result in original order and in a reordered sequence. Explain why "reordering for locality" is invalid for dependent commands.

**Hint:** original order gives \(5\times2+1=11\); moving `set(5)` to the end gives 5, not 11.

### Exercise 5 — Row-Major vs. Column-Major

A 10,000 × 1,000 matrix is stored row-major.

**Task:** describe the byte stride between two consecutive accesses when traversing column-first on a `Float64Array`, and state a more spatially local traversal.

**Hint:** column-first stride is \(1,000\times8=8,000\) bytes between rows. Row-first traversal reads nearly contiguously.

### Exercise 6 — Choosing Index vs. Scan

A catalog holds one million products with two workloads:

- Look up 3 specific SKUs.
- Sum current prices of all active products.

**Task:** pick one or two appropriate structures/queries and explain why a single strategy should not be forced onto both.

**Hint:** `Map`/database index lookups for sparse queries; scan/projection/aggregation for full totals. Measure lookup count against index build cost.

### Exercise 7 — Computing Permutation Cost

There are 5 million `Float64Array` elements and a matching `Uint32Array` permutation of the same length.

**Task:** calculate the numeric payload of both buffers in decimal MB. Name three additional costs not yet included.

**Hint:** 40 MB for values, 20 MB for indices = 60 MB. Excludes outputs, object metadata, GC, sort scratch arrays, cache state, and original source data.

### Exercise 8 — Hot and Cold Data

One million entities have `x, vx, y, vy, displayName, notes`, yet a system only updates `x` from `vx`.

**Task:** sketch an SoA/hot-cold split layout, identify ID invariants, and describe when AoS might still fit better.

**Hint:** separate contiguous `x` and `vx` columns and lookup metadata by ID; never break position mapping, especially on entity deletion.

### Exercise 9 — Floating-Point Numbers and Determinism

A team reorders summation of floating-point transactions to scan sequentially, causing totals to differ by a few units in the last digit.

**Task:** when is the difference acceptable? When is it unacceptable? How should money be represented?

**Hint:** scientific computing may accept a defined tolerance; financial data should use integer minor units or appropriate decimals, avoiding arbitrary `float32`/`float64`.

### Exercise 10 — Evaluating Sort-Gather

You have 20 random queries on a 50-element array and 100,000 queries on a 10-million-element array.

**Task:** for each workload, should indices be sorted before reading? What should be measured?

**Hint:** the small case is rarely worth sorting; the large case is worth testing, accounting for sort cost, index memory, output scatter, cache misses, and end-to-end latency.

### Exercise 11 — Distinguishing CPU Cache from Database

An API call takes 120 ms; tracing shows 110 ms in the database and 3 ms in in-RAM array processing.

**Task:** should you prioritize SQL/index/batch-fetch optimization or converting `Array` to SoA? Why?

**Hint:** prioritize the clear I/O boundary since it dominates latency; optimize the 3 ms only if targets and data justify it.

### Exercise 12 — Designing a Benchmark

Design an experiment comparing `sumSequential` and `sumInIndexOrder` on arrays of 10 thousand, 1 million, and 10 million elements.

**Task:** specify permutation generation, warm-up, repeated runs, output verification, timing statistics, memory tracking, and interpretation limits.

**Hint:** use a fixed seed or saved permutation, run multiple trials, compare checksums/tolerances, track allocations/GC, and remember the random path also reads an index array.

## 22. Checklist: Sequential Scan vs. Random Access

Before changing an algorithm or layout, answer:

1. **What is the output?** One record, a subset, or the entire dataset?
2. **How large is the required input?** \(N\), \(Q\), bytes/fields, working set size?
3. **Must order be preserved?** Request, chronological, ID, or command order?
4. **Are there side effects?** DB writes, API calls, state mutations, or fail-fast errors?
5. **Can reads be reordered and outputs restored?** If so, what is the sort/gather/scatter cost?
6. **Where does the data live?** Typed array, object array, graph, database, or external service?
7. **What is the bottleneck?** Compute, bandwidth, dependent latency, TLB/GC, or network/I/O?
8. **Is an index needed?** How many times is the index build cost amortized?
9. **Can fewer fields be read?** Projection, hot/cold split, SoA, or filtering at source.
10. **Do batches/chunks improve reuse?** Peak RAM, wait time, deadlines, and backpressure?
11. **Which numeric type is used?** Precision, overflow, and rounding must fit the contract.
12. **Who owns the buffers?** Immutability/snapshots, aliasing, concurrency, and versioning?
13. **Can it be measured fairly?** Build/sort/conversion, runtime, cache, GC, and correctness.
14. **Is the added complexity worthwhile?** Does a small microbenchmark gain translate into application benefit?

## 23. Takeaways

- **Sequential scans** often utilize cache lines, spatial locality, and prefetching well when processing genuinely needs many contiguous values.
- **Random access** is not wrong: for sparse queries, graphs, or indexed lookups, it can read the least data overall.
- **Locality is a property of both layout and access pattern.** A flat array can still be accessed scatteringly; a small object graph can still run very fast.
- **Reordering is only valid when preserving contracts** for element multisets, errors, outputs, side effects, and precision.
- **Row-major/column-major** traversal shows why two \(O(N)\) loops can exhibit very different cache behavior.
- **SoA/typed arrays, chunking, ECS, and SIMD** help process large datasets under the right conditions; they do not guarantee speedups by themselves.
- **Indices/`Map` and sequential scans serve different roles**: choose according to query count and required data volume.
- **Immutability, ownership, and snapshots** must still be protected when reordering reads or reusing buffers.
- **Measure before and after:** include index build, sorting, conversion, output allocation, RAM, GC, and end-to-end latency.

In Data-Oriented Programming, performance improvements do not start by adding complex data structures. They start with **clear data contracts, an observable processing path, and a measurable hypothesis**. When the problem allows processing many independent values contiguously, exploit locality; when it requires accessing a few keys or following edges, prioritize reading **only the necessary data**. That is how to balance clarity, correctness, and performance on real memory.
