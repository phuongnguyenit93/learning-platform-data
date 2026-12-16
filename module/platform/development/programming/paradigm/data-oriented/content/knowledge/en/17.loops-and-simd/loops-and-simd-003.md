# Separating Variant Handling from Multi-Condition Loops

> **Chapter:** Loops and SIMD  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Recognize when a hot loop is dominated by multiple branches selecting by data kind, then split it into specialized loops or homogeneous data groups while preserving identities, observable order, output contracts, and correctness.

Imagine a simulation system updating positions for 500,000 entities. Some entities are stationary, some move linearly, and some experience damping. An easy-to-write implementation iterates over all entities and checks the motion type on every pass:

```typescript
for (let i = 0; i < count; i++) {
  if (kind[i] === 0) {
    // Stationary.
  } else if (kind[i] === 1) {
    // Linear motion.
  } else if (kind[i] === 2) {
    // Motion with damping factor.
  }
}
```

This approach is **neither wrong nor slow by default**. It preserves input order and is usually the easiest option to understand. However, if this path runs continuously on a very large set, motion types vary unpredictably, and each branch uses a different formula, the loop can incur branch costs, struggle to organize uniform operations for SIMD, and fail to utilize cache well.

Another option is to **classify data first**, then process each group separately:

```text
Mixed loop:
  [Static, Linear, Damped, Linear, Static, Damped, ...]
       each element chooses a branch

After grouping:
  Static:  [ ... ]
  Linear:  [ ... ]  → specialized Linear loop
  Damped:  [ ... ]  → specialized Damped loop
```

However, grouping must **read data, build indices, or move records**. If groups are used only once, preparation cost may exceed benefits. If groups are reused across hundreds of frames, organizing a homogeneous layout is often worth considering. And if operations must happen in exact event order, **changing processing order can break business semantics** even when each individual calculation is right.

This lesson develops variant-splitting into a **workload-driven** decision, linking explicitly to data contracts in **Data-Oriented Programming (DOP)**, AoS/SoA memory layouts, ECS, locality, batch processing, and SIMD.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a mixed loop with multiple `if/switch` branches from **variant-specialized loops**.
2. Explain potential impacts on **branch prediction**, locality, instruction footprint, compiler/JIT, and SIMD without reducing every branch to a fixed cost.
3. Determine when elements are **independent**, permitting out-of-order processing; and when **order and side effects** must strictly be preserved.
4. Write and test two equivalent implementations on `TypedArray`: a `switch` loop and separate loops over grouped index slices.
5. Build a **stable partition/counting scatter** so output IDs and positions are never lost.
6. Distinguish **index grouping** from **physically moving data** into truly contiguous regions.
7. Estimate group preparation cost, auxiliary memory, read passes, and payoff when groups are reused.
8. Connect this technique to **ECS archetypes/chunks**, component changes, batching, masking, and SIMD.
9. Design controlled benchmarks, verify outputs, and make optimization decisions based on actual workloads.

## 2. What Does "Variant" Mean Here?

A **variant** is one of the data cases requiring a different formula or processing rule.

Examples:

| Application domain | Variant | Corresponding processing path |
| --- | --- | --- |
| Simulation | Static / Linear / Damped | Keep position / normal motion / damped motion |
| Image processing | Grayscale / RGB / RGBA | Kernel by channel count |
| Events | Created / Updated / Deleted | Different state-transition rules |
| Geometry | Circle / Rectangle / Polygon | Shape-specific area and intersection math |
| Pricing | Standard / Discounted / Subscription | Policy-specific formulas and constraints |
| ECS | Presence/absence of a component set | System processes only entities with matching signature |

Variants can be encoded by an `enum`, a *discriminant* field, a bitset signature, component presence, or a validated policy choice.

### 2.1. Avoid Using Sentinel Values Instead of Contracts When Possible

For example, `velocity=0` does not necessarily mean an entity is `Static`. An entity with zero Velocity may still need to participate in movement, collision, or time-based systems. **Component presence** and **component value** are two distinct axes.

Similarly, payment kind should not be inferred solely from `amount=0`. The processing path must come from an explicit domain classification with a clear contract.

### 2.2. Few, Many, or Changing Variants?

Grouping is usually easier to justify when the variant count is **small and stable**, such as three to eight kernels. If there are thousands of distinct types with only one element each, it produces many tiny groups where dispatch, metadata, and allocation overhead can exceed gains.

## 3. What Costs Does a Multi-Condition Loop Incur?

An `if` branch does not automatically cause a "cache miss," and modern CPUs can predict branches very well. Problems usually stem from the **combined effect of access patterns and generated machine code**.

### 3.1. Branch Prediction

CPUs can predict branch direction from history. If data is almost always Linear, a classification branch can be highly predictable. If variants alternate irregularly across iterations, prediction can be harder, causing pipeline flushes or other microarchitectural costs.

There is no constant "every `if` costs N cycles" across all CPUs, compilers, and datasets. A well-predicted branch can be cheap, and compilers can optimize selections into branchless forms.

### 3.2. Non-Uniform Kernel Code

When a loop has multiple code paths, the compiler/JIT must consider:

- Which variables stay live in each branch.
- Whether branches read/write the same memory.
- Whether aliasing or differing side effects exist.
- Whether operations can be reordered or executed concurrently.
- Whether a vector of multiple elements with the same operation can be formed.

A specialized loop can help the compiler see a more regular formula. Yet there is **no guarantee** that JavaScript/TypeScript automatically uses SIMD when switching from a `switch` to two loops.

### 3.3. I-Cache and Locality

If each variant invokes a large code block, a mixed loop can alternate between many instruction paths. Conversely, each group's data might be scattered. Splitting loops can reduce instruction-path switching, yet if it reads via an **indirect index list**, data locality gets worse.

**Branch optimization and memory-layout optimization are related, but not identical.**

## 4. Three Strategies to Distinguish

```mermaid
flowchart TD
    A["Collection of elements with multiple variants"] --> B{"Are layout and order already suitable?"}
    B -->|Yes| C["Keep a single switch/if loop"]
    B -->|No| D{"Processed for only one or a few passes?"}
    D -->|Few passes| E["Group indices, call per-group kernels if measured beneficial"]
    D -->|Many passes| F["Consider physical storage by group/archetype"]
    E --> G["Verify result correctness and index cost"]
    F --> H["Update mapping/ownership when kinds change"]
    G --> I["Benchmark real workload"]
    H --> I
```

| Strategy | Where is data placed? | Conditions inside kernel | Main cost |
| --- | --- | --- | --- |
| **Mixed loop** | Preserves original order | `switch/if` per element | Can hinder branch prediction and vectorization |
| **Grouped indices** | Data stays at original positions, build group index arrays | Kernel can drop classification branch | Partition, indirection, scatter |
| **Physically grouped** | Sort/pack data by variant | Kernel runs on contiguous slices | Migration/reordering, ID mapping, auxiliary data |

A fourth option can be added: **do not split**, instead use vector masks/branchless selects when hardware and semantics permit. The SIMD section explains its limits.

## 5. Designing Example Data: Three Motion Types

To compare fairly, we use **the same data and the same formulas** across all variants.

One frame computes new positions:

- `STATIC = 0`: keep `x,y`.
- `LINEAR = 1`: `x' = x + vx*dt`, `y' = y + vy*dt`.
- `DAMPED = 2`: `x' = x + (vx*dt)*damping`, `y' = y + (vy*dt)*damping`.

`damping` is a non-negative factor at most 1 in this illustrative model. It reduces only **the frame's displacement**, without modifying `vx/vy` itself.

### 5.1. Data Column Contract

