# SIMD, Homogeneous Data Types, and Columnar Layouts

In **DATA_ORIENTED_PROGRAMMING**, a loop processing millions of records can spend significant time not on complex math, but because data is read through many objects, conditional branches, or memory regions far apart. When the same operation applies to many values **homogeneous in type and storage**, the CPU gets the opportunity to process multiple elements in one instruction using **SIMD** (*Single Instruction, Multiple Data*).

SIMD is not a promise that switching an array of objects to an array of numbers automatically speeds up the program. To leverage it, you must examine **data contracts**, **memory layout**, **loop iteration independence**, **arithmetic rules**, and **compiler/runtime capabilities** together. That is the focus of this lesson in the **Loops and SIMD** chapter. We will compare AoS and SoA, write columnar loops in TypeScript, examine an explicit vectorization example in C#/.NET, and analyze limits and benchmarking on real workloads.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain **SIMD lanes**, vector width, and the difference between scalar processing and processing multiple elements simultaneously.
- Choose homogeneous primitive types (e.g., `float32`, `float64`, `int32`) and state value ranges, overflow policies, missing data, and precision explicitly.
- Distinguish **AoS**, **SoA**, and **AoSoA**; understand why columnar layouts often favor loops reading only a few fields.
- Identify obstacles such as loop-carried dependencies, aliasing, heterogeneous branches, strided accesses, and shared mutable state.
- Implement transformations on columnar data in TypeScript and read a `Vector<float>` example handling vectors plus a scalar *tail*.
- Analyze correctness when changing addition order, applying SIMD/FMA, handling `NaN`, treating overflow, and updating in place.
- Design benchmarks measuring the **entire pipeline**—data preparation, conversion, allocation, computation, and result publishing—rather than merely counting vector instructions.

## 2. From Scalar to SIMD: One Operation Across Multiple Lanes

Given a sequence of values, a scalar loop proceeds one by one:

```text
for i = 0..N-1:
    result[i] = a[i] + b[i]
```

Conceptually, a vector addition processes a group of elements in a single pass:

```text
Scalar:
a[0] + b[0] -> r[0]
a[1] + b[1] -> r[1]
a[2] + b[2] -> r[2]
a[3] + b[3] -> r[3]

4-lane SIMD (illustrative):
[a0, a1, a2, a3]
       +
[b0, b1, b2, b3]
       ↓
[r0, r1, r2, r3]
```

A **lane** is an element slot inside a vector. The number of lanes in a vector depends on **vector register width** and **element width**.

| Illustrative vector width | 32-bit elements | 64-bit elements |
| --- | ---: | ---: |
| 128 bit | 4 lanes | 2 lanes |
| 256 bit | 8 lanes | 4 lanes |
| 512 bit | 16 lanes | 8 lanes |

This is purely bit-width division, not a guarantee that all CPUs support every width, every instruction type, or identical throughput. For example, a `float32` multiply may have different lane throughput than byte integer ops; runtimes can also split a logical vector across narrower hardware operations.

For comparison:

- **Scalar:** one operation applied to one element in the simple model.
- **SIMD:** one instruction or group of vector operations performing the same math across multiple lanes.
- **Multithreading:** splitting work across multiple threads/cores; each thread can still use SIMD.
- **Loop unrolling:** duplicating a loop body to reduce control overhead and expose instruction-level parallelism; unrolling **does not automatically mean** SIMD instructions are emitted.

SIMD still requires loading data into vector registers and storing results back to memory. If a program is already limited by RAM bandwidth, reducing arithmetic instructions will not proportionally reduce execution time. Never extrapolate "8 lanes → exact 8x speedup."

## 3. Homogeneous Data Types Are a Favorable Condition

An easily vectorizable loop typically works over many elements of the **same type**, same operation, and same decoding policy:

```text
float32 x[N], vx[N]
float32 y[N], vy[N]

for i:
    x[i] = x[i] + vx[i] * dt
    y[i] = y[i] + vy[i] * dt
```

Here columns hold fixed-size numeric elements. There is no need to dynamically check whether `x[i]` is an object, string, or `null` on each pass once validation ensures the entire array meets the contract.

**Homogeneous does not merely mean all values are numbers.** The representation itself must be specified:

| Representation | Characteristics | Considerations |
| --- | --- | --- |
| `Float32Array` / `float[]` | 32-bit floats, contiguous in array payload | Lower range/precision than float64; rounding after ops |
| `Float64Array` / `double[]` | 64-bit floats | Fewer lanes per vector width; higher bandwidth for same element count |
| `Int32Array` / `int[]` | 32-bit integers | Overflow, signedness, and cast policies must be explicit |
| `Uint8Array` / `byte[]` | 8-bit elements | Can pack many lanes; saturating vs. wraparound rules must fit |
| Object array `{ x, y }` | Named-field objects, convenient for business logic | Object payloads are not guaranteed contiguous in JS/Java |
| JavaScript `Array<number>` | General array per language semantics | Runtime may optimize, yet has no contract guaranteeing a contiguous float payload like TypedArray |

For monetary data, converting exact `bigint` amounts to `float32` to gain lanes can **corrupt money amounts**. For sensor readings, `float32` may suffice if error bounds are defined. Never pick a type based only on lane count; prove it preserves invariants and acceptable precision.

## 4. From AoS to SoA: Data Layout Flow

Suppose each entity has four numbers `x`, `y`, `vx`, `vy` plus fields unused in the update step such as `displayName` or `metadata`.

**AoS (Array of Structures)** in an object model:

```ts
type Particle = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  displayName: string;
}>;

const particles: readonly Particle[] = [
  { id: 1, x: 1, y: 2, vx: 0.5, vy: -1, displayName: "A" },
  { id: 2, x: 3, y: 4, vx: 1.0, vy:  0, displayName: "B" },
];
```

In JavaScript, `Particle[]` is an array of references to objects; `x` values of different objects have **no physical guarantee** of sitting adjacent to one another. The hot path may have to dereference pointers, inspect objects, extract fields, and write results.

**SoA (Structure of Arrays)** by column:

```text
entityIds:  [1]   [2]   [3]   [4]   ...
x:         [1]   [3]   [5]   [7]   ...
y:         [2]   [4]   [6]   [8]   ...
vx:        [.5]  [1]   [0]   [.2]  ...
vy:        [-1]  [0]   [.5]  [.1]  ...
              same index i
```

When updating `x += vx * dt`, the CPU can read columns `x` and `vx` sequentially without touching `displayName`. Homogeneous numeric columns and predictable access order create favorable conditions for caching, prefetching, and vectorization.

**SoA is not always better:**

- If tasks always read all fields of a record and record counts are low, AoS can be simpler and better suited.
- When many columns are read simultaneously, SoA still streams multiple memory regions; cache/TLB pressure can become a different limit.
- Adding or deleting an entity requires updating **all columns** and the ID → index mapping consistently.
- Converting AoS → SoA incurs allocation, validation, and copy costs; pay that cost only when gains are clear or when it clarifies processing contracts.

## 5. AoSoA: Balancing Row and Column Processing

**AoSoA (Array of Structures of Arrays)** splits data into *blocks/chunks*; inside each block, each field is stored as a short array of equal slot count:

```text
Block 0, max 8 entities:
  x:   [x0 x1 x2 x3 x4 x5 x6 x7]
  y:   [y0 y1 y2 y3 y4 y5 y6 y7]
  vx:  [v0 v1 v2 v3 v4 v5 v6 v7]
  vy:  [w0 w1 w2 w3 w4 w5 w6 w7]

Block 1:
  x:   [x8 ... x15]
  y:   [y8 ... y15]
  ...
```

Block size may relate to vector width, cache lines, or an ECS *chunk*, yet you **need not and should not** assume all CPUs share the same width. One library may use a fixed block size tuned to a target platform; another picks sizes at runtime or from benchmarks.

Potential upside: fields needed by a group of entities sit closer together in scope while still enabling per-column vectorization. Trade-offs: calculating `(blockIndex, offset)` is more complex, trailing blocks contain unused slots, and add/remove operations must maintain multi-column structures. **AoSoA does not guarantee vectorization** if algorithms still contain incompatible branches or cross-element dependencies.

## 6. When Can a Loop Be Vectorized?

Examine three shapes:

```text
A. Independent per element:
   out[i] = a[i] * scale + bias

B. Depends on previous element:
   out[i] = out[i - 1] + a[i]

C. Conditional addition:
   if active[i]: out[i] = a[i] + b[i]
```

**A** is usually easy to vectorize: each `out[i]` depends only on data at the same index, needing no result from `out[i - 1]`.

**B** is a form of *prefix sum* with a **loop-carried dependency**. You cannot directly replace iterations with independent lane additions while preserving semantics; parallel scan algorithms exist, yet require a different strategy and re-evaluating rounding order for floats.

**C** can be vectorized using masks on supporting platforms, or by compacting active elements into a separate index list/block. However, if the mask is very sparse, reads/writes can degrade into gather/scatter and speed becomes locality-bound. Measure instead of seeing `if` and assuming vectorization is impossible.

