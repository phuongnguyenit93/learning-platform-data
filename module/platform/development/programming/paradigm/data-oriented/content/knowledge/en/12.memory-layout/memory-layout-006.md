# Separating Frequently Used Fields from Rarely Used Fields

## Lesson Objectives

In the **Memory Layout** chapter of **Data Oriented Programming**, we do not only ask what attributes an entity has, we also ask: **when the program executes a specific task, which fields are read/written continuously and which fields are almost never needed?**

A structure bundling every attribute of an entity into a single object is often easy to write and convenient to display. However, if a loop running millions of times needs only four numbers and never needs names, notes, or metadata, that layout can drag unrelated data through the hot processing path. **Separating frequently used fields (hot fields) from rarely used fields (cold fields)** tailors representations better to access patterns, while also introducing conversion, mapping, and synchronization costs.

Lesson objectives:

1. Identify hot/cold **by workload**, rather than attaching fixed labels to data types.
2. Explain the connection among field layout, working set, cache lines, and memory locality.
3. Split a set of full records into a **hot group** and a **cold group**, while preserving IDs and relationships.
4. Write hot processing loops in TypeScript and `TypedArray` with clear write-ownership policies.
5. Choose among AoS, SoA, ECS, batching, or keeping the original objects based on measurements.
6. Recognize bugs such as column drift, stale indexes, cold data turning hot, or unintended buffer sharing.

> **Example scope:** simulating 2D entity movement. Assumptions about cache lines and memory sizes are explicitly illustrative, not performance guarantees for every CPU or JavaScript engine.

## 1. Hot/Cold Is a Relationship with Work, Not a Label on a Field

Suppose a simulation updates `x`, `y` from `vx`, `vy` every frame. Each entity also has a display name, note, and sprite code. The UI shows the name/note only when the user selects an entity.

| Field | MovementSystem Every Frame | Detail Panel When Selected | Classification by Task |
| --- | --- | --- | --- |
| `x`, `y` | Read and write | Read | Hot for movement system |
| `vx`, `vy` | Read | Maybe read | Hot for movement system |
| `id` | May not be needed in calculation | Entity lookup | Hot/cold depending on operation |
| `label` | Not read | Read | Cold for movement |
| `debugNote` | Not read | Read | Cold for movement |
| `spriteKey` | Not read | Renderer may read frequently | Cold for movement, possibly hot for renderer |

Specifically, **a field can be hot for System A yet cold for System B**. If the renderer must read `spriteKey` for every entity every frame, that field may need its own representation optimized for the renderer.

Analysis questions before splitting:

- Which functions read which fields? Together or separately?
- Is the frequency once per request, every frame, or in a batch of millions of elements?
- Does a read pass need **one full entity** or **one field across very many entities**?
- Which fields change frequently, and which only serve debugging or supplemental info?
- When updating a field, what derived data must update along with it?
- Are we willing to pay higher cold-query cost in exchange for a faster hot path?

This is a decision about **data usage contracts**. Never treat field names, type sizes, or class placement as sufficient to declare hot/cold.

## 2. Memory and Why Splitting Can Help the Hot Loop

CPUs typically access data through multiple cache levels before reaching DRAM. On many common CPUs, a **cache line** is **64 bytes**; actual sizes depend on architecture. When a program reads a value, hardware may bring the entire line holding that value into cache. If neighboring bytes are used soon, that helps; if they are rarely accessed fields, cache utilization can suffer.

A **hypothetical** physical example, not JavaScript object layout:

~~~text
Assume each record is 128 bytes long:
[ x,y,vx,vy: 32 B | other metadata: 96 B ]

AoS:
record 0 [HOT 32 B | COLD 96 B]
record 1 [HOT 32 B | COLD 96 B]
record 2 [HOT 32 B | COLD 96 B]

Split:
HOT:  [x,y,vx,vy of 0] [x,y,vx,vy of 1] [x,y,vx,vy of 2]
COLD: [metadata of 0]  [metadata of 1]  [metadata of 2]
~~~

When scanning only coordinate and velocity fields, cold data need not pass through the loop. Splitting fields can shrink the **working set**: the amount of data actively touched during a processing phase.

When numeric values sit contiguously, the program may also benefit from:

- **Spatial locality:** the next address is near the just-read address.
- **Prefetching:** hardware can predict sequential access patterns.
- **Fewer indirections:** no need to follow multiple object references to obtain numbers.
- **Vectorization opportunities:** uniform values can help the compiler/runtime operate across element groups.