```typescript
const STATIC = 0;
const LINEAR = 1;
const DAMPED = 2;

type MotionColumns = Readonly<{
  kind: Uint8Array;
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

type Positions = Readonly<{
  x: Float64Array;
  y: Float64Array;
}>;

function validateShape(
  data: MotionColumns,
  dt: number,
  damping: number
): void {
  const n = data.kind.length;

  if (
    data.x.length !== n ||
    data.y.length !== n ||
    data.vx.length !== n ||
    data.vy.length !== n
  ) {
    throw new RangeError("Column lengths differ");
  }

  // Positions in the index table are encoded as Uint32.
  if (n > 0xffffffff) {
    throw new RangeError("Exceeds Uint32 index limit");
  }
  if (
    !Number.isFinite(dt) ||
    !Number.isFinite(damping) ||
    dt < 0 ||
    damping < 0 ||
    damping > 1
  ) {
    throw new RangeError("Invalid dt/damping");
  }
}
```

This is an **SoA** model: `kind` and numeric fields are stored by column. Typed arrays have deterministic element layout, unlike a JavaScript `Array<object>`.

**Note on validation:** the function above checks **shape and parameters**; it does not yet confirm every coordinate/velocity is finite. Data from untrusted sources must have numeric domains and variant codes checked at the boundary. To compare behavior across two algorithms, both versions must reject invalid kind codes. The examples keep inputs stable within a call.

### 5.2. Why Use `Float64Array`?

Each element takes 8 bytes and has clear JavaScript numeric range. Choosing `Float32Array` can save payload size but adds rounding points on writes. In this example, we want to focus on **processing order and layout**, without rounding differences between two precision modes obscuring tests.

Choosing float32 vs. float64 in production must rest on data range and precision contracts, not performance alone.

## 6. Baseline: A Single `switch` Loop Over All Elements

```typescript
function moveMixed(
  data: MotionColumns,
  dt: number,
  damping: number
): Positions {
  validateShape(data, dt, damping);

  // New output snapshot: do not mutate input.
  const outX = data.x.slice();
  const outY = data.y.slice();

  for (let i = 0; i < data.kind.length; i++) {
    switch (data.kind[i]) {
      case STATIC:
        break;

      case LINEAR:
        outX[i] = data.x[i] + data.vx[i] * dt;
        outY[i] = data.y[i] + data.vy[i] * dt;
        break;

      case DAMPED:
        outX[i] =
          data.x[i] + (data.vx[i] * dt) * damping;
        outY[i] =
          data.y[i] + (data.vy[i] * dt) * damping;
        break;

      default:
        throw new RangeError(
          "Invalid motion kind at index " + i
        );
    }
  }

  return { x: outX, y: outY };
}
```

This is a **good baseline** because:

1. It computes each entity exactly once in original index order.
2. It needs no auxiliary grouping structures.
3. It uses `slice` so the function does not mutate inputs.
4. It preserves `STATIC` entity values because the initial output copies coordinates.
5. It rejects `kind` codes outside `{0,1,2}`.

You should not replace the baseline with a complex design before profiling shows this is a hot path and branching actually contributes to cost.

### 6.1. A Type Branch Is Not an Independent Business Condition

If an item is `DAMPED`, it is not simultaneously processed as `LINEAR` in this example. This differs from independent conditions such as:

```typescript
if (isVisible) render();
if (needsAudit) audit();
if (hasDeadline) schedule();
```

These three conditions are **not mutually exclusive**. Turning them into a `switch` on a single kind alters behavior. Split by variant only when the classification model and condition intersections are clearly defined.

## 7. Stable Grouping: Grouping Indices Without Touching Original Data

So each kernel avoids re-checking `kind`, we build an **index order array** consisting of three slices:

```text
kind:  [1,0,2,1,2,0,1]
index:  0 1 2 3 4 5 6

Group order:
  STATIC: [1,5]
  LINEAR: [0,3,6]
  DAMPED: [2,4]

order:  [1,5, 0,3,6, 2,4]
starts: [0,2,5,7]
```

`starts[k]` is the start position of group `k`; `starts[k+1]` is the exclusive upper bound. We use a **stable counting scatter**: within each group, the relative order of input indices is preserved.

### 7.1. Two-Pass Implementation

```typescript
type Grouping = Readonly<{
  order: Uint32Array;
  // [start of STATIC, LINEAR, DAMPED, end]
  starts: readonly [number, number, number, number];
}>;

function groupByKind(kind: Uint8Array): Grouping {
  const n = kind.length;
  if (n > 0xffffffff) {
    throw new RangeError("Exceeds Uint32 index limit");
  }

  const counts = new Uint32Array(3);

  // Pass 1: count elements of each variant.
  for (let i = 0; i < n; i++) {
    const k = kind[i];
    if (k > DAMPED) {
      throw new RangeError(
        "Invalid motion kind at index " + i
      );
    }
    counts[k]++;
  }

  const staticEnd = counts[STATIC];
  const linearEnd = staticEnd + counts[LINEAR];

  const starts = [
    0,
    staticEnd,
    linearEnd,
    n,
  ] as const;

  const cursor = [0, staticEnd, linearEnd];
  const order = new Uint32Array(n);

  // Pass 2: stable insert preserving original order.
  for (let i = 0; i < n; i++) {
    const k = kind[i];
    order[cursor[k]++] = i;
  }

  return { order, starts };
}
```

This has time complexity \(O(N+K)\) with \(K=3\), and a `Uint32Array` of length `N`, meaning **4N bytes of payload for the index array** (excluding wrappers and metadata).

It **only groups indices**, without moving `x,y,vx,vy` to new addresses. Hence you cannot yet claim that data reads within a group become contiguous.

### 7.2. Why Does Stability Matter?

For input `[LINEAR(E3), LINEAR(E7)]`, the group index list keeps E3 before E7. This helps when logs or tests expect predictable ordering within the same kind.

However, **within-group stability does not mean preserving global order**. A LINEAR element originally before STATIC will be computed after STATIC after grouping if we process groups in code order. Reordering is valid only when elements are independent or the processing contract allows it.

## 8. Two Specialized Kernel Loops Over Index Groups

```typescript
function moveGrouped(
  data: MotionColumns,
  dt: number,
  damping: number
): Positions {
  validateShape(data, dt, damping);

  const { order, starts } = groupByKind(data.kind);
  const outX = data.x.slice();
  const outY = data.y.slice();

  // STATIC: no math needed, output already copied input.

  // LINEAR: loop with a single formula.
  for (let p = starts[1]; p < starts[2]; p++) {
    const i = order[p];
    outX[i] = data.x[i] + data.vx[i] * dt;
    outY[i] = data.y[i] + data.vy[i] * dt;
  }

  // DAMPED: different formula, no switch inside loop.
  for (let p = starts[2]; p < starts[3]; p++) {
    const i = order[p];
    outX[i] =
      data.x[i] + (data.vx[i] * dt) * damping;
    outY[i] =
      data.y[i] + (data.vy[i] * dt) * damping;
  }

  return { x: outX, y: outY };
}
```

Each specialized loop has a uniform formula yet accesses `data.x[i]`, `data.vx[i]`, and `outX[i]` via **indices in `order`**. If indices are scattered, the CPU may not benefit from spatial locality like a direct linear scan.

**Do not call this "automatic SIMD."** A compiler may not vectorize scattered gather/scatter; in JavaScript, JIT behavior is an implementation detail. Grouped-indices pays off when reducing branch/dispatch cost or when groups are reused, yet index and memory access costs must be measured.

### 8.1. The STATIC Loop Disappeared—Did Work Decrease?

`moveMixed` already skipped math for `STATIC`, paying only the kind check. `moveGrouped` still has to **count and group** STATIC to build `order`, even without running a kernel for it. With many STATIC entities, regrouping every frame may cost more than `switch`-and-skip.

If a workload frequently skips most entities, consider maintaining a separate **active set** when state changes instead of rebuilding all groups every frame.

## 9. Equivalence and Index-Mapping Tests

