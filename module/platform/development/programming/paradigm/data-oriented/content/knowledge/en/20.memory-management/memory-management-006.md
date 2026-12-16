# Trade-offs Between Immutable Objects, Copies, and Garbage Collection Pressure

A valuable principle of **Data Oriented Programming (DOP)** is representing data explicitly and transforming it without hard-to-track side effects. Rather than letting multiple components mutate the same object, we can treat inputs as **immutable** and return a new value. This makes business rules easier to reason about, test, and reuse, and works well for systems where many readers inspect the same state.

However, **immutability is not free**. Allocating new objects, copying arrays, or repeatedly building snapshots consumes CPU, memory, and creates extra work for the **Garbage Collector (GC)** in runtimes such as the JVM or JavaScript. A pipeline allocating millions of intermediate objects per second can burn significant temporary memory, increase GC frequency, and hurt latency, even when the algorithm remains O(n).

Within the **Memory Management** chapter, this lesson analyzes the trade-offs among **immutable objects, copies, structural sharing, and controlled local mutation**. We use TypeScript learning-progress examples, connect to JVM/JavaScript behavior, and examine how AoS, SoA, AoSoA, ECS, batching, and SIMD alter real costs.

> **Core idea:** Keep immutability at **boundaries needed to protect contracts and data ownership**, without allocating a new structure for every addition inside every loop. You can use locally owned workspaces, construct new outputs at boundaries, and publish them safely. Every optimization must preserve semantics and be justified by measurements on realistic workloads.

## 1. What Problem Does Immutability Solve?

An object is considered immutable if its observable state **cannot change after creation or publication**. For instance, a lesson progress record at time t can be represented as a value:

```ts
type LessonProgress = Readonly<{
  lessonId: string;
  secondsSpent: number; // Seconds, non-negative integer
  completed: boolean;
}>;

const before: LessonProgress = {
  lessonId: "LESSON-01",
  secondsSpent: 120,
  completed: false
};

const after: LessonProgress = {
  ...before,
  secondsSpent: 180
};

console.log(before.secondsSpent); // 120
console.log(after.secondsSpent);  // 180
```

Instead of running `before.secondsSpent += 60`, the program constructs `after` with updated seconds while leaving `before` intact. This provides concrete benefits:

- **Stable input state:** another function holding `before` never sees its data unexpectedly mutated.
- **Easy testing:** passing identical data to a pure transformation yields identical output, provided there are no hidden dependencies.
- **Simple version comparison:** retain `before` and `after` to compute diffs, write audit logs, or support undo.
- **Clear separation of responsibilities:** compute functions decide the next data; storage/orchestration layers decide when to persist and publish it.
- **Convenient concurrent reads:** multiple readers can share a built version if it is genuinely immutable and safely published.

Crucially, **immutability is a semantic commitment**, not merely a type annotation. In TypeScript, `Readonly<T>` is checked primarily at compile time; at runtime, JavaScript objects can still be mutated through another reference or cast. A snapshot is truly immutable only when ownership and all nested data are managed properly.

## 2. Distinguishing Shallow Copy, Deep Copy, and Structural Sharing

Suppose a learner object holds multiple lessons:

```ts
const learner = {
  learnerId: "L-01",
  profile: { displayName: "An" },
  lessons: [
    { lessonId: "A", secondsSpent: 120 },
    { lessonId: "B", secondsSpent: 60 }
  ]
};

const shallow = { ...learner };
console.log(shallow !== learner);                  // true
console.log(shallow.lessons === learner.lessons);  // true
console.log(shallow.profile === learner.profile);  // true
```

The spread `{ ...learner }` creates a **new outer object** while reusing references to `profile` and `lessons`. That is a **shallow copy**. Mutating `shallow.lessons[0].secondsSpent` afterward also alters what `learner` sees, because both objects share the same nested element.

**Deep copy** attempts to produce an independent copy of the entire copyable structure. For plain objects and arrays:

```ts
const deep = structuredClone(learner);
console.log(deep !== learner);                  // true
console.log(deep.lessons !== learner.lessons);  // true
console.log(deep.lessons[0] !== learner.lessons[0]); // true
```

`structuredClone` does not support every value type; functions, certain resource/runtime handles, and unsupported values can make it throw. Nor does it replace ownership design or produce an immutable version by itself. **Full deep copying is usually much more expensive than shallow copying**, especially when most records did not change.

A third option is **structural sharing**: creating new objects along changed paths while reusing already-immutable branches. This is standard in persistent data structures and immutable state updates.

