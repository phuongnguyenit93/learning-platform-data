# Isolating Performance-Critical Parts to Keep the Rest Maintainable

In the **Data-Driven Design** chapter of **Data-Oriented Programming (DOP)**, an important design choice is **not turning the entire application into micro-optimized code just because a few loops are slow**. Most of a system's code needs to be readable, testable, easy to evolve for business rules, and easy to integrate with APIs. Only a few processing paths truly need maximum throughput, lower latency, or fewer memory accesses.

For example, a game with hundreds of thousands of entities may need to update positions every frame, yet player management, permissions, history persistence, and settings are rarely CPU bottlenecks. Forcing the whole application to store everything in parallel arrays, integer indices, and raw buffer arithmetic just to serve the position-update step can incur **maintenance costs and data-mismatch risks greater than the performance gain**.

A better approach is to **isolate the hot path, define clear contracts at its boundary, allow the hot path to use an optimized representation, and keep the bulk of the application in an understandable model**. This combines two concerns:

- **DOP:** data with explicit contracts, processing functions with clear inputs/outputs, controlled mutable state, and preventing hidden dependencies from spreading across the app.
- **Data-Oriented Design (DOD):** choosing memory layout, locality, ECS, batch processing, or SIMD based on real access patterns, especially once a bottleneck is measured.

**Lesson objectives:** know how to find what is worth optimizing; design a boundary layer between business code and high-performance kernels; prove equivalence; measure data conversion costs too; and recognize when keeping a simple algorithm beats a complex optimization.

## 1. Optimizing One Piece of Code Differs from Optimizing the Whole System

A system's goal is typically meeting **observable requirements**, such as:

| Requirement | Example | Metrics to Observe |
|---|---|---|
| User responsiveness | Looking up a profile or order list | Request latency p95/p99 |
| Simulation speed | Updating entity positions | Time per tick, ticks/second |
| Background data processing | Aggregating one million records | Records/second, batch completion time |
| Memory | Running on RAM-constrained machines | Working set, peak memory, allocations |
| Operating cost | High-traffic cloud service | CPU/second, I/O, instance count needed |
| Correctness | No misrecorded orders, no dropped events | Invariants, error rate, consistency |

A kernel can get faster while an endpoint does not, because most time is still spent waiting on a database or network. A buffer layout can lower CPU while sharply raising snapshot and GC costs. An optimization that breaks event order or introduces a data race **is not a valid optimization**.

Therefore distinguish:

1. **Kernel hot path:** the loop or algorithm consuming significant CPU time.
2. **Task hot path:** the full workflow executing a job, including querying, mapping, processing, and emitting output.
3. **Product hot path:** work impacting user goals and actual SLOs.

Optimize (1) only when it has a real chance to improve (2) and (3), or when another goal such as power or memory reduction has been established.

## 2. Find Optimization Targets Using Evidence

Before changing data structures, gather:

- **End-to-end trace:** how much time does a request or batch spend on I/O, queue waits, CPU processing, serialization?
- **CPU profile:** which functions/loops actually consume time under representative workloads?
- **Allocation/GC profile:** are too many objects or buffers allocated? Do GC pauses inflate p99?
- **Access patterns:** how many fields read, keyed lookup or sequential scan, single-record or whole-array updates?
- **Size and distribution:** small or large N, hot/cold data split, read/write ratio, thread or worker count?
- **Correctness conditions:** ordering, numeric precision, versioning, element dependencies, write permissions, and recoverability.

A guiding model is **Amdahl's law**. If a portion accounting for fraction `p` of task time is sped up by factor `s`, the ideal overall speedup is:

\[
S_{\mathrm{total}} = \frac{1}{(1-p)+p/s}
\]

For example, a motion kernel takes **25%** of frame time. If the kernel becomes **2×** faster, modeled total speedup is only:

\[
S_{\mathrm{total}}=\frac{1}{0.75+0.25/2}\approx 1.143
\]

That is roughly **14.3% faster** overall for the frame, not 100%. This is a simple model; `p` must be measured, and actual outcomes depend on contention, GC, synchronization, and other affected parts.

**Principle:** profile to find **what is worth optimizing**, then use hardware mental models to form hypotheses; never pick AoS, SoA, or SIMD by gut feeling.

## 3. Split the System into Stable Zones and Optimizable Zones

Designs can often be divided into:

| Zone | Priority | Suitable Representation |
|---|---|---|
| **API, UI, business rules** | Understandability, clear permissions, evolvability | Domain types, named objects, typed results |
| **Task orchestration** | Correct ordering, error handling, clear transactions | Commands, snapshots, explicit functions |
| **Boundary adapter** | Validate and convert representations without losing semantics | Parsers, projections, ID → position indexes |
| **Hot kernel** | Efficient memory access and tight loops | Typed arrays, SoA, chunks, specialized algorithms |
| **Output adapter** | Return stable contracts without leaking internal layout | DTOs, snapshots, processed results |