However, splitting fields **does not guarantee faster speed**. If all data already fits in cache or a task needs every field, looking up multiple hot/cold regions can add overhead. Cache lines, TLB, how the engine allocates objects, scan counts, and garbage collector pressure all matter.

**Important distinction:** a `Particle[]` in TypeScript is AoS **at the logical level**, yet a JavaScript engine is not required to pack objects into a contiguous C-like struct array. `Float64Array` is what guarantees fixed-size, contiguous numeric elements per the TypedArray contract.

## 3. Initial Representation: Every Field in One Object

We start from understandable data:

~~~ts
type Particle = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  label: string;
  debugNote: string;
  spriteKey: string;
}>;

const particles: readonly Particle[] = [
  {
    id: 101, x: 1, y: 2, vx: 2, vy: -1,
    label: "Ship A", debugNote: "Testing",
    spriteKey: "ship-blue",
  },
  {
    id: 102, x: 5, y: 6, vx: -1, vy: 3,
    label: "Ship B", debugNote: "Normal",
    spriteKey: "ship-red",
  },
  {
    id: 103, x: 0, y: 0, vx: 0, vy: 0,
    label: "Station", debugNote: "Static object",
    spriteKey: "station",
  },
];

function stepObjects(
  source: readonly Particle[],
  dt: number
): readonly Particle[] {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("dt must be a finite non-negative number");
  }

  return source.map((p) => ({
    ...p,
    x: p.x + p.vx * dt,
    y: p.y + p.vy * dt,
  }));
}

const nextObjects = stepObjects(particles, 0.5);
console.log(nextObjects.map((p) => [p.id, p.x, p.y]));
// [[101, 2, 1.5], [102, 4.5, 7.5], [103, 0, 0]]
console.log(particles[0]?.x); // 1: input unmodified
~~~

The pure function `stepObjects` is easy to test and leaves the input untouched. However, every `map` allocates a new object for **every** particle, even though `label`, `debugNote`, `spriteKey`, and `id` need no recomputation.

This is a reason to **try** another representation. Still, it is not enough evidence to claim the new form will be faster; when benchmarking, separate the effect of **layout** from the effect of **changing allocation policy**.

## 4. Designing a Hot/Cold Representation with Stable IDs

We choose three information regions:

1. **Hot:** four contiguous columns `x`, `y`, `vx`, `vy`, plus an ID array.
2. **Cold:** lookup table `id → { label, debugNote, spriteKey }`.
3. **Index:** table `id → slot` to locate positions in hot columns when inspecting a specific entity.

~~~mermaid
flowchart LR
    A["Source Particle[]"] --> B["buildWorld"]
    B --> H["Hot: x[], y[], vx[], vy[]"]
    B --> I["Index: id → slot"]
    B --> C["Cold: id → metadata"]
    H --> M["MovementSystem scans by slot"]
    I --> Q["Detail query by ID"]
    C --> Q
    H --> Q
~~~

Data types:

~~~ts
type HotBuffers = {
  ids: Uint32Array;
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
};

type ColdInfo = Readonly<{
  label: string;
  debugNote: string;
  spriteKey: string;
}>;

type World = Readonly<{
  hot: HotBuffers;
  coldById: ReadonlyMap<number, ColdInfo>;
  slotById: ReadonlyMap<number, number>;
}>;
~~~

Choosing `Uint32Array` for IDs requires IDs to be integers from `0` to `2^32 − 1`. If IDs are UUIDs or larger numbers, choose a different representation. Coordinates use `Float64Array` to illustrate 64-bit floating-point arithmetic; `Float32Array` saves memory, provided rounding error is evaluated against tolerances.

### Building the Representation from Objects

The snippet below uses `Particle` and `particles` declared in Section 3.

~~~ts
function buildWorld(source: readonly Particle[]): World {
  const n = source.length;
  const hot: HotBuffers = {
    ids: new Uint32Array(n),
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
  };
  const coldById = new Map<number, ColdInfo>();
  const slotById = new Map<number, number>();

  for (let i = 0; i < n; i++) {
    const p = source[i]!;

    if (!Number.isSafeInteger(p.id) ||
        p.id < 0 || p.id > 0xFFFF_FFFF) {
      throw new Error("ID outside Uint32 range");
    }
    if (slotById.has(p.id)) {
      throw new Error("Duplicate ID: " + p.id);
    }
    if (![p.x, p.y, p.vx, p.vy].every(Number.isFinite)) {
      throw new Error("Coordinates/velocities must be finite numbers");
    }

    hot.ids[i] = p.id;
    hot.x[i] = p.x;
    hot.y[i] = p.y;
    hot.vx[i] = p.vx;
    hot.vy[i] = p.vy;

    coldById.set(p.id, {
      label: p.label,
      debugNote: p.debugNote,
      spriteKey: p.spriteKey,
    });
    slotById.set(p.id, i);
  }

  return { hot, coldById, slotById };
}

