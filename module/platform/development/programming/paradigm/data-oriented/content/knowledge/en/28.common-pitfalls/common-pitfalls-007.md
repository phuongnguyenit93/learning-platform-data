# Holding Location References After Data Has Been Moved

> **Chapter:** Common Pitfalls  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Why storing a row index, pointer, iterator, view, or chunk position and continuing to use it after a data-moving operation can read or write the wrong entity; how to maintain stable identity, update location mappings, and verify invariants across the data lifecycle.

A system stores entity positions in dense arrays. To delete an element quickly, it copies the last element into the vacated slot (*swap-and-pop*). Everything looks fine: count decreases by one, data remains contiguous, and scan loops enjoy good locality. Yet another subsystem still holds `row=7` from before the deletion and treats it as a fixed address for one entity. After compaction, `row=7` may point to **a completely different entity**. The program may not crash, throw no exceptions, and write completely valid values—just to **the wrong object**.

This bug also surfaces when growing vector capacity, moving entities between ECS archetypes, sorting tables, replacing an `ArrayBuffer`, returning a view into a pooled buffer, or running mutations concurrently with queries. All share a single root pattern:

> **A storage location is a temporary property of a data representation; business identity is a separate contract. Never turn a once-valid location into a long-lived reference when a move operation can invalidate it.**

**DATA_ORIENTED_PROGRAMMING** thinking encourages explicit data contracts, limiting shared mutable state, and decoupling processing from layout. Those principles do not only support cache, batch, ECS, and SIMD optimizations; they also help **make clear when a location reference stays valid, who is allowed to change layout, and how to re-resolve the new location from a stable ID**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **identity**, **storage location**, **logical index**, **physical address**, **handle**, **view**, **iterator**, and **snapshot**.
2. Explain *stale location* bugs after swap-and-pop, sorting, insert/delete, reallocation, archetype migration, and buffer ownership transfer.
3. Identify **wrong-entity read/write bugs that do not crash**.
4. Design entity-lookup APIs using **stable ID + generation**, resolving the current location on each valid access.
5. Update `entityId → (archetype,chunk,row)` when an entity moves or when another entity fills its slot.
6. Distinguish a **stale handle** (entity dead / slot reused) from a **stale location** (entity still alive, yet moved).
7. Write a simple ECS example with two archetypes that moves Position/Velocity columns properly.
8. Build bidirectional invariant checks between the registry and storage.
9. Use **structural version/epoch**, query barriers, snapshots, and command buffers to prevent accesses across layout changes.
10. Recognize iterator/reference invalidation rules in C++ containers and the scope of Rust borrowing guarantees.
11. Distinguish `subarray`, `slice`, `ArrayBuffer` transfer/resize, and views keeping a backing store alive.
12. Analyze risks from SoA column desynchronization, SIMD tails, object pooling, double buffering, and concurrent updates.
13. Write property-based/differential tests and diagnostics keyed by ID, generation, epoch, and row.
14. Choose among direct indices, stable handles, indirection, tombstones, and dense storage based on locality and stability needs.

## 2. Identity Is Not Location

Consider:

```text
Logical entity IDs:       E17       E28       E39       E44
Dense physical rows:        0         1         2         3
Position.x:               2.0       5.0       9.0       4.0
```

**Entity ID** identifies the entity by contract. **Dense row** is only the current position holding its data.

If a system deletes E28 by moving the last row into the gap:

```text
Before:
row       0       1       2       3
entity   E17     E28     E39     E44

After remove E28 (swap-and-pop):
row       0       1       2
entity   E17     E44     E39
```

E44's data moved from row 3 to row 1. A cached reference like `{row:3}` for E44 is now stale. Worse, a cached reference `{row:1}` for E28 now **points to E44**.

### 2.1. Same Row, Different Identity

There are two hazards:

- **Out-of-bounds:** the old row dropped off the end of the array, causing an out-of-range access.
- **Wrong-but-valid:** the old row still exists and now holds a different entity; the program keeps running normally yet reads/writes the wrong entity.

The second hazard is far more insidious in many systems: calculations keep returning plausible numbers, data mixes across entities, and logs appear "valid."

### 2.2. Same Entity, Different Location

Entity E44 is still alive and is still E44. Only `location(E44)` changed:

\[
\operatorname{location}_{before}(E44)=3,\qquad
\operatorname{location}_{after}(E44)=1.
\]

Therefore, separate two concepts:

\[
\operatorname{id}(E44)=\text{stable},
\qquad
\operatorname{location}(E44,t)=\text{can change over } t.
\]

ID stability is **an application contract you must design**; arbitrary IDs are not automatically safe if the system reuses them without generations.

## 3. What Counts as a "Location Reference"?

| Reference Form | Example | Can Become Invalid When |
| --- | --- | --- |
| **Dense array index** | `row=12` | Insert/delete/sort/compaction |
| **Archetype location** | `{archetype:3,chunk:2,row:8}` | Add/remove component, defrag/move |
| **Iterator** | `vector.begin()+i` | Container modification per container rules |
| **Pointer/reference** | `&vector[i]` | Reallocation, erase, move/lifetime end |
| **Slice/view** | `array.subarray(a,b)` | Buffer detach/resize; alias lifetime/ownership change |
| **Object field alias** | `const p=entities[i].position` | Entity/object replaced; snapshot no longer authoritative |
| **DB row number** | `OFFSET 200` | Rows inserted/deleted, sort/query plan shifts |
| **Column offset** | `x[i],vx[i]` | Columns compacted out of sync |
| **Buffer pool lease** | `{buffer,offset,length}` | Release/reuse, slab/arena reset |
| **GPU buffer offset** | `base+byteOffset` | Resource recreation/compaction, sync barrier |

Not every language exposes raw pointers, and not every operation invalidates every reference. Read the **contract of your specific container/runtime**. Still, the general principle holds: **any reference to a location needs a bounded lifetime or a validity verification mechanism**.

## 4. Lifecycle Diagram of a Reference

```mermaid
flowchart TD
    A["Stable handle: entity ID + generation"] --> B["Resolve current"]
    B --> C["Location: archetype/chunk/row"]
    C --> D["Read/Write inside valid scope"]
    D --> E{"Structural mutation?"}
    E -->|No| F["Safe to continue within scope"]
    E -->|Yes| G["Invalidate locations/caches/iterators"]
    G --> H["Update mappings for all moved entities"]
    H --> I["Re-resolve handle"]
    I --> D
```

This is a conceptual model. A runtime may use versions, read locks, epochs, transactions, pinned memory, or borrowed references to protect the scope. **The crux is how the contract defines validity**, not an informal hope that "the array probably hasn't changed."

## 5. JavaScript Arrays: `splice` Changes the Meaning of Every Trailing Index

Small example:

```typescript
type Person = Readonly<{
  id: string;
  score: number;
}>;

const people: Person[] = [
  { id: "A", score: 10 },
  { id: "B", score: 20 },
  { id: "C", score: 30 },
  { id: "D", score: 40 },
];

const cachedIndexOfC = 2;

people.splice(1, 1); // B is removed.

console.log(people.map(p => p.id));
// ["A", "C", "D"]

console.log(people[cachedIndexOfC].id);
// "D", NOT "C".
```

`cachedIndexOfC` is still the valid index 2, yet it no longer points to C.

### 5.1. Even an Object Reference Needs Defined Semantics

```typescript
const cObject = people.find(p => p.id === "C");
```

If `people` only reorders **the same object references**, `cObject` still points to object C while it lives. However:

- If the application replaces object C with a new object, `cObject` becomes a **stale/old snapshot** that does not auto-update.
- If C is deleted from the authoritative registry, a variable holding `cObject` can **keep business-expired data alive**.
- If object C has mutable fields and another subsystem mutates it outside the contract, aliasing can cause bugs.
- If the application uses typed arrays or native pointers, JS object reference semantics do not transfer to dense row addresses.

**Stability of a JS object reference does not mean that object's state is still authoritative.**

### 5.2. Fix With IDs and Resolution

```typescript
const cachedIdOfC = "C";

people.splice(0, 1); // Remove A.

const currentC = people.find(p => p.id === cachedIdOfC);

if (currentC === undefined) {
  throw new Error("C no longer exists");
}

console.log(currentC.score); // Exact record C.
```

`find` costs `O(N)`. For large datasets, keep an average `O(1)` `Map<id,index>` or registry and **update the mapping on every move**. Never cache raw indices long-term merely out of fear that `find` is slow.

## 6. Swap-and-Pop: Fast Gap Filling Requires Index Updates

A dense deletion pattern:

```typescript
const ids = ["E17", "E28", "E39", "E44"];
const xs = [2, 5, 9, 4];

function removeRow(
  row: number
): void {
  const last = ids.length - 1;

  if (
    !Number.isSafeInteger(row) ||
    row < 0 ||
    row > last
  ) {
    throw new RangeError("Invalid row");
  }

  if (row !== last) {
    ids[row] = ids[last];
    xs[row] = xs[last];
  }

  ids.pop();
  xs.pop();
}

removeRow(1);

console.log(ids); // ["E17", "E44", "E39"]
console.log(xs);  // [2, 4, 9]
```

This only moves **two arrays**. If there is an `idToRow` map, update it too:

```typescript
const idToRow = new Map<string, number>([
  ["E17", 0],
  ["E28", 1],
  ["E39", 2],
  ["E44", 3],
]);

// When deleting E28 from row 1:
idToRow.delete("E28");
idToRow.set("E44", 1);
```

Note: these two snippets illustrate the same operation and must be combined into **one owned operation** in real code; putting updates in two separate places invites forgetting one and breaking the invariant.

### 6.1. Complexity

Swap-and-pop removes a row in `O(1)` relative to row count (linear in column count) when each column supports `O(1)` last-row access. It **does not preserve order**, unlike `splice` which can shift `O(N)` elements.

`O(1)` physical movement does not make the entire lifecycle `O(1)` if you must also:

- Destroy owned resources.
- Update secondary indexes.
- Emit structural events.
- Synchronize multiple workers.
- Serialize snapshots or rebuild query caches.
- Maintain a promised ordering.

