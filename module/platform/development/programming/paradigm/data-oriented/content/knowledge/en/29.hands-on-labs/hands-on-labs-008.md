# Designing a Minimal ECS to Update Position and Velocity

> **Chapter:** Hands-On Labs  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Lab:** Build a minimal TypeScript ECS (*Entity–Component–System*) that creates and destroys entities, attaches `Position`/`Velocity`, updates positions over time, and verifies invariants for identity, lifecycle, data, and performance.

## 1. Objectives and Post-Lab Deliverables

After completing this lab, you will build a program capable of:

1. Creating entities via handles made of **index and generation**, without confusing identity with component storage slots.
2. Creating two independent components: `Position(x,y)` and `Velocity(vx,vy)`.
3. Storing data column-wise per component type rather than forcing every entity into one object carrying all fields.
4. Using sparse-to-dense mappings to access components by entity ID.
5. Adding, replacing, reading, and removing individual components.
6. Handling structural changes via **swap-remove** and fixing mappings.
7. Implementing a Movement System that processes only the intersection `Position ∩ Velocity`.
8. Updating positions via `p(t+dt)=p(t)+v*dt` without modifying `Velocity`.
9. Keeping updates atomic across a `step` call if non-finite outputs are detected.
10. Explicitly defining `dt` and data units, validating inputs at boundaries.
11. Preventing stale handles from accessing a new entity after a slot is reused.
12. Proving component stores contain no destroyed entities.
13. Writing unit tests, property tests, and fixtures covering empty sets, tails, overflow, and swap-remove.
14. Separating **entity identity**, **component data**, and **system behavior** so code is easy to test.
15. Observing the difference between SoA built from `number[]` arrays and SoA backed by typed arrays.
16. Running benchmarks on representative workloads before moving to SIMD, parallel jobs, or ECS archetypes.

**Deliverables:** A source file `src/ecs.ts`, a demo file `src/demo.ts`, and a test file `tests/ecs.test.ts`. All code in this lab is provided for learners to assemble into those three files; no external engine or game framework is required.

### 1.1. Deliberately Bounded Scope

We are building an educational ECS running **sequentially in a single JavaScript thread**, focusing on data and correctness. Out of scope for now:

- 2D rendering or graphical UI.
- Collisions, physics engine, or fixed-point simulation.
- A scheduler running multiple systems in parallel.
- Network sync, persistence, undo/redo, or distributed ECS.
- Automatic SIMD vectorization or moving all data into `SharedArrayBuffer`.
- Full archetype storage spanning dozens of component types.

Those extensions are discussed once the small version runs correctly.

### 1.2. Completion Criteria

| Criterion | PASS Condition |
| --- | --- |
| Entity creation | Two distinct entities have valid, distinguishable handles |
| Lifecycle | Destroy invalidates the old handle even after slot reuse |
| Position/Velocity | Can exist independently; only entities with both move |
| Formula | `x' = x + vx*dt`; `y' = y + vy*dt` |
| Component index | Swap-remove never causes another entity to read the wrong component |
| Validation | Rejects NaN, Infinity, negative dt, or stale handles |
| Transaction in `step` | If any output is non-finite, no entity is updated |
| Query | Counts the intersection of the two component sets accurately |
| Testing | Unit/property tests pass without errors |
| Reproducibility | Demo outputs can be verified by hand calculation |
| Maintainability | Entity, component store, and movement have separated responsibilities |
| Performance | Has a baseline and benchmark plan without fabricated speedup claims |

## 2. Problem: Updating Positions of Moving Entities

A simulation contains entities: player, camera, trees, projectiles, and static props. Not every entity needs velocity.

Suppose:

| Entity | Position | Velocity | Moves in Movement System? |
| --- | --- | --- | --- |
| E-A | (0, 0) | (2, −1) | Yes |
| E-B | (10, 10) | None | No |
| E-C | None | (1, 1) | No |
| E-D | (−5, 2) | (0, 3) | Yes |

In a single call `step(0.5)`:

\[
x_{\mathrm{new}}=x_{\mathrm{old}}+v_x\,dt
\]

\[
y_{\mathrm{new}}=y_{\mathrm{old}}+v_y\,dt
\]

We obtain:

| Entity | Position before | Position after |
| --- | --- | --- |
| E-A | (0, 0) | (1, −0.5) |
| E-B | (10, 10) | (10, 10) |
| E-C | — | — |
| E-D | (−5, 2) | (−5, 3.5) |

The system updates only the **intersection of the two component sets**:

\[
Q_{\mathrm{moving}}=
\{e\mid \operatorname{hasPosition}(e)\land
\operatorname{hasVelocity}(e)\}
\]

The count of moving entities equals \(|Q_{\mathrm{moving}}|\), which **does not necessarily** equal the total living entities or total Position components.

### 2.1. Unit Conventions

We define:

- `x` and `y` are in **meters**.
- `vx` and `vy` are in **meters/second**.
- `dt` is in **seconds**.
- `dt >= 0`, and all passed values must be finite.
- `dt=0` is valid: the system changes no positions yet still identifies the set of moving entities.
- No acceleration, forces, collisions, or wrapping are computed.

Passing `dt` in milliseconds without converting units makes results off by 1,000×. That is a data contract bug, not an ECS structural bug.

### 2.2. Invariants to Maintain After Every Operation

- Every component belongs to a living entity.
- Each entity has **at most one** Position and one Velocity.
- A dense slot inside a component store is an internal index, **not entity identity**.
- A destroyed entity's old handle cannot read components of an entity reusing that slot.
- `step(dt)` neither creates nor deletes entities or components.
- Position and Velocity component counts remain unchanged after `step`.
- `step` updates Position only for entities owning both components.
- Velocity stays unchanged across `step`.
- After every swap-remove, the sparse map and dense arrays stay consistent.
- Queries/snapshots return independent values, never letting callers mutate storage via an out-of-band reference.
- If a computation yields a non-finite output, the `step` call rejects before committing any Position.

## 3. Why Does ECS Fit This Problem?

A familiar object-oriented design:

```ts
class MovingObject {
  constructor(
    public x: number,
    public y: number,
    public vx: number,
    public vy: number
  ) {}

  update(dt: number): void {
    this.x += this.vx * dt;
    this.y += this.vy * dt;
  }
}

const objects: MovingObject[] = [];
for (const object of objects) {
  object.update(0.016);
}
```

This design can work completely fine for small projects. However, when entities have diverse capability combinations and hundreds of thousands of instances, issues can emerge:

- Non-moving entities may still carry unnecessary `vx/vy` fields depending on class design.
- Data and update logic are tightly coupled to each object.
- A system needing all entities' Positions must traverse objects and indirections.
- Adding new behaviors often produces sprawling inheritance trees or scattered mutations.
- Coordinating concurrent systems writing to the same data region becomes harder.

ECS shifts the perspective:

```text
Entity ID/handle    Components (data)           Systems (processing)
---------------     -----------------------      ------------------------
E-A ─────────────>  Position {x,y}               MovementSystem(dt)
    └─────────────>  Velocity {vx,vy}             -> reads Velocity
E-B ─────────────>  Position {x,y}               -> updates Position
E-C ─────────────>  Velocity {vx,vy}
E-D ─────────────>  Position {x,y}
    └─────────────>  Velocity {vx,vy}
```

**Entity is identity; component is data; system is the algorithm selecting and processing data.**

ECS is not automatically faster. Actual gains depend on layout, query pattern, locality, batch size, migration cost, and workload. This lab prioritizes sound architecture first, then measurement.

## 4. Distinguishing Entity, Component, and System

### 4.1. Entity: Identity That Does Not Directly Carry Position

We choose the handle:

```ts
export type Entity = Readonly<{
  index: number;
  generation: number;
}>;
```

`index` locates the slot inside the entity allocator; `generation` distinguishes successive entity lifetimes reusing the same slot.

Example:

```text
T0: spawn A -> { index: 2, generation: 1 }
T1: destroy A
T2: spawn B -> { index: 2, generation: 2 }
```

Storing only `index=2` would let stale reference A access B. Generation invalidates A's handle even though the index matches.

**Note:** the entity allocator's `index` is distinct from `denseSlot` in the Position/Velocity store; they can change independently.

### 4.2. Component: Small Data That Never Commands the World

```ts
export type Vec2 = Readonly<{
  x: number;
  y: number;
}>;

// Position and Velocity share the Vec2 shape,
// yet differ in meaning, units, and write permissions.
```

Large systems may define distinct branded types so the compiler prevents mixing position with velocity. In this small lab, method names `setPosition`/`setVelocity` and unit contracts distinguish them.

### 4.3. System: A Computation Pass

Movement System:

- Reads Velocity.
- Reads current Position.
- Computes new Position from dt.
- Writes new Position.
- Neither spawns/destroys nor removes components.
- Never modifies Velocity.
- Needs no knowledge of rendering or serialization.

This system can run every frame or every simulation tick per the application's time policy.

### 4.4. Separating Ownership Boundaries

```mermaid
flowchart TD
    A["Application / Demo"] --> B["World API"]
    B --> C["EntityManager: lifecycle + generation"]
    B --> D["SparseXY: Position"]
    B --> E["SparseXY: Velocity"]
    B --> F["Movement pass"]
    F --> D
    F --> E
    G["Tests / snapshots"] --> B
```

In the sample code, `World` acts as a facade owning the entity allocator and component stores. Callers must never mutate dense/sparse arrays directly.

## 5. Environment Setup

The lab uses TypeScript, a Node.js runtime supporting ES modules, and a TypeScript runner such as `tsx`. Use current Node.js/TypeScript versions that support the project rather than pinning one exact legacy version.

Create a dedicated practice project locally:

```text
ecs-movement-lab/
  package.json
  tsconfig.json
  src/
    ecs.ts
    demo.ts
  tests/
    ecs.test.ts
```

In the terminal of **your self-created example project**, you can run:

```bash
npm init -y
npm install --save-dev typescript tsx @types/node
```

Set `type: "module"` in `package.json` and add the corresponding scripts:

```json
{
  "type": "module",
  "scripts": {
    "demo": "tsx src/demo.ts",
    "test": "node --import tsx --test tests/ecs.test.ts",
    "typecheck": "tsc --noEmit"
  }
}
```

This is a **partial snippet to merge into your existing package.json**, not a replacement for all fields generated by `npm init`.

Reference `tsconfig.json`:

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "NodeNext",
    "moduleResolution": "NodeNext",
    "strict": true,
    "noEmit": true,
    "allowImportingTsExtensions": true,
    "types": ["node"],
    "skipLibCheck": true
  },
  "include": ["src/**/*.ts", "tests/**/*.ts"]
}
```

In the examples, imports use the `.ts` extension; `tsx` supports this syntax, and `allowImportingTsExtensions` combined with `noEmit` enables TypeScript type checking.

**No ECS framework installation is needed.** We build the minimal components ourselves to inspect data layout and invariants directly.

### 5.1. How to Assemble the Code Blocks

Sections 6–9 are **consecutive fragments of the same file `src/ecs.ts`** in order:

1. Entity/Vec2 declarations and validation utilities.
2. `EntityManager`.
3. `SparseXY`.
4. `World`.

Then create `src/demo.ts` and `tests/ecs.test.ts` per their corresponding sections. Do not paste the same class twice into a file.

### 5.2. Record a Baseline Before Optimizing

Simply having `World` run sequentially, match hand-calculated results, and pass tests completes the core part. Do not start with SIMD or threading; those techniques amplify risk before a working oracle exists.

## 6. Step 1 — Declaring Data Types and Runtime Checks

**File:** `src/ecs.ts` — opening section

```ts
export type Entity = Readonly<{
  index: number;
  generation: number;
}>;

export type Vec2 = Readonly<{
  x: number;
  y: number;
}>;

function assertFiniteVec2(x: number, y: number): void {
  if (!Number.isFinite(x) || !Number.isFinite(y)) {
    throw new RangeError("NON_FINITE_COMPONENT");
  }
}

