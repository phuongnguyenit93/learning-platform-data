# Decoupling Long-Term Storage Formats from Internal Layout Details

A simulation program may store entity positions, velocities, and health in contiguous arrays for fast updates. After an optimization pass, developers migrate from an **Array of Structures (AoS)** to **Structure of Arrays (SoA)** columns, and then to **Entity–Component–System (ECS)** chunks. If state files are written by dumping raw RAM bytes directly, every layout tweak or compiler change can break loading of previously saved data.

The solution is not forbidding in-memory layout changes. The solution is creating a **clean boundary between the durable data contract and the layout serving current processing**. Storage formats should describe *state semantics*: an entity has a stable ID, position in meters, velocity in meters/second, and valid health. Internal layout can freely adapt for cache efficiency, SIMD, batching, ownership, ECS, or implementation technology.

This lesson belongs to the **Serialization** chapter, **DATA_ORIENTED_PROGRAMMING** module. The module's approach starts from data contracts and transformations, reduces hard-to-control mutable state, and selects memory layouts, locality, and processing models accordingly. Here, the goal is **enabling internal optimization without corrupting long-lived saved data**, and evolving storage schemas without forcing every algorithm to rewrite alongside them.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **wire/storage schemas**, **domain models**, and **runtime memory layouts**.
2. Explain why raw object graphs, pointers, row indexes, or ECS chunk layouts must never go directly into long-term save files.
3. Design schemas with **stable IDs, units, numeric types, missing/null rules, constraints, and versions**.
4. Implement **decode → validate → domain/runtime** and **runtime → projection → encode** adapters.
5. Transition between **AoS, SoA, and ECS** without altering the meaning of saved data.
6. Explain **schema evolution**, reading legacy files, migrations, version negotiation, and limits of fallback defaults.
7. Identify issues involving endianness, alignment, precision, timestamps, checksums, atomicity, snapshots, and event logs.
8. Test round-trips, golden fixtures, version compatibility, ordering, IDs, numeric bounds, and corrupted data.
9. Measure representation-conversion costs, copied bytes, and peak memory before selecting a serialization approach.

## 2. Three Data Models Not to Merge into One

| Layer | Question to Answer | Example |
| --- | --- | --- |
| **Storage / exchange format (wire format)** | Years from now, how must another program interpret this data? | `schemaVersion`, `entityId`, `positionMeters`, `healthPoints`. |
| **Domain model** | What are valid values and business rules? | Non-empty entity ID; finite position; health in valid range. |
| **Internal layout (runtime layout)** | Where should the CPU and system place data for current processing? | `Float64Array`, sparse set, archetype chunk, hash map, object array. |

All three layers may look similar in tiny programs, yet **they must never be coupled under the assumption that field names, row order, or RAM bytes will never change**.

~~~mermaid
flowchart LR
    A["File / network: versioned schema"] --> B["Decode and validate"]
    B --> C["Contract-backed domain values"]
    C --> D["Adapter to runtime layout"]
    D --> E["AoS, SoA, or ECS"]
    E --> F["Meaning-based projection"]
    F --> G["Encode stable schema"]
    G --> H["Durable storage / transmit"]
~~~

**Key boundary:** the program never reads a row from a save file expecting “`positionX` sits at byte offset 24 inside chunk 3.” Instead, adapters read meaningful fields, validate them, and populate whatever layout the current software version uses.

## 3. A Fragile Design: Saving Raw In-RAM Layout Directly

Imagine version 1 used:

~~~text
row 0 = {id: A, x: 1, y: 2, vx: 0.5, vy: 0}
row 1 = {id: B, x: 8, y: 1, vx: 0,   vy: 1}
~~~

Later version 2 switches to SoA:

~~~text
entityIds = [A, B]
x         = [1, 8]
y         = [2, 1]
vx        = [0.5, 0]
vy        = [0, 1]
~~~

An ECS system can further migrate A and B across different archetypes as `Velocity` or `Collider` components are added or removed. **Domain data stays intact, yet RAM placement and structure change completely.**

Writing files based on current physical memory layout means:

- Files may depend on field order, padding, alignment, and pointer widths.
- A saved `rowIndex=1` can point to a different entity after sorting, compaction, or swap-remove.
- In ECS, internal entity handles expire when slots are reused.
- Switching between `float32` and `float64` alters byte sizes and precision.
- Newer runtimes cannot restore old object/allocator pointers.
- Sharing files across CPU architectures or languages becomes hard or unsafe.

**Not every binary dump is wrong.** Memory-mapped arrays or raw snapshots work when the format is **specified as an independent protocol** covering version, byte order, alignment, encoding, lifetime, and validation. What to avoid is **treating the incidental layout of today's program as the default storage contract**.

## 4. Recommended Boundary Diagram

~~~mermaid
flowchart TD
    A["Untrusted input: JSON / binary / database"] --> B["Check size + schema version"]
    B --> C["Parse, check types, units, IDs"]
    C --> D["Domain snapshot / command"]
    D --> E["Build runtime layout"]
    E --> F["Hot loop: SoA / ECS / SIMD"]
    F --> G["Capture consistent snapshot"]
    G --> H["Build durable projection"]
    H --> I["Encode + integrity metadata"]
    I --> J["Atomic publish / durable storage"]
~~~

The `runtime layout` layer is free to optimize:

- Converting `List<Agent>` into numeric columns.
- Sorting rows by spatial region or system capability.
- Using `float32` where error tolerances are published.
- Using generation-tagged entity handles.
- Sharding data across chunks and workers.

The `durable projection` layer stays stable in **meaning**: which entities, which IDs, which fields, which units, which version, and which recovery rules.

## 5. Designing a Semantics-Based Durable Schema

Example version 1 simulation snapshot:

~~~json
{
  "schemaVersion": 1,
  "distanceUnit": "m",
  "velocityUnit": "m/s",
  "entities": [
    {
      "id": "actor-2",
      "position": { "x": 1.5, "y": 0 },
      "velocity": { "vx": 0.5, "vy": 0 },
      "health": 100
    },
    {
      "id": "actor-1",
      "position": { "x": 8, "y": 4 },
      "velocity": { "vx": 0, "vy": -1 },
      "health": 75
    }
  ]
}
~~~

This contract intentionally **omits**:

- Row indexes, pointers, offsets, capacities, or memory addresses.
- Internal Java/TypeScript class names.
- Current archetype/chunk order or ECS slot indexes.
- Internal caches, lookup indexes, and rebuildable secondary views.
- Compiler flags, struct layouts, or cache-line sizes.

The schema holds **values needed to reconstruct meaningful state**, not every structure helping the current version run fast.

### 5.1. Stable Identifiers

`id` is **logical identity**, e.g., `"actor-2"`. Never assume the entity at row 2 remains at row 2 after sorting or chunk migration.

If the system needs persistent IDs across sessions, specify:

- Uniqueness scope: per world, per tenant, or global.
- Reuse vs. non-reuse rules.
- Format: string/UUID/safe-range unsigned integer.
- How deleted or unloaded entity references behave.
- Relationship between persistent IDs and runtime handles assigned on load.