### 6.2. One Entity Deleted, Two Entities Affected

Attend to both:
1. The deleted entity: registry/generation must update state.
2. The entity pulled from the tail into the hole: registry must record its **new location**.

Tests that verify only "the deleted entity is gone" **miss live entities whose mappings broke during the swap**.

## 7. An ECS Archetype Migration Causes Multiple Location Changes

In ECS, entities live in archetypes according to their component set.

```text
Archetype A: Position
  row0 E1, row1 E2, row2 E3

Archetype B: Position + Velocity
  row0 E4
```

When adding Velocity to E2:

1. Read E2's Position at A/row1.
2. Create a new row for E2 in B with **preserved Position** and supplied Velocity.
3. Update E2's mapping from A/row1 to B/row1.
4. Remove A/row1, potentially pulling E3 from A/row2 into A/row1.
5. Update E3's mapping to A/row1.
6. Invalidate location snapshots and iterators for the affected regions.

```text
Before:
A: [E1, E2, E3]       B: [E4]
E2 => (A, row1)
E3 => (A, row2)

After add Velocity(E2):
A: [E1, E3]           B: [E4, E2]
E2 => (B, row1)
E3 => (A, row1)
```

**A structural change on E2 moved E3 even though no add/remove component API was called on E3.** This is a subtle bug source when any system caches rows by ID.

### 7.1. Shared Components Must Move Intact

When migrating from `Position` to `Position+Velocity`:

- `Position` keeps the exact `x/y`.
- `Velocity` receives the new values.
- Entity ID/generation stay unchanged.
- Ownership/lifecycle of moved component resources must be respected.
- Secondary indexes and query memberships must reflect the new signature.

When migrating back (removing Velocity), `Position` stays, while `Velocity` is removed and cleaned up per contract. Never leave old `Velocity` accessible via a cached pointer just because the old row memory is still allocated.

## 8. Registry Design: Stable Identity, Ephemeral Location

A minimal ECS design contains:

```text
Entity handle:
  { slot, generation }

World registry:
  generation[slot]
  live[slot]
  location[slot] = { archetype, row } | null

Archetype "STATIC":
  ids[]  x[]  y[]

Archetype "MOVING":
  ids[]  x[]  y[]  vx[]  vy[]
```

Safe access path:

```text
handle {slot,generation}
  |
  | verify generation + liveness
  v
location[slot] (read at access time)
  |
  | check archetype + row
  v
component data
```

Never return mutable `location[slot]` directly. A copied location is only a **snapshot**; using it later requires an epoch, lifetime, or re-validation.

### 8.1. Why Are Generations Needed?

If slot 42 held E42, was destroyed, and a new entity is created in slot 42, an old handle `slot=42` could point to the new entity—an **ABA problem** where the slot appears unchanged.

Handle `{slot:42,generation:7}` must be rejected when the slot now holds `generation=8`.

### 8.2. Why Doesn't Generation Replace Location?

Generation identifies **an entity lifetime's identity**; it does not promise the entity stays in the same row. After E42 changes archetype, its generation can remain 7 while its `location` changed.

Therefore:

- A still-valid handle does not mean a cached row is still valid.
- An in-bounds cached row does not mean the right entity lives there.
- An unchanged structural version only shows no mutation occurred since the guarded point; you still need synchronization rules to trust the version.

## 9. TypeScript: Defining Two Archetype Stores

Sections 9–16 present a **runnable `World` model when assembled into one TypeScript module**. It intentionally uses a **single-threaded world** to focus on movement correctness; concurrency and exception safety are discussed separately.

```typescript
type Entity = Readonly<{
  slot: number;
  generation: number;
}>;

type Archetype = "STATIC" | "MOVING";

type Location = Readonly<{
  archetype: Archetype;
  row: number;
}>;

type LocationSnapshot = Readonly<{
  archetype: Archetype;
  row: number;
  version: number;
}>;

type Position = Readonly<{ x: number; y: number }>;
type Velocity = Readonly<{ vx: number; vy: number }>;

type StaticColumns = {
  ids: number[];
  x: number[];
  y: number[];
};

type MovingColumns = {
  ids: number[];
  x: number[];
  y: number[];
  vx: number[];
  vy: number[];
};
```

### 9.1. Core Invariants

For a live entity at slot `s`:

\[
\operatorname{locations}[s]=(\text{archetype},r)
\]

and:

\[
\operatorname{store}[\text{archetype}].ids[r]=s.
\]

Every column in the same store must have **identical length**. Every live slot appears **exactly once** across all store rows. Every dead slot has location `null`.

**This is a bidirectional mapping.** Checking only `location→row` without `row→location` can miss duplicate slots or orphan rows.

### 9.2. Why Regular Arrays Instead of Typed Arrays Here?

Using `number[]` keeps `push/pop` simple in the example without mixing in typed-array capacity management. A production ECS can use typed arrays/chunks where allocation, copying, and recycling are explicit. **The mapping algorithm must remain intact** regardless of storage layout.

## 10. `World`: Creating Entities and Validating Handles

```typescript
class World {
  private readonly staticStore: StaticColumns = {
    ids: [], x: [], y: [],
  };

  private readonly movingStore: MovingColumns = {
    ids: [], x: [], y: [], vx: [], vy: [],
  };

  private readonly generations: number[] = [];
  private readonly alive: boolean[] = [];
  private readonly locations: (Location | null)[] = [];
  private readonly freeSlots: number[] = [];

  private structureVersion = 0;

  create(position: Position): Entity {
    this.checkPosition(position);

    let slot = this.freeSlots.pop();

    if (slot === undefined) {
      slot = this.generations.length;
      this.generations.push(1);
      this.alive.push(false);
      this.locations.push(null);
    }

    const row = this.staticStore.ids.length;

    this.staticStore.ids.push(slot);
    this.staticStore.x.push(position.x);
    this.staticStore.y.push(position.y);

    this.alive[slot] = true;
    this.locations[slot] = {
      archetype: "STATIC",
      row,
    };

    this.structureVersion++;
    return {
      slot,
      generation: this.generations[slot],
    };
  }

  private checkPosition(p: Position): void {
    if (
      !Number.isFinite(p.x) ||
      !Number.isFinite(p.y)
    ) {
      throw new Error("Position must be finite");
    }
  }

  private checkVelocity(v: Velocity): void {
    if (
      !Number.isFinite(v.vx) ||
      !Number.isFinite(v.vy)
    ) {
      throw new Error("Velocity must be finite");
    }
  }

  private requireLocation(e: Entity): Location {
    if (
      !Number.isSafeInteger(e.slot) ||
      !Number.isSafeInteger(e.generation) ||
      e.slot < 0 ||
      this.generations[e.slot] !== e.generation ||
      this.alive[e.slot] !== true
    ) {
      throw new Error("Stale or invalid Entity handle");
    }

    const location = this.locations[e.slot];

    if (location === null || location === undefined) {
      throw new Error("Registry invariant broken");
    }

    return location;
  }

  isAlive(e: Entity): boolean {
    return (
      Number.isSafeInteger(e.slot) &&
      Number.isSafeInteger(e.generation) &&
      e.slot >= 0 &&
      this.alive[e.slot] === true &&
      this.generations[e.slot] === e.generation
    );
  }

  debugLocation(e: Entity): LocationSnapshot {
    const l = this.requireLocation(e);

    // Location snapshot only, NOT a stable locator.
    return {
      archetype: l.archetype,
      row: l.row,
      version: this.structureVersion,
    };
  }
```

**The code above is the opening section of `class World`.** Subsequent sections continue directly inside the same class, closing `}` at the end. When copying to run, concatenate the code blocks **in order** into one TypeScript file; do not paste explanatory prose inside the class.

### 10.1. Allocation-Failure Assumptions

The demo uses multiple array `push` calls. If an allocation throws mid-way (e.g., out of memory), columns can end up with mismatched lengths. The snippet **does not yet provide atomic rollback or a strong exception guarantee**. Production engines reserve capacities / stage transactional moves, roll back, or enforce an abort policy, tested under fault injection.

### 10.2. Generations Have a Finite Range

Here generation is a JavaScript safe integer. `destroy` must guard against generation overflow. Production systems must size generations wide enough or quarantine slots that can no longer be recycled. Never let generations wrap and make an old handle valid again.

## 11. `World`: Swap-and-Pop Row Removal and Remapping the Displaced Entity

```typescript
  private eraseStaticRow(row: number): void {
    const c = this.staticStore;
    const last = c.ids.length - 1;

    if (row < 0 || row > last) {
      throw new RangeError("STATIC row invalid");
    }

    if (row !== last) {
      const movedSlot = c.ids[last];

      c.ids[row] = movedSlot;
      c.x[row] = c.x[last];
      c.y[row] = c.y[last];

      // Entity pulled from the end into the vacated row.
      this.locations[movedSlot] = {
        archetype: "STATIC",
        row,
      };
    }

    c.ids.pop();
    c.x.pop();
    c.y.pop();
  }

  private eraseMovingRow(row: number): void {
    const c = this.movingStore;
    const last = c.ids.length - 1;

    if (row < 0 || row > last) {
      throw new RangeError("MOVING row invalid");
    }

    if (row !== last) {
      const movedSlot = c.ids[last];

      c.ids[row] = movedSlot;
      c.x[row] = c.x[last];
      c.y[row] = c.y[last];
      c.vx[row] = c.vx[last];
      c.vy[row] = c.vy[last];

      this.locations[movedSlot] = {
        archetype: "MOVING",
        row,
      };
    }

    c.ids.pop();
    c.x.pop();
    c.y.pop();
    c.vx.pop();
    c.vy.pop();
  }
```

### 11.1. Always Move *All* Columns Belonging to the Row

Suppose E4 has:

```text
id=E4
Position=(8, 10)
Velocity=(0.5, -0.25)
```

If compaction moves `ids` and `Position` yet forgets `Velocity`, the new row becomes:

```text
id=E4
Position=(8, 10)
Velocity=(another entity's values)
```