function assertValidDt(dt: number): void {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("INVALID_DT");
  }
}
```

### 6.1. Why Validate at Runtime?

TypeScript's `number` includes `NaN`, `Infinity`, and negative numbers. A network payload can also violate types when a caller casts `unknown as Vec2`.

Without validation, a `NaN` velocity corrupts every subsequent update and spreads bugs far from their source.

### 6.2. Why Not Use `Float32Array` Yet?

A JavaScript `number` normally uses IEEE-754 binary64; `Float32Array` rounds to 32-bit precision. The lab prioritizes exact preservation within the finite domain first. Once tests pass, you can experiment with typed arrays to measure memory and locality.

### 6.3. Non-Finite Output Condition

Even when `x`, `vx`, and `dt` are all finite, `vx*dt` can overflow to `Infinity`. Therefore we must validate **computed outputs** as well, not inputs alone.

## 7. Step 2 — EntityManager and Generational Handles

`EntityManager` allocates entities, verifies handles, and recycles destroyed slots.

**File:** `src/ecs.ts` — continue after Step 1

```ts
class EntityManager {
  private readonly generations: number[] = [];
  private readonly alive: boolean[] = [];
  private readonly free: number[] = [];

  private liveCount = 0;

  get size(): number {
    return this.liveCount;
  }

  get capacity(): number {
    return this.generations.length;
  }

  create(): Entity {
    const recycled = this.free.pop();

    if (recycled !== undefined) {
      this.alive[recycled] = true;
      this.liveCount++;

      return Object.freeze({
        index: recycled,
        generation: this.generations[recycled]
      });
    }

    const index = this.generations.length;

    if (!Number.isSafeInteger(index)) {
      throw new RangeError("ENTITY_CAPACITY_EXHAUSTED");
    }

    this.generations.push(1);
    this.alive.push(true);
    this.liveCount++;

    return Object.freeze({
      index,
      generation: 1
    });
  }

  isAlive(entity: Entity): boolean {
    return entity !== null &&
      typeof entity === "object" &&
      Number.isSafeInteger(entity.index) &&
      entity.index >= 0 &&
      Number.isSafeInteger(entity.generation) &&
      entity.generation >= 1 &&
      this.alive[entity.index] === true &&
      this.generations[entity.index] ===
        entity.generation;
  }

  requireAlive(entity: Entity): void {
    if (!this.isAlive(entity)) {
      throw new Error("STALE_ENTITY");
    }
  }

  handleForIndex(index: number): Entity | undefined {
    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      this.alive[index] !== true
    ) {
      return undefined;
    }

    return Object.freeze({
      index,
      generation: this.generations[index]
    });
  }

  destroy(entity: Entity): void {
    this.requireAlive(entity);

    const index = entity.index;
    this.alive[index] = false;
    this.liveCount--;

    // Prevent generation wraparound to an older value,
    // which would resurrect stale handles.
    if (
      this.generations[index] <
      Number.MAX_SAFE_INTEGER
    ) {
      this.generations[index]++;
      this.free.push(index);
    }

    // Once generation range is exhausted, this slot is
    // permanently retired and never reused.
  }

  assertConsistency(): void {
    if (this.alive.length !== this.generations.length) {
      throw new Error("Invalid entity storage lengths");
    }

    let observedAlive = 0;

    for (let i = 0; i < this.alive.length; i++) {
      if (this.alive[i]) observedAlive++;

      if (
        !Number.isSafeInteger(this.generations[i]) ||
        this.generations[i] < 1
      ) {
        throw new Error("Invalid generation");
      }
    }

    if (observedAlive !== this.liveCount) {
      throw new Error("Wrong live entity count");
    }

    const seenFree = new Set<number>();

    for (const index of this.free) {
      if (
        !Number.isSafeInteger(index) ||
        index < 0 ||
        index >= this.alive.length ||
        this.alive[index] ||
        seenFree.has(index)
      ) {
        throw new Error("Corrupt free list");
      }
      seenFree.add(index);
    }
  }
}
```

### 7.1. Reading Each Invariant

- `generations[index]` holds the current generation or the final generation before slot retirement.
- `alive[index]` indicates whether the slot belongs to a living entity.
- `free` stores indices of destroyed slots eligible for reuse.
- `liveCount` counts living entities, not total allocated slots.
- A new entity takes a recycled slot with a **new generation**, rendering old handles invalid.
- Once generation reaches `Number.MAX_SAFE_INTEGER`, it stops incrementing and the slot stays out of `free` to prevent wraparound.

This is a pedagogical policy preventing handle resurrection; real engines may use fixed bit-widths for index/generation, retirement strategies, epochs, or different allocators.

### 7.2. Stale Handle Example

```text
create()         => { index: 0, generation: 1 }  // A
destroy(A)       => slot 0 free, generation=2
create()         => { index: 0, generation: 2 }  // B
isAlive(A)       => false
isAlive(B)       => true
```

Even though `A.index === B.index`, identities keyed by `(index,generation)` differ.

### 7.3. Why Not Let Callers Construct Raw Indices?

If an API exposed `world.setPosition(5, x, y)` without checking generation, a caller could accidentally mutate a newly spawned entity after slot 5 is reused. The public boundary takes `Entity` and checks `requireAlive`.

### 7.4. Should EntityManager Enumerate Entities?

In this lab, `handleForIndex` supports building snapshots and validating component stores. It only constructs handles for living indices without allocating new entities.

## 8. Step 3 — Component Store with Sparse-to-Dense Mapping

Each component store maintains:

- `denseEntities[d]`: entity index owning dense row `d`.
- `xs[d]` and `ys[d]`: column data at `d`.
- `sparse[entityIndex]`: `denseSlot + 1`.
- Value `0` in `sparse` means the entity lacks this component.

The `+1` offset prevents confusing valid dense slot `0` with "absent".

### 8.1. Illustration

```text
Entity indices:     0      1      2      3      4

denseEntities:     [4,     0,     3]
xs:                [10,   -2,     6]
ys:                [20,    1,     9]

sparse:            [2,     0,     0,     3,     1]
                    ^                       ^
          entity 0 at dense 1      entity 4 at dense 0

get(entityIndex=3):
  sparse[3]=3 -> dense slot=2
  denseEntities[2]=3 -> valid
  x=6, y=9
```

An entity without Position can still have Velocity in the other store.

### 8.2. A Store for Two-Dimensional Data

**File:** `src/ecs.ts` — continue after `EntityManager`

```ts
class SparseXY {
  private readonly denseEntities: number[] = [];
  private readonly xs: number[] = [];
  private readonly ys: number[] = [];
  private readonly sparse: number[] = [];

  constructor(private readonly label: string) {}

  get size(): number {
    return this.denseEntities.length;
  }

  has(index: number): boolean {
    const slotPlusOne = this.sparse[index] ?? 0;

    return slotPlusOne > 0 &&
      this.denseEntities[slotPlusOne - 1] === index;
  }

  get(index: number): Vec2 | undefined {
    if (!this.has(index)) return undefined;

    const slot = this.sparse[index] - 1;

    // Return a fresh object; do not expose internal arrays.
    return Object.freeze({
      x: this.xs[slot],
      y: this.ys[slot]
    });
  }

  upsert(index: number, x: number, y: number): void {
    assertFiniteVec2(x, y);

    if (this.has(index)) {
      const slot = this.sparse[index] - 1;
      this.xs[slot] = x;
      this.ys[slot] = y;
      return;
    }

    const slot = this.denseEntities.length;

    this.denseEntities.push(index);
    this.xs.push(x);
    this.ys.push(y);
    this.sparse[index] = slot + 1;
  }

  replace(index: number, x: number, y: number): void {
    assertFiniteVec2(x, y);

    if (!this.has(index)) {
      throw new Error("MISSING_" + this.label);
    }

    const slot = this.sparse[index] - 1;
    this.xs[slot] = x;
    this.ys[slot] = y;
  }

  remove(index: number): boolean {
    if (!this.has(index)) return false;

    const slot = this.sparse[index] - 1;
    const last = this.denseEntities.length - 1;

    if (slot !== last) {
      // Move the last dense row into the deleted slot.
      const movedEntity = this.denseEntities[last];

      this.denseEntities[slot] = movedEntity;
      this.xs[slot] = this.xs[last];
      this.ys[slot] = this.ys[last];

      // Moved entity's sparse mapping must be updated.
      this.sparse[movedEntity] = slot + 1;
    }

    this.denseEntities.pop();
    this.xs.pop();
    this.ys.pop();
    this.sparse[index] = 0;

    return true;
  }

  entityAtDense(slot: number): number {
    if (
      !Number.isSafeInteger(slot) ||
      slot < 0 ||
      slot >= this.size
    ) {
      throw new RangeError("INVALID_DENSE_SLOT");
    }

    return this.denseEntities[slot];
  }

  assertConsistency(
    isLiveIndex: (index: number) => boolean
  ): void {
    if (
      this.denseEntities.length !== this.xs.length ||
      this.denseEntities.length !== this.ys.length
    ) {
      throw new Error(this.label + ": column length mismatch");
    }

    const seen = new Set<number>();

    for (let d = 0; d < this.size; d++) {
      const index = this.denseEntities[d];

      if (
        !Number.isSafeInteger(index) ||
        index < 0 ||
        seen.has(index) ||
        !isLiveIndex(index) ||
        this.sparse[index] !== d + 1 ||
        !Number.isFinite(this.xs[d]) ||
        !Number.isFinite(this.ys[d])
      ) {
        throw new Error(this.label + ": corrupt dense mapping");
      }

      seen.add(index);
    }

    for (let index = 0; index < this.sparse.length; index++) {
      const slotPlusOne = this.sparse[index] ?? 0;

      if (slotPlusOne === 0) continue;

      if (
        !Number.isSafeInteger(slotPlusOne) ||
        slotPlusOne <= 0 ||
        slotPlusOne > this.size ||
        this.denseEntities[slotPlusOne - 1] !== index
      ) {
        throw new Error(this.label + ": corrupt sparse mapping");
      }
    }
  }
}
```

### 8.3. Why Use Multiple Arrays Instead of an Array of Objects?

`denseEntities`, `xs`, and `ys` are three separate columns. When a system only needs the X coordinate across many entities, it can scan `xs` without touching other fields.

In this demo, JavaScript `number[]` does **not guarantee** compact contiguous numeric storage like `Float64Array`. This layout is logical SoA for learning mapping and ownership. Once verified correct, you can switch to typed arrays to study locality.

### 8.4. Adding vs. Replacing

- If an entity lacks the component, `upsert` appends a new dense row.
- If it already has one, `upsert` overwrites `x`/`y` at the existing slot.
- `replace` is permitted only when the component already exists, preventing accidental component creation inside the Movement System.

Avoiding new component creation during `step` preserves component counts.

### 8.5. How Does Swap-Remove Work?

Before:

```text
dense slot:      0        1        2
entity:          5        9        12
x:             100      200       300
sparse[5] = 1, sparse[9] = 2, sparse[12] = 3
```

Remove entity 9:

```text
Move last row (entity 12) into slot 1:

dense slot:      0        1
entity:          5       12
x:             100      300
sparse[5] = 1, sparse[9] = 0, sparse[12] = 2
```

Forgetting to update `sparse[12]` causes reads for entity 12 to land on the wrong slot or fail. Tests cannot merely compare sums of `x`: a bug can scramble mappings while leaving sums identical.

### 8.6. Operation Costs (Structural Averages)

| Operation | Expected Cost | Notes |
| --- | --- | --- |
| `has(index)` | O(1) | Sparse lookup |
| `get(index)` | O(1) | Returns value copy |
| `upsert(index)` | O(1) amortized | Arrays may grow |
| `remove(index)` | O(1) | Swap-remove; order not preserved |
| Iterate dense rows | O(component count) | No need to scan every entity |
| Validate entire store | O(capacity + component count) | Intended for tests/debugging |

Never treat dense order as a stable API order: swap-remove arbitrarily relocates the last entity.


## 9. Step 4 — World API Bringing the Pieces Together

`World` is the lab's public boundary. It owns three responsibilities:

1. Verify an entity is alive before accessing components.
2. Let callers add/remove/read Position and Velocity via handles.
3. Execute the Movement System, queries, and invariant checks.

`EntityManager` and `SparseXY` remain unexported.

### 9.1. Types for Queries and Snapshots

**File:** `src/ecs.ts` — continue

```ts
export type MovingEntity = Readonly<{
  entity: Entity;
  position: Vec2;
  velocity: Vec2;
}>;

