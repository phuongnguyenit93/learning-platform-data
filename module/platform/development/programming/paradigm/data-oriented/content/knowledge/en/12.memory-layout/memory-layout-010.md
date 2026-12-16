# Choosing Layout Based on Fields Actually Read in Loops

In **Data Oriented Programming (DOP)**, data structures should serve the operations actually performed, rather than merely reflecting what attributes an entity "has." An entity might hold position, velocity, health, name, and display configuration; yet if a hot loop reads only **position and velocity**, dragging the remaining fields through memory increases data volume processed with no benefit to the calculation.

This lesson belongs to the **Memory Layout** chapter of module **DATA_ORIENTED_PROGRAMMING**. The main topic is **choosing layout based on fields actually read in loops**: identifying access patterns, comparing **Array of Structures (AoS)**, **Structure of Arrays (SoA)**, and block-based layouts, and weighing cache locality, batching, ECS, and SIMD. All choices must preserve explicit data contracts, limit uncontrolled mutable state, and separate processing from storage details.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Build a table of **fields read/written** for every key loop instead of optimizing entire data types by intuition.
2. Distinguish **AoS**, **SoA**, **AoSoA/chunked layout**, and **hot/cold splitting**.
3. Explain the impact of access order, cache lines, bytes actually loaded, memory bandwidth, allocations, and vectorization.
4. Know when SoA pays off, when AoS is handier, and when to maintain multiple **projections** serving different query patterns.
5. Write validated conversions between business data and numeric columns without breaking row relationships.
6. Design benchmarks, test cases, and synchronization rules when inserting, deleting, sorting, or batch-updating data.

## 2. First Question: Which Fields Does the Loop Actually Use?

Consider an agent simulation. One agent has:

~~~typescript
type Agent = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
  health: number;
  team: number;
  displayName: string;
}>;
~~~

Looking at the model, we might want to keep every field of an agent in one object. Yet the system has several distinct processing steps:

| Task | **Read** Fields | **Write / Output** Fields | Illustrative Cadence |
| --- | --- | --- | --- |
| Movement | `x`, `y`, `vx`, `vy` | new `x`, `y` | Every frame |
| Distance to target | `x`, `y` | Distance or selection flag | Every frame |
| Liveness check | `health` | Alive flag | Every few frames |
| Team grouping | `team`, sometimes `id` | Group lists | When formations change |
| Scoreboard | `displayName`, `health`, `team` | UI DTO | When opening board |
| Save session | Most authoritative fields | Save record | By event or interval |

This is an **operation-by-operation access matrix**. For the same entity, different loops do not need the same fields. If movement is the hottest part, laying out "all attributes of an agent side by side" is not necessarily optimal for it.

**Before choosing a layout, record:**

- How many times does the loop run, over roughly how many elements?
- On each pass, which fields are **read**, **written**, or merely predicate-checked?
- Does it scan nearly every element, or randomly access a few IDs?
- Which fields are read together, and which almost never appear in the same step?
- Is data frequently added, deleted, or sorted? Do multiple threads read/write concurrently?
- How accurate must results be; must all fields keep the same numeric type/precision?

Asking questions in terms of **workload** is a hallmark of data-oriented thinking.

## 3. AoS: An Entity's Fields Sit Next to Each Other

**Array of Structures (AoS)** stores each element as a structure of multiple fields:

~~~text
Agent 0: [x0, y0, vx0, vy0, health0, team0, ...]
Agent 1: [x1, y1, vx1, vy1, health1, team1, ...]
Agent 2: [x2, y2, vx2, vy2, health2, team2, ...]
...
~~~

C++ example with a struct of six 32-bit fields:

~~~cpp
#include <cstdint>
#include <vector>

struct AgentHotAndExtra {
    float x;
    float y;
    float vx;
    float vy;
    float health;
    std::int32_t team;
};

void advanceAoS(std::vector<AgentHotAndExtra>& rows, float dt) {
    for (auto& agent : rows) {
        agent.x += agent.vx * dt;
        agent.y += agent.vy * dt;
    }
}
~~~

In this illustrative example, the six fields have a nominal data size of **24 bytes per element** (six fields × four bytes). Exact `struct` layout still depends on ABI and alignment rules; never guess a complex struct's size purely by summing field sizes.

**AoS advantages:**

- Easy to read and manipulate when many fields of one entity are needed.
- Convenient for fetching one record and passing it through business functions.
- Fields used together in a step may sit close together in memory.
- A C++ `struct` array has contiguous layout, favorable for certain scans.

**Limits:** if a loop needs only two of six fields, the remaining fields sit interleaved between needed values. Cache-line reads can pull data into cache that goes unused in that step.

**Caution with JavaScript:** a JavaScript object array like `[{x, vx, ...}, ...]` does not have the same physical representation guarantees as `std::vector<AgentHotAndExtra>`. Objects, properties, and array references are engine-managed; never treat property order in source code as proof of RAM byte layout.