```mermaid
flowchart LR
    U["API / business<br/>understandable model"] --> V["Validate / select snapshot"]
    V --> A["Input adapter<br/>columns, IDs, indexes"]
    A --> K["Hot kernel<br/>SoA / batch / SIMD if appropriate"]
    K --> O["Output adapter<br/>contracted results"]
    O --> U
    T["Profile + benchmark"] -.-> K
    T -.-> A
    T -.-> O
```

**The boundary is where data storage layout is allowed to change.** The kernel can move from a TypeScript loop to a native library, WebAssembly, or another implementation while API/business code never needs to know offsets, alignment, or cache lines—as long as the contract holds.

Not every application needs five classes or multiple architectural layers. For small problems, one **adapter function** and one **processing function** may suffice. The goal is containing optimization details, not creating useless abstractions.

## 4. Write Boundary Contracts Before Changing Layout

When two parts use different representations, establish a clear commitment on:

| Contract Topic | Questions to Answer |
|---|---|
| **IDs and ordering** | Which ID maps to which offset? Is order stable across inserts/deletes? |
| **Input data** | Types, limits, units, which data is already validated? |
| **Calculation semantics** | Compute on current snapshot or already-updated state? |
| **Precision** | Is Float32 enough, must results match bit-for-bit? |
| **Ownership** | Who may mutate buffers, who may hold references, and until when? |
| **Update timing** | When is the kernel rebuilt or synchronized with the data source? |
| **Errors** | How are missing data, NaN, overflow, duplicate records, and version mismatches handled? |
| **Output** | Return only needed results or whole state? Is there an element limit? |
| **Recoverability** | If the kernel fails mid-tick, can it corrupt source state? |

In particular, **data inside the kernel must never silently become a second source of truth**. If business logic edits velocity, health, or active status, the optimization layer needs synchronization, snapshot rebuilds, or controlled update events. Otherwise, two layers may reflect two different versions of the same entity.

A sound contract specifies **who can change which values**, when a snapshot is valid, and when data may lag.

## 5. Running Example: Updating Entity Motion

Suppose a simulation has a readable domain model:

```ts
type Actor = Readonly<{
  id: string;
  displayName: string;
  health: number;
  active: boolean;
  position: Readonly<{ x: number; y: number }>;
  velocity: Readonly<{ x: number; y: number }>;
}>;

type PositionUpdate = Readonly<{
  id: string;
  x: number;
  y: number;
}>;
```

In the UI and business layer, `displayName` and `health` matter. Yet **each motion tick** needs only:

- ID to return positions for the right entities;
- `active` to select entities to process;
- `position.x/y` and `velocity.x/y` to compute new positions;
- `dt` as the simulation step duration, in the same units as velocity.

There is no reason to force the kernel to read `displayName` or `health` every tick. Still, to keep the API model clear, we **do not need to delete those fields from `Actor`**; simply map to a compact structure at the boundary.

### 5.1. Data Contract and Validation Before Processing

```ts
function validateMotionInput(
  actors: ReadonlyArray<Actor>,
  dt: number
): void {
  if (!Number.isFinite(dt) || dt < 0 || dt > 1) {
    throw new Error("dt must be finite in [0, 1]");
  }
  if (actors.length > 1_000_000) {
    throw new Error("Exceeded example entity limit");
  }

  const ids = new Set<string>();
  for (const actor of actors) {
    if (actor.id.length === 0 || ids.has(actor.id)) {
      throw new Error("Empty or duplicate ID");
    }
    ids.add(actor.id);

    const numbers = [
      actor.position.x, actor.position.y,
      actor.velocity.x, actor.velocity.y,
    ];
    if (!numbers.every(Number.isFinite)) {
      throw new Error("Position and velocity must be finite");
    }
  }
}
```

In the example, values are assumed to share one unit system; a physics system may need contracts for m/s, seconds, pixels, or a specific coordinate system. `Number.isFinite` does not bound magnitude, so **multiplication and addition can still overflow** on huge inputs. The downstream kernel checks for finite outputs before committing a step.

Domain-specific validation such as whether `health` is valid belongs at the **boundary creating/modifying `Actor`**, rather than forcing the motion kernel to revalidate unused fields. Never feed `unknown` from HTTP or queues straight into the kernel trusting TypeScript types at runtime.

## 6. Reference Version: Prioritizing Clarity and Testability

Before optimizing, keep a readable version as a **semantic baseline**:

```ts
function stepReference(
  actors: ReadonlyArray<Actor>,
  dt: number
): PositionUpdate[] {
  validateMotionInput(actors, dt);

  const updates: PositionUpdate[] = [];
  for (const actor of actors) {
    if (!actor.active) continue;

    const x = actor.position.x + actor.velocity.x * dt;
    const y = actor.position.y + actor.velocity.y * dt;
    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new Error("Non-finite motion result");
    }
    updates.push({ id: actor.id, x, y });
  }
  return updates;
}
```

Strengths of the baseline:

- Readable: arithmetic matches business meaning directly.
- Does not mutate `actors` or nested objects.
- Fresh output with clear matching IDs.
- Deterministic output order: **preserves the order of active actors in input**.
- Easy to write small tests, including inactive actors and negative coordinates.

The baseline is not necessarily fastest over thousands of ticks, because it traverses objects and allocates output objects every pass. Yet **that very clarity** makes it valuable as a **correctness oracle**, even when production runs an optimized kernel.

## 7. Specialized Kernel: SoA and Isolated State

Now suppose profiling reveals the motion update is genuinely a hotspot across many entities. We can use **Structure of Arrays (SoA)**:

```text
id:       [id0, id1, id2, ...]
active:   [  1,   0,   1, ...]
x:        [ x0,  x1,  x2, ...]
y:        [ y0,  y1,  y2, ...]
vx:       [vx0, vx1, vx2, ...]
vy:       [vy0, vy1, vy2, ...]
```

Each index `i` represents **the same actor** across every column. Contiguous numeric columns are good candidates for sequential scans. `displayName` and `health` **are absent from the kernel**, as they do not participate in motion math.

To protect state if a step fails, the example uses **two position buffers**: reading from current `x/y`, writing into `nextX/nextY`, and swapping roles only after the entire step succeeds validly. This prioritizes **immutability and recoverability**; in another problem, in-place updates may be faster and save memory if no rollback guarantee is needed.

```ts
class MotionKernel {
  private readonly ids: string[];
  private readonly active: Uint8Array;
  private readonly vx: Float64Array;
  private readonly vy: Float64Array;
  private x: Float64Array;
  private y: Float64Array;
  private nextX: Float64Array;
  private nextY: Float64Array;

  // Accepts only snapshots already validated at the boundary.
  constructor(actors: ReadonlyArray<Actor>) {
    const n = actors.length;
    this.ids = new Array<string>(n);
    this.active = new Uint8Array(n);
    this.x = new Float64Array(n);
    this.y = new Float64Array(n);
    this.vx = new Float64Array(n);
    this.vy = new Float64Array(n);
    this.nextX = new Float64Array(n);
    this.nextY = new Float64Array(n);

    for (let i = 0; i < n; i++) {
      const actor = actors[i];
      this.ids[i] = actor.id;
      this.active[i] = actor.active ? 1 : 0;
      this.x[i] = actor.position.x;
      this.y[i] = actor.position.y;
      this.vx[i] = actor.velocity.x;
      this.vy[i] = actor.velocity.y;
    }
  }

  advance(dt: number): void {
    if (!Number.isFinite(dt) || dt < 0 || dt > 1) {
      throw new Error("Invalid dt");
    }
    for (let i = 0; i < this.ids.length; i++) {
      const x = this.active[i] === 1
        ? this.x[i] + this.vx[i] * dt
        : this.x[i];
      const y = this.active[i] === 1
        ? this.y[i] + this.vy[i] * dt
        : this.y[i];
      if (!Number.isFinite(x) || !Number.isFinite(y)) {
        // Not swapped yet: current snapshot remains intact.
        throw new Error("Invalid motion step");
      }
      this.nextX[i] = x;
      this.nextY[i] = y;
    }

    const oldX = this.x;
    const oldY = this.y;
    this.x = this.nextX;
    this.y = this.nextY;
    this.nextX = oldX;
    this.nextY = oldY;
  }

  exportPositions(): PositionUpdate[] {
    const updates: PositionUpdate[] = [];
    for (let i = 0; i < this.ids.length; i++) {
      if (this.active[i] !== 1) continue;
      updates.push({
        id: this.ids[i],
        x: this.x[i],
        y: this.y[i],
      });
    }
    return updates;
  }
}
```

**Scoped reading:** inside `advance`, the hot loop touches only `active`, `x`, `y`, `vx`, `vy`, and the two output buffers. It never touches names or health. The loop has branches, two writes, and `Number.isFinite` checks; do not claim it is maximally optimal or guaranteed to auto-vectorize. It is a **variant to benchmark**, not a performance verdict.

**Ownership boundary:** internal buffers stay encapsulated behind the class API and are never returned directly to consumers. `exportPositions` builds new objects rather than granting write access to `x/y`. TypeScript's `private` keyword is not a security boundary against untrusted JavaScript; treat this as ownership organization **among trusted modules**. Where stronger isolation is required, use module encapsulation or isolated execution contexts as needed.

## 8. The Adapter Converts Representations, Not Business Rules

Using the kernel, the orchestration layer can:

1. Receive a validated `Actor` snapshot.
2. Convert the snapshot into columns **once**.
3. Run multiple `advance` steps without converting back and forth into objects each tick.
4. Export results only when consumers need them.
5. Merge results back into the domain model or a response DTO by ID.

```mermaid
flowchart TD
    A["Contracted Actor snapshot"] --> B["validateMotionInput"]
    B --> C["Create MotionKernel once"]
    C --> D["advance(dt) for many ticks"]
    D --> E{"Need to export results?"}
    E -->|"Not yet"| D
    E -->|"Yes"| F["exportPositions"]
    F --> G["Match IDs / update read model"]
    G --> H["API, UI, persistence"]
```

