# Letting Component Arrays Drift Out of Index Alignment After Inserts or Deletes

In **DATA_ORIENTED_PROGRAMMING**, organizing data into columnar arrays (SoA) lets systems scan data contiguously, reduces pointer chasing, and enables batching or SIMD. Yet splitting attributes across multiple arrays introduces a treacherous bug: **after adding, deleting, sorting, or moving entities, elements at the same index no longer belong to the same entity**.

For instance, `posX[5]` holds entity A's position while `velX[5]` has become entity B's velocity. The program may keep running with all values remaining valid numbers, yet simulation results are wrong. This is not merely an array bug; it is a bug that **breaks the relationship between identity and data**.

This lesson belongs to the **Common Pitfalls** chapter of the **DATA_ORIENTED_PROGRAMMING** module: express clear data contracts, reduce unintended mutable state, separate processing from data models, and optimize memory/locality, ECS, batching, or SIMD only when correctness can be guaranteed. We will reproduce the bug, state invariants, compare archetypes with sparse sets, and build a Node.js 20 example with `swap-remove`, generational handles, and entity-ID-based tests.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why matching array indices alone does not prove two components belong to the same entity.
- Spot bugs caused by calling `push`, `splice`, `pop`, `sort`, or swapping on only a subset of columns.
- State invariants covering row counts, ordering, identity, and entity–row mappings.
- Distinguish **entity IDs**, **temporary dense rows**, and **generational handles**.
- Choose properly between order-preserving deletion and `swap-remove`.
- Distinguish row-aligned SoA tables from **independent sparse sets**, which must join by entity ID.
- Understand adding/removing optional components via membership masks or archetype migration.
- Write tests keyed by ID and generation, checking front/middle/end deletions, slot reuse, and snapshots.
- Design structural-change phases that do not disrupt batches or SIMD loops.
- Recognize when a simple ID-keyed structure is better than a complex ECS.

## 2. A Bug With Valid Numbers for the Wrong Entity

Initially:

| Row Index | `entityId[]` | `posX[]` | `velX[]` |
| ---: | --- | ---: | ---: |
| 0 | A | 10 | 1 |
| 1 | B | 20 | 2 |
| 2 | C | 30 | 3 |

To remove B, a developer removes entries only from `entityId` and `posX`:

```js
const ids = ["A", "B", "C"];
const x = [10, 20, 30];
const vx = [1, 2, 3];

ids.splice(1, 1);
x.splice(1, 1);
// FORGOT: vx.splice(1, 1);

for (let i = 0; i < x.length; i++) x[i] += vx[i];
console.log(ids, x); // ["A","C"], [11,32]
```

Entity C should have `x = 30 + 3 = 33`, yet gets `32` because it used B's `vx=2`. No exception is thrown, and there is no out-of-bounds access. If tests only check that positions are finite numbers, everything passes.

**Correct diagnosis:** this is an index-misalignment / entity–component mapping bug, not a motion-math or floating-point precision bug.

## 3. Invariants of a Columnar Data Table

For **a single table** containing required Position, Velocity, and Health, every row `r` means:

```text
entities[r] = entity currently stored at row r
posX[r]     = x of entities[r]
posY[r]     = y of entities[r]
velX[r]     = vx of entities[r]
velY[r]     = vy of entities[r]
health[r]   = health of entities[r]
```

For `n` live entities:

```text
length(entities) = length(posX) = length(posY)
                 = length(velX) = length(velY)
                 = length(health) = n

for every r in [0,n):
    rowById[entities[r]] = r
    component values at r belong to entities[r]
```

Two kinds of checks must go together:

| Invariant | What It Checks | Limitation |
| --- | --- | --- |
| **Structural** | Equal row counts, unique IDs, matching `ID→row` and `row→ID` maps | Cannot detect if velocity values were swapped between two entities while maps remain valid |
| **Semantic** | For every live ID, component values before/after structural changes match an oracle | Requires an independent reference model or snapshot |

**Two arrays of equal length can still be wrong** if deleted at different indices or sorted by different rules. The essential invariant is not "arrays have equal lengths," but **arrays represent the exact same set of rows in the exact same entity order**.

## 4. Operations That Commonly Cause Row Drift