export type EntitySnapshot = Readonly<{
  entity: Entity;
  position: Vec2 | undefined;
  velocity: Vec2 | undefined;
}>;
```

`MovingEntity` is a caller-facing record, not a direct pointer into component storage. Every returned `Vec2` is a copied object.

### 9.2. World Definition

**File:** `src/ecs.ts` — continue immediately after section 9.1 declarations

```ts
export class World {
  private readonly entities = new EntityManager();
  private readonly positions = new SparseXY("POSITION");
  private readonly velocities = new SparseXY("VELOCITY");

  get entityCount(): number {
    return this.entities.size;
  }

  get positionCount(): number {
    return this.positions.size;
  }

  get velocityCount(): number {
    return this.velocities.size;
  }

  createEntity(): Entity {
    return this.entities.create();
  }

  isAlive(entity: Entity): boolean {
    return this.entities.isAlive(entity);
  }

  destroyEntity(entity: Entity): void {
    this.entities.requireAlive(entity);

    // Clean up all components before recycling the slot.
    this.positions.remove(entity.index);
    this.velocities.remove(entity.index);
    this.entities.destroy(entity);
  }

  setPosition(
    entity: Entity,
    x: number,
    y: number
  ): void {
    this.entities.requireAlive(entity);
    this.positions.upsert(entity.index, x, y);
  }

  setVelocity(
    entity: Entity,
    vx: number,
    vy: number
  ): void {
    this.entities.requireAlive(entity);
    this.velocities.upsert(entity.index, vx, vy);
  }

  getPosition(entity: Entity): Vec2 | undefined {
    this.entities.requireAlive(entity);
    return this.positions.get(entity.index);
  }

  getVelocity(entity: Entity): Vec2 | undefined {
    this.entities.requireAlive(entity);
    return this.velocities.get(entity.index);
  }

  removePosition(entity: Entity): boolean {
    this.entities.requireAlive(entity);
    return this.positions.remove(entity.index);
  }

  removeVelocity(entity: Entity): boolean {
    this.entities.requireAlive(entity);
    return this.velocities.remove(entity.index);
  }

  queryMoving(): MovingEntity[] {
    const driver =
      this.positions.size <= this.velocities.size
        ? this.positions
        : this.velocities;

    const result: MovingEntity[] = [];

    for (let d = 0; d < driver.size; d++) {
      const index = driver.entityAtDense(d);
      const position = this.positions.get(index);
      const velocity = this.velocities.get(index);

      if (position === undefined ||
          velocity === undefined) {
        continue;
      }

      const entity = this.entities.handleForIndex(index);

      if (entity === undefined) {
        throw new Error("ORPHAN_COMPONENT");
      }

      result.push(Object.freeze({
        entity,
        position,
        velocity
      }));
    }

    return result;
  }

  step(dt: number): number {
    assertValidDt(dt);

    const driver =
      this.positions.size <= this.velocities.size
        ? this.positions
        : this.velocities;

    // Phase 1: compute only. Do not mutate Position yet.
    const pending: Array<{
      index: number;
      x: number;
      y: number;
    }> = [];

    for (let d = 0; d < driver.size; d++) {
      const index = driver.entityAtDense(d);
      const position = this.positions.get(index);
      const velocity = this.velocities.get(index);

      if (position === undefined ||
          velocity === undefined) {
        continue;
      }

      const x = position.x + velocity.x * dt;
      const y = position.y + velocity.y * dt;

      if (!Number.isFinite(x) || !Number.isFinite(y)) {
        throw new RangeError("NON_FINITE_POSITION");
      }

      pending.push({ index, x, y });
    }

    // Phase 2: commit once ALL computations validate.
    for (const update of pending) {
      this.positions.replace(
        update.index,
        update.x,
        update.y
      );
    }

    return pending.length;
  }

  snapshot(): EntitySnapshot[] {
    const result: EntitySnapshot[] = [];

    // Ascending index gives snapshots deterministic allocator order
    // rather than dense-slot order.
    for (let i = 0; i < this.entities.capacity; i++) {
      const entity = this.entities.handleForIndex(i);

      if (entity === undefined) continue;

      result.push(Object.freeze({
        entity,
        position: this.positions.get(i),
        velocity: this.velocities.get(i)
      }));
    }

    return result;
  }

  assertConsistency(): void {
    this.entities.assertConsistency();

    const isLiveIndex = (index: number) =>
      this.entities.handleForIndex(index) !== undefined;

    this.positions.assertConsistency(isLiveIndex);
    this.velocities.assertConsistency(isLiveIndex);
  }
}
```

### 9.3. Why Pick the Smaller Store to Drive Queries?

An entity belongs to the intersection when it has **both Position and Velocity**. Suppose:

- Position has 100,000 entities.
- Velocity has 500 entities.
- Only 300 entities have both.

Iterating 500 Velocity rows and checking Position saves work compared to scanning 100,000 Position rows.

With `P` Positions and `V` Velocities:

\[
T_{\mathrm{query}}\in O(\min(P,V))
\]

when store `has/get` is O(1) on average and metadata is consistent. That is why `World` chooses the smaller driver.

This optimization does not alter the **result set**, though it can alter iteration order. In this lab, `queryMoving()` **promises no specific order**. If an API demands stable ordering, sort by entity index/generation or a published ordering key at the boundary, at extra cost.

### 9.4. Why Does the Movement System Have Two Phases?

Faster code might write directly:

```ts
// Risk illustration, NOT code inside World:
for (const moving of world.queryMoving()) {
  const x = moving.position.x +
    moving.velocity.x * dt;

  world.setPosition(
    moving.entity, x, moving.position.y
  );
}
```

If the 100th entity produces Infinity, the previous 99 entities have already been mutated. Under the lab's **all-or-nothing** `step` contract, that is a bug.

In `World.step`:

1. Compute and validate all outputs.
2. If any non-finite value occurs, throw before committing.
3. Once every output validates, write every Position.
4. Return the count of updated entities.

Staging everything creates a `pending` array of O(moving entities) and allocations. This is a **correctness-vs-memory tradeoff**. Real game engines can use reusable scratch buffers with explicit ownership, double buffering, or publish different non-atomic step semantics if appropriate.

### 9.5. Conditions Making Two-Phase Commit Safe

In this demo:

- `World.step` runs synchronously.
- `pending` and the stores are private.
- No external callback can mutate World between the two phases.
- `replace` does not resize arrays when the component already exists.
- Inputs are finite and outputs are pre-validated.
- No concurrent worker writes to storage.

If moving World to multithreading or letting systems invoke callbacks between phases, you need locks, epochs, transactions, or command buffers/barriers; two `for` loops alone do not guarantee atomicity.

### 9.6. Why Doesn't Snapshot Expose Sparse/Dense Indices?

`World.snapshot()` is a read format for demos and debugging. It returns `{entity, position, velocity}` by entity index, keeping `undefined` for absent components. Callers never receive `denseSlot` and cannot mutate `xs/ys` through snapshots.

Production APIs may provide non-copying iterators or read-only views with explicit lifetimes, but must document aliasing contracts and invalidate views on structural changes. The lab deliberately chooses safe, easy-to-test value snapshots.

## 10. Step 5 — Running the Demo with Hand-Calculated Results

**File:** `src/demo.ts`

```ts
import { World } from "./ecs.ts";

const world = new World();

// A: has both Position and Velocity.
const a = world.createEntity();
world.setPosition(a, 0, 0);
world.setVelocity(a, 2, -1);

// B: has Position only (stationary).
const b = world.createEntity();
world.setPosition(b, 10, 10);

// C: has Velocity only, no Position yet.
const c = world.createEntity();
world.setVelocity(c, 1, 1);

// D: has both components.
const d = world.createEntity();
world.setPosition(d, -5, 2);
world.setVelocity(d, 0, 3);

console.log("Before:", world.snapshot());
console.log("Moving:", world.queryMoving().length);
console.log("Updated:", world.step(0.5));

console.log("A:", world.getPosition(a));
console.log("B:", world.getPosition(b));
console.log("C:", world.getPosition(c));
console.log("D:", world.getPosition(d));

world.assertConsistency();

// B gets Velocity; it will start moving next step.
world.setVelocity(b, -2, 0);
console.log("Updated next:", world.step(1));

console.log("A after 1 more second:", world.getPosition(a));
console.log("B after 1 more second:", world.getPosition(b));
console.log("D after 1 more second:", world.getPosition(d));

// A keeps Position yet stops moving.
world.removeVelocity(a);
console.log("Updated after stopping A:", world.step(1));

console.log("A stopped:", world.getPosition(a));
console.log("B moving:", world.getPosition(b));
console.log("D moving:", world.getPosition(d));

world.destroyEntity(d);
const e = world.createEntity();

console.log("D alive?", world.isAlive(d));
console.log("E:", e);
console.log("E position before attach:", world.getPosition(e));

world.assertConsistency();
console.log("After lifecycle changes:", world.snapshot());
```

Run inside the lab project:

```bash
npm run demo
```

### 10.1. Core Expected Output

Right after `step(0.5)`:

```text
Moving: 2
Updated: 2

A: { x: 1, y: -0.5 }
B: { x: 10, y: 10 }
C: undefined
D: { x: -5, y: 3.5 }
```

After `world.setVelocity(b,-2,0)` then `step(1)`:

```text
Updated next: 3

A after 1 more second: { x: 3, y: -1.5 }
B after 1 more second: { x: 8, y: 10 }
D after 1 more second: { x: -5, y: 6.5 }
```

After `removeVelocity(a)` and `step(1)`:

```text
Updated after stopping A: 2

A stopped: { x: 3, y: -1.5 }
B moving: { x: 6, y: 10 }
D moving: { x: -5, y: 9.5 }
```

`World.destroyEntity(d)` must make `isAlive(d) === false`. In this exact demo sequence, `createEntity()` immediately afterward reuses D's slot with a higher generation. E **does not** inherit D's Position or Velocity.

### 10.2. Hand Calculation Before Running

For A:

\[
x'=0+2\cdot 0.5=1
\]

\[
y'=0+(-1)\cdot0.5=-0.5
\]

For D:

\[
x'=-5+0\cdot0.5=-5
\]

\[
y'=2+3\cdot0.5=3.5
\]

B lacks Velocity. C lacks Position. Hence neither is a moving entity in the first frame.

### 10.3. Exploring Queries by Changing Configurations

Try:

- Remove Velocity from D — how many entities remain in the query?
- Add Position to C — by how much does the query count rise?
- Remove A's Position while keeping Velocity — does A still move?
- After destroying B, do any of B's Position/Velocity entries remain in the stores?
- Does calling `world.step(0)` alter any values?

Predict outputs via set intersection before running.

## 11. Step 6 — Building Automated Tests

**File:** `tests/ecs.test.ts`

This section uses `node:test` and `node:assert/strict`. Place the import block and tests below in order to complete the file. Each test creates a fresh `World`, avoiding shared state.

### 11.1. Movement Formula Test

```ts
import test from "node:test";
import assert from "node:assert/strict";
import { World } from "../src/ecs.ts";