| Approach | Newly created | Retained/shared | Risks/trade-offs |
|---|---|---|---|
| Mutate in place | Usually few or no new objects | Single object | Other reference holders see unexpected mutations; hard to keep snapshots. |
| Shallow copy | Outer object or array | Child objects and elements | If nested data stays mutable, sharing can break immutability. |
| Deep copy | Most or all of the data graph | Minimal object sharing | CPU, allocations, peak memory, and GC can surge. |
| Structural sharing | Changed branches and path nodes | Unchanged immutable branches | Requires immutability discipline; structures can be more complex. |

## 3. Running Example: Updating One Lesson in Learning State

Suppose a system tracks progress across many learners, each with multiple lessons. We want to update one lesson while letting other code continue reading the old version.

```ts
type LearnerProgress = Readonly<{
  learnerId: string;
  lessons: ReadonlyMap<string, LessonProgress>;
}>;

type ProgressState = Readonly<{
  version: number;
  learners: ReadonlyMap<string, LearnerProgress>;
}>;

type StudyCommand = Readonly<{
  learnerId: string;
  lessonId: string;
  addedSeconds: number;
  markComplete: boolean;
}>;

type UpdateResult =
  | Readonly<{ ok: true; state: ProgressState; changed: boolean }>
  | Readonly<{
      ok: false;
      reason:
        | "INVALID_SECONDS"
        | "NOT_FOUND"
        | "DURATION_OVERFLOW"
        | "VERSION_OVERFLOW";
    }>;
```

`ReadonlyMap` describes read access at the **TypeScript type level**. A JavaScript `Map` itself can still be mutated at runtime via a mutable alias or cast. Here, the convention is that any `Map` placed into `ProgressState` **must not be mutated after publication**; every update creates new `Map`s for affected levels.

We implement a study-event transformation:

```ts
function applyStudy(
  state: ProgressState,
  command: StudyCommand
): UpdateResult {
  if (!Number.isSafeInteger(command.addedSeconds) ||
      command.addedSeconds < 0) {
    return { ok: false, reason: "INVALID_SECONDS" };
  }

  const learner = state.learners.get(command.learnerId);
  const previous = learner?.lessons.get(command.lessonId);
  if (learner === undefined || previous === undefined) {
    return { ok: false, reason: "NOT_FOUND" };
  }

  // Assume source data has already been validated per contract.
  const secondsSpent = previous.secondsSpent + command.addedSeconds;
  if (!Number.isSafeInteger(secondsSpent)) {
    return { ok: false, reason: "DURATION_OVERFLOW" };
  }

  const completed = previous.completed || command.markComplete;

  // No data change -> no need to copy or bump version.
  if (secondsSpent === previous.secondsSpent &&
      completed === previous.completed) {
    return { ok: true, state, changed: false };
  }

  if (!Number.isSafeInteger(state.version + 1)) {
    return { ok: false, reason: "VERSION_OVERFLOW" };
  }

  // Shallow-copy along the path to the modified record.
  const nextLessons = new Map(learner.lessons);
  nextLessons.set(command.lessonId, {
    ...previous,
    secondsSpent,
    completed
  });

  const nextLearners = new Map(state.learners);
  nextLearners.set(command.learnerId, {
    ...learner,
    lessons: nextLessons
  });

  return {
    ok: true,
    changed: true,
    state: { version: state.version + 1, learners: nextLearners }
  };
}
```

The function never mutates `state.learners` or `learner.lessons` on the old state. It creates **two new `Map`s**, one new `LessonProgress`, and one new `LearnerProgress`. Other learners and unchanged lessons **reuse existing references**, so this avoids deep-copying the entire dataset.

```ts
const oldState: ProgressState = {
  version: 1,
  learners: new Map([
    ["L-01", {
      learnerId: "L-01",
      lessons: new Map([
        ["LESSON-01", {
          lessonId: "LESSON-01", secondsSpent: 120, completed: false
        }]
      ])
    }],
    ["L-02", {
      learnerId: "L-02",
      lessons: new Map([
        ["LESSON-02", {
          lessonId: "LESSON-02", secondsSpent: 90, completed: true
        }]
      ])
    }]
  ])
};

const decision = applyStudy(oldState, {
  learnerId: "L-01",
  lessonId: "LESSON-01",
  addedSeconds: 60,
  markComplete: true
});

if (decision.ok) {
  const newState = decision.state;
  console.log(oldState.version); // 1
  console.log(newState.version); // 2
  console.log(oldState.learners.get("L-01")?.lessons.get("LESSON-01")
    ?.secondsSpent); // 120
  console.log(newState.learners.get("L-01")?.lessons.get("LESSON-01")
    ?.secondsSpent); // 180

  // Unchanged learner branch L-02 is shared.
  console.log(
    oldState.learners.get("L-02") === newState.learners.get("L-02")
  ); // true
}
```