This is an **identity/data alignment** bug requiring no external cached row at all. SoA requires all columns at row `i` to belong to the same logical entity.

### 11.2. Updating the Other Entity's Mapping

Classic bug:

```typescript
// WRONG: copied data, forgot to update registry.
c.ids[row] = c.ids[last];
c.x[row] = c.x[last];
c.y[row] = c.y[last];
// Missing:
// locations[movedSlot] = {archetype:"STATIC",row};
```

After this, the entity pulled into the hole still has a mapping pointing to the popped last row. Subsequent queries can go out-of-range or read wrong data.

### 11.3. No Concurrent Mutation Mid-Delete

These example methods assume **no other reader or worker** reads the store while columns are copied one by one. Otherwise, a reader could see the new entity's ID alongside the old entity's Position between two assignments. Enforce barriers, locks, snapshots, or an exclusive-owner model rather than hoping individual assignments are atomic.

## 12. `World`: Moving Entities When Adding or Removing Velocity

```typescript
  addVelocity(e: Entity, velocity: Velocity): void {
    this.checkVelocity(velocity);
    const old = this.requireLocation(e);

    if (old.archetype === "MOVING") {
      throw new Error("Entity already has Velocity");
    }

    const position = {
      x: this.staticStore.x[old.row],
      y: this.staticStore.y[old.row],
    };

    const newRow = this.movingStore.ids.length;

    // Create new row with all preserved and added components.
    this.movingStore.ids.push(e.slot);
    this.movingStore.x.push(position.x);
    this.movingStore.y.push(position.y);
    this.movingStore.vx.push(velocity.vx);
    this.movingStore.vy.push(velocity.vy);

    // E resolves to the new archetype.
    this.locations[e.slot] = {
      archetype: "MOVING",
      row: newRow,
    };

    // Removing E from the old archetype may pull another
    // last entity into old.row; eraseStaticRow updates its mapping.
    this.eraseStaticRow(old.row);
    this.structureVersion++;
  }

  removeVelocity(e: Entity): void {
    const old = this.requireLocation(e);

    if (old.archetype !== "MOVING") {
      throw new Error("Entity has no Velocity");
    }

    const position = {
      x: this.movingStore.x[old.row],
      y: this.movingStore.y[old.row],
    };

    const newRow = this.staticStore.ids.length;

    this.staticStore.ids.push(e.slot);
    this.staticStore.x.push(position.x);
    this.staticStore.y.push(position.y);

    this.locations[e.slot] = {
      archetype: "STATIC",
      row: newRow,
    };

    this.eraseMovingRow(old.row);
    this.structureVersion++;
  }
```

### 12.1. An Operation Must Not Expose Half-Moved State

Inside `addVelocity`:

- E temporarily exists in both stores internally (prior to `eraseStaticRow`).
- The registry points to the new store before deleting the old row.
- The invariant "each entity occupies exactly one row" holds **after the entire operation completes**.

This is safe for a **single-threaded, non-reentrant demo with succeeding allocations**. For concurrent systems or callbacks that could run mid-way, design a **commit point / atomic structural phase** and shield readers from transitional states.

### 12.2. Moving Is Not Always Copying Raw Bytes

If a component owns a file handle, native resource, `std::unique_ptr`, or object with a destructor, "moving" must respect ownership; `memcpy`-ing fields cannot replace C++ move constructors and destructors.

Likewise, if a component holds subscriptions, timers, or secondary indexes, update lifetime/callback references outside the row stores. The demo contains only numeric Position/Velocity, so it does not illustrate resource cleanup.

### 12.3. Why Keep Generation Unchanged?

`addVelocity` and `removeVelocity` do not destroy the entity. It remains the same entity within its current lifetime; generation stays unchanged. Only **location and structural version** change.

If every archetype transition incremented entity generation, other systems would see stable handles turn invalid even though the entity never died—that would be a different contract requiring justification, not an inherent ECS rule.

## 13. `World`: Access via Current Handle and Entity Destruction

```typescript
  getPosition(e: Entity): Position {
    const l = this.requireLocation(e);

    if (l.archetype === "STATIC") {
      return {
        x: this.staticStore.x[l.row],
        y: this.staticStore.y[l.row],
      };
    }

    return {
      x: this.movingStore.x[l.row],
      y: this.movingStore.y[l.row],
    };
  }

  setPosition(e: Entity, p: Position): void {
    this.checkPosition(p);
    const l = this.requireLocation(e);

    if (l.archetype === "STATIC") {
      this.staticStore.x[l.row] = p.x;
      this.staticStore.y[l.row] = p.y;
    } else {
      this.movingStore.x[l.row] = p.x;
      this.movingStore.y[l.row] = p.y;
    }
  }

  getVelocity(e: Entity): Velocity | null {
    const l = this.requireLocation(e);

    if (l.archetype !== "MOVING") return null;

    return {
      vx: this.movingStore.vx[l.row],
      vy: this.movingStore.vy[l.row],
    };
  }

  updateMoving(dt: number): void {
    if (!Number.isFinite(dt)) {
      throw new Error("dt is not finite");
    }

    const c = this.movingStore;

    // Update component values only. DO NOT change layout.
    for (let i = 0; i < c.ids.length; i++) {
      c.x[i] += c.vx[i] * dt;
      c.y[i] += c.vy[i] * dt;
    }
  }

  destroy(e: Entity): void {
    const l = this.requireLocation(e);

    if (
      this.generations[e.slot] >= Number.MAX_SAFE_INTEGER
    ) {
      throw new Error("Generation reached limit");
    }

    if (l.archetype === "STATIC") {
      this.eraseStaticRow(l.row);
    } else {
      this.eraseMovingRow(l.row);
    }

    this.locations[e.slot] = null;
    this.alive[e.slot] = false;

    // Invalidate all old handles for this lifetime.
    this.generations[e.slot]++;
    this.freeSlots.push(e.slot);
    this.structureVersion++;
  }

  // Direct row read ONLY to illustrate location-cache bugs;
  // not a public API for business code.
  debugIdAt(
    archetype: Archetype,
    row: number
  ): number | undefined {
    return archetype === "STATIC"
      ? this.staticStore.ids[row]
      : this.movingStore.ids[row];
  }
```

### 13.1. Distinguish Data Updates From Structural Updates

`setPosition` changes **values** without moving rows, so it does not increment `structureVersion` in this example. `updateMoving` also updates only values; a cached snapshot of **data** may become stale, yet storage location did not move.

`create`, `destroy`, `addVelocity`, and `removeVelocity` alter membership/layout; they increment the structural version.

**Layout epoch is not the version of all data.** Reading a consistent value snapshot across writers requires separate state/data versions, locks, copies, or transactions.

### 13.2. Do Not Expose Internal Arrays

Getters return fresh value objects, not `number[]` or typed-array views. Holding a returned `Position` across migration gives a **value snapshot**, not a writable reference to live Position. To update, call `setPosition(handle, newValue)` so it resolves the current location.

### 13.3. Never Reuse Old Handles

Once `destroy` increments the generation, callers holding the old `e` can no longer access that slot. If `create` recycles the slot, it returns a new handle with the new generation.

## 14. `World`: Global Invariant Checking

An optimized engine needs a thorough check mode for tests and debug builds to catch mapping bugs early.

```typescript
  assertInvariants(): void {
    const s = this.staticStore;
    const m = this.movingStore;

    if (
      s.ids.length !== s.x.length ||
      s.ids.length !== s.y.length ||
      m.ids.length !== m.x.length ||
      m.ids.length !== m.y.length ||
      m.ids.length !== m.vx.length ||
      m.ids.length !== m.vy.length
    ) {
      throw new Error("SoA columns have mismatched lengths");
    }

    const rows = new Set<number>();

    const checkStore = (
      archetype: Archetype,
      ids: readonly number[]
    ) => {
      for (let row = 0; row < ids.length; row++) {
        const slot = ids[row];
        const location = this.locations[slot];

        if (
          rows.has(slot) ||
          this.alive[slot] !== true ||
          location === null ||
          location === undefined ||
          location.archetype !== archetype ||
          location.row !== row
        ) {
          throw new Error(
            "Broken row→location at " +
            archetype + ":" + row
          );
        }

        rows.add(slot);
      }
    };

    checkStore("STATIC", s.ids);
    checkStore("MOVING", m.ids);

    let liveCount = 0;

    for (let slot = 0; slot < this.alive.length; slot++) {
      if (this.alive[slot]) {
        liveCount++;

        if (
          !rows.has(slot) ||
          this.locations[slot] === null
        ) {
          throw new Error(
            "Live slot has no row: " + slot
          );
        }
      } else if (this.locations[slot] !== null) {
        throw new Error(
          "Dead slot still has location: " + slot
        );
      }
    }

    if (rows.size !== liveCount) {
      throw new Error("Live count differs from row count");
    }

    const freeSet = new Set(this.freeSlots);

    if (freeSet.size !== this.freeSlots.length) {
      throw new Error("Duplicate free slot");
    }

    for (const slot of this.freeSlots) {
      if (
        !Number.isSafeInteger(slot) ||
        slot < 0 ||
        slot >= this.alive.length ||
        this.alive[slot] !== false ||
        this.locations[slot] !== null
      ) {
        throw new Error("Invalid free list");
      }
    }
  }
} // End of class World.
```

### 14.1. Bidirectional Checks Must Not Be Skipped

If E4's registry entry points to row 3 after the last row was popped, checking `location→row` catches it. If a row holds E4 while the registry points elsewhere or two rows hold the same ID, checking `row→location` and `rows` catches it.

### 14.2. Complexity of the Invariant Checker

Checking all stores costs \(O(N)\) in entity/row count and allocates a `Set` to catch duplicates. Do not invoke it on every iteration of a production hot loop if it violates SLAs; run it after structural phases in tests, debug builds, fuzzing, and appropriate sampled assertions.

### 14.3. Advanced Invariants Not Checked Here

Examples not yet verified:

- All column values stay finite after `updateMoving` with huge floats.
- `freeSlots` contains **every** dead slot exactly once.
- Generations remain positive safe integers across any corruption state.
- Resource ownership / secondary indexes.
- Exception safety on allocation failure.
- Concurrency / data races.

Production systems can add checks for these per contract. The exercises ask you to extend the checker for several of these items.

## 15. Golden Tests: Proving Moves Preserve Identity

```typescript
import { strict as assert } from "node:assert";

const world = new World();

const e1 = world.create({ x: 10, y: 20 });
const e2 = world.create({ x: 30, y: 40 });
const e3 = world.create({ x: 50, y: 60 });

world.assertInvariants();

const oldE2Location = world.debugLocation(e2);
const oldE3Location = world.debugLocation(e3);

assert.equal(oldE2Location.row, 1);
assert.equal(oldE3Location.row, 2);

// E2 leaves STATIC. E3 is pulled from row2 to row1.
world.addVelocity(e2, { vx: 2, vy: -1 });
world.assertInvariants();

assert.deepEqual(
  world.getPosition(e2),
  { x: 30, y: 40 }
);

assert.deepEqual(
  world.getVelocity(e2),
  { vx: 2, vy: -1 }
);

assert.deepEqual(
  world.getPosition(e3),
  { x: 50, y: 60 }
);

assert.equal(world.debugLocation(e3).row, 1);
assert.equal(
  world.debugIdAt("STATIC", oldE2Location.row),
  e3.slot
);

// Reading E2's old row now returns E3's ID.
assert.notEqual(
  world.debugIdAt("STATIC", oldE2Location.row),
  e2.slot
);

world.updateMoving(2);
assert.deepEqual(
  world.getPosition(e2),
  { x: 34, y: 38 }
);

// E2 returns to STATIC with the exact same entity handle.
world.removeVelocity(e2);
world.assertInvariants();

assert.equal(world.getVelocity(e2), null);
assert.deepEqual(
  world.getPosition(e2),
  { x: 34, y: 38 }
);

world.destroy(e1);
world.assertInvariants();

assert.equal(world.isAlive(e1), false);

assert.throws(
  () => world.getPosition(e1),
  /Stale or invalid/
);

const reused = world.create({ x: 99, y: 100 });
world.assertInvariants();

if (reused.slot === e1.slot) {
  assert.notEqual(reused.generation, e1.generation);
}

assert.equal(world.isAlive(e1), false);
assert.deepEqual(
  world.getPosition(reused),
  { x: 99, y: 100 }
);
```

This test deliberately covers:
- An entity switching archetypes while **preserving its Position and handle**.
- Another entity getting compacted without any direct add/remove component call on it.
- An old row snapshot pointing to a different entity.
- `destroy` causing old handles to be rejected.
- Slot reuse never reverting generation to an old value.

### 15.1. Critical Tests to Add

- Destroy the last row: no displaced slot.
- Destroy first/middle rows: displaced slot remapped.
- Delete / archetype transfer when a store has only 1 row.
- Add Velocity twice: must reject per API contract.
- Remove Velocity when absent: must reject.
- Exact value copying across multiple round-trips between stores.
- Repeated insert, delete, and slot re-insertion cycles.
- Validation failures leave world state untouched.
- `debugLocation` snapshots retain old versions.
- Fuzz event sequences compared against a reference model.

## 16. Reproducing "Wrong-But-Valid" Bugs Instead of Only Checking Out-of-Bounds

Consider four entities in `STATIC`:

```typescript
const w = new World();

const a = w.create({ x: 1, y: 1 });
const b = w.create({ x: 2, y: 2 });
const c = w.create({ x: 3, y: 3 });
const d = w.create({ x: 4, y: 4 });

const cachedRowForB = w.debugLocation(b).row;
assert.equal(cachedRowForB, 1);

w.destroy(b);

// Row 1 is still in bounds, yet now holds D.
assert.equal(w.debugIdAt("STATIC", cachedRowForB), d.slot);
assert.equal(w.isAlive(b), false);

// Handle D still resolves its new location and exact value.
assert.deepEqual(w.getPosition(d), { x: 4, y: 4 });
w.assertInvariants();
```

If a subsystem writes Position using `cachedRowForB` without checking ID/generation, it silently corrupts D. Every array index stays in bounds and no exception fires.

**Never rely solely on AddressSanitizer, bounds checks, or "no crash" as proof of correctness for this bug.** Use entity-ID oracles and mapping invariants.

## 17. Structural Version / Epoch: Knowing When a Location Snapshot Is Stale

A location snapshot can carry:

```typescript
type GuardedLocation = Readonly<{
  archetype: Archetype;
  row: number;
  version: number;
}>;
```

If `World` increments `structureVersion` whenever layout changes, a consumer can check:

```typescript
// Conceptual idea:
// if (cached.version !== world.currentStructureVersion) {
//   cached = world.debugLocation(entity);
// }
```

Note that the `World` example exposes only `debugLocation`; a production API might add `getStructureVersion()` or `resolveGuarded(handle,cached)` without leaking raw arrays. Crucially, **never let callers directly read/write a row** merely because the version looks unchanged across unsynchronized threads.

### 17.1. What Do Epochs Solve and Not Solve?

Solves:

- Detecting stale location caches after a recorded structural change.
- Invalidating iterators/snapshots within an epoch scope.
- Catching structural mutations occurring between two scan phases.

Does not automatically solve:

- Data updated at **the same row** without bumping structural version.
- Entities destroyed and slots reused if handles lack generations.
- Races where a reader checks version and a writer mutates layout immediately afterward.
- Version overflow/wrap.
- Subsystems forgetting to bump version during compaction.
- Determining when old resources are safe to free while readers hold borrowed views.

### 17.2. Per-World vs. Per-Chunk Epochs

A single world-wide `structureVersion` is simple, yet invalidates **every** cached location even when an unrelated chunk changed. Finer granularity uses per-archetype/per-chunk epochs or stable chunk handles, though:

- You must define precisely which operations invalidate which references.
- Per-chunk IDs can also be reused and need generations.
- Relocating across chunks must update registries on both sides.
- Cache and concurrency complexity increases.

Only optimize epoch granularity when evidence shows global epochs cause real overhead.

## 18. Query Iterators and Structural Mutation

An ECS system scanning all `MOVING` entities:

```typescript
// Dangerous pattern if a for-loop reads internal arrays directly:
for (let row = 0; row < moving.ids.length; row++) {
  const entityId = moving.ids[row];

  if (shouldRemoveVelocity(entityId)) {
    moveToStatic(entityId); // swap-and-pops the moving row
  }
}
```

Deleting row `i` moves the last entity into row `i`. After `row++`, the loop skips the newly swapped entity; if an iterator holds a pointer to an old chunk, it can be even worse.

### 18.1. Three Common Strategies

1. **Deferred command buffer:** the system records `RemoveVelocity(e)` and executes it at the end-of-phase structural barrier.
2. **In-place with index control:** after swap-and-pop, **do not increment `i`** if row `i` must be inspected; avoid duplicate processing and define semantics clearly.
3. **Snapshot entity handles:** copy IDs/generations before running; validate each handle when applying commands; remember snapshots do not prevent other state from changing.

### 18.2. Command Buffers Still Need Ordering Policies

Given:

```text
AddVelocity(E1)
RemoveVelocity(E1)
Destroy(E1)
```

define policy:

- Apply commands in recorded order?
- Deduplicate or last-write-wins?
- Are commands after `Destroy` rejected, ignored, or logged as errors?
- Can another system read state between commands?
- At which barrier does query membership update?
- If one command fails, does the batch roll back or continue?

This is a **state contract**, not a performance detail.

## 19. Command Buffers: Deferring Layout Changes to Phase Boundaries

In ECS engines, systems commonly **read/write component values during a layout-stable phase**, while queuing structural changes into a command buffer. Once all readers/writers finish, a coordinator applies the commands.

```mermaid
flowchart LR
    A["Frame N: immutable membership/query scope"] --> B["Systems read/write component values"]
    B --> C["Command buffer: spawn/add/remove/destroy"]
    C --> D["Structural barrier"]
    D --> E["Apply commands + update mappings/epochs"]
    E --> F["Assert invariants / publish snapshot"]
    F --> G["Frame N+1: re-resolve handles"]
```

### 19.1. Command Contract

```typescript
type StructuralCommand =
  | Readonly<{
      kind: "ADD_VELOCITY";
      entity: Entity;
      velocity: Velocity;
    }>
  | Readonly<{
      kind: "REMOVE_VELOCITY";
      entity: Entity;
    }>
  | Readonly<{
      kind: "DESTROY";
      entity: Entity;
    }>;

function applyStructuralCommands(
  world: World,
  commands: readonly StructuralCommand[]
): void {
  // Example contract: apply SEQUENTIALLY in recorded order.
  // No atomic rollback if a command throws mid-way.
  for (const command of commands) {
    switch (command.kind) {
      case "ADD_VELOCITY":
        world.addVelocity(
          command.entity,
          command.velocity
        );
        break;

      case "REMOVE_VELOCITY":
        world.removeVelocity(command.entity);
        break;

      case "DESTROY":
        world.destroy(command.entity);
        break;
    }
  }

  world.assertInvariants();
}
```

This assumes the command buffer is collected after a barrier with no system still holding raw row pointers. **There is no transactional rollback here**: if the third command throws, the first two already mutated `world`. Production needs fail-fast pre-validation, transactional staging, compensating actions, or deterministic conflict policies.

### 19.2. Reconciling Handles Before and After Barriers

One system updating E1 may emit `Destroy(E1)`. After the barrier, E1's handle is invalid. Another system still holding that handle gets a clear error when calling `getPosition`. Had it held a dense row instead of a handle, it could silently mutate another entity.

### 19.3. Barriers Alone Do Not Give Every Query an Immutable Snapshot

Barriers guard **structural changes**. If multiple systems concurrently write `Position.x`, you still need ownership and data synchronization rules:

- Disjoint chunks owned exclusively per worker.
- Separate read-only snapshots and output buffers.
- System dependency graphs: writers complete before readers run.
- Atomic operations where genuinely necessary and type-appropriate.
- Per-frame double buffering.

