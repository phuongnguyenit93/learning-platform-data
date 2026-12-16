# Splitting Loops to Avoid Reading Unnecessary Fields

In the **Data Locality** chapter of **Data-Oriented Programming (DOP)**, we ask not only whether data lies close together in memory, but also: **which fields does each processing step actually need to read and write?** A monolithic loop attempting to update positions, velocities, health, UI state, and audit logs for every entity may continually touch memory unrelated to the active task. In such cases, **splitting the loop** (*loop fission* or *loop distribution*) into phases with explicit field sets becomes an option worth considering.

For example, a simulation must update positions **every frame**, yet resolves damage only when damage events occur. Reading `health`, `damage`, and metadata on every position update can waste memory bandwidth, inflate the working set, and pressure caches. Splitting into a **movement loop** and a **damage loop** lets the scheduler skip the damage phase altogether on frames where it is not needed.

However, **splitting a loop does not automatically reduce bytes read**. If both loops always run, the program may scan the same entities twice, adding loop overhead and losing data reuse. Moreover, with an array of objects (AoS), omitting a property access in source code **does not prove** bytes near that property will stay out of cache. Actual gains depend on **execution schedules, physical memory layout, data semantics, and measurement**.

This lesson focuses on deciding **when to split**, **along which fields**, **how to preserve correctness**, and **how to measure fairly**. It ties directly to DOP goals — explicit data contracts, limiting unintended mutation, separating data from processing — while highlighting DOD trade-offs across AoS/SoA, ECS, batching, and SIMD.

## 1. What Does a Monolithic Loop Do with Data?

Suppose each game entity has these fields:

| Data group | Illustrative fields | Task that needs them |
|---|---|---|
| Movement | `x`, `y`, `vx`, `vy` | Compute new positions |
| Combat | `health`, `pendingDamage` | Resolve damage |
| UI | `displayName`, `avatarUrl` | Render info panels |
| Items | `inventory`, `equipment` | Open bag, compute stats |
| History | `lastChangedAt`, `auditInfo` | Logging or reconciliation |

When only updating positions, the processor **has no need to read** display names, inventories, or audit history. Even `health` is irrelevant to movement math in this hypothetical model.

A common pattern bundles everything into a single loop:

```ts
type Entity = {
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  health: number;
  pendingDamage: number;
  displayName: string;
};

// Illustrative design: multiple responsibilities in one loop.
function updateEverything(
  entities: Entity[],
  dt: number,
  damagePhase: boolean
): void {
  for (const entity of entities) {
    entity.x += entity.vx * dt;
    entity.y += entity.vy * dt;

    if (damagePhase) {
      entity.health = Math.max(
        0, entity.health - entity.pendingDamage
      );
    }

    // UI, logging, etc. easily accumulate right here.
  }
}
```

This function already **avoids reading `health` and `pendingDamage` in JavaScript when `damagePhase` is false**; you should not claim it reads every field merely because the object holds them. The real design concern is coupling responsibilities into one traversal, making it harder to:

- run movement and damage at different frequencies;
- use distinct storage layouts or batch sizes per field group;
- parallelize phases with disjoint read/write sets;
- benchmark each system's cost independently;
- avoid conditional branches and unrelated work on hot loops.

Moving to **columnar storage** allows each loop to touch only the columns it uses. Paired with task scheduling, **an unneeded phase can be skipped completely**.

## 2. Exact Definitions: Loop Fission vs. Loop Fusion

**Loop fission** (*loop distribution*) turns a single loop performing multiple tasks into two or more loops, each handling part of the work. Conceptually:

```text
BEFORE:
for each element i:
    A(i)
    B(i)

AFTER:
for each element i:
    A(i)
for each element i:
    B(i)
```

**Loop fusion** does the opposite: combining compatible operations into one pass to cut pass count and potentially boost data reuse.

| Criterion | Loop fission | Loop fusion |
|---|---|---|
| Fields per loop | Can be narrow, scoped to one task | May span the union of multiple tasks' fields |
| Traversal count | Usually increases if all phases run | Usually decreases |
| Skipping unneeded phases | Explicit at scheduler level | Requires branches or alternate paths |
| Locality | Can improve when each phase scans dedicated columns | Can improve when multiple steps share freshly loaded data |
| Allocations/intermediates | May need snapshots or temporary buffers | Can consume intermediates immediately |
| Inter-operation dependencies | Must verify before reordering | Can preserve per-element sequencing |
| SIMD friendliness | Simple, uniform loops can help | Multi-branch fused loops can inhibit vectorization |

**Splitting is not an end in itself.** The aim is to **separate access patterns with different requirements** so scheduling and layouts fit cleanly. When operations consistently share the same data, fusion can be superior.