```typescript
import { strict as assert } from "node:assert";

const sample: MotionColumns = {
  kind: new Uint8Array([
    LINEAR, STATIC, DAMPED, LINEAR,
    DAMPED, STATIC, LINEAR,
  ]),
  x: new Float64Array([0, 10, 20, 30, 40, 50, 60]),
  y: new Float64Array([1, 11, 21, 31, 41, 51, 61]),
  vx: new Float64Array([1, 9, 2, -1, 4, 8, 3]),
  vy: new Float64Array([2, 9, -3, 5, -2, 8, 1]),
};

const grouping = groupByKind(sample.kind);
assert.deepEqual(Array.from(grouping.order), [
  1, 5, 0, 3, 6, 2, 4,
]);
assert.deepEqual(grouping.starts, [0, 2, 5, 7]);

const mixed = moveMixed(sample, 0.5, 0.25);
const grouped = moveGrouped(sample, 0.5, 0.25);

assert.deepEqual(
  Array.from(grouped.x),
  Array.from(mixed.x)
);
assert.deepEqual(
  Array.from(grouped.y),
  Array.from(mixed.y)
);

// STATIC keeps coordinates unchanged.
assert.equal(grouped.x[1], 10);
assert.equal(grouped.y[5], 51);

// Per-element formula indices were not mixed up.
assert.equal(grouped.x[0], 0.5);  // LINEAR
assert.equal(grouped.x[2], 20.25); // DAMPED: 2*0.5*0.25

// Input is not mutated.
assert.equal(sample.x[0], 0);
assert.equal(sample.kind[2], DAMPED);
```

This test uses the exact same formula and operator order per entity, without a dataset-wide reduction. Thus, for the small numbers in the example, results match exactly.

For other kernels, especially when reduction order or float precision changes, define an **acceptable tolerance** rather than assuming bit-for-bit equality. Tests must also cover empty inputs, single-kind inputs, invalid kind codes, mismatched column lengths, and out-of-domain values.

## 10. Proving When Processing Order May Change

Splitting by variant usually **changes global order**:

```text
Original order:
  A(LINEAR), B(DAMPED), C(LINEAR), D(STATIC)

Post-grouping order:
  D(STATIC), A(LINEAR), C(LINEAR), B(DAMPED)
```

When computing `out[i]` **reads only stable inputs** and **writes only i's own output slot**, computations for distinct `i` are independent. We can compute in another order and write results back to original indices, provided:

- Each index belongs to exactly one group.
- No element reads another element's output during the same phase.
- There are no order-dependent side effects.
- No callbacks, exceptions, or business decisions observe execution order.
- Rounding and per-element formulas remain unchanged.

### 10.1. Counterexample: Financial Transactions

```text
Events on one account:
1. Deposit +100
2. Fee -30
3. Withdraw -80 (rule: reject if insufficient balance)
```

If we group "deposits," then "fees," then "withdrawals," changing order alters intermediate balances and rejection outcomes. Even when final numbers happen to match, you **cannot split by event type and reorder freely**.

### 10.2. Counterexample: Side Effects

```typescript
for (const command of commands) {
  if (command.type === "create") {
    await save(command);
  } else if (command.type === "notify") {
    await sendNotification(command);
  }
}
```

If `notify` depends on `create` having committed, moving all `notify` calls to a separate loop can send notifications before data exists. Branch splitting must pair with transaction/outbox models, dependencies, and barriers, not just array slicing.

### 10.3. Output Indices Must Preserve Identity

`order[p] = i` means the element at position `p` in the grouped list **came from position `i` in the input**. Never assume `p` is the entity ID. In ECS, when rows shift due to swaps/compaction, mappings from entity handles to dense rows must also update generation/lifecycle state separately.

## 11. Cost Model: Branch Savings May Not Cover Partitioning

Let:

- \(N\): number of input elements.
- \(K\): number of variants.
- \(P(N,K)\): time to count, group, and build indices.
- \(M(N)\): time for the mixed loop to run one computation pass.
- \(G(N)\): time for grouped kernels to run one computation pass **after indices exist**.
- \(F\): number of passes/frames executed on the same grouping.

Time model:

\[
T_{\mathrm{mixed}}\approx F\cdot M(N)
\]

\[
T_{\mathrm{grouped}}\approx P(N,K)+F\cdot G(N)
\]

Grouping pays off **in this model** when:

\[
P(N,K)<F\big(M(N)-G(N)\big)
\]

If \(G(N)\ge M(N)\), grouping yields no time advantage in this model, even if still useful for logic organization or separate scheduling.

If \(M(N)>G(N)\), the rough break-even point is:

\[
F_{\mathrm{break-even}}>
\frac{P(N,K)}{M(N)-G(N)}.
\]

**Do not use these formulas to predict exact speeds**: cache, allocators, JIT, branch prediction, concurrency, and access patterns cause quantities to vary with \(N\), type distribution, and environment.

### 11.1. Auxiliary Memory of Grouped Indices

`groupByKind` allocates `Uint32Array(N)`. For \(N=1\,000\,000\), the index payload is about **4 MB decimal**. It also reads `kind` twice, and kernel loops read the index array. In `moveGrouped`, output `x,y` are two Float64Array copies, requiring roughly \(16N\) payload bytes like the baseline.

If multiple kinds each hold an index copy of the full set, memory can grow faster than expected. Better to manage a shared **permutation/index registry**, versioned when classification changes.

### 11.2. Three Qualitative Cases

| Distribution | Likely mixed-loop efficiency | Grouped benefit needing proof |
| --- | --- | --- |
| 99% Linear, 1% other | Branch usually easy to predict | Regrouping every frame may be too expensive |
| Three kinds interleaved unpredictably | Branches can be harder to predict | Separate kernels may help if index cost isn't too high |
| Kinds stable across 1,000 frames | Mixed must choose kind every frame | One-time grouping/physical packing can be amortized |
| Kinds change every frame | Grouping must rebuild | Migration/partitioning may erase gains |
| Only a few elements per kind | Small loops, easy to fit in cache | Many groups add dispatch overhead |
| Data already sorted by kind | Branches predict well, contiguous data | Run specialized slices directly without building `order` |

## 12. When Must Data Move Physically Instead of Just Grouping Indices?

Grouped indices produce:

```text
Original data:
  x:  [x0 x1 x2 x3 x4 x5 ...]
  vx: [v0 v1 v2 v3 v4 v5 ...]

LINEAR list:
  [0,3,6,8,...]

Kernel:
  x[0], x[3], x[6], x[8], ...
```

Values `x[0], x[3], x[6]` **do not become contiguous by themselves**. They can span multiple cache lines. A SIMD kernel wanting bulk contiguous loads may still face gather/scatter.

**Physically grouped data** produces columns sorted by kind:

```text
Packed x:
  [x_static..., x_linear..., x_damped...]

Packed vx:
  [v_static..., v_linear..., v_damped...]

Packed sourceIndex:
  [original index of each packed row]
```

Now the LINEAR kernel runs on a **contiguous slice of packed arrays**, favoring stride, prefetching, and vectorization potential. However, the system pays the cost of:

- Copying/reordering initial data.
- Maintaining index or entity ID mappings.
- Moving data when an element changes kind.
- Restoring results to original API order if clients require it.
- Managing a single **source of truth** to avoid two unsynchronized mutable copies.

This bridges variant-based loop processing and **ECS archetypes/chunks**.

## 13. Packing Once by Variant into Contiguous SoA

Reuse `groupByKind` results to copy each column in the new order. All functions here reuse `MotionColumns`, `Positions`, `Grouping`, and constants `STATIC/LINEAR/DAMPED` defined earlier.

### 13.1. Packed Data and Each Row's Origin

```typescript
type PackedMotion = {
  sourceIndex: Uint32Array;
  starts: readonly [number, number, number, number];
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
};

function packByKind(data: MotionColumns): PackedMotion {
  // Validate shape using valid placeholder parameters.
  // Numeric input values must already pass boundary validation.
  validateShape(data, 0, 1);

  const { order, starts } = groupByKind(data.kind);
  const n = order.length;

  const packed: PackedMotion = {
    sourceIndex: order,
    starts,
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
  };

  for (let p = 0; p < n; p++) {
    const i = order[p];

    packed.x[p] = data.x[i];
    packed.y[p] = data.y[i];
    packed.vx[p] = data.vx[i];
    packed.vy[p] = data.vy[i];
  }

  return packed;
}
```