## 4. SoA: Values of the Same Field Sit Contiguously

**Structure of Arrays (SoA)** splits each field into its own sequence, using the **same row index** to represent the same entity:

~~~text
id:      [E0,   E1,   E2,   E3,  ...]
x:       [1.0,  2.0,  3.0,  4.0, ...]
y:       [5.0,  6.0,  7.0,  8.0, ...]
vx:      [0.1,  0.0, -0.2,  0.5, ...]
vy:      [0.0,  0.3,  0.1,  0.0, ...]
health:  [100,  80,   40,  100, ...]
team:    [1,    2,    1,    2,   ...]
~~~

For the movement loop, we can scan `x`, `y`, `vx`, `vy` without touching `health`, `team`, or `displayName`.

~~~cpp
#include <stdexcept>
#include <vector>

struct MotionColumns {
    std::vector<float> x, y, vx, vy;
};

void advanceSoA(MotionColumns& c, float dt) {
    const std::size_t n = c.x.size();
    if (c.y.size() != n || c.vx.size() != n || c.vy.size() != n) {
        throw std::invalid_argument("Column lengths do not match");
    }
    for (std::size_t i = 0; i < n; ++i) {
        c.x[i] += c.vx[i] * dt;
        c.y[i] += c.vy[i] * dt;
    }
}
~~~

Fields used together here are still four columns, yet each column is a contiguous region. The compiler **has the opportunity** to emit vector code, and the *hardware prefetcher* can also work well on sequential streams.

Never conclude "SoA is always faster." Reading an agent to display all attributes can force SoA to read multiple scattered memory regions. With small datasets already fitting in cache, the difference may be negligible or outweighed by managing multiple arrays.

## 5. Looking Through Bytes and Cache Lines

Take an even simpler case: each record has six 32-bit numbers, yet the loop **reads only `x` and `vx`**, and **writes `x`**.

~~~text
AoS, nominal 24 bytes per record:
  [ x | y | vx | vy | health | team ]
    ^       ^
    need    need

SoA:
  x[]  -> sequential scan
  vx[] -> sequential scan
  columns y[], vy[], health[], team[] do not participate
~~~

For `N` records, total data across six fields is about `24N` bytes, while the two source columns needed for this calculation take only `8N` bytes. That is a **1/3 useful-data ratio** of the nominal structure, **not a claim that SoA cuts RAM traffic by exactly threefold**:

- Loads/writes happen at **cache line** granularity, not always individual fields.
- Cache lines might already be present or hold data used by the next processing step.
- Writing `x` can cause extra traffic due to cache mechanisms and write-allocate.
- Hardware, compiler, alignment, cache misses, and reuse determine real traffic.

Many modern CPUs use **64-byte** cache lines, though that size is not an immutable rule across all machines. When a loop scans many large AoS records, pulling cold fields into cache can evict useful data.

### Two Forms of Locality to Remember

| Type | Meaning | Example |
| --- | --- | --- |
| **Spatial locality** | Accessed addresses are near each other | Scanning `vx[0], vx[1], vx[2]` sequentially. |
| **Temporal locality** | Accessed data is reused soon | Multiple calculation steps needing cached `x[]`. |

SoA usually aids **spatial locality along one column**. AoS can aid when many attributes of **the same record** are accessed in succession. You cannot choose a structure solely by counting fields without knowing **access order and cadence**.

### Memory Bandwidth and Operation Count

If a loop performs few arithmetic ops while reading/writing large data volumes, it may be **memory-bandwidth bound**. If a loop performs intense computation on little reused data, the limit may lie in **compute throughput**.

A suggestive metric is **arithmetic intensity**:

\[
\text{Arithmetic intensity}
= \frac{\text{number of operations}}{\text{bytes moved}}.
\]

Cutting unnecessary byte reads sometimes helps more than shaving a few additions. Still, specify "bytes moved" at which level: near-CPU cache, last-level cache, or RAM; real measured traffic can differ substantially from field-size estimates.

## 6. Hot/Cold Splitting: Not Every Field Needs Its Own Column

An intermediate choice is **hot/cold splitting**: data used frequently and together sits in one region, while rarely used data lives in a separate region.

~~~text
HotMotion:
  [x, y, vx, vy] for entities needing updates

ColdMetadata:
  id -> {displayName, description, avatarUrl, ...}

HealthData:
  health[] or {entityId, health} depending on workload
~~~

C++ example:

~~~cpp
#include <string>
#include <vector>
#include <cstdint>

struct Motion {
    float x, y, vx, vy;
};

struct IdentityAndPresentation {
    std::uint64_t id;
    std::string displayName;
};

std::vector<Motion> hotMotions;
std::vector<IdentityAndPresentation> coldDetails;
~~~