## 20. Cached Values vs. Cached Indices vs. Borrowed References

Three ways to hold onto "what was just read":

```typescript
const location = world.debugLocation(e2);
const value = world.getPosition(e2);
const handle = e2;
```

- `location`: **location snapshot**. After a structural change it may no longer point to E2.
- `value`: **value snapshot**. Keeps the `x/y` at read time without auto-updating when Position changes.
- `handle`: **generational identity**. While E2 lives, resolves its new location; after E2 is destroyed, gets rejected.

### 20.1. Choosing by Goal

| Need | Suitable Choice | Limitation |
| --- | --- | --- |
| Inner-loop compute with pinned layout | Current row/index | Valid only inside immutable-layout scope |
| Referencing an entity across frames | Stable handle with generation | Must resolve; handle can expire |
| Sending reports to an API | Immutable value DTO with business ID | Does not represent live state automatically |
| Snapshot / debug replay | Versioned immutable snapshot | Needs lifetime/retention policy |
| Caching query results | IDs + source revision/epoch | Invalidate when layout/data changes |
| SoA kernel analysis | Borrowed column views within one phase | Never retain past barrier/buffer replacement |

### 20.2. Do Not Confuse Immutable Objects With Consistent Snapshots

`Object.freeze({x,y})` prevents mutating the frozen object ordinarily, yet does not prove `x` and `y` were read from **the same logical state** if a writer updates two columns concurrently. You need snapshots, locks, phases, or synchronization to capture consistent values in the first place.

### 20.3. Good APIs Make Misuse Harder

Instead of exposing:

```typescript
// EASY TO MISUSE:
function getRow(entity: Entity): number;
function getRawColumns(): {x: Float64Array; y: Float64Array};
```

provide:

```typescript
// BOUNDED:
function getPosition(entity: Entity): Position;
function setPosition(entity: Entity, value: Position): void;

// Or inside a kernel:
// withPinnedChunk(chunkHandle, view => { /* no structural mutation */ });
```

`withPinnedChunk` here is a **suggested API**, not yet implemented. To be safe, it must genuinely lock/pin/retain the snapshot and forbid callbacks from retaining raw views past the scope.

## 21. C++: `std::vector` Reallocation Invalidates Old Pointers and References

In C++, `std::vector<T>` stores elements contiguously. When growing beyond capacity, it can **allocate new memory and move/copy elements**.

```cpp
#include <vector>
#include <cstddef>

void example() {
    std::vector<int> values{10, 20, 30};

    int* oldPtr = &values[1]; // points into current storage

    // Request NEW capacity larger than current capacity:
    // if it reallocates, old pointers/references/iterators
    // to elements become invalid.
    values.reserve(values.capacity() + 1);

    // NEVER:
    // int x = *oldPtr;  // Undefined behavior.

    // If needed, re-resolve by index afterward.
    int current = values[1];
    (void)current;
}
```

### 21.1. `reserve` Does Not "Pin Pointers Forever"

`reserve(n)` cuts reallocations when `n` is known, yet:

- Exceeding capacity later still reallocates.
- `erase/insert` can invalidate affected iterators/references even without reallocation.
- `shrink_to_fit` can change storage per container rules.
- When the vector is destroyed or an element erased, references to ended lifetimes are always invalid.

Use capacity planning for performance and fewer allocations—**not as a long-lived pointer contract** if layout can still mutate.

### 21.2. `erase` Shifts Elements

`std::vector::erase` moves elements after the erased position. By vector rules, iterators/references at or after the erased point become invalid, including the old `end()`. A pointer that once pointed to element `i` may still lie inside allocated memory yet no longer refer to the old logical element.

### 21.3. Indices Are Not Automatically Stable Either

Switching from pointers to `size_t index` survives reallocation if elements keep their logical positions. Yet after `erase(1)`, index 2 now refers to what used to be index 3. You still need stable identity mappings and update logic, not just a variable-type swap.

## 22. Other C++ Containers: Each Has Its Own Invalidation Contract

| Container | Key Rules |
| --- | --- |
| `std::vector` | Contiguous; reallocation invalidates all element refs/iterators; `erase` invalidates at/after erased point |
| `std::deque` | Many insert/erase operations have subtle invalidation rules; never assume iterators/refs stay stable |
| `std::list` | Nodes keep addresses across inserts elsewhere; iterators/refs to erased nodes still invalidate |
| `std::unordered_map` | Rehash invalidates iterators, though typically preserves references/pointers to elements; `erase` invalidates erased element |
| `std::map` | Node-based; inserts preserve iterators/refs to other nodes; `erase` invalidates erased node |
| Custom arena/pool | Depends completely on lifetime, compaction, and resource/lease protocols |

This table summarizes general standard-container guarantees. **Read exact invalidation rules for each operation**, especially with `deque`, `swap`, move assignment, allocators, and node extraction.

### 22.1. Indirection Trades One Invalidation Risk for Another

One approach:

```cpp
#include <memory>
#include <vector>

struct EntityData {
    int hp;
};

std::vector<std::unique_ptr<EntityData>> entities;
```

When the vector moves `unique_ptr`s on reallocation, heap-allocated `EntityData` usually **does not move** just because the `unique_ptr` moved. However:

- If a `unique_ptr` is erased/reset, raw pointers to `EntityData` become dangling.
- If entity data is compacted/recreated elsewhere, pointers still go stale.
- Extra indirection can hurt cache locality compared to packed components.
- Holding a raw pointer never protects against **logical lifetime** ending.

In DOP, the common solution is `stable handle → location`, keeping dense storage while managing invalidation explicitly.

## 23. Rust: The Borrow Checker Stops Some Pointer Bugs, Not Stale Indices

Rust safe references and borrowing rules block many cases of mutating a container while references remain borrowed unsafely. Yet **an integer index** stays type-valid even when its logical meaning is broken.

```rust
fn main() {
    let mut ids = vec!["E1", "E2", "E3", "E4"];

    let cached_index_of_e2 = 1usize;

    // swap_remove replaces row 1 with the last element, shrinking len.
    let removed = ids.swap_remove(1);

    assert_eq!(removed, "E2");
    assert_eq!(ids, vec!["E1", "E4", "E3"]);

    // No crash: index 1 is still in bounds,
    // yet it holds E4, not E2.
    assert_eq!(ids[cached_index_of_e2], "E4");
}
```

### 23.1. Borrowing Is Not Logical Identity

Rust rejects code like:

```rust
// Shown as a non-compiling anti-pattern
// when the reference is used across mutation:
// let current = &ids[1];
// ids.swap_remove(1);
// println!("{}", current);
```

The borrow checker stops an entire class of reference aliasing/mutation bugs. Still, it **cannot know** that `cached_index_of_e2=1` meant "always E2." After `swap_remove`, integer `1` remains a valid `usize`.

### 23.2. Safe Rust Still Needs Generational Handles

A slot map or ECS storing handles with generations/versions prevents an old ID from hitting a reused slot. Various Rust crates offer such structures, each with its own implementation semantics. Plain `usize` indices into a `Vec` never become generational keys automatically.

### 23.3. Raw Pointers and `unsafe`

In `unsafe` Rust, holding a raw pointer into a buffer across a `Vec` reallocation and dereferencing it causes undefined behavior. Memory safety invariants must be proven under Rust's lifetime/aliasing rules; the standard safeguard is **never holding raw pointers across mutations that can invalidate them**.

## 24. `ArrayBuffer`, Typed-Array Views, and Transferred/Resized Buffers

In JavaScript, a `Uint8Array` can be a view over an `ArrayBuffer`. Distinguish:

- `subarray`: creates a view sharing the backing store.
- `Uint8Array.prototype.slice`: copies values into a new typed array.
- `ArrayBuffer` transfer: transfers backing-store ownership to a new object; the source buffer becomes **detached**.
- Resizable `ArrayBuffer`: view lengths/offsets can change after resize depending on how the view was created and runtime support.
- `SharedArrayBuffer`: memory shared across agents/threads requiring synchronization; lacks the same detach/transfer semantics as ordinary `ArrayBuffer`.

### 24.1. Buffer Transfer Invalidates Source Views

```typescript
const buffer = new ArrayBuffer(16);
const view = new Uint8Array(buffer);

view[0] = 42;

const moved = structuredClone(
  { bytes: buffer },
  { transfer: [buffer] }
);

// Ordinary source ArrayBuffer is now detached.
console.log(buffer.byteLength); // 0

const received = new Uint8Array(moved.bytes);
console.log(received[0]); // 42

// Do not keep reading/writing through the old "view" as valid.
// Behavior on accessing a detached view depends on the operation/API.
```

`structuredClone` with transfer is supported in modern runtimes, though verify availability/types in your target environment. The example deliberately avoids using the source view after detaching.

### 24.2. Row Index and Backing Buffer Are Two Separate Dimensions

Even if `row=5` stays unchanged, replacing the entire typed-array buffer leaves an old view pointing at **stale storage** rather than authoritative state. Conversely, keeping the same buffer while compacting rows makes the index point to the wrong entity.

Track:

\[
(\text{storage identity},\ \text{row},\ \text{epoch})
\]

instead of storing `row` alone.

### 24.3. Zero-Copy Needs an Owner

A borrowed `subarray` fits inside a hot loop when the buffer is pinned—never resized, transferred, or recycled within that scope. Returning a view outside while a pool recycles the backing store lets consumers see data change "mysteriously" through the exact same view object.

**Zero-copy is an ownership and lifetime contract, not just skipping a copy call.**

## 25. Moving Values That Own Resources: Never Copy Raw Bytes Recklessly

When moving components or elements, many types are not plain numeric data.

Consider a C++ component:

```cpp
#include <memory>
#include <cstddef>

struct ResourceComponent {
    std::unique_ptr<int[]> data;
    std::size_t length;
};
```

Copying bits of `std::unique_ptr` via `std::memcpy` to "move a component" creates two objects thinking they own the same allocation, causing double-frees or object-model violations. This is **undefined behavior** for non-trivial types, not a legal optimization.