Other obstacles:

- **Aliasing:** if `a` and `out` point to the same memory or overlap unexpectedly, the compiler may fail to prove read/write independence across iterations.
- **Strided access:** `a[i * 100]` does not exploit contiguous memory like `a[i]`, even with the same numeric type.
- **Hash/pointer lookups:** each iteration fetches the next address from a key or object, making useful lane packing harder.
- **Exceptions/overflow:** an API required to error on the exact first failing element may need special handling; vectorization must preserve promised error behavior.
- **Complex calls/branches:** if the compiler cannot inline or prove independence, the loop may remain scalar.

Therefore, before reaching for SIMD directives, define **what one element means**, whether iterations are independent, and whether branches/conditions can be expressed as data.

## 7. TypeScript: Building Columnar Data with an Explicit Contract

In this example, each particle is an entity with an unsigned 32-bit ID and four finite numeric fields. We transform object rows into `Float32Array` columns. Columns at the same index `i` must belong to **the same entity**; that is an invariant to enforce, not decoration.

### 7.1. Validating and Allocating Columns

```ts
type ParticleRow = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

type MotionColumns = Readonly<{
  ids: Uint32Array;
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

function toMotionColumns(rows: readonly ParticleRow[]): MotionColumns {
  const n = rows.length;
  const ids = new Uint32Array(n);
  const x = new Float32Array(n);
  const y = new Float32Array(n);
  const vx = new Float32Array(n);
  const vy = new Float32Array(n);
  const seen = new Set<number>();

  for (let i = 0; i < n; i++) {
    const row = rows[i];
    if (!Number.isSafeInteger(row.id) ||
        row.id < 0 || row.id > 0xFFFF_FFFF ||
        seen.has(row.id)) {
      throw new Error("Invalid or duplicate entity ID");
    }
    seen.add(row.id);

    for (const value of [row.x, row.y, row.vx, row.vy]) {
      if (!Number.isFinite(value) ||
          !Number.isFinite(Math.fround(value))) {
        throw new Error("Value cannot be represented as float32");
      }
    }

    ids[i] = row.id;
    x[i] = row.x;
    y[i] = row.y;
    vx[i] = row.vx;
    vy[i] = row.vy;
  }

  return { ids, x, y, vx, vy };
}
```

The function keeps only primitive values, dropping original objects. `ids` is an ID array suitable for an **illustrative snapshot**; in real ECS, an ID often combines `index` and `generation`. If slots are reused, never compare only indices and treat a new entity as the old one.

TypeScript `Readonly<MotionColumns>` only prevents **property reassignment** during type checking; it does not make `Float32Array` immutable at runtime. After the function returns, callers can mutate column elements. Contracts should specify ownership clearly: **one owner permitted to write in a phase**, while other consumers receive new snapshots or controlled read access.

### 7.2. Scalar Loop Over SoA Data Returning New Result Columns

```ts
function advanceScalar(
  input: MotionColumns,
  dt: number
): MotionColumns {
  if (!Number.isFinite(dt)) {
    throw new RangeError("dt must be finite");
  }
  const n = input.ids.length;
  if ([input.x, input.y, input.vx, input.vy]
      .some((column) => column.length !== n)) {
    throw new Error("Column lengths do not match");
  }

  const nextX = new Float32Array(n);
  const nextY = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    // JS performs number arithmetic, then Math.fround rounds to float32.
    const nx = Math.fround(input.x[i] + input.vx[i] * dt);
    const ny = Math.fround(input.y[i] + input.vy[i] * dt);
    if (!Number.isFinite(nx) || !Number.isFinite(ny)) {
      throw new RangeError("Result overflows float32 at i=" + i);
    }
    nextX[i] = nx;
    nextY[i] = ny;
  }

  // Only recreate changed columns; do not mutate input.x or input.y.
  // IDs/Velocity columns are shared: callers must not mutate them
  // if the result must be a truly immutable snapshot.
  return {
    ids: input.ids,
    x: nextX,
    y: nextY,
    vx: input.vx,
    vy: input.vy,
  };
}

const rows: readonly ParticleRow[] = [
  { id: 1, x: 1, y: 2, vx: 0.5, vy: -1 },
  { id: 2, x: 3, y: 4, vx: 1,   vy:  0 },
  { id: 3, x: 5, y: 6, vx: 0,   vy:  2 },
];
const before = toMotionColumns(rows);
const after = advanceScalar(before, 0.5);
console.log([...after.x]);  // [1.25, 3.5, 5]
console.log([...after.y]);  // [1.5, 4, 7]
console.log([...before.x]); // [1, 3, 5] — input unchanged
```