## 3. Splitting Loops Differs from Splitting Data

Distinguish two design axes:

1. **Loop organization:** which work shares a pass, and which becomes separate phases?
2. **Memory organization:** do fields sit inside objects, columnar arrays, chunks, or another layout?

For example:

```text
AoS (Array of Structures)
  [ {x,y,vx,vy,health,damage,name}, ... ]

SoA (Structure of Arrays)
  x:      [x0, x1, x2, ...]
  y:      [y0, y1, y2, ...]
  vx:     [v0, v1, v2, ...]
  vy:     [v0, v1, v2, ...]
  health: [h0, h1, h2, ...]
  damage: [d0, d1, d2, ...]
  names:  [n0, n1, n2, ...]
```

With **SoA**, a loop scanning only `x/y/vx/vy` completely skips the `health`, `damage`, and `names` buffers. That creates an opportunity to avoid loading unused column bytes.

With **AoS**, a loop reading only `entity.x` and `entity.y` does not logically fetch every property, yet accessing the object and touching fields may pull in cache lines containing metadata or neighboring fields. Because JavaScript object layout is runtime-defined, **do not treat an object as a fixed-size contiguous C struct**.

| Organization | Effect of loop fission | Caveat |
|---|---|---|
| AoS + split loops | Separates concerns, varies schedules, may cut property reads | May traverse the same objects repeatedly; locality may not improve |
| SoA + split loops | Each phase scans needed columns, skips cold columns when phase is skipped | Must keep column indices aligned and manage inserts/deletes |
| AoSoA / chunk | Processes entity groups, balancing multi-field hot access | Chunk size and phase order depend on workload |
| ECS / archetype | Systems request exact component sets; scheduler picks phases | Requires managing read/write permissions, sync, and migrations |

This highlights the link between DOP and DOD: **a function's input contract states which fields it needs**; memory layout and scheduling determine how much reading only those fields actually saves.

## 4. Analyze Read/Write Sets Before Splitting

Before modifying a loop, build a **read/write dependency table** (*read/write set*):

| Phase | Reads | Writes | Hypothetical frequency |
|---|---|---|---|
| Movement | `x, y, vx, vy` | `nextX, nextY` | Every frame |
| Damage | `health, pendingDamage` | `nextHealth` | Only when damage events exist |
| Render | `x, y, spriteId` | Draw commands | Every frame, visible entities only |
| UI details | `name, health, inventory` | UI DTO | When details panel is open |
| Audit | `entityId, changeId, timestamp` | Log records | On state transitions |

For a real system, record whether **state updates in place** or **writes a fresh output snapshot**. If phase B depends on **updated** values from phase A, splitting or rescheduling must preserve that dependency order.

Questions to answer:

- Does each phase process **all** entities or only a subset?
- Do phases always run at the same frequency?
- Can a phase accept pre-validated data without re-parsing?
- Can derived fields or state be computed only when genuinely needed?
- Does splitting require storing intermediate results larger than the memory saved?
- Does splitting phases change write ordering, callbacks, emitted events, or side effects?

## 5. TypeScript Example: Same Data, Two Loop Organizations

We use a **columnar snapshot model** for a relatively fair comparison. Both versions:

- receive the same input columns and `dt`;
- compute new positions for all entities;
- compute new health only when damage resolution is requested;
- avoid mutating input buffers during computation;
- return outputs with identical **values**, despite differing loop structure.

### 5.1. Data Contract and Boundary Validation

```ts
type FrameColumns = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
  health: Uint16Array;
  pendingDamage: Uint16Array;
}>;

type NextFrame = Readonly<{
  x: Float64Array;
  y: Float64Array;
  health: Uint16Array;
}>;

function checkFrameColumns(frame: FrameColumns, dt: number): void {
  const n = frame.x.length;
  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("dt must be finite and non-negative");
  }
  if (frame.y.length !== n ||
      frame.vx.length !== n ||
      frame.vy.length !== n ||
      frame.health.length !== n ||
      frame.pendingDamage.length !== n) {
    throw new Error("All columns must have the same entity count");
  }
}
```

**Length and parameter** checks sit at the operation boundary. Storage must ensure all columns at index `i` belong to the same entity. Using `Uint16Array` constrains health/damage to non-negative integers within its storage range. **Not every domain invariant is checked here**: if `x`/`vx` contain `NaN` or `Infinity`, movement can yield non-finite positions. Real systems must validate or enforce those invariants on ingestion/update.

### 5.2. One Loop Branching by Phase

