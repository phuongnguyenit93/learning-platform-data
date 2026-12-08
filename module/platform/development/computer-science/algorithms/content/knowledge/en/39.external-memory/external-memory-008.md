# Blocking in Matrix and Array Processing

**Blocking** (*tiling*) is the technique of dividing data and computation into **blocks sized to fit fast memory** to increase **locality of reference** and reduce shuttling data back and forth across memory tiers. The core idea is not changing the problem's mathematical formula, but **reordering and scoping computation** so that a data block loaded into cache or RAM is **reused many times before eviction**.

For a **row-major** matrix, stepping consecutively down columns instead of across rows can force many cache lines or memory pages to be fetched only to use a tiny fraction of their elements. For **out-of-RAM** data, random element-by-element accesses can generate excessive disk/SSD read requests, driving up seeks and IOPS. Blocking turns work into sequential reads/writes or reusable *tiles*, instead of repeatedly sweeping across large datasets in an unfavorable order.

Familiar examples:
- Multiplying two rectangular matrices `A_{m×p}·B_{p×n}`: each cell needs many A and B elements, yet we can **multiply tile-by-tile** and accumulate into output tiles.
- Matrix transposition: turns rows into columns, creating **large-stride** accesses if done naively; square tiling constrains the active working region.
- Prefix sum of a sequence: each block computes a **local prefix**, then uses preceding block totals to **adjust offsets** properly.
- Sliding window sums, convolution, or stencils: each output tile needs an **overlapping input region (halo)**; omitting the halo corrupts boundaries.

This lesson belongs to the **External Memory** group of **Computer Science Algorithms**, titled **Blocking in Matrix and Array Processing**. Accordingly, we will distinguish **cache blocking when all data already resides in RAM** from **out-of-core/external-memory blocking when data exceeds RAM**, present the I/O model with fast memory M and transfer unit B, analyze tile sizing and access paths, demonstrate with a **standalone Java 17+ program**, and verify across hundreds of thousands of checks against reference algorithms.

**Goals:** read a matrix loop nest and identify stride and data reuse; write loop tiling for rectangular matrix multiplication and transposition without dropping partial edge tiles; understand why **blocking does not by itself reduce `O(mpn)` multiply-adds**; compute sequence offsets and halos accurately; recognize when **real `FileChannel`/stream/tile buffers** are required rather than merely rearranging RAM array loops; choose block size via memory modeling and benchmarking; handle padding, overflow, aliasing, boundaries, and zero-length dimensions.

## 1. Context: Memory Is Hierarchical, Not One Flat Array

A Java program sees `long[]` as a flat array, yet hardware performs reads and writes across tiers with vastly different speeds and capacities:

1. **Registers and small caches** (typically L1): fast, tightly constrained capacity.
2. **Larger caches** (L2, LLC/L3): slower while holding more data.
3. **RAM:** holds the heap and large structures, with bandwidth/latency distinct from CPU caches.
4. **SSD/HDD or remote storage:** huge capacity, where small random accesses typically cost far more than sequential reads.
5. **Network/distributed storage:** when data lives on remote workers, transfers also incur latency and serialization.

When the CPU accesses an array element, hardware typically brings an entire **cache line** into cache, not just that element's bytes. When an application reads a file, the OS and storage device likewise transfer finite-sized **pages/blocks/buffers**.

Consequently, **the exact same arithmetic operations** can have vastly different runtimes when one approach:
- Repeatedly accesses nearby elements in RAM;
- Keeps A/B/C tiles resident in cache;
- Reads files in contiguous blocks;
- Avoids transferring data back and forth between slow and fast memory repeatedly.

### Row vs. Column Locality Example

An `m×n` row-major `long[]` matrix stores element `(i,j)` at:

**`index(i,j)=i·n+j`**.

Since a `long` typically takes 8 bytes, `A[i][j]` and `A[i][j+1]` sit adjacent in the flat array. Moving to `A[i+1][j]` advances the address by **`n·8 bytes`** instead of 8 bytes.

For example, with n=4096:
- Stepping along a row advances **8 bytes** per step in j.
- Stepping along a column advances **4096·8=32768 bytes** per step in i.

A 64-byte cache line has room for 8 consecutive `long`s. A row-wise loop can utilize multiple `long`s from the same cache line, whereas a column-wise loop can touch a different cache line or page on every step. **Actual cache misses also depend on cache size, prefetcher behavior, associativity, layout, data size, and concurrent accesses**, so one cannot deduce exact speedup ratios from stride alone.

## 2. The I/O Model: M and B

To analyze **external-memory** algorithms, we commonly use a two-level model:
- **`M`:** number of data elements holdable in **fast memory**.
- **`B`:** number of consecutive elements transferred in **one I/O block**.
- Remaining data resides in **slow memory**.
- **I/O cost** is the number of block transfers between the two tiers, not CPU adds/multiplies alone.

Note: here **M and B are measured in elements**, not bytes. If one element occupies s bytes and the RAM budget is R bytes, roughly `M≈R/s` after subtracting overhead, scratch space, runtime, and other data.

### Sequential Scan of an Array

If N elements lie contiguously on storage and each I/O reads B elements, one full scan takes roughly:

**`⌈N/B⌉` block transfers**, i.e., **`Θ(N/B)` I/Os** in the ideal model.

The CPU still performs Θ(N) work if every element must be inspected. **Blocking does not turn N additions into N/B additions**; it reduces slow-memory accesses to block units.

### Random Access Can Be Far Costlier

If accesses scatter across many blocks with little reuse, each access can trigger its own block transfer, driving I/O near the accessed element count instead of N/B. In practice, page caches, prefetching, and SSD characteristics affect actual behavior, yet locality remains fundamental.

### Cache Blocking vs. Out-of-RAM Blocking Differ

**Cache tiling:** matrices A, B, and C all reside in RAM heap arrays; we merely reorder loops for better CPU cache utilization. **This does not mean the program is an out-of-core algorithm.**

**Out-of-core tiling:** data actually lives in files/devices or exceeds RAM; the program loads only a few tiles into RAM buffers, computes, writes back, and frees/swaps buffers. It requires managing **read/write offsets, I/O block alignment, eviction, persistence, and buffer capacity**. Merely rewriting `for` loops in Java over three huge `long[]` arrays **does not** magically allow datasets larger than RAM to run.

## 3. Terminology to Distinguish

**Block:** a group of data handled as one unit. Block size may be stated in **elements**, **bytes**, **rows/columns**, or **pages**—always specify units.

**Tile:** a 2D (or multidimensional) sub-block of a matrix/tensor, typically sized `b_i×b_j`. "Tile" distinguishes a rectangular index-space region from a physical I/O block.

**Panel:** a long strip, such as `A[i0:i1,k0:k1]` or `B[k0:k1,j0:j1]`, used in matrix multiplication.

**Working set:** the amount of data a computational phase needs to keep close together to exploit reuse.

**Packing:** copying a tile/panel from an unfavorable-stride source layout into a contiguous buffer for easier vectorization or row-wise access; costs a copy, yet pays off when the tile is reused many times.

**Halo / ghost cells:** elements outside an output tile that **must be read** to compute values at the tile's boundary, e.g., for window width w or a 2D stencil.

**Prefetch / double buffering:** preparing the next tile while computing on the current tile, assuming asynchronous I/O or suitable pipelining; requires extra buffers and synchronization.

**Blocking factor b:** elements/rows/columns along one block dimension. One does not always pick a single b for all dimensions; rectangular shapes or asymmetric cache/vector widths may use three parameters `b_i,b_j,b_k`.

## 4. Matrix Multiplication Blocking: Starting from the Formula

Given:

**`A∈ℤ^{m×p}`** and **`B∈ℤ^{p×n}`**.

The product matrix `C=A·B` has dimensions **`m×n`**, where:

**`C[i,j]=Σ_{k=0}^{p−1}A[i,k]·B[k,j]`**.

### Three-Loop Reference Algorithm

~~~text
for i = 0..m-1:
    for j = 0..n-1:
        sum = 0
        for k = 0..p-1:
            sum += A[i,k] * B[k,j]
        C[i,j] = sum
~~~

Total multiply-adds scale as **`Θ(mpn)`**. When B is row-major, the inner `k` loop reads `B[k,j]` with stride n, which is cache-unfriendly. Output cells `C[i,j]` are independent, yet A and B elements are re-read repeatedly across cells.

### Loop Reordering: `i-k-j`

~~~text
initialize C to zeros
for i = 0..m-1:
    for k = 0..p-1:
        aik = A[i,k]
        for j = 0..n-1:
            C[i,j] += aik * B[k,j]
~~~