1. Adding an entity and appending Position while forgetting required Velocity/Health.
2. Deleting an entity from one column and forgetting the remaining columns.
3. Deleting from all columns at **different indices**, leaving lengths equal.
4. Using `swap-remove` on ID/Position while using order-preserving `splice` on Velocity.
5. Sorting one column alone without applying the same permutation to all columns.
6. Reusing an old slot without initializing default values for every component.
7. Moving an entity to a new archetype and forgetting to update the location of the swapped entity in the source table.
8. Holding a `row` across frames/`await` while the table compacts.
9. Deleting an entity during iteration and skipping the newly swapped row.
10. Joining two independent sparse sets by `i` even though dense orders differ.
11. Reallocating typed arrays on capacity growth and forgetting to copy a column.
12. Letting a worker read buffers while another worker mutates structure.

Example where both columns still have equal length yet wrong data:

```js
const ids = ["A", "B", "C"];
const x = [10, 20, 30];
const vx = [1, 2, 3];

ids.splice(1, 1);
x.splice(1, 1);
vx.splice(2, 1); // Wrongly removed C's velocity instead of B's.

console.log(x.length === vx.length); // true
console.log(ids, x, vx);             // [A,C], [10,30], [1,2]
```

Never treat `length` as your sole oracle. Verify components by ID.

## 5. Entity IDs, Dense Rows, and Generational Handles

| Concept | Meaning | Stable Across Compaction? |
| --- | --- | --- |
| **Entity ID** | Logical identity of a live entity | Can be stable depending on reuse rules |
| **Dense row index** | Physical index inside a table/chunk | **No**; swap-remove/sort/migration shifts rows |
| **Generation** | Distinguishes reuses of the same slot/ID | Must increment when an old slot becomes invalid |
| **Location** | Archetype, chunk, and row holding the entity | Can change during structural changes |

Example:

```text
Before: row 0=A, row 1=B, row 2=C, row 3=D
Delete B via swap-remove:
After:  row 0=A, row 1=D, row 2=C
```

Entity D is still alive, yet moved from row 3 to row 1. Any system holding `cachedRowOfD = 3` must not keep using it. Hold IDs/handles and resolve locations inside a structural-change-free phase, or tie cached rows to a `structuralVersion` to detect staleness.

If ID/slot 7 is reused, the old handle `(id=7,generation=3)` must differ from `(id=7,generation=4)`. Comparing IDs alone lets a command with an old handle mutate the new entity by mistake. Generations are lifecycle control, **not security identifiers**; production also needs world IDs, overflow handling, and serialization rules.

## 6. Two Correct Ways to Delete a Row

### 6.1. Order-Preserving Deletion

Appropriate when row ordering is a genuine requirement. Shift the tail of **every column** and update mappings for every shifted entity:

```text
removeStable(row):
    validate row
    removedId = entities[row]
    removeAt(row) on every required column
    delete rowById[removedId]
    for i from row to count-1:
        rowById[entities[i]] = i
    invalidate generation of removedId
```

In the worst case, deleting near the start shifts `O(n)` elements. Never call `splice` on one array expecting other columns to shift automatically.

### 6.2. Swap-With-Last Deletion: Swap-Remove

When order does not matter, overwrite the deleted row with **the entire last row**:

```text
Before:
row       0    1    2    3
entity    A    B    C    D
posX     10   20   30   40
velX      1    2    3    4

After deleting B:
row       0    1    2
entity    A    D    C
posX     10   40   30
velX      1    4    3
```

Update `rowById[D]=1`, remove ID B, and invalidate B's old handle. For a fixed column count, moving one row is `O(1)` in entity count. **In exchange, row order changes**, and all iterators or cached rows become stale; do not pick swap-remove if business logic requires stable ordering without a separate sorting/indexing layer.

## 7. Structural-Change APIs Must Own the Entire Table

Do not let multiple systems call `push`, `splice`, or `pop` directly on individual arrays. A structural operation should follow:

```mermaid
flowchart TD
    A["Validate input / handle"] --> B["Resolve row and last row"]
    B --> C["Mutate all columns in exclusive owner phase"]
    C --> D["Update entity IDs, location maps, and generation"]
    D --> E["Verify invariants / structural version"]
    E --> F["Publish state to readers"]
```

**A sequence of array mutations is not automatically an atomic transaction.** For predictable input errors, validate before writing; for allocator/resource failures or reentrant callbacks, stage changes, reserve capacity, or implement rollback protocols. Never let readers observe a state where Position swapped while Velocity has not yet swapped.

In multi-worker ECS applications, **read/compute phases** are typically separated from **structural-change application phases** via command buffers and barriers—never merely assuming array edits finish too fast to interleave.

## 8. Adding an Entity Must Write Every Required Component

For a table always holding Position, Velocity, and Health:

```text
create(id,x,y,vx,vy,hp):
    validate ID and all values
    row = count
    append id to entities
    append x,y to Position
    append vx,vy to Velocity
    append hp to Health
    rowById[id] = row
    count = count + 1
```