### Correct Results Do Not Mean Optimal Performance

The two new `Map`s built with `new Map(existingMap)` must iterate and copy every key–value pair from their source `Map`. With **L learners** and **K lessons** for the updated learner, typical cost per update is **O(L + K)** in both time and newly allocated entry-reference memory, plus small objects. This is **layer-selective copying**, not O(1) or O(depth) in key count when each layer uses standard `Map`s that must copy wholesale.

If L is huge, copying the entire learners `Map` just to update one lesson may not scale. Consider persistent data structures with shared branches, sharding by learner, per-learner repositories, or explicitly owned buffers.

## 4. Cost Model: Live Set, Allocation Rate, and GC

When calling a version "memory-hungry," distinguish three quantities:

1. **Live set:** data still kept alive by active references at a point in time.
2. **Allocation rate:** new objects/memory allocated per unit of time, e.g., MB/second.
3. **Peak memory:** maximum memory while old data, new data, temporary copies, and auxiliary structures coexist.

A program with a tiny live set that spawns masses of short-lived objects can still trigger frequent GC cycles. Conversely, a program retaining many large snapshots has a large live set even with a low allocation rate. **Total allocations, live memory, and GC time are not a single number.**

Suppose there are `q` updates per second, each creating roughly `b` bytes of new data. A rough allocation rate estimate is:

\[
R_{\text{allocation}} \approx q\times b\quad\text{(bytes/second)}.
\]

If `q = 20,000` and each update actually allocates around `8 KiB`, new-data creation traffic is about `160,000 KiB/s`, roughly **156.25 MiB/s**. This is an assumption-based calculation, **not a size guaranteed by a JavaScript engine or JVM**. `Map`s, objects, strings, and buffers carry overhead depending on runtime, layout, and optimization.

| Symptom | Possible cause | How to observe |
|---|---|---|
| Frequent short GC cycles | Rapid allocation of short-lived objects | Allocation profiler, GC logs, GC count per interval. |
| Long pauses or latency jitter | Large live set, collector/heap config, execution load | Pause distribution, p95/p99 latency, heap/live size. |
| Peak memory spikes on update | Old and new snapshots/buffers coexisting | Heap dumps, memory profiler, RSS, off-heap metrics. |
| High CPU with modest heap | Copying entries, hashing, traversing, updating metadata | CPU profiler, sampling, transform microbenchmarks. |
| Retaining unneeded objects | Old snapshots still referenced by caches/readers/closures | Retained object graph, paths to GC roots. |

GC does not necessarily "scan every object on every collection." Many modern runtimes use generational, concurrent, or region-based strategies. Still, allocation cost, reference tracking, reclaiming live/dead objects, and CPU/pause overhead **must be measured**. Neither "GC is always slow" nor "short-lived objects are practically free" holds universally across workloads.

## 5. Full Deep Copy vs. Path Copying

Visualize the state graph:

```text
Version S0                                   Version S1

State v1                                    State v2 (new)
   |                                          |
Learners Map -------------------->          Learners Map (new)
   |         |                                |         |
L-01       L-02                             L-01'     L-02
   |         |                                |         |
Lessons0  Lessons2                          Lessons1  Lessons2 (shared)
   |                                          |
Lesson A                                   Lesson A' (new)

Only nodes along the changed path are recreated;
unchanged branches can be shared if truly immutable.
```

Using `structuredClone(oldState)` on a valid `Map` example and mutating the clone copies many learners and lessons **that never changed**. Cost-wise, this is typically O(N) where N is the traversed graph size, requiring corresponding memory for the clone. Selective copying can be cheaper when the changed portion is small relative to the whole.

Yet **sharing is not automatically safe**. If any code retains permission to mutate a shared `LearnerProgress` or `LessonProgress`, that mutation corrupts both versions unpredictably. Structural sharing demands **contractual deep immutability**, genuine persistent collections, or strict mutation boundaries.

### A Meaningful Micro-Optimization: Skipping No-Op Updates

In `applyStudy()`, when `addedSeconds === 0` and `completed` does not change, the function returns `state` itself without cloning any `Map`. For streams with many duplicate or no-op events, this **no-op** fast path can cut allocations substantially.