const worldV1 = buildWorld(particles);
console.log(worldV1.hot.x.length);           // 3
console.log(worldV1.coldById.get(101)?.label); // "Ship A"
~~~

The conversion runs in **O(n)** time and uses extra memory for columns, index, and cold map. `worldV1.hot` has numeric columns contiguous **within each TypedArray**, though there is no guarantee the five columns sit adjacent inside one buffer. This is a form of **Structure of Arrays (SoA)** for hot fields.

If the system must build `World` from `Particle[]` before every single calculation, total time can **increase**. Splitting is usually worth considering when the hot representation is kept across many processing steps or created directly from the source.

## 5. Hot Loop Without Cold Metadata

Once `HotBuffers` exists, the movement system only needs four numeric columns. No `Map` lookup for `label` is needed inside the loop.

~~~ts
function stepOwnedHotInPlace(
  hot: HotBuffers,
  dt: number
): void {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("Invalid dt");
  }

  const n = hot.x.length;
  if (
    hot.ids.length !== n ||
    hot.y.length !== n ||
    hot.vx.length !== n ||
    hot.vy.length !== n
  ) {
    throw new Error("Inconsistent column lengths");
  }

  for (let i = 0; i < n; i++) {
    const nextX = hot.x[i]! + hot.vx[i]! * dt;
    const nextY = hot.y[i]! + hot.vy[i]! * dt;

    if (!Number.isFinite(nextX) || !Number.isFinite(nextY)) {
      throw new Error("New position exceeds finite bounds");
    }

    hot.x[i] = nextX;
    hot.y[i] = nextY;
  }
}
~~~

This function **intentionally mutates input buffers**. It fits when the task holds **exclusive write ownership** and no reader needs the previous version. If an error occurs after updating several elements, the buffer may be left partially updated. When *an entire tick must publish atomically*, compute into separate output buffers, validate, and only then expose that version to readers.

### Copy-on-Write When Old Snapshots Must Be Retained

~~~ts
function stepHotCopy(previous: HotBuffers, dt: number): HotBuffers {
  const next: HotBuffers = {
    ids: previous.ids,
    x: previous.x.slice(),
    y: previous.y.slice(),
    vx: previous.vx,
    vy: previous.vy,
  };

  stepOwnedHotInPlace(next, dt);
  return next;
}

const hotV2 = stepHotCopy(worldV1.hot, 0.5);
const worldV2: World = { ...worldV1, hot: hotV2 };

console.log(worldV1.hot.x[0]); // 1
console.log(worldV2.hot.x[0]); // 2
console.log(worldV2.hot.y[0]); // 1.5
~~~

Only the two modified columns `x`, `y` are copied; `ids`, `vx`, `vy` are **shared by reference**. This is safe as long as shared columns are never mutated by another writer. If a writer modifies velocities or sorts IDs, version them properly or copy the affected columns too.

`Readonly<World>` does not make `Float64Array` immutable at runtime. `TypedArray.subarray()` returns a view over the same buffer, whereas `TypedArray.slice()` copies element data. Readers cannot treat two distinct variable names as proof of two distinct memory copies.

## 6. Cold Data Is Looked Up Only When Needed

When the user selects an entity, we join information from both regions via the **stable ID**:

~~~ts
type ParticleDetail = Readonly<{
  id: number;
  x: number;
  y: number;
  label: string;
  debugNote: string;
  spriteKey: string;
}>;

function getParticleDetail(world: World, id: number): ParticleDetail {
  const slot = world.slotById.get(id);
  const cold = world.coldById.get(id);

  if (slot === undefined || cold === undefined) {
    throw new Error("Entity not found");
  }

  return {
    id,
    x: world.hot.x[slot]!,
    y: world.hot.y[slot]!,
    label: cold.label,
    debugNote: cold.debugNote,
    spriteKey: cold.spriteKey,
  };
}

console.log(getParticleDetail(worldV2, 102).x);     // 4.5
console.log(getParticleDetail(worldV2, 102).label); // "Ship B"
~~~