This is a **scalar loop with a vector-friendly layout**, not proof that V8/JIT emitted SIMD instructions. Standard JavaScript does not promise that a `for` loop over `Float32Array` is auto-vectorized. That can be addressed via WebAssembly SIMD, vector APIs in another language/runtime, or compiler support, verified on the actual runtime.

`Math.fround` rounds only the final result to float32, not intermediate operations. Thus you cannot treat this TypeScript version's output as necessarily **bit-identical** to CPU float32 multiply-and-add code, especially when hardware uses FMA (*fused multiply-add*). Comparison contracts should use appropriate tolerances, or explicit rounding rules when bit reproducibility is required.

## 8. Explicit SIMD Example in C#/.NET

To see a practical vector API, let's use `System.Numerics.Vector<float>` in .NET 8. `Vector<float>.Count` reports how many elements a logical vector holds on the current runtime, and `Vector.IsHardwareAccelerated` reflects hardware acceleration support at the library/runtime level. **Never hard-code Count = 4 or Count = 8** in application code.

The example updates entity `x` and `y` columns in place. Contract:

1. Five arguments `x`, `y`, `vx`, `vy`, `dt` have proper types; numeric arrays share equal length.
2. `x` and `y` are buffers **granted exclusive write ownership by the caller**; `vx`, `vy` are read-only.
3. Destination arrays must not reference-alias each other or velocity source arrays. Sources `vx`, `vy` may share an array if domain rules permit.
4. `dt` is finite. The example does not re-validate every input element; if data can contain `NaN`, `Infinity`, or overflow during computation, outputs may hold non-finite values. To guarantee no partial mutation on bad input, validate upfront or write into temporary buffers.

```csharp
using System;
using System.Numerics;

public static class MotionDemo
{
    static void AdvanceInPlace(
        float[] x, float[] y,
        float[] vx, float[] vy,
        float dt)
    {
        ArgumentNullException.ThrowIfNull(x);
        ArgumentNullException.ThrowIfNull(y);
        ArgumentNullException.ThrowIfNull(vx);
        ArgumentNullException.ThrowIfNull(vy);

        int n = x.Length;
        if (y.Length != n || vx.Length != n || vy.Length != n)
            throw new ArgumentException("Column lengths differ");
        if (!float.IsFinite(dt))
            throw new ArgumentOutOfRangeException(nameof(dt));

        // Reject aliases that could mutate source/destination data unexpectedly.
        if (ReferenceEquals(x, y) ||
            ReferenceEquals(x, vx) || ReferenceEquals(x, vy) ||
            ReferenceEquals(y, vx) || ReferenceEquals(y, vy))
            throw new ArgumentException("Unexpected array alias");

        int width = Vector<float>.Count;
        Vector<float> timeStep = new Vector<float>(dt);
        int i = 0;

        // Process full groups of width elements.
        for (; i <= n - width; i += width)
        {
            Vector<float> px = new Vector<float>(x, i);
            Vector<float> py = new Vector<float>(y, i);
            Vector<float> svx = new Vector<float>(vx, i);
            Vector<float> svy = new Vector<float>(vy, i);

            Vector<float> nx = px + svx * timeStep;
            Vector<float> ny = py + svy * timeStep;
            nx.CopyTo(x, i);
            ny.CopyTo(y, i);
        }

        // Tail: remaining elements shorter than one vector.
        for (; i < n; i++)
        {
            x[i] += vx[i] * dt;
            y[i] += vy[i] * dt;
        }
    }

    public static void Main()
    {
        float[] x  = { 1f, 3f, 5f, 7f, 9f };
        float[] y  = { 2f, 4f, 6f, 8f, 10f };
        float[] vx = { .5f, 1f, 0f, .5f, 1f };
        float[] vy = { -1f, 0f, 2f, -1f, 0f };

        AdvanceInPlace(x, y, vx, vy, .5f);
        Console.WriteLine(string.Join(", ", x));
        // 1.25, 3.5, 5, 7.25, 9.5
        Console.WriteLine(string.Join(", ", y));
        // 1.5, 4, 7, 7.5, 10
        Console.WriteLine(
            "Hardware accelerated: " + Vector.IsHardwareAccelerated
        );
    }
}
```

In this code, each vector loads from a `float[]` array starting at the same index `i`. Keeping `Position` and `Velocity` **in columns sharing entity order** is a semantic precondition; if two columns experienced mismatched insertions/deletions, math runs fast yet **mixes up entity data**.

