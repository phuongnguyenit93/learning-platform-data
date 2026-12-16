# Spatial and Temporal Locality

In the **Data Locality** chapter of **Data-Oriented Programming (DOP)**, the question is not only which types represent the data, but also **which data locations a program touches, in what order, and how soon it accesses them again**. Two loops performing the same computation can have vastly different memory access characteristics. One loop scans contiguous elements; the other jumps across distant regions. One processing step reads the same data repeatedly in quick succession; another lets that data be evicted from cache before reading it again.

Two foundational concepts help analyze this behavior:

- **Spatial locality:** accessing an address tends to be followed by accessing **nearby addresses**.
- **Temporal locality:** recently accessed data or instructions are likely to be **reused in the near future**.

These are **properties of access patterns**, not fixed labels attached to a data structure. A contiguous array enables spatial locality if it is actually scanned sequentially. A `Map` can still exhibit temporal locality when repeatedly accessing a few hot keys. Well-laid-out data accessed by the wrong algorithm can still waste the cache.

DOP thinking places data and processing operations behind explicit contracts, reducing hidden mutable state. Data-Oriented Design (DOD) leverages information about **read/write patterns** to choose memory layouts, organize batches, design ECS architectures, or write vectorizable loops. **The goal of this lesson** is to recognize spatial and temporal locality, know how to improve them while preserving correctness, and understand the limits of performance predictions prior to actual measurement.

## 1. Understanding Locality Through an Access Sequence

Suppose we have a numeric sequence `A` with elements at indices 0 through 999. Consider three read sequences:

```text
Pattern A: A[0] → A[1] → A[2] → A[3] → A[4]
Pattern B: A[0] → A[256] → A[512] → A[768]
Pattern C: A[17] → A[17] → A[17] → A[17]
```

- **Pattern A** exhibits clear spatial locality: adjacent elements are used consecutively.
- **Pattern B** has a large access stride: reads may touch different cache lines depending on layout and element size.
- **Pattern C** demonstrates temporal locality: the same address is reused repeatedly.

However, not every program exhibits only one kind. For example:

```text
Read A[0..31] → reuse A[0..31] → move to A[32..63]
```

This pattern can leverage **both kinds**: reading sequentially within each block (*spatial*), then reusing that block while it remains hot in cache (*temporal*).

| Property | Spatial locality | Temporal locality |
|---|---|---|
| Core question | Is the next data used close to the address just accessed? | Will recently used data be reused soon? |
| Common patterns | Array scans, contiguous column traversal, reading adjacent records | Reading hot keys, repeatedly consulting a lookup table, repeating operations on the same block |
| Ways to improve | Contiguous layout, changing traversal order, grouping frequently used fields | Reusing while hot, blocking/tiling, avoiding premature eviction of the working set |
| Factors that degrade locality | Pointer chasing, large stride, scattered layout | Oversized working set, interleaving unrelated data, cache eviction |
| Common misconceptions | "Using an array guarantees good locality" | "Application-level caching means data stays in the CPU cache" |

**Important:** locality does not mean an operation is always fast. Conditional branches, allocation overhead, bounds checks, algorithmic complexity, GC, JIT, and I/O can dominate execution time.

## 2. Why Does the CPU Cache Relate to Locality?

A CPU is typically much faster than waiting for data from farther memory tiers. Cache levels hold a subset of recently accessed data to reduce average latency. When a program reads an address, the hardware can bring into cache **a unit containing neighboring bytes**, commonly called a **cache line**.

```mermaid
flowchart TD
    P["CPU instruction requests an address"] --> L1{"Is data in a nearby cache?"}
    L1 -->|"Yes"| H["Cache hit: use the data"]
    L1 -->|"No"| L2["Look up in farther cache / RAM"]
    L2 --> F["Load appropriate data block"]
    F --> H
    H --> N["Access next address"]
    N --> S{"Near the just-loaded block<br/>or reused?"}
    S -->|"Yes"| B["Opportunity to utilize cache"]
    S -->|"No"| O["May need to load another block"]
```

To illustrate, suppose a machine has a **64-byte cache line** and a favorably aligned `Float64Array` (8 bytes per element). One cache line can hold roughly **8 consecutive numeric values**. If you read only one value and skip seven nearby values, you may not fully utilize the loaded block. If you traverse all eight consecutive values, multiple accesses are likely to share the same cache line.

This is only an **illustrative model**:

- Not every architecture and cache level has the same configuration.
- The start of a typed array or data region may not align to a cache line boundary.
- The CPU may *prefetch* subsequent data when it detects an access pattern; some cache misses are hidden by out-of-order parallel execution.
- A recently loaded cache line can be evicted due to capacity, mapping conflicts, or activity from another thread.
- A program may be bound by memory bandwidth, arithmetic operations, or data dependencies rather than the latency of individual misses.

