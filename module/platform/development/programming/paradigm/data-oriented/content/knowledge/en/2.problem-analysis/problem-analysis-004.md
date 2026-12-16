# Identifying Data Fields Frequently Used Together

During the **Problem Analysis** phase of **Data-Oriented Programming (DOP)**, the question is not just "what fields does the data contain?", but also **"which fields are frequently read or written together in a specific task?"**. Answering this helps design clear data contracts, separate processing from data models, and reduce hard-to-control mutable state. At the same time, it is an essential input to **Data-Oriented Design (DOD)**: laying out fields and structuring loops to improve memory locality, cache efficiency, batch processing, and—where appropriate—SIMD.

For example, a game entity may hold coordinates, velocity, display color, name, description, and quest history. They **belong to the same business entity**, yet they are not necessarily **accessed at the same time in the program**. The simulation system may only need coordinates and velocity on every frame, whereas name and description are read only when a player opens the detail screen.

The goal of this lesson is to identify **co-accessed field groups**, distinguish **hot/cold** data groups, and use workload evidence to evaluate **AoS, SoA, hybrid layouts, ECS**, or task-specific data projections.

## 1. What Does "Used Together" Mean?

Two fields are considered **co-accessed in an operation** when a processing routine typically needs both to complete a single unit of work. However, distinguish these aspects:

| Aspect | Question | Example |
|---|---|---|
| **Read together** | Does an operation usually need to read both fields? | Reading ``x`` and ``y`` to compute map position. |
| **Read–write together** | Does an operation read one field and write another? | Reading ``velocityX`` then updating ``positionX``. |
| **Written together** | Must the fields update as a single consistent change? | Updating ``balance`` and ``version`` together when posting a ledger entry. |
| **Same phase/timing** | Are the fields used in the same processing phase? | Simulation phase reads velocity; rendering phase reads color. |
| **Same granularity** | Accessing one record or thousands of records sequentially? | Opening one person's profile vs. processing 100,000 entities. |

Key point: **business relationship does not equal access relationship**. For instance, ``userId`` and ``avatarUrl`` are related in a user profile; yet authentication needs only ``userId`` and permission data, not the avatar image. Bundling every field into one large structure can force the system to read or load unneeded data.

Conversely, if an operation truly uses all fields of a record, storing them together can be a great choice. **Do not split all data into individual columns by default.**

## 2. Start from Tasks, Not Object Diagrams

Suppose a simulation system has the following fields:

| Field | Meaning | Example Data Type |
|---|---|---|
| ``id`` | Entity identifier | ``string`` or integer |
| ``x``, ``y`` | Current position | ``number`` |
| ``vx``, ``vy`` | Velocity along each axis | ``number`` |
| ``color`` | Drawing color | Integer-encoded color |
| ``name``, ``description`` | Info shown on detail screen | String |
| ``health`` | Survival state | ``number`` |

Instead of asserting that every field "belongs to Entity so they must live together", list the **actual tasks**:

| Task | Fields Accessed per Entity | Access Type | Illustrative Scale |
|---|---|---|---|
| Update movement | Read ``x``, ``y``, ``vx``, ``vy``; write ``x``, ``y`` | Bulk scan and update | 60 times/sec × 100,000 entities |
| Render | Read ``x``, ``y``, ``color`` | Bulk scan and read | 60 times/sec × 100,000 entities |
| Apply damage | Read and write ``health`` | Point lookup and update | 1,000 times/sec × 1 entity |
| Open info panel | Read ``id``, ``name``, ``description``, ``health`` | Point lookup and read | 3 times/sec × 1 entity |

**All numbers above are hypothetical to illustrate the method.** A real game also has inactive entity types, culling mechanisms, differences between logic frames and render frames, and many other load patterns.

Initial observations from the table:

- ``x`` and ``y`` appear together in **both movement updates and rendering**.
- ``vx`` and ``vy`` are used together in **simulation**, but are not needed in the rendering task shown in the table.
- ``color`` is used heavily during rendering, yet never used in movement simulation.
- ``name`` and ``description`` have a strong co-access bond in the **info panel**, even though they are read very rarely relative to total system activity.
- ``health`` may require fairly frequent individual lookups/updates, so it should not be dismissed as "cold" merely because it sits outside the movement loop.

Thus, "hot" and "cold" must always be understood **per task and per workload**. ``color`` is hot data for rendering, yet cold for movement simulation.

## 3. Gathering Evidence on Co-Accessed Field Groups

Three sources are commonly combined:

1. **Code and data-contract analysis:** identify which functions, queries, or systems read/write which fields. This reveals intended access paths, though not yet whether they run frequently.
2. **Workload measurement:** collect invocation counts, element counts per call, scan patterns, durations, and bytes read/written. This shows which access paths actually dominate.
3. **Contextual observation:** separate background jobs, interactive user paths, peak load, batch imports, and error handling. An infrequent but heavy query can still govern p99 latency.

When recording findings, capture at least these factors:

| Attribute | Example | Related Design Question |
|---|---|---|
| Task and phase | ``simulate``, ``render``, ``showDetails`` | Are fields used in the same processing phase? |
| Read/write field set | ``read: x,y,vx,vy; write: x,y`` | Which fields travel together, and which are read-only? |
| Execution count | 60 times/sec | Does the cost repeat frequently? |
| Elements per call | 100,000 entities | Point read or batch scan? |
| Matching entity ratio | 10% active | Are we scanning many entities that need no work? |
| Access order | Sequential by index, random by ID | Is there an opportunity to exploit locality? |
| Concurrency | One writer thread, multiple reader threads | Are snapshots, locks, or ownership boundaries needed? |
| Correctness constraints | Both coordinates must reflect the same update state | Can fields be split or mutated in place? |

For database-backed code, inspect both the **queried columns** and **how the engine executes the query**. Selecting two columns does not mean the engine reads only two columns if the storage format or execution plan forces wider reads. The same holds for CPU code: field names appearing in a function do not tell the whole story of how many bytes are loaded into cache.

## 4. Building a Co-Access Matrix

A useful analytical tool is a **symmetric matrix**: each row and column is a field; the intersecting cell indicates how strongly two fields appear together in the same record-processing task.

We can define an **illustrative weighted score**, not a hardware benchmark metric:

\[
C_{ij} = \sum_{k \in K} f_k \times n_k \times I(i \in F_k \land j \in F_k)
\]

Where:

- ``K`` is the set of surveyed tasks.
- ``f_k`` is the execution rate of task ``k`` per second.
- ``n_k`` is the average number of elements processed per invocation of task ``k``.
- ``F_k`` is the set of fields used **per element** in task ``k``.
- ``I(...)`` equals 1 if both fields are present, and 0 otherwise.

The score ``C_ij`` roughly measures **how many times per second two fields are used together on an element**. It helps prioritize analysis—**it is not a cache access count or memory byte count**. The model applies only when every field in ``F_k`` is actually used per element; if a field is read once for the whole batch, model it separately.

### Scoring Example

Using the hypothetical tasks from Section 2:

| Field Pair | Co-Access Score / sec | Why |
|---|---:|---|
| ``x``, ``y`` | 12,000,000 | Simulation 6M + rendering 6M elements/sec |
| ``x``, ``vx`` | 6,000,000 | Movement simulation only |
| ``x``, ``color`` | 6,000,000 | Rendering only |
| ``vx``, ``color`` | 0 | Belong to separate tasks in the table |
| ``name``, ``description`` | 3 | Appear together when opening the info panel |

Observation: the ``name``–``description`` pair has a low absolute score due to rare calls, yet keeping them together may still make sense if they are **almost always used together whenever needed** and the dataset incurs negligible overhead. Therefore, besides absolute score, check **conditional co-occurrence rate**: out of all reads of ``name``, what percentage also read ``description``?