```ts
function tickFused(
  frame: FrameColumns,
  dt: number,
  resolveDamage: boolean
): NextFrame {
  checkFrameColumns(frame, dt);
  const n = frame.x.length;
  const nextX = new Float64Array(n);
  const nextY = new Float64Array(n);
  const nextHealth = resolveDamage
    ? new Uint16Array(n)
    : frame.health;

  for (let i = 0; i < n; i++) {
    nextX[i] = frame.x[i] + frame.vx[i] * dt;
    nextY[i] = frame.y[i] + frame.vy[i] * dt;
    if (resolveDamage) {
      nextHealth[i] = Math.max(
        0, frame.health[i] - frame.pendingDamage[i]
      );
    }
  }

  return { x: nextX, y: nextY, health: nextHealth };
}
```

This is a **non-sabotaged** baseline. When `resolveDamage` is false, the health branch never executes; the code reads neither `health[i]` nor `pendingDamage[i]` inside the loop. The JIT may also specialize loop-invariant conditions, though you should not assume what it does without measuring.

The point of splitting is creating **two independent kernels**, so the scheduler does not carry task-selection branching into every iteration and can vary run counts, entity subsets, or layouts per kernel without editing a growing monolith.

### 5.3. Splitting into Movement Loop and Damage Loop

```ts
type PositionResult = Readonly<{
  x: Float64Array;
  y: Float64Array;
}>;

// Both internal helpers assume checkFrameColumns
// was called at the tick boundary.
function moveOnly(
  frame: FrameColumns,
  dt: number
): PositionResult {
  const n = frame.x.length;
  const nextX = new Float64Array(n);
  const nextY = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    nextX[i] = frame.x[i] + frame.vx[i] * dt;
    nextY[i] = frame.y[i] + frame.vy[i] * dt;
  }
  return { x: nextX, y: nextY };
}

function damageOnly(frame: FrameColumns): Uint16Array {
  const result = new Uint16Array(frame.health.length);
  for (let i = 0; i < frame.health.length; i++) {
    result[i] = Math.max(
      0, frame.health[i] - frame.pendingDamage[i]
    );
  }
  return result;
}

function tickSplit(
  frame: FrameColumns,
  dt: number,
  resolveDamage: boolean
): NextFrame {
  checkFrameColumns(frame, dt);
  const position = moveOnly(frame, dt);
  const health = resolveDamage
    ? damageOnly(frame)
    : frame.health;
  return { x: position.x, y: position.y, health };
}
```

Here there are two clear processing contracts:

- `moveOnly` uses only `x/y/vx/vy` buffers; it never reads `health` or `pendingDamage`.
- `damageOnly` uses only `health/pendingDamage`; it never reads `x/y/vx/vy`.

When there is no damage phase, `tickSplit` skips `damageOnly`; the movement loop has no per-element damage check. When damage is active, the system runs **two separate loops**; total bytes read/written may then be **similar to or larger than** the fused version.

### 5.4. Ownership When Skipping a Phase

When `resolveDamage` is false, both variants return **the original `frame.health` reference** to avoid copying an unchanged column. This is valid **only if inputs are treated as immutable snapshots** and consumers never mutate that column.

`Readonly` on TypeScript properties **does not freeze `Uint16Array` contents at runtime**. With multiple writers, shared buffers, or untrusted plugins, copying, copy-on-write, versioning, or explicit ownership tracking may be needed. Defensive copying has a cost and changes benchmark outcomes. **Aliasing contracts must match** across compared variants.

## 6. Verifying Both Versions Produce Equivalent Results

Before measuring, test **both with and without damage**, including cases where pending damage exceeds current health.

```ts
const sampleFrame: FrameColumns = {
  x: Float64Array.from([0, 4, -3]),
  y: Float64Array.from([10, 20, 0]),
  vx: Float64Array.from([2, -1, 0]),
  vy: Float64Array.from([0, 3, 1]),
  health: Uint16Array.from([100, 7, 20]),
  pendingDamage: Uint16Array.from([30, 10, 0]),
};

function sameNumbers(
  left: ArrayLike<number>,
  right: ArrayLike<number>
): boolean {
  if (left.length !== right.length) return false;
  for (let i = 0; i < left.length; i++) {
    if (!Object.is(left[i], right[i])) return false;
  }
  return true;
}

for (const resolveDamage of [false, true]) {
  const a = tickFused(sampleFrame, 0.5, resolveDamage);
  const b = tickSplit(sampleFrame, 0.5, resolveDamage);
  if (!sameNumbers(a.x, b.x) ||
      !sameNumbers(a.y, b.y) ||
      !sameNumbers(a.health, b.health)) {
    throw new Error("Splitting altered the output");
  }
  if (!resolveDamage &&
      (a.health !== sampleFrame.health ||
       b.health !== sampleFrame.health)) {
    throw new Error("Skipped phase should not copy health");
  }
}

const afterDamage = tickSplit(sampleFrame, 0.5, true);
console.log(Array.from(afterDamage.health)); // [70, 0, 20]
```