Business code does not need to know position `i` inside `Float64Array`. It receives `PositionUpdate` items carrying ID, x, and y as before. Even if internal layout changes, consumers keep a stable contract.

### 8.1. Merging Results Back to the Domain Model

```ts
function applyPositionUpdates(
  actors: ReadonlyArray<Actor>,
  updates: ReadonlyArray<PositionUpdate>
): Actor[] {
  const byId = new Map<string, PositionUpdate>();
  for (const update of updates) {
    if (byId.has(update.id) ||
        !Number.isFinite(update.x) ||
        !Number.isFinite(update.y)) {
      throw new Error("Duplicate update ID or invalid coordinate");
    }
    byId.set(update.id, update);
  }

  const remaining = new Set(byId.keys());
  const result = actors.map((actor) => {
    const update = byId.get(actor.id);
    if (update === undefined) return actor;
    if (!actor.active) {
      throw new Error("Cannot change position of inactive actor");
    }
    remaining.delete(actor.id);
    return {
      ...actor,
      position: { x: update.x, y: update.y },
    };
  });
  if (remaining.size > 0) {
    throw new Error("Update provided for non-existent ID");
  }
  return result;
}
```

The adapter **does not automatically grant permission** to write into the source of truth in multi-user or multithreaded settings. If source data changed after the kernel was built, check versions/snapshots before committing; otherwise `applyPositionUpdates` could overwrite newer positions.

This example also **does not support updating `active` or `velocity` mid-session**: if those values change, the system must rebuild the kernel or add a validated update API backed by an ID index. Never let consumers mutate columns directly and hope all views stay consistent.

### 8.2. When Is an ID → Offset Mapping Needed?

The kernel currently scans all actors in fixed order, needing no ID lookups per tick. To handle commands like `SetVelocity(actorId, ...)`, you can maintain a `Map<string, number>` from ID to offset. Yet that index carries **memory and maintenance cost on add/delete/move**, so omit it until point updates are actually needed. Exporting results in this example uses the parallel `ids` array at matching indices, avoiding a reverse map lookup per element.

## 9. Test Equivalence Before Measuring Speed

The first requirement of any optimization is **results still satisfy the contract**.

```ts
const sampleActors: Actor[] = [
  {
    id: "a",
    displayName: "Character A",
    health: 100,
    active: true,
    position: { x: 10, y: 20 },
    velocity: { x: 2, y: -4 },
  },
  {
    id: "b",
    displayName: "Character B",
    health: 80,
    active: false,
    position: { x: -5, y: 3 },
    velocity: { x: 100, y: 100 },
  },
  {
    id: "c",
    displayName: "Character C",
    health: 60,
    active: true,
    position: { x: -1, y: 0 },
    velocity: { x: 0, y: 3 },
  },
];

const dt = 0.5;
const expected = stepReference(sampleActors, dt);

validateMotionInput(sampleActors, dt);
const kernel = new MotionKernel(sampleActors);
kernel.advance(dt);
const actual = kernel.exportPositions();

if (expected.length !== actual.length) {
  throw new Error("Returned entity count mismatch");
}
for (let i = 0; i < expected.length; i++) {
  if (expected[i].id !== actual[i].id ||
      !Object.is(expected[i].x, actual[i].x) ||
      !Object.is(expected[i].y, actual[i].y)) {
    throw new Error("Kernel differs from reference result");
  }
}
console.log(actual);
// a -> { x: 11, y: 18 }
// c -> { x: -1, y: 1.5 }
```

This test verifies:

- **Inactive** actors are not emitted as updates.
- Active actors retain snapshot order.
- With identical `Float64` expressions and small inputs, exact values can be checked.
- `displayName` and `health` need not enter the kernel to be preserved in the domain model.

**Additional tests needed:** empty array, duplicate IDs, missing/invalid numeric fields, negative or >1 `dt`, multiple consecutive steps, results exceeding finite bounds, actor state changes post-snapshot, and export errors between stages. If a variant switches to `Float32`, arithmetic comparisons must use an appropriate error tolerance contract; never treat reduced precision as an automatically equivalent optimization.

## 10. Conversion Cost: Optimizing a Kernel Does Not Guarantee Optimizing the Task

Suppose there are `K` ticks between snapshot rebuilds and exports. A simple cost model is:

\[
C_{\mathrm{kernel\,path}} =
C_{\mathrm{import}} + K\,C_{\mathrm{tick\,hot}} + C_{\mathrm{export}}
\]

While a representative reference cost is:

\[
C_{\mathrm{reference\,path}} = K\,C_{\mathrm{tick\,reference}}
\]

Here:

- `C_import`: time to validate/convert data into columns.
- `C_tick_hot`: cost per `advance`, including buffer reads/writes.
- `C_export`: time to build ID-tagged output at the outer boundary.
- `C_tick_reference`: cost per step of the reference implementation **under the exact same task contract**, potentially including applying updates back to state between ticks.