This is **not automatically a consistent data system**. If the two arrays are paired by index, you must uphold the invariant that rows correspond. If either can insert, delete, or sort independently, use **stable IDs and mappings** to avoid pairing display info with the wrong entity.

Hot/cold splitting is often useful when metadata is large or holds strings, vectors, pointers, or data with a different lifecycle from compute. Yet if the UI reads every entity's metadata every frame, "cold" may no longer be cold. Naming must follow usage numbers rather than assumptions.

## 7. AoSoA and Chunked Processing: Organizing by Element Groups

Beyond pure AoS and SoA, there is **Array of Structures of Arrays (AoSoA)** or splitting data into **blocks/chunks**. Each chunk holds several elements; fields inside the chunk are arranged as columns:

~~~text
Chunk 0 (4 entities):
  x:  [x0,  x1,  x2,  x3]
  y:  [y0,  y1,  y2,  y3]
  vx: [vx0, vx1, vx2, vx3]
  vy: [vy0, vy1, vy2, vy3]

Chunk 1 (4 entities):
  x:  [x4,  x5,  x6,  x7]
  ...
~~~

This style combines columnar access with locality for an **entity subset**. It can suit cases where:

- Systems process batches sequentially using only a few columns per batch.
- Data is grouped by **archetype** or shared component set in ECS.
- You want memory layout close to batch size, cache, or target vectorization style.
- Work must split into independent chunks across multiple workers.

**Chunk length does not automatically have to equal SIMD lane count.** Optimal size also depends on field count, bandwidth, worker scheduling, active element count, and management overhead. If the last chunk is partially full, represent **valid row count or mask**, never treating padding slots as real entities.

## 8. Complete TypeScript Example: Separating Business Data and Compute Layout

Suppose input is an array of agents validated at the boundary:

~~~typescript
type Agent = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
  health: number;
  team: number;
  displayName: string;
}>;

const agents: readonly Agent[] = [
  { id: "E-A", x: 1, y: 2, vx: 3, vy: 0,
    health: 100, team: 1, displayName: "An" },
  { id: "E-B", x: 4, y: 5, vx: -2, vy: 1,
    health: 60, team: 2, displayName: "Bình" },
  { id: "E-C", x: 7, y: 8, vx: 0, vy: -3,
    health: 80, team: 1, displayName: "Chi" }
];
~~~

At the business layer, records have full structure. In the movement loop, we only need IDs for linking and four numeric columns.

### 8.1. Defining an Explicit Internal Layout

~~~typescript
type MotionColumns = Readonly<{
  ids: readonly string[];
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

function assertConsistentMotion(c: MotionColumns): void {
  const n = c.ids.length;
  if (c.x.length !== n || c.y.length !== n ||
      c.vx.length !== n || c.vy.length !== n) {
    throw new Error("Columns do not have the same row count");
  }

  const seen = new Set<string>();
  for (let i = 0; i < n; i++) {
    if (c.ids[i] === "" || seen.has(c.ids[i])) {
      throw new Error("Empty or duplicate ID");
    }
    seen.add(c.ids[i]);
    if (![c.x[i], c.y[i], c.vx[i], c.vy[i]]
      .every(Number.isFinite)) {
      throw new Error("Non-finite motion value");
    }
  }
}
~~~

This is the **contract of the internal buffers**: equal column lengths, matching indices belonging to the same entity, unique IDs in the snapshot, and finite numeric values. `Readonly` in TypeScript only restricts property reassignment in the type checker; it **does not freeze `Float32Array` contents**. Real systems also need rules defining who owns and may mutate buffers.

### 8.2. Converting from Records to Columns

~~~typescript
function buildMotionColumns(rows: readonly Agent[]): MotionColumns {
  const ids: string[] = [];
  const x = new Float32Array(rows.length);
  const y = new Float32Array(rows.length);
  const vx = new Float32Array(rows.length);
  const vy = new Float32Array(rows.length);

  const seen = new Set<string>();
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    if (row.id === "" || seen.has(row.id)) {
      throw new Error("Empty or duplicate ID");
    }
    seen.add(row.id);

    if (![row.x, row.y, row.vx, row.vy].every(Number.isFinite)) {
      throw new Error("Non-finite input value");
    }

    ids.push(row.id);
    x[i] = row.x;
    y[i] = row.y;
    vx[i] = row.vx;
    vy[i] = row.vy;

    // Converting number to float32 can overflow or lose precision.
    if (![x[i], y[i], vx[i], vy[i]].every(Number.isFinite)) {
      throw new Error("Value exceeds float32 range");
    }
  }

  const result: MotionColumns = { ids, x, y, vx, vy };
  assertConsistentMotion(result);
  return result;
}

const columns = buildMotionColumns(agents);
console.log(Array.from(columns.x)); // [1, 4, 7]
~~~

