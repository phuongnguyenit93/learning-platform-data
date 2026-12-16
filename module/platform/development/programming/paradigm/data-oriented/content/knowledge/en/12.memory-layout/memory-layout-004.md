# Structure of Arrays: Splitting Each Field into Its Own Array

> **Chapter:** Memory Layout  
> **Module:** DATA_ORIENTED_PROGRAMMING — explore representing data with explicit contracts, reducing mutable state, and separating processing from data models. Decisions on memory layout, locality, ECS, batch processing, and SIMD must be evaluated against real access patterns and workloads.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **Structure of Arrays (SoA)** as storing each data field in a separate array rather than bundling every field of an entity into one record.
2. Compare SoA with **Array of Structures (AoS)** and **Array of Structures of Arrays (AoSoA)** by access path, locality, conversion cost, and update complexity.
3. Choose SoA when workloads typically scan a few fields across many elements; identify when AoS or a hybrid layout is more suitable.
4. Design columns with equal element counts, identical entity order, and sufficiently wide data types; maintain these invariants during insertion, modification, deletion, and sorting.
5. Use typed arrays in TypeScript/JavaScript to store contiguous numeric data, understanding precision and value conversion effects.
6. Separate stable identifiers from physical array positions; build an ID → position index and update it properly when elements move.
7. Connect SoA to cache locality, ECS, batch processing, and vectorization/SIMD without assuming structural changes automatically speed things up.
8. Design tests and benchmarks measuring conversion, access, update, memory, and end-to-end results.

## 2. What Problem Does SoA Solve?

Suppose a simulation has hundreds of thousands of particles. Each particle has 2D position and velocity:

```ts
type Particle = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;
```

A familiar representation is an array of objects:

```ts
const particles: Particle[] = [
  { id: "P-01", x: 1, y: 2, vx: 0.1, vy: 0.2 },
  { id: "P-02", x: 5, y: 6, vx: 0.3, vy: 0.4 },
  { id: "P-03", x: 9, y: 8, vx: 0.0, vy: -0.1 }
];
```

This is **Array of Structures (AoS)** at the logical model level: each element is a record containing multiple fields.

If a system only updates the X coordinate:

```ts
for (const particle of particles) {
  // Only x and vx are needed for this computation.
  const nextX = particle.x + particle.vx;
}
```

In an SoA layout, we split fields into separate arrays:

```ts
const ids = ["P-01", "P-02", "P-03"];
const x = new Float32Array([1, 5, 9]);
const y = new Float32Array([2, 6, 8]);
const vx = new Float32Array([0.1, 0.3, 0.0]);
const vy = new Float32Array([0.2, 0.4, -0.1]);
```

Position `i` across all columns describes the same particle. A system updating only X can read the two columns `x` and `vx` contiguously without accessing Y, ID, or Y velocity.

**SoA does not change the meaning of data.** It changes how fields are arranged and accessed in memory. The logical contract must still state what fields a particle has, their value domains, and how columns relate.

### 2.1. AoS and SoA Diagrams

```text
AoS — one array of records

index 0: [ id | x | y | vx | vy ]
index 1: [ id | x | y | vx | vy ]
index 2: [ id | x | y | vx | vy ]


SoA — one array per field

ids: [ id0 | id1 | id2 | ... ]
x:   [ x0  | x1  | x2  | ... ]
y:   [ y0  | y1  | y2  | ... ]
vx:  [vx0  |vx1  |vx2  | ... ]
vy:  [vy0  |vy1  |vy2  | ... ]

Linking rule:
  ids[i], x[i], y[i], vx[i], vy[i]
  belong to the same entity.
```

### 2.2. SoA Is a Workload-Driven Choice

A detail view typically fetches every field of one entity. AoS expresses that naturally.

A simulation system may scan positions and velocities of hundreds of thousands of entities. SoA may fit better because the system reads only the required columns.

There is no single best layout for every operation. Ask **whether data is read row-wise or column-wise**, how many fields are used per pass, and how frequently data changes.

## 3. Definition and Invariants of SoA

For `N` entities and fields `f1`, `f2`, ..., `fk`, SoA stores:

\[
f_1 = [f_{1,0}, f_{1,1}, \ldots, f_{1,N-1}]
\]

\[
f_2 = [f_{2,0}, f_{2,1}, \ldots, f_{2,N-1}]
\]

and likewise for the remaining fields.

Each index `i` is an entity's position in the current snapshot. Therefore, SoA requires these invariants:

| Invariant | Meaning |
| --- | --- |
| **Equal length** | Columns have the same active element count |
| **Same row order** | Position `i` across all columns describes the same entity |
| **Type/domain validity** | Values in each column satisfy their declared type and domain |
| **Identity mapping** | Stable identifiers map accurately to current positions |
| **Atomic row update** | When modifying an entity, related fields do not skew out of sync |
| **Consistent lifecycle** | Add/remove/sort must affect all columns synchronously |

If `x[10]` belongs to particle P-11 while `vx[10]` belongs to P-12, calculations may still run while producing wrong results. Bugs like this are hard to spot if inspecting individual arrays in isolation.

### 3.1. Columns Can Have Different Types

SoA does not require all columns to share the same type:

```ts
type ParticleColumns = {
  ids: string[];
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  active: Uint8Array;
};
```

Here:

- IDs are kept as strings.
- Coordinates and velocities use 32-bit floats.
- Active flag uses one byte with a 0 or 1 convention.

If the `active` column holds a value other than 0/1, or a numeric column contains `NaN`/infinity outside the contract, the system must explicitly decide whether to accept or reject it.

## 4. Why Can SoA Improve Locality?

CPUs generally move data between RAM and caches in blocks (*cache lines*). Cache line size depends on architecture; 64 bytes is common on many modern CPUs, though it should not be treated as a constant for every machine.

If a system reads a numeric column sequentially, subsequent values usually sit near each other in memory. This can help:

- Utilize cache lines for values about to be read.
- Reduce loading of unneeded fields.
- Reduce pointer chasing across many objects in some runtimes/layouts.
- Enable linear loops and vectorization.
- Reduce the volume of data brought into cache when only a subset of fields is used.

### 4.1. AoS Access Path

In AoS, a record has `x`, `y`, `vx`, `vy`. Scanning `x` across all entities spaces two `x` values by the record layout. If records sit physically contiguous like a `struct` in a systems language, the CPU may load unneeded fields too. With object arrays in JavaScript, actual placement is engine-managed and cannot be deduced directly from `Particle[]` syntax.

### 4.2. SoA Access Path