**These two formulas are not equivalent benchmarks by default:** ensure both paths actually advance state across `K` ticks and yield the same final result. If one side only builds update lists without applying state while the other keeps simulating, the comparison is invalid.

### Hypothetical Numerical Example

Suppose on one workload:

| Component | Hypothetical Cost |
|---|---:|
| One-time SoA import | 4 ms |
| Hot tick | 0.4 ms |
| Result export | 3 ms |
| Reference tick with state update | 1 ms |

For **one tick**, the kernel path spends roughly `4 + 0.4 + 3 = 7.4 ms`, whereas the reference path spends roughly `1 ms`. For **100 ticks**, the kernel path spends `4 + 100 × 0.4 + 3 = 47 ms`, compared to `100 ms` on the reference path. These numbers **illustrate cost amortization only**, not measurements from a real platform.

When import/export is required **every tick**, the trade-off shifts. When actor count is small, extra buffers and conversions can cost more than objects. **A sound hot path needs an appropriate data lifecycle**, not merely a tidy-looking loop.

## 11. Ownership, Mutation, and Snapshots Must Be Designed Together with Optimization

Keeping a kernel mutable to avoid per-tick allocations can make sense inside a small controlled region. Yet the biggest risk is **another part of the system modifying data mid-run** or consumers holding references to reused buffers.

| Rule | Reason |
|---|---|
| Kernel owns buffers and never returns mutable references | Prevents callers from mutating or overwriting active state |
| Adapter handles record conversion and ID matching | Keeps offsets and layout from leaking into APIs |
| Commit results only when the processing step succeeds | Avoids publishing half-finished state on failure |
| Require version or snapshot boundary before write-back | Prevents overwriting newer changes from the source |
| Modify topology/active/velocity via controlled APIs | Prevents columns and indices from drifting out of sync |
| When multithreaded, declare each system's read/write permissions | Prevents data races and inconsistent results |

**Double buffering** in the example ensures a failed step prior to swapping leaves current position arrays intact. It does not automatically protect every case: failures can still happen after the kernel commits yet before persistence writes to storage; cross-component transactions still need dedicated mechanisms.

Conversely, if each tick is independent per element, needs no rollback, and has a single owner, **in-place** updates may be worth benchmarking. Whenever taking that optimization, document why double buffering was dropped and add matching tests.

## 12. How Much Authority Should an Optimized Zone Have?

The principle of **least privilege** applies not only to security, but also to design:

1. The motion kernel **needs no database, network, or logger** inside its loop.
2. It needs no knowledge of logged-in users or display names.
3. It needs only valid numeric arrays, `active`, and `dt`.
4. It writes only to position buffers it owns itself.
5. It returns contracted outputs or raises errors handleable by the orchestration layer.

As a result, swapping an algorithm, adding SIMD, or running the kernel in a worker does not force business logic to change. **Fewer dependencies isolate risk**: easier baseline comparison, easier variant testing, easier rollback.

Not every function must be strictly pure. A kernel with owned mutable buffers still fits DOP thinking if **state boundaries are clear, invariants hold, and inputs/outputs have explicit contracts**.

## 13. Choosing the Right Level of Optimization: Algorithm, Layout, or Multithreading?

Not every bottleneck needs SoA or SIMD. A typical selection order is:

| Measured Issue | Solution to Try First | When Is Deeper Optimization Needed? |
|---|---|---|
| ID lookup via full-array scan | ID index / suitable algorithm | When lookup algorithm is already sound yet cache/metadata dominates |
| Repeated N+1 database queries | Batch queries, selective joins, indexes | When CPU processing of results remains the hotspot |
| Scanning one numeric field across many records | Pick only needed columns, SoA / columnar | When kernel is large enough and conversion cost amortizes |
| Every tick allocates many temp objects | Reusable buffers or controlled snapshots | When allocation/GC is genuinely the bottleneck |
| Multiple passes over same components | Select fusion/fission from read/write sets | When locality or vectorization remains limiting |
| CPU runs uniform math over arrays | Batching, vectorization/SIMD if platform supports | After measuring scalar version and verifying precision |
| One core lacks throughput | Partition independent work across workers | After weighing contention, memory bandwidth, and coordination |

**Algorithmic optimization usually precedes constant-factor optimization.** For instance, a million `O(n)` ID lookups likely need an index rather than trying to speed up a linear scan with SIMD.

Especially on modern CPUs, **AoS is not always slower than SoA** and **typed arrays do not guarantee SIMD**. Cache lines, prefetchers, compiler/JIT, GC, physical layout, data sizes, and access distributions all affect outcomes. Hardware mental models are useful for forming hypotheses, not predicting guaranteed wins.

## 14. Isolating Systems in ECS While Keeping Business Logic Independent

In **Entity Component System (ECS)**, an example of read/write sets:

```text
MovementSystem:
  READ: Position, Velocity
  WRITE: NextPosition

DamageSystem:
  READ: Health, IncomingDamage
  WRITE: NextHealth

InventorySystem:
  READ: Inventory, ItemDefinition
  WRITE: InventoryCommands
```