Exact elementwise comparison works here because both use the **exact same per-element expressions** without changing summation order across entities. For aggregations/reductions or SIMD that alter arithmetic order, define tolerances or arithmetic rules rather than demanding bit-for-bit identity blindly.

This test checks outputs on a tiny sample and does not prove correctness for all inputs. Add edge cases: empty arrays, mismatched column lengths, invalid `dt`, very large values, `NaN` in movement columns, and post-return buffer ownership.

## 7. "Not Reading Unneeded Fields" Must Be Understood at the Right Layer

There are at least **three distinct optimization layers** not to conflate:

| Layer | Change | Claim you can make |
|---|---|---|
| **Processing semantics** | Movement phase does not reference health | Phase logic does not require health values |
| **Scheduling** | Skip calling damage phase on event-free frames | Damage loop does not execute on those frames |
| **Memory / cache layout** | Health and damage sit in separate buffers; motion scans contiguous buffers | Opportunity to avoid loading bytes from other columns during motion |

Conversely, you cannot claim "splitting cuts cache misses by X%" without measuring. Data might already sit in cache from another task; the engine may prefetch; the CPU may overlap multiple misses; extra passes may expand the working set unexpectedly.

### Illustrative Cache-Line Model

Assume a **64-byte** cache line and **8-byte** `Float64` values. A contiguous `Float64Array` can use consecutive elements inside the same cache line, depending on alignment. If a phase scans only `x` and `vx`, those columns can be read sequentially while `health` and `name` remain untouched.

With AoS, an object with multiple properties has no fixed memory layout guaranteed by TypeScript. Removing `entity.health` from the loop is sound logically, yet insufficient to deduce which bytes enter cache. To know which factor dominates, profile and benchmark on the **target runtime/hardware**.

## 8. Why Does Splitting Sometimes Help Locality?

Four mechanisms are commonly examined:

**1. Shrinking each phase's working set.** Movement touches numeric columns without carrying UI metadata or audit history. Rendering reads other fields, possibly for a different entity subset.

**2. Avoiding unnecessary phase execution.** When damage is event-driven, skipping the entire damage pass cuts reads, math, and writes compared to a design **always processing damage**.

**3. Simpler loops.** Each kernel has fewer branches and a smaller buffer set; the compiler/JIT **may** optimize accesses, prefetching, or vectorization better. This is a hypothesis to test.

**4. Data-grouped scheduling.** In ECS, the scheduler can run a system over archetypes/chunks holding the required components instead of scanning all entities and branching on missing components.

```mermaid
flowchart TD
    F["Input frame / batch"] --> M["Movement phase<br/>x, y, vx, vy"]
    F --> D{"Damage events present?"}
    D -->|"No"| N["Keep health snapshot"]
    D -->|"Yes"| H["Damage phase<br/>health, pendingDamage"]
    M --> O["Movement output"]
    H --> R["New health output"]
    N --> R
```

The diagram shows **phase-level decision-making**, not a promise that every frame wins. If health updates always run and small columns fit in cache, two loops can underperform one.

## 9. Costs of Splitting: Two Scans, Allocations, and Lost Reuse

Loop fission carries trade-offs that must be measured:

- **Two passes:** if both motion and damage always run, two loops add loop-control instructions and may reread indices or metadata used once by a fused loop.
- **Missed data reuse:** if two tasks both read `x`, splitting into two passes can force `x` to be reloaded after cache eviction.
- **Intermediate buffer cost:** if phase B needs phase A's output, extra output arrays, copies, and allocations may be needed.
- **Loss of semantic equivalence:** update order, callbacks, exceptions, or side effects may change.
- **Latency and consistency:** consumers could see a half-new, half-old snapshot if data is exposed mid-phase.
- **Dispatch overhead:** with few elements or tiny phases, function-call and loop-setup costs can dominate.
- **SIMD is not guaranteed:** simpler loops are potentially favorable, yet SIMD depends on operations, compiler/runtime, and data.

### Specifically: Fusion Can Win When Phases Read the Same Field

Suppose both `computeVelocity` and `computeEnergy` need `vx/vy`. If they always run at the same frequency without problematic dependencies, a fused loop can use the freshly read `vx/vy` values **for both computations**. Splitting into two loops rescans those columns.

Practical rule: **split by differing field sets and execution schedules; consider fusing when multiple operations always use the same data at the same time**. Never optimize by slogans like "one loop" or "many loops."

## 10. Simple Byte Model for Hypothesis Formation