After this step, packed columns are **new buffers**, not aliasing source columns. `sourceIndex` stores the mapping to return results in initial order.

In a long-lived engine, store **entity IDs/handles** rather than source indices, which shift when entities are sorted, deleted, or compacted. Source indices here are valid only for the lifetime of a fixed input snapshot.

### 13.2. Specialized Contiguous Read/Write Kernels

```typescript
function advancePackedInPlace(
  packed: PackedMotion,
  dt: number,
  damping: number
): void {
  if (
    !Number.isFinite(dt) ||
    !Number.isFinite(damping) ||
    dt < 0 ||
    damping < 0 ||
    damping > 1
  ) {
    throw new RangeError("Invalid dt/damping");
  }

  const { x, y, vx, vy, starts } = packed;

  // STATIC [starts[0], starts[1]): coordinates unchanged.

  // LINEAR [starts[1], starts[2]): contiguous data.
  for (let p = starts[1]; p < starts[2]; p++) {
    x[p] = x[p] + vx[p] * dt;
    y[p] = y[p] + vy[p] * dt;
  }

  // DAMPED [starts[2], starts[3]).
  for (let p = starts[2]; p < starts[3]; p++) {
    x[p] = x[p] + (vx[p] * dt) * damping;
    y[p] = y[p] + (vy[p] * dt) * damping;
  }
}

function unpackPositions(packed: PackedMotion): Positions {
  const n = packed.sourceIndex.length;
  const x = new Float64Array(n);
  const y = new Float64Array(n);

  for (let p = 0; p < n; p++) {
    const i = packed.sourceIndex[p];
    x[i] = packed.x[p];
    y[i] = packed.y[p];
  }

  return { x, y };
}
```

Here `advancePackedInPlace` is **intentionally mutable** and fits only when a single owner holds write permission on the packed buffers. It updates coordinates across multiple frames. Do not concurrently call another function writing these columns without synchronization rules.

### 13.3. Verifying One Frame Against Baseline

```typescript
const packed = packByKind(sample);
advancePackedInPlace(packed, 0.5, 0.25);

const restored = unpackPositions(packed);
const reference = moveMixed(sample, 0.5, 0.25);

assert.deepEqual(
  Array.from(restored.x),
  Array.from(reference.x)
);
assert.deepEqual(
  Array.from(restored.y),
  Array.from(reference.y)
);
```

To compare across multiple frames, the baseline version must also start each subsequent frame from the **new coordinates** of the previous frame, keeping velocity/kind columns and taking the same number of steps. Do not compare a packed workspace advanced 100 frames against a baseline always computing from initial positions.

### 13.4. Strengths and Costs of Packed Storage

| Aspect | Grouped indices | Physically packed SoA |
| --- | --- | --- |
| Source data reads | Indirect via index | Contiguous within group slice |
| Initial build cost | Count + partition indices | Count + partition indices + copy columns |
| Extra memory | ~4N-byte index array | Indices + multiple column copies |
| Results in source order | Write directly to original index | Requires unpack/scatter or mapping |
| Running many frames | Can reuse indices if kinds stay constant | Can keep packed as source of truth |
| Entity changes kind | Update/rebuild index groups | Move row/chunk and update mapping |
| Contiguous vector load capability | Limited by gather/scatter | Usually more favorable |
| Correctness | Every index appears exactly once | Mapping and all columns must stay consistent |

If the computation is very light, **copying to pack may cost more than the computation itself**. If the same layout is scanned hundreds of times, investing in packed storage can pay back.

## 14. When Kinds Change: Grouping Is Not a Permanent Snapshot

Suppose `entity E5` initially belonged to `LINEAR`, then encountered friction and switched to `DAMPED`.

In an index list built on the previous frame, E5 is still in the LINEAR group. If code modifies `kind[E5] = DAMPED` without rebuilding/reindexing, the kernel applies the **wrong formula**.

Depending on structure:

- **Grouped index per frame:** rebuild after kinds change; easy to keep right, costs a pass.
- **Incrementally maintained group lists:** remove E5 from LINEAR, add to DAMPED; requires managing order, indices, and deletion.
- **Packed SoA:** move E5's columns to the DAMPED region, update mapping; swap-and-pop can be used.
- **ECS archetype:** update component set/signature, migrate entity between archetypes/chunks, update location.
- **Keep both kinds in one storage:** branch on dynamic state inside the kernel; accept some branching to avoid excessive migrations.

### 14.1. Value Changes Differ from Variant Changes

If a `DAMPED` particle gets a new velocity yet stays DAMPED, simply update `vx/vy` in place. No group migration needed.

If the variant kind changes, you must manage the **grouping structure**, because it dictates which kernel runs on the particle. This mirrors **value update vs. structural change** in ECS.

### 14.2. Never Use Packed Indices as Business IDs

During swap-and-pop or repacking, another entity's packed position can shift. Keep stable IDs with an `entityId → (group, row)` mapping; with reused slots, generational handles catch stale references. Neither APIs nor databases should treat current row numbers as durable identities.

## 15. ECS Connection: Processing by Archetype Instead of Per-Entity Checks

An ECS often has `Position`, `Velocity`, and tags or state fields describing behavior.

If storage keeps all entities in one shared table:

```text
Entity A: Position, Velocity, mode=LINEAR
Entity B: Position, Velocity, mode=DAMPED
Entity C: Position, Velocity, mode=LINEAR
...
```

`MovementSystem` may have to read `mode` and branch per row. An alternative design is:

```text
Archetype / group LINEAR:
  entityIds[], posX[], posY[], velX[], velY[]

Archetype / group DAMPED:
  entityIds[], posX[], posY[], velX[], velY[]

Static entities:
  need no Velocity or sit outside Movement query
```

Systems can run kernels on each homogeneous group, scanning contiguous columns. Potential gains include:

- Fewer per-variant branches inside hot loops.
- Fewer irrelevant entity columns read.
- Hot chunk data better fits in cache.
- Easier chunk-based batching across workers.
- Single-formula kernels favor vectorization.

### 15.1. Variant Changes Can Trigger Structural Migration

If `DampedTag` is added/removed to classify entities, the entity can migrate archetypes, forcing shared components to be copied/moved and updating locations and swapped entities.

If Linear ↔ Damped flips thousands of times per frame, migration costs can exceed the original branching cost. You may keep a single archetype and branch on state, or isolate fast-changing components in a separate pool.

### 15.2. Do Not Create Archetypes for Every Small Flag Combination

With \(m\) independent tags, theoretical signature combinations reach \(2^m\). Not every combination appears, yet many rare groups increase metadata/chunk fragmentation and query overhead.

A sensible choice is **separating variants with hot kernels and relatively stable lifetimes**, leaving minor or fast-changing flags as data inside components.

## 16. SIMD Needs a Homogeneous Kernel and Suitable Data

**SIMD (Single Instruction, Multiple Data)** lets a single vector instruction execute the same operation across multiple data lanes. Illustrative four-lane `float32` example:

```text
Vector X : [x0, x1, x2, x3]
Vector VX: [v0, v1, v2, v3]
dt      : [dt, dt, dt, dt]

Vector result:
  X + VX * dt
```

A LINEAR loop scanning contiguous `x[]` and `vx[]` fits this operation naturally. With AoS interleaving `x,y,vx,vy`, the compiler may need shuffle/gather or other steps. With grouped indices, `x[order[p]]` may also be non-contiguous.

**Do not assume writing two `for` loops guarantees hardware uses SIMD.** You must know the language, compiler, ISA, alignment, numeric types, data dependencies, and runtime optimization policy. A JavaScript JIT may optimize loops, yet TypeScript authors have no contract that this code emits specific SIMD instructions.

### 16.1. How Does a SIMD Loop Handle Remainders?

If a vector processes \(W\) elements per pass and a group has \(N\) elements, there are typically:

- \(\lfloor N/W\rfloor\) full vector passes.
- \(N\bmod W\) elements in the **tail** needing a scalar loop or mask.

For example, with \(N=19\), \(W=8\): two vectors handle 16 elements, leaving 3 tail elements.

Do not read/write past bounds to "round up to a full vector." Tail handling is part of the memory contract.

### 16.2. SIMD Width Differs from Cache Line Size

Vector widths can be 128, 256, 512 bits, or scalable; cache lines can have a different size. Do not equate "one SIMD load" with "one cache miss" or "one cache line." Data movement across memory tiers depends on layout and architecture.

## 17. Masks, Predication, and Branchless Code Do Not Always Replace Grouping

Another technique computes lanes while keeping results only for lanes of a certain kind.

Model:

```text
kind:        [LINEAR, DAMPED, LINEAR, STATIC]
linearMask:  [true,   false,  true,   false]
dampedMask:  [false,  true,   false,  false]

Compute LINEAR candidate vector
Compute DAMPED candidate vector
Select values by mask
```

This lets SIMD handle mixed sets **if the ISA and kernel allow masked execution/select**. Trade-offs exist:

1. You may **compute all branches** before selecting results, spending extra operations.
2. Some computations are invalid on unselected lanes, e.g., division by zero, invalid memory reads, or exceptions.
3. Side effects must not happen on non-matching lanes.
4. Combining multiple variants increases register pressure and code complexity.
5. Compilers may emit branches even when source uses conditional operators.

### 17.1. Limited Scalar Branchless Example

```typescript
const selected = condition ? candidateA : candidateB;
```

This statement **does not guarantee branchless machine code**. JavaScript evaluates only the selected branch, while the CPU/JIT chooses machine instructions. It cannot unconditionally be replaced by:

```typescript
// Careful: computing both A and B can change semantics.
const a = calculateA();
const b = calculateB();
const selected = condition ? a : b;
```

If `calculateB()` throws or mutates data when `condition=true`, the two snippets are not equivalent. **Branchless optimization must not execute side effects from untaken branches.**

### 17.2. CPU SIMD vs. GPU Divergence

On GPUs, lane/thread groups typically execute under SIMT mechanisms, where heterogeneous branching within a group causes divergence. This resembles the desire to group elements by kernel, yet **GPU divergence should not be equated with CPU branch prediction**.

A layout friendly to CPU SIMD is not automatically optimal for GPUs, which involve memory coalescing, shared memory, occupancy, and distinct scheduling.

## 18. Pre-Partitioned Data: Dispatch Once per Chunk

You do not necessarily rebuild a permutation every frame. If the source **is already stored as homogeneous-kind chunks**, the system can invoke the kernel once per chunk.

```typescript
type MotionChunk =
  | Readonly<{
      kind: "linear";
      x: Float64Array;
      y: Float64Array;
      vx: Float64Array;
      vy: Float64Array;
    }>
  | Readonly<{
      kind: "damped";
      x: Float64Array;
      y: Float64Array;
      vx: Float64Array;
      vy: Float64Array;
      damping: number;
    }>
  | Readonly<{
      kind: "static";
      x: Float64Array;
      y: Float64Array;
    }>;

function processChunk(
  chunk: MotionChunk,
  dt: number
): void {
  // Illustrative example: arrays belong to a caller-owned workspace.
  switch (chunk.kind) {
    case "static":
      return;

    case "linear": {
      for (let i = 0; i < chunk.x.length; i++) {
        chunk.x[i] += chunk.vx[i] * dt;
        chunk.y[i] += chunk.vy[i] * dt;
      }
      return;
    }

    case "damped": {
      for (let i = 0; i < chunk.x.length; i++) {
        chunk.x[i] +=
          (chunk.vx[i] * dt) * chunk.damping;
        chunk.y[i] +=
          (chunk.vy[i] * dt) * chunk.damping;
      }
      return;
    }
  }
}
```

The code assumes chunks are pre-validated: arrays share **the same length**, `dt` and `damping` are finite and in range, all numeric elements are valid, and buffers are not mutated by another worker. A production implementation should enforce these invariants **when creating/receiving chunks**, avoiding processing a chunk with mismatched column lengths.

`Readonly<MotionChunk>` restricts property reassignment only at compile time; underlying typed arrays remain mutable. `processChunk` **intentionally mutates buffers in place**. Clear ownership and synchronization barriers are required when publishing snapshots.

### 18.1. Dispatching Once Does Not Mean Zero Branches

`switch(chunk.kind)` still exists, yet each chunk may hold hundreds or thousands of elements. Branch selection cost is amortized across **many elements**. Actual gains still depend on chunk size, occupancy, locality, and scheduler behavior.

### 18.2. Avoid Creating Overly Small Chunks

If each chunk holds one element, you merely move branch cost from the loop into a per-element function call/dispatch, plus metadata. Good chunk sizes align with:

- Working set / cache budget.
- Entity count sharing the same variant.
- Vector width and tail handling.
- Scheduler/worker granularity.
- Add/remove/migration cost between groups.
- Load imbalance across variants.

## 19. When Conditions Are Not Mutually Exclusive

A common mistake is seeing several `if` statements and immediately converting them into an exclusive `enum`.

Example:

```typescript
if (isVisible[i]) {
  writeRenderData(i);
}
if (needsAudit[i]) {
  writeAuditEvent(i);
}
if (hasAlert[i]) {
  scheduleAlert(i);
}
```

An entity can satisfy **all three** conditions; these are not three mutually exclusive variants.

You could split into three systems/loops, but then you must ask:

- Can each system run independently?
- Does render/audit/alert ordering matter?
- Do they share a mutable output or resource?
- Must three separate active lists be maintained?
- What is the cost of building/synchronizing those lists?

### 19.1. Grouping by Bitmask of Condition Sets

If conditions are independent and few, one approach represents flags as a bitmask and groups by signature. However, \(m\) flags can yield up to \(2^m\) combinations. Too many groups erode batching gains.

**Create exclusive variants only when the contract genuinely says each element takes exactly one kernel in that phase.**

### 19.2. Multiple Passes Can Increase Memory Traffic

The original loop reads one record and performs three actions. Splitting into three full-scan loops may read the same fields three times, increasing memory cost. Branch savings must outweigh those extra scans.

If each variant has a **small, pre-maintained active list**, three loops can read only relevant elements, reducing total work. Conversely, scanning the whole dataset three times every frame just to filter is rarely worth it.

## 20. Branch Prediction and Locality Often Interact

Splitting kernels is not just about "fewer `if`s." A well-structured system can improve:

- **Instruction locality:** executing a specialized code block contiguously.
- **Data locality:** storing a group's hot fields near each other.
- **Prefetching:** creating regular-stride address streams.
- **Vectorization:** uniform formulas and types across elements.
- **Working set:** skipping columns or entities unneeded by a kernel.

Yet downsides also exist:

- Rebuilding groups adds scan passes and allocations.
- Indirection/gather makes data less sequential.
- Moving between groups can thrash hot caches and update multiple indices.
- Small groups incur function-call and tail overhead.
- Sorting or classifying can break important processing order.
- Skipping measurements can yield "optimizations" slower than the baseline.

### 20.1. Avoid Reasoning Solely from Branch Counts in Source Code

The same `if` can compile into a branch, conditional move, or vector select depending on compiler/ISA. Data distribution can make the predictor very accurate. A polymorphic dispatch can also be JIT-inlined when shapes stay monomorphic.

What matters is **measuring time, cache metrics, branch events (if available), and correctness**. Never assume replacing `switch` with a function table is faster; indirect calls can also inhibit inlining.

## 21. Maintaining Grouped Data Across Passes: Source of Truth and Versions

A grouping built at time \(t_0\) stays valid only if:

- Entity count has not changed in a way affecting source indices.
- `kind` has not changed, or all changes were synced into the grouping.
- Source index/ID mappings remain valid.
- Packed data is updated in place consistently.
- Other consumers do not mutate a derived copy without informing the source of truth.