In SoA with `Float32Array`, `x` values are stored contiguously in a dedicated backing buffer. When a system needs only `x`, it can scan that region without decoding or reading other columns.

```mermaid
flowchart TB
    subgraph A["AoS: system reads x"]
      A1["Record 0: id, x, y, vx, vy"]
      A2["Record 1: id, x, y, vx, vy"]
      A3["Record 2: id, x, y, vx, vy"]
    end
    subgraph S["SoA: system reads x"]
      S1["x: x0 | x1 | x2 | x3 | ..."]
      S2["vx: vx0 | vx1 | vx2 | vx3 | ..."]
      S3["Other columns read only when needed"]
    end
    A --> S
```

The diagram shows logical access patterns. Actual physical efficiency still depends on the engine, compiler, CPU, data size, and loop implementation.

### 4.3. Locality Is More Than Contiguous Placement

Two ideas are frequently mentioned:

- **Spatial locality:** when reading a memory location, nearby locations are likely read soon.
- **Temporal locality:** recently used data is likely reused in the near future.

SoA often aids spatial locality when scanning a few columns. AoS can be advantageous when processing all fields of an entity in a single pass. A random lookup algorithm via a Map can still lose locality even when numeric data sits in typed arrays.

## 5. Typed Arrays in JavaScript and TypeScript

JavaScript provides typed arrays backed by `ArrayBuffer`, offering typed numeric storage with fixed element widths.

| Type | Size per Element | Domain / Property |
| --- | ---: | --- |
| `Int8Array` | 1 byte | 8-bit signed integer |
| `Uint8Array` | 1 byte | 8-bit unsigned integer |
| `Int16Array` | 2 bytes | 16-bit signed integer |
| `Uint16Array` | 2 bytes | 16-bit unsigned integer |
| `Int32Array` | 4 bytes | 32-bit signed integer |
| `Uint32Array` | 4 bytes | 32-bit unsigned integer |
| `Float32Array` | 4 bytes | IEEE 754 binary32 float |
| `Float64Array` | 8 bytes | IEEE 754 binary64 float |
| `BigInt64Array` | 8 bytes | 64-bit signed BigInt integer |
| `BigUint64Array` | 8 bytes | 64-bit unsigned BigInt integer |

Typed arrays are useful for SoA because elements have fixed widths in a contiguous backing buffer. However, the chosen type must fit **data domain and precision**.

### 5.1. Do Not Convert Before Range Validation

For example, `Uint8Array` represents unsigned integers from 0 to 255. Assigning out-of-range values converts them per typed-array rules, losing the original meaning:

```ts
const values = new Uint8Array(3);

values[0] = 10;
values[1] = 256;
values[2] = -1;

console.log(Array.from(values));
// [10, 0, 255]
```

This shows assignment does not throw on out-of-range values. If 256 or -1 is a domain error, check beforehand:

```ts
function writeUint8(
  target: Uint8Array,
  index: number,
  value: number
): void {
  if (
    !Number.isInteger(value) ||
    value < 0 ||
    value > 255
  ) {
    throw new RangeError("Value out of Uint8 range");
  }

  if (!Number.isSafeInteger(index) ||
      index < 0 || index >= target.length) {
    throw new RangeError("Invalid index");
  }

  target[index] = value;
}
```

### 5.2. Float32 Can Lose Precision

`Float32Array` uses 32-bit floats, with fewer precision bits than `Float64Array` / standard JavaScript `number`. It may suit simulation coordinates, graphics, or sensors where rounding error is acceptable.

```ts
const source = 0.1;
const f32 = new Float32Array([source]);
const f64 = new Float64Array([source]);

console.log(f32[0]); // near 0.1, binary32 rounded
console.log(f64[0]); // stores number value as binary64
```

Do not use `Float32Array` for monetary amounts, exact counters, or large numeric IDs just to save bytes. For currency, use integers in minor units or an appropriate decimal type; specify summation bounds and check for overflow.

### 5.3. Float32 Must Be Checked After Rounding

A finite JavaScript `number` can exceed binary32's finite range. When converted to `Float32Array`, it can become infinity. Check after `Math.fround`:

```ts
function isFiniteFloat32(value: number): boolean {
  return Number.isFinite(value) &&
    Number.isFinite(Math.fround(value));
}
```

If an application permits `NaN` as a sentinel, define it separately and avoid confusing it with valid numeric data. Floating-point sentinels also need checking when serializing or transferring across languages.

### 5.4. Readonly Does Not Make a Typed Array Immutable

Declaring `Readonly<{ x: Float32Array }>` prevents reassigning property `x` via a TypeScript reference, but does not prevent:

```ts
const view: Readonly<{ x: Float32Array }> = {
  x: new Float32Array([1, 2, 3])
};

view.x[0] = 99; // Elements can still be mutated.
```

Establish ownership: which module can write, which can only read, when to snapshot/copy, and whether buffers are shared across workers. Do not use the word "immutable" if runtime code can mutate the buffer anywhere.

## 6. Building SoA from Validated Record Data

API or JSON inputs are often convenient in object form. We can validate and then convert to SoA at a clear boundary.

### 6.1. Input Model

```ts
type ParticleInput = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

type ParticleSoA = {
  ids: string[];
  indexById: Map<string, number>;
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  activeCount: number;
};
```

`ids` and `indexById` handle identity and lookup. Numeric columns handle processing. `activeCount` is the active element count; typed arrays may have capacity larger than active entities.

### 6.2. Validating a Record

```ts
function validateParticle(
  input: ParticleInput
): void {
  if (
    typeof input.id !== "string" ||
    input.id.length === 0 ||
    input.id.length > 64 ||
    input.id !== input.id.trim()
  ) {
    throw new TypeError("Invalid id");
  }

  for (const [name, value] of [
    ["x", input.x],
    ["y", input.y],
    ["vx", input.vx],
    ["vy", input.vy]
  ] as const) {
    if (!isFiniteFloat32(value)) {
      throw new RangeError(
        name + " cannot be represented as a finite Float32"
      );
    }
  }
}
```

This function receives a `ParticleInput` already produced by a runtime decoder. If called directly on untrusted JSON, you must still verify object shape, field types, and key presence first; TypeScript types do not validate at runtime.

### 6.3. Creating a Store with Defined Capacity

```ts
function createParticleStore(capacity: number): ParticleSoA {
  if (!Number.isSafeInteger(capacity) || capacity < 0) {
    throw new RangeError("Invalid capacity");
  }

  return {
    ids: [],
    indexById: new Map<string, number>(),
    x: new Float32Array(capacity),
    y: new Float32Array(capacity),
    vx: new Float32Array(capacity),
    vy: new Float32Array(capacity),
    activeCount: 0
  };
}
```