Assume `N = 1,000,000` entities, each having:

- four `Float64Array` columns: `x, y, vx, vy` at 8 bytes/element;
- two `Uint16Array` columns: `health, pendingDamage` at 2 bytes/element;
- outputs `nextX, nextY` as two `Float64Array` columns;
- when damage runs, output `nextHealth` as one `Uint16Array` column.

Raw numeric payload sizes:

| Component | Bytes |
|---|---:|
| Motion input: 4 columns × 8 bytes × N | 32,000,000 B |
| Damage input: 2 columns × 2 bytes × N | 4,000,000 B |
| Motion output: 2 columns × 8 bytes × N | 16,000,000 B |
| Damage output when active: 1 column × 2 bytes × N | 2,000,000 B |

When only motion runs, total **minimum logical read/write bytes under the data model** are roughly **48 MB** (32 MB input reads and 16 MB output writes), excluding cache write-allocation, metadata, or other buffers. When both motion and damage run, the total is roughly **54 MB**.

These figures **are not exact bytes transferred between RAM and CPU cache**. Some data may sit in cache; CPUs fetch in cache lines, and write policies generate extra traffic. Never use this table to predict runtime directly.

More importantly: **both the branched fused version and the split version in Section 5 can avoid reading damage inputs when the damage phase does not run**. Therefore, you must not subtract 48 MB from 54 MB and **attribute the entire 6 MB savings to loop fission**. The savings come from **skipping a phase**, paired with independent per-column reads. Splitting loops makes that decision explicit and extensible.

## 11. Correctness Conditions: Not Every Loop Can Be Split

To split safely, inspect **data dependencies and side-effect ordering**. Element-independent operations are generally easy to split. Operations depending on **outputs from an earlier iteration** can break when reordered.

### Counterexample with a Loop-Carried Dependency

Consider `position` and `velocity` arrays. At each step, element `i`'s velocity depends on the **updated position** of the preceding element:

```ts
function updateCoupled(
  position: number[],
  velocity: number[]
): void {
  for (let i = 1; i < position.length; i++) {
    velocity[i] += position[i - 1];
    position[i] += velocity[i];
  }
}
```

Mechanically splitting into "update all velocities" then "update all positions":

```ts
function incorrectlySplit(
  position: number[],
  velocity: number[]
): void {
  for (let i = 1; i < position.length; i++) {
    velocity[i] += position[i - 1];
  }
  for (let i = 1; i < position.length; i++) {
    position[i] += velocity[i];
  }
}

const p1 = [1, 2, 3];
const v1 = [0, 0, 0];
const p2 = [...p1];
const v2 = [...v1];

updateCoupled(p1, v1);
incorrectlySplit(p2, v2);

console.log(p1); // [1, 3, 6]
console.log(p2); // [1, 3, 5]
```

**Why do they differ?** In the fused loop, when processing `i = 2`, `position[1]` has already changed from 2 to 3. In the split version, the velocity loop runs before any position update, so `velocity[2]` reads the stale value 2.

Before splitting, check:

1. **Read-after-write:** does B need A's newly written value within the same iteration?
2. **Write-after-read and write-after-write:** does splitting move a write before/after a critical read?
3. **Cross-element dependencies:** does updating `i` affect `i+1` or another entity?
4. **Side effects:** does the order of events, logs, callbacks, or thrown exceptions change?
5. **Aliasing:** could two parameters point to the same buffer or overlapping memory?
6. **Concurrency:** could other threads observe intermediate state or read stale data?

In `tickFused` and `tickSplit`, motion and damage read **disjoint input columns**, write **disjoint output columns**, and have no cross-element dependencies; thus splitting is equivalent for the stated model. If real rules stipulate damage depends on new positions, redesign the contract and phase order.

## 12. Loop Splitting and ECS Scheduling

An **Entity Component System (ECS)** makes separation of concerns explicit. Systems declare component read/write sets:

```text
MovementSystem
  READ  Position, Velocity
  WRITE NextPosition

DamageSystem
  READ  Health, PendingDamage
  WRITE NextHealth

RenderSystem
  READ  Position, RenderAppearance
  WRITE RenderCommands
```

A scheduler can:

- run `MovementSystem` on entities with Position + Velocity;
- run `DamageSystem` only when damage events exist or on affected entities;
- run `RenderSystem` on visible entities;
- keep display name, inventory, and history out of movement loops;
- schedule non-conflicting systems carefully when write sets do not collide.

**Simply splitting systems does not automatically improve locality.** If an ECS stores scattered objects accessed via pointers, cache misses still occur. Archetype/chunk/SoA designs can improve spatial locality for contiguous scans, balanced against archetype migration, `entityId → offset` mapping, snapshots, and synchronization costs.