Thus **spatial locality increases the chance of using nearby bytes that were already loaded**, while **temporal locality increases the chance of reusing data still resident in cache**. The two mechanisms are related but distinct.

## 3. Working Set: Data Actually Used Within an Interval

The **working set** is the set of data a program needs to access during a given phase. When the working set is small, reused data has a higher chance of staying in closer cache levels. When the working set exceeds effective storage capacity, or accesses compete with one another, data can be evicted before its next use.

Example raw numeric payload size calculations:

| Layout | Element count | Theoretical size |
|---|---:|---:|
| One `Float64Array` column | 1,000,000 | 8,000,000 bytes (~7.63 MiB) |
| Four `Float64Array` columns | 1,000,000 rows | 32,000,000 bytes (~30.52 MiB) |
| One `Float32Array` column | 1,000,000 | 4,000,000 bytes (~3.81 MiB) |
| One `Int32Array` column | 1,000,000 | 4,000,000 bytes (~3.81 MiB) |

These numbers cover only the **element buffer**, excluding `ArrayBuffer` metadata, IDs, indices, runtime overhead, copies, or container objects.

If a computation only needs column `x`, its useful working set may be close to one column instead of all four. However, if each step uses `x`, `y`, `vx`, and `vy` simultaneously, the benefit of splitting columns must be evaluated differently.

You cannot simply take the working set size, compare it against an advertised cache figure, and deduce speed. **Access pattern, reuse interval, associativity, TLB, prefetching, and other workloads** also affect data retention. The working set is a tool for **analysis and experiment design**, not an absolute latency prediction formula.

## 4. Spatial Locality in Sequential Loops vs. Scattered Access

### 4.1. Sequential Scan

```ts
function sumSequential(values: Int32Array): number {
  let total = 0;
  for (let i = 0; i < values.length; i++) {
    total += values[i];
  }
  return total;
}
```

The loop accesses positions `0, 1, 2, ...`. With a typed array, elements have fixed width and contiguous layout, so reads often have good opportunities to leverage cache lines and prefetching. This is a direct example of spatial locality.

### 4.2. Scanning All Elements in a Jumping Order

To illustrate **the same data and the same number of reads**, use two index arrays: one in sequential order and one visiting all positions by jumps.

```ts
function sumInOrder(
  values: Int32Array,
  order: Uint32Array
): number {
  let total = 0;
  for (let i = 0; i < order.length; i++) {
    total += values[order[i]];
  }
  return total;
}

const n = 1 << 18; // 262,144 elements
const values = new Int32Array(n);
const linearOrder = new Uint32Array(n);
const jumpingOrder = new Uint32Array(n);

for (let i = 0; i < n; i++) {
  values[i] = i % 97;
  linearOrder[i] = i;
  // n is a power of 2; 4095 is odd, so multiplication
  // modulo n produces a permutation of the indices.
  jumpingOrder[i] = (i * 4095) % n;
}

const expected = sumInOrder(values, linearOrder);
const actual = sumInOrder(values, jumpingOrder);
if (expected !== actual) {
  throw new Error("Both orders must process the same multiset of elements");
}
```

In both variants, `sumInOrder` and the number of traversed indices are identical; only the **sequence of data addresses** changes. The sums are integers within the exact representation range of `number`, so comparing them is valid for this illustrative data. Even so, the jumping order and prefetch/cache costs depend on the machine; **no fast/slow outcome should be asserted** without benchmarking.

The two index arrays also consume memory and read bandwidth. If an application naturally has an index list produced by a query, this reflects a realistic scenario. If you want to compare a direct sequential loop against an indirect loop, you must acknowledge that the comparison also includes **index lookup overhead**, not just locality.

### 4.3. Strided Access

**Stride** is the distance between consecutive addresses or indices. For example, `values[i * 16]` has a stride of 16 elements, equivalent to a 128-byte step on `Float64Array`. Such a loop may use only a few elements per cache line. However, you cannot conclude that a large-stride loop always takes more time if it **reads fewer elements**. Benchmarks must be normalized per unit of work and output data.

## 5. Row-Major vs. Column-Major: Same Matrix, Different Access Order

Many languages and libraries store 2D matrices in a linear buffer. Under **row-major** layout, the element at row `r`, column `c` is accessed using:

\[
\mathrm{offset}(r,c)=r\times\mathrm{columns}+c
\]

For a square matrix of size `n`, the following two loops both sum every element **once**, but with different memory access orders:

```ts
function sumByRows(matrix: Float64Array, n: number): number {
  if (matrix.length !== n * n) {
    throw new Error("Invalid matrix dimensions");
  }
  let sum = 0;
  for (let row = 0; row < n; row++) {
    for (let col = 0; col < n; col++) {
      sum += matrix[row * n + col];
    }
  }
  return sum;
}

function sumByColumns(matrix: Float64Array, n: number): number {
  if (matrix.length !== n * n) {
    throw new Error("Invalid matrix dimensions");
  }
  let sum = 0;
  for (let col = 0; col < n; col++) {
    for (let row = 0; row < n; row++) {
      sum += matrix[row * n + col];
    }
  }
  return sum;
}

const n = 512;
const matrix = new Float64Array(n * n);
for (let i = 0; i < matrix.length; i++) {
  matrix[i] = i % 101;
}
console.log(sumByRows(matrix, n) === sumByColumns(matrix, n));
// true with small integers and exact sums in this example.
```

In `sumByRows`, columns of the same row sit next to each other in the buffer; contiguous reads generally favor spatial locality. In `sumByColumns`, the step between rows is `n` elements, or **4096 bytes** when `n = 512` and each element is 8 bytes. This pattern may touch more cache lines and memory pages.

**Correctness note:** floating-point addition can yield different results when evaluation order changes due to floating-point rounding error. The example data uses small integers whose sum is small enough to be exact, so `===` testing is appropriate here. For general floating-point numbers, a tolerance criterion or different arithmetic contract is required.

**Performance note:** even when row order is expected to be faster, you must measure. JIT compilation, available cache, hardware prefetchers, matrix size, and address-calculation overhead can all change the magnitude of the benefit.

## 6. Temporal Locality: Reusing Before Eviction

Suppose a task needs to apply three transformations to the same dataset. There are two organizational styles:

```text
Approach A — pass over the entire dataset multiple times
Pass 1: all elements → compute statistics
Pass 2: all elements → detect alerts
Pass 3: all elements → prepare chart data

Approach B — do multiple operations per block
Block 1 → statistics, alerts, chart data
Block 2 → statistics, alerts, chart data
...
```

Approach B can exploit **temporal locality** because the elements or block just read are reused for the other computations before moving on to a new block. It also achieves spatial locality when elements within the block are traversed contiguously.

However, **merging all processing into a single loop is not always better**:

- Consumers may require **different processing orders** or results from an earlier pass.
- Adding conditional branches or complex logic can make the loop harder to optimize/vectorize.
- Not every aggregation can be split into parts and combined.
- A separate pass is sometimes better optimized by the runtime or a library.
- Fusing too many tasks can enlarge the **working set** of instructions and temporary data.

The right recommendation is to **identify reuse opportunities and measure the benefit**, rather than fusing loops merely on the assumption that "one pass is faster."

## 7. Temporal Locality Example in Batch Sensor Processing

A batch consists of samples containing `sensorId`, timestamp, and value. The system needs to compute the sum, sample count, and maximum value for each sensor. Separated from I/O, we can maintain accumulators keyed by ID and update them in a single scan.

```ts
type SensorSample = Readonly<{
  sensorId: string;
  timestampMs: number;
  value: number;
}>;

type SensorSummary = Readonly<{
  sensorId: string;
  count: number;
  sum: number;
  max: number;
}>;

type MutableAccumulator = {
  count: number;
  sum: number;
  max: number;
};

function summarizeSensors(
  samples: ReadonlyArray<SensorSample>
): SensorSummary[] {
  const bySensor = new Map<string, MutableAccumulator>();
  for (const sample of samples) {
    if (!Number.isFinite(sample.value)) {
      throw new Error("Sensor value must be finite");
    }

    const state = bySensor.get(sample.sensorId);
    if (state === undefined) {
      bySensor.set(sample.sensorId, {
        count: 1,
        sum: sample.value,
        max: sample.value,
      });
    } else {
      state.count += 1;
      state.sum += sample.value;
      state.max = Math.max(state.max, sample.value);
    }
  }

  return [...bySensor.entries()].map(([sensorId, state]) => ({
    sensorId,
    count: state.count,
    sum: state.sum,
    max: state.max,
  }));
}

const batch: SensorSample[] = [
  { sensorId: "s1", timestampMs: 1000, value: 10 },
  { sensorId: "s1", timestampMs: 1100, value: 14 },
  { sensorId: "s2", timestampMs: 1200, value: 5 },
  { sensorId: "s1", timestampMs: 1300, value: 12 },
];

const result = summarizeSensors(batch);
console.log(result.find((x) => x.sensorId === "s1"));
// { sensorId: "s1", count: 3, sum: 36, max: 14 }
```