However, if the contract requires **every valid command to emit an event or bump the version**, you must not skip the update simply because business fields look unchanged. No-op rules must follow semantics, not serve merely as a performance trick.

## 6. Persistent Structures and Copy-on-Write

**Persistent data structures** preserve access to old versions after creating new ones. Branching trees such as a hash-array-mapped trie (**HAMT**) or vector trie typically recreate nodes along the path from root to the edited leaf and share remaining subtrees. With bounded branching factor B, tree depth often scales around **O(log_B N)** in element count N; that is the typical model, while real costs depend on structure, hashing, depth, and collision handling.

```text
Persistent tree (conceptual):

S0 root              S1 root (new)
  /   \                /   \
 A     B              A     B' (new)
      / \                  / \
     C   D                C   D' (new)

A and C are shared because they did not change.
```

**Copy-on-write (COW)** defers copying until a write touches shared data. COW takes many forms: copying an entire buffer on first write, page-level COW, chunk-level COW, or persistent-tree node copying. Do not assume COW is always O(log N): sharing a flat array and cloning the whole array on first write still costs O(N).

Trade-offs of these structures:

- Can reduce copying when only a small fraction of data changes between versions.
- Makes holding multiple concurrent old versions convenient, though shared nodes are freed only when **no remaining version references them**.
- Adds node/metadata overhead and pointer indirection; linear scans over contiguous arrays can retain a clear cache advantage.
- Requires libraries, structures, or conventions ensuring no mutable alias breaks immutability.

For a backend updating a few keys in a multi-million-entry map, a persistent map can beat `new Map(hugeMap)` on every update. Conversely, a pipeline scanning contiguous numeric arrays may suffer if every element is turned into a tree node.

## 7. Controlled Local Mutation: Less Garbage With Clear Contracts

DOP does not force every transformation to **allocate a new object on every addition**. You can use **function-owned local mutable state**, update it while scanning data, and emit an immutable result at the contract boundary.

Suppose we need total study time and completed lessons per learner:

```ts
type ProgressEvent = Readonly<{
  learnerId: string;
  secondsSpent: number;
  completed: boolean;
}>;

type LearnerSummary = Readonly<{
  learnerId: string;
  totalSeconds: number;
  completedLessons: number;
}>;

function summarizeByLearner(
  rows: readonly ProgressEvent[]
): readonly LearnerSummary[] {
  const totals = new Map<string, {
    totalSeconds: number;
    completedLessons: number;
  }>();

  for (const row of rows) {
    if (!row.learnerId.trim() ||
        !Number.isSafeInteger(row.secondsSpent) ||
        row.secondsSpent < 0) {
      throw new Error("Invalid progress row");
    }

    let sum = totals.get(row.learnerId);
    if (sum === undefined) {
      sum = { totalSeconds: 0, completedLessons: 0 };
      totals.set(row.learnerId, sum);
    }

    const nextSeconds = sum.totalSeconds + row.secondsSpent;
    if (!Number.isSafeInteger(nextSeconds)) {
      throw new Error("Total seconds overflow");
    }
    sum.totalSeconds = nextSeconds;
    if (row.completed) sum.completedLessons += 1;
  }

  return [...totals.entries()]
    .map(([learnerId, sum]) => ({ learnerId, ...sum }))
    .sort((a, b) => a.learnerId < b.learnerId ? -1 :
      a.learnerId > b.learnerId ? 1 : 0);
}
```

`totals` and its inner objects **are mutable**, yet they live solely inside the function, are never exposed elsewhere, and never mutate `rows`. The published output consists of fresh objects, and the function retains no mutable alias to the accumulator after returning.

If `n` is record count and `u` is distinct learners, local memory grows as **O(u)** instead of creating an intermediate object per row. Typical time complexity is O(n) for average `Map` updates plus O(u log u) for sorting. If output ordering is unnecessary, sorting can be removed—after verifying the **output contract** does not promise sorted order.

**Careful with statistical units:** the code above counts *records marked completed*. If `rows` is an event history with multiple completion events for the same lesson, that is not necessarily the count of distinct completed lessons. Data definitions must be exact before optimizing allocations.

## 8. Why `map/filter/reduce` Is Not Always Free

Pipeline-style transformations read cleanly:

```ts
const total = rows
  .filter(row => row.secondsSpent > 0)
  .map(row => row.secondsSpent)
  .reduce((sum, seconds) => sum + seconds, 0);
```

