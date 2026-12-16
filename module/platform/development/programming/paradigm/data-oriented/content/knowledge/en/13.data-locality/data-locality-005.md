# Partitioning Data into Blocks That Fit the Working Set

> **Chapter:** Data Locality  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Dividing a large computation into blocks (*blocking*, *tiling*, *chunking*) so that data actually needed during a phase has a chance to stay near the CPU, be reused before eviction from cache, and preserve the data contract.

A program computing over large matrices can run slowly even with simple loops. One reason is that the program repeatedly brings data from farther memory tiers to the CPU, uses a few values, and moves on to another region. By the time it returns to the old region, those lines may already have been evicted from cache, causing repeated reloads.

Another way to organize work is to **process a small region thoroughly before moving to the next region**. That small region is called a *tile* or *block*. If values inside the tile are used multiple times, the CPU can make better use of **temporal locality** and **spatial locality**.

However, "breaking into smaller pieces" does not automatically make a program faster. Choosing tiles too large can push the working set past cache capacity; tiles too small raise loop overhead and reduce vectorization opportunities. For a single-pass scan reading each element once, blocking may produce zero extra reuse. For algorithms with dependencies across elements, reordering execution can even corrupt the result.

In **Data-Oriented Programming (DOP)**, we start from **data, contracts, and access patterns**, separate processing from storage layout, and keep mutation within clear ownership boundaries. Techniques like SoA, ECS, batching, and SIMD can all combine with blocking, yet optimization must be proved through **correctness and measurements on real workloads**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define the **working set** for a processing interval and distinguish it from the application's total dataset size.
2. Explain how blocking/tiling improves locality by **reusing data within a block** and reducing transfers of the same data across memory tiers.
3. Estimate tile size from array count, element size, output buffers, halos, metadata, and cache budget.
4. Implement **naive** and **tiled** matrix multiplication on `Float64Array`, properly handling edge tiles of partial size.
5. Design grid **stencil** processing with halos, preserving boundary semantics and avoiding overwriting needed inputs.
6. Recognize when chunking **provides no benefit**, especially for a single sequential scan reading each element once.
7. Relate tiling to AoS/SoA, ECS archetypes/chunks, SIMD, TLB, and write-ownership partitioning across workers.
8. Build benchmarks with output verification, distinguish latency/bandwidth/compute bounds, and evaluate multiple tile sizes.

## 2. Working Set: Data Used During a Processing Interval

The **working set** is the set of data a program is likely to access within a time window or computation segment under consideration. It is not necessarily all allocated data.

Suppose an application has:

- Matrix `A` of 800 MiB.
- Matrix `B` of 800 MiB.
- Result matrix `C` of 800 MiB.
- A 16 KiB parameter table.

Total data exceeds 2 GiB, yet a computation step may need only one tile of `A`, one tile of `B`, and one tile of `C`. **The working set of that segment can be far smaller** than the application's total footprint.

Conversely, if the program continuously jumps between random locations in two huge matrices, its effective working set can be enormous even though each instruction reads only 8 bytes.

### 2.1. One Computation Can Have Multiple Working Sets

Consider a pipeline:

```text
Read data → normalize → compute → aggregate → export report
```

During normalization, the program may use each input record and a small rule set. During computation, it needs contiguous numeric arrays. Aggregation may use a key-grouped table. Each stage has a **distinct access pattern and hot data subset**.

Therefore, no single "whole-program working set" determines every storage structure. Pick the **unit of work being optimized** and ask what data is reused inside that unit.

### 2.2. Working Set Differs from Cache Capacity

A 32 KiB cache does not mean every 32 KiB working set "definitely fits." Also present are:

- Stack variables, loop state, metadata, and regions touched by other tasks.
- Address mapping to cache sets and associativity ways.
- Prefetched lines from adjacent tiles.
- Prefetchers, replacement policies, and cross-thread contention.
- Distinct cache tiers, such as per-core private caches versus shared caches.
- TLB entries and memory pages needing address translation.

**"Fits in cache" is a hypothesis to test**, not a fact proved merely by dividing total bytes by nominal cache size.

## 3. Why Can Blocking Be Faster?

Suppose an algorithm needs to reuse the same region 100 times. If the program touches vast amounts of other data between two uses of that region, the cache may fail to retain the earlier data.

```text
Poor locality organization:
  scan all regions for operation 1
  scan all regions for operation 2
  ...
  scan all regions for operation 100

Tiled organization:
  tile 0: run all fusible operations on tile 0
  tile 1: run all fusible operations on tile 1
  ...
```

In the second approach, loaded data has an opportunity to be used multiple times **before moving on to another region**.

```mermaid
flowchart TD
    A["Data larger than cache"] --> B["Choose tile unit"]
    B --> C["Create/receive data slice needed for tile"]
    C --> D["Run fusible computations"]
    D --> E{"More uses of data in tile?"}
    E -->|Yes| D
    E -->|No| F["Finish writing outputs and advance tile"]
    F --> G{"More tiles?"}
    G -->|Yes| C
    G -->|No| H["Final result"]
```

Steps combined into a tile **must be independent or follow a provably valid dependency order**. Never reorder tax calculations, transactions, or state updates in ways that violate business semantics just to save cache misses.

### 3.1. Reuse Is the Key Precondition

If an array is read once, summed, and discarded, a sequential loop already exhibits good locality. Splitting it into tiles may add nested loops without reducing bytes read.

When multiplying two matrices, each value participates in many products. **Matrix multiplication is a strong candidate for tiling** because reuse potential is high.

When computing neighborhood averages on an image, interior-boundary pixels are read by multiple neighboring cells. Tiling can improve retention of image regions and halos in cache.

Do not start with "what should the tile size be?" Start with **"which data is reused and how long can we keep it close together?"**

## 4. How Do Blocking, Tiling, Chunking, and Batching Differ?

These terms overlap in practice, yet should stay distinct in design discussions:

| Term | Core idea | Example | Distinction |
| --- | --- | --- | --- |
| **Blocking** | Splitting data operations into blocks to boost locality | Block matrix multiplication | Blocks need not be square |
| **Tiling** | Transforming iteration space into tiles with explicit bounds | \(32\times32\) image tiles | Must respect dependencies and handle edge tiles |
| **Chunking** | Splitting a sequence or dataset into segments | Processing 4,096 particles at a time | Segmentation alone does not guarantee reuse |
| **Batching** | Grouping tasks/events to cut overhead | 500 DB queries in one batch | Lower I/O overhead does not equal CPU cache locality |
| **Vectorization/SIMD** | One instruction processing multiple elements | Adding 8 floats in one vector | Tiling does not guarantee compiler SIMD |
| **Partitioning** | Dividing ownership/workspace | Each worker owns several tiles | May target parallelism rather than cache alone |

For instance, processing 1,000,000 records in batches of 5,000 reduces API calls, yet if each record makes a random lookup to a remote database, batch size does not solve RAM locality.

A **tile** usually carries a stronger meaning: structuring computation order so data regions are **reused within a small scope**.

## 5. Minimal Hardware Model Before Picking a Tile

CPUs typically have multiple cache levels with differing capacity, latency, bandwidth, and sharing scope. Caches use the **cache line** as a fundamental unit for retaining and transferring data.

Conceptual model:

```text
Registers / execution units
         ↕
     L1 cache
         ↕
     L2 cache
         ↕
   LLC / L3 if present
         ↕
   DRAM / other memory
```

There is no guarantee every CPU has exactly three levels, the same line size, or the same replacement policy. An L1 miss **does not mean** a DRAM read: data may be served by L2/LLC, another core's cache, or a prior prefetch.

### 5.1. Bytes Are Not the Only Limit

A computation can be bounded by:

- **Bandwidth:** too many bytes transferred per unit of computation.
- **Latency:** dependent accesses, especially pointer chasing or unpredictable lookups.
- **Compute throughput:** multiplications/additions, branches, or type conversions dominating execution.
- **Synchronization:** cache-line contention, locks, or worker barriers.
- **TLB:** touching many memory pages and missing address translations.
- **Allocation/GC:** creating and collecting too many temporary buffers in managed runtimes.

Blocking targets locality and reuse; it is not a cure-all for every bottleneck above.

### 5.2. Two Kinds of Locality

**Spatial locality:** nearby addresses are accessed close together. Example: scanning a `Float64Array` left to right.

**Temporal locality:** a recently used value is reused soon. Example: keeping tiles of `A` and `B` resident to accumulate multiple contributions into tile `C`.

Good tiling typically **combines both**: data inside a tile is laid out favorably for sequential loops and reused before moving to the next tile.

## 6. Case Study: Matrix Multiplication and Memory Access

Assume:

\[
A\in \mathbb{R}^{M\times K},\quad
B\in \mathbb{R}^{K\times N},\quad
C=AB
\]

Each output element:

\[
C_{i,j}=\sum_{k=0}^{K-1}A_{i,k}B_{k,j}
\]

Under **row-major** storage, element `(r,c)` sits at:

\[
\operatorname{index}(r,c)=r\cdot\mathrm{cols}+c
\]

A naive implementation uses three loops over `i, j, k`:

```text
for i:
  for j:
    sum = 0
    for k:
      sum += A[i,k] * B[k,j]
    C[i,j] = sum
```

For each cell `C[i,j]`:

- `A[i,k]` as `k` increases walks **a contiguous row** of `A`.
- `B[k,j]` as `k` increases jumps by **N elements** per step — potentially poor spatial locality when `N` is large.
- Computing adjacent `C[i,j]` and `C[i,j+1]` reuses values from the same row of `A`, yet loop order and cache capacity determine whether that reuse survives.

In asymptotic complexity, both naive and tiled perform \(O(MKN)\) multiply-adds. The potential difference lies in **how data travels through the cache hierarchy**, not big-O complexity.

## 7. Preparing Data Types and Matrix Shape Validation

The TypeScript examples from this section through Section 10 belong to a single conceptual module sharing types and helpers.

We deliberately use `Float64Array` for its **8-byte element size** and predictable contiguous layout. Inputs and outputs use **separate buffers** so optimizations never accidentally mutate source matrices.

```typescript
type Matrix = Readonly<{
  rows: number;
  cols: number;
  data: Float64Array; // row-major
}>;

function assertMatrixShape(matrix: Matrix): void {
  if (
    !Number.isSafeInteger(matrix.rows) ||
    !Number.isSafeInteger(matrix.cols) ||
    matrix.rows < 0 ||
    matrix.cols < 0
  ) {
    throw new RangeError("Invalid row/column count");
  }

  const total = matrix.rows * matrix.cols;
  if (
    !Number.isSafeInteger(total) ||
    matrix.data.length !== total
  ) {
    throw new RangeError("Buffer does not match matrix shape");
  }
}

function assertCompatible(a: Matrix, b: Matrix): void {
  assertMatrixShape(a);
  assertMatrixShape(b);
  if (a.cols !== b.rows) {
    throw new RangeError("Incompatible matrix dimensions");
  }
}
```

These checks verify **shape and length**, not whether every element is finite. Production systems receiving untrusted inputs from files or APIs should validate numeric ranges, cap dimensions, and handle allocation failures as required. Also, TypeScript's `Readonly<...>` does not make `Float64Array` immutable at runtime; callers must **not mutate input buffers during computation**.

## 8. Non-Blocked Version: Naive Matrix Multiplication

```typescript
function multiplyNaive(a: Matrix, b: Matrix): Matrix {
  assertCompatible(a, b);

  const m = a.rows;
  const kCount = a.cols;
  const n = b.cols;

  const outputSize = m * n;
  if (!Number.isSafeInteger(outputSize)) {
    throw new RangeError("Result matrix too large");
  }
  const c = new Float64Array(outputSize);

  for (let i = 0; i < m; i++) {
    for (let j = 0; j < n; j++) {
      let sum = 0;

      for (let k = 0; k < kCount; k++) {
        sum +=
          a.data[i * kCount + k] *
          b.data[k * n + j];
      }

      c[i * n + j] = sum;
    }
  }

  return { rows: m, cols: n, data: c };
}
```

This serves as the reference implementation for **correctness verification** and benchmarking baseline. The code is straightforward, yet accesses `B` down strided columns in row-major memory.

Do not assume it is always slower than every tiled version. For small matrices fitting inside cache, nested loop overhead in tiling can outweigh locality gains. Compilers/JITs may also optimize loop shapes differently by environment.

### 8.1. Even a Sequential Algorithm Can Underutilize Loaded Data

`A` is read sequentially in the `k` loop, while `B` is accessed with stride `n × 8` bytes. If each read uses only one value from a cache line, useful byte utilization per load can be low under a cache-line model.

Although consecutive computations of `C[i,j]` touch neighboring columns of `B`, whether those lines remain cached depends on the working set. Tiling allows **controlled reordering of execution** to process adjacent `B` column regions while data is still hot.

## 9. Blocked Version: Tiled Matrix Multiplication

We partition dimensions `M`, `N`, and `K` into blocks of at most `tileSize`. For a result tile `C[ii:ii+T, jj:jj+T]`, the program multiplies matching tiles of `A` and `B` to accumulate contributions.

```mermaid
flowchart TD
    A["Select C tile at row ii and column jj"] --> B["Initialize/reuse C tile output region"]
    B --> C["Select kk slice along K dimension"]
    C --> D["Read A tile (ii,kk) and B tile (kk,jj)"]
    D --> E["Accumulate into C tile"]
    E --> F{"More kk slices?"}
    F -->|Yes| C
    F -->|No| G["Finish C tile, advance to next tile"]
```

### 9.1. Complete TypeScript Implementation

```typescript
function multiplyTiled(
  a: Matrix,
  b: Matrix,
  tileSize: number
): Matrix {
  assertCompatible(a, b);

  if (
    !Number.isSafeInteger(tileSize) ||
    tileSize < 1
  ) {
    throw new RangeError("tileSize must be a positive integer");
  }

  const m = a.rows;
  const kCount = a.cols;
  const n = b.cols;

  const outputSize = m * n;
  if (!Number.isSafeInteger(outputSize)) {
    throw new RangeError("Result matrix too large");
  }

  // A new typed array is always zero-initialized.
  // This function never writes to a.data or b.data.
  const c = new Float64Array(outputSize);

  for (let ii = 0; ii < m; ii += tileSize) {
    const iEnd = Math.min(ii + tileSize, m);

    for (let jj = 0; jj < n; jj += tileSize) {
      const jEnd = Math.min(jj + tileSize, n);

      for (let kk = 0; kk < kCount; kk += tileSize) {
        const kEnd = Math.min(kk + tileSize, kCount);

        for (let i = ii; i < iEnd; i++) {
          const rowA = i * kCount;
          const rowC = i * n;

          for (let k = kk; k < kEnd; k++) {
            const aValue = a.data[rowA + k];
            const rowB = k * n;

            // C and B are read/written across contiguous columns.
            for (let j = jj; j < jEnd; j++) {
              c[rowC + j] +=
                aValue * b.data[rowB + j];
            }
          }
        }
      }
    }
  }

  return { rows: m, cols: n, data: c };
}
```

Key properties of the loop nest:

- **`ii` and `jj`:** select a small output region.
- **`kk`:** select a chunk along the shared inner dimension contributing to that output region.
- **Inner `i, k, j`:** hold `A[i,k]` across many contiguous columns `j`; read `B[k,j]` and update `C[i,j]` contiguously.
- **`Math.min` on all dimensions:** properly handles edge tiles when dimensions are **not divisible** by tile size.
- **Freshly allocated `C`:** output buffer does not alias inputs.
- **Operation count:** still proportional to \(O(MKN)\), plus loop-control overhead.

Lower-level implementations may *pack* `A` or `B` tiles into temporary buffers with favorable alignment/stride and run a microkernel. This example **does not pack tiles**; it simply changes traversal order over existing row-major `Float64Array` buffers.

### 9.2. Verifying Output on Matrices Not Divisible by Tile Size

```typescript
import { strict as assert } from "node:assert";

const a: Matrix = {
  rows: 3,
  cols: 4,
  data: new Float64Array([
    1, 2, 3, 4,
    5, 6, 7, 8,
    0, 1, 0, 1,
  ]),
};

const b: Matrix = {
  rows: 4,
  cols: 2,
  data: new Float64Array([
    1, 2,
    3, 4,
    5, 6,
    7, 8,
  ]),
};

const reference = multiplyNaive(a, b);
const tiled = multiplyTiled(a, b, 3);

assert.equal(tiled.rows, 3);
assert.equal(tiled.cols, 2);
assert.deepEqual(Array.from(reference.data), [
  50, 60,
  114, 140,
  10, 12,
]);
assert.deepEqual(
  Array.from(tiled.data),
  Array.from(reference.data)
);

// a and b remain unmodified:
assert.equal(a.data[0], 1);
assert.equal(b.data[0], 1);
```

Here \(M=3\), \(K=4\), \(N=2\), `tileSize = 3`. Dimension `K` has one 3-element tile and one 1-element remainder tile, exercising remainder handling.

In general floating-point arithmetic, two loop organizations can differ by a few ULPs if addition/multiplication order or compiler optimizations change. Never rely on exact equality for arbitrary floating-point workloads; apply **domain-appropriate error tolerances**. The example above uses small exactly representable integers to keep verification straightforward.

## 10. Estimating the Working Set of a Matrix-Multiplication Tile

Suppose all elements are `float64` (8 bytes) and we use three square tiles of at most \(T\times T\) for `A`, `B`, and `C`.

An **idealized model** of payload needed concurrently:

\[
W(T)\approx 3T^2\times8=24T^2\ \text{bytes}
\]

Depending on the algorithm, tile layout, and reuse cycle, these regions can be non-contiguous slices inside row-major matrices. The model **does not prove** all three tiles actually fit in cache, and **excludes** stack, metadata, cache conflicts, and other buffers.

| Tile \(T\) | Payload \(24T^2\) | Approx. KiB |
| ---: | ---: | ---: |
| 8 | 1,536 bytes | 1.5 KiB |
| 16 | 6,144 bytes | 6 KiB |
| 24 | 13,824 bytes | 13.5 KiB |
| 32 | 24,576 bytes | 24 KiB |
| 48 | 55,296 bytes | 54 KiB |
| 64 | 98,304 bytes | 96 KiB |
| 128 | 393,216 bytes | 384 KiB |

Suppose a CPU core has a nominal 32 KiB L1 data cache: `T=32` requires roughly 24 KiB of payload in the model, which **can serve as an initial test point**, with no guarantee of optimal performance. `T=64` may exceed L1 yet still benefit from L2 or multi-level blocking.

### 10.1. Leave Headroom Instead of Filling 100% of Cache

For a target cache budget of \(C_{\mathrm{budget}}\) bytes, a preliminary inequality is:

\[
3T^2s \le C_{\mathrm{budget}}
\]

where \(s\) is bytes per element. Thus:

\[
T \le \sqrt{\frac{C_{\mathrm{budget}}}{3s}}.
\]

**Example:** choose a model budget of 20 KiB for three `float64` tiles:

\[
T \le \sqrt{\frac{20\times1024}{3\times8}}
\approx 29.2.
\]

We can test `T=24`, `T=28`, or `T=32` in benchmarks. `20 KiB` is purely a **self-chosen budget** leaving room for other data, not a fixed recommended ratio across all CPUs.

If the kernel also uses an auxiliary tile `D`, packed buffers, lookup tables, or per-worker state, **add them to the working set**.

### 10.2. Element Size Has a Direct Impact

Switching from `float64` to `float32` cuts raw payload from 8 to 4 bytes/element, but **also alters precision and numeric range**. Never pick `float32` solely to "fit cache" when business rules demand `float64`, integers, or decimals.

Similarly, a 32-byte AoS record consumes a very different working set than a single 4-byte SoA column, even for the same entity count.

## 11. Why Can Small Tiles Reduce Memory Traffic?

A matrix-multiplication block of side \(T\) performs multiply-adds proportional to \(O(T^3)\), whereas the distinct data of the three tiles scales as \(O(T^2)\).

When a tile is genuinely reused effectively, **operations per byte fetched** (*arithmetic intensity*) tend to rise with \(T\). This is why blocking is particularly impactful for matrix multiplication.

Consider one contribution block:

```text
A tile: T × T
B tile: T × T
C tile: T × T

For each A[i,k], multiply by multiple B[k,j] in the tile
and accumulate into multiple C[i,j].

We stay within a small C region instead of sweeping across
all of C between related contributions.
```

### 11.1. Do Not Naively Sum Bytes

The formula \(24T^2\) counts only **total payload of the three tiles**, not guaranteed DRAM bytes transferred per kernel call. Data may:

- Already sit in cache from an earlier tile.
- Be reused by another output tile.
- Be packed into an intermediate copy.
- Be evicted and reloaded due to cache capacity or conflicts.
- Trigger writeback traffic for modified lines.

Therefore, never multiply tile count by \(24T^2\) and claim that as actual DRAM bandwidth. Measure at the memory tier you aim to optimize.

### 11.2. Larger Tiles Also Have Costs

As \(T\) grows:

- Reuse opportunities inside the tile can rise.
- Yet the working set grows as \(T^2\).
- Cache may fail to hold A/B/C together and repeatedly evict data.
- Loops may handle non-divisible edge dimensions less gracefully.
- Resources shared across threads/microkernels may face contention.

Thus performance versus tile size typically exhibits a **workload-dependent sweet spot**, rather than improving monotonically as tiles grow.

## 12. Loop Order Is Also Part of Locality

Tiling is not merely splitting indices into ranges. **Loop order inside the tile** directly shapes memory accesses.

In the tiled code from Section 9, the innermost loop iterates `j`:

```text
Hold A[i,k] in variable aValue
for j in jj..jEnd:
  C[i,j] += aValue * B[k,j]
```

In row-major layout, `B[k,j]` and `C[i,j]` are accessed at contiguous addresses as `j` increments.

If the innermost loop iterates `k` with `j` fixed:

```text
for k:
  sum += A[i,k] * B[k,j]
```

`B[k,j]` steps by a full row stride. Both compute the exact same mathematical product, yet differ in spatial locality utilization.

### 12.1. Reordering Must Respect Dependencies

In matrix multiplication, products `A[i,k]*B[k,j]` sum into the same cell `C[i,j]`. In exact real arithmetic, addition order can vary freely. In binary floating-point, **different summation orders can yield different bits**.

In state-updating algorithms where a later element reads **the just-written output** of an earlier one, reordering can **alter the algorithm itself**, not merely rounding bits.

Optimization is valid only after clarifying:

- Are operations independent across elements?
- Are there reductions, and how is reduction order specified?
- Is bit-for-bit reproducibility required?
- Do boundary conditions and event orders carry business meaning?

## 13. Tiling on Image Grids: Stencils and Halo Regions

