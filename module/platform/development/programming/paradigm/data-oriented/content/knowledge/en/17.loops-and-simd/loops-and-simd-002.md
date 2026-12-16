# Reducing Branching by Grouping Data

In a loop processing many elements, an `if` statement is sometimes costly not because of the comparison itself, but because the CPU must predict **which branch will execute** and because elements within the same batch have to go through **different formulas**. If data randomly interleaves multiple processing kinds, the processor may struggle to predict the instruction stream; the compiler also has a harder time turning the loop into uniform vector operations.

A technique from **Data-Oriented Design** is **grouping elements that share the same processing path**, then running each transformation over a homogeneous group. Instead of checking the element kind on every iteration of the hot loop, we check it during a **classification** step and then run specialized loops. This can improve branch predictability and create favorable conditions for batching/SIMD. However, **grouping also has a cost**: scanning to classify, building indices, copying or permuting data, and restoring result order.

This lesson belongs to the **Loops and SIMD** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Its content aligns with the module's goals: starting from data and transformations, keeping contracts explicit, limiting mutation, considering memory layout, locality, ECS, batch processing, and SIMD. The focus is not "deleting every `if`," but **when to turn a per-element branch into a data-level grouping decision**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **branch prediction**, **branch misprediction**, and why data distribution affects loop performance.
2. Distinguish three processing approaches: a single branched loop, multiple loops over **group index lists**, and **contiguous per-group data regions**.
3. Choose how to group based on the field governing the operation: kind, state, component, value range, or validity.
4. Design classification and result-updating functions **without losing IDs, inverting meaningful order, or altering side effects**.
5. Understand the relationship with **AoS/SoA, SIMD masks, vector tails, ECS archetypes**, and their limitations.
6. Estimate classification/permutation costs and recognize when **data changes too frequently**, making the optimization not worthwhile.
7. Benchmark across different group distributions, verifying both correctness and **end-to-end** time.

## 2. What Does a Multi-Branch Loop Do?

Suppose we simulate agents in three motion modes:

- `still`: stationary, position and velocity unchanged.
- `cruise`: moving at constant velocity.
- `accelerate`: update velocity by acceleration, then update position using the new velocity.

Each agent has `id`, `mode`, `x`, `vx`, and `ax`. A straightforward loop can be written as follows:

~~~typescript
for (const unit of units) {
  if (unit.mode === "still") {
    // No change.
  } else if (unit.mode === "cruise") {
    // new x = x + vx * dt
  } else {
    // new vx = vx + ax * dt
    // new x = x + new vx * dt
  }
}
~~~

This update function may still be **correct and fast enough**. An issue arises only if it is a very hot loop, the element count is large, and branches contribute significant cost according to profiling.

### Same Element Count, Different Order

~~~text
Scattered data:
  still, accelerate, cruise, still, cruise, accelerate, ...

Grouped data:
  still, still, still, cruise, cruise, cruise,
  accelerate, accelerate, accelerate, ...
~~~

In the homogeneous-group case, the CPU encounters **identical decisions consecutively**. In the unpredictable scattered case, branches may continuously flip direction; when mispredicted, the CPU must discard part of its speculative execution and reload the proper instruction stream.

**There is no rule that "interleaved is guaranteed slow"**: modern branch predictors can learn repeating patterns, including some interleaved ones. A random distribution near 50/50 probability is usually harder to predict than a branch that is almost always taken, yet results still depend on the CPU, machine code, and data.

### Before and After Diagram

~~~mermaid
flowchart LR
    A["Multi-mode data"] --> B["Single loop"]
    B --> C{"mode?"}
    C --> D["still"]
    C --> E["cruise"]
    C --> F["accelerate"]
    G["Multi-mode data"] --> H["Classify once"]
    H --> I["still group"]
    H --> J["cruise group"]
    H --> K["accelerate group"]
    I --> L["Specialized loops"]
    J --> L
    K --> L
~~~

The second approach **does not eliminate the type decision**; it **moves the decision to the grouping step** so the hot processing becomes more uniform.

## 3. Understanding Branch Prediction Properly

Conceptually, upon encountering a conditional branch, the CPU can guess the execution direction to keep the pipeline busy. If guessed right, execution continues smoothly. If guessed wrong, part of the speculative work must be squashed and the pipeline may take time to recover.

| Term | Practical meaning |
| --- | --- |
| **Conditional branch** | A decision changing control flow, e.g., jumping to `cruise` handling code. |
| **Branch predictor** | Hardware mechanism predicting which direction a branch will take. |
| **Misprediction** | Incorrect prediction requiring execution-flow recovery. |
| **Branchless code** | Code avoiding certain control branches, possibly using selects, masks, or arithmetic. |
| **Homogeneous batch** | A group where most elements use the same computation or code path. |

You should not attribute every speed difference to branch prediction. Grouped data can also alter the **working set**, cache accesses, function call counts, allocations, and compiler optimization opportunities.