Compared to reading one full object, this query adds two `Map` lookups and hot-column reads. That is a **cost you must count** when deciding to split. If only 1% of entities are inspected in detail per frame, overall hot-path gains may be worthwhile. Yet if the renderer continuously needs `spriteKey` for **every** entity, that metadata is no longer cold to the renderer; a dedicated projection for rendering may be needed.

Not every cold query needs `slotById`; if only fetching name or note, `coldById.get(id)` suffices. Choosing the right representation per read API avoids unnecessary joins.

## 7. Memory Estimation: Arithmetic Is Not a Benchmark

Suppose there are **1,000,000 entities** and four `Float64Array` columns for positions/velocities, 8 bytes per element. Payload of those numeric columns:

\[
1{,}000{,}000 \times 4 \times 8
= 32{,}000{,}000\ \text{bytes}
\approx 30.52\ \text{MiB}.
\]

Add a `Uint32Array` for IDs, 4 bytes per element:

\[
1{,}000{,}000 \times 4 = 4{,}000{,}000\ \text{bytes}.
\]

Total payload of **five columns** is **36,000,000 bytes**, roughly **34.33 MiB**. Excludes buffer headers, `Map`s, strings, objects, alignment, or JavaScript engine memory.

The position update loop in Section 5 **does not read `ids`**, let alone look up labels. Actual data moving through cache/DRAM cannot be computed simply as `36 MB` per frame: some values may stay cached; stores have their own behavior; prefetching, write ownership, and multiple threads all change total traffic.

To estimate hot/cold improvements, examine:

- Actual **working set size** of the measured task.
- **Scan counts** and data reuse.
- **Build/conversion cost** from source data.
- **Number of cold accesses** required after splitting.
- **Index update, copy, and GC costs**.
- **True bottleneck:** memory bandwidth, latency, compute CPU, or branching.

There is no basis to claim "hot/cold is 4x faster" merely because 32 hot bytes sit inside a hypothetical 128-byte record.

## 8. IDs, Slots, and Consistency Across Columns

The biggest challenge of splitting is **preserving accurate identity**. `slot` is the array position; `id` is the entity's stable identity.

Example:

~~~text
slot 0 -> id 101 -> "Ship A"
slot 1 -> id 102 -> "Ship B"
slot 2 -> id 103 -> "Station"
~~~

If ID 102 is removed via **swap-remove**, we move the last element (ID 103) into slot 1 and shrink all columns:

~~~text
slot 0 -> id 101 -> "Ship A"
slot 1 -> id 103 -> "Station"
~~~

We must update `slotById.get(103)` to `1`, remove ID 102's mapping, and perform the exact same move on **every column**. Moving `x` while forgetting `vx` will make the program compute one entity's movement with another entity's velocity.

Invariants table to verify:

| Invariant | When Easily Broken |
| --- | --- |
| All hot columns have equal length | Adding/removing an element in one column but forgetting another |
| Fields at the same slot belong to the same entity | Sorting or filtering one column independently |
| `slotById.get(id) = i` implies `ids[i] = id` | Swap-remove or array compaction without updating index |
| Each active ID appears once | Ingesting duplicate data or misusing IDs |
| Cold metadata matches active IDs | Forgetting to delete or refresh metadata when an entity leaves the world |
| Readers observe one consistent version | Publishing index changes before updating all columns |

If external systems hold slots long-term, reusing slots can create **stale handles**: an old handle accidentally points to a new entity. Some ECSs use `(slot, generation)` and increment generation when reusing a slot. A simpler design publishes only IDs and always looks up the latest slot.

### Data Lifecycle and Synchronization

When hot/cold regions update independently, specify who is the **authoritative source**, who may write, and when updates take effect. If a subsystem reads a label from an old version while reading position from a new version, that may be fine for eventually consistent UIs yet wrong for features requiring a fixed snapshot.

If every field must belong to the exact same instant, publish a new `World` after all updates finish or use matching versions/watermarks. Incrementing a version number without updating derived data hides stale state instead of solving consistency.

## 9. Connecting AoS, SoA, ECS, Batching, and SIMD

Hot/cold splitting and AoS/SoA storage are **two orthogonal axes of choice**:

| Representation | Idea | When to Consider |
| --- | --- | --- |
| Full `Particle[]` | Logical AoS, each object holds all fields | UI reading a full entity |
| `{ hot, cold }` per object | Logical separation of concerns, still many objects | Clear API, modest scale |
| `HotParticle[]` + `Map<id, ColdInfo>` | Small hot objects, cold stored separately | Readable structure with moderate optimization |
| `TypedArray` columns + cold map | Contiguous numeric SoA by field | Scanning many elements, few fields, many times |
| ECS storing components by group | Systems read/write matching components | Games, simulations with many entities and systems |