Not every algorithm with reuse is matrix multiplication. A **stencil** computes each point's value from neighboring points, such as a 5-point filter:

\[
out_{r,c}=
\frac{
4\,in_{r,c}
+in_{r-1,c}
+in_{r+1,c}
+in_{r,c-1}
+in_{r,c+1}
}{8}.
\]

The formula applies only to **non-boundary** cells. Boundary cells retain their input values.

Each input cell can be read by multiple neighboring output cells. When tiling to compute an output tile of \(T\times T\), we need an additional **one-cell halo ring** around the input slice.

```text
4 × 4 output tile:
       +-------------------+
       | o  o  o  o        |
       | o  o  o  o        |
       | o  o  o  o        |
       | o  o  o  o        |
       +-------------------+

Required input region:
  one layer above, below, left, and right of the tile
  → up to a (T + 2) × (T + 2) region.
```

A **halo** consists of elements outside the tile's output domain that are needed to compute output elements along the tile's border.

### 13.1. Working Set Model with Halos

For a stencil of radius \(r\), a \(T\times T\) output tile, and 8-byte `float64` elements:

\[
W_{\mathrm{input}}\approx (T+2r)^2\times8
\]

\[
W_{\mathrm{output}}\approx T^2\times8.
\]

Total modeled payload:

\[
W_{\mathrm{stencil}}(T,r)
\approx 8\left((T+2r)^2+T^2\right).
\]

With \(T=48\) and \(r=1\):

- Input halo: \(50^2\times8 = 20,000\) bytes.
- Output: \(48^2\times8 = 18,432\) bytes.
- Total: \(38,432\) bytes, about **37.53 KiB**.

With \(T=64\) and \(r=1\):

- Input: \(66^2\times8=34,848\) bytes.
- Output: \(64^2\times8=32,768\) bytes.
- Total: \(67,616\) bytes, about **66.03 KiB**.

This estimates **the payload of the accessed region**, not a requirement to allocate two small separate buffers. Indexing directly into the large array means loaded cache lines depend on stride, line boundaries, and loop order.

### 13.2. Smaller Tiles Raise the Halo Overhead Ratio

For a square tile of side \(T\) and halo radius \(r\), the ratio of input cells to output cells is:

\[
h(T,r)=\frac{(T+2r)^2}{T^2}.
\]

With \(r=1\):

- `T=8`: \(100/64=1.5625\).
- `T=16`: \(324/256\approx1.266\).
- `T=64`: \(4356/4096\approx1.0635\).

Small tiles cause **the same halo pixels to be read across multiple tiles**. This cost pushes against the benefit of shrinking the working set.

**Optimization must balance intra-tile reuse, halo duplication, tile-transition overhead, and boundary management cost.**

## 14. TypeScript Example: Non-Tiled vs. Tiled Stencil

Both versions use **separate input and output buffers**. Reason: neighborhood averaging must read a stable input snapshot; overwriting input in place during the scan would cause later cells to consume freshly modified values, turning it into a different algorithm.

### 14.1. Grid Validation Helper

```typescript
function assertGrid(
  input: Float64Array,
  rows: number,
  cols: number
): void {
  if (
    !Number.isSafeInteger(rows) ||
    !Number.isSafeInteger(cols) ||
    rows < 0 ||
    cols < 0 ||
    !Number.isSafeInteger(rows * cols) ||
    input.length !== rows * cols
  ) {
    throw new RangeError("Invalid grid shape");
  }
}
```

The example assumes finite inputs within arithmetic range; untrusted inputs require extra validation.

### 14.2. Sequential Version

```typescript
function stencil5Naive(
  input: Float64Array,
  rows: number,
  cols: number
): Float64Array {
  assertGrid(input, rows, cols);

  // Copy so boundary cells remain preserved.
  const output = input.slice();

  for (let r = 1; r < rows - 1; r++) {
    for (let c = 1; c < cols - 1; c++) {
      const i = r * cols + c;

      output[i] = (
        4 * input[i] +
        input[i - cols] +
        input[i + cols] +
        input[i - 1] +
        input[i + 1]
      ) / 8;
    }
  }

  return output;
}
```

This already traverses outputs row by row, offering **relatively favorable spatial locality**. For a single-pass 5-point stencil, tiling is not guaranteed to be faster: adjacent rows may already stay warm via hardware caches and prefetching.

### 14.3. Tiled Version

```typescript
function stencil5Tiled(
  input: Float64Array,
  rows: number,
  cols: number,
  tileSize: number
): Float64Array {
  assertGrid(input, rows, cols);

  if (
    !Number.isSafeInteger(tileSize) ||
    tileSize < 1
  ) {
    throw new RangeError("Invalid tileSize");
  }

  const output = input.slice();

  // Process interior domain only: r=1..rows-2, c=1..cols-2.
  for (let rr = 1; rr < rows - 1; rr += tileSize) {
    const rEnd = Math.min(rr + tileSize, rows - 1);

    for (let cc = 1; cc < cols - 1; cc += tileSize) {
      const cEnd = Math.min(cc + tileSize, cols - 1);

      for (let r = rr; r < rEnd; r++) {
        for (let c = cc; c < cEnd; c++) {
          const i = r * cols + c;

          output[i] = (
            4 * input[i] +
            input[i - cols] +
            input[i + cols] +
            input[i - 1] +
            input[i + 1]
          ) / 8;
        }
      }
    }
  }

  return output;
}
```

The code **does not copy halos into a separate buffer**. It computes an output tile while reading neighboring inputs directly from the large array. A halo is a **data-dependency span**, not necessarily a physical allocation.

Distinguish three approaches:

- **Tiled traversal:** changing execution order to improve locality opportunities, as above.
- **Explicit tile packing:** copying needed regions (including halo) into a small buffer and computing over it. Adds copy cost, though sometimes helpful for complex kernels or GPUs.
- **Temporal blocking:** advancing multiple time steps over one tile. Much harder because halos must grow with step count and inter-tile dependencies must stay exact.

### 14.4. Testing Edge Tiles and Boundary Conditions

```typescript
import { strict as assert } from "node:assert";

const rows = 5;
const cols = 7;

const input = Float64Array.from(
  { length: rows * cols },
  (_, i) => i + 1
);

const copy = input.slice();
const naive = stencil5Naive(input, rows, cols);
const tiled = stencil5Tiled(input, rows, cols, 3);

assert.deepEqual(
  Array.from(tiled),
  Array.from(naive)
);
assert.deepEqual(
  Array.from(input),
  Array.from(copy)
);

// Boundaries remain unchanged.
assert.equal(tiled[0], input[0]);
assert.equal(tiled[cols - 1], input[cols - 1]);

// No interior region when dimensions are too small.
assert.deepEqual(
  Array.from(stencil5Tiled(
    new Float64Array([1, 2]),
    1, 2, 4
  )),
  [1, 2]
);
```

`rows=5`, `cols=7`, `tileSize=3` produce partial edge tiles. Because both use the exact same expression and summation order per cell, exact equality works for the small numbers in this test. For complex kernels or reordered arithmetic, use error tolerances matching application requirements.

## 15. Not Every Algorithm Benefits from Blocking

A loop updating each element independently:

```typescript
function scale(
  values: Float64Array,
  factor: number
): Float64Array {
  const output = new Float64Array(values.length);

  for (let i = 0; i < values.length; i++) {
    output[i] = values[i] * factor;
  }

  return output;
}
```

This is a **streaming pass**: every input element is read once, and every output element is written once. The computation never reuses the same element.

Chunked version:

```typescript
function scaleChunked(
  values: Float64Array,
  factor: number,
  chunkSize: number
): Float64Array {
  if (
    !Number.isSafeInteger(chunkSize) ||
    chunkSize < 1
  ) {
    throw new RangeError("Invalid chunkSize");
  }

  const output = new Float64Array(values.length);

  for (
    let start = 0;
    start < values.length;
    start += chunkSize
  ) {
    const end = Math.min(start + chunkSize, values.length);

    for (let i = start; i < end; i++) {
      output[i] = values[i] * factor;
    }
  }

  return output;
}
```

Both read and write sequentially and execute the exact same per-element multiplication. Chunking **does not reduce bytes transferred**; it merely adds an outer loop and chunk boundary math.

So why use chunking here at all?

- To **partition write ownership** across multiple workers over disjoint ranges.
- To report progress or insert controlled cancellation checkpoints.
- To bound intermediate scratch data required by another phase.
- To fuse multiple transformations per segment and avoid allocating massive intermediate buffers.
- To match work granularity to a scheduler or device.

For a single standalone pass, the plain `scale` loop can be better. **Tiling is a tool for reuse and work organization, not an end in itself.**

## 16. Fusing Multiple Steps: Cutting Intermediate Data and Increasing Reuse

Suppose a pipeline performs:

```text
Step A: y[i] = x[i] * factor
Step B: z[i] = y[i] + bias
Step C: output[i] = max(0, z[i])
```

Writing three separate `map` passes over large buffers allocates, writes, and rereads `y` and `z`. **Fusion** can eliminate the intermediate buffers:

```typescript
function transformFused(
  input: Float64Array,
  factor: number,
  bias: number
): Float64Array {
  const output = new Float64Array(input.length);

  for (let i = 0; i < input.length; i++) {
    const y = input[i] * factor;
    const z = y + bias;
    output[i] = Math.max(0, z);
  }

  return output;
}
```

For **element-independent** transformations, fusion can matter more than tiling because intermediates stay in local variables.

When steps require different neighborhoods or global reductions, fusion must be designed carefully. You cannot naively fold global mean-normalization into an elementwise loop before knowing the true mean.

### 16.1. Chunking + Fusion

In an image processing pipeline:

```text
Read tile + halo
  → local filter
  → per-pixel value transform
  → aggregate a few local stats
  → write tile outputs
```

If all transformations can run validly within the tile scope, intermediate buffers stay small. However, if a second filter depends on values from an adjacent tile, expand the halo or schedule phases accordingly.

**The gains of fusion and tiling often come from shrinking intermediate data lifetimes**: data is produced, consumed, and discarded within the same work unit instead of materializing full temporary arrays.

## 17. Multi-Dimensional and Non-Square Tiles

Choosing \(T\times T\) tiles is convenient for explanation, yet not every workload peaks with square tiles.

Matrix multiplication can use tiles of shape:

\[
T_M\times T_N\times T_K
\]

where:

- \(T_M\) controls how many output rows are updated.
- \(T_N\) controls how many output columns are updated.
- \(T_K\) controls the inner accumulation slice length.

Payload model across the three tile regions:

\[
W \approx s(T_MT_K + T_KT_N + T_MT_N)
\]

with `s` bytes/element.

A rectangular tile can fit better when:

- `B`'s layout strongly favors scanning across columns `j`.
- The kernel vectorizes along `N`.
- The data has many rows but very few columns.
- Cache tiers or packed buffers differ across A, B, and C.
- Workers need output blocks of convenient granularity.

### 17.1. Multi-Level Cache Blocking

An optimized matrix multiplication library can employ multi-level blocking:

```text
Outer level: split matrix into macro-tiles for LLC/L2
    ↓
Middle level: pack panels into contiguous buffers
    ↓
Inner level: micro-tiles fitting registers/vectors
    ↓
SIMD/FMA instructions
```

This is a specific software/hardware strategy, **not a mandatory architecture** for every application. In typical JavaScript code, deeply nested loops may not be optimized by the JIT to match specialized BLAS libraries.

For heavy numerical tasks, evaluate optimized math libraries or native engines for your platform before hand-rolling complex kernels. Understanding tiling explains **why** a kernel is fast and how to feed it data, without demanding every application write its own BLAS.

## 18. Coupling Blocking with Layout: AoS, SoA, and AoSoA

If a system holds millions of entities, each with:

```text
x, y, vx, vy, health, displayName, metadata...
```

a chunk of 1,024 entities can still be huge if each carries cold fields unused by the computation step.

### 18.1. AoS: Record-Based Chunks

**Array of Structures (AoS)** packs fields per entity:

```text
[x0 y0 vx0 vy0 ...][x1 y1 vx1 vy1 ...]
```

If a hot computation uses most fields, compact AoS can achieve good locality. If it only uses `x` and `vx`, scanning a large AoS chunk loads many unneeded bytes.

### 18.2. SoA: Column-Based Chunks

**Structure of Arrays (SoA)** stores:

```text
x:  [x0 x1 x2 ...]
y:  [y0 y1 y2 ...]
vx: [v0 v1 v2 ...]
vy: [w0 w1 w2 ...]
```

With SoA, the working set of a tile updating `x` from `vx` touches mainly **the two columns `x` and `vx`**, rather than all entity data.

### 18.3. AoSoA: Grouping Columns into Fixed-Width Blocks

**Array of Structures of Arrays (AoSoA)** organizes each block of entities as short per-field strips:

```text
Block 0:
  [x0 x1 x2 x3]
  [y0 y1 y2 y3]
  [vx0 vx1 vx2 vx3]
  [vy0 vy1 vy2 vy3]
Block 1:
  [x4 x5 x6 x7] ...
```

AoSoA combines SIMD-friendly column strips with small block locality. Yet choosing block size requires handling remainders, alignment, sparse field mismatches, and single-entity random lookup cost.

### 18.4. Choose Layout and Tile Size Together

**Never pick a tile size while ignoring record stride.** If an AoS record is 80 bytes, 512 records already consume ~40 KiB of payload. If a computation needs only two `float32` columns, SoA for 512 entities needs only \(2\times512\times4=4096\) bytes of hot data (excluding auxiliary structures).

This does not prove SoA is always faster: accessing IDs and other fields in subsequent phases may require conversions or lookups. Measure **the full sequence of related tasks**.

## 19. ECS and Archetype/Chunk Locality

In an **Entity–Component–System (ECS)**, a system typically iterates every entity carrying a specific component set, such as `Position` and `Velocity`.

An ECS can group entities by **archetype** — the set of component types an entity has. Within each archetype, data can be split into capacity-bounded **chunks**.

```text
Archetype: Position + Velocity

Chunk 0:
  Entity IDs: [E1 E2 E3 ...]
  Positions:  [P1 P2 P3 ...]
  Velocities: [V1 V2 V3 ...]

Chunk 1:
  Entity IDs: [E101 E102 ...]
  Positions:  [P101 P102 ...]
  Velocities: [V101 V102 ...]
```

For a movement system, if each chunk contains all required columns arranged cleanly, processing chunk by chunk can achieve solid locality.

### 19.1. Chunk Capacity Depends on Hot Component Sizes

If each entity has an 8-byte `Position` and 8-byte `Velocity` (excluding IDs, metadata, and alignment), 1,000 entities need roughly **16,000 bytes** for those two components. If the chunk also holds many other components or sparse metadata, the true working set is larger.

A 16 KiB allocated chunk **does not mean** the slice actually touched by a system is 16 KiB; engine layout and accessed columns determine the effective size.

### 19.2. Ownership and Structural Changes

In ECS, adding or removing components can force entities to **migrate archetypes or chunks**. Dense slots can also shift during compaction. Therefore:

- **Entity IDs/handles** must stay distinct from physical storage slots.
- Never pair `Position[i]` with `Velocity[i]` across two independent stores merely because the index matches.
- A **command buffer** can defer additions/deletions until a synchronization point.
- Under parallel execution, each worker needs explicit write regions or synchronization.