**The question to answer with measurement tools:** after grouping, is the program faster because of fewer branch misses, more sequential memory scans, SIMD, or simply a smaller test dataset?

## 4. Grouping by the Condition Governing the Transformation

To group properly, select the **grouping key that truly governs processing**.

| Workload | Potentially useful grouping key | Kernel or operation |
| --- | --- | --- |
| Motion simulation | `still / cruise / accelerate` | Skip update, update by velocity, update by acceleration. |
| Multi-object rendering | Material type, shader, or pipeline | Submit render commands with matching state. |
| Data filtering | Valid / missing / needs special check | Batch-process valid slice, route errors separately. |
| Message decoding | Message type or schema version | Each decoder handles one format group. |
| Vector processing | Elements sharing the same mask | Uniform math or masked select instructions. |
| ECS | Component set / archetype | System iterates groups having required components. |

**Do not group by every field.** Overly fine-grained grouping can create thousands of tiny groups, increasing overhead and leaving each group with too few elements to iterate efficiently.

A field used for grouping must have an **explicit contract**: valid values, default group, behavior for unrecognized values, and when it is allowed to change.

## 5. Three Organization Options: Ungrouped, Index-Grouped, Physically Grouped

### A. Single Branched Loop

~~~text
units: [S, A, C, C, S, A, ...]
          ^  ^  ^  ^  ^  ^
Each pass: check mode then compute.
~~~

Pros: simple code, no group list allocations, preserves natural order. Potential cons: every element goes through branching logic; mixed-type datasets can hinder auto-vectorization.

### B. Grouping via Index Lists

~~~text
units:        [S, A, C, C, S, A]
stillIndices: [0, 4]
cruiseIndices:[2, 3]
accelIndices: [1, 5]
~~~

Pros: no need to permute records; preserves output order; fast single-scan grouping. Cons: after grouping, the loop still accesses `units[index]`, which can be **non-contiguous** and adds an index-read indirection.

### C. Physically Grouping into Contiguous Regions

~~~text
Before: [S0, A1, C2, C3, S4, A5]
After:  [S0, S4 | C2, C3 | A1, A5]
                ^         ^
          group boundaries
~~~

Pros: elements in the same group sit near each other; specialized loops scan sequentially and can be more cache/SIMD-friendly. Cons: creates copies or permutes records; **old indices no longer point to the right records** if using the new layout without a mapping.

No option is always faster. Choice depends on **group size, reuse count, locality, mode-change frequency, and order-preservation requirements**.

## 6. TypeScript Example: A Branched Loop with an Explicit Contract

We start with an easily verifiable version as the **baseline**. The formula for `accelerate` uses a **semi-implicit Euler** step: compute new velocity first, then update position. This is an intentional rule and must not be silently replaced with another formula in optimized versions.

~~~typescript
type Mode = "still" | "cruise" | "accelerate";

type Unit = Readonly<{
  id: string;
  mode: Mode;
  x: number;
  vx: number;
  ax: number;
}>;

function checkUnits(units: readonly Unit[], dt: number): void {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("dt must be finite and non-negative");
  }
  const seen = new Set<string>();
  for (const u of units) {
    if (u.id.trim() === "" || seen.has(u.id)) {
      throw new Error("Empty or duplicate ID");
    }
    seen.add(u.id);
    if (u.mode !== "still" &&
        u.mode !== "cruise" &&
        u.mode !== "accelerate") {
      throw new Error("Unsupported mode");
    }
    if (![u.x, u.vx, u.ax].every(Number.isFinite)) {
      throw new Error("Non-finite position, velocity, or acceleration");
    }
  }
}

function ensureFinite(x: number, vx: number): void {
  if (!Number.isFinite(x) || !Number.isFinite(vx)) {
    throw new Error("Non-finite computation result");
  }
}

function advanceBaseline(
  units: readonly Unit[],
  dt: number
): readonly Unit[] {
  checkUnits(units, dt);

  return units.map(u => {
    if (u.mode === "still") return u;

    if (u.mode === "cruise") {
      const x = u.x + u.vx * dt;
      ensureFinite(x, u.vx);
      return { ...u, x };
    }

    const vx = u.vx + u.ax * dt;
    const x = u.x + vx * dt;
    ensureFinite(x, vx);
    return { ...u, x, vx };
  });
}

const initial: readonly Unit[] = [
  { id: "A", mode: "cruise",     x: 1,  vx: 2,  ax: 0 },
  { id: "B", mode: "still",      x: 10, vx: 0,  ax: 0 },
  { id: "C", mode: "accelerate", x: 0,  vx: 1,  ax: 2 },
  { id: "D", mode: "cruise",     x: -1, vx: -2, ax: 0 }
];

const expected = advanceBaseline(initial, 0.5);
console.log(expected.map(u => [u.id, u.x, u.vx]));
// A: [2, 2]; B: [10, 0]; C: [1, 2]; D: [-2, -2]
~~~

Verification values:

- A moves with `vx = 2` for `0.5` seconds: `x = 1 + 2 × 0.5 = 2`.
- B stays still: `x = 10`.
- C updates `vx = 1 + 2 × 0.5 = 2`, then `x = 0 + 2 × 0.5 = 1`.
- D updates `x = -1 + (-2) × 0.5 = -2`.

This version intentionally computes only records needing updates and returns a new array, making verification easy. In a high-performance runtime, buffers can be mutated in place under **exclusive ownership**, though that is a separate decision about mutation.

## 7. Grouping Indices First, Then Processing Each Kind

We classify in one pass, then run computations only for each group:

~~~typescript
type Buckets = Readonly<{
  still: readonly number[];
  cruise: readonly number[];
  accelerate: readonly number[];
}>;

function classifyByMode(units: readonly Unit[]): Buckets {
  const still: number[] = [];
  const cruise: number[] = [];
  const accelerate: number[] = [];

  units.forEach((u, index) => {
    switch (u.mode) {
      case "still":
        still.push(index);
        break;
      case "cruise":
        cruise.push(index);
        break;
      case "accelerate":
        accelerate.push(index);
        break;
      default:
        throw new Error("Unsupported mode");
    }
  });

  return { still, cruise, accelerate };
}

function advanceByIndexBuckets(
  units: readonly Unit[],
  dt: number
): readonly Unit[] {
  checkUnits(units, dt);
  const buckets = classifyByMode(units);
  const output: Unit[] = [...units];

  // "still" group stays unchanged, no compute loop needed.
  for (const index of buckets.cruise) {
    const u = units[index];
    const x = u.x + u.vx * dt;
    ensureFinite(x, u.vx);
    output[index] = { ...u, x };
  }

  for (const index of buckets.accelerate) {
    const u = units[index];
    const vx = u.vx + u.ax * dt;
    const x = u.x + vx * dt;
    ensureFinite(x, vx);
    output[index] = { ...u, x, vx };
  }

  return output;
}

const grouped = advanceByIndexBuckets(initial, 0.5);
console.log(grouped.map(u => [u.id, u.x, u.vx]));
// Same values and ID order as expected.
~~~

### What Changed?

- `mode` classification happens **once per element** when building buckets.
- Inside the `cruise` loop, there is no per-element check asking "is this cruise or accelerate?"
- Inside the `accelerate` loop, the same formula applies to the entire group.
- `output[index]` writes back to the **original position**, so output array order and IDs are preserved.

### What Is Not Guaranteed to Improve?

- We still have to scan the array to classify, allocate three lists, and re-traverse elements needing work.
- `units[index]` can access scattered locations, reducing locality.
- TypeScript and `Array.map` do not guarantee SIMD usage. This is a **control-flow structure** optimization, not automatically vector execution.
- For small groups, separate loops, functions, and allocations may be **slower than the baseline**.

### Algorithmic Complexity

With `n` elements and a fixed number of three kinds, bucket grouping takes **O(n)** time and **O(n)** auxiliary indices. Processing loops visit at most `n` elements in total; the entire pass remains **O(n)**. This is a potential improvement in **constant factors and predictability**, not a change from `O(n²)` to `O(n)`.

## 8. Physical Grouping: Same-Kind Data Stored Contiguously

Index lists do not bring records physically closer together. When a hot loop runs repeatedly, we can consider **compacting** elements of the same `mode` into a new sequence:

~~~text
Source:
  [cruise A, still B, accelerate C, cruise D]

Packed layout:
  [still B | cruise A, cruise D | accelerate C]

Offsets:
  still       [0, 1)
  cruise      [1, 3)
  accelerate  [3, 4)
~~~

### 8.1. Building a Layout of Columns Ordered by Group

The following code reuses the types and functions defined above. It creates a **copy of the computation data**, keeping `sourceIndex` to scatter results back to the right source records:

~~~typescript
type Packed = Readonly<{
  ids: readonly string[];
  sourceIndex: readonly number[];
  x: Float64Array;
  vx: Float64Array;
  ax: Float64Array;
  cruiseBegin: number;
  accelerateBegin: number;
}>;

function packByMode(units: readonly Unit[]): Packed {
  const still: number[] = [];
  const cruise: number[] = [];
  const accelerate: number[] = [];

  units.forEach((u, i) => {
    if (u.mode === "still") still.push(i);
    else if (u.mode === "cruise") cruise.push(i);
    else if (u.mode === "accelerate") accelerate.push(i);
    else throw new Error("Unsupported mode");
  });

  const sourceIndex = [...still, ...cruise, ...accelerate];
  const n = units.length;
  const x = new Float64Array(n);
  const vx = new Float64Array(n);
  const ax = new Float64Array(n);
  const ids: string[] = [];

  for (let packedRow = 0; packedRow < n; packedRow++) {
    const source = units[sourceIndex[packedRow]];
    ids.push(source.id);
    x[packedRow] = source.x;
    vx[packedRow] = source.vx;
    ax[packedRow] = source.ax;
  }

  return {
    ids,
    sourceIndex,
    x, vx, ax,
    cruiseBegin: still.length,
    accelerateBegin: still.length + cruise.length
  };
}
~~~