### 5.2. Units Are Part of the Contract

Coordinate `x=8` lacks full meaning unless you know whether it means **meters, centimeters, pixels, or custom world units**. Velocity `vx=3` likewise needs time units.

Changing unit systems without versioning/migration can leave **files still parsing cleanly while simulation state breaks badly**.

### 5.3. Types and Value Ranges

In this example:

- `position.x/y` and `velocity.vx/vy` are finite floating-point numbers.
- `health` is an integer in `0–65535`.
- `id` is a non-empty string with character/length rules, unique within a snapshot.
- Every entity in V1 has both `position` and `velocity` per contract.
- `schemaVersion` must match a version supported by the decoder.

**Never equate “syntactically valid JSON file” with “valid domain data.”** Parsing finishes only syntax decoding; validation still verifies semantics.

## 6. Absent Data, `null`, Defaults, and Unknown Data

A classic long-term schema trap is conflating distinct states:

| State | Possible Meaning | What Never to Do Automatically |
| --- | --- | --- |
| Missing field | Old file lacked field, or schema permits omission. | Default automatically to 0. |
| `null` | Value “unknown,” “not applicable,” or “cleared,” per contract. | Conflate automatically with missing. |
| Value `0` | Real measurement 0 or status code 0. | Use as sentinel when 0 is valid. |
| Empty string | User cleared a name, or corrupted data. | Assume it matches missing. |
| Unrecognized enum | Newer writer, bad data, or plugin extension. | Guess an arbitrary default variant. |

For instance, a new version adding `displayName` may emit:

~~~json
{ "displayName": null }
~~~

meaning **“no display name recorded.”** When migrating old files, assigning `null` is a defensible rule. Inventing `"Unknown"` as if it were the entity's real name corrupts saves and syncs with authoritative sources.

**Defaults apply only when defined in the schema or migration policy**, never to silence validation failures.

## 7. From V1 Schema to SoA: Complete TypeScript Code

The example below uses modern TypeScript. You can combine the `typescript` snippets across Sections 7–10 sequentially into `serialization-demo.ts`. This illustrates an adapter with **boundary validation**; it is not a complete defensive JSON parser for hostile inputs, which also needs byte/depth/time caps at the I/O layer.

### 7.1. Data Contract and Internal Layout

~~~typescript
type Vec2 = Readonly<{ x: number; y: number }>;
type Velocity2 = Readonly<{ vx: number; vy: number }>;

type WireEntityV1 = Readonly<{
  id: string;
  position: Vec2;
  velocity: Velocity2;
  health: number;
}>;

type WireSnapshotV1 = Readonly<{
  schemaVersion: 1;
  distanceUnit: "m";
  velocityUnit: "m/s";
  entities: readonly WireEntityV1[];
}>;

// Runtime layout: columns indexed synchronously.
type WorldColumns = Readonly<{
  ids: readonly string[];
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
  health: Uint16Array;
}>;

const MAX_ENTITIES = 100_000; // Illustrative snapshot bound.
const ID_PATTERN = /^[A-Za-z0-9_-]{1,64}$/;
~~~

**Why `Float64Array`?** JavaScript `number` is binary64, and the example prioritizes numeric equivalence with JSON. Switching to `Float32Array` rounds certain values and requires an explicit error-tolerance contract.

**Why `Uint16Array` for `health`?** The V1 valid range is integers 0–65535. The decoder must check bounds **before writing into the typed array**, because narrowing integer assignment silently wraps out-of-range values.

### 7.2. Untrusted-Input Validation Helpers

~~~typescript
function asRecord(
  value: unknown,
  path: string
): Record<string, unknown> {
  if (typeof value !== "object" ||
      value === null ||
      Array.isArray(value)) {
    throw new Error(path + " must be an object");
  }
  return value as Record<string, unknown>;
}

function asFinite(
  value: unknown,
  path: string
): number {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(path + " must be a finite number");
  }
  // Normalize negative zero per V1 contract.
  return Object.is(value, -0) ? 0 : value;
}

function asHealth(value: unknown): number {
  if (typeof value !== "number" ||
      !Number.isInteger(value) ||
      value < 0 || value > 65535) {
    throw new Error("health must be an integer 0..65535");
  }
  return value;
}

function asId(value: unknown): string {
  if (typeof value !== "string" || !ID_PATTERN.test(value)) {
    throw new Error("entity ID does not match V1 format");
  }
  return value;
}
~~~

This uses fixed keys and never merges JSON into prototypes or config objects via `Object.assign`. Still, production systems need **quotas on input bytes, element counts, nesting depth, and parse time** before large allocations.

### 7.3. Decoder: Parse, Validate, and Populate Columns

~~~typescript
function decodeV1(jsonText: string): WorldColumns {
  // Byte limits must be enforced at input reading layer
  // before loading full file/response into this string.
  const raw: unknown = JSON.parse(jsonText);
  const root = asRecord(raw, "root");

  if (root.schemaVersion !== 1 ||
      root.distanceUnit !== "m" ||
      root.velocityUnit !== "m/s") {
    throw new Error("Unsupported schema/units");
  }
  if (!Array.isArray(root.entities) ||
      root.entities.length > MAX_ENTITIES) {
    throw new Error("Invalid or oversized entities list");
  }

  const count = root.entities.length;
  const ids: string[] = [];
  const x = new Float64Array(count);
  const y = new Float64Array(count);
  const vx = new Float64Array(count);
  const vy = new Float64Array(count);
  const health = new Uint16Array(count);
  const seen = new Set<string>();

  for (let i = 0; i < count; i++) {
    const row = asRecord(root.entities[i], "entities[" + i + "]");
    const id = asId(row.id);
    if (seen.has(id)) {
      throw new Error("Duplicate entity ID: " + id);
    }
    seen.add(id);

    const p = asRecord(row.position, "position");
    const v = asRecord(row.velocity, "velocity");
    ids.push(id);
    x[i] = asFinite(p.x, "position.x");
    y[i] = asFinite(p.y, "position.y");
    vx[i] = asFinite(v.vx, "velocity.vx");
    vy[i] = asFinite(v.vy, "velocity.vy");
    health[i] = asHealth(row.health);
  }

  return { ids, x, y, vx, vy, health };
}
~~~

Here `decodeV1` **intentionally ignores JSON property order** and reads by field name. It rejects missing or mistyped required fields. Extra fields are ignored; production policies may **reject unknown fields** instead, decided consistently per compatibility contract.

`MAX_ENTITIES` avoids allocating hundreds of millions of rows from forged counts. **It is not a complete byte cap**: 100,000 entities could carry giant strings or deeply nested extra fields; gateways/parsers need additional caps.

### 7.4. Column Invariants