**ECS (Entity–Component–System)** separates `Position`, `Velocity`, `Label` data by the systems that process them. A MovementSystem scans only `Position` and `Velocity`; a DebugSystem reads `Label` only for inspected entities. Yet ECS does not automatically grant locality: it depends on how components are actually stored, such as by archetype/chunk or columns.

**Batch processing** can split index ranges into non-overlapping slices, each task updating one slice. For example:

~~~ts
function stepRange(
  hot: HotBuffers,
  dt: number,
  start: number,
  end: number
): void {
  if (
    !Number.isFinite(dt) || dt < 0 ||
    !Number.isSafeInteger(start) ||
    !Number.isSafeInteger(end) ||
    start < 0 || start > end || end > hot.x.length ||
    hot.y.length !== hot.x.length ||
    hot.vx.length !== hot.x.length ||
    hot.vy.length !== hot.x.length
  ) {
    throw new Error("Invalid range or data");
  }

  for (let i = start; i < end; i++) {
    hot.x[i] = hot.x[i]! + hot.vx[i]! * dt;
    hot.y[i] = hot.y[i]! + hot.vy[i]! * dt;
  }
}
~~~

Slices `[0, 500)` and `[500, 1000)` write disjoint indices. Yet when actually running multiple workers over shared memory, you must also follow the environment's sharing and synchronization rules; splitting indices alone does not solve all concurrency issues. Prevent readers from observing half-finished batch results if the contract requires frame-level atomicity.

**SIMD (Single Instruction, Multiple Data)** executes one instruction across multiple numeric elements using vector lanes. Contiguous numeric arrays favor certain vectorizations. However, **using `TypedArray` does not guarantee the JavaScript engine generates SIMD instructions**. Arithmetic rules, branches, alignment, dependencies, and the runtime all affect it; benchmarks decide.

## 10. Hot/Cold Splitting Is Not Equivalent to Every Other Optimization

Three concepts to keep distinct:

1. **Hot/cold field splitting:** deciding which fields appear on which processing path and placing them by access pattern.
2. **Data denormalization:** intentionally storing derived values or copies to speed queries, requiring consistency protection against the authoritative source.
3. **Immutability and ownership:** deciding who may mutate a data region, which readers need snapshots, and when new versions publish.

These decisions combine well without replacing each other. For example, you can keep an immutable object as the business source, project it into mutable hot arrays **owned exclusively by one task**, and emit a read-only snapshot upon completion.

Immutability **does not force** every addition to allocate a new object. A loop updating a private buffer can be both correct and fast. Conversely, having contiguous numeric arrays does not automatically make shared memory safe: `subarray()` can hold aliases to the same buffer, and `Readonly<T>` is checked only at TypeScript compile time.

## 11. When Not to Split?

Cases where keeping the initial representation is simpler and more effective:

- A profile page opens **one** person and reads nearly every attribute.
- Entity counts are small and the whole working set fits in cache.
- Data arrives from JSON, is processed once, and discarded; SoA conversion is never amortized.
- Tasks constantly join hot and cold per entity, causing excessive `Map` lookups.
- The dataset frequently adds/removes/sorts, making column and index maintenance too costly.
- Benchmark gains are unstable or negligible compared to design complexity.

A `spriteKey` that is cold to MovementSystem can become hot when rendering requirements change. Therefore, update access maps as features or operation ratios evolve rather than locking them down on day one.

**Principle:** choose the representation with better **overall** system cost, not just for the loop picked as a demo.

## 12. Measurement and Verification Process

Hypothesis: "Splitting `x/y/vx/vy` from metadata speeds up simulating one million entities." Verify in order:

1. **Keep results identical:** same inputs, same `dt`, same arithmetic, comparing `x/y` after each pass; if using `Float32` instead of `Float64`, specify allowed tolerance.
2. **Compare matching allocation policies:** `stepObjects` creating new data must be compared against `stepHotCopy`; do not compare in-place updates against object copies and blame the difference solely on layout.
3. **Measure build cost:** if the source is `Particle[]`, include `buildWorld`, index, and cold map. If data is generated directly in columns, state that assumption explicitly.
4. **Vary iteration counts:** one tick vs. thousands of ticks; conversion cost may amortize with reuse.
5. **Measure two workload types:** hot scan; few vs. many detail reads; entity add/remove/sort.
6. **Use representative data:** scale exceeding cache, velocity distributions, metadata kinds, and realistic cold-query ratios.
7. **Warm up JIT and repeat:** do not rely on a single run; record median/percentiles and variance.
8. **Observe memory:** total memory, allocations, GC, cache misses, or bandwidth when tools support it.
9. **Measure the full pipeline:** conversion + hot access + cold lookup + index sync/update.
10. **Optimize only when worthwhile:** benefits must outweigh maintenance cost, skew risk, and engineering constraints.

