# Data-Oriented Design: Starting from Data and Required Transformations

When building software, we often start with nouns: `Customer`, `Order`, `Player`, `Particle`, and design an object type for each noun. That approach can fit many applications, yet leaves a critical question unanswered: **what will the system actually do with that data, in what order, and at what cost?**

**Data-Oriented Design (DOD)** proposes a complementary starting point: identify the **data to be processed**, **the transformations that produce the results**, **the read/write patterns**, and **the workload constraints**, and only then choose how to organize the data, processing functions, and memory layout. DOD is often mentioned in game engines, simulations, or large-scale data processing, but this mindset is equally useful when designing APIs, reports, business pipelines, and systems with multiple representations.

This lesson belongs to the **Data-Driven Design** chapter in the **DATA_ORIENTED_PROGRAMMING** module. The overarching goal of the module is to express clear contracts, reduce hard-to-control mutable state, separate processing from the data model, and balance understandable design with performance—while also understanding the impact of memory layout, locality, ECS, batch processing, and SIMD. DOD is a design perspective that supports those goals, **not a set of rules mandating a single language or structure**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the "**start from data and transformations**" mindset instead of defaulting to starting from object diagrams.
2. Go from business requirements to concrete **inputs, outputs, invariants, transformation steps, and read/write permissions**.
3. Build a matrix showing **which loop reads which fields, writes which fields, and how frequently**.
4. Compare **AoS**, **SoA**, chunked layouts, **hot/cold splits**, and ID-based indexing based on the workload.
5. Design pipelines with clear boundaries between transport data, domain data, and the memory layout used for computation.
6. Evaluate the impact of locality, SIMD, ECS, work partitioning, structural changes, and consistency.
7. Verify correctness via tests and then measure **end-to-end** before keeping an optimization.

## 2. DOD Does Not Start from "Which Classes Should We Create?"

Consider a simulation system with hundreds of thousands of agents. Each agent has an ID, position, velocity, health, team, and display name. On every frame, the system needs to:

- Update position from velocity.
- Check collisions on certain agents.
- Apply damage events.
- Prepare the data needed for rendering.
- Occasionally save state or generate reports.

An object-centered starting question might be: "What methods should we put on the `Agent` class?" DOD adds a different sequence of questions:

1. Which exact fields does the motion update need?
2. Must it iterate over every agent, or only active ones?
3. Do the calculations depend on each other between two agents?
4. How much data must be read/written in one frame?
5. Which fields are rarely used yet occupy a lot of memory?
6. Does the order of adding, deleting, and updating entities break references?
7. Which processing step actually takes time according to measurements?

These questions lead to **structural decisions based on data usage**. Classes, interfaces, pure functions, modules, or services may still exist; DOD does not require banning them.

### How Do DOD, DOP, and OOP Relate?

| Concept | Common Focus | What Not to Infer |
| --- | --- | --- |
| **DOD — Data-Oriented Design** | Designing around data, transformations, access patterns, and processing cost. | Does not mean every field must live in a `Float32Array`. |
| **DOP — Data Oriented Programming** | Focusing on explicit data representation, separating processing from data, controlling mutation, and contracts. | Does not mean optimizing CPU before understandability. |
| **OOP — Object-Oriented Programming** | Encapsulating state and behavior around objects, using abstraction and access control. | Does not mean every OOP program is slow or cannot use columnar data. |

These approaches **can work together**. For example, an OOP module manages batch lifecycle while an internal kernel processes numeric columns following DOD; the module's API still exposes clear domain data types. Choosing an architecture should be based on **correctness, maintainability, and actual workload**, not a binary debate about programming styles.

## 3. The Proper Starting Point: Inputs, Outputs, and Invariants

Before thinking about storage structures, turn the business question into a **testable contract**.

Example requirement: "On each simulation step, update the positions of active agents according to velocity and time interval `dt`."

**Inputs:**

- A set of agents with unique IDs.
- Fields `x`, `y`, `vx`, `vy` for active agents.
- `dt` is a non-negative, finite time interval in a specified unit (e.g., seconds).

**Outputs:**

- New position `x' = x + vx × dt`, `y' = y + vy × dt`.
- ID, health, name, team, and unrelated attributes are preserved.
- Inactive agents do not have their positions modified by this motion step.

**Invariants:**

- Do not generate duplicate IDs or assign a position to the wrong agent.
- Do not read/write out of array bounds.
- Columns of the same row always belong to the same agent.
- Do not return non-finite results if the system contract forbids `NaN` and `Infinity`.
- If data can be modified concurrently, there must be a snapshot or deterministic synchronization mechanism.

**Questions you must not skip:** Is `float32` precise enough? Are velocity units meters/second or pixels/second? Can API data have missing fields? These details determine correctness before optimization.

## 4. Mapping Transformations Instead of an Object Graph

One way to represent the simulation system is a diagram of **data flowing through processing steps**:

~~~mermaid
flowchart LR
    A["External request / event"] --> B["Decode & validate"]
    B --> C["Domain state with stable IDs"]
    C --> D["Select agents to compute"]
    D --> E["Build motion batch"]
    E --> F["Kernel: position integration"]
    F --> G["Attach results back to right IDs"]
    G --> H["Check & publish state"]
    H --> I["Projection for render/API"]
    H --> J["Snapshot / storage"]
~~~

Each step should explicitly specify:

| Step | Reads | Produces or Writes | Properties |
| --- | --- | --- | --- |
| Decode/validate | JSON, message, or external record | Validated data or error | Should not update business state when data is invalid. |
| Select agents | ID, active status | Set of IDs or indices to process | Can filter and create batches. |
| Build batch | `x, y, vx, vy` and ID | Numeric columns or chunks | Layout conversion, length and identity checks. |
| Compute motion | `x, y, vx, vy, dt` | `x', y'` | Pure arithmetic if inputs are already valid. |
| Merge results | ID and new positions | New state/projection | Must not merge by old index if sorted. |
| Publish | Completed state | Snapshot for consumers | Must avoid half-baked states. |

This is not a claim that every system must have six separate code layers. **The key is identifying the transformations and data ownership** so individual parts can be optimized or replaced without distorting the meaning of the data.

## 5. Building a Read/Write Matrix to Find the Data That Truly Matters

Suppose each agent has eight fields: `id`, `x`, `y`, `vx`, `vy`, `health`, `team`, and `displayName`.

| Processing Step | Fields Read | Fields Written or Output | Illustrative Frequency |
| --- | --- | --- | --- |
| Movement | `x, y, vx, vy` | New `x, y` | Every frame |
| Collision broad phase | `x, y` and collision bounds if any | Candidate pair list | Every frame or scheduled |
| Damage | `health`, event ID | New `health` | On event |
| Team filter | `team`, ID | List by team | On demand |
| Leaderboard | `displayName, health, team` | DTO for display | When viewed |
| Save | Multiple authoritative fields | Persisted data | At checkpoints/events |

If **Movement** takes up most of the CPU time, a dedicated layout for those four numeric fields can bring benefits. If every frame processes all eight fields, splitting them into eight columns may not help, and may even add coordination overhead and multi-region accesses.

The read/write matrix is a **concrete design deliverable**, not a slogan. When adding a feature, update the matrix before changing structures:

- Which additional fields does the new processing step read?
- Are those fields used on all elements or only 1%?
- Does the change make previously "cold" data become "hot"?
- Does write ownership need to be synchronized between two systems?

### Frequency and Selectivity Both Matter

Two loops both read `x, y` yet have different behaviors:

- Loop A iterates over **100%** of agents every frame.
- Loop B reads only **0.5%** of agents selected by ID per second.

Loop A can benefit from contiguous columns, while Loop B may need an ID → position table for random access without scanning the entire dataset. **Do not optimize two loops with the same structure if their usage goals differ greatly.**

## 6. Choosing Representation from Access Patterns: AoS, SoA, and Chunks

### 6.1. AoS — Array of Structures

~~~text
Actor 0: [x0, y0, vx0, vy0, health0, team0]
Actor 1: [x1, y1, vx1, vy1, health1, team1]
Actor 2: [x2, y2, vx2, vy2, health2, team2]
...
~~~

**AoS** is convenient when each processing step needs many fields of the same agent. In C++, an array of `struct`s can lie contiguously. In JavaScript, an array of objects **does not** guarantee objects are contiguous like C++ structs because the engine manages heap memory and references.

### 6.2. SoA — Structure of Arrays

~~~text
x:      [x0,  x1,  x2,  x3,  ...]
y:      [y0,  y1,  y2,  y3,  ...]
vx:     [vx0, vx1, vx2, vx3, ...]
vy:     [vy0, vy1, vy2, vy3, ...]
health: [h0,  h1,  h2,  h3,  ...]
team:   [t0,  t1,  t2,  t3,  ...]
~~~

**SoA** is advantageous when a loop scans a few fields across many records. Instead of pulling unused fields into the working set, we can scan only the needed columns.

### 6.3. AoSoA and Chunks

**AoSoA** (*Array of Structures of Arrays*) divides data into blocks; within each block, values are arranged by column:

~~~text
Chunk 0:
  x:  [x0,  x1,  x2,  x3]
  vx: [vx0, vx1, vx2, vx3]

Chunk 1:
  x:  [x4,  x5,  x6,  x7]
  vx: [vx4, vx5, vx6, vx7]
~~~

Chunked layout can help package work into batches, keep related data close together, and partition work across multiple workers. **Optimal chunk size does not automatically equal the SIMD lane count**; it also depends on field count, cache, active ratio, and insert/delete overhead.

### Initial Decision Table