~~~typescript
function validateWorld(world: WorldColumns): void {
  const n = world.ids.length;
  if (!Array.isArray(world.ids) || n > MAX_ENTITIES ||
      !(world.x instanceof Float64Array) ||
      !(world.y instanceof Float64Array) ||
      !(world.vx instanceof Float64Array) ||
      !(world.vy instanceof Float64Array) ||
      !(world.health instanceof Uint16Array) ||
      world.x.length !== n || world.y.length !== n ||
      world.vx.length !== n || world.vy.length !== n ||
      world.health.length !== n) {
    throw new Error("Invalid column layout");
  }

  const seen = new Set<string>();
  for (let i = 0; i < n; i++) {
    const id = asId(world.ids[i]);
    if (seen.has(id)) throw new Error("Duplicate ID: " + id);
    seen.add(id);
    asFinite(world.x[i], "x");
    asFinite(world.y[i], "y");
    asFinite(world.vx[i], "vx");
    asFinite(world.vy[i], "vy");
    asHealth(world.health[i]);
  }
}
~~~

A real ECS system may also track `entityId → (chunk,row)`, generation handles, and optional columns. **Those details are not required on V1 wire**, yet internal adapters must keep columns synchronized during sorts, swap-removes, and archetype migrations.

## 8. Encoder: Reconstructing Semantics, Not Copying Addresses

To save a snapshot, traverse internal columns, build a **durable projection** with meaningful fields, and encode. Here, output is sorted by ID so results remain stable regardless of runtime row ordering.

~~~typescript
function normalizedZero(value: number): number {
  return Object.is(value, -0) ? 0 : value;
}

function encodeV1(world: WorldColumns): string {
  validateWorld(world);

  const rows: WireEntityV1[] = world.ids.map((id, i) => ({
    id,
    position: {
      x: normalizedZero(world.x[i]),
      y: normalizedZero(world.y[i])
    },
    velocity: {
      vx: normalizedZero(world.vx[i]),
      vy: normalizedZero(world.vy[i])
    },
    health: world.health[i]
  }));

  // Canonical order via UTF-16 code-unit string comparison,
  // independent of runtime physical row position.
  rows.sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);

  const wire: WireSnapshotV1 = {
    schemaVersion: 1,
    distanceUnit: "m",
    velocityUnit: "m/s",
    entities: rows
  };
  return JSON.stringify(wire);
}
~~~

**What stays stable:** IDs and meaningful fields. Output does not change merely because runtime sorted entities, switched chunks, or rebuilt an ID → row table.

**What to note:** `-0` normalizes to `0` since the domain treats them identically. If signed zero, `NaN`, `NaN` payloads, or exact float bit patterns carry meaning, JSON and this normalization **do not satisfy the contract**; pick an appropriate format and encoder.

### Why Not Save `capacity`?

When typed arrays pre-allocate spare capacity, internal storage has `liveCount !== capacity`. Save files should persist only **genuinely live** entities in the snapshot. Allocator slack, empty slots, and temporary indexes rebuild on load.

In this example, array sizes **equal entity count**, leaving no spare capacity. Production implementations may need to filter live rows and ensure no orphaned components enter projections.

## 9. Testing Round-Trips and ID Invariants

Using the following fixture:

~~~typescript
const initialV1 = JSON.stringify({
  schemaVersion: 1,
  distanceUnit: "m",
  velocityUnit: "m/s",
  entities: [
    {
      id: "actor-2",
      position: { x: 1.5, y: 0 },
      velocity: { vx: 0.5, vy: 0 },
      health: 100
    },
    {
      id: "actor-1",
      position: { x: 8, y: 4 },
      velocity: { vx: 0, vy: -1 },
      health: 75
    }
  ]
});

function assert(condition: boolean, message: string): asserts condition {
  if (!condition) throw new Error(message);
}

const world = decodeV1(initialV1);
const canonical = encodeV1(world);
const roundTripped = decodeV1(canonical);

assert(encodeV1(roundTripped) === canonical,
       "Round-trip unstable");
assert(JSON.parse(canonical).entities[0].id === "actor-1",
       "Saved format must sort by ID");
~~~

To test that **changing internal layout never alters meaningful output**, permute **all columns synchronously**:

~~~typescript
const reversed: WorldColumns = {
  ids: [...world.ids].reverse(),
  x: world.x.slice().reverse(),
  y: world.y.slice().reverse(),
  vx: world.vx.slice().reverse(),
  vy: world.vy.slice().reverse(),
  health: world.health.slice().reverse()
};

assert(encodeV1(reversed) === canonical,
       "Physical row position must not alter schema output");
~~~

This is a **more meaningful check** than merely re-reading the same byte count: physical internal ordering changed while durable saved data kept identical meaning.

### Testing Invalid Data

~~~typescript
const badDuplicate = JSON.stringify({
  schemaVersion: 1,
  distanceUnit: "m",
  velocityUnit: "m/s",
  entities: [
    { id: "A", position: { x: 0, y: 0 },
      velocity: { vx: 0, vy: 0 }, health: 10 },
    { id: "A", position: { x: 1, y: 0 },
      velocity: { vx: 0, vy: 0 }, health: 10 }
  ]
});

let duplicateRejected = false;
try {
  decodeV1(badDuplicate);
} catch {
  duplicateRejected = true;
}
assert(duplicateRejected, "Must reject duplicate ID");

// Wrong units must be rejected, not misread.
const wrongUnits = initialV1.replace(
  '"distanceUnit":"m"', '"distanceUnit":"cm"'
);
let unitsRejected = false;
try {
  decodeV1(wrongUnits);
} catch {
  unitsRejected = true;
}
assert(unitsRejected, "Must reject wrong units");
~~~

In production, constructing invalid payloads programmatically is cleaner than relying on `String.replace`. Here, replacement simply builds a known malformed fixture.

## 10. Honest Limitations of This Example

**1. TypeScript `readonly` does not make typed arrays immutable.** `Readonly<{x: Float64Array}>` prevents reassigning property `x` at compile time, yet `world.x[0] = ...` still works. If multiple workers read state concurrently, enforce write ownership, snapshots/versions, or copy-on-write.

**2. The encoder is projection logic, not a transaction.** If another worker updates row 1 and row 2 at different instants during encoding, the output mixes two versions. Use consistent snapshots or protected read windows.

**3. JSON is not bit-exact for every number.** JSON lacks `NaN`, `Infinity`, and `BigInt`. Under `JSON.stringify`, non-finite numbers become `null`; our example actively rejects them before writing. Integers beyond binary64 precision must never go directly as JSON `Number` when exactness is needed.

**4. This snapshot does not yet model cross-entity references or tombstones.** If the world contains cross-references or deleted markers, specify how they save and restore. Never treat a toy snapshot as a full protocol for every ECS.

**5. No zero-copy claims.** `JSON.parse`, temporary objects, and `JSON.stringify` allocate; SoA typed arrays are freshly allocated. Measure peak memory and conversion speed when picking real solutions.

**6. Decoder bounds protect only entity count.** Systems receiving external files/network data must bound total bytes before loading into memory, then enforce depth, string lengths, timeouts, and error budgets.

## 11. Two Meanings of “Version” Frequently Conflated