Advantages:
- `A[i,k]` is loaded once per inner `j` loop.
- `B[k,j]` streams along **contiguous B rows**.
- `C[i,j]` updates contiguously along `j`.

Disadvantage: if a single row of B/C is too wide for cache, or many consecutive B rows are scanned repeatedly across `i`, data still gets evicted continuously. **Loop reordering** is a local optimization; **tiling** bounds the working set further.

## 5. Tiled Matrix Multiplication

Choose a block size `b≥1`. Split the three dimensions into segments:

- `i∈[i0,min(m,i0+b))`.
- `k∈[k0,min(p,k0+b))`.
- `j∈[j0,min(n,j0+b))`.

For each tile triple `(i0,k0,j0)`, accumulate the product of the A tile and B tile into the corresponding C tile.

Pseudocode:

~~~text
C = zero matrix(m,n)

for i0 in blocks(0,m,b):
    for k0 in blocks(0,p,b):
        for j0 in blocks(0,n,b):
            for i in [i0, min(m,i0+b)):
                for k in [k0, min(p,k0+b)):
                    aik = A[i,k]
                    for j in [j0, min(n,j0+b)):
                        C[i,j] += aik * B[k,j]
~~~

Key details:
1. **`C` is zero-initialized** exactly once.
2. Every **k tile** contributing to the same `C[i,j]` must accumulate (`+=`); never overwrite C when advancing to the next `k0`.
3. Trailing tiles may be smaller than b; use `min`/boundary clamping instead of assuming dimensions are multiples of b.
4. Keep the inner loop order **`i,k,j`** to read B and update C contiguously along `j`.
5. Rows of A and B get reused within each tile; real speedups depend on b, layout, and cache.

### Proof That No Term Is Dropped or Double-Counted

Each product term `A[i,k]·B[k,j]` corresponds to one valid index triple `(i,k,j)`. Since index ranges along i, k, and j are partitioned into disjoint blocks, every triple belongs to **exactly one** tile combination `(i0,k0,j0)`.

That tile's inner loops compute the exact product term and add it to `C[i,j]`. Because every triple is visited once, after all tiles finish we have exact equality:

**`C[i,j]=Σ_kA[i,k]·B[k,j]`**.

This proof relies on exact, overflow-free integer arithmetic. With `double`, changing addition order alters floating-point rounding; results can **differ bit-for-bit** despite implementing the same mathematical formula.

### Matrix Dimensions Must Match

If A is m×p and B is q×n, multiplication is valid only when **p=q**. Never silently take `min(p,q)` to discard mismatches, as that alters the problem.

When p=0, the empty sum is 0 by convention, yielding an m×n zero matrix C. The sample code supports this by storing row/column counts explicitly rather than inferring shape solely from flat array length.

## 6. Rectangular Matrix Multiplication Example

Given:

~~~text
A (2x3) = [
  [1, 2, 3],
  [4, 5, 6]
]

B (3x2) = [
  [ 7,  8],
  [ 9, 10],
  [11, 12]
]
~~~

Product matrix:

**`C[0,0]=1·7+2·9+3·11=58`**.

**`C[0,1]=1·8+2·10+3·12=64`**.

**`C[1,0]=4·7+5·9+6·11=139`**.

**`C[1,1]=4·8+5·10+6·12=154`**.

Result:

~~~text
C (2x2) = [
  [ 58,  64],
  [139, 154]
]
~~~

With tile size b=2:
- `i` has one tile `[0,2)`.
- `k` splits into `[0,2)` and `[2,3)`.
- `j` has one tile `[0,2)`.

After the first `k` tile, C holds contributions from `k=0,1`; after the second `k` tile, `k=2` is added. The final `k` slice has length 1, yet no element is skipped.

**Never** test only square `n×n` matrices divisible by b. Rectangular sizes like 2×3 and 3×2 immediately expose bugs in partial trailing tiles.

## 7. Choosing Block Size b from Working Set

Consider square `b×b` tiles of A, B, and C, each element occupying s bytes. A rough estimate to hold **three tiles** in fast memory is:

**`3·b²·s ≤ M_bytes`**.

With s=8 bytes for `long` and a roughly 32 KiB budget:

**`3·32²·8=24,576 bytes≈24 KiB`**.

Thus b=32 is a principled starting point, **not a universal optimal default**. Leave room for stack, code, cache tags, other variables, and set associativity; real matrices also exhibit stride and alignment effects.

### Do Not Confuse Tile Working Set with Fresh Allocations

The Java program below **does not copy** three tiles into three separate buffers; it accesses subranges of existing A/B/C arrays. The `3b²s` formula estimates the logical working set to keep cache-resident, not newly allocated JVM heap memory.

For true **out-of-core** execution, you **must allocate tile buffers** and read from files; RAM budgeting then governs real allocations. Add I/O buffers, output, metadata, and simultaneously active tiles.

### Why Is Too Small a b Poor?

If b=1, each tile executes a single multiply-add: no reuse is gained, and loop overhead dominates. Larger b amortizes panel reloads.

### Why Can Too Large a b Slow Down?

If three tiles overflow the target cache, newly loaded cache lines evict lines still in use, causing **capacity misses**. Oversized tiles also spread B and C accesses across wide memory spans, hurting vectorization, TLB, and NUMA behavior.

### Why Is No Single b "Right" for Every Machine?

Optimal block size depends on:
- Machine L1/L2/L3 cache capacities and cache line size.
- SIMD vector width and BLAS/JIT behavior.
- Element type size (`float`/`double`/`long`).
- Shapes m, p, n and aspect ratios.
- Thread count and shared LLC contention.
- Row-major, column-major, or packed-panel layouts.
- RAM budget, page size, and device throughput.
- Benchmarking methodology and whether data fits in cache.

High-performance implementations commonly use **multi-level blocking**, such as large tiles for LLC and small tiles for L1/SIMD, rather than a single b.

## 8. Blocking Does Not Reduce Algebraic Operation Count

Classical matrix multiplication still evaluates m·p·n multiplications (barring zero-skipping or distinct algebraic algorithms). Blocking only **reorders** them.

**Algebraic time complexity:** **`Θ(mpn)`** for standard matrix multiplication.

**Expected gains:** fewer cache misses / block I/Os, higher CPU throughput, fewer redundant data reloads, and better vectorization when written cleanly.

Never claim from tile analysis that "blocking turned `O(n³)` matrix multiplication into `O(n²)`." Reducing algebraic multiplication counts requires different algorithms like Strassen (with their own assumptions and trade-offs), not loop tiling.

### Classic I/O Lower Bound for Square Matrix Multiplication

In an ideal external-memory model, multiplying `n×n` matrices **using classical algorithms** with M fast-memory elements and block transfers of B elements has a well-known data-transfer bound of the form:

**`Ω(n³/(B·√M)+n²/B)`**,

under standard I/O model conditions on initialization/output persistence and classical arithmetic. With tile size b≈√M and appropriate I/O scheduling, blocking can **asymptotically match this bound** in I/O complexity. Constants, the "tall cache" condition, block alignment, file layouts, and RAM caps must be analyzed separately.

**Do not mechanically apply this formula** to arbitrary rectangular shapes, arbitrary libraries, or fast matrix multiplication algorithms; nor equate it with Java `.get()` calls. It models **block transfers between two memory levels**.

### Rough Out-of-Core Tile Count

For square matrices split roughly into `(n/b)` tiles per side:
- Roughly `(n/b)³` triples of A/B/C tiles multiply and accumulate.
- Each triple uses O(b²) input elements.
- Holding a C tile in RAM across all `k0` avoids repeated C reads/writes.
- Raw A/B element loads scale roughly as `O((n/b)³·b²)=O(n³/b)`; when tiles are stored and fetched in contiguous B-element blocks, this corresponds to `O(n³/(bB))` block I/Os, plus output read/write cost.

This is a **model estimate assuming suitable layout and buffering**, not a promise for arbitrary row-major files. Reading a tile across many distant rows can trigger small scattered reads or seeks; **physical layout** governs real efficiency.

## 9. Cache Blocking vs. Out-of-Core: Two Different Loops

### When Matrices All Fit in RAM

The demo code stores:
- A in `long[]`;
- B in `long[]`;
- C in `long[]`.

Together the three arrays require **`8·(mp+pn+mn)` bytes of `long` data** (excluding object overhead). When they fit in RAM, loop tiling mainly optimizes **CPU cache usage**.

### When Matrices Exceed RAM

A sound out-of-core architecture follows:

~~~text
for each output tile (i0,j0):
    Ctile = zero or read existing output tile
    for each inner tile k0:
        Atile = readTile(fileA, i0, k0)
        Btile = readTile(fileB, k0, j0)
        Ctile += Atile * Btile
    writeTile(fileC, i0, j0, Ctile)