| Workload | Layout to Try First | Main Trade-off |
| --- | --- | --- |
| Full read per record, moderate scale | AoS | Loops needing few fields may read unnecessary data. |
| Scanning a few numeric columns across many rows | SoA | Keeping multiple columns aligned; looking up a whole record is less convenient. |
| Processing per batch or component group | AoSoA/chunk | Managing chunks, tails, and migrating entities between chunks. |
| Some fields read every frame, name/metadata rarely read | Hot/cold split | Requires mapping and consistency mechanism between hot and cold. |
| Random access by ID | ID → row/index or suitable map | Extra memory, updating mappings on delete/sort. |
| Most data lacks a component | Sparse storage/archetype | Must manage mappings, indirection, or structural changes. |

This is a **set of hypotheses to test**, not an absolute answer key.

## 7. Cost Mindset: Bytes Read Matter as Much as Operations

Suppose a C++ struct has eight 4-byte fields. Nominal size is 32 bytes without padding. A loop only needs four fields, i.e., 16 bytes of useful data per record.

~~~text
AoS: [field0 | field1 | field2 | field3 | field4 | field5 | field6 | field7]
       read     read     read     read     unused in loop

SoA: field0[] field1[] field2[] field3[]
     scan only the needed columns
~~~

Do not infer that SoA is therefore **guaranteed to be twice as fast**:

- Data moves through cache levels and cache lines, not necessarily field by field.
- Memory requiring writes can cause additional traffic beyond loads.
- Prefetching, alignment, working set, and subsequent operations affect efficiency.
- The cost of converting AoS → SoA and attaching results back can be large for small requests.

A simple mental formula:

\[
T_{\text{full pipeline}}
\approx T_{\text{validate}}
+ T_{\text{select}}
+ T_{\text{layout convert}}
+ T_{\text{kernel}}
+ T_{\text{merge}}
+ T_{\text{publish}}.
\]

Optimizing `T_kernel` alone is only worthwhile if it accounts for a sufficiently large share of **total time** or is the bottleneck the system actually hits.

### Locality, Bandwidth, and SIMD

- **Spatial locality:** traversing contiguous addresses can help utilize cache lines and prefetching.
- **Temporal locality:** data reused before being evicted from cache can avoid slower memory accesses.
- **Bandwidth:** if an algorithm performs few arithmetic operations while transferring many bytes, increasing compute power does not guarantee a proportional throughput increase.
- **SIMD:** contiguous numeric columns with uniform operations can be candidates for vectorization, though `TypedArray` or SoA **does not guarantee** the compiler/JIT will emit SIMD.

DOD seeks to reduce **unnecessary work and data** first, and only then leverage hardware capabilities.

## 8. TypeScript Example: Separating Domain Data from Computation Batches

To turn principles into a testable program, let's build a small pipeline. The code uses `Float64Array` to preserve 64-bit floating-point representation compatible with JavaScript `number`. If switching to `Float32Array` to reduce memory, you must verify the contract accepts the new precision error and overflow risk.

### 8.1. Business-Meaningful Data Model

~~~typescript
type Agent = Readonly<{
  id: string;
  active: boolean;
  x: number;
  y: number;
  vx: number;
  vy: number;
  health: number;
  team: number;
  displayName: string;
}>;

const agents: readonly Agent[] = [
  { id: "E-A", active: true,
    x: 1, y: 2, vx: 3, vy: 0,
    health: 100, team: 1, displayName: "An" },
  { id: "E-B", active: true,
    x: 4, y: 5, vx: -2, vy: 1,
    health: 60, team: 2, displayName: "Bình" },
  { id: "E-C", active: false,
    x: 7, y: 8, vx: 10, vy: 10,
    health: 0, team: 1, displayName: "Chi" }
];
~~~

In the example, `active` is a state decision from the domain system; **do not infer activity solely from `health > 0`** if the domain has other states such as respawning or movement lock.

### 8.2. Contract for the Column Set

~~~typescript
type MotionBatch = Readonly<{
  ids: readonly string[];
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function validateMotionBatch(batch: MotionBatch): void {
  const n = batch.ids.length;
  if (batch.x.length !== n || batch.y.length !== n ||
      batch.vx.length !== n || batch.vy.length !== n) {
    throw new Error("All columns must have the same number of rows");
  }

  const seen = new Set<string>();
  for (let i = 0; i < n; i++) {
    const id = batch.ids[i];
    if (id.trim() === "" || seen.has(id)) {
      throw new Error("Empty or duplicate ID in batch");
    }
    seen.add(id);

    if (![batch.x[i], batch.y[i], batch.vx[i], batch.vy[i]]
          .every(Number.isFinite)) {
      throw new Error("Non-finite coordinate or velocity");
    }
  }
}
~~~

These invariants must hold **before** the kernel runs. TypeScript `Readonly` is only a type-level check; an object containing a `Float64Array` can still be mutated at runtime. There must be a policy on **ownership and buffer publication timing** if shared across multiple processing stages.

### 8.3. Selecting Rows to Process and Building SoA

~~~typescript
function buildMotionBatch(rows: readonly Agent[]): MotionBatch {
  const ids = new Set<string>();
  for (const row of rows) {
    if (row.id.trim() === "" || ids.has(row.id)) {
      throw new Error("Empty or duplicate source ID");
    }
    ids.add(row.id);
  }

  const activeRows = rows.filter(row => row.active);
  const n = activeRows.length;
  const result: MotionBatch = {
    ids: activeRows.map(row => row.id),
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n)
  };

  for (let i = 0; i < n; i++) {
    const row = activeRows[i];
    result.x[i] = row.x;
    result.y[i] = row.y;
    result.vx[i] = row.vx;
    result.vy[i] = row.vy;
  }

  validateMotionBatch(result);
  return result;
}