| Version | Applies To | Should Appear in Long-Lived Files? |
| --- | --- | --- |
| **Wire/schema version** | Shape and semantics of stored/transmitted data. | **Yes** when selecting decoders/migrations; or via equivalent envelope/schema ID. |
| **Snapshot/state revision** | State at a specific tick/time or commit. | Possibly, when consistency, replay, or stale-snapshot detection is needed. |
| **Application version** | Source code, software package, or build release version. | Should not be the sole indicator of data structure. |
| **Runtime layout version** | AoS/SoA, chunk packing, slot IDs, cache strategy. | Usually **not** a meaningful part of durable contracts. |
| **Protocol negotiation version** | Capabilities supported by two communicating services. | Usually in handshakes/envelopes; need not equal payload schema version. |

A `schemaVersion=1` file can be read across different application versions using **completely different runtime layouts**. Conversely, evolving a schema from 1 to 2 may require migration even when runtime arrays stay identical.

### Version Is Not a Number to Ignore

When a decoder sees `schemaVersion=5` while supporting only 1 and 2, never fall back to reading it as version 2 just because “fields look similar.” It can misread units, null rules, enums, precision, or IDs. **Reject informatively, route to the proper reader, or apply specified compatibility rules.**

## 12. Schema Evolution: Are Changes Safe?

| Change | Potentially Compatible? | What Must Be Evaluated |
| --- | --- | --- |
| Add **optional** field | Often yes, for readers allowing unknown fields. | Missing-value semantics, defaults, and migration. |
| Add required field | Usually incompatible with old files. | Requires migration or domain-justified default. |
| Rename field | Potentially breaking. | Old/new readers and one-way vs. two-way mapping. |
| Change `int` to float | More than a parse detail. | Ranges, precision, rounding, and downstream impact. |
| Change `m` to `cm` | Changes data meaning. | Unit conversion, bounds checks, and rounding. |
| Remove enum variant | Can break historical files. | Readers must handle old variants or migrate meaningfully. |
| Add enum variant | Old readers may not understand. | Unknown-enum policy, version negotiation. |
| Change ID format | Can break references and uniqueness. | Mapping, ID history, storage format, and APIs. |
| Change `null` to missing | Can alter semantics. | Must preserve distinct states when required. |
| Split one record into multiple tables/columns | Can be purely an internal layout change. | No wire schema change needed if projection keeps identical meaning. |

**Compatibility is more than “parses without error.”** A reader parsing `100` as centimeters instead of meters produces wrong state even when every JSON type matches.

## 13. Migration Example: Transparent V1-to-V2 Rules

Suppose V2 renames fields to include units and adds `displayName` for UI display. For V1 files lacking names, **never fabricate names**; set V2 `displayName` to `null` meaning “unrecorded.”

~~~typescript
type WireEntityV2 = Readonly<{
  id: string;
  positionMeters: readonly [number, number];
  velocityMetersPerSecond: readonly [number, number];
  healthPoints: number;
  displayName: string | null;
}>;

type WireSnapshotV2 = Readonly<{
  schemaVersion: 2;
  entities: readonly WireEntityV2[];
}>;

function migrateV1toV2(v1: WireSnapshotV1): WireSnapshotV2 {
  // Precondition: v1 has already been decoded and validated under V1.
  return {
    schemaVersion: 2,
    entities: v1.entities.map(e => ({
      id: e.id,
      positionMeters: [e.position.x, e.position.y],
      velocityMetersPerSecond: [e.velocity.vx, e.velocity.vy],
      healthPoints: e.health,
      displayName: null // No name was stored in V1.
    }))
  };
}
~~~

### Migration Differs from Layout Adapters

- **Migration V1 → V2** transforms **stored representation shape/semantics**: field names, nullable fields, and version.
- **Adapter V2 → World** populates **validated values** into arrays/structs/chunks for the current runtime.

Both steps can be fused in execution if proven correct, yet keep **logical responsibilities separate** with independent tests.

### Multi-Version Read Flow

~~~mermaid
flowchart LR
    A["Input envelope"] --> B{"schemaVersion?"}
    B -->|V1| C["Validate V1"]
    B -->|V2| D["Validate V2"]
    B -->|Unsupported| E["Reject/quarantine"]
    C --> F["Migrate V1 → V2"]
    F --> G["Validated V2 domain"]
    D --> G
    G --> H["Runtime adapter"]
~~~

**Never use `as WireSnapshotV1` to bless an arbitrary object.** TypeScript assertions affect only compile-time checking; runtime still needs the V1 decoder/validator. `migrateV1toV2` assumes that precondition was already enforced by an authoritative reader.

### When Automatic Migration Is Impossible

If V2 adds a mandatory `ownerId` that V1 never recorded, migration cannot deduce it from thin air. Better options than inventing fake IDs:

1. Fetch it from another authoritative source.
2. Assign an explicit “unknown” state if schema and business rules allow.
3. Require operator input or an enrichment pass.
4. Reject or flag unmigrated when mandatory constraints cannot hold.

**Never trade away data correctness for a migration that “always succeeds.”**

## 14. Stable IDs, ECS Handles, and Reordering

In ECS, a handle might look like:

~~~text
runtime handle = (slot=23, generation=7)
physical row = archetype #4, chunk #2, row 11
persistentId = "actor-2"
~~~

When an entity changes archetypes, its physical row moves. When deleted, its slot may recycle with a higher generation. Saving `(slot=23,generation=7)` as a durable ID and reloading it in another runtime session **gives no guarantee of pointing to the right entity**.

Dividing responsibility:

| Information | Where Should It Live? | Reason |
| --- | --- | --- |
| `persistentId` | Save files/DB/wire when references cross sessions. | Preserves logical identity. |
| `runtimeHandle` | Runtime entity registry. | Detects stale references, optimizes lookups. |
| `denseRow` | Current component storage. | Changes on sort/compaction. |
| `archetypeId/chunkIndex` | Runtime scheduler/queries. | Changes across engines or layout policies. |
| Link entity A → B | Save via **persistent ID** where meaningful. | Rebuilds handle B cleanly on load. |

### Two-Pass Relationship Loading

If A references B:

1. Read and validate all persistent IDs, creating corresponding runtime entities.
2. Build a `persistentId → runtimeHandle` table.
3. Attach components and resolve links through the table.
4. Handle dangling references per contract (reject, null, tombstone, etc.).

Never assume entity B loaded before A simply because it appeared earlier in the file; **serialization order must never be a precondition for relationship validity**.

## 15. Snapshots and Event Logs Are Not the Same Contract

Two common persistence models:

**Snapshot:** records the **current state** of the world/domain at a defined point in time.

**Event log:** records **ordered events/transitions** from which state can be reconstructed given complete replay rules.

~~~text
Snapshot at tick 1000:
  actor-2 at (4,5), health=75

Event log:
  #101 Spawn(actor-2)
  #102 Move(actor-2, ...)
  #103 Damage(actor-2, 25)
  ...
~~~