Here, **samples with the same ID reuse the same accumulator**. If `s1` samples appear close together, `s1`'s state may remain hot in cache across updates; that is a temporal locality opportunity. If millions of sensors are accessed randomly and the state table is large, that opportunity diminishes. `Map` itself does not guarantee that accumulators sit near each other in RAM.

Notable DOP aspect: **mutation is confined within the function's execution scope**, never leaking accumulator objects outside. The return value consists of fresh records with a simple contract. To guarantee consistent output ordering across runs or ease comparison, `result` can be sorted by ID, though sorting cost must be accounted for.

**Example limitations:** timestamps are not used in the aggregation; when windowed results are needed, window rules, event time, ordering, and late data handling must be defined. With very large floats or very many samples, `sum` can lose precision or overflow; choose representations and summation algorithms appropriate to the data domain.

## 8. Blocking and Tiling: Combining Both Kinds of Locality

In matrix operations, processing entire long rows/columns can sometimes cause data to be reloaded repeatedly. **Blocking/tiling** divides data into blocks hypothesized to be small enough for effective reuse.

Consider **matrix transposition**: `out[c, r] = input[r, c]`. If source and destination both use row-major layout, while reading sequentially along source rows, writes to the destination can have a large stride. Dividing into tiles bounds the active data range, which can aid locality when the same blocks are touched repeatedly.

### 8.1. Naive Transposition

```ts
function transposeNaive(
  input: Float64Array,
  n: number
): Float64Array {
  if (!Number.isSafeInteger(n) || n < 0 ||
      input.length !== n * n) {
    throw new Error("Invalid dimensions");
  }
  const output = new Float64Array(input.length);
  for (let row = 0; row < n; row++) {
    for (let col = 0; col < n; col++) {
      output[col * n + row] = input[row * n + col];
    }
  }
  return output;
}
```

### 8.2. Tiled Transposition

```ts
function transposeTiled(
  input: Float64Array,
  n: number,
  tileSize: number
): Float64Array {
  if (!Number.isSafeInteger(n) || n < 0 ||
      input.length !== n * n) {
    throw new Error("Invalid dimensions");
  }
  if (!Number.isSafeInteger(tileSize) || tileSize <= 0) {
    throw new Error("tileSize must be a positive integer");
  }

  const output = new Float64Array(input.length);
  for (let rowBase = 0; rowBase < n; rowBase += tileSize) {
    const rowEnd = Math.min(rowBase + tileSize, n);
    for (let colBase = 0; colBase < n; colBase += tileSize) {
      const colEnd = Math.min(colBase + tileSize, n);
      for (let row = rowBase; row < rowEnd; row++) {
        for (let col = colBase; col < colEnd; col++) {
          output[col * n + row] = input[row * n + col];
        }
      }
    }
  }
  return output;
}

const n = 137; // Intentionally not divisible by the tile size.
const input = new Float64Array(n * n);
for (let i = 0; i < input.length; i++) input[i] = i;

const expected = transposeNaive(input, n);
const tiled = transposeTiled(input, n, 32);
for (let i = 0; i < expected.length; i++) {
  if (expected[i] !== tiled[i]) {
    throw new Error("Tiling changed the result");
  }
}
```

Using `Math.min` ensures edge tiles work properly when dimensions are not evenly divisible. Both algorithms perform the same transposition and allocate a new output buffer without mutating the input.

**Why might this help?** Within a small tile, source and destination slices span a relatively limited range. Cache line reuse across nearby passes can outperform sweeping across very long columns. **However**, tiling does not guarantee faster execution: picking a tile too small adds loop overhead; too large fails to keep the working set resident; cache associativity and loop order determine cost. Multiple `tileSize` values and matrix dimensions should be measured.

In more complex algorithms such as matrix multiplication, reusing A/B blocks repeatedly can yield substantial temporal locality benefits. Nevertheless, operation order must not be arbitrarily altered if program correctness requires a specific order, especially with floating-point numbers.

## 9. Data Layout: AoS, SoA, and "Hot/Cold" Fields

**AoS (Array of Structures)** groups all fields of a single entity together; **SoA (Structure of Arrays)** groups values of the same field into a single sequence. The difference affects spatial locality depending on the operation:

| Access pattern | Where AoS may fit | Where SoA may fit |
|---|---|---|
| Reading complete information for one entity by ID | Related fields are logically grouped together | Must fetch multiple columns and map the same position |
| Scanning one numeric field across millions of entities | May have to step past unrelated data | Contiguous single-field array, fewer extra bytes |
| Updating multiple fields of the same entity | Convenient to manipulate a single record | Must keep multiple columns aligned and consistent |
| Scanning Position and Velocity together | May be sensible if a record holds only needed fields | Can be advantageous when related columns/chunks are placed appropriately |
| Only reading rarely used metadata | Cold fields inside the same record can bloat footprint | Can separate metadata from hot columns |

### TypeScript Example

```ts
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
  label: string;
}>;

type ParticleColumns = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
  labels: ReadonlyArray<string>;
}>;

function sumXFromAoS(particles: ReadonlyArray<Particle>): number {
  let result = 0;
  for (const particle of particles) result += particle.x;
  return result;
}

function sumXFromSoA(columns: ParticleColumns): number {
  let result = 0;
  for (let i = 0; i < columns.x.length; i++) {
    result += columns.x[i];
  }
  return result;
}
```

If a loop only reads `x`, a `Float64Array` column is a strong candidate for spatial locality. If the loop needs every field, especially `label`, the benefit may shrink or vanish. JavaScript objects have their physical layout decided by the runtime; **you cannot assert that every property of an object always lies contiguously in one cache line**.

### Grouping "Hot" and "Cold" Fields

**Hot** fields are used frequently on the main processing path; **cold** fields are accessed rarely. In a game engine, position, velocity, and status flags may be hot; text descriptions and UI data may be cold. Partitioning data by **co-access patterns** can shrink the working set of hot loops.

Do not assume that "hot data must always be placed in a single struct." If two systems read two disjoint sets of fields, keeping them separate can avoid loading unused fields. Conversely, if one system always uses `x` and `vx` together, a chunk/AoSoA layout may be worth testing. Decisions should be based on concrete consumers and operations.

## 10. Temporal Locality Does Not Mean Caching Everything

Three forms of reuse are easily confused:

1. **CPU cache:** hardware automatically retains accessed cache lines. Programs typically do not directly control exactly which lines remain in cache.
2. **Algorithmic value reuse:** keeping intermediate results, accumulators, or blocks and reusing them immediately instead of recomputing or rereading.
3. **Application cache:** using a `Map`, distributed cache, or derived data to avoid future computation or I/O. Application caches carry rules for versioning, TTL, capacity limits, and invalidation.

All three relate to the principle of **reuse**, but operate at different layers. A large `Map` might save database calls while expanding the CPU working set; you cannot equate an "application cache hit" with a "CPU cache hit."

### Versioned Derived Data Example

```ts
type CatalogSnapshot = Readonly<{
  version: number;
  pricesBySku: ReadonlyMap<string, number>;
}>;

type QuoteCacheEntry = Readonly<{
  version: number;
  valueMinor: number;
}>;

class QuoteLookup {
  private readonly cache = new Map<string, QuoteCacheEntry>();

  getPrice(snapshot: CatalogSnapshot, sku: string): number | null {
    const previous = this.cache.get(sku);
    if (previous !== undefined &&
        previous.version === snapshot.version) {
      return previous.valueMinor;
    }

    const price = snapshot.pricesBySku.get(sku);
    if (price === undefined) {
      this.cache.delete(sku);
      return null;
    }
    this.cache.set(sku, {
      version: snapshot.version,
      valueMinor: price,
    });
    return price;
  }
}
```

This example explicitly tracks the snapshot version to avoid serving prices from an old version, yet it is **not a production-ready cache**: there is no SKU bound, no eviction policy, no guarantee the snapshot is not mutated, and versioning must follow the source of truth. Furthermore, if `pricesBySku.get` is already a very cheap in-RAM lookup, adding a second `Map` cache may be **slower and use more memory**; there is no reason to add it without identifying an expensive operation to avoid.

In production, caching makes sense when reuse **outweighs** storage overhead, version checks, invalidation complexity, and stale data risk. For some workloads, the best solution is **no application cache at all**.

## 11. ECS and Batch Processing: System-Level Locality

In an **Entity Component System (ECS)**, entities are identified by ID; behavioral data resides in components such as `Position`, `Velocity`, `Health`, and `Sprite`. Systems typically require different sets of components.

```text
Movement system:
  reads Position, Velocity
  writes Position

Damage system:
  reads Health, IncomingDamage
  writes Health

Render system:
  reads Position, Sprite
  emits draw commands
```

To improve locality, data can be organized by **groups of components frequently accessed together**, and matching entities iterated chunk by chunk. The movement system can scan Position/Velocity contiguously instead of following pointers to a monolithic object containing logic, UI, audio, and unrelated fields.