test("moves entity with Position and Velocity", () => {
  const world = new World();
  const e = world.createEntity();

  world.setPosition(e, 1, 2);
  world.setVelocity(e, 4, -2);

  const updated = world.step(0.5);

  assert.equal(updated, 1);
  assert.deepEqual(world.getPosition(e), {
    x: 3,
    y: 1
  });
  assert.deepEqual(world.getVelocity(e), {
    x: 4,
    y: -2
  });

  assert.equal(world.entityCount, 1);
  assert.equal(world.positionCount, 1);
  assert.equal(world.velocityCount, 1);
  world.assertConsistency();
});
```

Hand check: \((1,2)+(4,-2)\times0.5=(3,1)\).

### 11.2. Missing-Component Entities Test

```ts
test("does not move incomplete entities", () => {
  const world = new World();

  const onlyPosition = world.createEntity();
  world.setPosition(onlyPosition, 10, 20);

  const onlyVelocity = world.createEntity();
  world.setVelocity(onlyVelocity, 3, 4);

  const empty = world.createEntity();

  assert.equal(world.queryMoving().length, 0);
  assert.equal(world.step(1), 0);
  assert.deepEqual(world.getPosition(onlyPosition), {
    x: 10,
    y: 20
  });
  assert.equal(world.getPosition(onlyVelocity), undefined);
  assert.equal(world.getPosition(empty), undefined);

  assert.equal(world.entityCount, 3);
  assert.equal(world.positionCount, 1);
  assert.equal(world.velocityCount, 1);
  world.assertConsistency();
});
```

This is a key test: living entity count or Position count must never be substituted for moving entity count.

### 11.3. Query Driver Test When Velocity Is Smaller

```ts
test("query works when Velocity set is smaller", () => {
  const world = new World();

  const a = world.createEntity();
  const b = world.createEntity();
  const c = world.createEntity();

  world.setPosition(a, 1, 0);
  world.setPosition(b, 2, 0);
  world.setPosition(c, 3, 0);
  world.setVelocity(c, 10, 0);

  assert.equal(world.positionCount, 3);
  assert.equal(world.velocityCount, 1);
  assert.equal(world.queryMoving().length, 1);
  assert.equal(world.step(2), 1);

  assert.deepEqual(world.getPosition(a), { x: 1, y: 0 });
  assert.deepEqual(world.getPosition(b), { x: 2, y: 0 });
  assert.deepEqual(world.getPosition(c), { x: 23, y: 0 });
});
```

### 11.4. Converse Test: Position Is Smaller

```ts
test("query works when Position set is smaller", () => {
  const world = new World();

  const a = world.createEntity();
  const b = world.createEntity();
  const c = world.createEntity();

  world.setVelocity(a, 1, 0);
  world.setVelocity(b, 2, 0);
  world.setVelocity(c, 3, 0);
  world.setPosition(b, 10, 10);

  assert.equal(world.positionCount, 1);
  assert.equal(world.velocityCount, 3);
  assert.equal(world.step(3), 1);

  assert.deepEqual(world.getPosition(b), {
    x: 16,
    y: 10
  });
});
```

These two tests in sections 11.3–11.4 force the implementation to compute the store intersection accurately regardless of which driver is picked.

### 11.5. Upsert Does Not Inflate Counts

```ts
test("upsert replaces instead of duplicating", () => {
  const world = new World();
  const e = world.createEntity();

  world.setPosition(e, 1, 2);
  world.setPosition(e, 5, 6);

  world.setVelocity(e, 1, 1);
  world.setVelocity(e, -2, 3);

  assert.equal(world.positionCount, 1);
  assert.equal(world.velocityCount, 1);
  assert.deepEqual(world.getPosition(e), { x: 5, y: 6 });
  assert.deepEqual(world.getVelocity(e), { x: -2, y: 3 });

  assert.equal(world.step(1), 1);
  assert.deepEqual(world.getPosition(e), { x: 3, y: 9 });
  world.assertConsistency();
});
```

### 11.6. `dt=0` and Invalid Input Test

```ts
test("rejects invalid dt and preserves state", () => {
  const world = new World();
  const e = world.createEntity();

  world.setPosition(e, 2, 4);
  world.setVelocity(e, 3, 5);

  assert.equal(world.step(0), 1);
  assert.deepEqual(world.getPosition(e), { x: 2, y: 4 });

  for (const dt of [-1, NaN, Infinity, -Infinity]) {
    assert.throws(
      () => world.step(dt),
      { name: "RangeError", message: "INVALID_DT" }
    );
  }

  assert.deepEqual(world.getPosition(e), { x: 2, y: 4 });
});
```

### 11.7. Reject Non-Finite Components Test

```ts
test("rejects non-finite component values", () => {
  const world = new World();
  const e = world.createEntity();

  assert.throws(
    () => world.setPosition(e, NaN, 0),
    { name: "RangeError", message: "NON_FINITE_COMPONENT" }
  );

  assert.throws(
    () => world.setVelocity(e, Infinity, 0),
    { name: "RangeError", message: "NON_FINITE_COMPONENT" }
  );

  assert.equal(world.positionCount, 0);
  assert.equal(world.velocityCount, 0);
});
```

### 11.8. No Partial Commit on Overflow Test

```ts
test("step is all-or-nothing on non-finite output", () => {
  const world = new World();

  const first = world.createEntity();
  const second = world.createEntity();

  world.setPosition(first, 1, 1);
  world.setVelocity(first, 1, 1);

  world.setPosition(second, 0, 0);
  world.setVelocity(second, Number.MAX_VALUE, 0);

  // 2 * Number.MAX_VALUE -> Infinity.
  assert.throws(
    () => world.step(2),
    { name: "RangeError", message: "NON_FINITE_POSITION" }
  );

  // First was computed earlier yet NOT committed.
  assert.deepEqual(world.getPosition(first), {
    x: 1,
    y: 1
  });
  assert.deepEqual(world.getPosition(second), {
    x: 0,
    y: 0
  });
  world.assertConsistency();
});
```

If `World.step` wrote Position in place during iteration, this test would catch the bug because the first entity would move despite the second overflowing.

### 11.9. Snapshot Independence Test

```ts
test("read snapshots are not mutable store aliases", () => {
  const world = new World();
  const e = world.createEntity();

  world.setPosition(e, 10, 20);
  world.setVelocity(e, 2, 0);

  const oldPosition = world.getPosition(e);
  const oldSnapshot = world.snapshot();

  assert.deepEqual(oldPosition, { x: 10, y: 20 });

  world.step(1);

  assert.deepEqual(oldPosition, { x: 10, y: 20 });
  assert.deepEqual(oldSnapshot[0].position, {
    x: 10,
    y: 20
  });
  assert.deepEqual(world.getPosition(e), {
    x: 12,
    y: 20
  });
});
```

### 11.10. Entity Generation and Cleanup Test

```ts
test("stale entity handle cannot access reused slot", () => {
  const world = new World();
  const a = world.createEntity();

  world.setPosition(a, 10, 20);
  world.setVelocity(a, 1, 1);

  world.destroyEntity(a);
  assert.equal(world.isAlive(a), false);
  assert.equal(world.entityCount, 0);
  assert.equal(world.positionCount, 0);
  assert.equal(world.velocityCount, 0);

  const b = world.createEntity();

  assert.equal(b.index, a.index);
  assert.notEqual(b.generation, a.generation);
  assert.equal(world.isAlive(b), true);
  assert.equal(world.getPosition(b), undefined);
  assert.equal(world.getVelocity(b), undefined);

  assert.throws(
    () => world.getPosition(a),
    { message: "STALE_ENTITY" }
  );
  assert.throws(
    () => world.setVelocity(a, 9, 9),
    { message: "STALE_ENTITY" }
  );

  world.assertConsistency();
});
```

### 11.11. Swap-Remove Mapping Preservation Test

```ts
test("swap-remove preserves components by entity ID", () => {
  const world = new World();

  const a = world.createEntity();
  const b = world.createEntity();
  const c = world.createEntity();

  world.setPosition(a, 100, 1);
  world.setPosition(b, 200, 2);
  world.setPosition(c, 300, 3);

  world.setVelocity(a, 1, 0);
  world.setVelocity(b, 10, 0);
  world.setVelocity(c, -2, 0);

  // B sits in the middle dense slot; removing B shifts C's row.
  assert.equal(world.removePosition(b), true);
  assert.equal(world.removePosition(b), false);

  assert.deepEqual(world.getPosition(a), { x: 100, y: 1 });
  assert.equal(world.getPosition(b), undefined);
  assert.deepEqual(world.getPosition(c), { x: 300, y: 3 });

  assert.equal(world.positionCount, 2);
  assert.equal(world.step(1), 2);

  assert.deepEqual(world.getPosition(a), { x: 101, y: 1 });
  assert.deepEqual(world.getPosition(c), { x: 298, y: 3 });
  world.assertConsistency();
});
```

### 11.12. Destroying One Entity Preserves Surviving Rows

```ts
test("destroying one entity preserves surviving rows", () => {
  const world = new World();

  const a = world.createEntity();
  const b = world.createEntity();
  const c = world.createEntity();

  for (const [entity, x] of [
    [a, 10], [b, 20], [c, 30]
  ] as const) {
    world.setPosition(entity, x, 0);
    world.setVelocity(entity, 2, 0);
  }

  world.destroyEntity(b);

  assert.equal(world.entityCount, 2);
  assert.equal(world.positionCount, 2);
  assert.equal(world.velocityCount, 2);
  assert.equal(world.step(1), 2);

  assert.deepEqual(world.getPosition(a), { x: 12, y: 0 });
  assert.deepEqual(world.getPosition(c), { x: 32, y: 0 });
  assert.equal(world.isAlive(b), false);
  world.assertConsistency();
});
```

### 11.13. Query and Snapshot Counts Test

```ts
test("query and snapshots use live entities only", () => {
  const world = new World();

  const a = world.createEntity();
  const b = world.createEntity();
  const c = world.createEntity();

  world.setPosition(a, 1, 0);
  world.setVelocity(a, 1, 0);
  world.setPosition(b, 2, 0);
  world.setVelocity(c, 2, 0);

  assert.equal(world.entityCount, 3);
  assert.equal(world.positionCount, 2);
  assert.equal(world.velocityCount, 2);
  assert.equal(world.queryMoving().length, 1);
  assert.equal(world.snapshot().length, 3);

  world.destroyEntity(a);

  assert.equal(world.entityCount, 2);
  assert.equal(world.queryMoving().length, 0);
  assert.equal(world.snapshot().length, 2);
  world.assertConsistency();
});
```

### 11.14. Running Existing Tests

```bash
npm test
npm run typecheck
```

Passing means all assertions succeed. If a test fails, read the output and inspect the violated invariant. Never alter expected values to force a test green while the lab's formulas/contracts remain unchanged.


## 12. Step 7 — Property-Based Testing and Reference Model

Hand-calculated unit tests form the foundation. To uncover mapping bugs triggered only after many create/add/remove/destroy operations, we build a reference model **simpler than ECS**: a `Map` keyed by `index:generation`.

### 12.1. Sparse-Set-Free Reference Model

**File:** `tests/ecs.test.ts` — continue after Section 11 tests

```ts
type RefVec = Readonly<{ x: number; y: number }>;

type RefRow = {
  index: number;
  generation: number;
  position: RefVec | undefined;
  velocity: RefVec | undefined;
};

function refKey(
  entity: Readonly<{
    index: number;
    generation: number;
  }>
): string {
  return entity.index + ":" + entity.generation;
}

function referenceAdvance(
  rows: Map<string, RefRow>,
  dt: number
): number {
  let updated = 0;

  for (const row of rows.values()) {
    if (
      row.position === undefined ||
      row.velocity === undefined
    ) {
      continue;
    }

    const x = row.position.x + row.velocity.x * dt;
    const y = row.position.y + row.velocity.y * dt;

    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new Error("Reference overflow");
    }

    row.position = { x, y };
    updated++;
  }

  return updated;
}