The example does not rely on architecture-specific intrinsics. It uses .NET's portable vector API, which the runtime may map to platform SIMD instructions or fall back when hardware acceleration is absent. Hence **source code using `Vector<float>` does not guarantee high throughput** on every machine. Checking `Vector.IsHardwareAccelerated` and benchmarking are separate steps.

### Why Is the Tail Loop Still Needed?

If `N = 19` and `Vector<float>.Count = 8`, two vector passes cover `0..15`, and the tail handles `16..18`. You cannot call `new Vector<float>(array, 16)` with 8 lanes because it goes out of bounds. Some vector APIs offer **masked load/store** for remaining lanes; the snippet uses a simple scalar tail to keep index bounds clear and portable.

## 9. Tails, Masks, and Batches Not Divisible by Lane Count

An arbitrary dataset is rarely an exact multiple of vector width. With `N` elements and `W` lanes:

```text
fullVectors = floor(N / W)
tail        = N mod W
```

For `N = 1003`, `W = 8`:

- `125` full vectors process `1000` elements.
- The last `3` elements form the tail.
- Never load/store past element 1003 just because the next vector expects 8 lanes.

Three common strategies:

1. **Scalar tail:** run a scalar loop over the final `N mod W` elements; simple and preserves contracts easily.
2. **Masked vector:** use a valid-lane mask where APIs/hardware support it; invalid lanes must not write out of bounds.
3. **Padding:** allocate extra slots filled with neutral values; valid only if rules strip padding from outputs and math has no unwanted effects on dummy elements.

A very useful test runs lengths `0`, `1`, `W - 1`, `W`, `W + 1`, `2W - 1`, `2W`, and `2W + 1`. Tests check not only outputs but also that there are no out-of-bounds reads/writes or skipped elements.

## 10. Branches, Masks, and Filtering Elements Before Computing

In simulations, you may want to update only active entities:

```text
if active[i]:
    x[i] += vx[i] * dt
```

When most elements are active, vector masks can process many lanes together. When only 1% are active, reading all `x`, `vx` and discarding 99% of results wastes bandwidth. Alternative strategies:

| Strategy | Useful when | Trade-off |
| --- | --- | --- |
| Scan all and check `active[i]` | Small domain or most entities active | Per-element branch/check; scans unused slots |
| Masked vector | CPU/API supports and active density is relatively high | May still load data for inactive lanes; cost varies by instruction |
| Active index list | Very sparse domain, few entities need work | Gather/scatter accesses can have poor contiguity |
| Compact active entities into separate chunks/archetypes | Iterated repeatedly, membership rarely changes | Must move data when active state flips |

Here **data representation dictates how the loop is written**. An `Active` flag in ECS might be a component/tag so queries fetch only active entities, or a bitmap for filtering; each choice carries different structural update and cache costs.

Never reorder entities arbitrarily if outputs require stable `entityId` order. If grouping by state and restoring order later, specify output keys or maintain a reverse mapping to source indices.

## 11. Arithmetic Precision and Correctness Under Vectorization

**Floating-point operations lack full associativity unlike real mathematics.** For example:

```text
(a + b) + c
 a + (b + c)
```

These can round differently even when `a`, `b`, `c` are all finite. When vectorizing `sum += a[i]`, the compiler may accumulate partial lane sums and merge them; the result need not match a sequential loop bit-for-bit. Furthermore, **FMA** computes `a * b + c` with a single rounding under relevant instruction semantics, differing from separate multiply then add with two roundings.

Arithmetic contracts should specify:

- **Storage type** (`float32`, `float64`, fixed-unit integer...) and intermediate precision.
- **Range bounds** to avoid overflow, `NaN`, `Infinity`, or precision loss.
- **Comparison rule:** whether bit-exactness is needed or absolute/relative tolerance applies.
- **Aggregation order** if cross-machine/runtime reproducibility is required.
- **Error policy** if inputs contain invalid values, and whether partial writes are permitted.

For example, summing revenue in smallest currency units may require exact integers; use `BigInt` or sufficiently wide integers with overflow checks, **never** `float32` just for more lanes. Conversely, simulation positions may accept defined tolerances.

For integers, also check overflow semantics. Some SIMD ops use **wraparound**, while others offer **saturating arithmetic**; these are not equivalent. If business rules require throwing on overflow, preserve that rule algorithmically rather than silently wrapping.

### Never Use Tolerance Without a Contract

When testing `float32`, a rule like `abs(actual - expected) <= 1e-5` makes sense only if data magnitudes and error budgets match. You can combine absolute and relative tolerances:

```text
abs(actual - expected) <= absTolerance
                       + relTolerance * abs(expected)
```