Never rely on newly allocated typed arrays defaulting to zero to pretend a component was properly initialized. **A valid `0` value** differs from **an absent component**.

If Velocity is optional, choose an explicit representation:

- **Membership mask:** the table keeps slots for every row, yet checks `hasVelocity[row]` before reading.
- **Archetype:** entities without Velocity live in a separate table.
- **Separate component store:** Velocity stores only entities that have it, joined by ID.

A `posX` array of length 100 and a `velX` array of length 80 cannot be indexed by the same `row` without an explicit membership/join contract.

## 9. Per-Component Sparse Sets: Row Indices Are Not Shared

Two independent stores can both be valid while having completely different orders:

```text
Position:
  denseEntity = [A, B, C, D]
  denseX      = [10,20,30,40]

Velocity:
  denseEntity = [D, A, C]
  denseVx     = [ 4, 1, 3]
```

Never loop `position.x[i] += velocity.x[i]`. Instead, **join by entity ID**:

```js
for (let i = 0; i < position.denseEntity.length; i++) {
  const entityId = position.denseEntity[i];
  const vRow = velocity.rowByEntity.get(entityId);
  if (vRow === undefined) continue; // Entity lacks Velocity.
  position.denseX[i] += velocity.denseVx[vRow];
}
```

Each sparse set maintains its **own** `denseEntity[i] ↔ componentValue[i]` invariant. Two stores have no obligation to share ordering. In worlds that reuse IDs, joins must also verify generations or clean up stores on despawn.

| Organization | Can Position and Velocity Zip by Same `row`? | Invariant to Maintain |
| --- | --- | --- |
| Single archetype/table containing both | **Yes**, within the same table/chunk | All columns share rows and mutate synchronously |
| Two separate sparse sets | **Not by default** | Separate `ID→row` maps; join by ID and generation |
| Shared table with optional mask | Shared slots, yet not every value is present | Valid masks and proper initialization/reset |
| Two distinct archetypes/chunks | **No** | Resolve location by entity ID |

## 10. Adding/Removing Components via Archetype Migration

Deleting an entity and removing a component **are not the same**. Entity E moving from archetype `{Position}` when Velocity is added typically migrates to archetype `{Position,Velocity}`:

```mermaid
flowchart LR
    A["Table {Position}"] --> B["Copy E's Position"]
    B --> C["Create E's row in {Position,Velocity}"]
    C --> D["Update location(E)"]
    D --> E["Remove E's row from source table"]
    E --> F["Update location of swapped entity in source"]
```

Key precautions:

1. Build and validate the new component and copy all retained components.
2. Never allow E to appear in two tables simultaneously within the official system-visible view.
3. E's location changes; **entity ID and generation normally stay unchanged**.
4. Deleting from the source table may swap another entity; update that swapped entity's location.
5. When removing a component, remove membership properly—do not leave stale values around to be read as present.
6. If a mid-step error occurs, commit/rollback or stage updates to avoid a half-updated world.

In real ECS engines, location may be `(archetypeId,chunkId,row)`; there is no single global row valid across every component and archetype.

## 11. Node.js 20 Example: Aligned Table With Generations and Tests

This runnable **Node.js 20+** example uses ES modules and `node:test`. The table keeps private columns `entities,x,y,vx,vy,hp`. `add` always appends a full row; `remove` always swaps and pops all columns; `rowById` updates on swaps; generations catch stale handles. `snapshot` returns independent frozen values instead of exposing raw arrays.

Save the block below as `aligned-components.test.mjs`:

```js
import test from "node:test";
import assert from "node:assert/strict";

class MotionTable {
  #entities = [];
  #x = [];
  #y = [];
  #vx = [];
  #vy = [];
  #hp = [];
  #rowById = new Map();
  #generationById = new Map();
  #freeIds = [];
  #nextId = 1;

  get size() {
    return this.#entities.length;
  }

  #rowOf(handle) {
    if (!handle || !Number.isSafeInteger(handle.id) ||
        !Number.isSafeInteger(handle.generation) ||
        handle.id < 1 || handle.generation < 1 ||
        this.#generationById.get(handle.id) !== handle.generation ||
        !this.#rowById.has(handle.id)) {
      throw new Error("stale or invalid: entity handle");
    }
    return this.#rowById.get(handle.id);
  }

  add({ x, y, vx, vy, hp = 100 }) {
    if (![x, y, vx, vy].every(Number.isFinite) ||
        !Number.isSafeInteger(hp) || hp < 0 || hp > 100) {
      throw new TypeError("Invalid component");
    }
    if (this.#freeIds.length === 0 &&
        !Number.isSafeInteger(this.#nextId)) {
      throw new RangeError("Exhausted entity ID range");
    }
    const recycled = this.#freeIds.pop();
    const id = recycled === undefined ? this.#nextId++ : recycled;
    const generation = this.#generationById.get(id) ?? 1;
    const row = this.#entities.length;

    this.#entities.push(id);
    this.#x.push(x);
    this.#y.push(y);
    this.#vx.push(vx);
    this.#vy.push(vy);
    this.#hp.push(hp);
    this.#rowById.set(id, row);
    this.#generationById.set(id, generation);
    return Object.freeze({ id, generation });
  }

  read(handle) {
    const row = this.#rowOf(handle);
    return Object.freeze({
      id: handle.id, generation: handle.generation,
      x: this.#x[row], y: this.#y[row],
      vx: this.#vx[row], vy: this.#vy[row],
      hp: this.#hp[row],
    });
  }

  advance(dt) {
    if (!Number.isFinite(dt)) {
      throw new TypeError("Invalid dt");
    }
    for (let row = 0; row < this.#entities.length; row++) {
      this.#x[row] += this.#vx[row] * dt;
      this.#y[row] += this.#vy[row] * dt;
    }
  }

  remove(handle) {
    const row = this.#rowOf(handle);
    if (handle.generation >= Number.MAX_SAFE_INTEGER) {
      throw new RangeError("Generation exhausted safe range");
    }
    const last = this.#entities.length - 1;

    if (row !== last) {
      const movedId = this.#entities[last];
      this.#entities[row] = movedId;
      this.#x[row] = this.#x[last];
      this.#y[row] = this.#y[last];
      this.#vx[row] = this.#vx[last];
      this.#vy[row] = this.#vy[last];
      this.#hp[row] = this.#hp[last];
      this.#rowById.set(movedId, row);
    }

    this.#entities.pop();
    this.#x.pop();
    this.#y.pop();
    this.#vx.pop();
    this.#vy.pop();
    this.#hp.pop();

    this.#rowById.delete(handle.id);
    this.#generationById.set(handle.id, handle.generation + 1);
    this.#freeIds.push(handle.id);
  }

  snapshot() {
    const rows = this.#entities.map((id, row) =>
      Object.freeze({
        id, generation: this.#generationById.get(id),
        x: this.#x[row], y: this.#y[row],
        vx: this.#vx[row], vy: this.#vy[row],
        hp: this.#hp[row],
      })
    );
    return Object.freeze(rows);
  }

  assertAligned() {
    const n = this.#entities.length;
    if (![this.#x, this.#y, this.#vx, this.#vy, this.#hp]
          .every((column) => column.length === n) ||
        this.#rowById.size !== n) {
      throw new Error("Mismatched row count / live ID count");
    }
    const ids = new Set();
    for (let row = 0; row < n; row++) {
      const id = this.#entities[row];
      if (ids.has(id) || this.#rowById.get(id) !== row) {
        throw new Error("Duplicate ID or wrong ID -> row");
      }
      ids.add(id);
      if (!Number.isSafeInteger(this.#generationById.get(id)) ||
          this.#generationById.get(id) < 1 ||
          ![this.#x[row], this.#y[row], this.#vx[row], this.#vy[row]]
            .every(Number.isFinite) ||
          !Number.isSafeInteger(this.#hp[row]) ||
          this.#hp[row] < 0 || this.#hp[row] > 100) {
        throw new Error("Invalid value/generation");
      }
    }
    for (const [id, row] of this.#rowById) {
      if (row < 0 || row >= n || this.#entities[row] !== id) {
        throw new Error("Invalid row -> ID mapping");
      }
    }
  }
}

test("middle delete: all components of last entity move together", () => {
  const t = new MotionTable();
  const a = t.add({ x: 10, y: 1, vx: 1, vy: 2, hp: 90 });
  const b = t.add({ x: 20, y: 2, vx: 2, vy: 3, hp: 80 });
  const c = t.add({ x: 30, y: 3, vx: 3, vy: 4, hp: 70 });
  const d = t.add({ x: 40, y: 4, vx: 4, vy: 5, hp: 60 });
  const beforeC = t.read(c), beforeD = t.read(d);

  t.remove(b);
  t.assertAligned();
  assert.equal(t.size, 3);
  assert.deepEqual(t.read(c), beforeC);
  assert.deepEqual(t.read(d), beforeD);
  assert.equal(t.read(a).hp, 90);
  assert.throws(() => t.read(b), /stale/);

  t.advance(1);
  assert.equal(t.read(c).x, 33);
  assert.equal(t.read(d).x, 44);
  t.assertAligned();
});

test("end delete, clear all, reuse ID without reusing handle", () => {
  const t = new MotionTable();
  const a = t.add({ x: 1, y: 2, vx: 0, vy: 0 });
  const b = t.add({ x: 3, y: 4, vx: 0, vy: 0 });
  t.remove(b);
  t.assertAligned();
  const next = t.add({ x: 7, y: 8, vx: 1, vy: 1 });
  assert.equal(next.id, b.id);
  assert.equal(next.generation, b.generation + 1);
  assert.throws(() => t.read(b), /stale/);
  assert.equal(t.read(next).x, 7);
  t.remove(next);
  t.remove(a);
  t.assertAligned();
  assert.equal(t.size, 0);
  assert.deepEqual(t.snapshot(), []);
});

test("snapshot before structural change is not rewritten", () => {
  const t = new MotionTable();
  const a = t.add({ x: 2, y: 3, vx: 5, vy: 7 });
  const before = t.snapshot();
  t.advance(2);
  t.remove(a);
  assert.equal(before[0].x, 2);
  assert.equal(before[0].vx, 5);
  assert.throws(() => { before[0].x = 999; }, TypeError);
  assert.equal(t.size, 0);
});

test("seeded multi-operation fuzz compares every value by handle", () => {
  let seed = 2026;
  const nextRandom = () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed;
  };
  const t = new MotionTable();
  const expected = new Map();
  for (let step = 0; step < 300; step++) {
    if (expected.size === 0 || nextRandom() % 3 !== 0) {
      const x = nextRandom() % 1000, y = nextRandom() % 1000;
      const vx = nextRandom() % 17, vy = nextRandom() % 19;
      const hp = nextRandom() % 101;
      const h = t.add({ x, y, vx, vy, hp });
      expected.set(h.id + ":" + h.generation,
                   { h, x, y, vx, vy, hp });
    } else {
      const keys = [...expected.keys()];
      const key = keys[nextRandom() % keys.length];
      const gone = expected.get(key);
      t.remove(gone.h);
      expected.delete(key);
      assert.throws(() => t.read(gone.h), /stale/);
    }
    t.assertAligned();
    assert.equal(t.size, expected.size);
    for (const row of expected.values()) {
      assert.deepEqual(t.read(row.h), {
        id: row.h.id, generation: row.h.generation,
        x: row.x, y: row.y, vx: row.vx,
        vy: row.vy, hp: row.hp,
      });
    }
  }
});
```