### 6.4. Converting an Object Batch to SoA

```ts
function packParticles(
  inputs: readonly ParticleInput[]
): ParticleSoA {
  const store = createParticleStore(inputs.length);

  for (const input of inputs) {
    validateParticle(input);

    if (store.indexById.has(input.id)) {
      throw new Error("Duplicate particle ID: " + input.id);
    }

    const i = store.activeCount;
    store.ids[i] = input.id;
    store.x[i] = input.x;
    store.y[i] = input.y;
    store.vx[i] = input.vx;
    store.vy[i] = input.vy;
    store.indexById.set(input.id, i);
    store.activeCount++;
  }

  return store;
}
```

This allocates each column for exactly `inputs.length` elements. In streaming workloads, do not recreate the entire store on every record; use chunked capacity or a controlled growth strategy.

### 6.5. Checking Store Invariants

```ts
function assertParticleStore(store: ParticleSoA): void {
  const n = store.activeCount;

  if (
    !Number.isSafeInteger(n) ||
    n < 0 ||
    n > store.x.length ||
    n > store.y.length ||
    n > store.vx.length ||
    n > store.vy.length ||
    store.x.length !== store.y.length ||
    store.x.length !== store.vx.length ||
    store.x.length !== store.vy.length ||
    n !== store.ids.length
  ) {
    throw new Error("Invalid activeCount or capacity");
  }

  if (store.indexById.size !== n) {
    throw new Error("ID count does not match activeCount");
  }

  for (let i = 0; i < n; i++) {
    const id = store.ids[i];

    if (id === undefined || store.indexById.get(id) !== i) {
      throw new Error("Mismatched ID index at position " + i);
    }

    if (
      !Number.isFinite(store.x[i]) ||
      !Number.isFinite(store.y[i]) ||
      !Number.isFinite(store.vx[i]) ||
      !Number.isFinite(store.vy[i])
    ) {
      throw new Error("Numeric column has non-finite value at " + i);
    }
  }
}
```

This suits tests, debugging, and reconciliation. Running a full check after every update step costs `O(N)` and defeats performance gains. In production, enforce boundary checks on mutating APIs and run full-column audits on a schedule or during debugging.

## 7. Writing Systems That Process by Column

Suppose the simulation uses time step `dt` to update positions:

\[
x_{t+1} = x_t + v_x \times dt
\]

\[
y_{t+1} = y_t + v_y \times dt
\]

With SoA:

```ts
function integratePositions(
  store: ParticleSoA,
  dt: number
): void {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("dt must be finite and non-negative");
  }

  const n = store.activeCount;

  for (let i = 0; i < n; i++) {
    store.x[i] = store.x[i] + store.vx[i] * dt;
    store.y[i] = store.y[i] + store.vy[i] * dt;
  }
}
```

The system touches only the four needed columns. IDs and the lookup Map stay out of the hot loop.

### 7.1. Checking Computed Values

Finite inputs do not guarantee finite outputs. If `dt` or velocity is huge, multiplication/addition can produce infinity. Under a contract requiring all coordinates to be finite, validate before writing:

```ts
function integratePositionsChecked(
  store: ParticleSoA,
  dt: number
): void {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("Invalid dt");
  }

  for (let i = 0; i < store.activeCount; i++) {
    const nextX = store.x[i] + store.vx[i] * dt;
    const nextY = store.y[i] + store.vy[i] * dt;

    if (
      !isFiniteFloat32(nextX) ||
      !isFiniteFloat32(nextY)
    ) {
      throw new RangeError("Coordinate exceeds Float32 range");
    }

    store.x[i] = nextX;
    store.y[i] = nextY;
  }
}
```

This version ensures each row is validated before writing that row, yet if row 500 fails, the first 499 rows have already been updated. If **whole-step atomicity** is required, use two passes (compute and validate into temporary buffers, then commit) or an appropriate rollback/snapshot mechanism. Atomicity is a separate domain/workload requirement, not automatic from using SoA.

### 7.2. When Only One Column Is Needed

For example, counting particles whose X velocity exceeds a threshold:

```ts
function countFastParticles(
  store: ParticleSoA,
  minSpeedX: number
): number {
  let count = 0;

  for (let i = 0; i < store.activeCount; i++) {
    if (store.vx[i] >= minSpeedX) {
      count++;
    }
  }

  return count;
}
```

The function never reads `x`, `y`, `vy`, or IDs. This is the type of workload SoA typically targets: scanning needed fields across many elements.

## 8. AoS, SoA, and AoSoA: Comparison by Access Path

| Criterion | AoS | SoA | AoSoA |
| --- | --- | --- | --- |
| Shape | Each element is a record | Each field is an array | Small groups of records, columns split inside |
| Reading all fields of an entity | Usually convenient | May need to read multiple arrays | Convenient within a group |
| Scanning one field across many entities | May load unused fields | Usually advantageous | Advantageous per block |
| Adding a field | Extend the record | Add a column | Add field inside block |
| Updating an entity | Intuitive | Must update same index across all columns | Must locate block and lane |
| Vectorization | Depends on compiler/layout | Can suit column loops | Can match vector width |
| Management complexity | Low to moderate | Higher with many columns | Higher, depends on block size |
| Workload examples | Detail views, domain records | Numeric scans, simulations, analytics | Simulations/engines needing data blocks |

### 8.1. When AoS Makes More Sense

- Most operations need nearly every field of a record.
- Entity counts are low or the workload is not memory-bandwidth bound.
- Records frequently add/remove fields.
- Readability, ease of modification, and domain modeling outweigh unmeasured gains.
- The runtime/compiler already optimizes that record shape well.

### 8.2. When SoA Is Worth Trying

- Loops scan a few fields over large element counts.
- Data has uniform types and clear domains.
- Most processing happens in batches.
- Contiguous layout reduces object allocations or unneeded data reads.
- Ownership and consistent multi-column updates can be managed.

### 8.3. AoSoA Is an Intermediate Option

AoSoA splits data into fixed blocks, with per-field arrays inside each block:

```text
Block 0:
  x  = [x0, x1, x2, x3]
  y  = [y0, y1, y2, y3]
  vx = [v0, v1, v2, v3]
  vy = [w0, w1, w2, w3]

Block 1:
  x  = [x4, x5, x6, x7]
  y  = [y4, y5, y6, y7]
  ...
```