However, `filter()` and `map()` on plain JavaScript arrays allocate **intermediate arrays**. This is usually fine for small datasets or clarity-critical logic, yet on hot paths over millions of items, they can add extra passes, allocations, and GC pressure. Retained objects from `filter()` are normally **reference copies**, not deep clones.

An allocation-free loop version:

```ts
let total = 0;
for (const row of rows) {
  if (row.secondsSpent > 0) {
    total += row.secondsSpent;
  }
}
```

For suitable data and numeric ranges, both compute the same sum with different allocation profiles. Note that floating-point sums can change if addition order changes; here both iterate in the same order. If totals can exceed `Number.MAX_SAFE_INTEGER`, use contract-appropriate arithmetic rather than merely optimizing the loop.

Do not rewrite every pipeline into manual loops out of prejudice that "functional style is slow." Runtimes optimize certain operations, and real cost depends on dataset size, call frequency, element types, and latency targets. **Profile where it matters**; keep code clear and pure where cost does not sit there.

## 9. SoA, `TypedArray`, and Snapshot Costs for Large Regions

When processing many entities with positions or velocities, **Array of Structures (AoS)** stores by record whereas **Structure of Arrays (SoA)** stores each field as a column. SoA using `Float32Array`, `Int32Array`, or `Uint8Array` cuts small-object counts and packs numbers contiguously, helping batch scans and creating SIMD opportunities.

```ts
type ParticleColumns = Readonly<{
  x: Float32Array;
  vx: Float32Array;
  active: Uint8Array;
}>;

function advanceSnapshot(
  source: ParticleColumns,
  dtSeconds: number
): ParticleColumns {
  if (source.x.length !== source.vx.length ||
      source.x.length !== source.active.length ||
      !Number.isFinite(dtSeconds) || dtSeconds < 0) {
    throw new Error("Invalid particle input");
  }

  // Create new x; unchanged columns are shared under read-only contract.
  const nextX = new Float32Array(source.x.length);
  for (let i = 0; i < nextX.length; i++) {
    nextX[i] = source.active[i] === 0
      ? source.x[i]
      : source.x[i] + source.vx[i] * dtSeconds;
  }
  return { x: nextX, vx: source.vx, active: source.active };
}

const particles: ParticleColumns = {
  x: Float32Array.from([0, 5]),
  vx: Float32Array.from([2, 1]),
  active: Uint8Array.from([1, 0])
};
const moved = advanceSnapshot(particles, 0.5);
console.log([...moved.x]);       // [1, 5]
console.log([...particles.x]);   // [0, 5]
```

`Float32Array` uses **4 payload bytes per element**; `Uint8Array` uses 1 byte. For `n = 1,000,000` elements across these three columns, element payload is `n × (4 + 4 + 1) = 9,000,000 bytes`, roughly **8.58 MiB**, excluding `TypedArray` wrappers, `ArrayBuffer` overhead, entity info, indices, or other allocations.

In `advanceSnapshot`, the new snapshot allocates only **one `x` column** of `4n` bytes; `vx` and `active` are shared. If they remain truly immutable and no writer modifies them, this is **column-level structural sharing**. Yet `Readonly<ParticleColumns>` **does not make `Float32Array` contents immutable** at runtime. Ownership rules or copies are needed to prevent someone from mutating `source.vx` after publication.

On the other hand, allocating a fresh `x` copy for one million particles every frame can drive up allocation rate and peak memory. A high-performance engine may use **double buffering**, updating a dedicated buffer and publishing once writes finish; the old buffer is reused only after no readers remain. This trades snapshot-per-frame simplicity for explicit synchronization and ownership management.

## 10. AoSoA, ECS, and Chunk-Based Data Ownership

**Array of Structures of Arrays (AoSoA)** splits data into small chunks, each containing per-field arrays. **ECS (Entity Component System)** separates entity IDs, component data, and processing systems; many ECS designs use chunks or archetypes to group entities with matching component signatures.

Instead of copying the entire `Position[]` whenever one entity moves, a system can:

- **Copy only modified chunks:** unchanged chunks are shared across snapshots; written chunks get new versions.
- **Maintain a writer-owned workspace:** systems update in place inside owned regions and publish snapshots/versions at sync points.
- **Batch changes:** apply multiple commands to a new region before publishing instead of copying per change.
- **Split hot/cold components:** systems scanning `Position`/`Velocity` need not drag along description strings, metadata, or rarely touched fields.