function assertWorldMatchesReference(
  world: World,
  reference: Map<string, RefRow>
): void {
  const actual = world.snapshot();
  const observed = new Set<string>();

  assert.equal(world.entityCount, reference.size);
  assert.equal(actual.length, reference.size);

  for (const value of actual) {
    const key = refKey(value.entity);

    assert.equal(observed.has(key), false);
    observed.add(key);

    const expected = reference.get(key);

    if (expected === undefined) {
      throw new Error("Unexpected entity " + key);
    }

    assert.deepEqual(value.position, expected.position);
    assert.deepEqual(value.velocity, expected.velocity);
  }

  assert.equal(observed.size, reference.size);
  world.assertConsistency();
}
```

If `SparseXY` skews an entity→dense mapping, the Map-based model catches the bug even when total component counts stay identical.

### 12.2. Seeded Data Generator

```ts
function seededRandom(seed: number): () => number {
  let state = seed >>> 0;

  return () => {
    state = (
      Math.imul(1664525, state) + 1013904223
    ) >>> 0;

    return state / 4294967296;
  };
}

function randomInt(
  random: () => number,
  min: number,
  max: number
): number {
  return min + Math.floor(
    random() * (max - min + 1)
  );
}
```

This generator is for **reproducible fixtures**, not cryptography. Record the seed and sequence whenever a failure appears.

### 12.3. Generating Operation Sequences and Cross-Checking

```ts
test("randomized operations preserve ECS invariants", () => {
  for (let seed = 0; seed < 30; seed++) {
    const random = seededRandom(seed);
    const world = new World();
    const reference = new Map<string, RefRow>();

    const live: Array<{
      index: number;
      generation: number;
    }> = [];

    for (let i = 0; i < 150; i++) {
      const action = randomInt(random, 0, 6);

      if (live.length === 0 || action === 0) {
        const entity = world.createEntity();

        live.push(entity);
        reference.set(refKey(entity), {
          index: entity.index,
          generation: entity.generation,
          position: undefined,
          velocity: undefined
        });

        assertWorldMatchesReference(world, reference);
        continue;
      }

      const chosen = live[
        randomInt(random, 0, live.length - 1)
      ];

      const row = reference.get(refKey(chosen));

      if (row === undefined) {
        throw new Error("Broken reference generator");
      }

      if (action === 1) {
        const x = randomInt(random, -50, 50);
        const y = randomInt(random, -50, 50);

        world.setPosition(chosen, x, y);
        row.position = { x, y };
      } else if (action === 2) {
        const vx = randomInt(random, -5, 5);
        const vy = randomInt(random, -5, 5);

        world.setVelocity(chosen, vx, vy);
        row.velocity = { x: vx, y: vy };
      } else if (action === 3) {
        world.removePosition(chosen);
        row.position = undefined;
      } else if (action === 4) {
        world.removeVelocity(chosen);
        row.velocity = undefined;
      } else if (action === 5) {
        const expected = referenceAdvance(
          reference, 0.5
        );
        const actual = world.step(0.5);

        assert.equal(actual, expected);
      } else {
        world.destroyEntity(chosen);
        reference.delete(refKey(chosen));

        const at = live.findIndex(
          (e) => refKey(e) === refKey(chosen)
        );

        if (at < 0) {
          throw new Error("Broken live set");
        }

        live.splice(at, 1);
        assert.equal(world.isAlive(chosen), false);
      }

      assertWorldMatchesReference(world, reference);
    }
  }
});
```

The test generates 30 × 150 operations mixing create/destroy, attaching/removing components, and stepping. It still does not cover every state or concurrency; add dedicated tests for overflow, stale handles, mid-system structural changes, and numeric precision.

### 12.4. Properties to Watch

- **Conservation:** `snapshot().length === entityCount`.
- **Uniqueness:** no two snapshot rows share the same `index:generation`.
- **Component ownership:** components live only on living entities.
- **Position update:** whenever Position and Velocity exist, each step updates Position per the formula.
- **No implicit component:** when either component is missing, `step` never creates it automatically.
- **No cross-entity aliasing:** deleting/swapping one row never alters another entity's components.
- **Stale invalidation:** old handles are always rejected.
- **Snapshot isolation:** previously read values do not change upon subsequent World mutations.
- **Atomic failure:** non-finite computations commit no Position changes.

### 12.5. Interpreting Test Failures

When a test fails on seed `N`, re-run only that seed and log the operation schedule in dev; never edit implementation and oracle simultaneously just to turn tests green. If both models share the same wrong calculation or misread the contract, rely on independent hand-calculated fixtures from Section 2.

## 13. Step 8 — Complexity Analysis

Let:

- `E`: count of living entities.
- `P`: count of entities with Position.
- `V`: count of entities with Velocity.
- `M`: count of entities with both Position and Velocity, `M ≤ min(P,V)`.

| Operation | Expected Time | Notes |
| --- | --- | --- |
| Create entity | O(1) amortized | Grow allocator or reuse free list |
| Destroy entity | O(1) amortized | Remove from at most two component stores |
| Add/set component | O(1) amortized | Append or replace dense row |
| Get component | O(1) | Sparse index and snapshot copy |
| Remove component | O(1) | Swap-remove; dense order not kept |
| Query moving | O(min(P,V)) | Scan smaller store, look up the other |
| Step | O(min(P,V)) | O(M) pending updates |
| Snapshot | O(capacity + E) | Scan historical slots |
| Assert consistency | O(capacity + P + V) | Intended for tests/debugging |

### 13.1. Why Does `step` Still Allocate?

We keep a `pending` array to enforce **all-or-nothing** semantics on arithmetic overflow. That incurs O(M) temporary memory; `get` also allocates `Vec2` objects.

An engine version can write into reusable scratch typed arrays or double buffers, given clear ownership and lifecycle tests. Never silently drop validation or staging for speed if the contract still mandates an atomic step.

### 13.2. Sparse Arrays Can Grow With High Entity Indices

`SparseXY.sparse` is indexed by `entity.index`; its length tracks the highest entity index ever attached to that component, not merely the active count. Under heavy entity churn, this presents a memory tradeoff.

Production engines may use paged sparse arrays, sparse maps, or custom allocators/compaction. Do not commit to one before profiling and checking memory budgets.

### 13.3. Intersection-Based Queries

If `P=100,000` and `V=200`, iterating 200 Velocity rows instead of 100,000 Position rows cuts lookup counts dramatically. Yet locality, JS array representations, and temporary objects still matter. Measure with numbers instead of assuming asymptotic complexity decides everything.

## 14. Step 9 — Fair Comparative Benchmarking

ECS is not automatically faster than an object array. Benchmarks must compare **identical work** on identical inputs with identical numeric and error semantics.

### 14.1. AoS Reference for an All-Moving Workload

```ts
type MovingObject = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

function stepAoS(
  objects: MovingObject[],
  dt: number
): number {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("INVALID_DT");
  }

  const pending: Array<{ x: number; y: number }> = [];

  for (const obj of objects) {
    const x = obj.x + obj.vx * dt;
    const y = obj.y + obj.vy * dt;

    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new RangeError("NON_FINITE_POSITION");
    }

    pending.push({ x, y });
  }

  for (let i = 0; i < objects.length; i++) {
    objects[i].x = pending[i].x;
    objects[i].y = pending[i].y;
  }

  return objects.length;
}
```

The baseline also stages all outputs before commit. However, it omits optional components, generational handles, and query overhead. Thus it only benchmarks an **all-entities-moving** subset, not the overall speed of ECS.

### 14.2. Measurement Scopes to Distinguish

| Scope | Included in Elapsed Time | Question Answered |
| --- | --- | --- |
| Kernel-only | Computing Positions once data is prepared | Is the loop/layout faster? |
| World-step | Query + compute + stage + commit | How costly is the Movement System? |
| Boundary-inclusive | Spawn, attach, pack/unpack, snapshot | Which representation fits the workload? |
| End-to-end | Parse → simulate → serialize/render/commit | Does user-facing latency improve? |

If an API receives JSON, steps once, and returns JSON, constructing the World can dominate runtime. In a game loop running thousands of frames on the same ECS, setup costs amortize away.

### 14.3. Optional Benchmark Script

To experiment empirically, create a separate `src/benchmark.ts` inside the lab project. The remaining fragments in section 14 assemble into **one file** in order.

```ts
import { performance } from "node:perf_hooks";
import { World, type Entity } from "./ecs.ts";

type ObjectRow = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

function fixture(n: number): ObjectRow[] {
  return Array.from({ length: n }, (_, i) => ({
    x: i * 0.01,
    y: i * 0.02,
    vx: (i % 7) * 0.1,
    vy: -(i % 5) * 0.1
  }));
}

function createWorld(rows: readonly ObjectRow[]) {
  const world = new World();
  const handles: Entity[] = [];

  for (const row of rows) {
    const e = world.createEntity();
    world.setPosition(e, row.x, row.y);
    world.setVelocity(e, row.vx, row.vy);
    handles.push(e);
  }

  return { world, handles };
}
```

Include `stepAoS` inside `benchmark.ts` once; copy the exact function from section 14.1 or import it from a module.

```ts
function measure(
  name: string,
  n: number,
  frames: number,
  dt: number,
  mode: "aos" | "ecs"
) {
  const input = fixture(n);
  const aos = input.map((item) => ({ ...item }));
  const { world, handles } = createWorld(input);

  const started = performance.now();
  let updatedTotal = 0;

  for (let i = 0; i < frames; i++) {
    updatedTotal += mode === "aos"
      ? stepAoS(aos, dt)
      : world.step(dt);
  }

  const elapsedMs = performance.now() - started;

  // Finish the unmeasured counterpart outside the timer.
  if (mode === "aos") {
    for (let i = 0; i < frames; i++) world.step(dt);
  } else {
    for (let i = 0; i < frames; i++) stepAoS(aos, dt);
  }

  // Correctness verification per fixture identity/order.
  for (let i = 0; i < n; i++) {
    const result = world.getPosition(handles[i]);

    if (
      result === undefined ||
      result.x !== aos[i].x ||
      result.y !== aos[i].y
    ) {
      throw new Error("MISMATCH at " + i);
    }
  }

  return { name, n, frames, elapsedMs, updatedTotal };
}

for (const n of [0, 16, 128, 10_000, 100_000]) {
  console.log(measure("AoS", n, 100, 1/60, "aos"));
  console.log(measure("ECS", n, 100, 1/60, "ecs"));
}
```

Run the optional script:

```bash
npx tsx src/benchmark.ts
```

### 14.4. Interpreting Benchmarks Properly

The script above runs only one trial per case, mixes warm-up/JIT/GC noise, and keeps both representations in the heap. It helps practice output verification during benchmarking, yet is **insufficient** for production architecture decisions.

For serious evaluation:

1. Maintain a baseline correctness gate.
2. Run many samples and alternate execution order.
3. Warm up per workload type and time cold-starts separately.
4. Record CPU, Node/runtime, OS, build flags, and data sizes.
5. Report throughput, p50/p95/p99, and peak memory with enough samples.
6. Test varying component attachment ratios.
7. Test churn: spawn/destroy/attach/remove.
8. Measure boundary-inclusive and end-to-end paths, not just `step`.
9. Never extrapolate one study file's speed to all ECS frameworks.

### 14.5. Speedup Formula

\[
S=\frac{T_{\mathrm{baseline}}}{T_{\mathrm{candidate}}}
\]

If baseline takes 10 ms and candidate takes 8 ms under identical conditions, speedup is 1.25×. Never assume the candidate will be faster. If gains sit within noise, keeping the simpler design may be the wisest choice.

## 15. Step 10 — Experimenting with Typed Arrays and Capacity Management

`SparseXY` currently uses three JavaScript `number[]` arrays. That is **logical SoA**, without guaranteeing that numeric columns sit in fixed contiguous buffers like `Float64Array`.

### 15.1. Why Do Typed Arrays Need Extra Bookkeeping?

`Float64Array` has neither `push` nor `pop`. Adding rows requires:

- `activeCount` (count of rows holding active components).
- `capacity` (count of allocated slots).
- Growing and copying buffers when full.
- Swap-removing within the active range.
- Updating the sparse mapping of the moved entity.
- Ensuring callers never retain stale views across buffer growth.
- Never computing over or snapshotting `[activeCount,capacity)`.

### 15.2. Example Managing Paired Numeric Columns

```ts
class NumericColumns {
  private xs = new Float64Array(4);
  private ys = new Float64Array(4);
  private count = 0;