Block size can be chosen to match cache, SIMD width, or work partitioning. There is no single standard size for all CPUs. AoSoA is generally more complex and should only be considered when benchmarks show pure SoA or AoS is inadequate.

## 9. AoS and SoA in JavaScript: Do Not Infer Physical Layout from Syntax

In systems languages like C/C++, an array of `struct`s can have a fairly direct record layout subject to alignment and padding. In JavaScript, `Array<Particle>` is an array of references to objects in the language model; engines may use various internal optimizations and change representations based on object shape, write history, and runtime.

Therefore:

- Do not claim `Particle[]` is always a fixed AoS byte region.
- Do not claim JS objects always incur a fixed number of allocations per record.
- `Float32Array`/`Float64Array` have backing buffers with contiguous elements of the defined type.
- Performance depends on engine, JIT, GC, access pattern, data size, and hardware.
- Comparing AoS/SoA in JavaScript must benchmark the same runtime and same semantics.

If byte-level layout control is needed for cross-language exchange or binary files, use `ArrayBuffer` and `DataView` with an explicit versioned format, endianness, offsets, and types. That is a separate binary contract, not relying on in-memory object structures.

## 10. Stable Identifiers and Positions in SoA

A common mistake is using an array position as an ID:

```ts
const particleIndex = 10;
```

Position 10 only has meaning in the current snapshot. After deletion or sorting, a particle can move to another position. Therefore:

- `id` is the stable business/logical identifier.
- `index` is the current physical position across columns.
- `indexById` is the secondary index translating ID to position.
- Every operation moving rows must update the index.

### 10.1. Looking Up a Particle by ID

```ts
function getParticlePosition(
  store: ParticleSoA,
  id: string
): { x: number; y: number } | undefined {
  const index = store.indexById.get(id);

  if (index === undefined) {
    return undefined;
  }

  return {
    x: store.x[index],
    y: store.y[index]
  };
}
```

Check `index === undefined`, because position 0 is valid. Do not write `if (!index)` to detect a missing key.

### 10.2. Deleting via Swap-Remove When Order Need Not Be Preserved

With fixed-capacity columns, deletion can move the last active row into the deleted slot:

1. Find the position of the ID to remove.
2. Get the last active position.
3. If the two positions differ, copy all columns from the last row to the deleted slot.
4. Update ID → position for the moved entity.
5. Delete the removed ID from the Map and ID list.
6. Decrement `activeCount`; the old last slot becomes inactive space.

Example:

```ts
function removeParticle(
  store: ParticleSoA,
  id: string
): boolean {
  const index = store.indexById.get(id);
  if (index === undefined) return false;

  const last = store.activeCount - 1;
  const lastId = store.ids[last];

  if (lastId === undefined) {
    throw new Error("Store missing ID at last position");
  }

  if (index !== last) {
    store.ids[index] = lastId;
    store.x[index] = store.x[last];
    store.y[index] = store.y[last];
    store.vx[index] = store.vx[last];
    store.vy[index] = store.vy[last];

    store.indexById.set(lastId, index);
  }

  store.ids.pop();
  store.indexById.delete(id);
  store.activeCount--;

  return true;
}
```

Typed arrays lack `pop()`; we keep the buffer and decrement `activeCount`. After decrementing, the old last row lies outside the active region. This function does not preserve order. If order matters, shift trailing rows or use a different indirection structure.

### 10.3. All Columns Must Move Together

If you forget to copy `vy` during swap-remove, columns drift: ID and position belong to one particle while Y velocity belongs to another. That is why add/remove/sort operations should be encapsulated in a single API and tested with store-wide invariants.

### 10.4. Stable Handles and Generation Counters

In systems with deletion and slot reuse, a `(index, generation)` handle helps detect stale references. When a slot is reused, increment its generation; old handles fail validation even though the index matches.

This is common in ECS/entity managers. With index alone and no generation, a stale reference can accidentally point to a new entity occupying that slot. Not every application needs complex handles; use them only when lifecycles and slot reuse create real risk.

## 11. Adding and Updating Entities Safely

An SoA store needs a lifecycle management API. Validate every value before modifying any column.

### 11.1. Adding an Entity

```ts
function addParticle(
  store: ParticleSoA,
  particle: ParticleInput
): void {
  validateParticle(particle);

  if (store.indexById.has(particle.id)) {
    throw new Error("ID already exists");
  }

  if (store.activeCount >= store.x.length) {
    throw new RangeError("Store out of capacity");
  }

  const i = store.activeCount;

  store.ids[i] = particle.id;
  store.x[i] = particle.x;
  store.y[i] = particle.y;
  store.vx[i] = particle.vx;
  store.vy[i] = particle.vy;
  store.indexById.set(particle.id, i);
  store.activeCount++;
}
```

The function checks duplicate IDs, numeric range, and capacity before writing. For stores with more columns, all columns must be updated at the same slot before publishing the new `activeCount`.

### 11.2. Updating Numeric Fields

```ts
function setVelocity(
  store: ParticleSoA,
  id: string,
  vx: number,
  vy: number
): void {
  if (!isFiniteFloat32(vx) || !isFiniteFloat32(vy)) {
    throw new RangeError("Velocity out of Float32 range");
  }

  const index = store.indexById.get(id);
  if (index === undefined) {
    throw new Error("Particle not found");
  }

  store.vx[index] = vx;
  store.vy[index] = vy;
}
```

Validating both values before writing avoids leaving `vx` updated while `vy` is invalid and rejected. For multi-field updates with dependencies, prepare all new values and commit them along a controlled path.

### 11.3. Growing Capacity

Typed arrays have fixed lengths. When capacity runs out, allocate new buffers and copy active data:

```ts
function growParticleStore(
  store: ParticleSoA,
  newCapacity: number
): void {
  if (
    !Number.isSafeInteger(newCapacity) ||
    newCapacity <= store.x.length
  ) {
    throw new RangeError("New capacity must exceed old capacity");
  }

  const x = new Float32Array(newCapacity);
  const y = new Float32Array(newCapacity);
  const vx = new Float32Array(newCapacity);
  const vy = new Float32Array(newCapacity);

  x.set(store.x.subarray(0, store.activeCount));
  y.set(store.y.subarray(0, store.activeCount));
  vx.set(store.vx.subarray(0, store.activeCount));
  vy.set(store.vy.subarray(0, store.activeCount));

  store.x = x;
  store.y = y;
  store.vx = vx;
  store.vy = vy;
}
```