Table to collect:

| Measurement | AoS Object | Hot/Cold with TypedArray | What to Learn |
| --- | --- | --- | --- |
| Initial data build | Time/memory | Time/memory | Conversion cost |
| 1 tick with matching allocation policy | Measure | Measure | Loop cost |
| 1,000 ticks | Measure | Measure | Cumulative gain and GC |
| 1,000 detail lookups | Measure | Measure | Metadata lookup cost |
| Add/remove 10,000 entities | Measure | Measure | Mapping and compaction cost |
| Value/ID correctness check | Pass/Fail | Pass/Fail | Never trade correctness |

Without measurements in the real environment, **you cannot claim the new structure will be faster by any fixed ratio**.

## 13. Common Mistakes

- **Assuming anything string-typed is cold:** the renderer may need `spriteKey` every frame.
- **Splitting sub-objects and expecting fewer cache misses:** the runtime may not place data in the assumed layout.
- **Forgetting ID → slot mapping:** deletion/compaction can pair one entity's name with another's position.
- **Sorting one column while forgetting others:** matching indices no longer belong to one entity.
- **Reading `ReadonlyMap` as runtime immutability proof:** a mutable alias can still alter the `Map`.
- **Using `subarray()` as if it were a copy:** views can write into the same buffer.
- **Comparing copy against in-place:** allocation differences distort layout conclusions.
- **Ignoring cold paths and structural updates:** total system speed can suffer even if the hot loop is fast.
- **Failing to handle invalid data mid-batch:** partially updated buffers could be published.
- **Skipping correctness cross-checks:** skewed columns can yield valid arithmetic numbers for the wrong entities.

## 14. Applied Exercises

**Exercise 1 – Classify by task.** An order has `id`, `status`, `totalVnd`, `customerName`, `shippingAddress`, `internalNote`. A dashboard sums paid orders; a detail page opens when a user clicks an order. Which fields are hot/cold for each feature? Which fields must refresh if status changes?

**Exercise 2 – Element storage.** One million entities have four `Float64Array` columns and one `Uint32Array` column. Calculate payload in bytes and MiB. Verification answer: **36,000,000 bytes**, roughly **34.33 MiB**, excluding metadata and overhead.

**Exercise 3 – Slot swap.** `ids = [101, 102, 103]`. Delete 102 using swap-remove: the last element moves to index 1. List all columns/indexes that must change; what must `slotById.get(103)` return?

**Exercise 4 – Compare results.** With the three particles in Section 3 and `dt = 0.5`, check both `stepObjects` and `stepHotCopy` produce ID 101: `(2, 1.5)`, ID 102: `(4.5, 7.5)`, ID 103: `(0, 0)`. Verify pre-update data remains intact.

**Exercise 5 – Double buffering.** The renderer is reading frame N while MovementSystem computes frame N+1. Propose two buffers, when to swap, read/write ownership, and how to prevent the renderer from observing unfinished data.

**Exercise 6 – Cold turns hot.** When the renderer starts reading `spriteKey` of every entity every frame, how do you adjust storage? State the benchmarks to run to decide if keeping `spriteKey` separate still pays off.

**Exercise 7 – Hypothesize and measure.** Design measurements for AoS and hot/cold across 100, 10,000, and 1,000,000 entities. Measure world build, ticks, detail queries, add/remove, and memory. Give one result that would lead you **not** to adopt the split representation.

## Key Takeaways

**Separating frequently used fields from rarely used fields is an access-pattern decision.** For a loop processing many elements across a few numeric fields, laying out needed values in contiguous regions can improve locality and support batching; rarely used metadata can stay off the hot path. Yet those gains matter only when **preserving semantics, ID/slot links, versions, ownership, and data freshness**.

Putting data close together does not automatically make a program fast; splitting data apart does not automatically make it immutable. Start from usage contracts, choose AoS/SoA or ECS as appropriate, separate processing from models, verify outputs, and measure the entire pipeline — including conversion and cold-query costs — before committing to optimization.