### Processing Events Instead of Full Scans

If only 50 out of one million entities take damage in a frame, a better algorithm than **scanning the damage column across all million entities** is **looking up the 50 IDs directly** via an index and updating only affected entities. That is a **change in algorithm and active dataset**, not merely loop fission. Account for random accesses, concurrent updates, duplicate events, and processing order.

Conversely, if nearly all entities take damage every frame, a sequential scan can beat scattered lookups. The decision hinges on **event density** and index maintenance cost.

## 13. Connections to Batch Processing, SIMD, and Testable Code

Separate phases naturally structure **batch processing**:

```text
Position/Velocity batch:
  read contiguous columns
  compute nextX, nextY

Health/Damage batch:
  run only on demand
  read health, damage
  compute nextHealth
```

Small, type-uniform loops can help the compiler/JIT spot optimizations, including **SIMD** in some environments. Still, **`TypedArray` does not guarantee SIMD**, and dependencies, branches, gather accesses, or floating-point rules can block vectorization.

Splitting also aids **testing**: `moveOnly` can be tested with Position/Velocity inputs; `damageOnly` with Health/Damage. Each function has one responsibility and an explicit read/write set. In production systems, steps can be **pure functions taking snapshots and returning results**, or kernels writing into caller-owned output buffers to cut allocations. Whichever you choose, document ownership, lifetimes, and non-aliasing invariants.

**Bounding mutable state:** writing to fresh buffers cuts direct write-conflict risks, yet allocating many buffers per frame can raise allocation/GC overhead. When profiling proves allocation is a hotspot, use pools, double buffering, or reusable buffers with explicit contracts specifying **which buffer is read, which is written**, swap timing, and who may hold references.

## 14. Fair Benchmarking Between Fused and Split

To tell whether splitting helps a real workload, compare **both variants under the same layout, data, and outputs** first, before varying AoS/SoA or scheduling. Changing layout, algorithm, and phase frequency simultaneously makes it impossible to attribute timing differences.

### 14.1. A Node.js/TypeScript Benchmark Harness

The code below uses types and functions from Section 5. Actual timings **depend on running in your environment**; this lesson assumes no preset measurements.

```ts
import { performance } from "node:perf_hooks";

function makeFrame(n: number): FrameColumns {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new Error("Invalid entity count");
  }
  const frame: FrameColumns = {
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
    health: new Uint16Array(n),
    pendingDamage: new Uint16Array(n),
  };
  for (let i = 0; i < n; i++) {
    frame.x[i] = i % 1000;
    frame.y[i] = i % 250;
    frame.vx[i] = (i % 13) * 0.25;
    frame.vy[i] = -(i % 7) * 0.125;
    frame.health[i] = 100;
    frame.pendingDamage[i] = i % 9;
  }
  return frame;
}

function medianMs(samples: ReadonlyArray<number>): number {
  if (samples.length === 0) throw new Error("No measurements");
  const xs = [...samples].sort((a, b) => a - b);
  const mid = Math.floor(xs.length / 2);
  return xs.length % 2 === 1
    ? xs[mid]
    : (xs[mid - 1] + xs[mid]) / 2;
}

function compareTicks(
  frame: FrameColumns,
  dt: number,
  resolveDamage: boolean
): { fusedMedianMs: number; splitMedianMs: number } {
  const a = () => tickFused(frame, dt, resolveDamage);
  const b = () => tickSplit(frame, dt, resolveDamage);
  const checkA = a();
  const checkB = b();
  if (!sameNumbers(checkA.x, checkB.x) ||
      !sameNumbers(checkA.y, checkB.y) ||
      !sameNumbers(checkA.health, checkB.health)) {
    throw new Error("Variants are not equivalent");
  }

  // Consume part of output to prevent dead-code elimination.
  let checksum = 0;
  function run(operation: () => NextFrame): number {
    const start = performance.now();
    const output = operation();
    if (output.x.length > 0) {
      checksum += output.x[0] + output.y[0] + output.health[0];
    }
    return performance.now() - start;
  }

  for (let i = 0; i < 8; i++) {
    run(a);
    run(b);
  }

  const ta: number[] = [];
  const tb: number[] = [];
  for (let i = 0; i < 24; i++) {
    if (i % 2 === 0) {
      ta.push(run(a));
      tb.push(run(b));
    } else {
      tb.push(run(b));
      ta.push(run(a));
    }
  }
  if (!Number.isFinite(checksum)) throw new Error("Invalid checksum");
  return {
    fusedMedianMs: medianMs(ta),
    splitMedianMs: medianMs(tb),
  };
}

const benchmarkFrame = makeFrame(200_000);
console.log({
  noDamage: compareTicks(benchmarkFrame, 0.016, false),
  withDamage: compareTicks(benchmarkFrame, 0.016, true),
});
```