This requires `ParticleSoA` to allow replacing buffer properties. If the API wants to expose only a read interface, keep the mutable store internal to the module and do not expose write access to callers.

In a real implementation, use a growth factor (e.g., scaling capacity by a multiplier) instead of allocating one extra slot each time. Over-growing can waste memory; benchmark insertion speed and peak memory.

## 12. Shift-Delete or Swap-Remove?

Two common options:

| Deletion Method | Characteristics | When Suitable |
| --- | --- | --- |
| **Shift-delete** | Shifts trailing rows forward; preserves order | Order matters and element count is not too large |
| **Swap-remove** | Copies last row into deleted slot; does not preserve order | Order does not matter, fast deletion needed |

With SoA, shift-delete must shift **every column**. With `k` columns and `N` rows, deleting a middle row may move roughly `k × N` values (depending on position). Swap-remove only copies one row from the end — copy count proportional to column count — and updates the index.

Do not use swap-remove if consumers rely on stable order without a separate sort key. To sort by a field, you can create a permutation/index view instead of moving every column immediately; however, indirect views carry access costs and require versioning so they are not used after store mutations.

## 13. SoA and ECS

ECS (Entity–Component–System) organizes data by entity, component, and system:

- **Entity:** an identifier, usually containing little business data itself.
- **Component:** a group of data fields like Position, Velocity, Health, Name.
- **System:** processing over entities possessing matching component sets.

An ECS can use archetype tables, sparse sets, or other storage. Many implementations lay out components by columns or blocks so systems scan uniform data.

### 13.1. Columnar Component Example

```text
Entity IDs: [E1, E2, E3, E4]

Position:
  x: [1, 5, 9, 3]
  y: [2, 6, 8, 7]

Velocity:
  vx: [0.1, 0.3, 0.0, -0.2]
  vy: [0.2, 0.4, -0.1, 0.0]

Health:
  value: [100, 80, 50, 100]
```

The movement system only needs Position and Velocity. The combat system may need only Health and certain other components. If components are arranged for archetype queries, systems can scan contiguous regions.

### 13.2. Archetypes and Component Changes

Archetypes typically group entities sharing the same component set. When adding/removing a component, an entity may move to a different archetype; its data must be moved to the corresponding storage region and indexes/handles updated.

The benefit of grouped scans can carry migration costs when component structure changes frequently. If many entities constantly change archetypes every frame, overhead can be substantial.

### 13.3. Not Every Domain Model Needs ECS

ECS is generally worth considering when:

- There are many homogeneous entities.
- Many systems process by component group.
- Workloads have hot loops over large data volumes.
- Organizing components by layout yields clear gains.
- The team can manage more complex lifecycles and query models.

A CRUD app, admin API, or transactional service usually does not need ECS just because it has many records. Object/relational models and database indexes may be clearer and better suited.

## 14. SoA and Batch Processing

SoA suits repeated transformations over a set of elements. It can combine with chunking to bound memory and processing time.

For example, updating 5 million positions in chunks:

```ts
function integrateChunk(
  x: Float32Array,
  y: Float32Array,
  vx: Float32Array,
  vy: Float32Array,
  start: number,
  end: number,
  dt: number
): void {
  if (
    !Number.isSafeInteger(start) ||
    !Number.isSafeInteger(end) ||
    start < 0 ||
    end < start ||
    end > x.length ||
    end > y.length ||
    end > vx.length ||
    end > vy.length
  ) {
    throw new RangeError("Invalid chunk range");
  }

  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("Invalid dt");
  }

  for (let i = start; i < end; i++) {
    x[i] += vx[i] * dt;
    y[i] += vy[i] * dt;
  }
}
```

Verify column alignment and in-range results before calling. If each chunk is persisted, checkpoints must commit under the same rules so retries do not double-update.

### 14.1. Chunk Size

Small chunks:

- Shrink active buffers.
- Can reduce latency to first result.
- Increase coordination overhead and function call counts.

Large chunks:

- Can exploit long loops and reduce overhead.
- Enlarge working set and temporary memory.
- Can slow responsiveness/cancellation and extend resource hold times.

There is no optimal default number. Test several sizes and measure throughput, latency, peak memory, and processing delay.

## 15. SoA and SIMD: Conditional, Not Automatic

SIMD (Single Instruction, Multiple Data) lets one instruction process multiple lanes of same-typed data. Adding multiple coordinates is a candidate:

```text
[x0, x1, x2, x3] + [vx0, vx1, vx2, vx3]
              ↓
[x0+vx0, x1+vx1, x2+vx2, x3+vx3]
```

SoA keeps values of the same field contiguous, which can create favorable conditions for vectorization. However:

- SoA does not guarantee the compiler/runtime vectorizes the loop.
- JavaScript engines may or may not optimize depending on code, types, and version.
- WebAssembly SIMD has its own APIs/types and rules; data must be transferred and the proper module invoked.
- Lengths not divisible by lane count require remainder handling (*tail loop*).
- Float32/Float64 have different rounding errors and results need checking.
- If data must be packed/unpacked every frame, conversion cost can outweigh gains.

### 15.1. When Vectorization Has Good Odds

- Elements are independent or have minimal inter-dependencies.
- Homogeneous data types, uniform operations.
- Contiguous data, minimal complex branching.
- Working set large enough for vectorization overhead to pay off.
- Not heavily disrupted by random Map/object lookups.

### 15.2. When SIMD Struggles

- Each element takes different branches.
- Random lookups by ID inside the loop.
- Each element triggers separate I/O.
- Data must be converted frequently.
- Dataset too small relative to overhead.
- Results require precision/semantics incompatible with the chosen vector operations.

Measure on the deployment runtime, browser/Node.js, CPU, and workload. Do not claim SIMD is in use merely because code uses `Float32Array`.

## 16. SoA and Handling Non-Uniform Data

An entity may have optional fields, variants, or text payloads. Not everything belongs in a fixed numeric column.

Example:

```ts
type Entity = Readonly<{
  id: string;
  kind: "player" | "npc" | "projectile";
  x: number;
  y: number;
  health?: number;
  displayName?: string;
}>;
```

You can lay this out as:

- Columns `kindCode`, `x`, `y` for all entities.
- Column `health` with a validity bitmap for entities having Health.
- An ID → position table or per-archetype tables.
- A text pool / reference ID for `displayName`.

If a field is absent on some rows, represent null/missing explicitly. Using `0` for "absent" is safe only when `0` is never valid and the contract defines that sentinel.

### 16.1. Validity Table

For example, `health` can validly equal `0`; hence do not use `0` as the sentinel for "no health":