To run it yourself:

```text
node --test aligned-components.test.mjs
```

These examples and expected outputs are for self-study practice; this text **does not claim to have executed the command** or benchmarked it on any specific machine.

### Why Does This Table Prevent Row Drift?

- Arrays are **private fields**, so ordinary callers cannot invoke `splice` on a single column through the API.
- `add` validates first and then appends a complete row across every required column.
- `remove` copies **all component values** from the last row before popping every column.
- `rowById` updates the moved entity's position and removes the despawned ID; old generations are invalidated.
- `read` returns a fresh value record; `snapshot` returns a frozen array of frozen records without leaking raw arrays.
- Tests compare **every field by handle**, rather than only checking lengths or sums.

**Limitations:** the table assumes a single owner per structural change. If memory runs out mid-push, a sequence of array commands has no automatic rollback. If `dt` is finite yet huge, float math can still produce `Infinity`; validate output domain contracts before publishing. Against adversarial inputs/getters, worker shared memory, or true ACID transactions, additional safeguards are needed.

## 12. Test by ID, Not by Dense Row Order

After swap-remove, `[A,B,C,D]` minus B becomes `[A,D,C]`. Do not write tests requiring `[A,C,D]` unless **preserving order** is part of the contract.

Instead, build a reference oracle:

```text
beforeByHandle = { A -> ..., B -> ..., C -> ..., D -> ... }
remove(B)
expectedAfter = { A -> ..., C -> ..., D -> ... }

actualAfterByHandle == expectedAfter
```

A simple oracle like `Map<id:generation, immutable-record>` is slower than production yet easy to verify: add/remove by key with no swap-remove. Compare the SoA table against this map **after every operation**.

If you compare only `sum(posX)` or `count`, two entities swapping positions/velocities can yield the exact same sum. When `x` is a computed float, compare under the specified tolerance/bitwise policy; never dismiss a wrong-ID bug as "float rounding."