Because JavaScript `number` is a double-precision float (binary64), `Float64Array` is an illustrative representation closer to the input type than `Float32Array`. **It still does not turn JavaScript into exact decimal arithmetic**; if the contract requires integers or exact decimals, choose a different representation.

### 8.2. Processing Contiguous Regions and Scattering Results

~~~typescript
function advancePacked(
  units: readonly Unit[],
  dt: number
): readonly Unit[] {
  checkUnits(units, dt);
  const p = packByMode(units);
  const nextX = new Float64Array(p.x);
  const nextVx = new Float64Array(p.vx);

  // Leading still region needs no computation.
  for (let i = p.cruiseBegin; i < p.accelerateBegin; i++) {
    const x = p.x[i] + p.vx[i] * dt;
    ensureFinite(x, p.vx[i]);
    nextX[i] = x;
  }

  for (let i = p.accelerateBegin; i < p.x.length; i++) {
    const vx = p.vx[i] + p.ax[i] * dt;
    const x = p.x[i] + vx * dt;
    ensureFinite(x, vx);
    nextVx[i] = vx;
    nextX[i] = x;
  }

  // Scatter data back to source positions, preserving public order.
  const output: Unit[] = [...units];
  for (let i = 0; i < p.sourceIndex.length; i++) {
    const original = p.sourceIndex[i];
    output[original] = {
      ...units[original],
      x: nextX[i],
      vx: nextVx[i]
    };
  }
  return output;
}

const packedResult = advancePacked(initial, 0.5);
console.log(packedResult.map(u => [u.id, u.x, u.vx]));
// A: [2, 2]; B: [10, 0]; C: [1, 2]; D: [-2, -2]
~~~

The `cruise` and `accelerate` loops now traverse **contiguous columns**, rather than loading objects via scattered indices. This is a more suitable data shape for trying vectorization.

**However, note:** the example still allocates and copies multiple buffers; if processing only one tick and discarding, the `pack + scatter` cost can outweigh kernel savings. For workloads processing the same groups across many ticks, you can **keep the packed layout as internal storage** and build result projections only when actually needed.

### Two Mapping Layers That Must Not Be Confused

In the example, `packedRow` is only the physical position after grouping, whereas `id` is the logical identity. `sourceIndex[packedRow]` gives the position in the current source array, **not a durable ID**. If the source array experiences insertions, deletions, or sorting, the mapping must be rebuilt or updated.

In ECS, the equivalent is maintaining `EntityId → row` per chunk or sparse set, and updating it in sync when an entity moves.

## 9. Choosing a Grouping Algorithm by Kind Count and Ordering Needs

| Strategy | Method | Indicative cost | When to consider |
| --- | --- | --- | --- |
| Single-pass **buckets** | Place elements/indices into groups by key | `O(n)` for fixed kind count and `O(1)` classification | Few kinds, need order preserved within each group, easy to implement. |
| **In-place partition** | Swap elements to separate groups by predicate | Typically `O(n)` for one predicate | Order can change, want fewer allocations. |
| **Stable partition** | Separate groups while preserving relative order in each part | Depends on algorithm and auxiliary memory | Relative order within a group matters. |
| **Counting/bucket offsets** | Count elements per group then write into reserved slices | `O(n + k)` for `k` finite kinds | Want packed storage and small known set of kinds. |
| **Sort by group key** | Order all elements based on key | Typically `O(n log n)` comparison-based | Need secondary ordering or many meaningful keys. |
| **Persistent grouping** | Update only when membership changes | Depends on group-change frequency | Same set is processed many times. |

**You do not need `sort` just to group three states.** One or a couple of bucket/partition passes usually suffice; sorting can also alter business order unnecessarily.

### Scope of Stability

A **stable partition** preserves the relative order of elements on the same side of a predicate. Multi-bucket grouping can preserve order **within each bucket**, yet still change **global order across buckets**.

For example:

~~~text
Source:       [A:cruise, B:still, C:cruise, D:still]
After group:  [B:still, D:still, A:cruise, C:cruise]
~~~

A before C and B before D are preserved; yet B precedes A in the new layout. If the task requires source order for transactions or events, grouping may be **semantically non-equivalent**, even if the result list is sorted back at the end.

## 10. How Does Grouping Help SIMD and Vectorization?

**SIMD** (*Single Instruction, Multiple Data*) performs the same operation on multiple data lanes. A uniform loop like:

~~~text
for i in cruiseRange:
    x[i] = x[i] + vx[i] * dt
~~~

has a more regular arithmetic and access pattern than a loop continually picking among three different formulas.

~~~text
Four-lane vector for the cruise group:

  x:  [x0 | x1 | x2 | x3]
  vx: [v0 | v1 | v2 | v3]
  dt: [dt | dt | dt | dt]

  out = x + vx * dt