| Aspect | Snapshot | Event Log |
| --- | --- | --- |
| Primary data | Finalized state values. | Operations/events that occurred. |
| Record order | Can normalize by ID if order carries no meaning. | **Order/sequence is usually part of the contract.** |
| Loading | Usually restores state faster. | Replay can take time; may pair with snapshot checkpoints. |
| Deleted entities | Omitted from final snapshot if contract specifies. | May require explicit delete/tombstone events. |
| Retries | Re-writing snapshot replaces version. | Requires event IDs/idempotency to avoid double-applying. |
| Schema evolution | Migrate snapshot shape. | Upcast/migrate both event history and replay semantics. |

**Never reorder an event log by event type just to suit an SoA kernel** when later events depend on earlier ones. Pure batch calculations can run separately, yet commit/replay must preserve published order and invariants.

### Syncing Snapshots with Log Position

When combining snapshots + logs, a snapshot must record **up to which log offset/sequence it includes**. On recovery, replay starts from the **next position**, never re-applying events already captured in the snapshot.

A snapshot lacking an explicit log boundary risks dropping or duplicating updates even with a completely valid data schema.

## 16. Arithmetic Contracts: Integers, Floats, and Money

An overly common mistake is changing storage types and assuming the schema preserved meaning automatically.

### 16.1. Large Integers

JavaScript `number` cannot accurately represent all 64-bit integers. If persistent IDs or monetary totals exceed `Number.MAX_SAFE_INTEGER`, saving as JSON numbers and calling `JSON.parse` **loses precision** before reaching the domain.

Contract choices:

- Use decimal strings for large integers, parsing with `BigInt` and checking bounds.
- Use Protobuf/CBOR/binary schemas with 64-bit integer types and capable libraries.
- Use string/UUID IDs when identity matters rather than arithmetic.

**Never treat `BigInt` as natively supported by `JSON.stringify`**: standard JSON does not serialize `BigInt` without a custom conversion rule.

### 16.2. Floating-Point

`Float32Array` uses 4 bytes/element; `Float64Array` uses 8 bytes/element. Switching to `float32` shrinks payloads yet rounds numbers. Positions saved in decimal text can pass through `float32` and diverge from original values.

If rounding error is acceptable, publish:

- Value bounds.
- Absolute/relative error tolerances.
- Rounding rules.
- Handling of non-finite values and underflow/overflow.
- Numeric equivalence expected across repeated load/save cycles.

**There is no rule that “smaller floats are always better.”** Choose types based on semantics and workloads.

### 16.3. Money and Exact Amounts

Money typically requires **minor units + currency code**, or decimals with explicit precision/scale. For example:

~~~json
{
  "currency": "VND",
  "amountMinor": "125000"
}
~~~

Here `amountMinor` is a **decimal integer string** per example contract, not an arbitrary string. Check signs, bounds, leading zeros, currency codes, rounding, and adjustments/refunds. Never convert to `float32` to save RAM if doing so corrupts monetary totals.

## 17. Timestamps, Time Zones, and Ordering

A timestamp like:

~~~text
2026-12-13T04:00:00Z
~~~

carries different information than `2026-12-13 04:00:00` **without a time zone**. For long-term storage, define:

- Does the data denote an **instant** or a **local calendar time**?
- If an instant, format with explicit offset/UTC or epoch with exact unit.
- If local calendar time, include zone ID and daylight-saving rules if needed.
- Is precision seconds, milliseconds, microseconds, or nanoseconds?
- Does event ordering rely on timestamps or authoritative sequence numbers?

**Timestamps alone do not establish a distributed total order.** Two events can share timestamps, suffer clock skew, or arrive late. When replay needs an authoritative order, use sequences/offsets or sort keys with explicit tie-breakers.

## 18. Binary Formats: Specify Bytes Instead of Dumping Structs

JSON is readable and easy to debug yet brings text, parsing, and temporary-object overhead. For massive files or random access, binary or columnar schemas can help. **Decoupling storage from runtime layout remains just as vital.**

An illustrative binary envelope:

~~~text
Offset / field         Meaning
0..3    magic          4 bytes identifying format
4..5    schemaVersion  uint16, little-endian
6..7    flags          uint16, little-endian
8..11   payloadLength  uint32, little-endian
12..15  checksum       uint32 over payload, per specified algorithm
16..    payload        n bytes decoded per schemaVersion
~~~

**This structure is strictly illustrative.** Production formats must specify exact magic bytes, checksum algorithms, length bounds, byte order, extensions, compression, and authentication. Never deploy an illustrative layout directly as a security-proven network protocol.

### Endianness and Alignment

- **Endianness** is multi-byte byte order. The format above declares little-endian; readers must convert when hosts differ.
- **Alignment/padding** inside internal structs is never implicitly part of wire schemas.
- **Widths** of numeric fields must be fixed in the file spec, never inferred from the current compiler/ABI's `sizeof(long)`.
- **String encoding** must be declared, e.g., UTF-8 with length prefixes and upper bounds.
- **Optional fields** require bitmaps, tags, or schema mechanisms—never guessing from random sentinel bytes.

For files surviving multiple software generations, a **binary schema with named/tagged fields and versions** often evolves more cleanly than dumping raw bytes from an array of structs. Still, it requires migration plans and compatibility tests.

## 19. Checksums, Authentication, and Untrusted Data

Checksums like CRC help detect accidental read/write corruption. However, **checksums do not authenticate senders or stop deliberate tampering**. An attacker can modify a payload and recompute its CRC.

Where tamper resistance is required, use **MACs/digital signatures or storage/transport authentication**, paired with key management and algorithm versioning.

A safe reader checks:

1. File/frame size before allocating.
2. Magic/schema ID/version.
3. Length prefixes free of overflow and within practical bounds.
4. Compression state and expansion ratios to prevent **decompression bombs**.
5. Depth, element counts, string lengths, key counts, and decode time.
6. Checksums/integrity, plus authentication per threat model.
7. Types, units, IDs, references, domain bounds, and post-parse invariants.
8. Partial-corruption behavior: reject, quarantine, or recover per defined policy.

**Never use casts or unchecked deserialization to bypass validation.** Even files written by earlier versions of your own software can be corrupted, half-written, or violate newly tightened invariants.

## 20. Storage Formats Must Not Depend on Java Classes or Compilers

A common JVM pitfall is saving objects via native Java serialization and expecting them to remain readable across class refactors. Renaming classes, altering fields, changing inheritance hierarchies, or upgrading libraries creates compatibility and security hazards.

Protecting the boundary:

~~~text
Java domain / record / class
          |
          v
Durable DTO with version, field IDs, explicit types
          |
          v
JSON / protobuf / CBOR / Avro / custom schema
          |
          v
File, database, or network
~~~

Serialization frameworks each have their own rules and limits; **no format guarantees forward/backward compatibility if schemas, defaults, and migrations are poorly designed**.

### Avoid Leaking Runtime Details into Public APIs

Never turn these into public contracts merely because they are handy:

- Java `getClass().getName()`.
- Unversioned C++ struct names.
- Row positions in SoA arrays.
- Runtime pointers, references, or hash codes.
- Session-local `EntityHandle(slot,generation)`.

When clients need a type discriminator, use **public, stable, versioned tags** such as `"spawn"`/`"move"`; decoders then map tags to matching domain types.