If `MovementSystem` is the hotspot, only this system can adopt an optimized SoA/chunk layout. Inventory or dialogue systems keep models convenient for business rules. A scheduler runs systems matching component sets while adapters export data back to APIs/gameplay.

**Warnings:**

- If `Position` participates in two systems, clarify when the render system reads new positions.
- Adding/removing entities or changing archetypes can **shift component offsets**; entity → offset indices must stay updated.
- Two systems writing the same component cannot safely run in parallel by default.
- If only a tiny fraction of entities take damage, an **ID-keyed event list** may outperform scanning every component; that is an **algorithmic** change, not merely layout.
- A system optimized for contiguous data can still be bound by synchronization, GPU, I/O, or other systems.

ECS helps express **the data groups a system truly needs**, yet not every application should rewrite its whole architecture into ECS just to isolate one hot path.

## 15. Multi-Layer Testing for Optimized Zones

Speed benchmarks alone are insufficient. Maintain distinct test layers:

| Test Level | What Must Be Proven |
|---|---|
| **Contract unit tests** | Valid inputs, right IDs, inactive actors, `dt`, and output types |
| **Differential tests** | Reference and kernel return equivalent results on the same snapshot |
| **Property-based tests** | Across many generated valid inputs, invariants always hold |
| **Boundary tests** | Empty inputs, duplicate IDs, NaN/Infinity, size limits, overflow |
| **Lifecycle tests** | Multiple ticks, kernel rebuilds, active/velocity edits, snapshots/versions |
| **Concurrency tests** | No data races, no half-written snapshot reads, no version overwrites |
| **API/contract tests** | Internal structure changes while external DTOs/commands stay valid |
| **Performance regression** | Compare against baseline on representative workloads with distributions and budgets |

### Testing Multiple Ticks and Applying Results Back to the Domain

```ts
function updateActorsFromStep(
  actors: ReadonlyArray<Actor>,
  dt: number
): Actor[] {
  return applyPositionUpdates(
    actors,
    stepReference(actors, dt)
  );
}

let referenceActors: Actor[] = sampleActors;
const multiKernel = new MotionKernel(sampleActors);
for (let tick = 0; tick < 3; tick++) {
  referenceActors = updateActorsFromStep(referenceActors, 0.25);
  multiKernel.advance(0.25);
}

const expectedAfterThree = referenceActors
  .filter((actor) => actor.active)
  .map((actor) => ({
    id: actor.id,
    x: actor.position.x,
    y: actor.position.y,
  }));
const actualAfterThree = multiKernel.exportPositions();

if (expectedAfterThree.length !== actualAfterThree.length) {
  throw new Error("Update count mismatch after multiple ticks");
}
for (let i = 0; i < expectedAfterThree.length; i++) {
  if (expectedAfterThree[i].id !== actualAfterThree[i].id ||
      !Object.is(expectedAfterThree[i].x, actualAfterThree[i].x) ||
      !Object.is(expectedAfterThree[i].y, actualAfterThree[i].y)) {
    throw new Error("State not equivalent after multiple ticks");
  }
}
```

Here the baseline **genuinely updates state between ticks** by creating updated actors and merging positions by ID. This is crucial: never compare a multi-step kernel against a reference function repeatedly evaluating from the initial snapshot and conclude "the kernel is right and fast."

If numeric algorithms or parallelism change evaluation order, floating-point results may differ in a few bits; define an **acceptable error tolerance** grounded in product semantics. Never widen tolerances so far that business bugs are hidden.

## 16. Benchmarks: Measure the Kernel and Whole System Separately

A two-tier measurement strategy:

**Tier 1 — Kernel microbenchmark:** initialize data outside timing, run multiple ticks, consume outputs, and record `advance` time; measure buffer/GC overhead separately. This tier tests hypotheses about locality and tight loops.

**Tier 2 — Task-contract benchmark:** include validation, kernel creation, source syncing, K ticks, export/apply, serialization, or persistence. Only this tier answers whether the architectural change improves **the real task**.

### Illustrative Harness for the Kernel Path

```ts
import { performance } from "node:perf_hooks";

function timeHotTicks(
  actors: ReadonlyArray<Actor>,
  dt: number,
  count: number
): Readonly<{ ticksMs: number; exportMs: number; checksum: number }> {
  if (!Number.isSafeInteger(count) || count <= 0) {
    throw new Error("count must be a positive integer");
  }
  validateMotionInput(actors, dt);

  // Exclude import from kernel timing.
  const kernel = new MotionKernel(actors);
  const start = performance.now();
  for (let i = 0; i < count; i++) {
    kernel.advance(dt);
  }
  const ticksMs = performance.now() - start;

  const exportStart = performance.now();
  const positions = kernel.exportPositions();
  const exportMs = performance.now() - exportStart;
  const checksum = positions.reduce(
    (sum, p) => sum + p.x + p.y, 0
  );
  return { ticksMs, exportMs, checksum };
}
```