The function extracts only the fields needed for movement computation; `health`, `team`, and `displayName` are not replicated into the hot layout.

**Precision boundary:** standard JavaScript `number` uses 64-bit floats, whereas `Float32Array` stores `float32`. Conversion can round numbers even when values are finite. Choose this layout only if the **domain contract permits float32 precision**. If double precision is required, consider `Float64Array` and re-measure.

### 8.3. Kernel Reading and Writing Only Needed Columns

~~~typescript
function integrateMotion(
  input: MotionColumns,
  dt: number
): MotionColumns {
  assertConsistentMotion(input);
  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("dt must be finite and non-negative");
  }

  const n = input.ids.length;
  const nextX = new Float32Array(n);
  const nextY = new Float32Array(n);

  for (let i = 0; i < n; i++) {
    const newX = input.x[i] + input.vx[i] * dt;
    const newY = input.y[i] + input.vy[i] * dt;
    if (!Number.isFinite(newX) || !Number.isFinite(newY)) {
      throw new Error("Non-finite motion result");
    }
    nextX[i] = newX;
    nextY[i] = newY;
    if (!Number.isFinite(nextX[i]) || !Number.isFinite(nextY[i])) {
      throw new Error("Result exceeds float32 range");
    }
  }

  // Create result snapshot: input columns remain unmodified.
  return {
    ids: [...input.ids],
    x: nextX,
    y: nextY,
    vx: new Float32Array(input.vx),
    vy: new Float32Array(input.vy)
  };
}

const next = integrateMotion(columns, 0.5);
console.log(Array.from(next.x)); // [2.5, 3, 7]
console.log(Array.from(next.y)); // [2, 5.5, 6.5]
console.log(Array.from(columns.x)); // [1, 4, 7], input unchanged
~~~

This example intentionally allocates copies for testability and to avoid publishing half-updated state. In high-throughput games or pipelines, allocating full columns every frame can be costly; there you can update **in place** on exclusively owned buffers or use **double-buffering** with clear version-swap rules.

The TypeScript loop is only a **candidate with a clean access pattern**. Using `Float32Array` and SoA does not guarantee the JavaScript engine emits SIMD; check via benchmarking/profiling on the real runtime.

### 8.4. Mapping Back to Records and Protecting Identity

Results join back to business metadata by **ID**, never assuming any two lists forever share the same order:

~~~typescript
function projectUpdatedAgents(
  originals: readonly Agent[],
  motion: MotionColumns
): readonly Agent[] {
  assertConsistentMotion(motion);

  const byId = new Map<string, number>();
  motion.ids.forEach((id, index) => byId.set(id, index));
  const seen = new Set<string>();

  const result = originals.map(agent => {
    if (seen.has(agent.id)) throw new Error("Duplicate source ID");
    seen.add(agent.id);

    const row = byId.get(agent.id);
    if (row === undefined) {
      throw new Error("Missing motion for " + agent.id);
    }
    return {
      ...agent,
      x: motion.x[row],
      y: motion.y[row],
      vx: motion.vx[row],
      vy: motion.vy[row]
    };
  });

  if (seen.size !== motion.ids.length) {
    throw new Error("Motion contains rows absent from source");
  }
  return result;
}

const updatedAgents = projectUpdatedAgents(agents, next);
console.log(updatedAgents[0].id, updatedAgents[0].x);
// "E-A", 2.5
~~~

Mapping by ID prevents bugs when a processing step reorders columns for computational convenience. To join by position for high speed, you need a stronger contract: **all columns and related metadata move under the exact same permutation, never modified independently**.

## 9. Do Not Force One Layout on Every Loop

Revisit the access matrix:

| Loop | Potentially Fitting Layout | What to Measure |
| --- | --- | --- |
| Movement every frame | Contiguous `x, y, vx, vy` columns; or SoA chunks | Update throughput, bandwidth, snapshot cost. |
| Collision | `x, y, radius` close together; plus spatial partitioning | Pair-filtering cost, random accesses, cache misses. |
| Render | `x, y, color` in render batches | Data packing / resource lookup cost. |
| Scoreboard update | Records or `displayName, health, team` projection | Query count, allocations, UI latency. |
| Lookup entity by ID | `ID -> index` table or another lookup structure | Random access latency and index maintenance cost. |
| Persist data | Stable schema for storage/serialization | Serialization cost, compatibility, transactions. |

A solid design can have **one controlled source of truth** and multiple derived *projections* serving different steps. Yet every projection must answer:

- What version does it snapshot?
- Who updates it, when, and in what order?
- Is it ever allowed to act as a reverse write source?
- If stale, does it affect business decisions?

**Do not duplicate all state merely to avoid one lookup** if keeping copies consistent costs more than the benefit. "Read only the needed fields" is a principle for choosing layouts, not an excuse to spawn endless copies.