const before = buildMotionBatch(agents);
console.log(before.ids);         // ["E-A", "E-B"]
console.log(Array.from(before.x)); // [1, 4]
~~~

Here, `health`, `team`, and `displayName` **are not copied** into the motion batch. The kernel only sees the fields it needs; that is design from **the processing operation** rather than from all possible attributes of `Agent`.

Note: the example validates motion fields for **active agents**. A production application must still validate all input data against the domain contract at the appropriate boundary, including fields of inactive agents if mandatory rules apply.

### 8.4. Computation Kernel with Clear Input/Output

~~~typescript
function advanceMotion(
  input: MotionBatch,
  dtSeconds: number
): MotionBatch {
  validateMotionBatch(input);
  if (!Number.isFinite(dtSeconds) || dtSeconds < 0) {
    throw new Error("dtSeconds must be finite and non-negative");
  }

  const n = input.ids.length;
  const nextX = new Float64Array(n);
  const nextY = new Float64Array(n);

  for (let i = 0; i < n; i++) {
    const x = input.x[i] + input.vx[i] * dtSeconds;
    const y = input.y[i] + input.vy[i] * dtSeconds;
    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new Error("Non-finite motion calculation result");
    }
    nextX[i] = x;
    nextY[i] = y;
  }

  return {
    ids: [...input.ids],
    x: nextX,
    y: nextY,
    vx: new Float64Array(input.vx),
    vy: new Float64Array(input.vy)
  };
}

const after = advanceMotion(before, 0.5);
console.log(Array.from(after.x)); // [2.5, 3]
console.log(Array.from(after.y)); // [2, 5.5]
console.log(Array.from(before.x)); // [1, 4], input is not modified
~~~

The function does not need to know about agent names, leaderboards, or databases. Creating new arrays makes results easy to test, but **allocating many buffers every frame can be costly**. If measurements show that to be a bottleneck, you can update in place on an **exclusively owned** buffer, reuse capacity, or double-buffer by version.

### 8.5. Merging Results Back to Domain Data by ID

~~~typescript
function applyMotionById(
  source: readonly Agent[],
  batch: MotionBatch
): readonly Agent[] {
  validateMotionBatch(batch);
  const positionById = new Map<string, number>();
  batch.ids.forEach((id, i) => positionById.set(id, i));

  const seenSource = new Set<string>();
  let activeCount = 0;
  const updated = source.map(agent => {
    if (seenSource.has(agent.id)) {
      throw new Error("Duplicate source ID: " + agent.id);
    }
    seenSource.add(agent.id);

    if (!agent.active) {
      if (positionById.has(agent.id)) {
        throw new Error("Batch contains inactive agent");
      }
      return agent;
    }

    activeCount++;
    const i = positionById.get(agent.id);
    if (i === undefined) {
      throw new Error("Missing result for " + agent.id);
    }
    return { ...agent, x: batch.x[i], y: batch.y[i] };
  });

  if (activeCount !== batch.ids.length) {
    throw new Error("Results do not match source agents");
  }
  return updated;
}

const nextAgents = applyMotionById(agents, after);
console.log(nextAgents.map(a => [a.id, a.x, a.y]));
// [["E-A", 2.5, 2], ["E-B", 3, 5.5], ["E-C", 7, 8]]
~~~

**Merge by ID**, not by "row `i` in another array". If the batch was partitioned or sorted for cache utilization, IDs allow attaching results back to the right entity.

The example shows:

- **Business data** has full fields and clear meaning.
- **Computation batch** holds only the data needed for the transformation.
- **The kernel** does not need to know names, ownership, or how data is sent over HTTP.
- **The merge step** protects identity and unmodified state.

In a system with multiple requests/workers, you also need to check the **snapshot version** at write-back time: a result computed accurately on stale state does not automatically have the right to overwrite newer changes.

## 9. Separating Data Layout from Data Ownership

DOD is often discussed alongside performance, but **state correctness** cannot be traded away for throughput.

Suppose two systems:

- `MovementSystem` reads `vx, vy` and writes `x, y`.
- `CollisionSystem` reads `x, y` and may emit events adjusting velocity.

If they run concurrently without a synchronization schedule, one system may see **the new frame's position** paired with **the old frame's velocity**, or overwrite each other's updates. Using SoA does not solve this problem.

A simple schedule might look like:

~~~mermaid
flowchart TD
    A["Receive frame commands / events"] --> B["Validate and build agent set"]
    B --> C["Freeze start-of-frame snapshot"]
    C --> D["Movement: produce new positions"]
    D --> E["Collision: read finalized positions"]
    E --> F["Apply controlled structural changes"]
    F --> G["Publish end-of-frame snapshot"]