The function measures only `ticksMs` and `exportMs`; import time is unreported, and **no benchmark results are provided in this lesson**. It is not yet a production benchmark suite: add warm-up, multiple independent runs, interleaved comparison order, GC tracking, and ensure every run starts from the same snapshot. `checksum` ensures outputs are consumed, yet does not replace full result verification.

In particular, never let one variant receive pre-validated/pre-converted inputs while another performs all setup inside the timed region if comparing **end-to-end**. When choosing a microbenchmark, explicitly state **which costs were excluded**.

### Key Experimental Axes

| Variable | Cases to Test | Question |
|---|---|---|
| Entity count | 100, 10,000, 1,000,000 | When does conversion pay off? |
| Ticks between exports | 1, 10, 100, 1,000 | Are import/export amortized? |
| Active ratio | 1%, 50%, 100% | Should we scan everything or index an active subset? |
| Layout | Objects, SoA, chunks | Are gains from layout or algorithm? |
| Buffering | In-place, double buffer | Correctness, rollback, bytes written, and memory |
| Precision | Float64 or Float32 when contract allows | What impact does changing precision have? |
| Runtime | Target JIT/engine/CPU | Do results hold across environments? |
| Source updates | Rare vs. frequent | What are rebuild/index/sync costs? |

**Median does not tell the whole story.** If an SLO targets p99, measure tail latency, GC, OS jitter, and memory pressure. A faster hot kernel causing long synchronization pauses can worsen user experience.

## 17. Where Can Optimization Increase Maintenance Cost?

| Change | Potential Benefit | Cost and Risks |
|---|---|---|
| Using `Float64Array` columns | Sequential scans, fewer unused fields | Harder adds/deletes, must align offsets across columns |
| Reusing buffers | Fewer allocations/GC | Needs ownership contracts and buffer validity windows |
| Using `id → offset` index | Fast point updates by ID | Maintenance on delete/swap/archetype moves |
| Using SIMD/native/WASM | Higher arithmetic throughput | Multi-platform builds/tests, data marshaling, precision differences |
| Using multithreading | Utilize multiple cores on independent work | Races, false sharing, contention, scheduling |
| Caching / read models | Fewer repeated queries or conversions | Versioning, invalidation, stale data, higher RAM |
| Code generation | Less boilerplate across uniform kernels | Harder debugging, schema mismatch risk, generator maintenance |

A trade-off is sound when **measured benefits exceed full-lifecycle costs**: development, production bugs, testing, onboarding, refactoring flexibility, and incident response time.

**Optimizing only inside an isolated zone** spares the rest of the system from understanding all these trade-offs. Changing an internal layout does not force the entire API, domain model, and storage layer to change at once.

## 18. Signs You Are Optimizing Too Broadly or Too Early

Warning signs:

1. A change to speed up position updates forces dozens of other modules to switch from IDs to offsets.
2. Every entity must live in numeric arrays even when most features look up records by ID and rarely scan.
3. API functions accept raw `Float64Array`, offsets, and chunk IDs even though consumers only want positions.
4. Developers cannot explain when buffers mutate or who owns them.
5. No simple reference implementation remains to verify correctness against.
6. "Faster" is claimed from a microbenchmark with zero measurements of overall latency.
7. Two parallel state sources need distributed update commands without a clear authority.
8. An optimization alters numeric types and loses precision without treating it as a contract change.
9. The optimization cannot be rolled back without breaking data across other modules.
10. Creation/conversion/allocation costs outweigh kernel gains, especially for small or single-pass datasets.

If these signs appear, the answer is not necessarily abandoning performance. **Pull the optimization behind a smaller boundary**, re-measure, or pick a less invasive option.

## 19. Process for Optimizing While Staying Maintainable

A practical workflow:

1. **Define targets:** SLO, throughput, RAM, CPU, and correctness conditions.
2. **Measure baseline:** end-to-end trace, hotspot profile, time breakdown, and data volumes.
3. **Pick the smallest scope:** one loop, one system, one batch, or one specific algorithm.
4. **Write the contract:** inputs/outputs, IDs, units, write permissions, state, versions, failure cases.
5. **Keep a reference implementation:** prioritize clarity and testability on small datasets.
6. **Design the adapter:** convert representations only at the boundary; never expose offsets/buffers on public APIs.
7. **Build the optimized kernel:** pick algorithms and layouts from read/write sets; avoid unneeded I/O or business logic.
8. **Verify equivalence:** unit, differential, property-based, and boundary tests; verify across multiple ticks.
9. **Measure full lifecycle:** import, K steps, export, allocations, GC, and end-to-end; test multiple sizes.
10. **Assess maintainability:** who owns indexes, who updates sources, can it be debugged and rolled back?
11. **Deploy only when worthwhile:** optimization must solve a real bottleneck without breaking contracts.
12. **Monitor and revisit:** workloads, runtime versions, and hardware can change, making old choices obsolete.

## 20. Common Misconceptions