```ts
type OptionalNumberColumn = Readonly<{
  values: Float32Array;
  valid: Uint8Array;
}>;

function readOptionalNumber(
  column: OptionalNumberColumn,
  index: number
): number | undefined {
  const flag = column.valid[index];

  if (flag === 0) return undefined;
  if (flag !== 1) throw new Error("Invalid validity flag");

  const value = column.values[index];
  if (value === undefined) {
    throw new Error("Index out of range");
  }

  return value;
}
```

Here `undefined` represents missing in the internal API model; if you must distinguish `null` from missing, use a separate type/flag. Validity flags must also match the length and row order of value columns.

### 16.2. Tagged Unions May Need Multiple Tables

If each entity has many different fields per `kind`, you can use:

- A tag column.
- Shared columns.
- Variant/archetype-specific columns.
- An index to look up the entity and where its components live.

This avoids a bloated record full of null fields, at the expense of more complex queries and data migration. Choose by variant frequency and which systems read them.

## 17. Sorting and Filtering SoA

If you need to sort entities by `x`, you cannot sort only column `x` and leave other columns untouched; rows would go out of sync.

Two common approaches:

### 17.1. Compute a Permutation and Apply It to All Columns

Create an array of positions in the desired order, then build new columns following the permutation. This easily preserves immutability, though it needs temporary memory.

```ts
function sortedPermutationByX(
  x: Float32Array,
  count: number
): number[] {
  const order = Array.from(
    { length: count },
    (_, index) => index
  );

  order.sort((a, b) => x[a] - x[b]);
  return order;
}
```

Then apply `order` uniformly to ID, `x`, `y`, `vx`, and `vy`. If deterministic order is needed when two `x` values tie, add a stable tie-breaker like ID.

### 17.2. Maintain an Index View

Instead of moving all data, keep an order array `order[]` pointing to physical positions. Consumers iterate over the order view:

```ts
for (const physicalIndex of order) {
  // Read columns using physicalIndex.
}
```

Advantage: avoids copying all columns right away. Disadvantage: indirect accesses can reduce locality, and the view must refresh when rows are added/removed or sort keys change.

### 17.3. Filtering with a Position List

A filter can return a `number[]` of positions instead of copying every column. This is a lightweight view when results are a small subset and multiple fields are read afterward.

However, positions become stale after store compaction or swap-remove. If a view lives long, use versions/generations or keep stable IDs rather than physical indices.

## 18. Converting Between AoS and SoA

APIs/JSON often prefer AoS. A compute system may need SoA. Conversion can happen at the boundary:

```mermaid
flowchart LR
    A["JSON / DTO (AoS)"] --> B["Parse + validate"]
    B --> C["Domain records"]
    C --> D["Pack into SoA"]
    D --> E["Column-wise system processing"]
    E --> F["Select needed results"]
    F --> G["DTO / JSON"]
```

### 18.1. Conversion Costs

A conversion pass can involve:

- Iterating every record.
- Validating types and domains.
- Allocating each buffer.
- Copying numbers into columns.
- Building ID indexes/dictionaries.
- On output, creating objects/DTOs and serializing again.

If running just one tiny computation, pack/unpack cost can exceed processing. If one snapshot is scanned many times, conversion cost is amortized across passes.

### 18.2. Do Not Convert All Data to SoA

Convert only fields on the hot access path. For instance, a system computing `x`, `y`, `vx`, `vy` can keep text metadata in separate objects/IDs. Moving every field into typed arrays adds code complexity without helping the workload.

### 18.3. Batch Snapshotting

One workflow:

1. Receive and validate the batch.
2. Build an SoA snapshot for fields needing computation.
3. Run systems on the snapshot.
4. Produce results/commands.
5. Apply commands to the authoritative source in a transaction or commit step.
6. Rebuild/sync indexes and the next snapshot.

This separates computation from stored state, though you must define conflict resolution if the source changes while the snapshot is being processed.

## 19. Memory, Capacity, and Access Cost

With four `Float32Array` columns (`x`, `y`, `vx`, `vy`) for `N` entities:

\[
M_{\mathrm{columns}} = 4 \times 4 \times N = 16N\ \text{bytes}
\]

For one million entities, the four numeric columns alone need about 16,000,000 bytes, or roughly 15.3 MiB using 1 MiB = 1,048,576 bytes.

Excluding:

- String ID array.
- ID → position Map.
- Auxiliary columns, validity, and metadata.
- Temporary buffers during pack, sort, grow, or snapshot.
- Runtime and backing-store overhead.

### 19.1. AoS Has No Fixed Comparison Number in JavaScript

You cannot compare 16 MB against one universal JavaScript object number. Object size depends on engine, hidden classes/shapes, references, strings, GC, and internal optimizations. Measure heap/RSS with runtime tools on representative data.

### 19.2. Working Set and Cache

A loop reading only `x` and `vx` has a smaller working set than reading every field. With SoA, systems can skip unrelated columns. However, if the system still looks up `ids` or a Map inside each iteration, random access can negate locality gains.

Move necessary lookups outside hot loops, use contiguous indices when appropriate, and avoid per-element object allocations if benchmarks show GC is a bottleneck.

### 19.3. Locality and Caches Do Not Guarantee Speed

Results also depend on:

- CPU cache, memory bandwidth, and TLB.
- Whether the compiler/JIT optimizes the loop.
- Branches and data distribution.
- Number of columns read simultaneously.
- Whether the working set fits in cache.
- Concurrency level and write contention.
- Allocation and conversion costs.

SoA is an organization creating opportunities for locality; benchmarks establish real gains.

## 20. Fair Measurement and Comparison of AoS/SoA

A good benchmark uses the same data, same computations, same precision, and verified equivalent results.

### 20.1. Workloads to Try

| Workload | Question |
| --- | --- |
| W1: scan only `x` and `vx` | Does SoA cut time spent reading needed fields? |
| W2: read all fields of each entity | Is AoS more favorable? |
| W3: update all positions every frame | How do column writes and cache behave? |
| W4: random lookup by ID | Does Map + SoA incur pointer chasing? |
| W5: add/remove 10% of entities | What is the cost of maintaining columns and indexes? |
| W6: sort by one field | Is copying all columns or using a permutation better? |
| W7: pack/unpack per request | Does conversion eat all gains? |
| W8: run multiple systems sequentially | Do gains accumulate across multiple scans? |
| W9: small/large chunks | How do throughput and latency change? |
| W10: skewed data and branches | Is vectorization still effective? |