Chunking organizes data and work, yet does not automatically enforce invariants or concurrency safety.

## 20. Splitting Tiles Across Workers: Data Ownership and False Sharing

To parallelize matrix multiplication, a natural design assigns **non-overlapping output tiles of `C`** to separate workers:

```text
Worker 0 → C tile (0,0)
Worker 1 → C tile (0,1)
Worker 2 → C tile (1,0)
Worker 3 → C tile (1,1)
```

Workers can **share read access** to `A` and `B` if they are genuinely immutable snapshots, while each worker **writes only** to its owned tiles of `C`.

This prevents two workers from updating the same cell. Still:

- Distinct tiles can touch **the same cache line** at boundaries when splitting columns within the same row.
- Cache coherence can trigger **false sharing** even though workers write disjoint cells.
- If workers share temporary buffers or reductions, write ownership/memory of those buffers must be managed explicitly.
- A synchronization barrier is required before publishing the completed snapshot.

### 20.1. Why Can Non-Overlapping Index Tiles Still False Share?

Suppose `float64` is 8 bytes and a cache line is 64 bytes: one line holds eight elements.

```text
A row of C:
... [c0 c1 c2 c3 c4 c5 c6 c7] [c8 c9 ...]
         └──── one cache line ────┘

Worker A writes c0..c3
Worker B writes c4..c7
```

No single cell is written by both workers, yet both can contend for ownership of the same cache line. In write-heavy workloads, this can cut throughput.

One mitigation is **partitioning by row bands** or **aligning tile boundaries to write granularity where possible**. However, row/column dimensions, base alignment, stride, and actual cache line size all interact; no fixed "split every 8 floats" rule applies universally to every buffer and CPU.

### 20.2. Tiled Algorithms Can Race Without Clear Ownership

If two workers accumulate into **the same `C` tile** across different `kk` slices:

```text
Worker A: C tile += A tile0 × B tile0
Worker B: C tile += A tile1 × B tile1
```

both write the same `C` cells, creating a data race without synchronization. Choose among:

- Having one worker exclusively compute the entire `C` tile.
- Giving each worker a **private partial result buffer**, followed by a controlled reduction.
- Using atomics/synchronization only with clear justification.

Parallel floating-point reductions can change summation order, so bit-for-bit reproducibility requirements must be addressed explicitly.

### 20.3. Result Publication Sequence

```mermaid
flowchart LR
    A["Stable input snapshot A/B"] --> B["List C tiles"]
    B --> C["Assign non-overlapping C tiles"]
    C --> D["Workers compute owned regions"]
    D --> E["Barrier / wait for all tiles"]
    E --> F["Verify output invariants"]
    F --> G["Publish C snapshot"]
```

If a worker fails midway, never let clients read a snapshot **promised as complete** that actually contains only partial tiles. Discard the workspace or mark partial status per contract.

## 21. Correctness Before Optimization: Jacobi vs. Gauss–Seidel

A frequent mistake is optimizing loop order without verifying algorithmic data dependencies.

Consider a grid update:

```text
new[r,c] = average(old neighbors)
```

**Jacobi:** every point of the new time step is computed from **the old snapshot**. Tiles can be computed independently as long as halos read from the old input.

**Gauss–Seidel:** each point can read **freshly updated values** from points processed earlier in the same pass. Traversal order is part of the algorithm; changing tile order alters the results even when the per-point formula looks identical.

Comparison:

| Criterion | Jacobi | Gauss–Seidel |
| --- | --- | --- |
| Read source | Snapshot from prior step | Can read values updated earlier in the current step |
| Parallelizing output tiles | Usually straightforward with stable input | Must respect dependencies and ordering |
| Buffers | Typically separate input/output | Can update in place under a defined order |
| Changing loop order | Preserves step semantics if outputs are independent | Can change update semantics |
| Halos | Needs halos from input snapshot | Needs dependency-aware communication/update policy |

In business applications, similarly, two account-update batches cannot be swapped if the second depends on the balance left by the first. **Locality must never break business ordering.**

### 21.1. Floating-Point Error and Determinism

Even without state dependencies, changing summation order of contributions can alter floating-point results due to rounding. Requirements may call for:

- **Bit-for-bit:** identical output bytes under a specified environment.
- **Absolute/relative tolerance:** outputs close enough to reference within a threshold.
- **Domain invariants:** e.g., conserving total mass within a tolerated error.

If reproducibility across worker counts is required, control **reduction order, numeric types, and rounding rules**; tile size alone will not guarantee it.

## 22. Tile Size Cannot Be Chosen from Cache Size Alone

Working-set estimation is a **starting point**, while real tile sizing also depends on:

| Factor | Impact |
| --- | --- |
| Column/row stride | Are accesses contiguous or jumping across rows? |
| Cache associativity | Do lines compete for the same cache sets? |
| Hardware prefetch | Are access streams predictable? |
| TLB/pages | How many pages does a tile touch and in what pattern? |
| SIMD width | Do tile dimensions align with vectors/microkernels? |
| Thread count | Do workers share cache capacity or memory bandwidth? |
| Packing | Are tiles copied into a favorable scratch layout? |
| Halo size | Overly small tiles inflate redundant halo reads |
| Kernel compute intensity | Does the tile perform enough math per byte? |
| Edge distribution | How many partial edge tiles result from non-divisible sizes? |
| GC/JIT/compiler | Is loop code well optimized or burdened by overhead? |
| NUMA and multi-socket memory | Which memory node sits closest to each worker? |

### 22.1. TLB and Page Locality

A cache line is much smaller than a memory page. An algorithm jumping across distant pages can trigger **TLB misses** due to translating many virtual addresses to physical frames.

Tiling can concentrate accesses onto fewer pages during a given window. Still, that depends on matrix layout, stride, and OS page size.

Do not assume "tile fits in L1" implies "no TLB misses." They are separate hardware resources.

### 22.2. NUMA and Scales Beyond Cache

On multi-socket machines, **Non-Uniform Memory Access (NUMA)** makes access cost depend on which memory node holds the pages relative to the running core. Assigning tiles to workers, first-touch allocation, and data placement can affect performance.

This is a specialized tier important on multi-socket servers; avoid introducing NUMA assumptions into ordinary single-threaded applications without evidence.

### 22.3. GPUs Do Not Use the CPU Tile Model Unchanged

GPUs also use tiling and memory hierarchies like registers, shared memory, caches, and global memory, yet **execution granularity and resource budgets differ from CPUs**. A tile size tuned for CPU L1 does not automatically fit GPU shared memory.

When porting to a GPU, redesign around thread-block limits, register pressure, shared memory, coalesced accesses, synchronization, and occupancy for that platform.

## 23. Adaptive Tiling and Cache-Oblivious Algorithms

Two common approaches exist:

**Cache-aware tiling:** choosing tile sizes using knowledge of cache sizes, data types, and workload. This can come from configuration, autotuning, or library heuristics.

**Cache-oblivious algorithms:** structuring computation recursively without hardcoding a tile size for a specific cache level. Some algorithms are structured so that once recursive subproblems shrink enough, they exhibit good locality across multiple cache tiers.

Recursive matrix multiplication sketch:

```text
multiply(A,B,C):
  if problem is small:
      base kernel
  else:
      split A/B/C into subregions
      compute valid subregion contributions
```

**Not every recursive program is effectively cache-oblivious.** Call-stack overhead, actual layout, computation dependencies, and the base kernel still dominate. Deep recursion in JavaScript can raise overhead or blow the call stack.

### 23.1. Autotuning Tile Size

A system can benchmark multiple `tileSize` values on representative data and store the best option. Autotuning must stay bounded:

- Test only valid sizes within memory limits.
- Preserve contractual results.
- Run multiple trials under stable conditions.
- Never leak sensitive/confidential datasets via benchmark outputs.
- Distinguish results for small matrices vs. large matrices.
- Never claim one size wins across every architecture and runtime.

Often testing values like `8,16,24,32,48,64` suffices to find a solid candidate; **no fixed list is universally optimal across all systems**.

## 24. Benchmarking: Proving Whether Tiling Pays Off

A meaningful benchmark compares **equivalent work** and verifies correctness.

### 24.1. Preparing Equivalent Matrices

```typescript
function makeMatrix(
  rows: number,
  cols: number,
  seed: number
): Matrix {
  if (
    !Number.isSafeInteger(rows) ||
    !Number.isSafeInteger(cols) ||
    rows < 0 ||
    cols < 0 ||
    !Number.isSafeInteger(rows * cols)
  ) {
    throw new RangeError("Invalid matrix shape");
  }

  const data = new Float64Array(rows * cols);

  // Deterministic data without relying on Math.random().
  for (let i = 0; i < data.length; i++) {
    data[i] = ((i * 17 + seed) % 97) / 97;
  }

  return { rows, cols, data };
}
```

`makeMatrix` fills values deterministically in a small numeric range so tests stay reproducible. It is not a high-quality PRNG and must not be used for cryptography.

### 24.2. Minimal Timing Helper

```typescript
function timeMatrix(
  label: string,
  run: () => Matrix,
  repetitions: number
): void {
  if (
    !Number.isSafeInteger(repetitions) ||
    repetitions < 1
  ) {
    throw new RangeError("Invalid repetitions");
  }

  // Basic warm-up. Rigorous benchmarks need more samples.
  let checksum = run().data[0] ?? 0;
  checksum += run().data[0] ?? 0;

  const start = performance.now();
  for (let i = 0; i < repetitions; i++) {
    const result = run();
    checksum += result.data[0] ?? 0;
  }
  const elapsedMs = performance.now() - start;

  console.log({
    label,
    elapsedMs,
    perRunMs: elapsedMs / repetitions,
    checksum,
  });
}

const benchA = makeMatrix(192, 192, 1);
const benchB = makeMatrix(192, 192, 2);

timeMatrix("naive", () => multiplyNaive(benchA, benchB), 5);

for (const tile of [8, 16, 24, 32, 48, 64]) {
  timeMatrix(
    "tiled " + tile,
    () => multiplyTiled(benchA, benchB, tile),
    5
  );
}
```

This runs in a JavaScript environment with `performance.now()`. **It illustrates methodology**, not benchmark results; no speed claim should be inferred from the code listing. For large outputs, buffer allocation and GC can be significant — report whether allocation is included or only the kernel.

### 24.3. Verifying Correctness Before Timing Comparisons

For floating-point matrices, use a tolerance check:

```typescript
function matricesClose(
  x: Matrix,
  y: Matrix,
  absTolerance = 1e-9,
  relTolerance = 1e-9
): boolean {
  if (
    x.rows !== y.rows ||
    x.cols !== y.cols ||
    x.data.length !== y.data.length
  ) {
    return false;
  }

  for (let i = 0; i < x.data.length; i++) {
    const a = x.data[i];
    const b = y.data[i];

    if (!Number.isFinite(a) || !Number.isFinite(b)) {
      return false;
    }

    const diff = Math.abs(a - b);
    const scale = Math.max(Math.abs(a), Math.abs(b));

    if (diff > absTolerance + relTolerance * scale) {
      return false;
    }
  }

  return true;
}

const benchReference = multiplyNaive(benchA, benchB);

for (const tile of [1, 8, 16, 24, 32, 48, 64, 257]) {
  const actual = multiplyTiled(benchA, benchB, tile);
  if (!matricesClose(benchReference, actual)) {
    throw new Error("Tiling produced results outside tolerance");
  }
}
```

`matricesClose` rejects `NaN`/`Infinity` and applies combined absolute/relative tolerance. `1e-9` suits this small test matrix, not every scientific problem. For huge, ill-conditioned, or multi-step computations, choose dedicated numerical stability criteria.

### 24.4. Collecting More Reliable Measurements

- Run multiple trials and report **median and spread**, not one elapsed time.
- Alternate variant order to reduce cache/JIT ordering bias.
- Test matrices fitting inside cache, near cache boundaries, and exceeding LLC.
- Test dimensions **not divisible** by tile size.
- Separate input setup, layout conversion, tile packing, kernel, and output allocation timings where needed.
- Use a profiler to check whether bottlenecks sit in CPU, cache misses, memory bandwidth, or GC.
- Keep output validation outside timed loops or use proper checksums.
- Ensure the machine is not overloaded or thermally throttling; record runtime and hardware details.

### 24.5. Which Counter Answers Which Question?

| Metric | Interpretation | Caveat |
| --- | --- | --- |
| Wall-clock time | How long does the user actually wait? | Affected by OS scheduling and GC |
| Throughput | Elements/tasks processed per second | Variants must perform identical work |
| L1/L2/LLC misses | Data missing in the measured cache tier | L1 miss does not equal DRAM access |
| DRAM read/write bytes | External memory traffic if supported by hardware | Do not compute as L1 misses × 64 |
| Instructions/cycles | Execution cost | Influenced by branching and JIT |
| Cache-to-cache traffic | Suggests coherence/false sharing cost | Inspect worker placement and workload |
| Page/TLB events | Address translation pressure | Distinct from data cache misses |
| Allocation/GC | Temporary buffer/runtime overhead | Tiling with extra buffers can raise GC pressure |

## 25. Common Mistakes

**"Breaking data into chunks is guaranteed to be faster."** No. For a single well-ordered pass, chunking may save zero loads and merely add overhead.

**"A tile smaller than nominal cache size definitely fits in cache."** No. Working set also includes metadata, stack, other tiles, associativity conflicts, competing workloads, and prefetched lines.

**"Pick tile size by taking the square root of cache size for every algorithm."** No. Matrix multiplication has A/B/C; stencils have halos; columnar scans have different strides; element sizes and buffer counts vary.

**"Tile size equal to SIMD width is optimal."** No. SIMD width, register count, reuse factor, and cache capacity are separate constraints.

**"Every cache miss equals one DRAM read."** No. An L1 miss may be satisfied by L2/LLC or another core's cache.

**"Tiled matrix multiplication lowers complexity from \(O(N^3)\) to \(O(N^2)\)."** False. Standard matrix multiplication still performs \(O(N^3)\) multiply-adds; tiling changes access order and reuse.

**"Halos are redundant and can be dropped."** No. Halos hold neighbor data required to compute tile-border cells accurately. Dropping halos or reading the wrong time step breaks stencil correctness.

**"Independent tile reads/writes are enough for safe parallelism."** You must also prove disjoint write ownership, no unintended mutable aliases, proper synchronization, and preserved business order.

**"Two tiles with disjoint indices cannot false share."** Not necessarily. Separate write ranges can still sit on the same cache line.

**"A faster tiled microbenchmark makes the whole product faster."** Not necessarily. Total time may be dominated by I/O, layout conversions, validation, network, or other stages. Measure end-to-end.

**"Changing loop order never changes results."** It can alter floating-point rounding or change algorithm semantics when update dependencies exist.

**"Cache-oblivious algorithms need no benchmarking."** False. Base kernels, stack overhead, layout, and hardware still determine actual speed.

## 26. Blocking/Tiling Design Checklist