~~~

For each step, clearly define **the read set, write set, version, and owner**. If processing steps are truly independent, they can be split across workers; if they write to the same column, a coordination mechanism must be defined.

### Insertions, Deletions, and Sorting Can Corrupt the Entire Batch

In an SoA, row `i` across all columns must belong to the **same ID**. Deleting with `swap-remove` moves the last row into the vacated slot; all columns must be moved in sync and `ID → row` updated. Sorting by `x` must likewise apply the same **permutation** to all related columns.

~~~text
Before:
  id: [A, B, C]
  x:  [1, 4, 7]
  vx: [3,-2, 0]

Delete B, move C into row 1:
  id: [A, C]
  x:  [1, 7]
  vx: [3, 0]
~~~

If you only update `id` and `x` and forget `vx`, the code may still run normally yet use B's velocity to move C. This is a **data semantics bug**, not merely a memory layout bug.

## 10. Relation to Entity Component System

**ECS (Entity Component System)** is a concrete way to structure a system around component sets and the systems that process them:

- **Entity:** has an identifier, does not need to hold all behavior like a large object.
- **Component:** data such as `Position`, `Velocity`, `Health`.
- **System:** a transformation with explicit component read/write requirements.

For example:

~~~text
MovementSystem:  READ Position, Velocity; WRITE Position
DamageSystem:    READ Health, DamageEvent; WRITE Health
RenderSystem:    READ Position, Sprite; OUTPUT RenderCommands
~~~

This very matrix helps decide **which components should be placed close together or in the same chunk**. Some ECS implementations use *archetype chunks* (entities with the same component set are grouped in storage regions), others use *sparse sets* or other strategies. There is no rule that every ECS must share the same layout.

### Entity ID and Runtime Handle

When an entity moves between chunks, its index or slot can change. A **stable ID** preserves logical identity, while an internal **handle** may need an added generation counter to prevent stale references from pointing to a new entity after slot reuse.

~~~text
Before delete: Handle(slot=12, generation=3) -> Entity A
After delete:  slot 12 is freed, generation increments
Reused:        Handle(slot=12, generation=4) -> Entity B

Old handle (12,3) must be rejected.
~~~

A generational handle is a lifecycle management technique, **not identical to a persistent ID across runs or APIs**.

## 11. DOD Is Not Only for Engines: Order Pipeline Example

In a commercial system, the requirement "compute hourly revenue by region" should also be designed from data and transformations.

### Asking Questions Before Choosing Classes

- Is the input a **successful payment event**, an order, or an order line?
- Does revenue include refunds, taxes, shipping fees, and discounts?
- Should a replayed event be counted twice?
- Is the grouping key `(region, hourUtc)` or `(region, localHour)`?
- What unit is the revenue value in? Are there multiple currencies?
- Do we need live updates or an end-of-day finalized report?

### Data Pipeline

~~~mermaid
flowchart LR
    A["Transaction events"] --> B["Validate schema and ID"]
    B --> C["Normalize time, currency"]
    C --> D["Deduplicate per policy"]
    D --> E["Select region + hour key"]
    E --> F["Aggregate per batch/partition"]
    F --> G["Merge state"]
    G --> H["Report / API projection"]
~~~

For sums and counts, we can store **summary state per key** instead of building an object graph containing every event in each group:

~~~typescript
type Totals = Readonly<{
  transactionCount: number;
  revenueMinor: bigint;
}>;

function mergeTotals(a: Totals, b: Totals): Totals {
  return {
    transactionCount: a.transactionCount + b.transactionCount,
    revenueMinor: a.revenueMinor + b.revenueMinor
  };
}

const emptyTotals: Totals = {
  transactionCount: 0,
  revenueMinor: 0n
};
~~~

`revenueMinor` is an integer in the **smallest currency unit per contract**; each currency must be handled properly, without mixing two currencies before a conversion rule is applied. `bigint` cannot be directly serialized with standard `JSON.stringify`; the API adapter must encode it as a string or published format.

Merging summary state can suit batch or partitioned processing, but if the same transaction appears in two batches the result still **double-counts**. DOD does not replace deduplication contracts, business checks, or atomic transactions.

**Shared lesson of both examples:** first define data, units, invariants, transformations, and outputs; only then decide whether to use objects, maps, numeric columns, or storage tables.

## 12. DOP and Representation Boundaries

A real-world system often has multiple legitimate data shapes:

| Layer | Goal | Example Data Shape |
| --- | --- | --- |
| **Transport** | Easy to send, version, validate, and preserve API contracts | JSON with `id`, business fields, timestamps with offsets. |
| **Domain** | Rules, stable IDs, units, and valid state | `Agent`, `Order`, or immutable commands. |
| **Processing layout** | Reading only needed fields, batching, and SIMD | `Float64Array`/`Float32Array`, ID → row, chunks. |
| **Persistence** | Durable writes, transactions, indexes, and queries | Relational tables, documents, event logs. |
| **Read projection** | Optimized for a screen or report | Regional aggregates, display lists. |