## 21. Atomic Saves: Even a Valid Schema Can Write a Corrupted File

Suppose an app overwrites `save.json` directly and crashes mid-write. The file may end up holding half a JSON document or mixing new and old fields. **Type-safe serialization does not make file writes atomic.**

A common workflow:

~~~mermaid
flowchart TD
    A["Capture consistent snapshot"] --> B["Encode to temporary file"]
    B --> C["Flush/sync data appropriately"]
    C --> D["Verify metadata / checksum"]
    D --> E["Publish via atomic rename/replace"]
    E --> F["Record version/commit"]
~~~

Exact guarantees of **atomicity and durability** depend on OS, filesystem, rename/replace semantics, file and directory `fsync`, and storage configuration. Never claim that calling `rename()` alone survives every power loss on every platform.

### Consistent Snapshots

If the world updates concurrently:

~~~text
Writer updates entity A's Position.
Save thread reads A.
Writer updates entity B's Position.
Save thread reads B.
~~~

The snapshot captures A and B from **two different logical instants**. Remedies include:

- Snapshotting after a finalized commit/tick barrier.
- Double buffering with clear ownership and versioning.
- Copy-on-write or MVCC/snapshot isolation.
- Locking/synchronization protocols where appropriate and acceptable.

**Requirement:** writers must not mutate data treated as an immutable snapshot while the encoder reads it. Without that guarantee, slapping a `snapshotVersion` number into the JSON **cannot fix a torn multi-version snapshot**.

### Recovery

Specify:

- On startup, how is the newest complete snapshot selected?
- Are checksums/schemas verified before exposing to the running system?
- If the newest file is corrupted, is the previous verified snapshot retained?
- When paired with an event log, from which sequence does replay resume?
- If a migration fails mid-way, can it roll back or retry idempotently?

Durable persistence is a **correctness contract under failure**, not just turning objects into bytes.

## 22. Database Schemas, File Schemas, and RAM Layouts Also Differ

Domain data may flow across:

~~~text
Database:
  actors(id PRIMARY KEY, pos_x_m, pos_y_m, hp, version)

Domain:
  ActorState(id, PositionMeters, HealthPoints)

Runtime:
  ids[], x[], y[], hp[], idToRow

API:
  {schemaVersion, id, position:{x,y}, health}
~~~

Each layer need not use identical field names or groupings:

- Databases pick indexes, column types, transactions, and migrations.
- Domains define invariants, units, and update rules.
- Runtimes optimize access patterns per workload.
- APIs/storage formats keep contracts stable across readers and versions.

**Switching runtime from AoS to SoA rarely requires a database migration.** Conversely, changing how timestamps or units are stored in the database may require migration even when runtime arrays stay untouched.

### Illustrative Mapping Boundary

~~~sql
-- Illustrative model; exact syntax/constraints depend on SQL dialect.
CREATE TABLE actors (
    persistent_id VARCHAR(64) PRIMARY KEY,
    x_m DOUBLE PRECISION NOT NULL,
    y_m DOUBLE PRECISION NOT NULL,
    health_points INTEGER NOT NULL,
    state_revision BIGINT NOT NULL
);
~~~

SQL contracts should also constrain `health` ranges and numeric checks per DBMS capabilities. Never use `DOUBLE PRECISION` for exact money. SQL row/physical page indexes are not runtime entity IDs.

## 23. Batch, Columnar, and RAM-Bounded Serialization

With millions of entities, building one giant JSON string across all records consumes:

- Temporary projection objects.
- A huge string after `JSON.stringify`.
- UTF-8 buffers when writing to disk or network.
- Separate snapshot copies.
- Runtime memory churn creating and reclaiming these regions.

A pipeline can process in chunks:

~~~mermaid
flowchart LR
    A["Stable snapshot"] --> B["Read bounded chunk"]
    B --> C["Validate + project"]
    C --> D["Encode chunk"]
    D --> E["Backpressure-aware stream writer"]
    E --> F["Finalize + publish"]
~~~

**Streaming does not make algorithms \(O(1)\) memory automatically.** If an encoder must sort every entity by ID to produce canonical output, you need external sorting, a pre-sorted index, or an order policy that avoids full-dataset sorting; if the writer queues every chunk, memory still grows.

### One Trade-Off: Deterministic Ordering

Our TypeScript example sorts `rows` by ID to produce deterministic JSON. For a few thousand entities, that is simple. For hundreds of millions of entities, sorting demands substantial memory and time.

Options:

- Maintain a pre-sorted ID index.
- Stream in a **schema-permitted order** when canonical bytes are unnecessary.
- Emit sorted partitions and merge by ID.
- Canonicalize only when hashing, signing, or generating golden fixtures.

**Never confuse** “semantically equivalent data” with “byte-identical streams”: a snapshot with entities in another order can still describe the exact same world when the contract defines the list as an ID-keyed set.

## 24. Binary Columnar and Zero-Copy: Weigh the Contract Carefully

Some systems store data columnarly, using Arrow-like columnar layouts, memory mapping, or library buffers. This can cut copies and speed up reading select columns.

Yet even when files mirror runtime SoA columns, independently specify:

1. Field names/IDs, types, and nullability.
2. Byte order, alignment, offsets, compression.
3. How stable IDs stay tied to rows when row order changes.
4. Versioning and column add/remove/modify rules.
5. Ownership of memory-mapped buffers and unmap lifetimes.
6. Snapshot consistency while writers construct files.

**Zero-copy is not a free property of columnar formats.** It depends on mapping strategy, buffer lifetimes, memory alignment, endianness match, and whether processing requires type or unit conversions.

If a file stores coordinates in `float32` while runtime requires `float64` for accuracy, **conversion** is still necessary; casting raw bytes straight as `float64` yields nonsense.

## 25. Representation Conversion Costs: Measuring the Full Path

Simple cost models:

\[
T_{\text{load}}
=T_{\text{read}}+T_{\text{parse}}+T_{\text{validate}}
+T_{\text{convert}}+T_{\text{build-index}},
\]

\[
T_{\text{save}}
=T_{\text{snapshot}}+T_{\text{project}}
+T_{\text{encode}}+T_{\text{write}}+T_{\text{commit}}.
\]

Never measure only `JSON.stringify` or `decodeV1` and declare a format fast or slow. Bottlenecks may sit in I/O, compression, object allocations, index rebuilding, or synchronous flushes.

### Metrics to Track

| Metric | What It Reveals |
| --- | --- |
| Serialized bytes/record | Durable format payload and overhead. |
| Decode/encode throughput | Snapshot read/write capacity on one CPU or multiple workers. |
| Peak heap/RSS | How long source, projections, and outputs coexist. |
| Allocation rate, GC pauses | Temporary objects produced by serialization. |
| Copy count / bytes copied | AoS ↔ SoA, compression, network, disk. |
| Index-build time | Cost to rebuild `ID → row` tables post-load. |
| Save p95/p99 latency | Whether snapshotting stalls hot simulation loops. |
| Compression ratio & CPU | Whether disk/network savings pay for compression CPU. |
| Migration failures | Legacy files unreadable due to missing data or version errors. |
| Recovery success rate | Whether mid-write corruption is detected and recovered cleanly. |