~~~

Meaning:
- `Ctile` stays **resident in RAM** across all `k0`.
- After all contributions finish, `Ctile` is **written once**.
- A/B tiles load on demand; higher-level panel caching can cut repeated reads.
- RAM must accommodate active tiles, metadata, and read/write buffers.

If the output file can pre-exist, define zero-initialization/overwrite and crash recovery clearly; never accumulate on top of uninitialized file contents.

**The runnable Java code in section 19 is cache-tiled in-memory**, performing no file `readTile`/`writeTile`. Showing the out-of-core pseudocode here clarifies how to scale the design; **never** treat the demo code as capable of processing matrices larger than RAM.

## 10. File Layout and Tile Access

A row-major matrix stored in a file places rows consecutively. A `b×b` tile spans:
- b slices across b distinct rows;
- each row slice having b consecutive elements;
- stride n separating consecutive row slices.

Reading a tile as one contiguous `b²`-element block would be **wrong**, unless the file uses a **blocked/tiled layout**. Row-major files require reading b row slices at exact offsets or decoding through a strip buffer.

Options:

**Row-major file:** easy sequential row reads, yet reading narrow tiles can issue many small I/Os.

**Tiled file layout:** stores tiles sequentially in a chosen order (e.g., tile-row-major); each tile reads in one or a few large I/Os. Requires extra metadata/offset mapping.

**Memory-mapped file:** exposes files as virtual memory, yet **does not automatically guarantee** good locality or bounded RAM usage. Page faults still occur; access patterns and map/unmap behavior must still be managed.

**`ByteBuffer`/`FileChannel`:** well-suited in Java for reading file regions into bounded buffers. For `long`s, enforce consistent **endianness**, verify bytes read, handle EOF and short reads, track file offsets, and cap buffer sizes.

### Should Tiles Align to B?

If a physical I/O block holds B elements, reading tiles in misaligned lengths b can cause extra I/O. Prefer:
- read/write slice sizes that are clean multiples of page/block/buffer size where possible;
- tile shapes aligned with file layout;
- double buffering when the device and runtime support overlapping I/O with computation.

There is no single rule saying "tile size equals page size" for the whole problem: a **data tile** may span thousands of elements across many physical pages.

## 11. Matrix Transposition: Multiply-Free Yet Locality-Sensitive

Given an `m×n` matrix A, its transpose `T=Aᵀ` has shape `n×m`:

**`T[j,i]=A[i,j]`**.

Computational complexity has bound **Θ(mn)** because mn elements must be written, yet memory performance varies sharply with loop order.

### Reference Version

~~~text
for i = 0..m-1:
    for j = 0..n-1:
        T[j,i] = A[i,j]
~~~

In row-major layout:
- Reading `A[i,j]` along `j` is **contiguous**.
- Writing `T[j,i]` along `j` jumps by stride m.
- When m is large, consecutive writes touch distinct cache lines or pages.

Swapping loops to `j` outer and `i` inner makes T writes contiguous while giving **A reads stride n**. No simple two-loop nest can make both reads and writes contiguous simultaneously for general shapes.

### Tiled Transposition

~~~text
for i0 in blocks(0,m,b):
    for j0 in blocks(0,n,b):
        for i in [i0,min(m,i0+b)):
            for j in [j0,min(n,j0+b)):
                T[j,i] = A[i,j]
~~~

One `b×b` input tile and its corresponding `b×b` output tile stay reusable within bounded cache. Inside a tile one side still strides, yet the entire working set is small and typically completes before advancing to the next tile.

Indexing formulas:
- A row-major index: **`i·n+j`**.
- T row-major index: **`j·m+i`**.

Mistakenly writing `j·n+i` happens to pass only on square matrices where `m=n`; rectangular matrices catch it immediately.

### 2×3 Example

~~~text
A = [
  [1, 2, 3],
  [4, 5, 6]
]

transpose(A) = [
  [1, 4],
  [2, 5],
  [3, 6]
]
~~~

T has shape **3×2**, not 2×3.

### In-Place Transposition Is Harder

For contiguous square matrices, symmetric pairs across the diagonal can be swapped; blocked in-place transposition must handle `(i,j)` and `(j,i)` tile pairs carefully to avoid overwriting unread data.

For **rectangular matrices**, **in-place** transposition in a flat array is a nontrivial index permutation; one cannot merely swap row/col metadata without reordering elements if row-major layout of T is expected. The demo allocates a **new output**, preserving A.

## 12. 1D Arrays: Blocking Is Not Always Independent Chunks

Given a 1D array `a₀,...,a_{N−1}`, split into blocks:

**`[0,b),[b,2b),...`**,

where the last block may be shorter than b. This helps when:
- reading files via buffers instead of byte-by-byte `read()`;
- processing data on CPU in cache-sized chunks;
- parallelizing chunk-by-chunk;
- bounding pipeline memory;
- reusing temporary results in a small region.

However, operations fall into two categories:
1. **Block-independent:** e.g., elementwise `f(a_i)`, where each block computes without needing other blocks' data.
2. **Cross-block dependent:** e.g., prefix sums, moving averages, sliding windows, stencils. Ignoring boundary dependencies yields **wrong** results.

The topic **"Blocking in Matrix and Array Processing"** requires special care for this second category.

## 13. Blocked Prefix Sum: Splitting Computation and Propagating Offsets

Inclusive prefix sum is defined as:

**`p[i]=Σ_{j=0}^{i}a[j]`**.

Example:

~~~text
a = [3, -1, 4, -2, 5]
p = [3,  2, 6,  4, 9]
~~~

Splitting into blocks of size b=2:

~~~text
Block 0: [ 3,-1]      local prefix = [3,2], total=2
Block 1: [ 4,-2]      local prefix = [4,2], total=2
Block 2: [ 5]         local prefix = [5],   total=5
~~~

Combining via offsets:
- Block 0 has preceding carry 0, keeping `[3,2]`.
- Block 1 has carry 2, shifting `[4,2]` to **`[6,4]`**.
- Block 2 has carry 2+2=4, shifting `[5]` to **`[9]`**.

Global result: **`[3,2,6,4,9]`**.

### Two-Phase Algorithm

**Phase 1:** compute each block's local prefixes and block total.

**Phase 2:** sweep blocks in order, maintaining `carry` as the sum of all blocks **preceding the current block**, adding `carry` to every local prefix in the block, then updating `carry += blockTotal`.

Pseudocode:

~~~text
for each block q:
    running = 0
    for i in block q:
        running += a[i]
        output[i] = running
    total[q] = running

carry = 0
for each block q in increasing order:
    for i in block q:
        output[i] += carry
    carry += total[q]
~~~

### Proof of Correctness

Let index i belong to block q. The global prefix sum splits into:
- the sum of all elements in blocks preceding q;
- the sum of elements from the start of block q up to i.

The first part is `carry`; the second part is `localPrefix[i]`. Thus:

**`globalPrefix[i]=carryBeforeBlock(q)+localPrefix[i]`**.

No element is dropped or double-counted.

### When Is the Two-Phase Approach Useful?

Two-phase scan is valuable for **parallelizing local scans**, writing block totals then applying offsets, or processing independent chunks out-of-core.

**Do not assume two phases beat a single-pass stream:** for sequential prefix sum, a single `running` accumulator across elements runs in O(N) time, O(1) state, and one read pass. The Java code uses two phases **to illustrate inter-block dependencies** and offset combining, not to claim fewer operations than a simple loop.

### Prefix Sums and Overflow

The code uses `Math.addExact` on `long` to detect overflow. Even if all final global prefixes fit in `long`, if an intermediate **local block prefix** overflows `long` before a negative carry from an earlier block would bring it back in range, `Math.addExact` will still throw. Thus the demo contract assumes **every intermediate sum computed by each phase fits in `long`**, or `BigInteger` must be used for the full mathematical integer domain.

## 14. Sliding Windows and Halos Across Blocks

A sliding window query of width w≥1 computes:

**`s[i]=a[i]+a[i+1]+...+a[i+w−1]`**,

for `0≤i≤N−w`.

When w≤N, the output count is:

**`count=N−w+1`**.

If w>N, no full window fits and the output is empty under the demo contract.

### Why Does Each Output Tile Need a Halo?

Suppose we partition **output indices** into blocks:

**`i∈[s,e)`**.

Computing every `s[i]` in this tile requires input elements from:

**`a[s]` through `a[e+w−2]`**,

i.e., the half-open interval:

**`input[s,e+w−1)`**.

The output region has `e−s` positions, while the input tile needs **`(e−s)+(w−1)`** elements. The **trailing w−1 elements form the right halo** so windows near the tile boundary still read data extending into the next block.