### Useful Test Property

Deleting B then C vs. deleting C then B (from identical initial entities) must leave the same live entity set and component values per ID, even if dense row order differs. This property catches `rowById` bugs that appear only after multiple consecutive compactions.

## 13. Deleting During Iteration Can Skip the Swapped Row

Even when `removeAt(row)` updates all columns properly, this loop is still dangerous:

```js
for (let row = 0; row < table.size; row++) {
  if (shouldRemove(table.entityAt(row))) {
    table.removeAt(row); // Last row moves into `row`.
  }
}
```

After removal, a new entity moves from the end into `row`, yet the `for` loop increments `row`, **skipping the newly moved entity**.

If you must delete in-place during iteration:

```text
row = 0
while row < table.size:
    if shouldRemove(entityAt(row)):
        removeAt(row)   # DO NOT increment row; inspect the swapped entity.
    else:
        row = row + 1
```

A cleaner design across multiple systems is a **command buffer**: systems scan a stable set, record despawn requests, and the world applies all structural changes at a phase boundary.

## 14. Do Not Hold Row Indices Across `await`, Callbacks, or Structural Versions

```js
const rowOfC = world.rowById.get("C");
await slowOperation();
world.posX[rowOfC] += 1; // Might write to a completely different entity.
```

While waiting, another entity may have been swap-removed, chunks compacted, or entity E migrated to another archetype. The old row is stale.

Defenses:

1. Hold **handles / entity ID + generation**, not long-lived rows.
2. Resolve locations **immediately before access** inside a structural-change-free phase.
3. If you must cache rows for speed, attach `structuralVersion` and verify before use.
4. Avoid `await`/callbacks that allow reentrancy between resolve and read/write.
5. With multiple workers, enforce barriers, ownership, or leases guaranteeing the table does not change during the scan phase.

A handle surviving archetype migration does not mean its old location still works: **the entity's generation may stay identical while its location changed**.

## 15. `TypedArray`: Count, Capacity, and Reallocation

With true columnar storage, code may use:

```text
entityIds : Uint32Array(capacity)
posX      : Float32Array(capacity)
posY      : Float32Array(capacity)
velX      : Float32Array(capacity)
velY      : Float32Array(capacity)
health    : Uint16Array(capacity)
count     : live row count, count <= capacity
```

Typed arrays do not `push` like dynamic JS arrays. When growing capacity, allocate and copy **every column** for all live rows, then publish the new views at a safe boundary. Keep `count` separate from `capacity`; slack space often holds zeros, which are **not live entities**.

`subarray` returns a **view sharing the `ArrayBuffer`**, not an immutable snapshot. If a chunk returns to a pool and gets reused, consumers holding a view see the new entity's data. Use snapshot copies, ownership handoffs, or lease/reference counting per contract. Freezing an outer wrapper object does not make underlying bytes immutable.

With `Float32Array`, numbers round to float32, differing from JS `number`. Numeric tests may need tolerances, yet **never excuse entity ID drift as float error**.

## 16. Parallelism and Publishing Consistent Snapshots

SoA lets multiple workers scan disjoint ranges, provided **write rights** are explicit:

| Scenario | Safety Condition |
| --- | --- |
| Multiple workers read the same table | No structural/mutable writers during read phase, or stable snapshot |
| Each worker writes a disjoint slice of `posX` | Non-overlapping partitions, barrier before other readers consume |
| One worker despawns while another scans | Deferred command buffer / exclusive structural phase |
| Two workers update the same entity | Synchronization rules, ownership, or deterministic merge |
| `SharedArrayBuffer` | `Atomics`/barrier protocol, not merely freezing wrappers |
| Renderer reads previous frame | Double buffering or stable snapshot until render completes |

A single `Atomics.store` on one element does not make **an entire multi-column array table** an atomic snapshot. Readers needing consistent cross-component views require proper publication/lease/snapshot protocols.

Keeping data mutable **inside an exclusively owned phase** and publishing snapshots at boundaries is completely sound data-oriented programming; there is no need to freeze every addition in a hot loop.

## 17. ECS, Batching, and Alignment Bugs Across Chunks

A Movement system scanning `Position + Velocity` can iterate each archetype chunk holding both components:

```text
for each matching archetype:
  for each chunk:
    for row in [0, chunk.count):
      posX[row] += velX[row] * dt
```

Condition: columns must live **in the same chunk** at the same row for the same entity. Never use chunk A's row to index chunk B's Velocity column. Once an entity changes archetype, its location changes; systems must never carry cached rows across structural phases.