### Measure Across Varied Distributions

Test datasets with:

- Few and many entities; data fitting RAM and near limits.
- Short/long strings, few/many optional fields, diverse IDs.
- Repeated field values—where compression shines.
- Dense cross-references needing ID resolution on load.
- Multiple archetypes, entities migrating chunks, varying ID orders.
- Saves running under live simulation traffic, slow disks/networks, and backpressure.
- Old/new schema versions, truncated files, and invalid length prefixes.

**Never include unmeasured speedup claims in conclusions.** DOP often uses readable JSON in the control plane and binary columnar formats in the data plane; one format need not serve every workload.

## 26. Canonical Formats, Hashing, and Signatures

Sometimes hashes are needed to:

- Detect data changes.
- Deduplicate snapshots.
- Compare replay outputs.
- Digitally sign normalized contents.

This requires defining **canonicalization**:

- Is record order meaningful or sorted by ID?
- How are object keys ordered?
- Does Unicode normalization apply?
- How are decimals, negative zero, and exponents formatted?
- Are absent optional fields omitted or materialized?
- Is non-state metadata like save timestamps excluded?

**Standard `JSON.stringify` is not a universal cross-language canonical JSON standard.** For example, Section 8's encoder fixes entity and field order within our app, yet does not define a **cross-ecosystem byte-level canonical standard**. When hashing/signing across services or languages, adopt an independent canonical specification and compatibility fixtures.

Checksums verify integrity against random errors; **signatures/MACs** add origin authentication. Never treat unkeyed hashes as proof a message came from a legitimate sender.

## 27. Compatibility Must Be Tested Bidirectionally

Tests must state **which writer version** pairs with **which reader version**:

| Writer / Reader | Expectation |
| --- | --- |
| V1 writer → V1 reader | Preserves V1 data and invariants. |
| V1 writer → V2 reader | Succeeds if V2 provides a V1 reader/migration. |
| V2 writer → V1 reader | Succeeds only if backward-compatible by design; never assume by default. |
| V2 writer → V2 reader | Preserves all V2 fields, including nulls and new fields. |
| Corrupted file → any reader | Rejects/quarantines per policy, never emits partial state. |
| Unrecognized version | Reports unsupported rather than guessing the nearest version. |

### Reading Old Does Not Mean Writing Old

A new application can **read V1 and V2** while **writing only V2**. That is a sound strategy when moving forward with a legacy-support window.

During rolling deployments where V1 readers still consume newly written files, systems may **temporarily write the shared format**, use feature negotiation, dual-write, or upgrade readers before writers. Dual-writing raises storage costs and requires consistent commit/recovery across both outputs.

## 28. Testing Invariants, Not Just “Parses Without Throwing”

### 28.1. Semantic Round-Trips

~~~text
original domain snapshot
  -> encode
  -> decode
  -> reconstructed domain snapshot
  -> compare semantic equality
~~~

Never compare two objects by reference. Compare **IDs, values, units, null/missing states, and relationships**, within explicit float tolerances where conversions exist.

### 28.2. Layout Independence

Construct two worlds containing identical entities and values in **different physical orders**. Both must emit equivalent snapshots per contract. If a canonical form exists, compare canonicalized bytes directly.

### 28.3. Golden Fixtures

Keep sample files per schema version alongside expected domain outputs in your test suite. Never delete legacy fixtures after refactors; they prove newer readers still understand historical data.

### 28.4. Validation and Boundary Errors

Test:

- Missing fields, wrong types, `null` in disallowed fields.
- Duplicate IDs, invalid IDs, dangling references.
- `NaN`, `Infinity`, out-of-range numbers, oversized integers.
- Unit changes without version bumps.
- Truncated files, bad length prefixes, bad checksums.
- Nesting depth, entity counts, and string lengths past limits.
- V1 read by V2; V2 rejected by incompatible V1 readers.

### 28.5. Property-Based and Fuzz Testing

For randomly generated valid snapshots:

\[
\operatorname{decode}(\operatorname{encode}(S))
\equiv S
\]

where `≡` means **contract equivalence**, not necessarily bitwise identity across all types. For invalid data, decoders must report controlled errors rather than accepting corrupted state.

Fuzzers can inject garbage, truncate files at any byte, insert extra fields, mutate enum codes, inflate length prefixes, and nest structures deeply—running under resource quotas to avoid unexpected OOMs.

## 29. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “Runtime is SoA, so files must store SoA too.” | Columnar storage is optional, yet durable formats still need independent contracts decoupled from current RAM layout. |
| “Dumping raw structs is fast, so it's always the best save method.” | Couples files to padding, pointers, compilers, endianness, and versions. |
| “Row index is the entity ID.” | Row indexes shift on sorting, compaction, or chunk moves. |
| “Having `schemaVersion` guarantees compatibility.” | You still need readers, migrations, semantics, and tests. |
| “Renaming a field is just a refactor.” | If the field is part of a wire contract, renaming breaks old readers. |
| “`JSON.parse` succeeding means data is valid.” | Still must validate types, units, ranges, and invariants. |
| “`Readonly`/records automatically guarantee immutable snapshots.” | Nested references and backing buffers can still mutate. |
| “CRC protects against tampering.” | CRC is not cryptographic authentication. |
| “With JSON, endianness doesn't matter.” | JSON hides multi-byte integer order, yet numeric types, Unicode, and semantics remain. |
| “Binary = zero-copy.” | Type conversions, decompression, and layout transforms still copy. |
| “Sorting output by ID is always harmless.” | For event logs, sequence order can be essential business state. |
| “Finishing the file write equals a transaction.” | You still need snapshot consistency, atomic publish, and recovery. |
| “Migrations just add defaults.” | Defaults never justify fabricating unknown domain state. |
| “Changing `float64` to `float32` only saves bytes.” | Can shift values and accumulate error across save/load cycles. |
| “Speeding up the compute kernel makes save/load fast too.” | Conversion, validation, copying, and I/O can dominate bottlenecks. |

## 30. Practice Exercises

### Exercise 1 — Deleting an Entity in SoA

A world holds:

~~~text
ids = [A, B, C]
x   = [1, 4, 7]
y   = [2, 5, 8]
~~~

After deleting B via swap-remove, C moves into row 1. If V1 save files store only `id` and coordinates, must the schema change?

**Guidance:** No. That is purely an internal physical move; adapters emit columns matched to each entity's persistent ID, preserving A/C state regardless of row order.

### Exercise 2 — Timestamp Missing Time Zone

Legacy files stored `"2026-12-13 09:00:00"` with no time zone; the new format requires UTC instants.

**Question:** Can migration simply append `Z` to every value?

**Guidance:** Not unless you know whether legacy times were UTC or local time. Consult authoritative sources, metadata, proven legacy rules, or flag unmigratable records safely.

### Exercise 3 — Large Integer IDs