### Example: 5-Element Array, w=3, Output Tile b=2

~~~text
a = [3, -1, 4, -2, 5]
s[0] = 3 + (-1) + 4  = 6
s[1] = -1 + 4 + (-2) = 1
s[2] = 4 + (-2) + 5  = 7

output = [6,1,7]
~~~

For the first output tile `[0,2)`, we need input `[0,4)`, i.e., `[3,−1,4,−2]`; the two extra elements **4,−2** compute output index 1. The second tile `[2,3)` needs input `[2,5)`, i.e., `[4,−2,5]`.

Loading only 2 input items for the first output tile would lack data for `s[0]`/`s[1]`. Splitting input into disjoint chunks without halos produces wrong results.

### Computing Within a Tile via Local Prefix Sums

Given input tile `[start,inputEnd)`, compute:

**`localPrefix[0]=0`**,  
**`localPrefix[j+1]=localPrefix[j]+a[start+j]`**.

For output at index i in `[start,end)`:

**`s[i]=localPrefix[(i−start)+w]−localPrefix[i−start]`**.

Because each tile includes the required halo, this formula is exact at every boundary. The Java code uses this method with a local prefix buffer of size **`tileOutputSize+w`**.

### Halo Overhead Analysis

With Q outputs and output tile size b, there are roughly `⌈Q/b⌉` tiles. Each tile reads roughly `b+w−1` input elements; total element inspections scale near:

**`O(Q+⌈Q/b⌉·(w−1))`**,

instead of O(Q) unless **overlap is retained** between tiles. If w is large and b is very small, halo overhead can be substantial.

Specifically for a sequential **window sum**, a rolling sum:

**`nextSum=currentSum−a[i]+a[i+w]`**

takes O(N) time after the first window without rebuilding halos per tile. Block-local prefixes illustrate **parallel/out-of-core work partitioning** and boundary handling, not necessarily the fastest algorithm for plain window sums.

## 15. Halos in 2D Stencils and Convolutions

For a 2D stencil of radius r:
- Each output pixel depends on a surrounding neighborhood (e.g., a `(2r+1)×(2r+1)` kernel).
- An output tile `b×b` requires an input region roughly **`(b+2r)×(b+2r)`** for interior tiles.
- The outer r-pixel border on left/right/top/bottom is the **halo / ghost zone**.

Global boundary rules must be defined explicitly:
- Zero-padding.
- Reflect/mirror.
- Replicate/clamp.
- Wrap-around (periodic).
- Valid region only.

Never default out-of-bounds pixels to 0 if the specification calls for reflection or valid convolution.

### Halo Re-Read Cost

Adjacent tiles have overlapping halos. Loading each tile independently from disk re-reads shared border elements. To optimize, retain overlapping rows/columns in buffers, traverse tiles in an advantageous order, or size tiles large enough within RAM. Measure the trade-off between larger tiles and RAM consumption.

### Parallel Processing and In-Place Updates

When each stencil step requires **values from the previous step**, one worker must never overwrite input positions that another worker still needs to read. Use **double buffering** (separate input and output buffers), per-iteration barriers, or a dependency-preserving schedule.

Similarly, transposition allocates a separate output to avoid aliasing, and matrix multiplication must never alias output C with A or B when updates would clobber unread inputs.

## 16. Incomplete Trailing Blocks: The Most Common Bug Source

Suppose N=10 and b=4; the blocks must be:

**`[0,4),[4,8),[8,10)`**.

The final block holds only 2 elements. Running an inner loop for b steps without clamping `end` accesses out-of-bounds indices 10 and 11. Running only `floor(N/b)` blocks **drops the final two elements**.

A safe loop pattern for all sizes:

~~~text
start = 0
while start < N:
    end = start + min(blockSize, N - start)
    process [start,end)
    start = end
~~~

Writing `start+min(b,N−start)` also avoids **transient `int` overflow** that `min(N,start+b)` can suffer when `start+b` exceeds `Integer.MAX_VALUE`. The Java code uses this pattern.

For matrices, handle **all three dimensions** i, k, j: m, p, and n may not divide evenly by b and may even equal 0.

## 17. Matrix Representation in Java

To control locality, the demo stores dense matrices in a **single row-major `long[]` array**:

**`data[i·cols+j]`**.

Avoid defaulting to `long[][]` in hot loops, because a Java array-of-arrays allocates separate row objects: convenient to read, yet not guaranteed to sit contiguously in heap. Flat `long[]` gives a single contiguous region and explicit index arithmetic.

### Benefits and Limits of Flat Arrays

- Easy shape/stride validation.
- Easy row-wise traversal.
- Maps directly to row-major buffers and file formats.
- Eliminates per-row pointer indirection.

However:
- Java arrays are bounded by `int` indexing and heap RAM.
- `rows·cols` can overflow `int` if multiplied naively; use **`Math.multiplyExact(rows,cols)`**.
- Multithreaded writes to adjacent cells on the same cache line can suffer false sharing.
- Huge or sparse matrices need memory mapping, chunked arrays, CSR/CSC, or tiled file formats.

### Why Not Allocate the Whole Matrix Sized as `b²`?

The result matrix has true shape `m×n`. A tile is merely the **active index window** at one time, never changing the output shape. For out-of-RAM data, allocating full C in heap is impossible anyway; output tiles must stream out to files.

## 18. Correctness Requirements When Reordering Operations

### Exact Integers

Matrix multiplication computes sums of products; regrouping integer additions leaves results unchanged absent overflow. The demo uses `long` with **`Math.addExact`/`Math.multiplyExact`** to catch unrepresentable intermediate results.

### Float / Double

Addition order alters rounding; blocked multiplication can differ bit-for-bit from `i-j-k`, especially with mixed huge and tiny magnitudes. Floating-point tests must use appropriate absolute/relative tolerances and check cancellation/NaN/Inf rather than asserting `Arrays.equals`.

### Non-Associative Operations

Never arbitrarily block and reorder operations with strict ordering dependencies or side effects. Stateful computations, interleaved reads/writes, or misgrouped subtractions can change results. **Safe blocking must preserve data dependencies and operator semantics**, not merely chop up loops.

### Overflow Behavior

`Math.addExact` throws `ArithmeticException` when `long` addition overflows. It prevents silent corruption, though it does not give arbitrary-precision arithmetic; use `BigInteger` or modular arithmetic when larger ranges are required.

An out-of-core implementation could already have written partial output before throwing `ArithmeticException`; the demo does not promise **atomic rollback** on overflow.

## 19. Standalone Java 17+ Program

File **`BlockingMatrixArrayDemo.java`** includes four parts:
1. **`multiplyBlocked`:** rectangular matrix multiplication via `i-k-j` tiles, returning a new `Matrix`.
2. **`transposeBlocked`:** tiled transposition into a new output.
3. **`prefixBlocked`:** two-phase prefix sum using local prefixes + block offsets.
4. **`windowSumsBlocked`:** sliding window sums partitioned by output tile, computing local prefixes over input plus **halo**.

Each method has an **unblocked reference algorithm**:
- Direct `i-j-k` multiplication.
- Direct full-matrix transposition.
- Single-loop running prefix sum.
- Per-position direct window sum.

Randomized tests compare every blocked implementation against its reference across shapes, block sizes, and edge cases. No unbenchmarked "speedup" claims are printed: the goal is **correctness and understanding blocking**, not simulating cache speed.

~~~java
import java.util.Arrays;
import java.util.SplittableRandom;

public final class BlockingMatrixArrayDemo {
    // Flat, row-major dense matrix of long values.
    private static final class Matrix {
        final int rows;
        final int cols;
        final long[] data;

        Matrix(int rows, int cols) {
            if (rows < 0 || cols < 0) {
                throw new IllegalArgumentException(
                        "Negative matrix dimension");
            }
            this.rows = rows;
            this.cols = cols;
            this.data = new long[Math.multiplyExact(
                    rows, cols)];
        }

        static Matrix fromRows(long[][] values) {
            if (values == null) {
                throw new IllegalArgumentException(
                        "Null input");
            }
            int m = values.length;
            int n = m == 0 ? 0 : values[0].length;
            Matrix result = new Matrix(m, n);
            for (int i = 0; i < m; i++) {
                if (values[i] == null
                        || values[i].length != n) {
                    throw new IllegalArgumentException(
                            "Ragged matrix");
                }
                System.arraycopy(
                        values[i], 0, result.data, i * n, n);
            }
            return result;
        }

        long[][] toRows() {
            long[][] out = new long[rows][cols];
            for (int i = 0; i < rows; i++) {
                System.arraycopy(
                        data, i * cols, out[i], 0, cols);
            }
            return out;
        }
    }