The matrix can also be split into **read-only**, **read–write**, and **co-write** matrices rather than collapsing everything into one number. Splitting is helpful because two fields read together do not necessarily require the same synchronization mechanism when updated.

### Computing Scores from a Task Table in TypeScript

```ts
type Field = "x" | "y" | "vx" | "vy" | "color"
  | "id" | "name" | "description" | "health";

type Workload = Readonly<{
  name: string;
  callsPerSecond: number;
  entitiesPerCall: number;
  accessedFields: ReadonlyArray<Field>;
}>;

const workloads: ReadonlyArray<Workload> = [
  {
    name: "simulate",
    callsPerSecond: 60,
    entitiesPerCall: 100_000,
    accessedFields: ["x", "y", "vx", "vy"],
  },
  {
    name: "render",
    callsPerSecond: 60,
    entitiesPerCall: 100_000,
    accessedFields: ["x", "y", "color"],
  },
  {
    name: "damage",
    callsPerSecond: 1_000,
    entitiesPerCall: 1,
    accessedFields: ["health"],
  },
  {
    name: "showDetails",
    callsPerSecond: 3,
    entitiesPerCall: 1,
    accessedFields: ["id", "name", "description", "health"],
  },
];

function coAccessScore(
  rows: ReadonlyArray<Workload>,
  first: Field,
  second: Field,
): number {
  return rows.reduce((score, row) => {
    const usedTogether =
      row.accessedFields.includes(first) &&
      row.accessedFields.includes(second);
    return score + (usedTogether
      ? row.callsPerSecond * row.entitiesPerCall
      : 0);
  }, 0);
}

console.log(coAccessScore(workloads, "x", "y")); // 12_000_000
console.log(coAccessScore(workloads, "x", "vx")); // 6_000_000
console.log(coAccessScore(workloads, "vx", "color")); // 0
console.log(coAccessScore(workloads, "name", "description")); // 3
```

**Limitations of this tool:** fields in a row are assumed to be used per element; the calculation does not distinguish reads from writes, field byte sizes, cache lines, cache-miss frequency, branch costs, or execution time per task. A high score highlights where to look—**it is not proof that those fields should be packed into the same memory region**.

## 5. From Field Groups to Data Layouts

The same set of fields can be stored in multiple ways. Choose based on **which task dominates total cost** and **which fields it reads/writes in what sequence**.

### 5.1. AoS: Fields of One Record Sit Together

**Array of Structures (AoS)** arranges data record by record:

```text
entities:
  [ x0, y0, vx0, vy0, color0 ]
  [ x1, y1, vx1, vy1, color1 ]
  [ x2, y2, vx2, vy2, color2 ]
  ...
```

AoS can work well when repeatedly fetching **a complete record** or many fields of the same entity in one pass. It also aligns naturally with DOP's focus on clear records, contracts, and transformations. However, if a loop only needs coordinates and velocity, interleaving rarely used fields like ``color`` or descriptive strings makes accessed data less dense. In JavaScript, an array of objects also has engine-dependent physical layout; the AoS diagram here illustrates **logical grouping**, not a guarantee that objects sit contiguously in RAM.

### 5.2. SoA: Each Field Has Its Own Array

**Structure of Arrays (SoA)** stores fields as columns:

```text
x:     [ x0,  x1,  x2, ... ]
y:     [ y0,  y1,  y2, ... ]
vx:    [vx0, vx1, vx2, ... ]
vy:    [vy0, vy1, vy2, ... ]
color: [ c0,  c1,  c2, ... ]
```

Now the movement loop scans ``x``, ``y``, ``vx``, ``vy`` contiguously, while the rendering loop scans ``x``, ``y``, and ``color``. The ``color`` field no longer enters the movement step's access buffers merely because it belongs to the same entity. **The same index** must always mean **the same entity** across every linked array; that is an invariant that must be checked whenever data is created or modified.