Example:

```text
frame 0:
  kind[E3] = LINEAR
  packed row 17 belongs to LINEAR

frame 1:
  gameplay changes kind[E3] = DAMPED

If packed does not move E3:
  LINEAR kernel still processes E3 with the old formula.
```

A system might maintain:

```text
sourceOfTruth: packed SoA
location[EntityHandle] = (variant, chunk, row)
variantVersion = n
```

When a kind changes, update structural mappings at a barrier. A UI snapshot is generated from the post-commit source rather than holding a separate freely mutable `kind[]`.

### 21.1. Versioning Group Indices

If grouping derives from a snapshot entity set, store a `generation/frameVersion`. Before reusing groups, verify the input version matches. This detects stale groupings, though it **does not replace maintaining valid mappings**.

### 21.2. Never Delete by Index When Entities Have Lifecycles

In ECS, dense rows shift via swap-and-pop. When enqueuing a kind change, store a generational **EntityHandle** rather than the current packed slot. At the structural barrier, the engine resolves the handle, verifies it is alive, and then migrates it.

## 22. Preserving Order, Errors, and Determinism

Three distinct aspects require verification.

### 22.1. Result Ordering

`moveGrouped` writes to `outX[i]` and `outY[i]` by **source index**, so even if DAMPED computes after LINEAR, the output array matches input entity order. `unpackPositions` likewise uses `sourceIndex` to restore order.

If code simply `push`es each group's results into a new array, order becomes `STATIC → LINEAR → DAMPED`. That is acceptable only if the output contract allows kind-grouped order or supplies an explicit mapping.

### 22.2. Error and Callback Ordering

Baseline `moveMixed` detects an invalid kind code when reaching that index. `moveGrouped` inspects all `kind` values during the grouping pass **before performing any math**.

If functions are pure without side effects and never publish partial outputs, both reject bad inputs, yet **throw timing and prior work differ**. If kernels log, invoke callbacks, or write to a DB, the difference becomes observable.

A safer design is:

1. Validate untrusted data at a **separate boundary**.
2. Group only contracted data.
3. Keep kernels pure or use local mutation with a clear owner.
4. Publish results after all groups finish and postconditions hold.
5. Define event/callback ordering explicitly instead of relying on arbitrary group order.

### 22.3. Reduction Determinism

If per-element kernels are independent, changing execution order preserves per-element results. However, when aggregating:

\[
S=\sum_i x_i
\]

with binary floating-point numbers, changing addition order can alter results due to non-associativity:

\[
(a+b)+c \ne a+(b+c)
\]

at the bit level. Running reductions by group can also change addition order. If exact reproducibility is required, design reduction rules, numeric types, and partial-total merge order. For currency using exact integer/decimal contracts, still check range overflow and rounding rules.

Never claim "all grouping strategies are strictly equivalent" when reductions or side effects are present.

## 23. Buffer Ownership and Phased Mutation

SoA data for hundreds of thousands of entities can update fast via mutable loops. However, **write permissions should be bounded**:

```mermaid
flowchart LR
    A["Validated input snapshot"] --> B["Pack/lookup owned by phase"]
    B --> C["Group kernels read/write disjoint slices"]
    C --> D["Verify invariants and finalize"]
    D --> E["Publish snapshot/DTO"]
```

`moveMixed` and `moveGrouped` return new outputs without mutating inputs. `advancePackedInPlace` mutates a packed workspace to avoid allocating output buffers every frame. Both styles can be valid if the interface clearly states:

- Which functions copy and which mutate in place.
- Who the sole owner of a mutable region is.
- Whether views/`subarray`s may alias.
- When consumers may read a new snapshot.
- Whether a mid-pass failure can leave partial state.

### 23.1. Internal Mutation Is Not Automatically Atomic

If a kernel updates 100,000 elements and fails at element 80,000, the workspace may already be mostly mutated. If all-or-nothing is required, compute into a temporary output and commit after validation, or use appropriate rollback.

A temporary buffer in that case **is not pointless copying**: it protects the observable state contract.

### 23.2. Avoiding Accidental Input/Output Aliasing

`Float64Array.subarray()` shares backing memory with its source. If outputs must be independent snapshots, allocate a new buffer or use `slice()`. For zero-copy optimization, explicitly transfer or restrict ownership rather than marking types `Readonly` in TypeScript and assuming runtime immutability.

## 24. Multiple Workers: Grouping Aids Scheduling, Not Race Safety

Once grouped kernels exist, chunks in each group can be distributed across workers:

```text
LINEAR:
  worker 0 → chunk L0
  worker 1 → chunk L1

DAMPED:
  worker 2 → chunk D0
  worker 3 → chunk D1
```

Prerequisites:

- Each worker writes to a **disjoint output region** or uses contracted synchronization.
- Shared read inputs remain immutable during the compute phase.
- No worker scans a chunk while another moves/reallocates it.
- Structural changes apply at a barrier after workers complete.
- Partial reductions merge in an order satisfying determinism requirements.

### 24.1. False Sharing vs. Data Races

Two workers might modify distinct cells on the same cache line, causing coherence traffic called **false sharing**. This can reduce throughput even when workers never touch the same cell logically.

If both modify the same cell without synchronization, that is a **data race / concurrency safety violation**. Padding or aligning chunks to cache lines can mitigate false sharing, yet cannot replace atomics/locks/ownership for data races.

### 24.2. Load Balancing Across Variants

If 99% of entities are LINEAR, giving all of LINEAR to one worker and DAMPED to another causes imbalance. Split each group into **multiple moderately sized chunks** dispatched by a scheduler while keeping specialized kernel code.

Do not split down to one entity per chunk: scheduling and synchronization overhead will outweigh gains.

## 25. Comparing with a Full-Pipeline Cost Model

A system choosing layouts should account for all three stages:

\[
T_{\mathrm{total}}
=
T_{\mathrm{prepare}}
+
T_{\mathrm{process}}
+
T_{\mathrm{publish}}
\]

For a mixed loop, `prepare` can be near zero. For grouped indices, `prepare` includes counting/scattering. For packed storage, it adds copying data and updating mappings. For ECS, cross-frame **migration cost** may arise.

`publish` also matters: if the API expects results in original ID order, packed storage must scatter/unpack or expose a mapped view.

### 25.1. Hypothetical Break-Even Example

Suppose from **real measurements on a specific machine** (numbers below are arithmetic illustrations only, not benchmarks):

- Building groups takes 12 ms.
- Mixed kernel takes 5 ms/frame.
- Grouped kernel after building takes 4 ms/frame.

If groups stay unchanged for 20 frames:

\[
T_{\mathrm{mixed}}=20\times5=100\ \mathrm{ms}
\]

\[
T_{\mathrm{grouped}}=12+20\times4=92\ \mathrm{ms}
\]

Theoretical savings: 8 ms total over 20 frames. If reused for only 5 frames:

\[
T_{\mathrm{mixed}}=25\ \mathrm{ms},\quad
T_{\mathrm{grouped}}=12+20=32\ \mathrm{ms}.
\]

Grouping is slower. The lesson is **account for reuse count**, not just kernel speeds once groups already exist.

### 25.2. Bytes Moved and Auxiliary Memory

For one million entities, four `Float64Array` columns `x,y,vx,vy` take about:

\[
4\times 1\,000\,000\times8
=32\,000\,000\ \mathrm{bytes}
\]

excluding `kind[]`. Packing into four new columns can temporarily hold an extra **~32 MB of payload**, plus at least **4 MB** for index mappings while both source and packed coexist.

If packed storage becomes the long-lived source of truth, the original can be freed once no consumers remain; keeping two mutable copies in parallel can cost more RAM and sync work than it saves.

**Do not equate payload bytes with actual DRAM traffic**: caching, prefetching, write-allocate/write-back, and reuse affect traffic at every tier.

## 26. Controlled Benchmarks: Same Data, Same Results

To test whether splitting variants pays off, benchmark:

1. `moveMixed`: select kind in a single loop.
2. `moveGrouped`: build groups each pass and run indexed kernels.
3. `packByKind` + `advancePackedInPlace`: pay pack once, run many frames, unpack if needed.

Never measure only `advancePackedInPlace` while omitting packing cost and claim the whole system is faster if production actually repacks every frame.

### 26.1. Generating Reproducible Data

```typescript
type Distribution =
  | "random"
  | "blocks"
  | "mostly-linear";

function makeWorkload(
  n: number,
  distribution: Distribution
): MotionColumns {
  if (
    !Number.isSafeInteger(n) ||
    n < 0 ||
    n > 0xffffffff
  ) {
    throw new RangeError("Invalid n");
  }

  const kind = new Uint8Array(n);
  const x = new Float64Array(n);
  const y = new Float64Array(n);
  const vx = new Float64Array(n);
  const vy = new Float64Array(n);

  let state = 123456789;

  for (let i = 0; i < n; i++) {
    // Simple PRNG for reproducible benchmarking,
    // not for cryptography or security.
    state =
      (Math.imul(state, 1664525) + 1013904223) >>> 0;

    if (distribution === "random") {
      kind[i] = state % 3;
    } else if (distribution === "blocks") {
      kind[i] = Math.floor(i / 512) % 3;
    } else {
      kind[i] = state % 100 < 98
        ? LINEAR
        : state % 2 === 0
          ? STATIC
          : DAMPED;
    }

    x[i] = i % 101;
    y[i] = i % 67;
    vx[i] = (i % 11) - 5;
    vy[i] = (i % 7) - 3;
  }

  return { kind, x, y, vx, vy };
}
```

These distributions test three hypotheses:

- **Random:** interleaved kinds are harder to predict (with no guarantee on specific CPU branch miss rates).
- **Blocks:** many contiguous same-kind entities; predictors perform well and original data has good locality.
- **Mostly-linear:** nearly all entities hit the same kernel; grouping may be unnecessary.

### 26.2. Verifying Results Before Measuring

```typescript
const input = makeWorkload(4097, "random");

const expected = moveMixed(input, 0.25, 0.8);
const actual = moveGrouped(input, 0.25, 0.8);

assert.deepEqual(
  Array.from(actual.x),
  Array.from(expected.x)
);
assert.deepEqual(
  Array.from(actual.y),
  Array.from(expected.y)
);

const workspace = packByKind(input);
advancePackedInPlace(workspace, 0.25, 0.8);
const unpacked = unpackPositions(workspace);

assert.deepEqual(
  Array.from(unpacked.x),
  Array.from(expected.x)
);
assert.deepEqual(
  Array.from(unpacked.y),
  Array.from(expected.y)
);
```

`4097` is intentionally **not divisible** by common vector/chunk widths. It tests final indices/tails alongside empty and single-kind cases.

### 26.3. Measuring Grouped and Mixed End-to-End for One Pass

```typescript
function timePositions(
  label: string,
  run: () => Positions,
  repetitions: number
): void {
  if (
    !Number.isSafeInteger(repetitions) ||
    repetitions < 1
  ) {
    throw new RangeError("Invalid repetitions");
  }

  let checksum = 0;

  // Preliminary warm-up, not a complete benchmark protocol.
  for (let i = 0; i < 3; i++) {
    const r = run();
    checksum += r.x[0] ?? 0;
  }

  const started = performance.now();

  for (let i = 0; i < repetitions; i++) {
    const r = run();
    checksum += r.x[0] ?? 0;
    checksum += r.y[r.y.length - 1] ?? 0;
  }

  const elapsedMs = performance.now() - started;

  console.log({
    label,
    elapsedMs,
    perRunMs: elapsedMs / repetitions,
    checksum,
  });
}

const benchInput = makeWorkload(200_000, "random");

timePositions(
  "mixed",
  () => moveMixed(benchInput, 0.25, 0.8),
  15
);

timePositions(
  "grouped (including grouping)",
  () => moveGrouped(benchInput, 0.25, 0.8),
  15
);
```

This uses `performance.now()` where supported and is an **illustrative benchmark harness**. Results cannot be predicted without running on real hardware. It includes output creation; for `moveGrouped`, it also includes building `order`. This suits comparing **regrouping every time**.

### 26.4. Comparing Multiple Frames Correctly

```typescript
function simulateMixedFrames(
  initial: MotionColumns,
  frames: number,
  dt: number,
  damping: number
): Positions {
  let currentX = initial.x;
  let currentY = initial.y;

  for (let frame = 0; frame < frames; frame++) {
    const next = moveMixed(
      {
        kind: initial.kind,
        x: currentX,
        y: currentY,
        vx: initial.vx,
        vy: initial.vy,
      },
      dt,
      damping
    );
    currentX = next.x;
    currentY = next.y;
  }

  return { x: currentX, y: currentY };
}

function simulatePackedFrames(
  initial: MotionColumns,
  frames: number,
  dt: number,
  damping: number
): Positions {
  const packed = packByKind(initial);

  for (let frame = 0; frame < frames; frame++) {
    advancePackedInPlace(packed, dt, damping);
  }

  return unpackPositions(packed);
}

const sharedInput = makeWorkload(1024, "blocks");
const byMixed = simulateMixedFrames(
  sharedInput, 10, 0.125, 0.75
);
const byPacked = simulatePackedFrames(
  sharedInput, 10, 0.125, 0.75
);

assert.deepEqual(
  Array.from(byMixed.x),
  Array.from(byPacked.x)
);
assert.deepEqual(
  Array.from(byMixed.y),
  Array.from(byPacked.y)
);
```

Both functions simulate from the **same initial snapshot**, over the same frame count, using identical parameters. `simulatePackedFrames` includes pack and unpack; if a real application keeps packed data as the source of truth and publishes only after many frames, measure stages separately to see where time goes.

In production, frame counts, kind distributions, and velocities can vary, so measurements must also include **migration cost when kinds change**, not just steady state.

### 26.5. Metrics to Measure

| Metric | Question |
| --- | --- |
| End-to-end latency | Is the overall phase/frame faster? |
| Throughput | True entities processed per second? |
| Branch mispredictions | Are unpredictable branches the bottleneck? (if profiler supports) |
| Instructions/cycles | Do specialized kernels execute with lower cost? |
| L1/LLC misses | Does grouping increase indirect lookups? |
| Memory bandwidth | Does copying/packing cause extra traffic? |
| Peak memory/allocations | Do group buffers exceed budget? |
| Query/migration cost | How much structural churn do kind changes cause? |
| Worker utilization | Does group splitting cause load imbalance? |
| Correctness | Are all IDs, values, and contracted ordering right? |

**An L1 miss does not equal a DRAM access**; use counters at the appropriate tier before inferring external memory traffic.

## 27. Common Misconceptions

**"Loops with `if` are always slow."** No. Branches may be predictable or compiler-optimized. For small datasets, mixed loops are often simple and efficient.

**"Splitting into multiple loops gives automatic SIMD."** No. You need suitable layout, compiler/ISA support, and no vectorization-blocking dependencies.

**"Having per-kind index arrays makes elements of that kind adjacent in RAM."** No. Grouped indices still read source data indirectly; packed storage is needed for truly contiguous columns.

**"Partitioning gives benefits for free."** No. It reads data, builds indices, allocates memory, and may need per-frame updates.

**"Stable grouping preserves global execution order."** No. It preserves relative order only **within each group**. Order across groups changes.

**"Every per-item calculation can be reordered freely."** Not if there is shared state, side effects, exception order, reductions, or order-dependent transactions.

**"A SIMD mask is always cheaper than a branch."** No. Masks can evaluate untaken paths, consume extra resources, and fail to suppress all errors/side effects.

**"Changing kind only requires updating the `kind` byte."** Not if groupings/indices/archetypes were built from old kinds; classification structures must be updated accordingly.

**"Every entity always has exactly one variant kind."** Only when the domain contract defines it so; multiple conditions can be true simultaneously.