This harness **includes result-buffer allocation cost**. That is fair if the real application allocates per tick. If the application uses buffer pools or double buffering, compare implementations under **the same buffer-reuse contract** rather than giving only one variant that advantage. A single tick can be short and noisy: rigorous conclusions need longer warm-up, batched iterations, separate process runs, and GC/latency-distribution tracking.

### 14.2. Configurations to Measure

| Test dimension | Cases worth trying | Reason |
|---|---|---|
| **Scale** | Small, medium, very large N | Working set and loop overhead shift |
| **Damage frequency** | Never, rare, every frame | Benefit of skipping a phase depends on schedule |
| **Event density** | 10 IDs, 1% of entities, all entities | Scan vs. ID-indexed lookup? |
| **Layout** | AoS, SoA, chunk | Separate loop structure gains from layout gains |
| **Outputs** | Allocate, pool, double buffer | Allocation/GC cost may dominate |
| **Runtime/hardware** | Engine version, CPU configuration | Results do not transfer automatically across platforms |
| **Precision** | Float32/Float64 where contract allows | Never trade precision away just for speed |
| **Concurrency** | Single worker, multiple workers | False sharing, contention, snapshots |

Never report "split loops are X% faster" without specifying whether damage ran, `N`, layout, and measurement method. An optimization that **helps only when damage is rare** can still be highly valuable if that matches production — yet it does not prove split is faster when all phases run.

## 15. End-to-End Cost Matters More Than a Microbenchmark

Suppose profiling shows the movement loop accounts for 10% of frame time, while the remaining 90% sits in rendering, GPU communication, I/O, or other systems. Doubling the speed of that loop alone yields a maximum overall speedup under simple Amdahl's Law of:

\[
S = \frac{1}{0.9 + \frac{0.1}{2}}
  \approx 1.053
\]

That means total frame time drops by only about **5.3%** under the model, not 50%. If splitting raises allocations, adds synchronization, or slows down other systems reading the data, real savings can be smaller still.

**Metrics to review together:** CPU time, per-frame/request latency, p95/p99, bytes read/written, peak memory, allocations, GC, cache misses (if profiler supports), index/dispatch overhead, and correctness. Measure on real data or representative distributions, not a tiny zero-filled array.

### Common Benchmark Biases

- **JIT warm-up/deoptimization:** code runs fast only after JIT optimization; changing types can trigger deopts.
- **GC and allocations:** occasional slow runs caused by GC cannot be ignored if p99 matters.
- **Order effects:** the second variant may enjoy a warm cache from the first; alternate execution order repeatedly.
- **Dead-code elimination:** unconsumed work may be optimized away; consume outputs carefully.
- **Unrepresentative data:** single `N`, uniform entity states, or missing real event distributions.
- **Semantic mismatch:** one variant skips work the product still requires; such comparisons are invalid.
- **Changing too many variables:** switching AoS→SoA, fusion→fission, and adding threads simultaneously hides causality.

## 16. Controlled Refactoring Workflow

1. **Measure the real bottleneck:** locate which loop/system consumes time, what work it performs, and which latency target matters.
2. **Map read/write sets:** list columns, relationships, hot/cold fields, and per-phase frequencies.
3. **Identify invariants:** update ordering, cross-entity dependencies, side effects, consistency level, aliasing, and ownership.
4. **Formulate a concrete hypothesis:** e.g., "splitting damage lets us skip scanning health on 95% of frames" rather than "splitting will be faster."
5. **Write equivalence tests:** compare fused and split with phases on/off, empty sets, edge cases, and anomalous values.
6. **Separate functions by responsibility:** each kernel receives only needed data; keep parsing/validation at boundaries rather than per element.
7. **Evaluate layout:** if splitting loops leaves fields tangled in large objects, benchmark SoA/chunks separately.
8. **Choose scheduling:** which phases run always, on events, on subsets, or in parallel.
9. **Measure fairly:** identical inputs, outputs, and math; warm-up, multiple `N`, multiple runs; note allocation costs.
10. **Compare system-wide:** check allocations, GC, cache/CPU, p95/p99, frame/request time, and data update costs.
11. **Keep the simplest design meeting targets:** if splitting yields negligible gains, do not keep added complexity.
12. **Monitor after rollout:** event distributions and dataset sizes evolve, which can invalidate prior trade-offs.

## 17. Misconceptions to Avoid

**"Splitting one loop into two makes the CPU read fewer bytes."** False. If both phases run and touch the same total data, reads may stay flat or increase from repeated passes.