**"Data-Oriented Design means every module must use SoA."** No. DOD is deciding from access patterns. Business modules under little performance pressure can continue using clear objects/records.

**"The slowest part is always worth optimizing."** Not necessarily. Check what fraction of total time it takes and whether it affects SLOs.

**"Isolating a hot path means copying data on every call."** No. You can import one snapshot once, run many ticks, and export when needed; lifecycle is part of the design.

**"Having an adapter prevents data divergence."** No. Adapters still must enforce versions, IDs, ownership, and sync points.

**"DOP forbids mutable state."** DOP prefers explicit representations and controlled mutation; single-owner mutable buffers inside a kernel can still be sound.

**"Typed arrays are always faster than objects."** No. Gains depend on runtime, item count, access patterns, cache residency, and conversion cost.

**"Using SoA automatically enables SIMD."** No. Compiler/JIT, types, dependencies, and architecture determine vectorization.

**"Initializing a kernel from a snapshot keeps it synced forever."** No. Changes to active flags, velocity, topology, or versions must propagate into the kernel properly.

**"A faster kernel benchmark proves optimization success."** No. Correctness tests and end-to-end measurements including import/export and operational risk are required.

**"Broader optimization brings bigger gains."** No. Broad optimization causes coupling and high maintenance cost; isolating where needed is usually safer.

## 21. Applied Exercises

### Scenario A — Order API Slow Because of the Database

An endpoint returning an order list has p95 latency around 800 ms; traces show 700 ms in database queries and 20 ms mapping objects to DTOs. Someone proposes rewriting all DTOs into typed arrays. What do you prioritize?

> **Hint:** Inspect query plans, indexes, pagination, N+1 queries, and payload bytes first. Optimizing DTO mapping has strict Amdahl limits if mapping takes only 20 ms. Keep the API maintainable and isolate the DB work dominating latency.

### Scenario B — Kernel Runs Many Ticks, Rarely Exports

An app simulates 500,000 entities, running 200 ticks per received snapshot before exporting results. The object version allocates huge numbers of temporary objects and GC spikes. Is SoA worth trying?

> **Hint:** Yes. Import once, hold columnar buffers across ticks, export on demand. Verify state over multiple ticks, import/export costs, memory footprint, and real gains against baseline.

### Scenario C — Updating Velocity Mid-Session

A game receives `SetVelocity("a", 10, 0)` after `MotionKernel` has run several ticks. The business layer updates the `Actor` object, yet the kernel still holds the old velocity. What bug is this?

> **Hint:** Two representations diverged. Designate the source of truth and a mechanism to apply versioned commands to the kernel, or rebuild snapshots at an appropriate boundary. Never let consumers mutate buffers uncontrolled.

### Scenario D — Adding/Deleting Entities with a Mapping

A kernel uses `entityId → offset` and deletes via *swap-and-remove*. After a deletion, the API receives the wrong position for an entity. What was violated?

> **Hint:** The mapping must update the moved entity's offset, delete the old ID, and move **all related columns** consistently. Test add/remove/replace and ensure no snapshot is exported mid-operation.

### Scenario E — Optimization Changes Precision

A team switches from `Float64Array` to `Float32Array`, measures faster runs, yet after tens of thousands of ticks positions drift past business tolerances. Can this be considered a successful optimization?

> **Hint:** No. Results violate the computation contract. Only change precision when acceptable tolerances are defined and cumulative drift is tested.

### Scenario F — A Hot Part Needs Native Code

An app wants to move a numeric loop to WebAssembly while keeping APIs/business logic in TypeScript. Where should the boundary sit?

> **Hint:** Keep contracts independent of native layout. Adapters marshal buffers and enforce ownership/lifetimes, measure call/transfer overhead, and test equivalence on the same snapshot. Never expose internal pointers or offsets to consumers.

### Scenario G — Unfair Benchmark

Team A benchmarks a single-tick reference function including validation; Team B benchmarks a pre-converted kernel running 100 ticks without import/export. B runs much faster. Is that enough evidence to change architecture?

> **Hint:** Not yet. Measure the exact same task, outputs, and tick counts; separate import, compute, and export costs. Verify multi-tick correctness, then run end-to-end benchmarks with representative data and runtime.

## Conclusion

**Isolating performance-critical parts to keep the rest maintainable** is a decision about **boundaries and data ownership**, not merely a speedup trick. Start by measuring bottlenecks; keep domain models and APIs clear enough to evolve; place contract-verifying adapters at boundaries; and let small kernels use SoA, ECS, batching, SIMD, or specialized algorithms when the real workload demands it. A reference implementation and equivalence tests protect correctness across layout changes.

Above all, measure **the full cost of importing data, stepping through multiple passes, exporting outputs, allocations, synchronization, and maintenance**, not just the hot loop's runtime. DOP keeps contracts and state mutations explicit; DOD optimizes paths proven by data. **A successful design makes what needs to be fast faster, while leaving most of the system readable, easy to change, and free from carrying optimization details.**