~~~

**Potential benefits:**

1. Fewer classification conditions mixed into the kernel.
2. Lanes perform the same operation.
3. Contiguous columns are easier to load/store as vectors.
4. The compiler can more easily recognize independent calculations across iterations.

**However, SIMD cannot be promised.** Machine code depends on the compiler/JIT, ISA, aliasing, data dependencies, in-loop error checks, and optimization settings. A loop containing validation calls or throwing branches can still block vectorization; you may need to **validate all inputs at the boundary**, then run the kernel over valid data under clear ownership.

### CPU Branches Are Not Identical to GPU Divergence

On CPUs, costs typically relate to branch prediction, frontend, cache, and compiler optimization. On SIMT-style GPUs, when threads in a group take different branches, **divergence** can occur and execution paths must be serialized/scheduled. On CPU SIMD, some instructions handle conditions via **mask/predication** instead of per-lane control jumps.

These are related mechanisms, **not identical**. Grouping data can help on both CPU and GPU, yet costs and gains must be measured on the specific architecture.

### Masks Are Also an Option

Suppose we only want to keep positive numbers:

~~~text
values: [-3, 5, -1, 8]
mask:   [ 0, 1,  0, 1]
result: [ 0, 5,  0, 8]
~~~

Compare-and-select via a mask can avoid per-element control branches, though it may still **compute or load data for unselected lanes**. If branches have expensive math or special memory accesses, splitting groups is more advantageous; conversely, if each branch is just one simple operation, grouping may cost more than masking in a single pass.

### Handling the Tail

If a vector processes eight `float32` values yet a group has 19 elements, two vector passes can run and the remaining three elements can be handled with scalar or appropriate masked operations. **You must not read past the buffer** just to fill a vector.

Groups that are too small can waste many lanes or spend most of their time in the tail. Thus it is sometimes more useful to **merge small batches into a larger batch** before calling the kernel rather than creating hundreds of tiny groups.

## 11. Is Branchless Always Better Than Grouping?

No. An expression "without `if`" may still evaluate both branches, create extra accesses, or alter behavior on invalid data.

Branchless idea example:

~~~text
result = condition ? calculationA : calculationB
~~~

The compiler may use a select instruction or a conditional branch; source code using a ternary operator **does not prove branchless machine code**.

More dangerous is the pattern:

~~~text
result = mask * calculationA + (1-mask) * calculationB
~~~

This is **not equivalent in general**:

- It may evaluate both divisions even when one branch must not divide by 0.
- `0 × Infinity` or `0 × NaN` can still produce `NaN` in floating-point arithmetic.
- Out-of-bounds array access in the "unselected" branch is still an error.
- Branches with I/O, state updates, or events cannot be replaced by mask multiplication.
- Changing floating-point addition order can alter results due to rounding.

Choose **branch, mask, or grouping** based on correctness and measurements, not on the assumption that fewer `if` characters mean faster execution.

## 12. Does Grouping Amortize Its Cost?

Let:

- `T_classify`: time to scan data and determine groups.
- `T_pack`: time to copy or permute into the new layout (if any).
- `T_grouped`: time to run kernels over the groups.
- `T_scatter`: time to scatter results back to published order/IDs.
- `T_baseline`: time to run a direct single branched pass.

Grouping **once and processing once** pays off only if:

\[
T_{\text{classify}} + T_{\text{pack}} +
T_{\text{grouped}} + T_{\text{scatter}}
< T_{\text{baseline}}.
\]

In some workloads, groups are retained for many passes. If there are `K` passes over the same layout, a simple model is:

\[
T_{\text{group}}(K) =
T_{\text{build}} + K\,T_{\text{grouped-pass}}
+ T_{\text{maintenance}},
\]

compared to:

\[
T_{\text{baseline}}(K) = K\,T_{\text{baseline-pass}}.
\]

Here `T_build` covers classification and packing; `T_maintenance` covers updating groups when entities are added, removed, or change mode, plus exporting data when needed. Grouping pays off when **total savings across passes exceed build and maintenance costs**.

### Illustrative Scenarios

**Set stable for 500 ticks:** many entities keep their mode; the packed layout is reused, and each tick scans large groups. This is a stronger candidate for amortizing classification cost.

**Every entity changes mode each tick:** many entities must move between groups or rebuild the entire layout. Maintenance cost can overwhelm kernel gains.

**Only 200 elements per request:** overhead of building groups, allocating, and scattering results can exceed a single `if` loop's time.

**One percent active elements:** scanning all data can be wasteful; you might maintain an active list, though index access is scattered. Measure scanning with a mask vs. index gather vs. compact active batch.

There is no universal element count or churn-rate threshold across all CPUs and runtimes.

## 13. When Data Changes Groups: Keeping Membership Accurate

After classification, the group set is a **snapshot of state at classification time**. If an entity's `mode` changes without updating the group structure, the kernel can apply the wrong formula.

~~~text
Tick 10:
  E-A belongs to cruise group.