  get size(): number {
    return this.count;
  }

  private ensureCapacity(required: number): void {
    if (required <= this.xs.length) return;

    const capacity = Math.max(
      required, this.xs.length * 2
    );

    const nextX = new Float64Array(capacity);
    const nextY = new Float64Array(capacity);

    nextX.set(this.xs.subarray(0, this.count));
    nextY.set(this.ys.subarray(0, this.count));

    this.xs = nextX;
    this.ys = nextY;
  }

  append(x: number, y: number): number {
    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new RangeError("NON_FINITE_COMPONENT");
    }

    this.ensureCapacity(this.count + 1);
    const index = this.count;

    this.xs[index] = x;
    this.ys[index] = y;
    this.count++;

    return index;
  }

  get(index: number): Vec2 {
    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      index >= this.count
    ) {
      throw new RangeError("INVALID_SLOT");
    }

    return {
      x: this.xs[index],
      y: this.ys[index]
    };
  }
}
```

This is a **supporting illustration**, not a drop-in replacement for `SparseXY`: it does not manage entity→slot mappings or removal yet. Fill in the missing pieces as an extension exercise and re-run all correctness tests.

### 15.3. Memory Math

With 100,000 active Position rows and two `Float64Array`s sized strictly to 100,000:

\[
\text{Numeric payload}=
100000\times2\times8
=1\,600\,000\ \text{bytes}
\]

That is not peak ECS memory: sparse indices, dense entity IDs, handles, free lists, buffer overallocation, object snapshots, and GC/runtime metadata add more.

### 15.4. Risks of Switching to Float32

`Float32Array` holds only 32-bit floats and can round Positions or Velocities. If the simulation tolerates bounded error, test and measure it. If bit-for-bit replay or large integer exactness is required, switching precision can violate the contract.

Never alter numeric semantics **simultaneously** with changing algorithms or schedules while checking only a rough aggregate sum.

## 16. DOP Lessons Highlighted by This Lab

1. **Data-first:** Position/Velocity components have explicit schemas, units, and domains.
2. **Identity-first:** entity handles are separate from dense rows; generations block stale handles.
3. **Ownership:** `World` owns mutation and cleanup; callers never hold mutable views.
4. **Systems:** Movement System reads Velocity and updates Position across the intersection only.
5. **Locality:** sparse/dense layout allows scanning only needed components.
6. **Batching:** `step(dt)` processes a batch of data rather than dispatching methods per object.
7. **Correctness:** invariants on counts, mappings, snapshots, and atomic failure are tested explicitly.
8. **Tradeoff:** staged updates spend memory to preserve semantics.
9. **Measurement:** typed arrays, SIMD, and concurrency require benchmarking, never blind defaults.
10. **Maintainability:** stores, queries, and systems keep clear boundaries without a heavy framework.

**Understanding the layout and articulating clear contracts outweighs an unmeasured speed number.**


## 17. Step 11 — Adding Small Features Yourself

To truly master the Entity → Component → System flow, modify the sample code yourself rather than just running the demo.

### 17.1. Task A: `hasPosition` and `hasVelocity`

Add two public methods:

```ts
hasPosition(entity: Entity): boolean;
hasVelocity(entity: Entity): boolean;
```

Requirements:

- Stale handles must be rejected via `requireAlive` just like other read methods.
- Living entity lacking the component returns `false`.
- Entity owning the component returns `true`.
- Calling `setPosition` twice does not increase component counts.
- After `removePosition`, the method returns `false`.
- After `destroyEntity`, the methods must throw `STALE_ENTITY`.

Implementation hint inside `World`:

```ts
// Place these two methods inside class World.
hasPosition(entity: Entity): boolean {
  this.entities.requireAlive(entity);
  return this.positions.has(entity.index);
}

hasVelocity(entity: Entity): boolean {
  this.entities.requireAlive(entity);
  return this.velocities.has(entity.index);
}
```

**Self-written test:** create an empty entity, attach Position, remove Position, and verify `positionCount`. Do not make `SparseXY` public just for tests.

### 17.2. Task B: Query Entities Having Position Only

Add `queryPositions()` returning `{entity,position}` pairs. Iterate dense Position rows rather than scanning all entity slots unnecessarily. Results may follow dense order (sorting not promised); callers wanting stable order can sort snapshots by entity index.

Invariant:

\[
\left|\operatorname{queryPositions}()\right|
=\mathrm{positionCount}
\]

Each living entity ID appears at most once.

### 17.3. Task C: Teleport Operation

Add `teleport(entity,x,y)` to update an existing Position only, **without** creating a missing Position. If Position is missing, throw `MISSING_POSITION`. If `x`/`y` are non-finite, throw `NON_FINITE_COMPONENT` before mutating anything.

Why separate `setPosition` (upsert) and `teleport` (replace)? Because APIs often distinguish attaching a new component from updating an existing one; distinct semantics demand explicit methods and contracts.

### 17.4. Task D: Maximum Speed Limit

Define a valid velocity domain, e.g. \(|vx|≤1000\) and \(|vy|≤1000\) m/s, or cap vector magnitude:

\[
\sqrt{v_x^2+v_y^2}\le v_{\max}
\]

When using `Math.hypot`, check finite `x`/`y` and valid `vmax`. Specify an explicit policy: **reject** or **clamp**? The two policies are not equivalent.

### 17.5. Task E: Per-Entity Snapshot

Add `snapshotEntity(entity)` returning one record with handle + current Position/Velocity. Never serialize dense slots or expose sparse arrays. Good test: take a snapshot, call `step`, prove the old snapshot stays unchanged.

## 18. Step 12 — Keeping Simulation Time Consistent

Passing variable per-frame elapsed time directly to `step(dt)` makes simulation behavior depend on frame rate. ECS does not solve time-stepping automatically.

### 18.1. Fixed Timestep

A common approach steps the simulation using a constant `FIXED_DT`:

```ts
const FIXED_DT = 1 / 60; // Seconds per simulation tick.

for (let tick = 0; tick < 60; tick++) {
  world.step(FIXED_DT);
}

// One simulated second after 60 ticks.
```

With constant velocity, after 60 ticks Position ideally advances by roughly velocity × 1 second. With floating-point arithmetic, repeated addition can accumulate tiny rounding drift; do not demand bit-for-bit equality against a closed-form algebraic expression unless the contract specifies it.

### 18.2. Accumulator for Variable Frame Elapsed Time

A render loop can accumulate elapsed time and execute as many fixed ticks as needed:

```ts
class FixedStepRunner {
  private accumulator = 0;

  constructor(
    private readonly world: World,
    private readonly stepSeconds = 1 / 60,
    private readonly maxTicksPerFrame = 5
  ) {
    if (
      !Number.isFinite(stepSeconds) ||
      stepSeconds <= 0 ||
      !Number.isSafeInteger(maxTicksPerFrame) ||
      maxTicksPerFrame <= 0
    ) {
      throw new RangeError("Invalid runner settings");
    }
  }

  advanceFrame(elapsedSeconds: number): number {
    if (
      !Number.isFinite(elapsedSeconds) ||
      elapsedSeconds < 0
    ) {
      throw new RangeError("INVALID_ELAPSED");
    }

    this.accumulator += elapsedSeconds;

    let ticks = 0;

    while (
      this.accumulator >= this.stepSeconds &&
      ticks < this.maxTicksPerFrame
    ) {
      this.world.step(this.stepSeconds);
      this.accumulator -= this.stepSeconds;
      ticks++;
    }

    return ticks;
  }

  get pendingSeconds(): number {
    return this.accumulator;
  }
}
```

This is an **extension snippet**, outside mandatory `src/ecs.ts`. It illustrates scheduling rather than adding physics.

### 18.3. Why Cap Ticks Per Frame?

If simulation falls behind, the accumulator can demand hundreds of catch-up ticks, slowing frames further — a *spiral of death*.

Capping ticks/frame avoids long freezes while letting backlog grow. Choose an explicit **time policy**:

- Keep backlog so simulation runs slower than real time under overload.
- Clamp elapsed time, accepting lost simulation time.
- Pause gameplay or intentionally degrade load/simulation fidelity.
- Never inflate `dt` arbitrarily to "catch up" if physics breaks.

This policy belongs to the product contract, not ECS optimization.

### 18.4. An Error Case Requiring Care

Suppose `world.step` throws due to non-finite output. In `FixedStepRunner`, `accumulator` has not subtracted `dt` because subtraction runs after `step` succeeds. This fits retry or halting to inspect, yet the application must **catch errors at the boundary** and decide recovery. Never swallow errors and keep ticking corrupted state.

## 19. Step 13 — Separating Calculation from Data Storage

`World` currently mixes query traversal and arithmetic inside one method, though the boundary can be cleaner.

### 19.1. A Pure Transform

```ts
function nextPosition(
  position: Vec2,
  velocity: Vec2,
  dt: number
): Vec2 {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("INVALID_DT");
  }

  const x = position.x + velocity.x * dt;
  const y = position.y + velocity.y * dt;

  if (!Number.isFinite(x) || !Number.isFinite(y)) {
    throw new RangeError("NON_FINITE_POSITION");
  }

  return { x, y };
}
```

This is an **optional refactor**: you can replace the `x`/`y` arithmetic in `World.step` with a call to `nextPosition(position,velocity,dt)` and stage the result. Even then, keep two-phase compute/commit to preserve the atomic-step contract.

### 19.2. Testing the Math Independently

```ts
test("movement formula is independent of storage", () => {
  const position = { x: 2, y: -3 };
  const velocity = { x: 4, y: 6 };

  const result = nextPosition(position, velocity, 0.5);

  assert.deepEqual(result, { x: 4, y: 0 });
  assert.deepEqual(position, { x: 2, y: -3 });
  assert.deepEqual(velocity, { x: 4, y: 6 });
});
```

If copying this test into `tests/ecs.test.ts`, export/import the helper or declare it inside the test; never write a test referencing an undefined `nextPosition`.

### 19.3. Benefits and Costs

**Benefits:** easy to test, clear semantics, reusable across multiple stores.

**Costs:** allocates new objects and adds function call overhead. The runtime may inline it, though that is never guaranteed. Only if a profiler flags a hot path and tests are rock-solid should you consider inlining or mutable staging.

A pure function aids clarity, yet never substitutes for ownership or concurrency protocols.

## 20. Step 14 — Avoiding Structural Changes Mid-Iteration

In this lab, `World.step` invokes no callbacks and performs no structural mutations. When adding further systems, however, the question arises: what if an entity is destroyed while a system scans the Position store?

### 20.1. Why Is Swap-Remove Dangerous Mid-Loop?

```text
Dense rows before:
[ A, B, C, D ]

System is at d=1 (B).
Callback destroys B:
[ A, D, C ]

For-loop advances to d=2:
  processes C; D moved to d=1 and can be skipped.
```

Without iteration/mutation discipline, entity D can be skipped or an entity processed twice.

### 20.2. Command Buffer

A common solution:

```text
Systems phase:
  - read valid component snapshots/views
  - update permitted value fields
  - record destroy/spawn/add/remove requests into a command buffer

Barrier:
  - finish the system pass
  - apply structural commands in defined order
  - update sparse/dense mappings and generations
  - open the next phase