One object does not need to shoulder every role. If an API receives a local-timezone string, the domain needs a normalized instant, storage needs an appropriate column type, and the kernel needs an integer or float with an explicit unit, then **explicit conversion** between those shapes is the right thing to do.

However, you should also avoid creating extra layers just to copy the same fields without any difference in contract. **DOD helps choose representations by role**, rather than encouraging purposeless abstractions.

### Protecting Consistency Across Multiple Projections

A render projection may contain only position and color; a scoreboard projection may contain only name and health. You must know:

1. What is the authoritative source of each field?
2. Which version was the projection built from and when was it updated?
3. How stale is a projection allowed to be?
4. Does it have write-back authority or is it read-only?
5. If a step fails, how is the projection rebuilt from the source?

**Do not use potentially stale read data as the sole basis for decisions requiring strong consistency**, such as deducting inventory or processing payments.

## 13. Partitioning and Parallelizing by Dependency

DOD does not only choose how to lay out fields in RAM. It also helps ask: **can the work be split into independent parts?**

For example, updating position from velocity can partition active agents into ranges:

~~~text
Worker 0: rows [0, 9999]
Worker 1: rows [10000, 19999]
Worker 2: rows [20000, 29999]
...
~~~

If each worker writes only to its own result region and no agent needs another agent's result within the same step, this split is relatively straightforward. Conversely, collision handling requires information about **interactions between agents**, which may require building spatial structures, exchanging boundary data, and resolving conflicts.

### Distinguishing Two Types of Dependencies

**Data dependency between elements:** `x[i] = x[i-1] + delta[i]` cannot arbitrarily compute each `i` independently like `x[i] = x[i] + vx[i] × dt`. It may require a prefix scan algorithm or another mathematically equivalent organization.

**Dependency between systems:** `RenderSystem` needs to read positions published by `MovementSystem`. You should not run rendering reading a buffer currently being updated in place by movement without a snapshot/synchronization mechanism.

A read/write permission matrix can help with scheduling:

| System | Reads | Writes | Who Can It Run in Parallel With? |
| --- | --- | --- | --- |
| Movement | Velocity, old Position | New Position | Tasks that do not read/write mutating Position and have separate data. |
| Health analytics | Health | Own Summary | Can run in parallel if Health is read from a stable snapshot. |
| Damage | Health, DamageEvents | New Health | Must coordinate with other systems writing Health. |
| Renderer | Finalized Position, Sprite | RenderCommands | Runs on a published snapshot, does not read buffers being written. |

**Parallelizability** comes from read/write contracts and transformation independence, not simply from having many CPU cores.

## 14. Performance-Conscious Design Is Not Premature Optimization

We should distinguish three layers of decisions:

1. **Correct logic:** which inputs are valid, which transformations must run, what the result is.
2. **Data organization:** row storage, columns, chunks, hash tables, indexes, bitmaps, or spatial structures.
3. **Execution mechanism:** scalar, SIMD, multithreading, GPU, batched I/O, or database queries.

Each layer can evolve as new needs or evidence emerge. Do not mix everything into one function that parses JSON, updates the database, allocates buffers, computes vectors, and returns HTTP all at once.

### Why Can a "Seemingly Optimal" Layout Be Slower?

- The processing step is too small, so batch setup cost exceeds the kernel.
- The workload reads the entire object, so splitting columns creates more accesses.
- Only a very small fraction of elements is active; scanning entire columns is still wasteful.
- The structure requires frequent insertions/deletions, making column synchronization costly.
- All data already fits in cache, so reducing nominal bytes yields no significant benefit.
- The loop is bound by random access, complex branching, or I/O rather than arithmetic throughput.

**DOD is a method for asking questions and verifying**, not a promise that "switching to SoA is faster."

## 15. Measuring the Right Things

A pragmatic experimentation strategy:

1. **State the hypothesis clearly.** Example: "The Movement loop only needs four columns; SoA may reduce the working set and increase throughput compared to AoS."
2. **Lock the output contract.** Use the same input data, same arithmetic, same error tolerance, and same handling of inactive elements.
3. **Measure a baseline.** Use an easy-to-understand implementation running on representative data.
4. **Try one change.** Example: hot/cold split or creating an SoA batch; do not change multiple algorithms at once.
5. **Measure both the kernel and the full flow.** Include layout conversion, validation, copying, index updates, and result output.
6. **Measure across different sizes.** Small sets fitting in cache, sets larger than cache, varying active ratios, and realistic add/delete patterns.
7. **Verify results before keeping the optimization.** Check precision error, identity, and data consistency before comparing speed.

### Metrics to Track

| Metric | What It Helps Answer |
| --- | --- |
| Processing step p50/p95 time | Do average speed and tail latency meet targets? |
| Throughput (elements/second) | Are we actually processing more records? |
| Memory footprint and allocation count | Does changing layout create too many temporary buffers? |
| Cache misses / bandwidth (if tooling is available) | Does the locality hypothesis hold? |
| Insert/delete/chunk-move cost | Is the kernel faster while structural operations got slower? |
| End-to-end time | Do users or downstream systems actually see the benefit? |
| Result discrepancy | Did numeric types or processing order change data meaning? |