**Spatial locality:** data for entities processed consecutively can reside in nearby memory regions.

**Temporal locality:** if two systems both need Position and run back-to-back on the same chunk, Position cache lines **may** still be available for reuse. However, this is not guaranteed: intervening systems, working set size, schedulers, and multithreading can evict the data. Reordering systems must also respect read/write dependencies and frame correctness.

### Trade-Offs with ID Lookup Tables and Archetype Changes

A dense ECS layout may require an `entityId → offset` mapping. When components are added/removed or entities migrate between archetypes, the mapping must be maintained. With **swap-and-remove**, moving an entity into a vacated slot changes its index; failing to update the mapping causes wrong reads. Locality optimizations cannot compromise data invariants.

In batch processing, batch size must match the workload: batches that are too small incur high coordination overhead; batches that are too large may exceed the target working set or increase latency between tasks. Batching helps **structure access patterns**, but performance metrics must be measured on real data sizes and hardware.

## 12. When Locality Conflicts with Algorithmic Complexity

A problem may be solved in two ways:

- **Contiguous array scan** to find an element by ID: good spatial locality, but search cost can be near `O(n)`.
- **Hash map by ID:** expected lookup near `O(1)`, but hash table and object accesses may be more scattered in memory.

If a system must look up an ID among one million records thousands of times per second, using an index can yield far greater gains than merely improving the locality of a linear scan.

Conversely, if every task needs to **aggregate all** one million elements, an ID index costs memory and write overhead without helping the scan.

| Workload | Primary consideration | Role of locality |
|---|---|---|
| Per-ID lookup | Keyed algorithm/index | Reduce lookup-path cache misses if it remains a hotspot |
| Full scan of one numeric field | Columnar layout, contiguous loops | Spatial locality and bandwidth |
| Multiple operations on the same block | Blocking, batching, intermediate reuse | Temporal + spatial locality |
| Ordered range queries | Suitable ordered structure/index | Contiguous leaf/page traversal |
| Frequent updates | Write cost, synchronization, index maintenance | Reduce write amplification and false sharing where relevant |
| Reading from database/network | Request count, query plan, bytes transferred | CPU locality in application code may not be the main bottleneck |

The principle is to **choose the right algorithm and data contract first**, then optimize the layout and access order of the parts that remain costly.

## 13. Concurrency, Memory Writes, and False Sharing

Read locality alone does not describe performance when multiple cores are **writing**. Core caches must obey memory coherence protocols. Two workers might modify two logically distinct variables whose data resides on the same cache line: this is **false sharing**.

```text
Hypothetical cache line:
+----------------+----------------+
| A's counter    | B's counter    |
+----------------+----------------+

Worker A: repeatedly writes counter A
Worker B: repeatedly writes counter B
```

Even though the two workers do not write the same variable, the cache line may have to transfer ownership between cores, increasing synchronization overhead. A tightly packed layout can be **good for single-core scans yet poor for parallel updates**.

Options worth testing typically include:

- Have each worker accumulate results **locally**, then reduce/combine at the end.
- Partition data by write ownership, avoiding multiple workers modifying the same region.
- Where false sharing is evidenced, consider padding/alignment or relocating counters.
- Use atomics/locks when data safety requires them, while measuring their contention.
- Clearly define snapshots, operation ordering, and invariants when ECS systems run concurrently.

Do not conclude that "two nearby variables guarantee false sharing." You need to know **physical placement, write patterns, cache line size, thread count, and the actual machine**. Conversely, adding padding everywhere can bloat memory footprint and hurt spatial locality for reads.

## 14. Benchmarking Locality: Testing Hypotheses Instead of Guessing

From the model above, we can form a concrete hypothesis:

> Given the same numeric array and the same number of additions, sequential index access order can be faster than jumping order when the working set is large enough, because it has better opportunities to utilize cache lines and prefetching.

We can measure `sumInOrder` from Section 4 with the two index arrays. The following example uses Node.js and TypeScript assuming `values`, `linearOrder`, and `jumpingOrder` are already declared. The code illustrates methodology only and **produces no measurements in this lesson**.