One system uses 64-bit integer IDs, while a JS reader parses them via `Number`. For IDs above `2^53-1`, what risk arises?

**Guidance:** Precision loss can merge distinct IDs into one number. Use decimal string/UUID formats or decoders supporting exact 64-bit integers per schema.

### Exercise 4 — Display Name Migration

V1 did not save `displayName`; V2 requires `displayName: string | null` where null means “unknown.”

**Task:** Write the migration rule and explain why you must not fabricate `"User " + id`.

**Guidance:** Assign `displayName: null`. Fabricating placeholder text and storing it as real data distorts semantics, unless V2 defines a computed display fallback that is never persisted as authoritative data.

### Exercise 5 — Validating Binary Files

A file header declares `payloadLength = 4 GiB`, while the application caps snapshots at 64 MiB.

**Question:** Should the reader allocate 4 GiB to read the file first before checking the checksum?

**Guidance:** No. Check lengths/bounds/quotas before allocating; reject or quarantine per policy. Checksums do not defend against forged lengths.

### Exercise 6 — Saving While Writers Run

The save thread reads entity A's `Position` at tick 100, B's at tick 101, and writes `snapshotVersion=101`.

**Question:** Is the file consistent?

**Guidance:** Not guaranteed. Writing a version number in the header does not make torn reads consistent. Use commit barriers, snapshot isolation, or copy/ownership ensuring all rows come from one revision.

### Exercise 7 — Snapshot vs. Event Log

A system records `Damage(A,10)` followed by `Heal(A,5)`. May the log be sorted by event type name before writing to improve compression?

**Guidance:** Never arbitrarily: order affects outcomes (for instance, health clamping at intermediate steps). Compression optimizations must preserve replay sequences and semantics, or prove order invariance rigorously.

### Exercise 8 — Changing Units

V1 stored `position.x = 1.5` in meters; V2 stores integer centimeters.

**Task:** State the conversion rule and potential edge cases.

**Guidance:** `xCm = round(xM × 100)` under a published rounding rule. Account for precision, overflow, negative numbers, and domain bounds; never assume type changes preserve exact arithmetic automatically.

### Exercise 9 — Testing Layout Independence

Building on `encodeV1`, create two worlds with identical entities yet different `ids[]` ordering, permuting **all** columns correspondingly. Verify both produce identical canonical JSON.

**Guidance:** Never reverse `ids[]` while forgetting `x/y/vx/vy/health`. Column misalignment bugs may throw no exception while assigning A's coordinates to B.

### Exercise 10 — Counting Bytes Across the Pipeline

For one million entities, the JSON save file is 120 MiB; runtime SoA takes 38 MiB; saving allocates 100 MiB of projection objects and a 140 MiB output buffer. Assume these in-RAM allocations are independent and live concurrently.

**Question:** Is knowing “runtime uses 38 MiB” enough to predict save peak memory?

**Guidance:** No. Under those concurrency assumptions, live RAM totals `38 + 100 + 140 = 278 MiB` before runtime overhead; the 120 MiB on disk **does not automatically add to RAM** unless loaded simultaneously. Measure actual buffers and phase overlaps.

### Exercise 11 — Wire Schema or Raw Layout?

A team proposes saving a `Float32Array` of two million positions as raw bytes to be opened across multiple architectures.

**Task:** List at least six things that must be specified.

**Guidance:** Magic, version, byte order, numeric type/precision, element count and caps, ID ordering, offsets/alignment, units, checksums, null/validity handling, schema evolution, and atomic publishing. Binary formats work only when **turned into an explicit schema**.

### Exercise 12 — Compatibility During Rolling Deployments

During a rolling deployment, V1 readers remain running while new writers emit V2. V1 readers do not understand V2.

**Question:** Which rollout strategies can you consider?

**Guidance:** Upgrade readers first, temporarily write the common V1 format, use capability negotiation, or dual-write with explicit commit/rollback plans. Never force V1 readers to parse V2 as V1.

## 31. Checklist Before Defining a Long-Term Format

1. **Is data meaning explicit?** Do IDs, units, value bounds, optional/null rules, and state versions have contracts?
2. **Does the file leak layout?** Are pointers, runtime handles, row indexes, chunk offsets, or class/compiler names present?
3. **Does each version have its own decoder/validator?** Do readers reject unsupported versions?
4. **Do migrations have sufficient data?** Are there new fields impossible to deduce from legacy files?
5. **Are numbers and strings exact?** Large integers, floats, timestamps, Unicode, encodings, units.
6. **Does order carry meaning?** Is it an ID-keyed set snapshot or a sequence-ordered event log?
7. **How are entity relationships stored?** Can persistent IDs resolve cleanly across sessions?
8. **Is save consistency guaranteed?** Snapshots, versions, ownership, and concurrent writers.
9. **How do atomic publish and recovery work?** Temp files, flush/sync, rename, checksums, fallback.
10. **Are inputs safely bounded?** Bytes, counts, depth, string lengths, length prefixes, expansion ratios.
11. **Are there versioned golden fixtures?** Tested across old/new readers, round-trips, and corrupted files?
12. **Is layout independence tested?** Do sorting, swap-remove, and chunk differences leave saved meaning intact?
13. **Measured end-to-end?** Decode, validate, convert, encode, copy, compress, peak memory.
14. **Can the public schema outlive the code?** Is there an owner, version policy, and deprecation lifecycle?

A durable storage format need not mirror every optimization in today's software. It must **preserve enough meaning for future software to rebuild a valid representation**, even if the runtime changes completely.

## 32. Summary

- **Durable schemas, domain models, and RAM layouts have distinct responsibilities.** Never turn compiler, heap, or ECS implementation details into long-term save contracts.
- **Store meaning, not placement:** persistent IDs, units, named fields, constraints, schema versions, and null rules matter far more than row indexes, pointers, or archetype chunks.
- **Decoders parse and validate; encoders project from consistent snapshots.** Both form crisp boundaries letting AoS/SoA/ECS evolve without invalidating old files.
- **Schema evolution requires real migrations and tested compatibility.** Version numbers identify formats; they are not magic automatic fixes.
- **Both text and binary formats need contracts.** Binary adds explicit endianness, width, length, alignment, integrity, and compatibility rules; JSON still has limits around `BigInt`, `NaN`, floats, and canonicalization.
- **Snapshots differ from event logs:** snapshots hold state, logs preserve event sequences; sorting, deduplication, replay, and retries must honor the contract.
- **Valid data is not enough if writes are unsafe.** Enforce snapshot consistency, atomic publishing, file verification, and platform-appropriate recovery.
- **Internal optimizations carry real costs:** conversion, copying, packing, index rebuilding, peak memory, and GC can dominate save/load performance.
- **Measure and test by semantics:** round-trips, layout independence, golden fixtures, migrations, malformed data, and full-pipeline benchmarks.

**Closing question:** If tomorrow you switch from AoS to SoA or move your entire simulation into ECS, could a save file created three years ago still load back into **the exact same meaningful entities and values**, without needing to know which row, pointer, or RAM chunk they once occupied?