Conceptual chunk-level copy-on-write diagram:

```text
Snapshot S0:
    chunk 0  ─────┐
    chunk 1  ─────┼──── immutable data being read
    chunk 2  ─────┘

Writer modifies an entity in chunk 1:
    create chunk 1' and update data in chunk 1'

Snapshot S1:
    chunk 0  ─────────── shared from S0
    chunk 1' ─────────── private to S1
    chunk 2  ─────────── shared from S0
```

This reduces copying when mutations hit few chunks. However, oversized chunks drag lots of data along on small edits; tiny chunks inflate metadata, indices, and allocations. Balance **memory locality, sharing/reclamation cost, and SIMD** together.

When multiple systems read/write in an ECS, any chunk sharing must obey execution schedules, read/write boundaries, and publication points. **Structural sharing does not guarantee thread safety** if underlying data is still mutated concurrently.

## 11. Immutability, Multithreading, and Version Lifecycles

Immutable snapshots shine in **many-reader, few-writer** workloads. One writer builds a new version, checks invariants, and publishes via a synchronization primitive; readers keep their current version without waiting for field-by-field locks.

```mermaid
flowchart LR
    S0[Immutable Snapshot S0] --> R1[Reader 1 holds S0]
    S0 --> W[Writer computes private S1]
    W --> V[Verify invariants on S1]
    V --> P[Safely publish S1]
    P --> R2[Reader 2 holds S1]
    R1 --> END[Finish reading and release S0]
```

All three conditions must hold:

1. **Published versions are never mutated again**, including shared sub-regions.
2. **Safe publication** establishes proper synchronization between writers and readers; never update an unprotected pointer/global and assume every CPU core sees a complete state.
3. **Lifecycle management** keeps old snapshots alive while readers use them. `shared_ptr`, epoch-based reclamation, versioning, or runtime GC can handle part of this, yet still require a consistent contract.

Two writers starting from the same old snapshot can compute and publish conflicting new snapshots, causing a **lost update** even though every snapshot is immutable. You need writer mutexes, compare-and-swap with retry, single-writer queues, or an equivalent protocol. **Immutability does not replace synchronization.**

In single-event-loop JavaScript, callbacks do not run JS concurrently on the same agent, yet `await` interleaves execution over time and can make logical state stale. With `Worker`/`SharedArrayBuffer`, memory truly is shared and demands platform synchronization. Never assume "it's JavaScript, so there are never concurrency issues."

## 12. GC on JVM and JavaScript: What You Can and Cannot Assume

**On the JVM**, new objects are frequently allocated into managed regions using fast paths for common cases. Collectors employ generational, parallel, or concurrent strategies; pause durations and GC work depend on collector choice, heap settings, live objects, and workload. Never assume every short-lived object is collected for the same cost.

**HotSpot JIT** can also perform *escape analysis* or *scalar replacement*: if it proves a local object does not need to exist as an observable heap allocation, allocations may be eliminated or fields kept in registers/stack slots. Still, there is no guarantee that every `new` in Java disappears; placing objects in collections, escaping methods, or polymorphic/complex dependencies can inhibit optimization.

```java
record Point(int x, int y) {}

static int sumCoordinates(int x, int y) {
    Point p = new Point(x, y);
    return p.x() + p.y();
}
```

This is a **candidate** for allocation elimination if the JIT proves the needed conditions—not a guarantee the machine always eliminates the object. Java `record`s make fields final by design, yet **immutability is only shallow** if a record component is an array or mutable object reference.

**On JavaScript**, engines optimize object shapes, allocations, and GC heavily; exact behavior depends on browser or Node.js, engine version, and workload. `Object.freeze()` blocks direct property changes on the frozen object itself, yet by default **does not deep-freeze nested objects** and does not turn a `Map` or `TypedArray` into a persistent collection.

```ts
const outer = Object.freeze({
  metadata: { label: "v1" }
});

// outer.metadata cannot be reassigned on the frozen object,
// yet the nested object can still be mutated unless frozen separately.
outer.metadata.label = "v2";
```

Shared lesson across JVM and JavaScript: **do not estimate cost by counting lines with `new` or object spreads**. JIT optimizations, lifetimes, heap settings, and survival ratios govern real results. Measure on the target application, runtime version, and data shape.

## 13. Peak Memory, Data Generations, and Holding Snapshots Too Long

One pitfall of immutable state is **coexisting multiple versions**:

```text
Time t0: reader A holds S0
Time t1: writer publishes S1; reader B holds S1
Time t2: writer publishes S2; reader C holds S2

S0, S1, S2 can all stay alive because references remain.
```

Even when most of the structure is shared, old version nodes cannot be reclaimed while referenced by a reader or cache. If a background task captures a huge snapshot in a closure, queue, or global variable, the live set stays elevated longer than expected. GC reclaims only unreachable data under runtime rules; it cannot free old versions the application still holds.

This leads to key design choices:

- Limit **how long readers hold snapshots** when the contract permits.
- Bound version counts or cache sizes while monitoring peak memory.
- Use structural sharing or copy-on-write to minimize deltas between versions.
- Commit in batches/checkpoints rather than publishing a full snapshot on every tiny event.
- Where strict freshness is required, enforce versions and sync boundaries instead of retaining every historical version indefinitely.

For high-volume streams or APIs, apply **backpressure**: if object/batch creation outpaces consumption, queues accumulate unprocessed records and drive up memory even if each batch's algorithm uses minimal RAM. Lifecycle and producer–consumer pacing matter just as much as choosing immutable vs. mutable data.

## 14. Estimating Costs Before Benchmarking

Simple models flag potentially expensive designs, even before real measurements:

| Design | Time per update (model) | New memory per update | Notes |
|---|---|---|---|
| Mutate one field on a single-writer-owned object | Typically O(1) | Typically O(1) | Must manage readers and write schedules. |
| Deep copy entire N-element graph | O(N) | O(N) | Easy isolation, very expensive for small edits. |
| `new Map()` from L-entry Map and update one key | O(L) | O(L) reference entries | Account for every Map layer copied. |
| Persistent trie updating one key | Typically by structure depth, e.g. O(log_B N) | Path nodes | Depends on structure and actual hashing. |
| Copy-on-write full chunk of B elements | O(B) when chunk must be copied | O(B) payload + metadata | Economical if few chunks change; costly if B is huge. |
| Batch k updates into one snapshot | Depends on total changes and batching | Often less than k copies | Trades off batch publication latency. |

For example, with one million numeric elements across `float32`, `float32`, and `uint8`, **payload** is 9 million bytes. Copying all columns for a second snapshot requires **at least** that much payload before overhead. Copying only one `float32` column takes **4 million bytes of payload** while sharing the others if safe. With two full unshared versions alive, minimum payload is 18 million bytes—excluding containers, heap metadata, indices, padding, and scratch buffers.

A system can also cut allocations with a **buffer pool**, though buffer reuse demands strict lifecycle rules: never return a buffer to the pool while any reader still holds a reference. Unsafe "reuse" causes hard-to-debug data corruption and race bugs, especially in multi-threaded batch pipelines.

## 15. Measuring Performance and GC Pressure Properly

Before changing structures, characterize the workload: **object count, updates/second, read/write ratio, mutation rate, reader count, and snapshot hold duration**. Then compare candidates on identical inputs and identical output contracts.

A controlled measurement workflow:

1. **Verify correctness first:** old version unchanged, new version exact, shared branches untouched, all aggregations semantically identical.
2. **Build representative data:** learner counts, lessons per learner, no-op command percentage, group skew, batch frequency, typed-array sizes.
3. **Warm up the runtime properly:** separate startup, JIT warm-up, and steady-state load. Use JMH for JVM microbenchmarks where suitable; Node.js/JavaScript similarly needs multiple runs and profiling.
4. **Measure end-to-end:** not just `applyStudy()`, but also reading, building new versions, validation, JSON serialization, persistence/publication, and old-version reclamation across the app lifecycle.
5. **Track allocations:** bytes allocated/sec, object counts if supported, heap used/live size, GC frequency and pause duration, RSS/buffer memory.
6. **Measure latency distribution:** inspect p50, p95/p99, and throughput; GC or big copies often hit tail latency harder than the median.
7. **Compare multiple strategies:** deep copy, shallow/path copy, persistent maps, local mutable accumulators, batching, COW chunks, and phased buffers as needed.
8. **Document the environment:** CPU, RAM, JVM/Node version, heap flags, GC algorithm, thread count, and allocator settings.

| Approach | Meets contract? | Allocations/s | Heap/live size | GC pauses | p95/p99 | Maintenance cost |
|---|---|---|---|---|---|---|
| Deep copy | Verify | Measure | Measure | Measure | Measure | Usually simple isolation |
| Shallow copy + immutability discipline | Verify | Measure | Measure | Measure | Measure | Requires alias control |
| Persistent data structure | Verify | Measure | Measure | Measure | Measure | Requires understanding structure & library |
| Local mutable accumulator | Verify | Measure | Measure | Measure | Measure | Clear ownership |
| COW chunk / double buffer | Verify | Measure | Measure | Measure | Measure | Complex sync and lifecycle |