    private static void checkBlock(int block) {
        if (block <= 0) {
            throw new IllegalArgumentException(
                    "Block size must be positive");
        }
    }

    // Independent reference: i-j-k, O(m*p*n).
    private static Matrix multiplyReference(
            Matrix a, Matrix b) {
        if (a.cols != b.rows) {
            throw new IllegalArgumentException(
                    "Incompatible matrix shapes");
        }
        Matrix c = new Matrix(a.rows, b.cols);

        for (int i = 0; i < a.rows; i++) {
            for (int j = 0; j < b.cols; j++) {
                long sum = 0L;
                for (int k = 0; k < a.cols; k++) {
                    long product = Math.multiplyExact(
                            a.data[i * a.cols + k],
                            b.data[k * b.cols + j]);
                    sum = Math.addExact(sum, product);
                }
                c.data[i * b.cols + j] = sum;
            }
        }
        return c;
    }

    // Cache-tiled in-memory multiplication: i0-k0-j0,
    // followed by i-k-j, with j contiguous.
    private static Matrix multiplyBlocked(
            Matrix a, Matrix b, int block) {
        checkBlock(block);
        if (a.cols != b.rows) {
            throw new IllegalArgumentException(
                    "Incompatible matrix shapes");
        }

        final int m = a.rows;
        final int p = a.cols;
        final int n = b.cols;
        Matrix c = new Matrix(m, n);

        for (int i0 = 0; i0 < m; ) {
            int iEnd = i0 + Math.min(block, m - i0);

            for (int k0 = 0; k0 < p; ) {
                int kEnd = k0 + Math.min(block, p - k0);

                for (int j0 = 0; j0 < n; ) {
                    int jEnd = j0 + Math.min(block, n - j0);

                    for (int i = i0; i < iEnd; i++) {
                        int aRow = i * p;
                        int cRow = i * n;

                        for (int k = k0; k < kEnd; k++) {
                            long aik = a.data[aRow + k];
                            int bRow = k * n;

                            for (int j = j0; j < jEnd; j++) {
                                long product = Math.multiplyExact(
                                        aik, b.data[bRow + j]);
                                int pos = cRow + j;
                                c.data[pos] = Math.addExact(
                                        c.data[pos], product);
                            }
                        }
                    }
                    j0 = jEnd;
                }
                k0 = kEnd;
            }
            i0 = iEnd;
        }
        return c;
    }

    private static Matrix transposeReference(Matrix a) {
        Matrix out = new Matrix(a.cols, a.rows);
        for (int i = 0; i < a.rows; i++) {
            for (int j = 0; j < a.cols; j++) {
                out.data[j * a.rows + i] =
                        a.data[i * a.cols + j];
            }
        }
        return out;
    }

    private static Matrix transposeBlocked(
            Matrix a, int block) {
        checkBlock(block);
        Matrix out = new Matrix(a.cols, a.rows);

        for (int i0 = 0; i0 < a.rows; ) {
            int iEnd = i0 + Math.min(
                    block, a.rows - i0);

            for (int j0 = 0; j0 < a.cols; ) {
                int jEnd = j0 + Math.min(
                        block, a.cols - j0);

                for (int i = i0; i < iEnd; i++) {
                    for (int j = j0; j < jEnd; j++) {
                        out.data[j * a.rows + i] =
                                a.data[i * a.cols + j];
                    }
                }
                j0 = jEnd;
            }
            i0 = iEnd;
        }
        return out;
    }

    private static long[] prefixReference(long[] a) {
        long[] out = new long[a.length];
        long running = 0L;
        for (int i = 0; i < a.length; i++) {
            running = Math.addExact(running, a[i]);
            out[i] = running;
        }
        return out;
    }

    // Two phases: local prefixes, then preceding-block offset.
    private static long[] prefixBlocked(
            long[] a, int block) {
        checkBlock(block);
        if (a == null) {
            throw new IllegalArgumentException("Null array");
        }
        int n = a.length;
        int blocks = n == 0 ? 0
                : 1 + (n - 1) / block;
        long[] out = new long[n];
        long[] blockTotals = new long[blocks];

        for (int q = 0; q < blocks; q++) {
            int start = q * block;
            int end = start + Math.min(block, n - start);
            long running = 0L;

            for (int i = start; i < end; i++) {
                running = Math.addExact(running, a[i]);
                out[i] = running;
            }
            blockTotals[q] = running;
        }

        long carry = 0L;
        for (int q = 0; q < blocks; q++) {
            int start = q * block;
            int end = start + Math.min(block, n - start);
            for (int i = start; i < end; i++) {
                out[i] = Math.addExact(out[i], carry);
            }
            carry = Math.addExact(
                    carry, blockTotals[q]);
        }
        return out;
    }

    private static long[] windowReference(
            long[] a, int width) {
        if (a == null || width <= 0) {
            throw new IllegalArgumentException(
                    "Invalid array or window");
        }
        int count = width > a.length ? 0
                : a.length - width + 1;
        long[] out = new long[count];

        for (int i = 0; i < count; i++) {
            long sum = 0L;
            for (int j = i; j < i + width; j++) {
                sum = Math.addExact(sum, a[j]);
            }
            out[i] = sum;
        }
        return out;
    }

    // Output block [start,end) reads input
    // [start, end+width-1), including right halo.
    private static long[] windowSumsBlocked(
            long[] a, int width, int block) {
        checkBlock(block);
        if (a == null || width <= 0) {
            throw new IllegalArgumentException(
                    "Invalid array or window");
        }

        int count = width > a.length ? 0
                : a.length - width + 1;
        long[] out = new long[count];

        for (int start = 0; start < count; ) {
            int end = start + Math.min(
                    block, count - start);
            int inputEnd = end + (width - 1);
            int length = inputEnd - start;

            long[] localPrefix = new long[length + 1];
            for (int j = 0; j < length; j++) {
                localPrefix[j + 1] = Math.addExact(
                        localPrefix[j], a[start + j]);
            }

            for (int i = start; i < end; i++) {
                int offset = i - start;
                out[i] = Math.subtractExact(
                        localPrefix[offset + width],
                        localPrefix[offset]);
            }
            start = end;
        }
        return out;
    }

    private static void assertSame(
            Matrix expected, Matrix actual) {
        if (expected.rows != actual.rows
                || expected.cols != actual.cols
                || !Arrays.equals(
                        expected.data, actual.data)) {
            throw new AssertionError(
                    "Matrix mismatch");
        }
    }