An illustrative Amdahl's formula: if the kernel takes 60% of total time and is sped up 3×, assuming the rest remains constant:

\[
S = \frac{1}{0.4 + 0.6/3} \approx 1.67.
\]

The overall program is only about **1.67× faster**, not three times. In practice, batch setup/merge overhead can make the gain even smaller.

**Do not publish imaginary measurements.** Any claim of "2× faster" needs a benchmark with explicit environment, inputs, runtime version, and timing methodology.

## 16. Invariants to Protect When Changing Layout

A fast SoA implementation that assigns one person's `health` to someone else is a design failure. Before optimizing, you must have a verification suite:

| Invariant | How to Check |
| --- | --- |
| Source IDs are non-empty and unique | Decoder/validator throws an error instead of overwriting on duplicates. |
| Columns have the same logical row count | Compare length/size and valid row count per chunk. |
| Rows correspond to the right IDs | All columns apply the same permutation on sort/delete. |
| No lost or duplicated agents | Set of IDs after transformation equals expected ID set. |
| Inactive agents are not updated | Compare fields before and after. |
| Numeric values are meaningful | Check finiteness, units, ranges, and appropriate error tolerance. |
| No write-permission leaks | Each phase has buffers or snapshots with explicit owners. |
| No stale references after deletion | `ID → row` is updated; expired handles are rejected. |
| Projections do not become false sources of truth | Check versioning and sync/update mechanisms. |

### Small Checks for the TypeScript Example

~~~typescript
const batch = buildMotionBatch(agents);
const advanced = advanceMotion(batch, 0.5);
const result = applyMotionById(agents, advanced);

console.assert(batch.ids.length === 2);
console.assert(result.length === 3);
console.assert(result[0].id === "E-A");
console.assert(result[0].x === 2.5);
console.assert(result[1].id === "E-B");
console.assert(result[1].y === 5.5);
console.assert(result[2].id === "E-C");
console.assert(result[2].x === 7); // inactive
console.assert(agents[0].x === 1); // source unmodified
~~~

More critical cases should be tested separately: empty input, duplicate IDs, missing data, `NaN`, `Infinity`, negative `dt`, numeric overflow, batch sorted differently from source order, deletion via swap-remove, concurrent updates, and writing based on a stale snapshot.

With floating-point numbers, not every calculation can be compared with `===` if precision or evaluation order changes. Define tolerances and test against the contract. The example above uses simple numbers that allow direct result inspection.

## 17. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Starting from a class hierarchy and assuming every step reads whole objects | Misses which fields are actually used in hot loops | Write inputs/outputs and a read/write matrix first. |
| Treating DOD as "always use SoA" | Adds complexity, may slow down other workloads | Compare AoS, SoA, chunks, and hot/cold based on measurements. |
| Turning array indices into business IDs | Insert/delete/sort makes references point to the wrong objects | Use stable IDs and map to current rows. |
| Sorting a single column alone | Column rows drift out of alignment | Apply the same permutation at the batch level. |
| Copying all fields into a kernel "for convenience" | Increases working set, bandwidth, and allocation cost | Transfer only the needed fields. |
| Casually converting exact numbers to `float32` | Precision loss, violates business contract | Choose numeric types by domain, check error first. |
| Equating `null` and `0` | Cannot distinguish missing values from real zero values | Use masks/types with explicit semantics. |
| Letting two workers mutate data without sync | Race conditions, half-baked states | Assign write ownership, snapshots, and synchronization points. |
| Benchmarking only the kernel | Ignores conversion and result publication costs | Measure end-to-end and break down cost components. |
| Believing `TypedArray` automatically produces SIMD | Wrong performance predictions | Inspect compiler/JIT, benchmark on target platform. |
| Optimizing before locking down business rules | Runs fast but computes wrong results | Test contracts and invariants first. |

## 18. Seven-Step Process for Applying DOD

When starting a new feature, you can use this process:

**Step 1 — Describe the valuable output.** What result do users or consumers need, under what rules, and with what latency and accuracy?

**Step 2 — List the source data.** Field names, types, units, keys, nullability, authoritative source, security rules, and lifecycle.

**Step 3 — Map the transformations.** Decode, validate, filter, join, group, transform, aggregate, persist, present. Identify ordering and where side effects occur.

**Step 4 — Build the read/write matrix.** For each step, which fields are read/written, how many elements, at what frequency, and are there inter-element dependencies?

**Step 5 — Choose a sufficient representation.** Use readable records at boundaries; test suitable layouts for hot steps; keep IDs and mappings explicit.

**Step 6 — Verify invariants and ownership.** Multi-column row updates, controlled delete/sort, snapshots, versioning, and concurrency.

**Step 7 — Measure and adjust.** Keep a baseline, benchmark fairly, and track full-pipeline cost. Only keep complex layouts if the benefit is large enough.