```

You do not need to implement a command buffer immediately in this lab, yet you must understand what it solves: **decoupling traversal time from mutation time of the structure being traversed**.

### 20.3. Policy for Conflicting Commands

For instance, within one frame:

- Add Velocity then Remove Velocity on the same entity.
- Destroy then Set Position on the same handle.
- Spawn then Destroy before commit.
- Two systems both updating Position.

The engine must define ordering, conflict policies, or ownership. Never depend on "whichever callback the scheduler happened to invoke first" when the outcome is part of a contract.

### 20.4. Stale Views After Swap-Remove

A pointer/view to dense slot 2 prior to a removal may afterward point to another entity. To expose public views safely, use handle + generation and re-resolve when needed, or restrict views to the current system phase. The lab API returns value snapshots to spare callers from this bug.

## 21. Step 15 — Scaling Up to Multiple Systems

Movement is only one system. You can add:

- **Acceleration System:** reads Acceleration, updates Velocity.
- **Bounds System:** reads Position, handles boundaries.
- **Render Prep System:** reads Position and Sprite, emits draw commands.
- **Lifetime System:** decrements TTL and requests destruction of expired entities.
- **Collision System:** reads Position/Collider, emits events or change requests.

### 21.1. System Order Shapes Results

Given Acceleration \(\vec a\), Velocity \(\vec v\), and Position \(\vec p\). Two policies:

**Explicit Euler:**

\[
\vec p' = \vec p + \vec v\,dt
\]

\[
\vec v' = \vec v + \vec a\,dt
\]

**Semi-implicit Euler:**

\[
\vec v' = \vec v + \vec a\,dt
\]

\[
\vec p' = \vec p + \vec v'\,dt
\]

They produce different results in general. Adding an Acceleration System requires picking one policy and updating tests. ECS never chooses integration order for you.

### 21.2. Read/Write Sets for a Scheduler

| System | Reads | Writes | Scheduling Note |
| --- | --- | --- | --- |
| Acceleration | Acceleration, Velocity | Velocity | Run before/after Movement per policy |
| Movement | Position, Velocity | Position | No concurrent Position writer in same phase |
| Bounds | Position | Position or command buffer | Write conflict with Movement |
| Render Prep | Position, Sprite | Separate draw buffer | Usually runs after updates |
| Lifetime | TTL | TTL, destroy commands | Structural changes applied at barrier |

When two systems both write Position, running them in parallel is unsafe without partitioned ownership or synchronization. When multiple systems only read Position, read-only sharing is straightforward.

### 21.3. Never Confuse Promises with CPU Parallelism

Running `Promise.all` across CPU-bound JS functions on a single thread never utilizes multiple cores. True parallel system execution requires worker threads/processes with data transfer or `SharedArrayBuffer` under explicit memory ownership.

Never treat a World holding JS arrays and Maps as "shared" simply by passing references across async functions. Likewise, never split one million entities into one million worker jobs if dispatch overhead swamps the arithmetic.

### 21.4. False Sharing When Multiple Workers Write SoA

If two workers write distinct elements lying in the same cache line, coherence traffic degrades throughput even with zero logical data race. Partition writes by large contiguous chunks, align boundaries where supported, and use local reductions for counters. Only pad hot writable structs if benchmarks justify it, because padding bulk Position arrays inflates the working set.

## 22. Common Mistakes When Learning ECS

| Symptom | Common Cause | Detection / Fix |
| --- | --- | --- |
| Entity jumps to another entity's Position | Sparse mapping not updated after swap-remove | Per-ID assertions, `assertConsistency` |
| Destroyed entity reappears via old handle | Used raw slot index without generation | Stale-handle test |
| Static entity gets stepped | Query scanned all Positions | Check `Position∩Velocity` intersection |
| Velocity mutates during step | System wrote to the wrong store | Compare Velocity snapshots before/after |
| `positionCount` grows every tick | `step` called upsert wrongly | Count invariants and queries |
| One entity skipped after remove | Mid-iteration structural mutation | Command buffer / barrier |
| `NaN` spreads across simulation | Unvalidated inputs/outputs | Finite checks at boundaries |
| Partial entities updated before overflow | In-place write without staging | All-or-nothing test |
| Old snapshot changes alongside World | Returned mutable reference | Copy/freeze or ownership rules |
| Demo is fast yet real requests lag | Ignored pack/unpack/serialization | End-to-end benchmark |
| Typed array corrupts after grow | Stale view or count/capacity confusion | Growth and tail tests |
| High FPS yet unstable physics | Mismatched dt units or variable steps | Fixed-step policy |
| Query lags on sparse components | Scanned larger store instead of smaller | Query cardinality / profiling |
| Heap grows after many destroys | Store leaks references / skips cleanup | Lifecycle tests / soak tests |
| Parallel step fails randomly | Data race, overlapping ownership | Partitioning / barriers / atomics |
| Two systems overwrite Position | Scheduler lacks write-conflict policy | Read/write sets |
| Cannot diff JSON snapshots | Unstable dense order | Sort by stable handle at boundary |
| ECS makes code harder to maintain | Applied to ill-suited workload | Measure TCO against plain data |

### 22.1. Layered Debugging Checklist

1. Check that Position, Velocity, and `dt` inputs are finite and in consistent units.
2. Verify the entity handle is alive with matching generation.
3. Check `has` for Position and Velocity separately.
4. Print `snapshot` before the frame and write expected values by hand.
5. Run exactly one `step` and compare per ID.
6. Verify component counts stayed unchanged.
7. Run `assertConsistency` after structural changes.
8. If bugs appear only on removal, inspect swap-remove and sparse mappings.
9. If bugs appear after many frames, inspect floating-point drift and lifecycle reuse.
10. If bugs appear across workers, inspect ownership/barriers, not just CPU speed.
11. If performance disappoints, profile boundaries and allocations before changing layout.
12. Record the seed and repro steps so others can reproduce.

## 23. Representation Selection Map

ECS shines when many entities carry dynamic component combinations and systems process them uniformly. Even so, a simple object array can remain the right tool.

| Problem | Representation to Consider | Why |
| --- | --- | --- |
| Simulation with massive Position/Velocity counts | ECS + SoA/dense stores | Batch component scans and updates |
| Prototype with 20 sprites | Plain objects or arrays | Minimal overhead and simple debugging |
| REST API handling a few DTOs per request | Plain data + pure functions | ECS setup/packing may cost more than it saves |
| Frequent lookups by stable ID | Map + component stores | Direct keyed access |
| Many entities lack Velocity | Sparse component query | Avoids scanning non-moving entities |
| Simulation needing frequent snapshots | ECS + snapshot adapter | Hides internal dense indices |
| Multi-threaded simulation | ECS + partitioned ownership / barriers | Prevents overlapping writes |
| Columnar analytics on huge datasets | Columnar/SoA | Workload scans specific fields |

### 23.1. DOP Does Not Automatically Mean ECS

Data-oriented thinking means clarifying contracts, schemas, lifecycles, ownership, and access patterns before selecting a representation. ECS fits entity-component workloads; it does not replace database transactions or every domain model.

### 23.2. "Correct First, Measure Second"

This lab uses multi-array stores and one query system to illustrate data organization. If profiling flags `get` snapshot allocations and `pending` GC pressure, you can optimize while preserving identity, count, finiteness, and atomicity tests. If an optimization breaks post-checks or blows memory budgets, it is not ready.


## 24. Comprehensive Practice Exercises

The exercises below use the complete `World` from sections 6–9. **Predict outputs by hand, write the test, and only then execute.**

### Exercise 1 — Component Set Intersection

Create three entities:

- A has Position (1,2), Velocity (3,4).
- B has Position (10,20) only.
- C has Velocity (5,6) only.

After `step(2)`, how many entities update? What are the new coordinates of A, B, and C? Do store counts change?

### Exercise 2 — Attaching Velocity After Spawn

B initially has Position (5,5) without Velocity. Call `step(1)`, then `setVelocity(B,−2,1)`, then `step(1)`. What is B's final position? How many updates should occur?

### Exercise 3 — Updating Velocity Without Creating a New Row

Entity E has Position (0,0), Velocity (1,1). After one tick `dt=1`, call `setVelocity(E,3,−1)` and run another tick `dt=2`. Compute the final Position and all component counts.

### Exercise 4 — Removing Position While Keeping Velocity

Entity E has both components. Remove Position and run `step(1)`. Does `queryMoving` include E? Does `velocityCount` decrease? What must `getPosition(E)` return?

### Exercise 5 — Destroy and Recycle

Create A, attach Position/Velocity, destroy A, then create B. Can B receive the same index as A? Must B inherit A's components? What happens on `getPosition(A)`?

### Exercise 6 — Swap-Remove

Position store holds three entities in dense order A, B, C with x values 10, 20, 30. Remove B, then read Position(C). If we forget to update C's sparse entry, what bug happens? Why do counts and coordinate sums fail to catch it?

### Exercise 7 — `dt=0`

Entity E has Position (3,4), Velocity (−5,6). Call `step(0)`. What are `updatedCount` and Position? Should `dt=0` be rejected under the lab contract?

### Exercise 8 — Time Units

Velocity is 2 m/s, Position x=0. Caller passes `dt=16` thinking milliseconds instead of 0.016 seconds. After the step, how large is the position error compared to truth?

### Exercise 9 — Overflow and Atomicity

World has two moving entities; the first computes validly while the second has Velocity `Number.MAX_VALUE` and `dt=2`. Why stage before commit? What must state look like after throwing?

### Exercise 10 — Snapshot Aliasing

Caller reads E's Position and then World steps. If the original snapshot mutates too, what kind of bug is this? Why doesn't `Readonly<Vec2>` prevent runtime aliasing by itself?

### Exercise 11 — Query Cardinality

There are 10,000 entities: 8,000 with Position, 50 with Velocity, and only 20 with both. How many should `queryMoving()` return? How many dense rows need visiting when picking the smaller driver?

### Exercise 12 — Reorder Test

Two entities A and B have Position A=(1,10), B=(2,20). After a buggy sort, their X values swap while Y stays put. Which checks catch the bug even though the sum of X remains 3?

### Exercise 13 — Numeric Precision

Suppose you switch Position from Float64 to Float32. Predict risks around `x=16_777_217`. Why are tests at `x=1` and `x=2` insufficient? Should you require exact equality or a tolerance?

### Exercise 14 — Benchmark Fairness

Someone compares an already-packed SoA kernel against AoS including JSON parse, validation, and serialization. Is "SoA is 5× faster" justified? Propose two distinct measurements.

### Exercise 15 — Structural Mutation Mid-Iteration

Dense entities `[A,B,C,D]`. While visiting B, a system destroys B via swap-remove. Which entity risks being skipped in a forward dense-slot loop? Name one mitigation.

### Exercise 16 — Two Systems Writing Position

Movement and Bounds both want to write Position in the same frame. Can they run unconditionally in parallel? If not, propose two design options.

### Exercise 17 — Fixed Timestep

Call `step(1/60)` exactly 60 times on an entity with Velocity (6,0) starting at (0,0). What is the mathematically expected position? Why might floating-point tests need tolerance?

### Exercise 18 — Acceleration Extension Exercise

Entity has Position (0,0), Velocity (1,0), Acceleration (2,0). With `dt=1`, compute one tick under **explicit Euler** and **semi-implicit Euler**. Why must system order never be changed without updating the contract?

### Exercise 19 — Query Across Destruction

A world has 100 entities, 60 Positions, 40 Velocities, and 30 moving. Destroy one entity carrying both components. How do counts change? What must be checked if swap-remove relocates another entity's row?

### Exercise 20 — Designing Automated Tests

Write at least eight `node:test` cases covering lifecycle, mappings, `step`, validation, and serialization/snapshots. Specify independent oracles for at least two tests.

### Exercise 21 — Parallelism

You split 1 million entities into 1 million worker jobs, each doing one position addition. Name at least three overheads that can make this slower than a sequential loop. Propose a better partitioning.

### Exercise 22 — ECS vs. Plain Objects?

A dashboard service processes 20 objects per request, spending most time waiting on the database. Should you introduce this lab's ECS/SoA per request for speedup? What data should be measured first?

### Exercise 23 — Snapshot Versioning

You want to save `World.snapshot()` as durable JSON. What metadata/conditions are required so snapshots remain readable across schema evolution? Should dense indices be serialized as identity?

### Exercise 24 — Completing the Lab

Extend World with `hasPosition`, `hasVelocity`, `queryPositions`, and `teleport`. Document each method's contract, write test cases, and inspect counts before/after structural changes. Keep extensions only if all existing tests still pass.

<details>
<summary>Answer Hints and Self-Check Criteria</summary>

**Ex. 1.** Only A moves: \((1+3\cdot2,\ 2+4\cdot2)=(7,10)\). B remains (10,20); C has no Position so `getPosition` returns `undefined`. Position count=2, Velocity count=2, entityCount=3 remain unchanged.

**Ex. 2.** First tick leaves B at (5,5). After attaching Velocity and stepping again, B becomes (3,6); only the second tick updates B.

**Ex. 3.** After first tick: (1,1). After changing Velocity to (3,−1) and `dt=2`: (7,−1). Both Position and Velocity counts remain 1.

**Ex. 4.** No; E lacks Position so it falls outside the query. Velocity persists and `velocityCount` does not drop. `getPosition(E)` returns `undefined`.

**Ex. 5.** With the lab's allocator, A's destroyed slot enters the free list and is reused for B, so index matches while generation increments. B inherits no components thanks to destroy cleanup. Handle A is stale; `getPosition(A)` throws `STALE_ENTITY`.

**Ex. 6.** C's row moves into B's freed dense slot. Without updating `sparse[C]`, C looks up the stale slot or fails. Counts drop accurately while mappings corrupt; compare Positions per entity ID.

**Ex. 7.** `step(0)` returns 1 (E matches the query) and Position remains (3,4). The lab contract permits `dt=0`; other engines might optimize with an early return while explicitly defining `updatedCount`.

**Ex. 8.** Wrong: `x'=32` m instead of `0.032` m — an error of `31.968` m. Convert milliseconds to seconds before calling `step`.