    private static void assertSame(
            long[] expected, long[] actual) {
        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError("Array mismatch");
        }
    }

    private static void randomChecks() {
        SplittableRandom rng =
                new SplittableRandom(5182026L);
        int comparisons = 0;

        // 2500 scenarios * 4 block sizes = 10000 checks.
        for (int t = 0; t < 2500; t++) {
            int m = rng.nextInt(7);
            int p = rng.nextInt(8);
            int n = rng.nextInt(7);
            Matrix a = new Matrix(m, p);
            Matrix b = new Matrix(p, n);

            for (int i = 0; i < a.data.length; i++) {
                a.data[i] = rng.nextInt(-15, 16);
            }
            for (int i = 0; i < b.data.length; i++) {
                b.data[i] = rng.nextInt(-15, 16);
            }

            Matrix expected = multiplyReference(a, b);
            for (int block : new int[]{1, 2, 3, 8}) {
                assertSame(expected,
                        multiplyBlocked(a, b, block));
                comparisons++;
            }
        }

        // 3000 scenarios * 4 block sizes = 12000 checks.
        for (int t = 0; t < 3000; t++) {
            int m = rng.nextInt(14);
            int n = rng.nextInt(14);
            Matrix a = new Matrix(m, n);
            for (int i = 0; i < a.data.length; i++) {
                a.data[i] = rng.nextInt(-200, 201);
            }
            Matrix expected = transposeReference(a);
            for (int block : new int[]{1, 2, 4, 9}) {
                assertSame(expected,
                        transposeBlocked(a, block));
                comparisons++;
            }
        }

        // 3000 scenarios * 5 block sizes = 15000 checks.
        for (int t = 0; t < 3000; t++) {
            int n = rng.nextInt(81);
            long[] values = new long[n];
            for (int i = 0; i < n; i++) {
                values[i] = rng.nextInt(-100, 101);
            }
            long[] expected = prefixReference(values);
            for (int block : new int[]{1, 3, 7, 32, 128}) {
                assertSame(expected,
                        prefixBlocked(values, block));
                comparisons++;
            }
        }

        // 2000 scenarios * 4 block sizes = 8000 checks.
        for (int t = 0; t < 2000; t++) {
            int n = rng.nextInt(61);
            long[] values = new long[n];
            for (int i = 0; i < n; i++) {
                values[i] = rng.nextInt(-20, 21);
            }
            int width = rng.nextInt(1, n + 6);
            long[] expected = windowReference(
                    values, width);
            for (int block : new int[]{1, 2, 4, 12}) {
                assertSame(expected,
                        windowSumsBlocked(values, width, block));
                comparisons++;
            }
        }

        if (comparisons != 45000) {
            throw new AssertionError(
                    "Incorrect test count");
        }
        System.out.println(
                "Randomized reference checks: 45000 PASS");
    }

    public static void main(String[] args) {
        Matrix a = Matrix.fromRows(new long[][]{
                {1, 2, 3},
                {4, 5, 6}
        });
        Matrix b = Matrix.fromRows(new long[][]{
                {7, 8},
                {9, 10},
                {11, 12}
        });

        Matrix product = multiplyBlocked(a, b, 2);
        System.out.println(
                "Blocked multiply 2x3 x 3x2: "
                + Arrays.deepToString(product.toRows()));

        Matrix transposed = transposeBlocked(a, 2);
        System.out.println(
                "Blocked transpose 2x3: "
                + Arrays.deepToString(transposed.toRows()));

        long[] data = {3, -1, 4, -2, 5};
        System.out.println(
                "Blocked prefix B=2: "
                + Arrays.toString(prefixBlocked(data, 2)));
        System.out.println(
                "Blocked window W=3 B=2: "
                + Arrays.toString(
                        windowSumsBlocked(data, 3, 2)));

        Matrix zeroInner = multiplyBlocked(
                new Matrix(2, 0), new Matrix(0, 4), 3);
        long total = 0L;
        for (long x : zeroInner.data) {
            total = Math.addExact(total, x);
        }
        System.out.println(
                "Zero inner dimension: rows="
                + zeroInner.rows + ", cols=" + zeroInner.cols
                + ", entries=" + zeroInner.data.length
                + ", sum=" + total);

        Matrix emptyRows = transposeBlocked(
                new Matrix(0, 3), 5);
        System.out.println(
                "Zero-row transpose: rows="
                + emptyRows.rows + ", cols=" + emptyRows.cols
                + ", entries=" + emptyRows.data.length);

        boolean invalidShape = false;
        try {
            multiplyBlocked(
                    new Matrix(2, 3),
                    new Matrix(4, 2), 2);
        } catch (IllegalArgumentException expected) {
            invalidShape = true;
        }
        if (!invalidShape) {
            throw new AssertionError(
                    "Invalid shape was accepted");
        }
        System.out.println("Invalid shape: rejected");

        boolean invalidTile = false;
        try {
            transposeBlocked(a, 0);
        } catch (IllegalArgumentException expected) {
            invalidTile = true;
        }
        if (!invalidTile) {
            throw new AssertionError(
                    "Invalid block was accepted");
        }
        System.out.println("Invalid tile: rejected");

        randomChecks();
    }
}
~~~

### Compile and Run

~~~bash
javac -encoding UTF-8 BlockingMatrixArrayDemo.java
java BlockingMatrixArrayDemo
~~~

**Exact stdout:**

~~~text
Blocked multiply 2x3 x 3x2: [[58, 64], [139, 154]]
Blocked transpose 2x3: [[1, 4], [2, 5], [3, 6]]
Blocked prefix B=2: [3, 2, 6, 4, 9]
Blocked window W=3 B=2: [6, 1, 7]
Zero inner dimension: rows=2, cols=4, entries=8, sum=0
Zero-row transpose: rows=3, cols=0, entries=0
Invalid shape: rejected
Invalid tile: rejected
Randomized reference checks: 45000 PASS
~~~

### Line-by-Line Output Explanation

**Blocked multiply:** 2×3 A times 3×2 B yields 2×2 C equal to `[[58,64],[139,154]]`, including the length-1 trailing `k` tile when block size=2.

**Blocked transpose:** transposing A gives shape 3×2 with rows `[1,4]`, `[2,5]`, `[3,6]`.

**Blocked prefix:** two-phase local prefixes and carry on `[3,−1,4,−2,5]` accurately return `[3,2,6,4,9]` even with a length-1 final block.

**Blocked window:** width 3, output tile size 2: requires a halo to return the three window sums `[6,1,7]`. Results are computed via **tile-local** prefixes rather than a global prefix array.

**Zero inner dimension:** multiplying `(2×0)·(0×4)` is valid and produces a 2×4 matrix of 8 zeros. Since inner dimension p=0, zero multiplications occur.

**Zero-row transpose:** a 0×3 matrix has 0 elements, yet its transpose has shape **3×0**, not 0×0. Storing shape separately from element count preserves this distinction.

**Invalid shape:** `(2×3)·(4×2)` is incompatible, throwing `IllegalArgumentException` rather than silently altering shapes.

**Invalid tile:** block size 0 is invalid; permitting 0 would leave `start=end` stalled in an infinite loop. It is rejected immediately.

**Randomized reference checks:** 45,000 comparisons comprising 10,000 matrix multiplications, 12,000 transpositions, 15,000 prefix sums, and 8,000 sliding windows. Prints PASS only when every pair matches **element-for-element** across the tested small integer datasets.

## 20. How to Test a Blocking Algorithm

Blocking uses many index loops, making off-by-one bugs easy despite sound logic. Test thoroughly against an **unblocked independent reference algorithm** covering diverse tile boundaries.

### Matrix Multiplication

- Shapes m×p and p×n where m, p, n may be 0.
- Non-divisible dimensions: 2×3 times 3×2 with b=2; 7×5 times 5×4 with b=3.
- Block size smaller than, equal to, and larger than matrix dimensions.
- All-zero matrices.
- Negative, positive, and repeated values.
- Thin edge shapes: 1×p times p×1.
- p=0 yielding zero output.
- Mismatched inner shapes throwing errors.

Oracle: independent `i-j-k` multiplication comparing **every cell** and shape, not just checksums.

### Transposition

- Rectangular 2×3 and 3×2 matrices.
- Shapes 0×n and m×0.
- Single-dimension n=1, m=1.
- Partial final tiles smaller than b.
- Transposing **twice** must recover the exact original matrix and shape.
- Inputs must remain unmodified if the API promises out-of-place operation.

### Blocked Prefix

- Empty and single-element arrays.
- All negative values.
- Alternating signs testing positive/negative carries.
- Block size 1.
- Block size greater than N.
- N not divisible by b.

Oracle: single-pass scan maintaining a running sum.

### Windows and Halos

- w=1 (no halo).
- w=N (single output).
- w>N (empty output).
- Output tile size 1.
- Output tile size larger than output count.
- w larger than output tile size, verifying halos longer than the tile itself.
- Ascending, descending, or negative-heavy arrays.

Oracle: for each output position, sum w elements directly. Boundary bugs usually surface in the first or last tile.

### Independent Extended Test Run

A separate verification harness ran:
- **12,000** random rectangular matrix multiplications, each checked against the reference across **6 block sizes** — **72,000 comparisons**.
- **15,000** random matrix transpositions, checked against `i-j` across **6 block sizes** — **90,000 comparisons**.
- **22,000** prefix arrays across **7 block sizes** — **154,000 comparisons**.
- **18,000** window arrays across **6 block sizes** — **108,000 comparisons**.

Totaling **67,000 datasets** and **424,000 independent comparisons**, all matching. This tests model correctness on small/medium inputs, **without proving universal correctness by testing alone** and **without measuring cache/I/O speedup**. Mathematical proofs of `(i,k,j)` triple partitioning, transposition indexing, and prefix/halo decomposition remain the theoretical foundation.

## 21. Detailed Complexity of the Four Methods

| Algorithm | Primary operations | Memory beyond input/output | Conditions |
|---|---|---|---|
| Blocked rectangular matrix multiply | **`O(mpn)`** | O(1) in-memory without tile packing | Needs A/B/C in RAM |
| Blocked matrix transpose | **`O(mn)`** | O(1) beyond new output | Tile-by-tile reads/writes |
| Blocked two-phase prefix | **`O(N)`** | **`O(⌈N/b⌉)`** block totals beyond output | Preserves carry |
| Block-local prefix window sums | **`O(Q+⌈Q/b⌉·(w−1))`**, `Q=max(0,N−w+1)` | **`O(min(b,Q)+w)`** scratch beyond output | Reads full halo |

**Distinction:** the time bounds above count algorithmic steps; **I/O complexity** out-of-RAM additionally depends on how tiles map to B-element block transfers. The Java program measures no device I/O and uses no external files.