| Area | Questions to verify |
| --- | --- |
| **Workload** | Which data does the operation read/write, and which elements are reused repeatedly? |
| **Working set** | Which buffers, metadata, halos, and outputs are active within one tile? |
| **Budget** | Is the tile small enough for the target cache tier while leaving room for other data? |
| **Layout** | Do AoS/SoA/AoSoA, row-major/column-major, and stride fit the loop order? |
| **Cache lines/TLB** | Are accesses contiguous, splitting lines, spanning many pages, or thrashing cache sets? |
| **Tile dimensions** | Did you test multiple sizes, rectangular tiles, partial edge tiles, and varied workloads? |
| **Temporary memory** | Are you packing/converting or creating unintended buffers/objects? |
| **Precision** | Does changing evaluation order keep floating-point results within tolerance? |
| **Dependencies** | Are there Jacobi/Gauss–Seidel constraints or business ordering rules to preserve? |
| **Ownership** | Who writes each tile, who reads inputs, and can mutations corrupt snapshots? |
| **Parallelism** | Are write ranges disjoint and free of false sharing? Are results synchronized before publish? |
| **Benchmarking** | Did you verify output correctness, run multiple trials, and collect end-to-end metrics? |

A small program with tiny datasets or cold paths may **not need** these techniques at all. Extra complexity pays off only when targets are clear and measurements prove the gain.

## 27. Practice Exercises

### Exercise 1: Estimating Matrix Working Set

Given three \(T\times T\) square tiles of 8-byte `float64` values:

**Task:** calculate payload working set for \(T=16\), \(T=32\), and \(T=64\). With a modeled data budget of 24 KiB, which sizes satisfy it?

**Hint:** \(W=3T^2\times8\). Results are 6 KiB, 24 KiB, and 96 KiB respectively; \(T=16\) and \(T=32\) satisfy the modeled budget.

### Exercise 2: Handling Partial Edge Tiles

A matrix has 70 rows and 50 columns. Choose tile size 32 along both dimensions.

**Task:** how many output tiles are there, and what are the dimensions of the edge tiles?

**Hint:** along rows: 32, 32, 6; along columns: 32, 18. That gives \(3\times2=6\) output tiles. Each loop uses `Math.min` to handle actual bounds.

### Exercise 3: Changing Matrix Multiplication Loop Order

For row-major matrices, compare `i,j,k` against `i,k,j` traversal.

**Task:** determine the stride when accessing `B[k,j]` in the inner loop of each variant, and explain the locality effect. State why floating-point outputs must be verified.

**Hint:** in `i,j,k`, incrementing `k` jumps `B` by `N` elements. In `i,k,j`, incrementing `j` walks `B` along contiguous columns within a row. Accumulation and rounding can differ.

### Exercise 4: Computing Stencil Halo Size

A 40×40 output tile uses a stencil of radius 2 in both row and column directions.

**Task:** compute maximum input dimensions with halo, input-to-output cell ratio, and input payload if using `float32`.

**Hint:** input is \(44\times44=1936\) cells; output is 1600 cells; ratio \(1936/1600=1.21\). Input payload alone is \(1936\times4=7744\) bytes.

### Exercise 5: Jacobi vs. Gauss–Seidel

Two grid updates both compute neighbor averages. Version A reads old input and writes new output; Version B overwrites input in place and reads newly written values at already-visited positions.

**Task:** explain why changing tile order has different consequences between the two, and state which suits independent parallel workers over output tiles.

**Hint:** A is Jacobi-style using a stable input snapshot. B has Gauss–Seidel update dependencies; you cannot arbitrarily run independent tiles.

### Exercise 6: Should You Tile Without Reuse?

A function traverses an array of 100 million numbers, multiplies each by 2, and writes to an output buffer.

**Task:** advise whether to tile for cache alone, and name at least two other reasons chunking might still be useful.

**Hint:** a single sequential stream already has good locality; tiling does not reduce required bytes. Chunking can support work distribution, bounding scratch memory, or reporting progress.

### Exercise 7: Choosing Layout for ECS

A `MovementSystem` needs only `positionX` and `velocityX` for 500,000 entities per frame, while display names and audit histories are read rarely.

**Task:** propose a hot-field layout/chunk design, and calculate the hot working set for 4,096 entities using `float32`, excluding IDs and metadata.

**Hint:** with two SoA columns, hot payload is \(4096\times2\times4=32768\) bytes = 32 KiB. An AoS layout holding cold fields would have a larger footprint.

### Exercise 8: Parallelizing Output Tiles

Two workers are assigned two distinct `C` tiles sitting side by side in the same row of a `float64` matrix.

**Task:** distinguish data race from false sharing, and propose a work-splitting change to reduce cache-line contention.

**Hint:** assigning each cell to one worker avoids logical write races, yet adjacent tiles can share a cache line at the seam. Splitting by row bands or aligning boundaries and measuring can help.

### Exercise 9: Benchmarking Across Cache Levels

A tiled optimization runs faster on 128×128 matrices yet slower on 1024×1024 matrices.

**Task:** list plausible hypotheses and how to test them rather than dismissing tiling outright.

**Hint:** tile size may be too small/large, and loop overhead, working set, cache set conflicts, JIT behavior, layout, and peak memory shift with scale. Test multiple tile sizes and use profilers/counters where available.

### Exercise 10: Checking Temporary Data Costs

An image pipeline has three steps, each allocating a new full-size array. You want to fuse them per tile to cut allocations.

**Task:** state the conditions for valid fusion, how to compute halos across two consecutive neighborhood filters, and a verification strategy.

**Hint:** two radius-1 filters can require an effective radius-2 halo if run inside one tile. Ensure valid input snapshots and avoid reading incomplete values from neighbor tiles. Compare outputs against the original pipeline.

### Exercise 11: Rectangular Tiles

A matrix multiplication step uses `float32` and tile dimensions \(T_M=32\), \(T_N=64\), \(T_K=16\).

**Task:** calculate total A/B/C tile payload under \(4(T_MT_K+T_KT_N+T_MT_N)\), and state whether it fits under a 32 KiB budget.

**Hint:** \(32\times16=512\), \(16\times64=1024\), \(32\times64=2048\) elements; total 3584 elements × 4 = 14,336 bytes, ~14 KiB. Excludes metadata, packing, and other objects.

### Exercise 12: Multi-CPU System Choices

A system has multiple workers across NUMA sockets, with each worker processing tiles of a large dataset.

**Task:** beyond cache size, list at least four facts to gather before choosing tile size and work distribution.

**Hint:** memory allocation placement, thread count, shared caches, NUMA bandwidth, thread affinity, page size, load balance, false sharing, and inter-tile communication frequency.

## 28. Takeaways

**Partitioning data into blocks fitting the working set** organizes computation so values needed during a processing phase can stay in memory tiers close to the CPU and be **reused repeatedly before moving on**. The aim is not the smallest possible tile, but choosing a **unit of work that cuts unnecessary memory traffic while preserving exact results**.

Core principles:

- **Start from reuse:** matrix multiplication and stencils exhibit clear reuse; a simple sequential scan may not benefit from tiling.
- **Estimate the full working set:** inputs, outputs, temporary buffers, halos, record strides, indices, and metadata all matter.
- **Size tiles against multiple constraints:** cache capacity, TLB, SIMD, worker count, halo overhead, numeric types, and problem scale.
- **Preserve correctness:** handle edge tiles, boundaries, identities, floating-point tolerances, data dependencies, and business order.
- **Maintain write ownership:** workers can read a shared snapshot, while every output region needs clear write and publication rules.
- **Measure by workload:** wall-clock time, throughput, actual bytes transferred, cache/TLB events, and allocation costs confirm whether an optimization helps.

That is the spirit of **DATA_ORIENTED_PROGRAMMING**: make data, contracts, and operations explicit; confine mutation to owned regions; and choose layouts and execution orders from **actual access patterns**. A well-chosen tile turns repeated memory reloads into computations executed while data stays hot — provided the algorithm has real reuse and the design is verified correct.