## 10. Selection Ratio Changes the Choice

Not every loop scans all `N` elements. Suppose we process entities where `health > 0`.

**Case A — most entities are alive:** scanning `health[]` to build a mask and processing multiple values across hot columns can work well. Sequential access supports prefetching and vectorization.

**Case B — only 1% are alive:** scanning all motion columns for 100% of elements can be wasteful. You can maintain a list of **active indices**, or compact target entities into a dense batch:

~~~text
All IDs:        [E0, E1, E2, E3, E4, E5, ...]
Health mask:    [ 1,  0,  0,  1,  0,  0, ...]
Active indices: [ 0,          3,         ...]
~~~

Each approach brings trade-offs:

- **Iterate selective indices:** fewer elements, yet `x[index]`/`vx[index]` accesses scatter, causing gather/cache misses.
- **Compact into a dense batch:** boosts locality of subsequent kernels, yet requires copying/reordering data and mapping results back.
- **Sequential masked scan:** simple and sometimes faster when many elements pass, despite extra work on unselected items.

**No 1%, 10%, or 50% threshold holds for every system.** Effectiveness depends on density, positions of selected elements, per-element work, and cost of building active lists. Measure on real data.

## 11. Data Read Together Should Be Considered Together

The key is not merely "one array per field," but **grouping fields by simultaneous usage patterns**.

Example with three loops:

~~~text
Physics:   read x, y, vx, vy; write x, y
Damage:    read health, armor; write health
UI:        read displayName, health, team
~~~

One design can split:

~~~text
MotionChunk: x[], y[], vx[], vy[]
CombatChunk: health[], armor[]
Presentation: id -> {displayName, team}
~~~

Yet if a hot loop frequently reads `health` and `armor` of **the same entity**, a two-field AoS can also make sense. SoA and AoS can **work together by component group**, not as mutually exclusive camps.

### Adding a "Cold" Field into a Hot Struct

If `Motion` initially holds `x, y, vx, vy` and later adds `displayName` or an image path, the movement loop does not need them. Depending on language and runtime, enlarging the struct or adding reference fields can:

1. Fit fewer elements on the same cache line.
2. Increase bytes pulled into cache during scans.
3. Increase bytes copied when arrays grow.
4. Trigger more indirection if processing touches separately allocated objects.

Important takeaway: **the business model can evolve without forcing the hot layout to bloat with it**. An adapter projecting data into a layout tailored to the kernel decouples the two concerns.

## 12. SIMD: Layout Helps, Never Replaces Algorithms

SIMD (*Single Instruction, Multiple Data*) applies the same operation to multiple data elements. A loop like:

~~~text
for i = 0..N-1:
    x[i] = x[i] + vx[i] * dt
~~~

is a **good candidate** because work is uniform and numeric columns are accessed sequentially. Still, distinguish:

- SoA **facilitates** vector loads and lane operations; it does not guarantee compiler/JIT vectorization.
- Loops with **loop-carried dependencies** or side-effecting calls can be hard to vectorize.
- **Unaligned** data, partial vector tails, input/output aliasing, and masked accesses must be handled properly.
- If a problem demands strict floating-point reproducibility, changing addition order in vector reductions can alter rounding results.
- If data is RAM-bandwidth bound, adding SIMD lanes may not produce proportional speedups.

Therefore, a sound strategy **separates decoding/validation from arithmetic kernels**, supplies contract-compliant buffers, and measures with tools on the real platform.

### Why Does Batching Help Even Without SIMD?

Batching helps by:

1. Cutting overhead of small function calls or per-element dispatch.
2. Keeping a dataset in cache long enough for multiple steps to reuse it.
3. Consolidating validation/normalization at one boundary so kernels stay simple.
4. Allowing independent chunks to be split across workers when write ownership is clear.

Yet larger batches are not automatically better: temporary memory, time-to-first-result latency, and cache utilization also shift.

## 13. ECS and Correctness When Components Move

In an **Entity Component System**, a system typically iterates entities having a specific set of components. For instance, `MovementSystem` needs only `Position` and `Velocity`; `CombatSystem` needs `Health` and `Armor`.

~~~mermaid
flowchart LR
    E["Entity IDs + Components"] --> M["Movement batch: Position / Velocity"]
    E --> C["Combat batch: Health / Armor"]
    E --> U["UI projection: name / health / team"]
    M --> O["Movement state"]
    C --> D["Combat state"]
    O --> P["Sync / publish snapshot"]
    D --> P
    P --> U
~~~

The diagram illustrates views over an entity set; it does not mean systems may freely mutate copies independently without coordination.

Mandatory principles:

- **Entity ID** is not identical to row `i` of a chunk.
- When deleting via **swap-remove**, the last element moves into the vacated slot; all columns of the same entity must move in lockstep.
- When reclassifying an entity into another archetype/chunk, attached components must map and preserve lifecycles properly.
- **Generational handles** help detect reused old slots, yet still require a mapping to current data rows.
- If two systems write the same component, establish ordering, ownership, or synchronization; SoA does not automatically create thread safety.

**The DOP advantage** is explicit contracts: each system reads/writes only the components it declares, making dependencies, scheduling, and access optimization easier to control.

## 14. Update Conditions: Layout Maintenance Cost Is Part of the Workload

A layout tuned for reads can be expensive to insert into, delete from, or regroup.

| Operation | Contiguous AoS | Contiguous SoA / Chunk |
| --- | --- | --- |
| Add a record | Append one struct; may grow/reallocate | Append across all columns; keep identical row count. |
| Order-preserving delete | Shift trailing structs | Shift trailing columns in lockstep. |
| Swap-remove | Move last struct into gap | Move all related fields of last row; update ID mapping. |
| Sort by one field | Permute entire structs | Apply **the same permutation** to all related columns. |
| Add a new field | Change struct, potentially altering size and layout | Add a column, potentially leaving other columns untouched. |
| Quick lookup of one entity | Look up ID → index then read struct | Look up ID → row then read needed columns. |

SoA example before and after removing `E-B` via swap-remove:

~~~text
Before:
 id: [E-A, E-B, E-C]
 x:  [  1,   4,   7]
 vx: [  3,  -2,   0]

Delete E-B, move E-C to slot 1:
 id: [E-A, E-C]
 x:  [  1,   7]
 vx: [  3,   0]
~~~

Editing only `id` and `x` while forgetting `vx` makes the loop apply E-B's velocity to E-C — a bug that **does not necessarily throw an exception**. Therefore, encapsulate structural changes as a column-set function/transaction, never letting callers `splice` a single column in isolation.

### Snapshots and Memory Ownership

If a compute loop scans `x[]` and `vx[]` while another worker re-sorts `x[]`, results mix rows across entities. Options include:

- **Separate structural-update phase:** buffer changes and apply at a sync point.
- **Double buffering:** one buffer for reading, one for writing and publishing once complete.
- **Copy-on-write / versioned snapshots:** keep stable snapshots for readers.
- **Exclusive chunk ownership:** only one worker writes a chunk per phase; publish across clear boundaries.

Each strategy has memory/latency costs. **Contiguous access cannot compensate for violating write-ownership invariants.**

## 15. Missing Fields, Nulls, and Not-Applicable States

Suppose there is a `temperature[]` column, yet some entities lack a sensor. Using `0` to mean both "real 0 degrees" and "no reading" destroys data meaning.

One option is pairing a value column with a **validity bitmap**:

~~~text
temperature: [  0,  18,   0,  32 ]
valid:       [  1,   1,   0,   1 ]

Row 0: real measurement equal to 0
Row 2: no measurement
~~~

Distinctions to preserve:

- **Missing value:** no measurement exists, never treated as 0.
- **NaN value:** a special floating-point value, not automatically meaning "missing" unless specified by contract.
- **Not applicable:** a distinct domain state, not necessarily identical to unknown data.
- **Default value:** applied only at boundaries with explicit rules.

When vectorizing with masks, systems can skip invalid lanes or substitute a neutral element for a specific operation. Yet neutral choices must **preserve aggregation meaning**: for an average, you need both the sum and the count of valid elements; you cannot substitute 0 and divide by total row count when values are missing.

For **very sparse** data, storing dense columns can waste memory. Consider sparse representations, lists of IDs possessing that component, or archetype-grouped chunks. That brings mapping and indirection costs; decide from actual data density.

## 16. From Application Memory to External Data Design

Do not force **transport APIs** or **long-term storage schemas** to copy CPU-optimized internal layouts verbatim.

For instance, an HTTP API may receive:

~~~json
[
  { "id": "E-A", "x": 1, "vx": 3 },
  { "id": "E-B", "x": 4, "vx": -2 }
]
~~~

Internally, the app can convert this to:

~~~text
 ids: [E-A, E-B]
 x:   [1,   4]
 vx:  [3,  -2]
~~~

Both representations serve different concerns:

- **Wire/domain:** clear contracts, easy evolution, transport, validation, and ID correlation.
- **Internal layout:** tuned for read/write loops, changeable when workloads or hardware change.

Similarly in analytics databases, **columnar storage** helps queries read only needed columns, whereas **row-oriented storage** suits transactions touching many columns of the same row. Yet **database storage formats and an in-RAM loop layout live at different layers**; compression, caching, and transactional workloads create different trade-offs.

## 17. Measure Performance Before Concluding

A good comparison must answer: "Does the new layout improve **execution time of real work** while returning identical correct results?"

### Suggested Process