### 5.3. Hot/Cold Splitting and Hybrid Layouts

You do not have to commit entirely to AoS or SoA across the whole system. You can split:

- **Frequently processed data:** position and velocity arrays; accessed in batches.
- **Rendering-phase data:** colors, sprite indices, visual properties; read only in the rendering system.
- **Rarely accessed detail data:** names, descriptions, history; stored as records or key-indexed maps for on-demand lookup.

Another variant is **AoSoA (Array of Structures of Arrays)**: dividing data into small chunks where fields inside each chunk are stored as arrays. This can balance batch processing, chunked data management, and working-set bounds. Chunk size, alignment, and field structure should be chosen via benchmarks rather than fixed rules of thumb.

### 5.4. Connection to ECS

In an **Entity Component System (ECS)**, a ``MovementSystem`` typically accesses ``Position`` and ``Velocity``, whereas a ``RenderSystem`` accesses ``Position`` and ``RenderAppearance``. Observing which components co-occur in the same queries guides component storage and entity grouping.

An archetype/chunk ECS can pack components of entities sharing the same signature into storage blocks tailored to queries. A sparse-set ECS has different trade-offs. **The name "ECS" alone does not create locality**; you must inspect layout, archetype migration cost, query paths, and real workloads.

## 6. Layout Example: Two Processing Paths with Different Needs

We can keep **clear data contracts** at the interface boundary while converting into **field-oriented buffers** for the hot loop.

```ts
type EntityInput = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
  color: number;
  name: string;
  description: string;
}>;

type EntityMetadata = Readonly<{
  name: string;
  description: string;
}>;

type WorldBuffers = {
  ids: string[];
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  color: Uint32Array;
  detailsById: Map<string, EntityMetadata>;
};

function buildWorld(entities: ReadonlyArray<EntityInput>): WorldBuffers {
  const count = entities.length;
  const world: WorldBuffers = {
    ids: new Array<string>(count),
    x: new Float32Array(count),
    y: new Float32Array(count),
    vx: new Float32Array(count),
    vy: new Float32Array(count),
    color: new Uint32Array(count),
    detailsById: new Map(),
  };

  for (let i = 0; i < count; i++) {
    const entity = entities[i];
    if (!entity.id || world.detailsById.has(entity.id)) {
      throw new Error("Entity ID is missing or duplicated");
    }
    if (![entity.x, entity.y, entity.vx, entity.vy].every(Number.isFinite)) {
      throw new Error("Position and velocity must be finite numbers");
    }
    if (!Number.isInteger(entity.color) ||
        entity.color < 0 || entity.color > 0xffffffff) {
      throw new Error("Color must be a 32-bit unsigned integer");
    }

    world.ids[i] = entity.id;
    world.x[i] = entity.x;
    world.y[i] = entity.y;
    world.vx[i] = entity.vx;
    world.vy[i] = entity.vy;
    world.color[i] = entity.color;
    world.detailsById.set(entity.id, {
      name: entity.name,
      description: entity.description,
    });
  }
  return world;
}

// Hot path: uses only movement fields.
function advance(world: WorldBuffers, deltaSeconds: number): void {
  if (!Number.isFinite(deltaSeconds) || deltaSeconds < 0) {
    throw new Error("Invalid deltaSeconds");
  }

  const { x, y, vx, vy } = world;
  for (let i = 0; i < x.length; i++) {
    x[i] += vx[i] * deltaSeconds;
    y[i] += vy[i] * deltaSeconds;
  }
}

// Detail-read path: assembles a contract-clear record at the display boundary,
// without reading description on every frame.
function describe(world: WorldBuffers, index: number) {
  if (!Number.isInteger(index) || index < 0 || index >= world.ids.length) {
    return null;
  }

  const id = world.ids[index];
  const details = world.detailsById.get(id);
  return {
    id,
    x: world.x[index],
    y: world.y[index],
    name: details?.name ?? "(unnamed)",
    description: details?.description ?? "",
  };
}

const world = buildWorld([
  {
    id: "entity-1", x: 10, y: 20, vx: 2, vy: -1,
    color: 0xff00ff00, name: "Entity A", description: "Moving",
  },
]);
advance(world, 0.5);
console.log(describe(world, 0));
// { id: "entity-1", x: 11, y: 19.5, name: "Entity A",
//   description: "Moving" }
```