### 20.2. Metrics to Record

- p50/p95/p99 runtime if workload is latency-sensitive.
- Throughput: entities/second or bytes/second.
- Peak heap/RSS and steady-state footprint.
- Allocation counts and GC time if measurable.
- Costs of pack/unpack, grow, sort, update, and delete.
- Map/ID lookups inside hot loops.
- Result precision/error.
- Runtime version, CPU, OS, dataset size, and seed.

### 20.3. Minimal Benchmark Harness

```ts
function sumXAoS(rows: readonly Particle[]): number {
  let total = 0;
  for (let i = 0; i < rows.length; i++) {
    total += rows[i].x + rows[i].vx;
  }
  return total;
}

function sumXSoA(store: ParticleSoA): number {
  let total = 0;
  for (let i = 0; i < store.activeCount; i++) {
    total += store.x[i] + store.vx[i];
  }
  return total;
}

function measure(
  name: string,
  run: () => number,
  rounds: number
): void {
  let checksum = 0;
  for (let i = 0; i < 5; i++) checksum += run();

  const start = performance.now();
  for (let i = 0; i < rounds; i++) checksum += run();
  const elapsed = performance.now() - start;

  console.log(name, elapsed, checksum);
}
```

This is only an illustrative harness. Reliable benchmarks require multiple independent runs, sufficiently large data, alternated or controlled execution order, percentiles, and avoiding noisy concurrent workloads. Never draw conclusions from a single number or single run.

### 20.4. Do Not Benchmark with Mismatched Semantics

If AoS uses Float64 and SoA uses Float32, results can differ due to precision. If AoS includes object creation while SoA times only the loop, the comparison is unfair. Measure separately:

1. Parse/validate.
2. Pack.
3. System computation.
4. Unpack/serialize.
5. End-to-end.

## 21. Testing SoA Invariants

### 21.1. Test Matrix

| Scenario | Expectation |
| --- | --- |
| Zero entities | `activeCount=0`, columns valid |
| One entity | Every column at index 0 describes the same ID |
| Add duplicate ID | Rejected, store unchanged |
| Full capacity | No writes past buffer bounds |
| NaN / infinity | Rejected if contract requires finite values |
| Value out of Float32 range | Rejected before writing |
| Multi-field update | Either all valid and written, or unchanged |
| Delete last element | Decrement count, leave other rows untouched |
| Delete middle element | Swap-remove updates all columns and ID index |
| Delete nonexistent ID | Return false, store unchanged |
| Grow | Active data preserved |
| Sort | All columns share the same permutation |
| Stale view after compact | Detect stale index or use ID/generation |
| Snapshot copy | Source changes do not alter snapshot if copy required |
| Shared buffer | Synchronized per contract, no reading half-updated data |

### 21.2. Comparing Against an AoS Reference Model

In tests, keep a simple reference model and compare after operations:

1. Create a `Particle[]` list as an oracle.
2. Pack into SoA.
3. Run the same updates on both models.
4. Remove/add by the same IDs.
5. Read SoA back into records.
6. Compare IDs and values within allowed tolerance.
7. Run `assertParticleStore` to verify indexes and lengths.

With `Float32Array`, do not compare floats using `===` against original `number`s; specify a tolerance or compare against values rounded via `Math.fround`.

### 21.3. Property-Based Testing

Generate sequences of add/update/remove operations with a fixed seed. After each operation:

- Unique ID count equals `activeCount`.
- Every ID in `ids` maps to its exact index.
- No orphaned IDs in the Map.
- Columns have equal, sufficiently large capacity and identical active order.
- Numeric values are finite per contract.
- Query results by ID match the reference model.

On failure, save the seed and operation sequence to reproduce. A swap-remove bug often surfaces only after a specific sequence of additions/deletions, not on a simple initial state.

## 22. Common Pitfalls When Applying SoA

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Splitting columns without preserving order | Entity values get mixed up | Single API managing row lifecycle |
| Using index as a stable identifier | References point wrong after delete/sort | Separate ID and index map |
| Sorting only one column | Other columns no longer match entity | Apply permutation to all columns |
| Swap-remove missing a column | Row data skewed | Test all fields in remove operations |
| Choosing Float32 without measuring error | Precision loss or overflow | Define domain and tolerance |
| Assigning out-of-range values to typed arrays | Unwanted wrap/clamp or conversion | Validate before writing |
| Assuming Readonly locks buffers | Other places still mutate typed array | Ownership, snapshots, copies |
| Building SoA then allocating objects per loop item | Increases allocation/GC | Keep operations on columns where suitable |
| Packing/unpacking on every call | Conversion cost outweighs gains | Keep snapshot and reuse while valid |
| Moving every field into SoA | Unnecessary complexity | Split only hot-path fields |
| Claiming SIMD just from using SoA | Performance misses expectations | Profile runtime and verify code path |
| Using old buffer after grow | Views/indexes may become invalid | Manage versioning and ownership |
| Removing row without updating ID map | Lookups return wrong positions | Audit index after lifecycle operations |
| Using SharedArrayBuffer without sync | Race conditions and inconsistent data | Clear sync protocol, share only when needed |

## 23. Practical Exercises

### Exercise 1 — Redraw AoS and SoA

A sensor record has `sensorId`, `timestamp`, `temperature`, `humidity`, `batteryLevel`. Draw AoS and SoA for 4 sensors. Which column does a system computing average temperature read? Which fields does a UI showing one sensor need?

### Exercise 2 — Choose Typed Arrays

A system stores:
- status with 5 values,
- retry count up to 200,
- temperature needing 0.01-degree precision,
- ID as a UUID.

Choose a representation for each field. Explain why you do not shrink UUIDs into small numbers just to save memory.

### Exercise 3 — Compute Size

There are 2 million entities with four Float32 columns `x`, `y`, `vx`, `vy`. Compute byte size of the four columns and approximate MiB. Which structures are excluded from this figure?

### Exercise 4 — Detect Column Skew

After swap-remove at index 4, code copies `x`, `y`, `vx` and forgets `vy`. What test catches this bug? Why might testing each column individually fail to spot it?

### Exercise 5 — Keep Stable IDs

Entity ID `E-10` is at index 2. After deleting the entity at index 2 via swap-remove, the last entity moves into this position. How must `indexById` change? Why should clients not keep index 2 as a long-term reference?

### Exercise 6 — SoA or AoS?

A system has two subsystems:
- System A scans `x`, `y`, `vx`, `vy` of every entity each frame.
- System B fetches one entity by ID and reads 20 of its fields.