~~~mermaid
flowchart TD
    A["1. Output / requirements"] --> B["2. Data & contracts"]
    B --> C["3. Transformations"]
    C --> D["4. Read / write matrix"]
    D --> E["5. Choose representation"]
    E --> F["6. Check invariants"]
    F --> G["7. Measure & evaluate"]
    G -->|Hypothesis disproved| D
    G -->|Meets goals| H["Keep design and document trade-offs"]
~~~

This process applies even when **there is no performance bottleneck**: steps 1–4 still clarify the model, and step 5 can select the simplest structure to maintain.

## 19. Applied Exercises

### Exercise 1 — Changing the Design Question

You are tasked with building a management system for 200,000 IoT devices. Each device has `id`, `name`, `location`, `temperature`, `battery`, `firmwareVersion`, and `lastSeen`. Every second, the system must count how many devices exceed a temperature threshold; the UI only displays name and firmware when a user views details.

**Requirement:** Write a read/write field matrix for the two tasks and propose a data layout.

*Hint:* The aggregation loop needs temperature, valid status, and possibly ID if tracing back is needed. Name and firmware are rarely used, so they can live in separate metadata. Clarify whether timestamps are used to exclude stale readings.

### Exercise 2 — Choosing AoS or SoA

A simulation has `x,y,vx,vy,health,name`. A kernel running every frame uses only `x,y,vx,vy` across one million agents. Propose two layout options and name at least three metrics to measure.

*Hint:* Compare simple AoS against motion columns (or SoA chunks); measure kernel time, memory bandwidth/cache misses, layout conversion cost, and update cost during additions/deletions.

### Exercise 3 — Position Is Not Identity

Initial arrays:

~~~text
id: [A, B, C]
x:  [1, 4, 7]
vx: [3,-2, 0]
~~~

Delete B using swap-remove. Write the result and update the `ID → row` table. Why must you not modify only the `id` column?

**Answer:**

~~~text
id: [A, C]
x:  [1, 7]
vx: [3, 0]
index: A -> 0, C -> 1
~~~

Because if `vx` is not moved, C would mistakenly inherit B's velocity of -2.

### Exercise 4 — Calculating Whole-Program Gain

A kernel takes 25% of runtime and becomes 4× faster after optimization; the remaining 75% stays unchanged. What is the ideal speedup of the whole program?

**Answer:**

\[
S = 1/(0.75 + 0.25/4) = 1/0.8125 \approx 1.23.
\]

Even though the kernel is four times faster, the overall program is only about **1.23× faster** under ideal assumptions.

### Exercise 5 — Numeric Contract Bug

Someone chooses `Float32Array` for all payment amounts to leverage SIMD, even though the data requires exact unit precision. Explain the problem and propose an alternative.

*Hint:* Float32 has limited precision and cannot accurately represent all large integers. Use integer/decimal types in the specified currency unit or an appropriate algorithm; performance should only be compared after preserving correctness.

### Exercise 6 — Designing a Non-Game-Engine Pipeline

You need to compute transaction counts and revenue by `(region, dayUtc)` from millions of events. Some messages may arrive late and be replayed. Specify:

1. Valid input data.
2. Transformations and grouping keys.
3. Mergeable intermediate state.
4. Deduplication and late-event policy.
5. Metrics to measure when testing batch processing.

*Hint:* Do not just describe `TransactionService` and `ReportService`. Start with a data diagram: decode → normalize → deduplicate → group → aggregate → merge → publish. Declare units, timezones, how finalized reports are updated, and consistency guarantees.

### Exercise 7 — When Not to Optimize?

An endpoint processes only a few dozen records per minute, accesses all fields, yet a team proposes converting everything to SoA and SIMD. Provide decision criteria.

*Hint:* If there is no measurable bottleneck and the original structure is fast enough and easy to understand, complexity and maintenance costs can outweigh the benefits. DOD can also lead to the decision to **keep a simple structure**.

## 20. Takeaways

- **Data-Oriented Design starts from data, outputs, and required transformations**, not by default from classes, objects, or a supposedly optimal layout.
- **Read/write matrices and processing frequency** are practical tools to decide which data belongs together, which should be separated, and where batching or parallelism applies.
- **AoS, SoA, AoSoA, and hot/cold splits** are options with different trade-offs; there is no single best layout for every workload.
- **Logical contracts must not depend on physical indices.** Keep IDs stable, control transformations, and update columns in sync on delete/sort.
- **DOP and DOD complement each other:** meaningful data and explicit processing functions make kernels easier to test, optimize, and replace.
- **ECS, cache locality, batching, and SIMD** only pay off when aligned with access patterns; they do not replace data validation, concurrency control, or state update policies.
- **Correctness first, measurements second:** measure the entire pipeline, account for layout conversion cost, check precision errors, and only keep optimizations that help under real conditions.

**Closing question:** If you strip away all class names from a feature, can you fully describe its **input data, invariants, transformations, read/written fields, output data, responsibility boundaries, and the measurements justifying the chosen representation**?