**Ex. 9.** `Number.MAX_VALUE*2` is non-finite. Writing immediately would mutate the first entity before discovering the error. Two-phase staging allows throwing while leaving both Positions untouched.

**Ex. 10.** Aliasing, i.e. returning a live mutable view against the snapshot contract. `Readonly` is primarily compile-time; runtime safety requires copying/immutability and explicit boundaries.

**Ex. 11.** Returns 20 moving entities; choosing the smaller Velocity store scans 50 rows and probes Position instead of scanning 8,000.

**Ex. 12.** Check per-entity `Entity→Position(x,y)` for A and B before/after; never check only counts or X sums. Permute all columns identically on reorder.

**Ex. 13.** Float32 cannot represent every integer above \(2^{24}\) exactly, rounding `16,777,217` to `16,777,216`. If the contract requires exact integers, do not switch; if bounded approximation is allowed, define justified tolerances and test large/boundary inputs.

**Ex. 14.** No. Compare kernel-only on pre-packed inputs, and compare end-to-end including parse/validate/pack/unpack/serialize. State each measurement's scope clearly.

**Ex. 15.** D from the last slot shifts into B's slot and can be skipped when the loop increments. Use a deferred structural command buffer applied at a barrier, or an iteration strategy proven safe under swap-remove.

**Ex. 16.** No. Run sequentially in a defined order, or partition data ownership/phases so writes never overlap; concurrent writes require proper synchronization and merge semantics.

**Ex. 17.** Ideally `x=6`, `y=0` meters after 1 second; repeated floating-point addition can drift by a few ULPs since `1/60` has no exact binary representation. Use domain tolerances or deterministic numeric policies.

**Ex. 18.** Explicit Euler: `p'=(1,0)`, `v'=(3,0)`. Semi-implicit Euler: `v'=(3,0)`, `p'=(3,0)`. Ordering changes the math, so lock down the integration contract.

**Ex. 19.** `entityCount` 99, Position 59, Velocity 39, moving 29. Verify every surviving entity reads its exact components after swap-remove, stale handles throw, and `assertConsistency` passes.

**Ex. 20.** Cases: empty world, position-only, velocity-only, both, `dt=0`, negative `dt`, non-finite components, overflow rollback, swap-remove, destroy/reuse, snapshot copies, multi-seed property tests. Independent oracles: hand-calculated coordinates and the Map reference model.

**Ex. 21.** Worker/job scheduling, queue overhead, allocations, context switches, cache coherence/false sharing, transfer/copy overhead. Batch into large contiguous chunk slices via a bounded pool and measure before/after.

**Ex. 22.** No evidence ECS helps here; DB is the bottleneck and payload is tiny. Profile the full request, measuring parse/validation, CPU, GC, latency, and setup/packing cost first.

**Ex. 23.** Add `schemaVersion`, field names, numeric units/precision, entity identity/lifecycle policy, and decoders for supported versions; restoring World requires defining generation/allocator restoration or re-mapping handles. Dense slots are implementation details, not persistent identity.

**Ex. 24.** `hasPosition/hasVelocity` validate handles then return `has`; `queryPositions` scans Position dense rows and returns snapshots; `teleport` requires an existing Position and replaces only on finite inputs. Tests: empty, attach, replace, remove, destroy/reuse, reorder, overflow/invalid, and query counts.

</details>

## 25. Lab Grading Rubric

Use this rubric for self-grading or peer code review. Maximum score is 100 points, though **data-loss, identity, or unsafe-mutation bugs are mandatory blockers** that fast benchmarks cannot compensate for.

| Criterion | Points | Criteria for Full Credit |
| --- | ---: | --- |
| EntityManager/generation | 15 | Correct spawn/destroy/reuse; stale handles never resurrect |
| SparseXY and swap-remove | 20 | Accurate add/get/remove/sparse mappings and consistency checks |
| World API/ownership | 15 | Public boundary validates; exposes no mutable internals |
| Movement correctness | 15 | Intersection-only processing; sound `dt`, finiteness, atomic-step policy |
| Unit and property tests | 15 | Hand-calculated fixtures, edge cases, reproducible randomized tests |
| Demo and documentation | 5 | Runs cleanly, prints expected output, clearly explains data flow |
| Evidence-based performance | 5 | Fair benchmarking with zero fabricated speedup claims |
| Maintainability and extension | 10 | Clear contracts, phase/snapshot/lifecycle discipline, no over-abstraction |
| **Total** | **100** | Correctness is a mandatory gate |

### 25.1. Disqualifying Conditions

- Stale handles can access new entities.
- Queries read components belonging to destroyed entities.
- Swap-remove mismatches values against entity IDs.
- Movement updates entities missing either component.
- An overflowing step partially commits when the contract mandates atomicity.
- Results emit uncontracted `NaN`/`Infinity`.
- Tests are weakened to hide implementation bugs.
- Benchmarks skip validation or process fewer items than the baseline.

### 25.2. Recommended Progression Milestones

**Level 1 — Working Core:** demo and all 14 test cases in Section 11 pass.

**Level 2 — Verified:** Section 12 property tests pass, plus at least three chosen exercises from Section 24.

**Level 3 — Evaluated:** benchmark report across multiple `N` values plus a reasoned decision on whether typed arrays/advanced SoA are warranted.

**Level 4 — Controlled Extension:** one new feature (`teleport`, Acceleration, command buffer, or typed `SparseXY`) with clear contracts and tests without breaking existing APIs.

## 26. Handover Checklist

### 26.1. Execution and Verification

- [ ] Project has complete `src/ecs.ts` per Sections 6–9.
- [ ] `src/demo.ts` matches hand-calculated fixtures.
- [ ] `tests/ecs.test.ts` includes all imports and tests.
- [ ] `npm run typecheck` passes.
- [ ] `npm test` passes.
- [ ] Seeded property tests are reproducible.
- [ ] No external ECS framework or hidden state needed for core lab.

### 26.2. Entities and Components

- [ ] Entity handles contain index and generation.
- [ ] Destroy updates alive status and cleans both component stores.
- [ ] Slot reuse never re-enables stale handles.
- [ ] Each entity has at most one Position/Velocity.
- [ ] Sparse value `0` denotes absent; dense slot `0` is handled properly.
- [ ] Swap-remove updates the relocated entity's mapping.
- [ ] Dense column arrays share identical lengths.
- [ ] Zero components remain for destroyed entities.
- [ ] Snapshots never expose mutable internal storage.

### 26.3. Movement System

- [ ] Only entities with both components are stepped.
- [ ] `dt` is finite, non-negative, and unit-consistent.
- [ ] Position formula matches numeric contract.
- [ ] Velocity never mutates during `step`.
- [ ] `step` never alters component counts.
- [ ] On non-finite outputs, zero Positions are committed.
- [ ] Query order is never mistaken for stable identity.
- [ ] Empty world and `dt=0` are handled deliberately.

### 26.4. Data-Oriented Design

- [ ] Data stores and system behavior have clear separation of concerns.
- [ ] Hot paths read only required components.
- [ ] Access patterns are measured before committing to typed arrays/SIMD.
- [ ] Ownership and lifetimes are specified if using buffers/views.
- [ ] Dense stores are never structurally mutated unsafely mid-iteration.
- [ ] Batch/parallel ownership policies are specified if extending.
- [ ] Correctness gate passes before comparing performance.
- [ ] Memory, latency, and maintenance are evaluated alongside throughput.

## 27. Glossary

- **Entity:** identity of an instance, distinct from component data.
- **Component:** data describing a trait, such as Position or Velocity.
- **System:** logic processing entities matching a component query.
- **ECS:** Entity–Component–System architecture separating identity, data, and processing.
- **Entity handle:** token referencing an entity across API boundaries.
- **Generation:** epoch counter distinguishing lifetimes sharing a recycled slot.
- **Stale handle:** outdated reference no longer pointing to a valid entity.
- **Sparse index:** table mapping entity index to dense storage location.
- **Dense storage:** contiguous active rows holding components with no holes.
- **Swap-remove:** deleting a row by moving the last row into the vacated slot.
- **SoA:** Structure of Arrays, storing each field in its own array.
- **AoS:** Array of Structures, storing multi-field objects consecutively.
- **Active count:** number of currently occupied dense rows.
- **Capacity:** allocated slot/buffer capacity.
- **Position:** coordinates in a defined spatial unit system.
- **Velocity:** rate of Position change per unit time.
- **Delta time (dt):** simulated time elapsed in one system tick.
- **Query:** selecting entities by component presence/absence.
- **Ownership:** authority and responsibility to read, write, or free data.
- **Atomic step:** update publishing zero partial mutations if a contracted error occurs.
- **Snapshot:** copied value describing state at a single point in time.
- **Command buffer:** queue deferring structural edits until a safe barrier phase.
- **Fixed timestep:** stepping simulation by a constant interval.
- **Explicit Euler:** updating position using old velocity.
- **Semi-implicit Euler:** updating velocity first, then position using the new velocity.
- **Correctness gate:** invariants and tests that must pass before optimization.
- **Property-based testing:** generating varied inputs/operations to check invariants.
- **Differential testing:** comparing an implementation against a reference model.
- **SIMD:** processing multiple data lanes in one vector instruction.
- **False sharing:** cores writing logically disjoint data residing on the same cache line.
- **Benchmark:** controlled measurement of latency, throughput, and resource consumption.

## 28. Summary

In this hands-on lab, you built a minimal ECS embodying key principles: **entities are identity; Position/Velocity are data; Movement System transforms precisely those entities carrying both components**. Generational handles block stale references, sparse-to-dense mappings index components from entity handles, and swap-remove keeps storage dense across additions and removals. `step(dt)` separates calculation from commit to preserve the atomic contract when results overflow.

This captures the spirit of **Data-Oriented Programming**: place data contracts, data shapes, ownership, and access patterns at the center; curb uncontrolled mutable state; and only then evaluate typed arrays, cache locality, ECS chunks, batching, parallelism, or SIMD with real measurements. A "fast" ECS that corrupts component mappings after swap-remove, resurrects stale handles, or skips entities fails its goal. **A successful lab is correct, verifiable, and maintainable before being tuned for speed.**