### 25.1. Use Move Semantics Per Contract

```cpp
#include <utility>
#include <vector>

void moveElement(
    std::vector<ResourceComponent>& src,
    std::vector<ResourceComponent>& dst,
    std::size_t index
) {
    // Conceptual sketch only: needs bounds, exception/allocation
    // guarantees, and external entity-location updates.
    dst.push_back(std::move(src.at(index)));

    // src[index] becomes a valid moved-from object
    // obeying its type contract.
    // Removing the src row afterward must also update the ID column.
}
```

**Not yet a complete ECS move algorithm.** Production must:
- Ensure the target row is built before committing mappings, or roll back on failure.
- Invoke destructors/cleanup on removed components.
- Guarantee move operations meet exception-safety requirements.
- Update mappings for both the moved entity and the compacted entity.
- Never retain raw references across lifetime-ending moves.

### 25.2. Plain Numeric Columns

`Float32Array`/`Int32Array` can copy by index or typed-array operations for raw numeric payloads per contract. Still, even when **bytes copy cleanly**, if `entityId→row` is wrong, data remains attached to the wrong entity.

### 25.3. Internal References to Other Objects

One component may reference another entity. Moving the referencing component does not change the target entity's ID; however, a raw pointer to the target component's storage location can go stale. Store stable entity handles with generations rather than embedding raw row addresses of other entities into long-lived data.

## 26. SoA: "Column Synchronization" Is an Unbreakable Invariant

Structure of Arrays stores:

```text
row:       0        1        2
id:       E1       E2       E3
x:        10       20       30
y:         1        2        3
vx:      0.1      0.2      0.3
vy:      1.1      1.2      1.3
```

Sorting each column independently by value destroys field association:

```typescript
// ANTI-PATTERN: sorting individual columns independently.
x.sort((a, b) => a - b);
vx.sort((a, b) => a - b);
// From here, vx[i] no longer necessarily belongs to x[i]'s entity.
```

### 26.1. Right Way: Sort Row Permutations

One approach:

```typescript
type Columns = Readonly<{
  ids: readonly string[];
  x: readonly number[];
  vx: readonly number[];
}>;

function sortedRowsByX(c: Columns): Columns {
  const n = c.ids.length;

  if (c.x.length !== n || c.vx.length !== n) {
    throw new Error("Columns have different lengths");
  }

  const indices = Array.from(
    { length: n },
    (_, i) => i
  );

  indices.sort((a, b) =>
    c.x[a] - c.x[b] ||
    (c.ids[a] < c.ids[b] ? -1 : c.ids[a] > c.ids[b] ? 1 : 0)
  );

  return {
    ids: indices.map(i => c.ids[i]),
    x: indices.map(i => c.x[i]),
    vx: indices.map(i => c.vx[i]),
  };
}
```

This version produces **new copies** without mutating inputs and keeps all columns aligned. Production must handle `NaN`/non-finite values, deterministic tie-breaking, memory overhead, and updating `idToRow` if the output becomes authoritative storage. This function does not update any external registry on its own.

### 26.2. Sort Cost and Pointer Stability

Sorting/compacting can improve query locality while invalidating cached row indices. If subsystems hold references, you must:

- Sort during a safe phase.
- Build an `oldRow→newRow` permutation map.
- Rebuild/update the `ID→row` index.
- Invalidate cached locations.
- Block readers from touching the old layout while sorting.

### 26.3. Do Not Confuse "Equal Column Lengths" With "Matching Entities"

Two equal-length columns can still have a few rows misaligned. Checkers must verify **ID alignment and expected values by stable ID**, not merely lengths.

## 27. SIMD and Batch Kernels: When Are Pointers Valid?

A SIMD kernel typically assumes:

- Columns keep stable base addresses and strides throughout execution.
- Element/chunk counts remain constant during the loop.
- Lanes read/write only permitted ranges.
- Tail handling stays within buffer bounds.
- No worker alters layout or reallocates buffers mid-kernel.

If a system adds Velocity and reallocates `movingStore` while a kernel holds pointers to `x/vx`:

```text
Worker A: loads base pointer + row range
Worker B: adds component → reallocates/moves columns
Worker A: keeps reading the old pointer
```

In native code, reading the old pointer causes undefined behavior. In managed runtimes, the old view may read stale storage (if still reachable) and compute on non-authoritative data, or fail on detached/resized buffers.

### 27.1. Never Hold Raw Views Across Structural Barriers

Good contract:

```text
Acquire chunk lease/snapshot
  → run kernel on stable columns
  → release lease
  → structural barrier
  → mutate/migrate/compact
  → publish new structure epoch
```

If a kernel needs data across multiple frames, it should hold **an independent snapshot** or an owned buffer-pool lease, not an unbounded borrowed pointer.

### 27.2. Test Tail Sizes

For vector width \(W\), test:

\[
N\in\{0,1,W-1,W,W+1,2W-1,2W,2W+1\}.
\]

If compaction shrinks `N` mid-loop, an old tail mask can touch deleted rows or another entity's row. Correctness covers not only array bounds but **row ownership** and epoch.

### 27.3. Faster Arithmetic Does Not Mean Valid Layout

An AVX/SIMD kernel can finish much faster yet still compute garbage if input columns lost ID alignment after a migration. Keep a scalar/reference implementation to verify per-entity outputs in tests, and benchmark only after invariants pass.

## 28. Sparse Sets and Dense/Sparse Mappings Have Stale-Index Bugs Too

A typical sparse set has:

```text
denseEntities[]  = [E1, E5, E8]
denseValues[]    = [V1, V5, V8]
sparse[E1]       = 0
sparse[E5]       = 1
sparse[E8]       = 2
```

When deleting E5 via swap-and-pop:

```text
denseEntities[]  = [E1, E8]
denseValues[]    = [V1, V8]
sparse[E8]       = 1
sparse[E5]       = absent
```

Forgetting to update `sparse[E8]` leaves E8 pointing to out-of-bounds row 2.

### 28.1. Check Both `sparse→dense` and `dense→sparse`

Invariants:

\[
denseEntities[sparse[e]]=e
\]

for every entity `e` possessing the component, and:

\[
sparse[denseEntities[r]]=r
\]

for every dense row `r`.

Never treat default `0` in a sparse array as "absent," because row 0 is valid. Use an occupancy bit, out-of-range sentinel, generation, or explicit mapping.

### 28.2. ID Reuse and Generations

If `sparse[E5]` was deleted while an old handle to E5 survives and the entity slot is recycled, verify generations in the entity registry. A sparse set solves **component presence/indexing**; it does not automatically protect entity identity across reuse.

### 28.3. Two Levels of Indirection Are Not Automatically Bad

`EntityHandle→EntityRegistry→ComponentDenseRow` adds one lookup step over a cached pointer in exchange for:

- Stable logical references across compaction.
- Dense scans for hot component systems.
- Detection of stale entity handles.
- Debug instrumentation and invariants.

Measure real workloads instead of ripping out indirection just to save one lookup.

## 29. Database Positions and Pagination Are Not Business IDs

A similar mistake happens in SQL: a client caches "row 100" as if it were a fixed customer.

```sql
-- Without ORDER BY: order is unspecified.
SELECT customer_id, amount_minor
FROM transactions
LIMIT 1 OFFSET 100;
```

Even with `ORDER BY created_at`, tied timestamps leave order nondeterministic without a tie-breaker. Inserts or deletes during pagination cause `OFFSET 100` to point to a different record.

### 29.1. Use Stable Keys and Deterministic Ordering

```sql
SELECT transaction_id, created_at, amount_minor
FROM transactions
WHERE tenant_id = $1
ORDER BY created_at DESC, transaction_id DESC
LIMIT 100;
```

For subsequent pages via keyset pagination, use a cursor of `(created_at, transaction_id)` matching the sort direction and scope; note that keysets **do not create an immutable snapshot** if rows can mutate their sort keys.

### 29.2. Physical DB Row Locations Are Not Durable Identities Either

In PostgreSQL, `ctid` is the physical location of a row version inside a table. It changes on updates, `VACUUM FULL`, and storage reorganization; never use it as a long-lived business key. Other DBMSs have their own row locators with distinct contracts.

Use primary keys and revisions/versions; never store file offsets or row numbers as identity across migrations.

### 29.3. Stable Business IDs Still Need Guardrails Against Meaning Drift

If an upstream source recycles the same ID for a different entity or an app caches stale versions, ID alone may not suffice. Contracts may require `{id,revision}`, source watermarks, record generations, or explicit tombstone semantics.

## 30. Object Pools, Arenas, and "Returning a Buffer to the Pool"

A pool reuses slots/buffers for speed. Example:

```text
Borrow buffer slot 4 → Request A
Release slot 4
Borrow buffer slot 4 → Request B
```

A raw reference from Request A to slot 4 still points to **valid memory**, now belonging to Request B.

This is **ownership use-after-release**, even if memory-safety tools in managed runtimes do not flag it.

### 30.1. Lease Tokens With Generations

You can define:

```typescript
type BufferLease = Readonly<{
  poolId: string;
  slot: number;
  generation: number;
}>;
```

The pool checks generation and `BORROWED` status before every operation. On release, generation increments before reusing the slot; stale leases are rejected.

### 30.2. Never Treat Tokens as Raw Access Checks Only

If the API also hands out a mutable `Uint8Array` view directly and callers retain it past release, checking the token on API calls **does not stop** them from mutating that view. Pick one safeguard:

- Never expose mutable views outside the borrow scope.
- Clone when callers need long-lived snapshots.
- Detach/transfer when runtime and design permit.
- Block reuse until all readers release.
- Rely on ownership/borrow checkers in suitable languages.

### 30.3. Zero-Copy Still Requires Lifecycle Management

Avoiding copies trades CPU time for lifetime management and concurrency complexity. Measure memory retention, lease contention, GC/native allocations, and use-after-release risk.

## 31. Concurrency: Reading Version, Then Row, Then Version Can Still Race

An idea that looks safe:

```text
Reader:
  v1 = world.version
  row = world.locations[entity]
  read component[row]
  v2 = world.version
  if v1 == v2 then accept
```

**Not automatically safe.** A writer can move or free storage while the reader is mid-read. In languages where non-atomic data races are undefined behavior (like C++/Rust), checking version after reading **does not legitimize** a data race. In JS shared memory, unsynchronized reads can observe torn updates.

### 31.1. Proper Memory Models and Synchronization Are Required

Strategies:

- **Read/write locks:** writers take an exclusive lock when changing layout; readers hold shared locks in scope.
- **Phase barriers:** workers finish reading before the coordinator migrates layout.
- **Immutable snapshots / copy-on-write:** readers keep old live versions; writers publish new versions.
- **RCU / epoch reclamation:** writers retain old storage until active readers finish, with exact memory ordering.
- **Stable pins/leases:** forbid reallocating/freeing borrowed chunks.
- **Actor ownership:** a single owner thread manages layout; workers send commands and receive value snapshots.

### 31.2. ABA on Slots and Rows

If a row is deleted, reassigned to another entity, and the version wraps back to the same number, a cached locator can look unchanged. Wide generations/versions and slot-quarantine policies reduce risk; **never use finite wrapping counters without a policy** if correctness depends on them.

### 31.3. Do Not "Fix" It With Atomics on a Single Column

Atomic loads/stores on `x[row]` do not keep `entityId ↔ row` or `Position.x/y` bound to **the same entity**. Single-field atomicity is not structural consistency across an entity row.

### 31.4. Migrations Need a Commit Point

A production migration step typically follows:

1. Verify owner and entity handle.
2. Prepare destination capacity/resources.
3. Copy/move components respecting lifecycles.
4. Commit authoritative mappings and query membership.
5. Clear/remove source row; remap displaced entity.
6. Publish version/barrier once invariants hold.
7. Reclaim old storage only after no valid readers remain.

Exact sequencing varies by engine, yet **readers must only ever observe valid committed states**, never half-migrated rows.

## 32. Design Options and Costs

| Option | Strengths | Costs / Risks |
| --- | --- | --- |
| Long-lived cached raw pointer/index | Fast lookup | Stale on move/delete; hard lifetime control |
| Resolve stable ID on each access | Clear correctness, easy diagnostics | Extra indirection/lookup |
| Generational handles | Prevents slot-reuse aliasing | Must manage generation/overflow |
| Structural epochs | Detects stale cached locators | Coarse invalidations; does not synchronize concurrency alone |
| Dense swap-and-pop | `O(1)` row delete, strong locality | Loses order; must remap last entity |
| Tombstones / deleted flags | Avoids immediate row movement | Gaps, fragmentation, requires later compaction |
| Node-based stable addresses | References survive unrelated inserts | Poor locality, allocation/indirection |
| Immutable versioned snapshots | Stable readers | Copy/retention/GC across versions |
| Deferred commands / barriers | Clear mutation rules | Command-application latency and batch semantics |
| Pinned chunks / leases | Safe kernels within scope | Can delay compaction or retain memory |
| External stable IDs + queries | Simple at API/DB boundaries | Needs indexes/snapshots/valid revisions |

### 32.1. No Single Choice Fits All Cases

If an algorithm runs thousands of ops on a stable chunk within a single frame, direct indices inside that scoped phase are reasonable. If a UI reference persists across frames and structural edits, stable handles are safer.

**Good designs separate "inside a compute phase" from "across lifetime boundaries."** Use fast indices inside protected hot loops and expose only handles outside.

### 32.2. When Not to Compact Immediately

Choose tombstones + periodic compaction when:

- Readers need stable relative positions for a window of time.
- High structural churn makes eager moves too expensive.
- Compaction can run at a separate barrier.
- Memory fragmentation fits within budget.
- ID/handle contracts remain intact.

Tombstones do not mean "never invalidate." When periodic compaction finally runs, cached rows must still be invalidated or re-resolved.

## 33. Property-Based and Model-Based Testing for Stale-Location Bugs

Golden tests check one scenario; model-based tests exercise **arbitrary operation sequences**.

### 33.1. Layout-Independent Reference Model

Use a `Map` keyed by stable ID/generation:

```typescript
type ModelRecord = {
  position: Position;
  velocity: Velocity | null;
};

const reference = new Map<
  string,
  ModelRecord
>();

function modelKey(e: Entity): string {
  return String(e.slot) + ":" + String(e.generation);
}
```

The reference model stores no dense rows, so it won't share swap-and-pop bugs. Apply every command to both `World` and `reference`; after each step:

- Compare live entity counts and ID/generation sets.
- Compare Position/Velocity by stable handle.
- Assert all row and registry invariants.
- Assert no duplicate slots or broken secondary refs.
- Confirm stale handles throw/reject.
- Verify serialized/output values.

### 33.2. Operations to Randomize

- `create(Position)`.
- `addVelocity(entity,v)` for `STATIC` entities.
- `removeVelocity(entity)` for `MOVING` entities.
- `setPosition(entity,p)`.
- `updateMoving(dt)`.
- `destroy(entity)`.
- Attempt reads/writes on stale handles.
- Reuse slots after multiple destroys.
- Take `debugLocation` snapshots prior to structural mutations.
- Query by component signature before/after barriers.

Generators must **pick commands meeting preconditions** for positive tests. Negative tests intentionally issue invalid commands and check error types, never mixing test-setup errors with engine bugs.

### 33.3. Short Sequence That Quickly Catches Bugs

```text
1. create A,B,C,D in STATIC
2. record location(C)
3. addVelocity(B)
4. assert Position(C) intact after C shifts rows
5. addVelocity(A)
6. removeVelocity(B)
7. destroy(C)
8. create E (may reuse slot)
9. assert old handle(C) invalid
10. assert all registry↔storage invariants
```

### 33.4. Shrinking on Failure

If seed 42 runs 10,000 commands and hits a mismatch, shrink the sequence by dropping unrelated commands while keeping preconditions valid. Aim for a minimal reproducer like:

```text
create E1
create E2
create E3
remove E2
read E3
```

Keep that minimal case as a regression test before continuing optimization.

## 34. Differential Testing: Compare by ID, Not Row Order

When replacing a legacy object map with ECS/SoA, do not compare:

```typescript
// WRONG when layout order differs despite identical entity data:
// JSON.stringify(legacyRows) === JSON.stringify(ecsRows)
```

Legacy may retain insertion order while ECS swap-and-pop reorders rows. If storage order **is not part of the contract**, compare by stable ID:

1. Capture snapshots from both implementations at the same logical version.
2. Verify each ID appears exactly once.
3. Map ID/generation → component signature/values.
4. Diff ID sets (missing, extra, duplicates).
5. Compare each component value per contract.
6. Apply float tolerances where permitted; never round money arbitrarily.
7. Compare errors/side effects and state transitions for non-read operations.

### 34.1. An Oracle That Catches Mapping Bugs

If E3 compacts into row 1 while `entityLocation[E3]` still says row 2, summing `Position.x` might still pass. Only a per-entity ID comparator detects E3's Position is lost or misbound.

### 34.2. Same-Snapshot Shadow Runs

If legacy reads the world before a structural change and candidate reads after it, mismatches may just reflect **different snapshots**. Pin phases/versions or replay identical command logs. Never classify cross-snapshot comparisons as clean matches or clear bugs.

### 34.3. Never Let Shadow Runs Mutate Production

A shadow ECS candidate runs on clones, sandboxes, or snapshots without duplicating events or altering authoritative storage. Emit pure command decisions with one authoritative owner committing, following DOP's separation of processing from side effects.

## 35. Diagnostics: Meaningful Signals, Logs, and Metrics

| Symptom | Likely Mechanism | First Check |
| --- | --- | --- |
| Wrong data after deleting middle entity | Swap-and-pop failed to remap last entity | Assert `id→row→id` |
| Wrong data only after add/remove component | Archetype move and stale query cache | Snapshot signature, old/new locations |
| Crash after vector growth | C++ pointer invalidated by reallocation | Capacity, sanitizers, lifetimes |
| No crash yet wrong entity mutated | Cached row still within array bounds | Live stable ID at that row |
| Bugs only after sort/compaction | SoA columns not reordered by same permutation | Per-ID values, all-column alignment |
| Bugs after buffer pool reuse | Borrowed view outlived lease | Slot/generation, borrow counts |
| Bugs after event loop / worker resume | Structural epoch changed mid-operation | Versions/ownership/barriers |
| Fails only for `N` near vector width | SIMD tail/mask used stale length | Boundary sizes, chunk epochs |
| Fails after snapshot reload | Different state/data version or mapping | Source revision and handle generation |
| Fails after destroy/recreate on same slot | ABA / stale entity handle | Generations, free-list protocol |
| Memory grows after compaction | Retired chunks/views still reachable | Ownership, snapshot leases / GC roots |
| DB pagination bugs | Unstable `OFFSET`/row order | Stable keysets and snapshot versions |

### 35.1. Log Identity and Lifecycle, Not Just Addresses

Example diagnostic event:

```json
{
  "op": "MOVE_ENTITY",
  "entitySlot": 42,
  "entityGeneration": 7,
  "from": { "archetype": "STATIC", "row": 3 },
  "to":   { "archetype": "MOVING", "row": 12 },
  "displacedSlot": 99,
  "displacedFromRow": 8,
  "displacedToRow": 3,
  "structureVersion": 314
}
```

Values are illustrative. Real diagnostic events should emit **post-commit** and never serve as a source of truth to repair mappings. Avoid logging sensitive components or unpermitted raw PII IDs in telemetry.

### 35.2. Useful Metrics

- `structural_moves_total` by operation type.
- `swap_pop_displacements_total`.
- `stale_handle_rejections_total`.
- `stale_location_attempts_total` when guarded locators exist.
- `archetype_chunk_occupancy`.
- `invalid_mapping_invariant_failures_total`.
- `query_iterator_invalidations_total`.
- `outstanding_chunk_leases` and `retired_chunk_bytes`.
- `world_structure_version` in debug traces (do not use as a high-cardinality metric label).