Propose a layout and how to evaluate whether a hybrid structure is better.

### Exercise 7 — Float32 and Error

Coordinate value `1.23456789` is written into a Float32Array. Explain why the value read back does not necessarily equal the input number. Propose a test with an appropriate simulation tolerance.

### Exercise 8 — Sort by X

Given SoA with `ids`, `x`, `y`, `vx`, `vy`. You want to sort by X. Write a permutation algorithm or explain how to apply the same order to all columns. When is keeping an `order[]` view better than copying every column?

### Exercise 9 — ECS and Archetypes

An entity transitions from archetype `(Position, Velocity)` to `(Position, Velocity, Health)`. List data that must move, indexes/handles to update, and how to prevent stale references from pointing to reused slots.

### Exercise 10 — Fair Benchmark

Design a benchmark comparing AoS and SoA for 1 million particles. Which metrics should be separated for pack, compute, update, delete, GC, and end-to-end? Why are multiple warm-up/measurement runs needed?

### Exercise 11 — Choosing AoSoA

An algorithm processes 4-lane vectors over particles while frequently accessing all fields of a small group. When might AoSoA fit? How should block size and tail processing be measured?

<details>
<summary>Answer Hints</summary>

**Exercise 1.** AoS is an array of four sensor records, five fields each. SoA has five separate columns. The averaging system needs only `temperature`; detail UI reads fields for one ID. Must keep ID → position.

**Exercise 2.** Status can use fixed codes in `Uint8Array`; retry uses `Uint8Array` for range 0..200; temperature can use `Float32Array` if error is verified or `Float64Array` if higher precision is needed; UUID stays a string or 128-bit bytes in a versioned format. Do not arbitrarily truncate identifiers.

**Exercise 3.** `2,000,000 × 4 columns × 4 bytes = 32,000,000 bytes`, roughly 30.5 MiB. Excludes IDs, Map, temporary buffers, auxiliary columns, validity, objects, and runtime overhead.

**Exercise 4.** Create entities with distinct `vy`; delete a middle element; read back all entities by ID and verify the moved last entity's `vy`. Row-level checks catch skew, whereas per-column checks still see valid numbers and pass.

**Exercise 5.** Remove deleted ID; if the last row moved to index 2, update `indexById` of the last row's ID to 2; decrement `activeCount`. Index is a mutable physical position, not a stable ID.

**Exercise 6.** System A fits SoA; System B may prefer AoS or an ID lookup API assembling a view/record. You can keep an AoS domain model outside and SoA for compute snapshots. Benchmark both systems and conversion cost.

**Exercise 7.** Float32 has 24 significand precision bits (including implicit bit), rounding decimal values that have no exact binary representation. Tests should compare absolute/relative error per simulation bounds, not demand `===` unless bit-exactness is guaranteed.

**Exercise 8.** Create `order = [0..N-1]`, sort by `x[order[i]]` with a stable tie-breaker, then apply the same permutation to all columns or keep `order` as a view. Views make sense when secondary sort orders are needed without copying columns; handle stale views after updates.

**Exercise 9.** Move the entity along with Position/Velocity to the new region/archetype, initialize Health, remove the old slot, and update entity→archetype/slot mapping. Use a generation counter if slots can be reused.

**Exercise 10.** Measure parse/validate/pack, compute loop, random access, update/remove, peak memory, allocations/GC, and serialization. Warm up to stabilize JIT; run multiple iterations to reduce noise and report percentiles/statistics.

**Exercise 11.** AoSoA can help when a block holds a lane count matching vector ops and systems process fields of small groups. Benchmark several block sizes, measure cache/throughput/latency, and handle partial tail elements; do not infer optimal size solely from theoretical SIMD width.

</details>

## 24. Pre-Adoption SoA Checklist

- [ ] Hot workloads and frequently read fields have been identified.
- [ ] SoA has measured benefits over AoS or a testable hypothesis.
- [ ] All columns share the same active element count and row order.
- [ ] Numeric types match domain, precision, and bounds.
- [ ] Inputs are validated before moving into typed arrays.
- [ ] Stable IDs are decoupled from physical positions.
- [ ] Add/update/remove/sort/grow are encapsulated in the store-owning API.
- [ ] Swap-remove updates all columns and the ID index.
- [ ] Views, snapshots, and buffers have clear ownership/versioning.
- [ ] Optional columns have clear validity/nullable semantics.
- [ ] Pack/unpack, allocation, and GC costs have been measured.
- [ ] SIMD is claimed only after verification on the target runtime.
- [ ] Tests cross-check against a reference AoS model.
- [ ] Tests cover operation sequences and add/remove/sort edge cases.
- [ ] Evaluated whether SoA, AoS, or AoSoA fits each system best.

## 25. Glossary and Conclusion

- **AoS (Array of Structures):** array of records where each element groups multiple fields.
- **SoA (Structure of Arrays):** each field is stored in its own array; elements at the same index form a logical entity.
- **AoSoA (Array of Structures of Arrays):** divided into blocks; inside each block, each field has its own array.
- **Typed array:** typed, fixed-width numeric array backed by a buffer.
- **ArrayBuffer:** raw memory region backing typed arrays / DataView.
- **Cache line:** block of data the CPU transfers between cache levels and memory.
- **Spatial locality:** tendency to access nearby addresses.
- **Temporal locality:** tendency to reuse recently accessed data.
- **Working set:** subset of data frequently accessed by a workload segment.
- **Vectorization:** transforming sequential computations into multi-element operations when supported by compiler/runtime.
- **SIMD:** a single instruction operating on multiple lanes of same-typed data.
- **ECS:** Entity–Component–System, organizing entity data into components and processing systems.
- **Archetype:** group of entities sharing the same set of components in some ECS architectures.
- **Stable ID:** identifier independent of current physical location.
- **Swap-remove:** deletion by moving the last element into the deleted position, generally not preserving order.
- **Generation counter:** version number distinguishing current slot occupants from stale references.
- **Ownership:** rules governing which module may read, mutate, share, or replace a buffer.
- **Backpressure/batch:** regulating processing rate and splitting work into bounded units.

**Conclusion:** SoA splits each field into a separate array to serve systems reading or updating the same field across many entities. This layout can cut unnecessary data reads, increase access contiguity, and create opportunities for batching or vectorization. In return, all columns must preserve identical counts, order, and lifecycles; stable identifiers must be separated from physical positions. Keep the logical model clear, encapsulate store-mutating operations, and adopt SoA/AoSoA only when end-to-end benchmarks prove benefits on real workloads.