However, this formula does not automatically handle `NaN`, `Infinity`, or near-zero policies per business rules. Test edge cases and document why thresholds were chosen.

## 12. Aliasing, Ownership, and Immutability

Contiguous access is safe only when you know **who writes to memory regions**. For `x[i] += vx[i] * dt`, there is a major difference between:

- `x` is exclusively owned by one system, and `vx` stays immutable during the phase.
- `x` and `vx` are actually two views into an **overlapping** `ArrayBuffer`.
- Another worker concurrently mutates `vx` or reads `x` mid-batch update.

In the first case, iterations over `i` are contractually independent. In the second, updating one lane can alter values a later lane still needs to read; **the compiler is forbidden** from treating them as independent if semantics change. In the third, synchronization or snapshot publishing is required, not just loop optimization.

**Value-returning APIs** like `advanceScalar` preserve old `x/y`, helping undo/redo or snapshot consumers. **In-place APIs** like `AdvanceInPlace` avoid allocating result buffers, yet callers must grant write ownership and accept that same-buffer readers would observe updates without synchronization.

With `SharedArrayBuffer` or shared native memory, ordinary numeric loads/stores do not provide batch-wide consistency. An atomic operation on one element does not make the whole array an atomic snapshot either.

## 13. Cache, Bandwidth, and Working Set Connections

For the per-element position update formula:

```text
read  x[i], y[i], vx[i], vy[i]   (4 float32 values)
write x[i], y[i]                 (2 float32 values)
```

The math implies **at least 16 logical payload bytes read and 8 logical payload bytes written per element**, i.e., **24 bytes/element**. For 1,000,000 elements, that is 24 MB of logical data touched in one pass. Actual CPU–RAM traffic depends on cache lines, write-allocate, warm caches, SIMD, reloads, and hardware optimizations; 24 MB cannot be treated as measured DRAM bytes.

If effective bandwidth is assumed to be **40 GB/s** and all 24 MB must travel to/from RAM, `24 MB / 40 GB/s = 0.6 ms` gives only an **idealized bandwidth floor estimate** in that model. It omits latency, cache write-back, CPU overhead, contention from other cores, or extra operations. Never report `0.6 ms` as a benchmark result.

| Access pattern | Possible impact |
| --- | --- |
| Sequential scan per column | Enables prefetching, avoids loading unused object fields |
| Large jumps between indices | Can raise cache/TLB pressure, hurting vector load efficiency |
| Many huge columns scanned once | Often bandwidth-limited rather than compute-limited |
| Multiple passes over small cache-resident slices | SIMD benefits stand out more if CPU-bound |
| Multiple workers writing close together | Can cause cache-line contention or **false sharing** on shared lines |

**False sharing** happens when two workers modify distinct data sharing the same cache line, forcing coherence protocols to bounce cache-line ownership. In parallel pipelines, partitioning independent write blocks along cache-line boundaries can matter more than adding SIMD lanes.

## 14. Batch Processing, ECS, and SIMD Together

In **ECS (Entity Component System)**, systems typically touch only a few components rather than full entities. Movement reads `Velocity` and writes `Position`. With archetype tables holding aligned component columns, the system can:

1. Select archetypes/chunks containing `Position` and `Velocity`.
2. Determine read/write access, ensuring no structural changes invalidate iterators.
3. Iterate numeric columns in batches using scalar/vector loops depending on runtime.
4. End the phase, publish results, or apply command buffers at a sync point.

When components are added/removed on an entity, archetypes may move rows, **invalidating old `rowIndex` values**. Never retain indices across structural changes and assume columns still align to the same entity. Likewise, in sparse sets, dense order of `Position` can differ from `Velocity`: never zip two columns by index `i` without joining/aligning by entity.

A processing diagram:

```mermaid
flowchart LR
    A["Domain data / components"] --> B["Validate contract<br/>IDs, numeric types, write access"]
    B --> C["Select batch/chunk<br/>aligned columns"]
    C --> D["Scalar / SIMD loop<br/>with tail handling"]
    D --> E["Validate output<br/>write/publish snapshot"]
    E --> F["Next phase"]
```

Too-small batches spend more time coordinating than computing; too-large batches overflow caches or spike peak memory. Choose batch sizes based on **access pattern, column count, vector width, cache, and measurements**, never one universal constant.

## 15. Auto-Vectorization vs. Explicit Vectorization

There are three decision tiers:

| Approach | Programmer controls | Limitations |
| --- | --- | --- |
| Scalar loop on primitive arrays | Contracts and layout; simple code | Compiler may or may not auto-vectorize |
| High-level vector API | Expresses vector intent and lane/tail handling | Depends on runtime, supported types, and hardware acceleration |
| CPU-specific intrinsics | Exact instruction, mask, and gather control | Poor portability, needs CPU feature checks, fallbacks, thorough tests |