Between two ticks:
  E-A changes to accelerate.

Tick 11:
  If E-A remains in cruise group, the system computes wrongly.
~~~

Three strategies:

1. **Rebuild every pass:** simple and easy to keep right; costs `O(n)` for grouping.
2. **Incremental update:** remove entity from old group, add to new group, update all lookup tables; fits when few entities change groups.
3. **Command buffer at sync point:** systems issue mode-change commands; apply after traversal finishes and update indices/layout before the next pass.

In archetype-based ECS, adding or removing a `Paused` component can move an entity **across chunks/archetypes**, causing copy/swap overhead. If `Paused` flips very often, consider a **bitmask/state field** instead of structural changes, provided business semantics permit.

### Deletion and Swap-Remove

~~~text
Before:
  entityIds: [A, B, C]
  x:         [1, 4, 7]
  vx:        [3,-2, 0]

Delete B via swap-remove:
  entityIds: [A, C]
  x:         [1, 7]
  vx:        [3, 0]
~~~

All columns must move **in lockstep**; the `EntityId → row` mapping must update when C moves from row 2 to row 1. If stale indices remain elsewhere, the program can assign B's velocity to C without throwing an error.

**Position within a group is not logical identity.** Keep an ID or handle capable of lifecycle checks, especially when slots are reused.

## 14. Ordering and Side-Effect Contracts: Do Not Reorder Arbitrarily

Grouping alters **computation order**. If every element is independent and outputs are mapped back by ID, changing order can be safe. If dependencies exist, it can alter business behavior:

| Situation | Can group/reorder? | Reason |
| --- | --- | --- |
| Compute each entity's position independently from same snapshot | Usually yes | Does not need other entities' results within the same pass. |
| Emit events in exact arrival order | Do not reorder arbitrarily | Event order may be part of the contract. |
| Deduct money from a shared balance | Do not reorder arbitrarily | Outcome can depend on transaction sequence. |
| Floating-point sum | Needs error policy | Machine floating-point addition isn't strictly associative. |
| Write logs by sequence ID | Only if exact order is reconstructed | Logs must preserve contract before–after relationships. |
| Collision handling with immediate updates | Depends on algorithm | Effect of an earlier pair can change later pairs. |
| Skip invalid records and collect errors | Can route separately, must preserve error report | Must not lose ID, index, or reason. |

### Result Scattering Does Not Undo Side Effects

If grouping causes the system to run B before A, and finally `output[]` is sorted back to A, B order, we have only **restored data display order**. Emitted events, executed side effects, or drawn random numbers **do not revert to their original order**.

A safer design is:

1. **Compute results locally** on a snapshot in independent batches.
2. Record temporary results with **ID and source order**.
3. **Sort and apply side effects** in an explicitly ordered phase if required by contract.

If transactions or concurrent writers are involved, you also need commit/locking/versioning mechanisms rather than relying solely on a result array.

## 15. How Do AoS, SoA, and ECS Support Grouping?

### AoS: Full Records

~~~text
[{id, mode, x, vx, ax, name},
 {id, mode, x, vx, ax, name},
 ...]
~~~

If the loop only needs `x, vx, ax`, the `name` field can occupy working set without being used. However, AoS is convenient when processing a whole record; JavaScript object structures should not be equated with physical `struct` layouts in C++.

### SoA: Contiguous Numeric Columns

~~~text
mode: [C, A, S, C, A]
x:    [1, 0, 8, 4, 2]
vx:   [2, 1, 0,-2, 4]
ax:   [0, 2, 0, 0,-1]
~~~

SoA can help read only needed columns. If you still check `mode[i]` per row, the loop retains branches. You can further **group by mode** so each column slice uses one formula.

### ECS: Grouping by Components or State

A `Movement` system requires `Position + Velocity`. ECS can provide chunks containing entities that already have both components, avoiding per-entity `Velocity` presence checks.

However, classifying by **archetype** vs. by **`mode` value** is not the same:

- Archetypes are usually defined by the **set of component types**.
- Two entities in the same archetype can still have different `mode` values.
- If you want to eliminate the `mode` branch, you may need secondary grouping by value or a different component model.
- Swapping tag components purely for grouping can cause **structural changes** more expensive than checking a boolean.

**ECS does not automatically remove branches or imply SIMD.** It provides a data-organization foundation; effectiveness still depends on queries, layout, group updates, and scheduling.

## 16. Same Computation Type Still Needs Data Validation

A dangerous optimization is moving **every check** outside the loop without guaranteeing data validity. For coordinates, for instance:

- `x`, `vx`, `ax` must be in acceptable numeric ranges.
- `dt` is finite, non-negative, and in the specified unit.
- Results must not be `Infinity` or `NaN` if forbidden by contract.
- IDs must be unique for scattering results.
- An entity deleted during updates must not silently receive stale results.

Validation can sit **at the batch boundary**, yet some checks like **overflow after multiply/add** still depend on result values and must remain or be proven impossible via input constraints.