```ts
import { performance } from "node:perf_hooks";

const STEPS_PER_SAMPLE = 10;
const PAIRS = 24;
const linear = () => sumInOrder(values, linearOrder);
const scattered = () => sumInOrder(values, jumpingOrder);

const expected = linear();
if (scattered() !== expected) {
  throw new Error("Outputs differ; speed comparison is invalid");
}

let checksum = 0;
for (let i = 0; i < 10; i++) {
  checksum += linear();
  checksum += scattered();
}

function measureMs(run: () => number): number {
  const begin = performance.now();
  for (let i = 0; i < STEPS_PER_SAMPLE; i++) {
    checksum += run();
  }
  return (performance.now() - begin) / STEPS_PER_SAMPLE;
}

const linearTimes: number[] = [];
const scatteredTimes: number[] = [];
for (let pair = 0; pair < PAIRS; pair++) {
  if (pair % 2 === 0) {
    linearTimes.push(measureMs(linear));
    scatteredTimes.push(measureMs(scattered));
  } else {
    scatteredTimes.push(measureMs(scattered));
    linearTimes.push(measureMs(linear));
  }
}

function median(samples: ReadonlyArray<number>): number {
  if (samples.length === 0) throw new Error("Missing measurements");
  const xs = [...samples].sort((a, b) => a - b);
  const middle = Math.floor(xs.length / 2);
  return xs.length % 2 === 1
    ? xs[middle]
    : (xs[middle - 1] + xs[middle]) / 2;
}

console.log({
  linearMedianMs: median(linearTimes),
  scatteredMedianMs: median(scatteredTimes),
  checksum,
});
```

### What This Benchmark Does Not Guarantee

1. **A fixed test size** may fit inside cache on one machine yet exceed cache on another. Test multiple `n` values within available memory.
2. **The index array is shared overhead** for both approaches, unlike direct loop-index access. The goal here is to isolate the relative impact of *index order*, not replace end-to-end benchmarks.
3. **JIT warm-up** does not guarantee the engine has reached steady optimal state; deoptimization, GC, or clock throttling can still occur.
4. **Repeated measurements in the same process** are not completely independent; add separate process runs across different times while controlling background tasks.
5. **Small differences may be noise.** Do not conclude from a single median; examine distributions, p95/p99 when meaningful, and run-to-run variance.
6. **Measure the actual product target.** If the product mostly waits on database or network, speeding up a scan loop may not noticeably change total latency.
7. **Hardware counters/profilers can be used** if supported by the environment, but counters and measurement conditions must be interpreted carefully rather than treating cache miss counts as the sole conclusion.

Benchmarking must never sacrifice correctness: if a variant processes fewer elements, changes precision, or skips business conditions, a faster number is not an equivalent optimization.

## 15. Workflow for Improving Locality in Real Projects

1. **Identify SLOs and hotspots.** Measure overall latency/throughput and profile CPU/memory-intensive paths. Do not optimize parts that are not causing problems.
2. **Record access patterns.** Which fields does the function read, by ID or sequentially, how many passes, and how soon is each piece reused?
3. **Estimate the working set.** Calculate bytes of actually used columns/buffers, intermediate data, indices, and outputs.
4. **Formulate a specific hypothesis.** For example, "filtering a single field across one million records may benefit from SoA" or "tiled transposition may reduce unfavorable memory accesses."
5. **Preserve contracts.** Ensure results, ordering, precision, ownership, ID/offset relationships, and concurrency remain correct.
6. **Build a representative baseline.** Dataset size, distribution, read/write ratio, and worker count should mirror the real application.
7. **Change exactly one primary mechanism.** Loop order, layout, tiling, or batching; avoid changing everything at once so cause and effect stay clear.
8. **Measure and verify.** Run multiple trials, comparing data creation/conversion cost, GC, memory footprint, p95/p99, and end-to-end latency.
9. **Document trade-offs.** Does faster scanning raise write and index maintenance costs? Does lower CPU increase latency due to batching? Make it explicit.
10. **Ship only when benefits are sufficient.** Monitor real-workload metrics; be ready to roll back if data characteristics shift.

### Choosing a Technique by Measured Symptom

| Measured symptom | Technique worth testing | Risks to consider |
|---|---|---|
| Scanning many unused fields inside records | SoA, hot/cold splitting | Conversion cost and retrieving full records |
| Matrix access with large stride | Loop interchange, tiling | Data dependencies, floating-point effects, tile overhead |
| Rereading the same block after much unrelated work | Block-based work, rescheduling | Business order invariants and task dependencies |
| Looking up one ID via linear scan | Keyed hash/index | Index memory and write-maintenance cost |
| Same scan running independently multiple times | Batch/fuse where semantics allow | Complex branching, loss of vectorization |
| Multiple cores updating adjacent addresses | Local accumulators, write partitioning | Reduction overhead, memory footprint |
| Rarely changing data with very expensive derived computation | Versioned caching | TTL, stale data, invalidation, memory limits |

**Remember:** improving locality in **one** loop is not enough to prove the whole system is faster. You must account for writes, allocations, serialization, cache invalidation, conversion work, and I/O time.

## 16. Common Misconceptions