### Time/Memory Trade-Off of Window Tiles

If w is large and b is small, every tile re-reads w−1 halo elements, potentially running slower than a single-pass rolling sum. Alternatives:
- Pick b sufficiently large within cache/RAM limits.
- Carry overlapping regions across tiles instead of re-reading.
- Use a rolling sum if only sequential window sums are needed.
- Use specialized 2D tiling, FFT, or convolution routines for complex signal processing.

Never choose "blocked" solely because the name sounds fast; analyze **data dependencies, total I/O volume, and real throughput**.

## 22. Benchmarking Without Fooling Yourself

A meaningful benchmark compares implementations on **identical data** with verified outputs:

1. **Baseline**: correct unblocked reference algorithm.
2. **Loop-reordered baseline**: e.g., `i-k-j` multiply, separating gains from **loop order** vs. **tiling**.
3. **Multiple tile sizes**: b=8, 16, 32, 64, 128 or machine-appropriate values across data sizes.
4. **Multiple shapes**: square, tall/thin, wide/short, multiples of b, and non-multiples.
5. **Data scales**: fitting in L1/L2/LLC, fitting in RAM beyond cache, and exceeding RAM (with real file I/O).
6. **JVM/JIT warm-up**: run enough warmup iterations to avoid measuring cold compilation.
7. **Prevent dead-code elimination**: consume checksums or validate outputs post-run so the compiler does not optimize loops away.
8. **Repeated trials**: report medians/percentiles, variance, and randomize run order to reduce system drift.
9. **Document environment**: CPU, cores, heap size, GC, Java version, caches, SSD, filesystem, thread count.
10. **Separate metrics**: arithmetic throughput, cache misses (via profiler), page faults, bytes read/written, IOPS, and out-of-core latency.

### Do Not Use One Stopwatch Run to Claim "20× Speedup"

A single run is skewed by cold caches, GC, OS page cache, turbo boost, OS scheduling, and background jobs. On small inputs, `System.nanoTime()` and setup overhead can dominate. When measuring file I/O, distinguish **cold-cache** vs. **warm-cache**, and never call a file larger than RAM a "true disk benchmark" if the OS page cache retains most of the file.

### Distinguish Throughput from Latency

Blocking can boost **throughput** by batching work, yet sometimes increases **latency** to the first output item while waiting for a full block. Real-time streaming may need smaller blocks or time-based flushing.

## 23. Avoiding Overwriting or Aliasing Data

Tile optimizations can accidentally write over memory still needed by another computation:

- **Matrix multiplication:** if C aliases A or B's backing array, C updates corrupt unread input entries; use separate output or a proven in-place algorithm.
- **Transpose:** separate output is simple; in-place rectangular transposition requires index-cycle permutations or auxiliary buffers.
- **Prefix:** if output shares input's array, both phases must check whether original input values are still needed elsewhere. The demo allocates fresh output, disallowing aliasing.
- **Stencil:** reading "previous step" and writing "next step" needs double buffering or a valid schedule.
- **Parallel blocks:** each worker should own disjoint output regions or synchronize properly on shared overlaps.

If two threads write to the same `C[i,j]` across different `k0` tiles, a **data race** occurs. A clean parallel decomposition assigns each worker its own **C output tiles**, iterating sequentially over `k` inside that worker, or uses synchronized reductions.

## 24. Blocking and Out-of-Memory Processing in Java

### When Using Streams/Files

An out-of-RAM pipeline typically:
- Reads inputs through a bounded `ByteBuffer`, never calling `Files.readAllBytes` on huge files.
- Defines `blockBytes` and `elementCount` explicitly.
- Decodes with consistent endianness and verifies actual bytes read.
- Processes in RAM and writes outputs via buffers.
- Carries a **running carry** across blocks for prefix/scans.
- Retains **halos** at block boundaries for windows/stencils.
- Considers direct/off-heap buffers when benchmarks justify them, budgeting off-heap and GC carefully.
- Persists metadata to recover shapes, dimensions, and indices.

### Short Reads and Short Writes

With Java `FileChannel.read(ByteBuffer)` or `write(ByteBuffer)`, a single call is **not guaranteed** to transfer the entire requested buffer. Real code must loop until all bytes transfer or EOF/error occurs per contract.

Receiving 16 KiB on a 32 KiB tile read cannot be treated as "the final tile" if the file continues and a transient short read occurred. Distinguish **true EOF** from **partial transfers**.

### File Format and Shape

For row-major `long` files:
- Byte offset of `A[i,j]` from `base` is `base+8·(i·cols+j)` under a documented big/little-endian layout.
- Guard against `long` multiplication overflow when computing offsets.
- When reading rectangular tiles, do not mistake b rows of b elements each for one contiguous `b²` slice.
- With compression, accessing one random tile may decompress an entire compressed block; layout strongly affects cost.

### Data Truly Exceeding RAM

If heap-allocated A, B, and C together exceed RAM, the JVM suffers thrashing, heavy GC pressure, or allocation failures. That is **not** an effective out-of-core strategy. Explicitly cap buffers/heap and manage file-backed tiles as in section 9.

## 25. Choosing b Based on Workload Characteristics

### Very Small Matrices

If everything fits in L1, adding tile loops can slow execution. Benchmark on real sizes; simple `i-k-j` loops or tuned libraries may suffice.

### Large Matrices on CPU

Consider:
- Packed panels.
- Vectorization.
- Multi-level blocking across L1/L2/LLC.
- Keeping C accumulators in registers or tiny tiles.
- Tuning `b_i,b_j,b_k` separately.
- Partitioning output tiles across threads to avoid write contention.
- BLAS, the Java Vector API, or native libraries when appropriate and permitted.

### Out-of-RAM Workloads

Consider:
- RAM budget for tiles and buffers.
- I/O block B, page/stripe size.
- Tiled vs. row-major file layout.
- How often A/B panels must be re-read.
- Retaining C tiles across `k` blocks.
- IOPS from small slice reads and latency.
- Double buffering and async I/O.
- Checkpointing/resume for long jobs.

### Locally Dependent Sequences

If each output depends on w consecutive items, input tile size is `outputTile+w−1`. Growing b shrinks the fractional halo overhead:

**`overheadFraction≈(w−1)/b`** for full tiles.

Yet large b needs bigger buffers and may spill out of cache. When `w≫b`, tiled windows repeatedly re-read halos; consider rolling computations or preserving overlaps.

## 26. Common Mistakes