**Do not claim a loop is branchless just because `mode` is grouped.** Result checks, loop bounds, and other conditions still exist. The goal is reducing **redundant repeated classification branches** while keeping checks needed to protect the contract.

## 17. Benchmarking Branching and Grouping Fairly

To know whether grouping helps, measure at least three options:

1. **Baseline:** a direct `if/switch` loop.
2. **Index buckets:** group index lists, iterate by kind, and scatter.
3. **Packed layout:** physically group into contiguous regions, run kernels, then publish results.

### Test Data Setup

| Variable | Scenarios to test |
| --- | --- |
| Scale `n` | Small, medium, large; sets fitting in cache and exceeding cache. |
| Group count | 2, 3, many small groups; empty group. |
| Group ratio | 100% one group; 90/10; near-even; 1% rare group. |
| Group order | Pre-grouped, regular alternating, fixed-seed random distribution. |
| Kernel weight | Single addition, heavy arithmetic, accessing other data. |
| Group churn rate | Static; occasional; nearly every tick. |
| Layout type | AoS, indirect indices, packed SoA. |
| Output requirement | Unordered OK, scatter by ID required, ordered side effects required. |

**Distribution patterns matter greatly.** If the test set is already sorted by kind, the baseline may also get good branch prediction. If modes are random and the kernel is very short, branch cost may stand out more. If the kernel is heavy or RAM access is the bottleneck, grouping gains may be smaller than expected.

### Which Metrics to Measure?

| Metric | What it answers |
| --- | --- |
| Kernel time | Does the homogeneous processing part run faster? |
| Grouping/pack/scatter time | What is the overhead before/after the kernel? |
| End-to-end time | Is the new approach genuinely faster for users? |
| Branch misses (if supported by tools) | Did branch prediction improve? |
| Cache misses/bandwidth | Did grouping improve or hurt locality? |
| Allocations and peak memory | How much extra memory do bucket lists/buffers create? |
| SIMD/auto-vectorization report | Did the compiler emit vector instructions for the kernel? |
| Result and event-order diffs | Does the optimization preserve the contract? |

Do not put assumed timings or speedup ratios into reports as if measured. On the target machine, run multiple repetitions, use representative data, record compiler/runtime and CPU versions, and check variance from cache, thermals, JIT warm-up, or background load.

### Analyzing with Two Questions

**Question 1:** Does splitting groups improve the **processing step's own duration**?

**Question 2:** Does that gain exceed **grouping and maintenance costs** across the whole system?

If Question 1 is yes but Question 2 is no, an optimization that "looks very fast" in a microbenchmark still makes the product slower.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming every `if` causes slowness | Optimizing a non-bottleneck, hurting readability | Profile and identify truly significant branches. |
| Regrouping every pass when modes rarely change without caching groups | Paying classification cost repeatedly | Reuse versioned groups if ownership allows. |
| Keeping stale groups when modes change | Applying the wrong formula to an entity | Rebuild or update membership at sync points. |
| Using `sort` to group a few kinds | Pays `O(n log n)` and may alter order | Try `O(n)` bucket/partition. |
| Building index buckets and claiming good locality | Data access remains scattered | Measure; consider packed/chunks if worthwhile. |
| Permuting data while keeping old index as ID | Results assigned to wrong entities | Durable IDs, proper mapping, and scatter. |
| Grouping data with order-dependent side effects | Alters business results | Separate computation and commit in contracted order. |
| Replacing branches with computing both branches | NaN errors, invalid reads, wasted work | Use controlled masks or keep branches. |
| Treating ECS, SoA, or TypedArray as SIMD guarantees | Misjudges performance | Inspect machine code/optimizer and benchmark. |
| Measuring only the kernel without grouping | False end-to-end speedup conclusions | Measure classification, pack, scatter, maintenance. |
| Too many or too-tiny groups | Higher dispatch, tail, and allocation overhead | Group only by genuinely distinct calculations, measure batch size. |
| Dropping validation to be "branchless" | Fast computation on invalid or unsafe data | Keep contracts and mandatory checks. |

## 19. Practice Exercises

### Exercise 1 — Count Groups

Given:

~~~text
[cruise:A, still:B, accelerate:C, cruise:D,
 still:E, accelerate:F, cruise:G]
~~~

**Task:** Build three buckets preserving original relative order within each bucket.

**Answer:** `still=[B,E]`, `cruise=[A,D,G]`, `accelerate=[C,F]`. Concatenating in group order `still → cruise → accelerate` yields `[B,E,A,D,G,C,F]`; global order changed.

### Exercise 2 — Does Grouping Eliminate Branches?

A system groups into `valid` and `invalid`, then runs a processing loop over the valid group. Why is saying "there are no branches left" inaccurate?

**Guidance:** Classification still requires decisions; inside the kernel there remain loop conditions, overflow checks, or other contract checks. Only the **frequently repeated classification branch** is removed from the kernel.