Do not write intrinsics for every loop. Try clean layout and simple algorithms first; compilers or math libraries may already do well. When using vector APIs, keep a **scalar reference version** for correctness testing and as a fallback when hardware features are absent.

To verify whether the runtime truly vectorized, use disassembly/diagnostic tools, yet validate with **performance and resource benchmarks**. A loop emitting vector instructions can still run slower due to conversions, copies, gather/scatter, or bandwidth bottlenecks.

## 16. Measuring: Separating Layout Gains from SIMD Gains

A fair test compares variants **on identical data and contracts**:

| Variant | Data | Compute | Comparison goal |
| --- | --- | --- | --- |
| A | AoS objects | Scalar | Domain baseline |
| B | SoA primitive columns | Scalar | Layout and reduced-dereference gains |
| C | SoA primitive columns | Vector API | Vectorization gains on same layout |
| D | Chunked SoA / AoSoA | Vector + batch | Combined locality, chunking, and vector gains |

When measuring:

1. **Verify results first:** matching IDs, order, value domains, and tolerances; catch tail and alias bugs.
2. **Measure preparation too:** `AoS → SoA`, validation, copying, and allocation can dominate single-pass runs.
3. **Iterate sufficiently:** use harnesses like BenchmarkDotNet for .NET or JMH for JVM; warm up runtimes and prevent dead-code elimination.
4. **Vary dataset sizes:** smaller than cache, near cache, and multiples larger than cache to find scaling cliffs.
5. **Record environment:** CPU, supported SIMD extensions, JDK/.NET/JS runtime, JIT flags, worker count, thermals/throttling, and machine state.
6. **Track multiple metrics:** throughput, ns/element, allocated bytes, peak RSS/heap, GC, cache/TLB misses, and memory bandwidth where tools allow.
7. **Test edge inputs:** mostly active, very sparse active, sizes not divisible by lane count, near-limit numeric values.

Never conclude "SIMD is X times faster" from a cache-resident vector loop ignoring conversion/copy costs. If the full pipeline reads files, parses JSON, looks up keys, converts layout, computes vectors, and emits JSON, I/O or parsing may dwarf hot-loop gains.

### Measurement Table to Fill with Real Data

| Workload | AoS scalar | SoA scalar | SoA vector | Total pipeline |
| --- | --- | --- | --- | --- |
| 1,000 entities, single pass | Measure | Measure | Measure | Measure |
| 1,000,000 entities, 100 passes | Measure | Measure | Measure | Measure |
| 10% active, heavy branching | Measure | Measure | Measure | Measure |
| 95% active, contiguous numbers | Measure | Measure | Measure | Measure |

Never fill in estimated numbers as results. Differences between variants must be observed on target workloads and hardware.

## 17. Testing Correct Types and Boundaries

| Scenario | What to verify |
| --- | --- |
| Element count `N = 0` | No out-of-bounds access, empty result |
| `N < W`, `N = W`, `N = W + 1` | No skipped first/last elements; tail works |
| `N` not divisible by `W` | Every element processed exactly once |
| Columns of differing lengths | Fails before reading/writing |
| Duplicate IDs or wrong index mapping | Rejected/handled per contract, no mismatched components |
| Overlapping input/output buffers | Rejected or handled with alias-safe algorithm |
| `NaN`, `Infinity`, float32 overflow | Contracted behavior, never silently treated as valid |
| Scalar vs. vector for floats | Compared with defined tolerance; don't demand bitwise equality unless promised |
| Tasks needing old values after update | Value-returning API keeps old snapshot; in-place API requires caller write grant |
| Active mask present | Only permitted entities update |
| Reordering entities/chunks | IDs and all columns stay row-aligned |
| Multi-worker execution | No data races or severe uncontracted false sharing |

Short test example for the TypeScript functions in Section 7:

```ts
function assert(ok: boolean, message: string): void {
  if (!ok) throw new Error(message);
}

const source = toMotionColumns(rows);
const originalX = [...source.x];
const output = advanceScalar(source, 0.5);
assert(output.x.length === source.x.length, "Length mismatch");
assert(source.x.every((value, i) => value === originalX[i]),
  "Value-returning API must not mutate input x column");
assert(output.x[0] === 1.25 && output.y[2] === 7,
  "Incorrect computed result");

const empty = toMotionColumns([]);
assert(advanceScalar(empty, 1).x.length === 0,
  "Empty array must be supported");

let rejected = false;
try {
  toMotionColumns([
    { id: 1, x: 0, y: 0, vx: 1, vy: 1 },
    { id: 1, x: 0, y: 0, vx: 1, vy: 1 },
  ]);
} catch {
  rejected = true;
}
assert(rejected, "Duplicate IDs must be detected");
```