1. **Define the workload:** e.g., update 500,000 entities per frame, reading/writing only `x,y,vx,vy`.
2. **Create representative data:** matching scale, active density, add/delete pattern, and access distribution.
3. **Pick an easily verified reference:** simple AoS or pure record-based functions.
4. **Define metrics:** p50/p95 time, throughput, allocations, peak memory, cache misses, structural-update cost, and bytes transferred.
5. **Build the candidate:** SoA, hot/cold, or chunks, preserving the exact calculation and precision contract.
6. **Measure parts and whole:** kernel alone, layout/mapping build cost, convert/output cost, and full pipeline.
7. **Repeat under identical conditions:** matching compiler/runtime, CPU, data size, initialization, and execution conditions.

### A Benchmark Table to Fill with Real Data

| Metric | AoS | SoA / Chunk | Meaning |
| --- | --- | --- | --- |
| Entity count | Same N | Same N | Ensures equal load. |
| Fields actually used | `x,y,vx,vy` | `x,y,vx,vy` | Ensures equivalent computation. |
| Kernel time | Real measurement | Real measurement | Pure scan/compute capability. |
| Layout conversion time | Measure | Measure | Never omit adapter cost. |
| Peak memory | Measure | Measure | Copies, chunks, and ID tables. |
| Add/remove/sort cost | Measure | Measure | Read vs. update trade-off. |
| Output difference | Reference baseline | Within contract | Never silently trade accuracy. |
| Cache misses / bandwidth | If tools support | If tools support | Tests locality hypothesis. |

**Do not fill in "SoA is 3x faster" purely from nominal byte ratios.** If only 15% of application time sits in the optimized kernel, overall program speedup can be modest even if the kernel speeds up markedly.

### Benchmark Pitfalls

- Measuring inputs of a few dozen elements that fit in cache, then extrapolating to millions.
- Measuring only the kernel while skipping per-request column creation costs.
- Using `Float32Array` for SoA while using 64-bit numbers for AoS, pretending both share the same contract.
- Leaving computed results unused so the compiler eliminates the work.
- Omitting `ID -> row` update costs after deletions/sorts.
- Failing to check results with `NaN`, boundary values, tails, masks, or sparse data.
- Comparing under unstable load without recording CPU, memory, and platform variance.

## 18. Important Invariants and Tests

Every layout conversion should have data-correctness tests, not just speed tests.

| Invariant | Check |
| --- | --- |
| **Column lengths** | All columns in a batch have the same logical row count. |
| **Preserved identity** | Each ID in a snapshot appears exactly once. |
| **Synchronized columns** | `x[i]`, `vx[i]` belong to the same ID at position `i`. |
| **No data loss on permutation** | ID sets before and after match; every field travels with its ID. |
| **No stale references** | When indexes move, `ID -> index` updates or rebuilds. |
| **Correct numeric types** | Conversion from `number` to float32/float64 follows the precision contract. |
| **Missing/null meaning kept** | Masks, valid counts, and null policies are explicit. |
| **Owned mutation** | Readers never observe columns mid-update. |
| **Scoped output** | Projections match IDs; no duplicated or dropped entities. |

A quick check on the TypeScript example:

~~~typescript
const inputColumns = buildMotionColumns(agents);
const outputColumns = integrateMotion(inputColumns, 0.5);
const reconstructed = projectUpdatedAgents(agents, outputColumns);

console.assert(reconstructed.length === agents.length);
console.assert(reconstructed[0].id === "E-A");
console.assert(reconstructed[0].x === 2.5);
console.assert(reconstructed[1].id === "E-B");
console.assert(reconstructed[1].x === 3);
console.assert(reconstructed[2].x === 7);
console.assert(agents[0].x === 1); // original remains untouched
~~~

For floats that are not exactly representable, replace strict equality checks with published error tolerances. The demo uses simple numbers for readability.

### Checking When Sorting or Filtering a Batch

Generate a permutation `p`, apply **the same `p` to every column**, and rebuild `ID -> row`. If `id` and `x` are sorted by two separate criteria, the system can silently mismatch rows. Likewise, when filtering out an entity, filter all related columns with **the same mask** or rebuild ID mappings cleanly.

## 19. Mistakes to Avoid

| Mistake | Why Dangerous | Solution |
| --- | --- | --- |
| Choosing SoA just because you heard it's fast | Can slow per-record queries and raise update cost | Start from read/write field matrix and profiling. |
| Reading every field in a loop just because the object is there | Expands working set and cache traffic | Hot/cold split or minimal projections. |
| Equating JavaScript objects with C++ `struct`s | Both runtimes offer different physical guarantees | Specify container types and target engine. |
| Sorting one column while forgetting others | Mixes attributes across entities | Apply the same permutation/transaction at batch level. |
| Using array index as a durable ID | Delete/sort makes indexes point to wrong entities | Use stable IDs and map to current row. |
| Switching to `Float32Array` without evaluating error | Can alter domain values and math | State type/precision and validate conversions. |
| Using 0 for missing data | Confuses a real 0 reading with missing data | Keep validity masks or appropriate representations. |
| Expecting every SoA loop to use SIMD | Depends on compiler, aliasing, branches, and ISA | Inspect compiler/profiling reports or benchmark. |
| Measuring only addition without layout conversion cost | Can optimize locally while slowing the app | Measure end-to-end on real data. |
| Letting two workers mutate shared columns while scanning | Race conditions and skewed rows | Partition write rights, snapshot, or synchronize. |