### 35.3. Fail Tests Close to the Bug Source

If `eraseStaticRow` forgets to update a mapping, catching it **immediately after structural mutation** with an invariant checker beats discovering a wrong UI render 100 frames later. In debug builds, bumping `epoch`, running assertions, or poisoning freed slots/sentinels surfaces stale accesses early—just keep diagnostic helpers from accidentally becoming uncontrolled production behavior.

## 36. Checklist Before Holding Any Location Reference

| Question | What to Verify |
| --- | --- |
| **Identity** | Is this a stable entity ID or just a dense row? |
| **Lifetime** | Is the entity/buffer still alive in the same generation? |
| **Structural change** | Can delete/insert/sort/compact/realloc/archetype-move occur? |
| **Owner** | Who is permitted to alter layout in this scope? |
| **Epoch** | Is the version still valid, with reads/writes synchronized? |
| **Lookup** | Does `ID→location` update after every move? |
| **Displaced row** | Was the entity pulled from the tail into the gap remapped? |
| **SoA** | Did every component column move together for the logical row? |
| **Resources** | Do components own native/file/heap resources needing move/cleanup? |
| **Iterators** | What are the container's invalidation rules for this operation? |
| **Vectors / typed arrays** | Can backing storage reallocate, resize, transfer, or detach? |
| **Queries** | Can iteration be interrupted by a structural mutation? |
| **Concurrency** | Are locks, barriers, leases, or snapshots guarding readers/writers? |
| **Free list** | Do recycled slots use safe generations? |
| **Secondary indexes** | Do caches/indexes still hold old rows? |
| **Serialization** | Are you transmitting stable IDs/values instead of transient rows? |
| **Tests** | Do you have "wrong-but-valid" golden cases, not just out-of-bounds? |
| **Fuzzing** | Have you tested spawn/add/remove/destroy/reuse sequences? |
| **Observability** | Do moves log ID/generation/old/new positions? |
| **Performance** | Have indirection and locality been measured *after* correctness passes? |

### 36.1. Concise Rule

**To hold long-term, hold *identity*; to process fast, borrow *location* within a layout-protected phase.**

Store locations across phases only when an explicit mechanism detects staleness or re-resolves after mutation.

## 37. Practice Exercises

### Exercise 1: `splice` and Wrong Index

Array `[A,B,C,D]`, cache C's index as 2, then remove B via `splice(1,1)`.

**Requirement:** Who does index 2 now point to? Write a test proving no crash occurs yet identity is wrong.

**Hint:** D; C moved to index 1.

### Exercise 2: Swap-and-Pop at the Front

Array `[E1,E2,E3,E4]`, delete E1 via swap-and-pop.

**Requirement:** Draw the new array and identify which entity needs a mapping update.

**Hint:** E4 moves to row 0; E4's location must update from row 3 to row 0.

### Exercise 3: Deleted vs. Displaced

Delete E2 at row 1 in `[E1,E2,E3,E4]`.

**Requirement:** Contrast registry updates for E2 and E4; why is checking only `!isAlive(E2)` insufficient?

**Hint:** E4 remains alive while its location changed.

### Exercise 4: Archetype Migration

A holds `[E1,E2,E3]`, B holds `[E4]`. Add Velocity to E2.

**Requirement:** Draw both arrays post-migration, list all locations needing updates, and list preserved components.

**Hint:** E2 moves to B/row1; E3 moves to A/row1; E2's Position is preserved.

### Exercise 5: Run the Sample `World`

Assemble the `World` snippets from Sections 10–14 into one TypeScript file.

**Requirement:** Run Section 15's golden tests, plus tests for destroying the last row and toggling Velocity repeatedly.

**Hint:** Call `assertInvariants` after every structural operation.

### Exercise 6: Generations and Slot Reuse

Create E1, destroy it, create E2 which may reuse the slot.

**Requirement:** Why is a slot-only handle unsafe? Assert differing generations and that the old handle always rejects.

**Hint:** ABA via slot reuse.

### Exercise 7: Live Handle, Stale Location

Save `debugLocation(E2)`, call `addVelocity(E2)`, then call `getPosition(E2)`.

**Requirement:** Why did generation stay the same while location changed? Where must versions be checked?

**Hint:** Structure version and re-resolution.

### Exercise 8: Forgetting to Update the Displaced Entity

Deliberately delete `locations[movedSlot] = ...` in `eraseStaticRow`.

**Requirement:** Find a minimal operation sequence that fails `assertInvariants`. Why can deleting only the last row hide the bug?

**Hint:** Must delete/migrate a non-last row.

### Exercise 9: Desynchronized SoA Columns

`ids/x/y/vx/vy` all share the same length. During compaction, code copies only `ids/x/y`.

**Requirement:** Build a fixture with distinct values per entity and show the mismatch; why do length checks miss it?

**Hint:** Per-ID expected component values.

### Exercise 10: Sort Permutation

Given `ids=[C,A,B]`, `x=[3,1,2]`, `vx=[30,10,20]`.

**Requirement:** Sort by `x` and produce aligned `ids/x/vx`; update `ID→row` for authoritative output.

**Hint:** Use permutation indices; never sort columns independently.

### Exercise 11: C++ `vector` `reserve`

Hold `int* p=&v[1]`, then call `v.reserve(v.capacity()+1)`.

**Requirement:** Why must `p` not be dereferenced? Contrast with holding an index when the vector reallocates without reordering.

**Hint:** Invalidated storage address vs. logical row identity.

### Exercise 12: Rust `swap_remove`

Use a `Vec` holding A,B,C,D, cache B's index, then call `swap_remove(1)`.

**Requirement:** Why can safe Rust still return the wrong logical item despite memory safety?

**Hint:** The borrow checker does not enforce the business meaning of an integer index.

### Exercise 13: Typed-Array Transfer

Create an `ArrayBuffer`, a view, and transfer it via `structuredClone(...,{transfer:[buffer]})`.

**Requirement:** Check that the source buffer is detached and explain why consumers must obtain a new view.

**Hint:** Storage ownership moved; the old view is no longer valid for access.

### Exercise 14: Buffer Pool Leases

A buffer pool returns `{slot,generation}` while also exposing a mutable view.

**Requirement:** Why can generation checks not stop a consumer from retaining and mutating the view post-release? Propose a safer API.

**Hint:** Scoped borrows, cloning, or blocking reuse.

### Exercise 15: Command Buffers and Conflicts

Within one frame, `AddVelocity(E)`, `Destroy(E)`, and `RemoveVelocity(E)` are queued.

**Requirement:** Specify sequential application, error handling, and barrier policies. Why is "just queuing them" insufficient?

**Hint:** Later commands can hit stale handles; there is no rollback in the example.

### Exercise 16: Iterator Skip

Iterate `MOVING` with `for(row++)` and swap-and-pop row 1 in-place.

**Requirement:** Which entity can be skipped? Write a valid traversal that neither skips nor double-processes rows, or use deferred commands.

**Hint:** The row receiving the displaced entity must be re-examined.

### Exercise 17: Concurrent Query Read/Write

A reader reads `version`, resolves `row`, a writer changes layout, and the reader reads data then re-checks `version`.

**Requirement:** Why does double-checking `version` alone not provide memory safety? Design appropriate locking/epochs/snapshots.

**Hint:** Non-atomic data races and reclamation before the reader completes.

### Exercise 18: Database Pagination

A client caches `OFFSET 100` treating it as a specific customer.

**Requirement:** Explain what happens when rows are inserted or plans/orders shift; design stable keys, tie-breakers, and snapshots/revisions.

**Hint:** Logical identity is not an offset or physical row location.

### Exercise 19: Fuzzing the World

Write a generator of 10,000 valid seeded commands comparing `World` against a reference `Map` by entity handle.

**Requirement:** Check invariants after every structural change and shrink any failing seed.

**Hint:** Include create/add/remove/destroy/reuse; compare per-ID values, not row order.

### Exercise 20: Production Migration Design

A simulation using object references for entities wants to migrate to chunk-based ECS with SIMD.

**Requirement:** Design a migration plan with stable handles, generations, deferred structural changes, snapshots/rollback, differential tests, and churn-realistic benchmarks.

**Hint:** Cut over only after per-entity semantics match and end-to-end metrics confirm gains; never rely solely on kernel throughput.

## 38. Key Takeaways

**Holding a location reference after data has moved** is one of the easiest bugs to introduce in layout-optimized systems. Worse than crashing, it frequently **reads or corrupts another entity sitting at a still-valid position**.

Principles to remember:

1. **ID is not row:** stable entity handles and ephemeral storage locations are separate contracts.
2. **Every structural change updates both sides:** the moved entity and the entity pulled into the gap; update all related columns/indexes.
3. **Generations guard against slot reuse; epochs guard against stale locations:** two version concepts serving different roles, neither replacing synchronization.
4. **Never retain pointers/iterators/views past their lifetimes:** container reallocation, erasure, buffer detach/reuse, and archetype migration each have their own invalidation rules.
5. **SoA must keep columns aligned by ID:** equal array lengths alone do not prove values belong to the same entity.
6. **Queries need barriers/snapshots:** never iterate cached rows while mutating structure without an explicit policy.
7. **Resources and concurrency require ownership:** moving plain numeric columns differs from moving resource-owning objects/native buffers; readers/writers need safe commit/reclamation.
8. **Test by identity:** golden, property-based, and differential tests must compare per-ID/per-generation, not just totals or absence of crashes.
9. **Optimize after correctness:** direct row indices can be very fast inside a layout-pinned hot kernel, while stable handles belong on cross-phase references.
10. **DOP separates contracts from representations:** replacing object graphs with dense ECS chunks, batching, or SIMD must preserve entity identity and domain semantics.

In **DATA_ORIENTED_PROGRAMMING**, a sound design does not abandon cache locality or dense arrays to keep references safe. It places **identity at stable boundaries**, borrows **locations inside protected processing scopes**, updates mappings on every move, and verifies invariants with tests. Storage layouts can then evolve for performance while **identity and business values remain intact**.