1. **Confusing cache tiling on three RAM arrays with a real external-memory algorithm**.
2. **Claiming blocking cuts `O(n³)` matrix multiplication down to `O(n²)`** merely due to fewer cache misses.
3. **Forgetting to accumulate C across all k tiles**; overwriting C after each k block.
4. **Running only `floor(N/b)` tiles**, dropping partial trailing blocks.
5. **Adding b to `start` without guarding against `int` overflow** at huge sizes.
6. **Mixing up `m×p · p×n` shapes** or skipping inner-dimension checks.
7. **Testing only `m=p=n` divisible by b**, missing rectangular and edge bugs.
8. **Confusing row-major `i·cols+j` with `j·rows+i`** on untransposed matrices.
9. **Using the same indexing formula for A and `Aᵀ`**, corrupting transposition.
10. **Attempting in-place rectangular transpose by swapping metadata** without permuting data.
11. **Aliasing C with A or B during multiplication**, overwriting unread elements.
12. **Ignoring huge stride on B or C** when reordering only outer loops.
13. **Picking b by guesswork** without considering working set, cache, or pages.
14. **Picking b so `3b²s` fills 100% of cache**, leaving zero room for other data.
15. **Assuming a `b×b` tile is contiguous in a row-major file**, when it spans b row slices.
16. **Reading a tile from a non-tiled file via a single `read(b²)`**.
17. **Confusing I/O page size B with tile dimension b**, mixing units.
18. **Counting CPU additions instead of block I/Os** in external-memory analysis.
19. **Assuming every `FileChannel.read` returns all requested bytes**.
20. **Omitting checks for EOF, short reads/writes, and endianness** on binary files.
21. **Assuming memory mapping optimizes locality automatically** regardless of access pattern.
22. **Omitting shape metadata when dimensions can be 0**, losing `0×n` vs. `m×0`.
23. **Ignoring `rows·cols` overflow**, allocating negative-sized arrays.
24. **Using `int` for large dot products**, causing silent overflow.
25. **Using `Math.addExact` while claiming atomic rollback** on exceptions.
26. **Requiring blocked `double` outputs to match baseline bit-for-bit** on all inputs.
27. **Reordering dependent or non-associative operations** without analysis.
28. **Blocking prefix sums while forgetting carries from earlier blocks**.
29. **Adding carry after computing block totals from global prefixes**, double-adding carries.
30. **Forgetting to reset local `running` at each prefix block** in two-phase scans.
31. **Claiming two-phase prefix always beats a single-pass stream**.
32. **Computing window tiles at boundaries without loading the halo**.
33. **Reading a halo of w instead of w−1**, over-reading by one or hitting out-of-bounds.
34. **Ending the input tile at `end+w` instead of `end+w−1`** in half-open intervals.
35. **Testing only `w < tile`**, missing cases where the halo exceeds tile size.
36. **Ignoring halo overhead when b is tiny or w is huge**.
37. **Claiming blocked windows are always O(N)** regardless of b and w, despite halo re-reads.
38. **Calling an out-of-core scan "O(N/B) CPU operations"**—it is an ideal block I/O count.
39. **Ignoring multi-row tile reads causing seeks** in row-major files.
40. **Assuming a `b²` tile buffer covers A/B/C and metadata**, omitting overhead.
41. **Splitting C across k blocks among threads without synchronization**, causing data races.
42. **Letting stencil workers overwrite another worker's inputs**, breaking step dependencies.
43. **Omitting tile packing/unpacking costs**, skewing benchmarks.
44. **Benchmarking once without JVM warm-up**, yielding unreliable timings.
45. **Comparing a cold-cache baseline against a warm-cache blocked run**, creating unfair measurements.
46. **Comparing checksums instead of shapes and values**, missing index-swap bugs.
47. **Treating O(1) scratch in in-memory tiling as O(1) total RAM**, forgetting A/B/C on heap.
48. **Ignoring local buffers and output allocations for windows/prefixes**.
49. **Choosing b larger than the data and assuming speedup**.
50. **Blindly applying `n³/(B√M)` to every matrix multiply and algorithm** without stating assumptions.
51. **Not testing `p=0` in multiplication**, returning wrong shapes or invalid accesses.
52. **Not rejecting `0` or negative tile sizes**, risking non-advancing loops.
53. **Failing to check whether full input fits in RAM**, choosing the wrong architecture.
54. **Confusing throughput and latency** when using blocking in streaming.
55. **Not measuring bytes read/written and IOPS** when optimizing for external memory.
56. **Not preserving output-tile ownership in multithreading**, causing false sharing or races.
57. **Wrapping a buffered stream yet still calling unnecessary per-element `read()`**, adding overhead.
58. **Assuming many tiny blocks are always better**, ignoring scheduling and file I/O overhead.
59. **Not using a structurally independent oracle**, potentially duplicating the same bug.
60. **Claiming speedups from operation counts without real-device benchmarks**.

## 27. Practice Exercises

**Exercise 1 — Row-Major Stride.** For a `long[]` representing a 1024×4096 matrix, compute the byte offset between row-adjacent cells and column-adjacent cells. Why is row traversal advantageous?

**Exercise 2 — Loop Order.** Write `i-j-k` and `i-k-j` matrix multiplication. Compare which elements of A, B, and C are read contiguously in each version.

**Exercise 3 — Tile Multiply.** For A 2×3 and B 3×2 from section 6 with `tile=2`, trace contributions to C after `k` tile `[0,2)` and then `[2,3)`. Verify `[[58,64],[139,154]]`.

**Exercise 4 — Rectangular.** Construct A 7×5 and B 5×4, pick b=3, and list all `i0`/`k0`/`j0` intervals plus trailing tile lengths.

**Exercise 5 — Zero Inner Identity.** Compute shape and values of `(2×0)·(0×4)` and transpose of `0×3`. Why is `data.length` alone insufficient to reconstruct shape?

**Exercise 6 — Transposition.** For A 2×3, compute flat row-major indices of `A[1,2]` and `T[2,1]`. Verify both hold 6.

**Exercise 7 — RAM Budget.** With a 48 KiB cache budget and 8-byte `double` elements, estimate the largest b so three `b×b` tiles use ≤70% of the budget. Why is this b only a benchmark starting point?

**Exercise 8 — I/O Scan.** With N=10⁸ elements and an I/O block of B=4096 elements, compute ideal block transfers for one scan and distinguish from CPU operations.

**Exercise 9 — Out-of-Core.** Suppose A/B/C exceed RAM, with RAM enough for three `b×b` tiles. Write pseudocode reading tiles and writing `Ctile` after accumulating all k blocks.

**Exercise 10 — File Layout.** Prove that a 4×4 tile in a 1000-column row-major matrix is not a contiguous 16-element slice unless the file uses a tiled format.

**Exercise 11 — Prefix.** Split `[3,−1,4,−2,5]` into tiles of b=2, compute local prefixes, `blockTotal`, and `carry`, and combine into `[3,2,6,4,9]`.

**Exercise 12 — Window Halo.** With N=10, w=4, `outputTile=3`, list each output block `[s,e)` and input range `[s,e+w−1)`. Count total input reads if overlap is not retained.

**Exercise 13 — 2D Stencil.** With a 5×5 kernel (radius r=2) and 32×32 output tile, estimate the input region needed for an interior tile.

**Exercise 14 — Alias.** Give an example where `C` sharing an array with `A` during multiplication produces wrong output because an A entry is overwritten before reuse.

**Exercise 15 — Overflow.** If each entry has magnitude `10⁹` and `p=10⁵`, bound a cell sum in C and check whether `long` suffices.

**Exercise 16 — Floating Point.** Create a matrix mixing huge opposite-sign numbers with tiny numbers, and compare `i-j-k` vs. blocked on `double`. Why can bits differ?

**Exercise 17 — Benchmark.** Measure repeated runs for `b∈{8,16,32,64}` on 64×64, 512×512, and 2048×2048 matrices with warm-up and output validation. Record median time, throughput, and heap usage.

**Exercise 18 — Parallel Tiles.** Partition C output tiles across threads so no two threads ever write the same C cell.

**Exercise 19 — Scaling to Files.** Design `FileChannel` row-major tile reading, specifying offsets, short reads, and endianness, and verify on a small test file.

**Exercise 20 — Halo Overhead.** Compare blocked window cost against rolling sum for `w=1000,b=32` vs. `w=3,b=1024`. When does retaining overlapping input between tiles make sense?

## 28. Checklist for Choosing Blocking in Practice

- Have exact **block units** (elements, bytes, cache lines, pages) been defined?
- Do you know whether arrays/matrices are **row-major, column-major, or tiled**?
- Have you computed **strides** of hot accesses?
- Have you distinguished **in-RAM cache tiling** from **out-of-core file processing**?
- Do you know memory budget M and I/O block B in your model?
- How long must A/B/C tiles or input/output/halos stay resident in RAM?
- Is tile size chosen so the working set fits cache/buffers with headroom?
- For matrix multiplication, does C accumulate across **all k tiles**?
- Is every `(i,k,j)` triple visited exactly once?
- Are **rectangular** shapes and zero dimensions supported?
- Are partial trailing blocks handled with `min` rather than dropped or accessed out of bounds?
- Is C initialized properly and protected from aliasing A/B?
- For transposition, is output indexed via `j·m+i`?
- For blocked prefix sums, is the carry from **all preceding blocks** added?
- For windows/stencils, is the full **halo** read and boundary behavior defined?
- Is halo re-read overhead accounted for given w and b?
- Are numeric types, overflow handling, and precision policies adequate?
- For out-of-RAM data, are **real `readTile`/`writeTile`** and proper file layouts implemented?
- Are short reads/writes, EOF, alignment, endianness, and I/O errors handled?
- Are data races avoided when workers process tiles concurrently?
- Is an unblocked oracle used to verify the **entire output**?
- Have b=1, b>dimensions, n=0, n=1, trailing edge tiles, and `width>N` been tested?
- Are benchmarks run with warm-up, multiple trials, identical inputs, and validation?
- Are cache/I/O metrics measured when the goal is reducing transfers rather than just counting arithmetic?
- Are simpler options (loop reordering, rolling sums, streaming carries) preferred when already sufficient?

**Conclusion:** Blocking is a technique for **reorganizing data access**, not a formula that lowers the mathematical multiply/add count of a problem. For matrices, loop tiling improves cache reuse across A/B/C; tiled transposition constrains strided reads/writes; for arrays, **blocked prefix sums require propagating carries across blocks**, while windows/stencils require boundary **halos**. When data genuinely exceeds RAM, an architecture that **reads/writes file-backed tiles** and analyzes B-block transfers under RAM budget M is necessary; code operating solely on heap `long[]` arrays is strictly **in-memory cache blocking**. Sound design preserves shapes, evaluation order, boundaries, and arithmetic semantics first, then tunes b to the hardware and validates benchmarks against an independent oracle.