## 20. Applied Exercises

### Exercise 1 — Identify Hot Fields

A system has records `Player(id, x, y, vx, vy, health, name, avatarUrl)`. Each frame updates movement for 200,000 simulated players; each second opens profile panels for only a few hundred players.

**Question:** Which fields belong in the layout for the movement loop? Must `name` and `avatarUrl` be pulled into the batch?

*Hint:* The movement loop needs `x, y, vx, vy`. Names and URLs are unneeded in the kernel; consider hot/cold splitting or metadata projection by ID. Still maintain an ID-preservation policy when rows move.

### Exercise 2 — Compute Nominal Data

A `struct` has six `float32` numbers. A kernel reads only two fields and writes back one of those two. Ignoring padding and cache details, how many bytes do the six fields occupy per record? How many bytes do the two source fields occupy?

**Answer:** Six fields × 4 = **24 bytes**; two source fields × 4 = **8 bytes**. The 8/24 ratio is not a measurement of real RAM saved by switching to SoA, and writing the updated value creates additional traffic.

### Exercise 3 — Selective Elements

Only 2% of one million entities are active. Why can scanning all columns every frame be wasteful? Is iterating an array of active indexes guaranteed faster?

*Hint:* You scan 98% inactive entities unnecessarily, yet active indices cause scattered accesses and cache misses. A dense compacted batch can help if the kernel is heavy enough to amortize compact/merge cost. Measure the options.

### Exercise 4 — Layout with Multiple Queries

A physics loop reads `x,y,vx,vy`; a render loop reads `x,y,color`; a scoreboard reads `name,health,team`. Propose a layout plan and state synchronization costs.

*Hint:* Keep hot motion columns, a batched render projection, and UI metadata. Avoid duplicating state unnecessarily; if multiple projections share positions, specify source of truth, version, and refresh timing.

### Exercise 5 — Post-Delete Bug

Three columns `id, x, vx` are `[A,B,C]`, `[1,4,7]`, `[3,-2,0]` respectively. Delete B via swap-remove. Write the correct result and show what the `ID -> row` table must look like.

**Answer:**

~~~text
id: [A, C]
x:  [1, 7]
vx: [3, 0]
index: A -> 0, C -> 1
~~~

You cannot delete only from `id`; every field of C must move together to index 1.

### Exercise 6 — Changing Numeric Types

An application managing exact monetary amounts uses minor-unit integers and must sum without losing a single unit. Should you automatically convert everything to `Float32Array` just for easier SIMD?

*Hint:* No. Preserve monetary precision contracts. `float32` cannot represent every large integer exactly; optimization must never alter data meaning. Consider integer/decimal types or different algorithms, then measure.

### Exercise 7 — Distinguish Benchmarks

A microbenchmark shows the SoA kernel is faster, yet an API serving requests of 40 records slows down when using SoA. Offer two hypotheses.

*Hint:* Allocating typed arrays, validating, copying, and mapping back outweigh small-scale gains; or the 40 records already sit in cache so the original loop was never bandwidth-bound. Measure kernel, conversion, and whole request separately.

## 21. Summary

- **Start from fields actually read/written in real loops**, their frequency, and access patterns; never start from design-pattern names.
- **AoS** is handy when many attributes of one record are needed; **SoA** can trim untouched data when scanning a few columns; **AoSoA/chunks** offer a useful middle ground for certain workloads.
- **Hot/cold splitting** keeps hot fields near computation so rarely used metadata stays out of the working set; still maintain ID relationships and consistency contracts.
- **Caches, bandwidth, selectivity, update frequency, and layout-conversion costs** decide real performance. Nominal byte ratios are not proven speedup factors.
- **ECS, batching, and SIMD** benefit from well-suited layouts, yet do not replace type checks, precision contracts, masks, write ownership, or column consistency.
- **Logical contracts must remain independent of physical layout.** Converting between domain records and internal column sets is fine as long as transforms preserve IDs, field semantics, precision, and lifecycles.
- **Choose by measurements:** write a locality hypothesis, test correctness, measure both kernel and end-to-end, and keep only optimizations proven beneficial in the real environment.

**Closing question:** Looking at your system's most critical loop, can you **underline the exact fields read and written, explain why they belong together or in separate memory regions, and present real measurements proving that choice is right**?