With separate sparse sets, join by ID first or materialize a **matched batch** holding entities possessing both components. Benchmarks of matched batches must include join/materialization cost, not merely measure the loop over pre-aligned columns.

Structural-change frequency also drives layout choice. If components are added/removed heavily every frame with few scans, a simple `Map<EntityId, EntityRecord>` can win on clarity and total cost.

## 18. SIMD Cannot Fix Misaligned Columns

With `W` lanes, an arithmetic loop loads `posX[row..row+W-1]` and `velX[row..row+W-1]`, adds velocity, and stores positions. If the two columns drifted out of alignment, **each lane applies another entity's velocity**.

Before optimizing:

- Ensure every lane belongs to the exact same entity across all columns.
- Test sizes `N=0,1,W-1,W,W+1,2W+1` to catch tail bugs.
- For optional components, mask so only present lanes take effect.
- Preserve numeric types, overflow/rounding, and input/output aliasing rules.
- Never alter table structure while SIMD processes a batch.
- Compare outputs **by entity ID** against a scalar baseline after the same add/remove sequence.

A vectorized algorithm can run faster and still be wrong; **mapping correctness precedes performance**.

## 19. Diagnosing Bugs That Surface Only After Many Frames

| Symptom | Hypothesis | How to Check |
| --- | --- | --- |
| Entity suddenly moves wrong after a despawn | Swap missed Velocity or bad map | Log ID, oldRow, movedId, newRow, snapshot |
| All columns equal length, values wrong | Deleted/sorted at mismatched rows | Diff against ID-keyed oracle |
| Out-of-bounds row access | Row cached across structural change | Check structural version and live location |
| New entity inherits old health/velocity | Slot reused without reset, missing generation | Test respawn and default initialization |
| Optional component holds "ghost data" | Missing membership mask or cleanup | Test component add/remove sequences |
| Wrong after chunk resize | Forgot to copy a column, wrong offset/stride | Compare same ID before/after reallocation |
| Fails only under multi-worker runs | Structural phase overlaps read/write | Run sequentially; add barriers and ownership |
| Fails only with SIMD | Tail/mask or alignment bug | Scalar oracle, `N` around `W` |
| Memory climbs across many deletes | Retained views, caches/leases, tombstones | Track lifetimes and live heap |

Useful logs record entity handle, old/new location, ID of the swapped last row, `structuralVersion`, and operation name. You do not need to dump personal data/full payloads to diagnose row-mapping bugs.

**Investigation order:** locate the structural change nearest to when data first diverged → verify mappings and columns → compare against an ID-keyed oracle → only then examine JIT, SIMD, cache locality, or arithmetic.

## 20. Performance: Order-Preserving Deletion or Swap-Remove?

| Approach | Typical Delete Cost | Advantages | Risks |
| --- | --- | --- | --- |
| Order-preserving delete | Up to `O(n)` tail shifts | Preserves row order | Must update many map entries and memory copies |
| Swap-remove | `O(1)` in row count for fixed columns | Ideal for dense packed storage | Changes order; invalidates handle/location caches |
| Tombstone + deferred compact | Logical delete can be cheap | Defers data movement | Holes/tombstones, scans need masks, complex compaction |
| Separate sparse sets | Isolated component sets, flexible add/remove | Fast per-component queries | Join by ID, separate mapping per store |

Fair benchmarks keep entity counts, delete sequences, and logical post-step outputs identical, measure **structural-change cost** and **kernel cost** separately, and inspect peak memory across heavy vs. light optional-component workloads. `O(1)` swap-remove does not mean the whole pipeline is always faster.

In Java/JVM, object arrays are reference arrays while primitive arrays hold contiguous payloads. Switching to SoA can cut pointer chasing on scans, yet raises column-sync and layout-conversion costs. Never judge from source code length or a single microbenchmark.

## 21. Code Review Checklist for Structural Changes

- Do all columns in the same table have the exact same **live row count**?
- Does each row map to the same entity ID across every required component?
- Does every add/remove/sort/swap update **all columns**?
- Is the `entityId → row/location` map updated after rows move?
- Are destroyed IDs' generations invalidated and old handles rejected?
- When deleting the very last row, does skipping the swap still clean up completely?
- When preserving order, are locations updated for **every shifted row**?
- For optional components, is there a valid mask, archetype, or separate store?
- When joining two independent stores, does code join by **ID** instead of row index?
- Can iterators, cached rows, or views outlive a structural change or `await`?
- Can readers observe a partially modified table? Are phases/barriers/snapshots enforced?
- Do tests compare **every component by entity ID**, not just lengths or sums?
- Are front/middle/end deletes, recycling, resizes, migrations, and random sequences tested?
- Is there a rollback plan when changing data layouts, versions, and snapshot sources?
- Have locality and structural-change costs been measured on realistic workloads?