In this example:

1. **The input contract** is expressed via ``EntityInput``; the data-building boundary validates IDs, coordinates, velocities, and color.
2. **Fields processed together** in the simulation loop live in numeric arrays, avoiding recreating new objects for every entity on every frame.
3. **Detail fields** are read on demand in ``describe``; assembling a record makes the UI boundary clean to consume.
4. **Reducing shared mutable state** does not mean "forbidding all in-place updates". ``advance`` intentionally mutates buffers owned by the simulation subsystem; restrict who can call it and when.

**Limitations of the example:** the code covers only a fixed group of entities and a sequential update path. If entities are added, removed, or reordered, all index-aligned arrays must stay consistent, and ``detailsById`` must stay synchronized. If multiple threads/workers read and write concurrently, define snapshots or coordination mechanisms. ``Float32Array`` introduces floating-point representation error and rounding; do not apply it unchanged to calculations requiring exact precision. This example **does not claim JavaScript will automatically use SIMD** or that this structure always beats object arrays; measure on real workloads.

## 7. Factors Where "Co-Access" Alone Is Not Enough

### 7.1. Fields with Vastly Different Sizes and Costs

Two fields may be read together, yet one is a 4-byte integer while the other points to a large string or list. Putting them in the same record can bloat the memory region traversed. Consider **bytes actually read**, not just field counts.

### 7.2. Different Mutation Frequencies and Ownership

Two fields frequently read together can still have different lifecycles. For example, profile info rarely changes while an activity counter updates every second. Separating frequently mutated regions avoids copying/rewriting entire records or causing contention. Specify **who owns writes**, restrict mutation, and define which state is exposed to readers.

### 7.3. Consistency Matters More Than a Micro-Optimization

If ``currency`` and ``amount`` must update as a single business unit, splitting storage for cache savings must never let a reader observe **the new currency with the old amount**. Transactions, locks, versioning, or snapshots may be required. **Business co-update groups** do not always match hot-loop read groups.

### 7.4. Cache Lines, False Sharing, and Parallel Access

Placing data close together generally improves **spatial locality** when one thread reads sequentially. However, if two threads continuously write to two different variables sitting on the same **cache line**, *false sharing* can occur: CPU cores must bounce cache-line ownership back and forth despite updating distinct logical variables. A layout optimal for single-threaded sequential reads may perform poorly under parallel writes.

### 7.5. Loops Accessing the Same Fields in Different Orders

One task processes entity by entity, reading ``x, y, vx, vy``; another sums each column independently. Different traversal orders lead to different results for AoS, SoA, or chunked layouts. A co-access matrix is an initial indicator; **add access order and batch size** before altering layout.

### 7.6. Maintaining Multiple Representations Carries Sync Costs

Keeping records for API boundaries and SoA buffers for computation makes sense when conversion boundaries are clear. Yet maintaining two **writable copies** of the same data simultaneously invites inconsistency bugs. Define the **source of truth**, sync direction, when derived data is regenerated, and how failed updates are handled.

## 8. Practical Workflow for Choosing Field Groups

**Step 1 — List the data contract.** Record fields, types, semantics, validation rules, nullability, and mutation rights. This is the DOP foundation: data and operations must have clear boundaries.

**Step 2 — List real tasks.** For each task, mark fields read, fields written, filter conditions, element counts, order, and frequency; do not rely solely on class or entity diagrams.