Never invent benchmark numbers. A variant creating fewer objects can still run slower due to poor cache locality or complex map lookups. Conversely, a variant with many short-lived allocations may still hit targets thanks to runtime optimizations. **Cutting GC matters only when it improves actual product metrics or resource bounds.**

## 16. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Immutable is always faster because it needs no locks." | It can raise copy, allocation, and version-retention costs; thread safety still needs safe publication and lifecycles. |
| "Using `Readonly` freezes the data." | TypeScript checks statically; objects, Maps, and TypedArrays can still be mutated at runtime via aliases. |
| "Spreading an object performs a deep copy." | Spread copies only top-level properties and shares nested objects. |
| "Copy-on-write is always O(1)." | COW on a flat array can cost O(n) on first write; cost depends on the copy unit. |
| "GC depends only on live object count." | Allocation rate, object lifetimes, reference graphs, and collector strategy also matter. |
| "Any function using `let` or `Map.set()` violates DOP." | Local mutation with explicit ownership can be optimal; preserve contracts at boundaries. |
| "SoA/`TypedArray` is automatically immutable." | Numeric buffers remain writable; snapshots, ownership, separate buffers, or sync are still needed. |
| "Two versions sharing data definitely save RAM." | Only when shared parts stay unchanged; long-lived snapshots still pin old branches. |
| "Less GC always means faster." | CPU, allocation, cache misses, serialization, and I/O also determine end-to-end time. |
| "An update with unchanged values must still allocate a new object." | You can return the existing value if the contract permits no-ops; account for versions and events. |

## 17. Checklist for Choosing a Memory Strategy

Before optimizing a data transformation, answer:

1. **Who owns the data?** Do other parties hold references and write permissions?
2. **Must old versions be preserved?** Do undo, audit, concurrent readers, retries, or history require snapshots?
3. **What is the scope of change?** One field, one branch, one chunk, or the whole dataset?
4. **How large is the data?** How many entries, strings, objects, numeric columns, and indices?
5. **How frequent are updates?** A few per minute or millions of transformations per second?
6. **Which structures are shared?** Could sharing via mutable aliases break immutability?
7. **Can updates be batched or use local buffers?** When must new values actually be published?
8. **Are there concurrency constraints?** Do readers and writers need snapshots, locks, CAS, or double buffering?
9. **What do GC and peak memory look like?** Are old snapshot hold times, allocation rates, or queue backlogs overlooked?
10. **Did you measure the right target?** Test correctness, memory, GC, p95/p99, and full pipelines on representative data.

## 18. Practice Exercises

A learning platform stores **200,000 learners**, each averaging **50 lesson records**. The service receives thousands of progress updates per second and serves many API reads for per-learner lesson lists. The team plans to call `structuredClone(allState)` before every update "to guarantee immutability."

1. Identify the costs that can arise when deep-cloning the entire state on every request. Why must Big-O and peak memory be evaluated before adopting this?
2. In `applyStudy()`, given L learners and K lessons for the updated learner, roughly how costly is copying the two Maps? Why can this not be called an O(1) update?
3. Design a **per-learner partitioned** approach or persistent map to avoid copying 200,000 learner entries just to update one lesson.
4. If a command adds `0` seconds and does not change `completed`, can the old snapshot be returned unchanged? What changes if every command must bump the version or emit an event?
5. If a system moves coordinates of one million entities into `Float32Array`, compute the payload of `x`, `vx`, and `active` as in the example. How does copying only `x` compare to copying all three columns?
6. A reader holds snapshot S10 while the writer has already published S20. Who is responsible for keeping S10 alive? Why can GC not reclaim an object that is still referenced?
7. Write a benchmark comparing deep copy, path copy, persistent collections, and local batched updates. How must allocation rate, peak memory, p95, and GC time be measured to avoid false conclusions?

**Key takeaway:** **Immutable objects protect data stability**, yet copies and old versions incur allocation, storage, and garbage collection costs. Not every edit requires a deep copy; disciplined shallow copying, structural sharing, COW, batching, phased buffers, or clearly owned local mutation are all viable alternatives. In DOP, set immutability boundaries according to contracts, preserve semantics, and use real GC, memory, and latency measurements to balance clean design with performance.