**"Only arrays have spatial locality."** False. Any pattern reading nearby addresses can exhibit spatial locality; typed array contiguity simply makes the mechanism easier to reason about and control.

**"Data placed close together means good temporal locality."** No. Temporal locality depends on **when a previously accessed address is reused**; two adjacent elements read only once primarily demonstrate spatial locality.

**"Using a `Map` as a cache automatically makes things faster."** No. `Map` incurs allocation and lookup costs; an application cache also needs versioning/invalidation. It is distinct from the CPU cache.

**"Every cache miss takes a fixed amount of time."** No. Latency depends on the memory tier, prefetching, memory-level parallelism, system state, and access type. Multiple misses can overlap.

**"SoA is always faster than AoS."** No. You must consider co-accessed fields, size, conversions, insert/delete operations, runtime behavior, and workload.

**"The largest tile keeps data in cache best."** No. Overly large tiles can exceed the target working set, while overly small ones raise overhead; you must measure.

**"Having a typed array makes the CPU run SIMD."** No. Vectorization depends on the compiler/JIT and the operations. Favorable locality does not automatically produce SIMD.

**"False sharing is two threads modifying the same variable."** No. That is true contention on the same variable; false sharing refers to **distinct** logical locations sharing the same cache line.

**"One benchmark run proves the design."** No. You must measure on representative workloads, control noise, verify results, and compare end-to-end.

## 17. Applied Exercises and Scenarios

### Scenario A — Scanning One Field Across One Million Records

A system holds one million objects with `id`, `name`, `temperature`, `timestamp`, and `metadata`. A task running every second only needs the average `temperature`. How would you evaluate spatial locality?

> **Hint:** Evaluate a columnar representation for temperature, or a separate numeric snapshot if the current source is AoS. Measure snapshot construction/sync cost against scan frequency; do not overlook precision and data freshness.

### Scenario B — Column-Wise Matrix Traversal

A `Float64Array` matrix is stored row-major. A function has an outer loop over columns and an inner loop over rows, repeatedly reading `matrix[row * n + col]`. What could you change?

> **Hint:** If operations are independent and output rules allow, try swapping the loop order to read row-wise, or apply tiling. Ensure you do not violate required ordering for non-commutative operations or exceed error bounds. Measure across multiple sizes.

### Scenario C — Multiple Consumers Reading One Batch

A sensor batch is traversed three times: computing sums, generating alerts, and building chart points. The development team wants to fuse all three into a single loop. Does this improve temporal locality in every case?

> **Hint:** It can increase reuse of hot data and cut down passes. However, you must consider inter-step dependencies, conditional branches, vectorization, intermediate buffers, and development cost. Write a benchmark under the same output contract.

### Scenario D — Adding Threads Slows Execution Down

Two workers increment two distinct counters inside one buffer. Parallel execution runs slower than a single worker. Is this definitely a temporal locality bug?

> **Hint:** Insufficient evidence. Check contention, false sharing, cache coherence, scheduling, and dispatch overhead. Measure with worker-local counters plus a final reduction or controlled padding; do not assert the cause before measuring.

### Scenario E — Oversized Application Cache

A service keeps a `Map` of millions of results "to leverage caching," yet RAM and GC rise while CPU time fails to drop. Why?

> **Hint:** An application cache is not a CPU cache; hit rates may be low, lookup overhead high, derived computation cheap, or stale/invalidation expensive. Measure hit rate, working set, allocations, GC, RAM, and saved compute time before keeping the cache.

### Scenario F — ECS Entity Deletion

An ECS stores Position and Velocity in dense columns with an `entityId → offset` mapping. When deleting an entity using swap-and-remove, a system starts reading the wrong Position for another entity. What bug did the locality optimization introduce?

> **Hint:** The last element was moved into the deleted slot without updating the ID/offset mapping, or the columns were not swapped in sync. Enforce data invariants and test entity addition/deletion/migration before declaring the layout optimal.

## Conclusion

**Spatial locality** describes accessing nearby locations; **temporal locality** describes reusing data within a short interval. Both help explain why **traversal order, layout, working set, blocking, batching, and system scheduling** affect caches and memory bandwidth. They often work together: processing a block contiguously and reusing it before moving on to the next block.

In DOP, define clear data contracts, separate processing from I/O, and manage mutation by ownership; this allows changing layout or execution order while still verifying correctness. In DOD, choose AoS, SoA, ECS, tiling, or indexing based on **actual access patterns**. **Locality is a useful model for forming hypotheses, not a performance guarantee**: measure the right workload, verify outputs, and include all conversion, write, synchronization, GC, and I/O costs before committing to an optimization.