## 22. Common Mistakes

1. Splicing only the Position column and forgetting Velocity.
2. Deleting from two columns at **different indices**; lengths match while data is wrong.
3. Adding Position while forgetting to initialize required components.
4. Sorting one column without applying the same permutation to all other columns.
5. Using one global row index across separate sparse sets.
6. Using dense row indices as long-lived entity IDs.
7. Swap-removing only some columns, forgetting Health or newly added columns.
8. Forgetting to update the map for the swapped entity.
9. Removing an entity from the map while publishing a half-updated table.
10. Reusing IDs without generations.
11. Failing to reset values when reusing a slot.
12. Forgetting to update the swapped source entity's location during archetype migration.
13. Holding a row across callbacks or async tasks after compaction.
14. Looping `for(row++)` with in-place swap-remove, skipping the swapped-in entity.
15. Using zero in a typed array to mean "component absent."
16. Resizing without copying every column or using wrong offsets/strides.
17. Letting a pool reuse an `ArrayBuffer` while consumers still hold views.
18. Letting multiple workers read/write structural state without barriers.
19. Writing tests that verify only equal `array.length`.
20. Writing tests that check only checksums/sums instead of per-ID values.
21. Writing tests asserting stable ordering after swap-remove when order is not contracted.
22. Thinking SIMD can "fix" entity-mapping bugs.
23. Optimizing layout before proving scans are a significant cost.
24. Changing schemas or location models without rollback/reference verification.

## 23. Practice Exercises

A simulation has **250,000 entities**: nearly all have Position, ~80% have Velocity, and 10% have Health. Movement, Damage, and Render run every frame; entities frequently spawn/despawn, Velocity can be added/removed, and entities are split across chunks for batched processing.

1. Reproduce the Section 2 bug with A/B/C and explain why C receives B's velocity with no exception.
2. Construct another bug deleting the same element count at **different rows** in Position vs. Velocity. Show that a length check misses it.
3. Write the contract for a shared `{Position,Velocity}` table: row counts, IDs, `rowById`, generations, and write-ownership boundaries.
4. Compare order-preserving deletion against swap-remove on A/B/C/D; show all updated values and concrete locations.
5. Explain why a separate Velocity sparse set can hold D/A/C while Position holds A/B/C/D; write a correct ID join.
6. Design adding Velocity to an entity in archetype `{Position}`; trace the updates across both tables and world locations.
7. Run `aligned-components.test.mjs`; intentionally delete `this.#vy[row] = this.#vy[last]` in `remove` and identify which test catches it.
8. Build a `Map<id:generation, immutableRecord>` reference model and compare it against the SoA table after every add/remove/advance.
9. Generate a seeded 1,000-operation sequence: add, remove, respawn, add/remove optional component. On failure, log seed and steps to reproduce.
10. Write a delete-while-iterating test: demonstrate how `for(row++)` skips a swapped entity and fix it with a `while` loop or command buffer.
11. Test table/chunk capacity growth; ensure all columns copy live rows together and readers never observe partial state.
12. Propose leases or double buffering when Render reads a snapshot while Movement updates and the allocator reuses chunks.
13. Write tests for `N=0,1,W-1,W,W+1` for SIMD after compaction; compare by ID via an oracle rather than coordinate sums.
14. Benchmark front/middle/end deletions using stable delete vs. swap-remove on identical operation sequences; also measure kernel and map-update costs.
15. Create a rollback checklist for migrating AoS to SoA/ECS in production: schema/ID/ownership, golden tests, same-revision shadow comparison, and peak memory limits.

**Self-check:** within **one shared table**, `posX[i]` and `velX[i]` belong to the same entity only if columns preserve **the exact same entity order** across all structural changes. Across **two separate sparse sets**, never zip by `i`: join by entity ID. With swap-remove, move every component, update maps, and invalidate cached rows; if IDs are recycled, check generations. Real tests verify **the right values for the right entities**, not just equal array lengths.

**Remember:** SoA/ECS pays off only when the relationship among **entity ID, location, and every component column** stays intact. Every insert, delete, sort, compaction, and archetype migration must pass through an owned API that keeps tables aligned and publishes consistent state. Cross-check by entity after operation sequences, use generations against stale handles, and separate structural changes from scan/batch/SIMD loops. **No amount of cache locality or vectorization can compensate for misaligned component arrays.**