**"If `entity.health` isn't in code, cache won't load health bytes."** You cannot infer that with unguaranteed AoS/object layouts. Consider cache lines, actual layout, and profiler data.

**"Loop fission and SoA are the same thing."** No. One changes **processing structure**, the other changes **data layout**. They complement each other but must be evaluated separately.

**"One big loop is always better because it scans once."** No. It can run unnecessary phases, add branches, and prevent subset filtering.

**"All phases can be reordered because they read different fields."** Not necessarily. Cross-field invariants, side effects, aliasing, loop-carried dependencies, or snapshot rules may forbid it.

**"`Readonly` makes typed arrays immutable."** No. TypeScript's `Readonly` does not freeze typed-array elements at runtime.

**"Splitting into ECS systems is automatically cache-friendly."** No. Component layout, queries, archetypes/chunks, scheduling, and actual data determine cache behavior.

**"Simple loops automatically trigger SIMD."** No. Vectorization depends on runtime/compiler, operations, dependencies, and hardware.

**"A faster microbenchmark means proportionally faster frames/requests."** No. Account for Amdahl's law, conversions, allocations, GC, I/O, and overall system costs.

## 18. Applied Exercises

### Scenario A — Movement Every Frame, Rare Damage

A game has 200,000 entities moving 60 times/second, while damage occurs on roughly 5% of frames. Should you split the `Position/Velocity` update from the `Health/Damage` loop?

> **Hint:** There is a solid reason to test it: schedules differ and the damage phase can usually be skipped. Yet a branched fused baseline also avoids reading health when disabled, so measure both including allocations and frame latency. If damage hits very few entities, consider ID-list processing instead of scanning the full column.

### Scenario B — Every System Always Needs the Same Two Columns

Two independent operations both read `vx` and `vy`, run every frame, and have no side effects. A developer wants two passes because "loop fission is good for cache." Should you agree?

> **Hint:** Unsupported. Fusion can reuse `vx/vy` in a single pass. Measure on representative data; compare code complexity and compiler optimization.

### Scenario C — One Million Objects Containing Metadata

An application manages one million objects with `x, y, vx, vy, name, inventory, notes`. Movement math never reads metadata. Is splitting one loop into two enough to guarantee fewer cache misses?

> **Hint:** No. Splitting clarifies responsibilities, yet AoS and runtime object layout can keep accesses scattered. Consider SoA/chunk layouts for movement fields and measure, factoring in ID/offset mapping maintenance.

### Scenario D — Cross-Element Dependencies

Each `position[i]` depends on the **updated** `position[i-1]`. A team wants to split computing all velocities from updating all positions. What is the risk?

> **Hint:** Loop-carried dependencies can alter outputs; recall the counterexample in Section 11. Prove order preservation or design an equivalent algorithm under the contract.

### Scenario E — Too Many Buffer Allocations

The split version wins CPU microbenchmarks yet raises p99 latency due to allocating fresh typed arrays every frame. What should you do?

> **Hint:** Profile GC and allocations. Consider pools, double buffering, or ownership-managed buffer reuse; benchmark swap/copy costs and verify no aliasing or race occurs.

### Scenario F — ECS Subset Queries

`DamageSystem` affects only 150 out of one million entities. One design scans all of `health` checking `pendingDamage > 0`. How can you cut the work?

> **Hint:** Maintain an event/ID list, look up `entityId → offset`, and process only affected entities when event density is low enough. That changes algorithm and indexing, so weigh random access, duplicate events, and mapping maintenance.

### Scenario G — Unfair Benchmark

Team A runs fused on AoS; Team B runs split on SoA plus event filtering. B runs 30% faster on one machine. Can you conclude loop fission delivered 30%?

> **Hint:** No. Layout, work volume, and scheduling all changed at once. Run staged experiments: identical layout/semantics first, then SoA alone, then scheduler/event filtering, and finally the integrated benchmark.

## Conclusion

**Splitting loops to avoid reading unnecessary fields** organizes processing around **distinct field sets and execution frequencies**. It shines when a phase can be skipped, when consumers need disjoint columns, or when a scheduler/ECS runs systems over matching component groups. Paired with SoA/chunks, splitting can enable spatial locality, smaller working sets, and batch/SIMD optimizations — yet **never guarantees fewer cache misses or higher speed automatically**.

In DOP, define explicit read/write sets, ownership, invariants, and outputs for every transformation; reorder only after proving or testing equivalence. In DOD, weigh both the gain of **skipping unneeded work** and the cost of **extra scans, allocations, synchronization, and lost reuse**. Base the final choice on **real workloads and measurements**, not on the name "loop fission" alone.