With *property-based testing*, generate random `N`, including `N` right before/after multiples of vector width. Compare vector results against the scalar reference; also test splitting into small batches and recombining, verifying values and entity mappings. With multiple threads, also test cross-updates and snapshot publication points.

## 18. Common Pitfalls

1. **Thinking an object array gives contiguous numbers:** a contiguous reference array does not mean object fields sit contiguously in memory.
2. **Thinking typed arrays automatically run SIMD:** `Float32Array` provides a favorable layout, yet JavaScript does not promise vectorization of arbitrary loops.
3. **Equating loop unrolling with SIMD:** several consecutive scalar statements are not necessarily a vector instruction.
4. **Estimating theoretical speed by lane count:** bandwidth, loads, tails, and overhead can cap gains.
5. **Assuming all loops are independent:** prefix sums, accumulators, or aliases create cross-iteration dependencies.
6. **Forcing money into float32 for more lanes:** loses integer precision and corrupts business calculations.
7. **Skipping the tail:** out-of-bounds reads/writes or dropped final elements.
8. **Using masks while scanning huge unused datasets:** masked vectors rarely win on very sparse sets.
9. **Zipping two component stores by dense index:** separate sparse sets can differ in order; join by entity or enforce a shared archetype table.
10. **Sharing mutable buffers without synchronization:** SIMD gives neither thread safety nor atomic snapshots.
11. **Changing floating-point sum order without testing:** float sums can differ after vector reductions.
12. **Benchmarking only the SIMD loop:** AoS → SoA conversion, normalization, allocation, and exporting back can outweigh gains.
13. **Thinking every column should be split out:** if an app always reads all fields of a record together, AoS or AoSoA may fit better.
14. **Treating vector APIs as fixed CPU instructions:** runtimes may choose different widths or fallbacks; verify support on target platforms.

## 19. Practice Exercises

A simulation application has **2,000,003 entities**. Each has `Position(x,y)`, `Velocity(vx,vy)`, an entity ID, and an active flag. Movement runs hundreds of times per second; a dashboard displays only a small subset of entities.

1. Describe two storage layouts: `Entity[]` of full objects and SoA numeric columns; identify which parts Movement needs and which serve only the UI.
2. Design a contract for a `MotionBatch`: equal lengths, ID mapping, numeric types, `dt` units, active conditions, write ownership, and invalid-data behavior.
3. Write an SoA scalar version for `x += vx * dt`, `y += vy * dt`; decide explicitly between **returning new values** vs. **in-place mutation**. Test with `N = 0, 1, 7, 8, 9`.
4. Assume 256-bit vectors with `float32` elements; compute lane count and tail elements for 2,000,003 entities; describe handling the remainder without out-of-bounds reads.
5. When only 1% of entities are active, compare scanning everything with a mask vs. collecting active entities into an index list or separate chunk. Predict prep cost, structural update cost, and locality impact.
6. Compute logical numeric payload bytes read/written for one Movement pass with four float32 columns where two are updated; explain why computed bytes need not equal bytes transferred over DRAM.
7. Write a test comparing scalar and vector loops under a defined tolerance; include near-limit float32 values, `NaN`, and mismatched array lengths.
8. Design a four-variant benchmark: AoS scalar, SoA scalar, SoA SIMD, and AoSoA/chunk SIMD; measure both conversion costs and hundreds of update passes.
9. If multiple workers run, propose how to partition write regions for Movement and when the dashboard reads a consistent snapshot. Relate to ECS read/write sets and deferred structural changes.

**Self-check hint:** 256-bit vectors with float32 hold `256 / 32 = 8` lanes; `2,000,003 = 250,000 × 8 + 3`, giving **250,000 full vector passes** and **3 tail elements**. Accessing four `float32` columns and writing two gives a logical pass payload of `2,000,003 × 24 = 48,000,072` bytes, excluding cache lines, write-allocate, or ID/active data.

**Key takeaway:** SIMD executes one operation across many homogeneous elements, yet effectiveness depends heavily on **data layout and loop independence**. SoA/AoSoA, suitable numeric types, batching, and aligned component columns pave the way for vectorization; they do not guarantee speedups by themselves. Protect data semantics, handle tails, precision, and ownership properly, and measure the full pipeline before deciding how far to optimize.