**Step 3 — Find co-access groups.** Use an operation table or co-access matrix. Separate at least **frequently read together**, **frequently written together**, **read in one phase only**, and **rarely accessed**.

**Step 4 — Identify the hot path.** Combine frequency with element count, bytes touched, and real profiles to see which group drives most cost. A low-frequency task scanning millions of elements can outweigh frequent point lookups.

**Step 5 — Propose a few testable layouts.** For instance, try compact AoS records for per-entity access, SoA for narrow field scans, hot/cold splitting, or AoSoA chunks. For ECS, inspect system queries and component migration costs.

**Step 6 — Verify correctness before and after layout changes.** Check index invariants, ordering, ownership, numeric outputs, concurrent updates, and API re-serialization. Use the same dataset and reference transformations to verify equivalence.

**Step 7 — Benchmark with representative workloads.** Measure execution time, p95/p99 latency, throughput, allocations, bytes copied, and cache metrics where tooling allows. Include conversion and sync costs across storage forms. Keep a change only when measured gains justify the added complexity.

## 9. Common Misconceptions

**"Two fields sit in the same class, so they are used together."** False. Domain relationships do not tell you frequency, order, or access type. List the actual tasks.

**"Two fields frequently read together must always be stored adjacent."** Incomplete. Check whether access is point reads or batch scans, field sizes, actual usage ratios, update patterns, and cache behavior.

**"Rarely read fields can always be dropped from the hot model."** Not necessarily. They may be rare yet require low latency; or splitting them may add too many indirect lookups inside a request.

**"SoA or ECS automatically leverages SIMD."** False. SoA and certain ECS layouts can enable contiguous batch processing. Actual SIMD usage depends on compiler/runtime, operations, branching, and hardware.

**"DOP mandates total immutability, so high-performance mutable buffers are forbidden."** False. Keep immutable contracts at boundaries and pure, easy-to-reason-about functions while allowing **local, clearly owned** mutation inside compute kernels.

## 10. Self-Check Exercises

### Scenario A: E-Commerce Product Listing

A catalog page displays ``id``, ``name``, ``price``, and ``thumbnailUrl`` for 30 products; the detail page uses ``description``, ``technicalSpecs``, and review history. How should fields be grouped?

> **Hint:** Define separate projections for listing vs. detail views; fetch only fields needed by the active task. Measure detail-page traffic and query costs. Do not necessarily alter underlying storage if queries/DTOs already provide clean projections.

### Scenario B: Particle Simulation

Hundreds of thousands of particles update every frame using ``x, y, vx, vy``; display labels are read every few seconds, and total kinetic energy is computed from velocities every frame. Analyze the access groups.

> **Hint:** Kinematic fields form the simulation hot group; labels are cold data outside the display interval. Energy aggregation primarily needs ``vx`` and ``vy``, which can be read contiguously from buffers. Test SoA or chunks and benchmark against AoS; clarify whether a snapshot is required between updates and aggregation.

### Scenario C: Account Status Reporting

An operation updates both ``balance`` and ``version`` together to guarantee consistent reads; reporting typically scans only ``balance`` across millions of accounts. Should the two fields be split?

> **Hint:** Distinguish the **consistent co-update group** from the **reporting scan group**. You can keep the transactional record as the source of truth and build a read projection for reporting, with explicit sync/versioning rules. Scan optimization must never break consistency contracts.

## Conclusion

**Identifying fields frequently used together** is the step from knowing *what fields an entity has* to understanding *which fields the program reads and writes together in each task*. Document read/write paths, frequencies, batch sizes, access order, and ownership thoroughly; then form field groups from evidence. This preserves DOP's goals—**clear data contracts, bounded mutable state, and separation of processing from representation**—while providing the basis for choosing **AoS, SoA, ECS, batching, or SIMD** when performance genuinely demands optimization. Every final decision must be validated by **correctness and measurements on representative workloads**.