### Exercise 3 — Index Buckets or Packed Layout?

One million elements barely change mode over 1,000 ticks; each tick reads only `x` and `vx`. Compare:

1. Accessing via `units[index]`.
2. Packing both columns into contiguous per-mode regions.

**Guidance:** Option (2) can favor locality/SIMD and amortize packing cost over many ticks. Measure group update costs, ID tracking, and other steps rather than concluding from data types alone.

### Exercise 4 — When Order Is the Contract

Two events `A` and `B` both modify a balance. Grouping by event type causes `B` to run before `A`, and afterwards only the display result is sorted back.

**Question:** Why can this be wrong?

**Guidance:** State-mutation order was inverted; result scattering does not undo side effects. Preserve authoritative order or design a provably valid commutative/transactional mechanism.

### Exercise 5 — Calculating the Break-Even Threshold

Suppose grouping once costs 18 ms; each baseline pass costs 5 ms; each grouped pass costs 3 ms; with no other maintenance/scatter costs. After how many passes does grouping pay off?

**Solution:** For `K` passes, grouped total is `18 + 3K`, baseline is `5K`. We need `18 + 3K < 5K`, so `K > 9`. At **10 passes or more**, grouping wins under these hypothetical numbers. This example is only for practicing the cost model, **not a real benchmark**.

### Exercise 6 — Groups and SIMD

A vector processes eight elements, while the `accelerate` group has only 19 elements. Explain the tail and why a scalar loop may still be needed.

**Guidance:** Two vector passes handle 16 elements; the remaining three need properly guarded masked operations or a scalar loop; do not load outside buffer bounds.

### Exercise 7 — ECS and Rapidly Flipping Tags

An ECS system adds/removes `Paused` on 70% of entities every frame. The `Position + Velocity + NOT Paused` query runs very fast, yet overall frame time increases.

**Guidance:** Structural changes, archetype migrations, mapping updates, and command buffers can be expensive. Measure total cost and compare a flag/mask approach under exact semantics instead of measuring only the query.

### Exercise 8 — Equivalence Testing

Add tests for `advanceBaseline`, `advanceByIndexBuckets`, and `advancePacked` covering:

- Empty array, single mode, interleaved modes, and vastly different group sizes.
- `dt = 0`, negative `vx`/`ax`, and results near representation limits.
- Duplicate IDs and non-finite data (must throw).
- Comparing **by ID** and verifying output order stays unchanged.

**Guidance:** Both optimized versions must match the baseline's semi-implicit Euler rule, not just row counts. If switching to `float32` or changing operation order, define appropriate tolerance criteria.

## 20. Decision Checklist Before Grouping

Before replacing an `if` loop with data groups, check yourself:

1. **Do you have measurements?** Are branch misses or heterogeneous handling truly the bottleneck?
2. **Is the contract locked down?** Which formula does each group apply, and how are unknown modes handled?
3. **Does order matter?** Are there transactions, events, random numbers, reductions, or cross-entity dependencies?
4. **Is the group key stable?** Must it rebuild or migrate every tick, or only occasionally?
5. **What is the post-group layout?** Just index buckets, or compacted into contiguous regions?
6. **Is data synchronized?** Do IDs and columns still match after sort/swap-remove/chunk moves?
7. **Does it become easier to vectorize?** Are groups large enough, operations independent, and tails/aliasing handled?
8. **Does end-to-end cost drop?** Did you count classify, pack, scatter, memory, and maintenance?
9. **Is there a fallback?** Do baseline and tests remain intact without tying the API to physical slots?

If you cannot answer these questions, **keeping a clear loop with `if`** is usually safer and easier to maintain than an unproven grouping optimization.

## 21. Summary

- **Grouping data does not eliminate conditional checks**; it **moves classification decisions out of the hot loop**, letting each kernel process elements sharing one formula.
- **Branch prediction depends on data distribution and the CPU**. You cannot declare a branch always slow or grouping always fast without measuring.
- **Index buckets** are easy to implement and preserve result order, though index lookups can remain scattered; **packed layouts** create contiguous regions more favorable to cache and vectorization at the cost of copying/permuting.
- **Bucket/partition** usually makes more sense than sorting when separating a few kinds; IDs, columns, and ordering contracts must still be protected.
- **SIMD, masks, and branchless code** are distinct tools. They do not replace validation, are not automatically safe for all branches, and do not guarantee linear speedups.
- **Net benefit depends on group build and maintenance costs**. Groups stable across many passes amortize well; constantly changing groups can underperform the baseline.
- **ECS can group by component/archetype**, but does not automatically group by arbitrary data values or guarantee locality or SIMD.
- **Correctness first, speed second:** test equivalence, preserve event and state semantics, then benchmark classify, kernel, scatter, synchronization, and end-to-end results.

**Closing question:** For a loop containing multiple `if` statements, can you prove **which conditions genuinely alter the computation, whether grouping preserves semantics, where grouped data resides, and whether measured gains outweigh classification/movement costs**?