**"Omitting `STATIC` from kernels means never touching them."** Not if every frame scans all entities to rebuild group lists; to avoid that, maintain an active set.

**"Using SoA guarantees zero CPU cache misses."** No. Data can still exceed cache and hit prefetch/TLB/bandwidth constraints.

**"Grouped code winning a microbenchmark means the whole product is faster."** No. Account for pack/migrate, output mapping, scheduler, I/O, and maintenance costs.

**"Many variants mean creating many archetypes."** No. Too many small groups increase fragmentation, metadata, and structural churn.

## 28. Checklist Before Splitting Loops

| Question | What to verify |
| --- | --- |
| **Data** | Do variants have a valid, clear discriminant? Are conditions truly mutually exclusive? |
| **Workload** | How many entities, how many variants, what share does each hold? |
| **Independence** | Can elements be reordered? Are there reductions/side effects/shared state? |
| **Result order** | Is output needed in input-index, entity-ID, or group order? |
| **Group prep** | Rebuilt every frame or maintained long-term? |
| **Layout** | Indirect index arrays or contiguous packed SoA? |
| **Kind changes** | Are mappings/versions/structural barriers updated when variants change? |
| **SIMD** | Uniform kernel formula, contiguous data, tail handling, and compatible numeric semantics? |
| **Ownership** | Who mutates buffers, who holds snapshots, are there writable aliases? |
| **Concurrency** | Which chunk/worker writes which slices? Any false sharing? |
| **Errors** | Do error order and partial outputs uphold the contract? |
| **Performance** | Did you measure partition, migration, processing, publish, and peak memory? |
| **Correctness** | Verified outputs across multiple kind distributions and frame counts? |

If most elements share a short formula, variants are fairly uniform, and there is no evidence branches are a bottleneck, **keeping one simple loop is completely reasonable**.

## 29. Practice Exercises

### Exercise 1: Identifying True Variants

An engine has three boolean fields: `visible`, `auditable`, and `alerting`. One entity can enable all three simultaneously.

**Task:** Can these become an exclusive three-value enum to split loops? If not, propose how to organize passes and what ordering conditions to check.

**Hint:** Three independent flags do not form a single exclusive choice; you can use separate systems or bitmask groups while preserving all valid operations.

### Exercise 2: Manual Stable Grouping

Given:

```text
kind: [2,1,0,2,1,0,2,1]
index: 0 1 2 3 4 5 6 7
```

**Task:** Write `order` and `starts` when grouping into STATIC, LINEAR, DAMPED while preserving original order within each group.

**Hint:** STATIC has indices 2,5; LINEAR has 1,4,7; DAMPED has 0,3,6. `order=[2,5,1,4,7,0,3,6]` and `starts=[0,2,5,8]`.

### Exercise 3: Byte Cost of Index Grouping

One million entities, each index stored in a `Uint32Array`.

**Task:** Compute the payload size of the index table excluding metadata; explain why grouped indices do not make `x[]` contiguous by kind.

**Hint:** \(1\,000\,000\times4=4\,000\,000\) bytes (4 MB decimal). The table holds logical indices pointing to data still in its original slots.

### Exercise 4: Checking Formulas and Output Mapping

With `x=10`, `vx=4`, `dt=0.5`, and `damping=0.25`:

**Task:** Compute `x'` for LINEAR and DAMPED; explain why results must be written back to **original indices** when using grouped indices.

**Hint:** LINEAR: \(10+4\times0.5=12\). DAMPED: \(10+(4\times0.5)\times0.25=10.5\).

### Exercise 5: Proving Hazardous Reordering

An account has deposit, withdrawal, and fee events with a rule rejecting insufficient balances.

**Task:** Give a counterexample where grouping events by type alters the result compared to original order; propose an optimization that preserves dependent order.

**Hint:** Operations must run in order **per account** with explicit dependencies/transactions. You can partition by account if accounts are independent, keeping per-account order intact.

### Exercise 6: Distinguishing Grouped Indices and Packed SoA

A LINEAR list has indices `[0,100,200,300]` into a `Float64Array`.

**Task:** Why can the kernel loop still suffer many cache misses? If packing those four elements, what mapping must be kept to return output to the right slots?

**Hint:** Addresses sit far apart, potentially on separate cache lines. Keep `sourceIndex` or entity ID → packed row.

### Exercise 7: Computing the Break-Even Point

A grouping step costs 8 ms. The mixed kernel costs 4 ms/pass; grouped kernels after grouping cost 3 ms/pass. Groups stay fixed across many passes.

**Task:** At least how many passes are needed for grouped total time to be **less than** mixed?

**Hint:** \(8+3F<4F\) so \(F>8\); at least 9 passes, assuming stable timings and no extra publish cost.

### Exercise 8: SIMD Tail

A kernel uses an 8-lane vector and has 27 elements of the same kind.

**Task:** How many full vectors and how many tail elements? Name two tail-handling strategies.

**Hint:** Three vectors handle 24 elements, leaving three; use a scalar loop or mask if ISA-supported and safe.

### Exercise 9: Switching Variants in ECS

E5 is in the LINEAR archetype. An event switches E5 to DAMPED mid-frame.

**Task:** List mappings and data regions that must update; explain why editing `kind[E5]` alone fails.

**Hint:** Move components/chunk, update E5's location and any swapped entity, preserve shared data; publish only at a barrier.

### Exercise 10: Branch Prediction Is Not the Only Answer

Two datasets each have one million elements: A is 99% LINEAR, B is nearly uniform across all three kinds.

**Task:** State performance hypotheses for mixed/grouped and propose metrics to separate branch effects from memory locality.

**Hint:** Measure end-to-end time, branch events, cache misses, memory bandwidth, allocations, and verify matching outputs.

### Exercise 11: Multiple Workers and Write Ownership

Two workers receive distinct output indices whose destination addresses fall in the same cache line.

**Task:** Distinguish data races from false sharing; propose chunk partitioning and sync mechanisms before publishing.

**Hint:** Disjoint writes avoid one logical conflict, yet cache lines still contend for coherence; split larger regions with a barrier, measure before padding.

### Exercise 12: Designing a Proper Benchmark

You have `moveMixed`, `moveGrouped`, and `advancePackedInPlace`.

**Task:** Plan measurements for per-frame grouping vs. retaining groups across 1,000 frames. State what must be included in total time and how to ensure consistent outputs.

**Hint:** Include count/scatter/pack, kernels, migrations if kinds change, unpack/publish when needed; compare outputs by ID across equal frame counts and initial inputs.

## 30. Key Takeaways

**Separating variant handling from multi-condition loops** is a data- and task-organization technique: instead of picking a kernel per element, group elements sharing a processing contract and run a specialized kernel per group.

Three decisions to keep distinct:

1. **Keep a mixed loop** when work is small, branches are predictable, variants churn often, observable order is mandatory, or grouping cost isn't justified.
2. **Group indices** when independent elements can be reordered and you want to avoid repeated dispatch, knowing data reads may remain indirect and non-contiguous.
3. **Physically group data** when data spans many passes and hot kernels need locality/SIMD; in exchange for packing, migration, ID mapping, and ownership costs.

Non-negotiable invariants:

- **Variant contracts:** kinds must be explicit; never confuse independent flags with an exclusive enum.
- **Identity:** group index / dense row is not entity ID; outputs must restore the order/keys callers expect.
- **Correctness:** reorder only when independent; preserve side-effect order, error handling, reductions, and numeric precision.
- **Ownership:** mutate buffers only with a clear owner; apply structural changes at barriers when iterators/workers exist.
- **Real performance:** measure group prep, kernels, maintenance, and publishing; never measure one clean snippet and extrapolate to the whole system.

This is the mindset of **DATA_ORIENTED_PROGRAMMING**: start from data and contracts, choose the right unit of work, and organize loops, SoA, ECS, batching, and SIMD around **cases with uniform computation**. A good result is not merely fewer branches, but a system with **correct identity, clear ownership, easy testability, and proven gains on measured workloads**.
