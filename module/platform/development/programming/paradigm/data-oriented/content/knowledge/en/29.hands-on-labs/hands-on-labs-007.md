# Building a Dense Data Store with Stable Identity

> **Chapter:** Hands-On Labs  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Lab:** Design, implement, and verify a columnar data store (SoA) with densely packed rows, fast insert/remove operations, and generational *entity handles* so identity does not depend on physical position.

A dense data store is often a good choice for loops that execute many times: data is contiguous, there are few holes, only required columns need to be read, and processing can run in batches. However, a problem appears immediately when removing an element from the middle: to keep arrays dense, we move the last element into the hole. **A row index stored elsewhere will no longer represent the same entity.**

If you only use `row=5` as an identifier, a deletion can cause row 5 to hold a different object while still being a valid index. This is a *wrong-but-valid* bug: the program does not crash, yet it modifies the wrong entity. If a slot ID is reused without a generation, a reference to a dead entity can suddenly become valid again for a newly created entity.

This lab builds a data store that solves two requirements simultaneously:

1. **Dense storage** to preserve locality for Position/Velocity/Active scans.
2. **Stable identity across the entity lifecycle** so insert, remove, compaction, or capacity growth does not change the meaning of a living entity's handle.

This mindset sits at the center of **DATA_ORIENTED_PROGRAMMING**: data and identity contracts are explicitly represented, processing is separated from layout, mutable state changes only within owned boundaries; only after semantic correctness is established should cache locality, batching, ECS, or SIMD be considered.

## 1. Lab Deliverables and Completion Criteria

By the end of the lab, you will have a TypeScript class named `DenseParticleStore` with the following capabilities:

- `insert(value)` creates an entity and returns a `{slot,generation}` handle.
- `get(handle)` looks up the right entity across any row compaction or capacity growth.
- `set(handle,value)` updates numeric values without changing identity or layout.
- `remove(handle)` removes an entity using *swap-and-pop*.
- `isAlive(handle)` distinguishes a valid handle from a stale handle whose lifecycle has ended.
- `snapshotLocation(handle)` returns location information with an **epoch**, for use only within a verified scope.
- `readFromLocation(snapshot)` rejects stale cached rows.
- `forEach(visitor)` scans dense rows while blocking structural modifications during iteration.
- `snapshot()` creates value copies keyed by stable identity for testing/serialization.
- `assertInvariants()` checks bidirectional consistency between the dense store and the slot table.

The lab also provides *golden tests*, generational handle tests, seeded operation-sequence tests, a reference model, conditional benchmarks, and extension exercises for ECS.

### 1.1. Acceptance Criteria

An implementation is considered to pass the core lab if:

1. No living handle ever reads another entity's values by mistake.
2. Removing a middle row updates the location of the entity pulled from the end.
3. A deleted entity's handle is rejected, **even after the slot is reused**.
4. SoA columns always share the same physical length (*capacity*), and active rows always lie within `[0,size)`.
5. When capacity grows, data and per-slot mappings preserve their meaning.
6. A cached location from before a structural change is detected as stale.
7. Inserting/removing while iterating with `forEach` is rejected rather than silently skipping rows.
8. Tests compare results by `slot:generation`, **not by row order**.
9. Benchmarks are run only after invariant tests pass.
10. Limitations are clearly stated: no thread-safe ownership, out-of-memory rollback, or resource-bearing components yet.

## 2. Background: Contiguous Storage Without Treating Rows as IDs

Suppose a store contains four particles:

```text
Dense row            0         1         2         3
slot                 0         1         2         3
generation           1         1         1         1
x                   10        20        30        40
vx                 0.1       0.2       0.3       0.4
active                1         1         0         1
```

When removing the particle at row 1, we move the last row into that spot:

```text
Before: [slot 0, slot 1, slot 2, slot 3]
Remove slot 1 / row 1
After:  [slot 0, slot 3, slot 2]
                     ^
                     slot 3 moves from row 3 -> row 1
```

The store must update:

```text
rowOfSlot[1] = -1      // slot 1 is no longer alive
rowOfSlot[3] = 1       // slot 3 remains alive, changed position
alive[1] = false
generation[1] = 2      // handle {slot:1,generation:1} is stale
freeSlots.push(1)      // slot 1 can be reused
size = 3
```

Afterward, `insert` may reuse slot 1, but must return handle `{slot:1,generation:2}`. Handle `{slot:1,generation:1}` remains invalid.

### 2.1. Two Critical Mappings

In the store:

\[
\operatorname{rowOfSlot}[\operatorname{slotByRow}[r]]=r
\]

for every active row \(r\), and:

\[
\operatorname{slotByRow}[\operatorname{rowOfSlot}[s]]=s
\]

for every living slot \(s\).

We will verify **both directions**. Checking only that every row has data cannot catch a registry pointing to the wrong row; checking only that every handle resolves to a row cannot catch a duplicate slot in two rows.

### 2.2. Identity, Slot, Generation, Row, and Epoch

| Value | Role | When can it change? |
| --- | --- | --- |
| **Slot** | Position index in the registry table | An old slot is reused after the entity dies |
| **Generation** | Distinguishes lifecycles sharing the same slot | Incremented when destroying an entity |
| **Handle** | Pair `slot + generation` | Unchanged during the entity's lifecycle |
| **Dense row** | Current position in SoA | Changes on remove/compact/sort |
| **Capacity** | Number of rows with allocated memory | Increases when backing buffers must grow |
| **Size** | Number of living entities | Increases/decreases on insert/remove |
| **Structural epoch** | Layout/membership version | Incremented after insert/remove |
| **Data value** | Position, Velocity, Active | Changes on set without needing a row change |

**Generation does not replace row; row does not replace handle; epoch does not replace synchronization.**

## 3. Model Scope and Environment

We implement a store holding particles defined by:

```typescript
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
  active: boolean;
}>;
```

Every entity has the full set of Position/Velocity/Active columns; there are no optional missing components or archetype migrations yet. This is a **foundational lab on dense storage and stable identity**, not a full ECS.

The code uses:

- TypeScript, compatible with modern Node.js environments supporting typed arrays.
- `Float64Array` for the four floating-point columns.
- `Uint8Array` for the 0/1 active mask.
- `Uint32Array` storing slot by dense row.
- `number[]` for the slot→row table, generation, liveness, and free list.
- A **single-threaded** store only, not using SharedArrayBuffer yet.
- Each method restores all invariants upon successful completion.

**Do not run the following commands directly inside this documented guide.** They serve as setup instructions for the learner to create a practice project:

```bash
mkdir dense-store-lab
cd dense-store-lab
npm init -y
npm install --save-dev typescript tsx @types/node
```

You can save the main class as `dense-store.ts` and the tests as `dense-store.test.ts`. For other Node/TypeScript setups, choose `tsconfig`/module resolution accordingly; the lab uses standard TypeScript syntax and does not depend on any UI framework.

### 3.1. Type-Checking Command

```bash
npx tsc --strict --noEmit --target ES2022 \
  --module NodeNext --moduleResolution NodeNext \
  dense-store.ts dense-store.test.ts
```

The `\` line continuation above uses POSIX shell syntax; on PowerShell run it on **one line** or use PowerShell's line-continuation syntax rather than copying `\` directly into a Windows terminal.

Single-line example:

```text
npx tsc --strict --noEmit --target ES2022 --module NodeNext --moduleResolution NodeNext dense-store.ts dense-store.test.ts
```

**Note:** The examples are designed to assemble into runnable code, but this guide does not claim to have executed the compiler/tests at authoring time. Learners must actually run them and adjust configuration for their local runtime.

## 4. Logical Data and Physical Data Design

There are two layers of contracts.

**Logical contract:** a particle is identified by a handle and has exactly five fields `x,y,vx,vy,active`. Each numeric field must be a finite number; `active` is a boolean.

**Physical contract:** the store has dense rows from 0 to `size-1`; column values at the same row belong to the same slot.

```mermaid
flowchart LR
    H["Handle {slot,generation}"] --> V["Validate lifetime"]
    V --> M["rowOfSlot[slot]"]
    M --> R["dense row"]
    R --> S["slotByRow[row]"]
    R --> X["xs[row], ys[row]"]
    R --> W["vxs[row], vys[row], activeBits[row]"]
    S --> Q{"S == handle.slot?"}
    Q -->|True| Z["Value snapshot"]
    Q -->|False| E["Invariant violation"]
```

### 4.1. Why Must We Also Store `slotByRow`?

If we only stored `rowOfSlot`, then when deleting a row and pulling the last row into the hole we would not know which slot was sitting in the last row in order to update its mapping. `slotByRow[last]` supplies the ID of the displaced entity.

### 4.2. Why Not Allocate One Million Objects Upfront?

Dense SoA lets kernels retain only the columns they need. For example, updating Position solely from Velocity avoids pulling object wrappers, strings, or cold metadata into the loop. We still keep a separate registry to resolve identity without embedding nested pointers into every row.

### 4.3. Approximate Memory Budget

For each active entity, the column payload is:

\[
4\times8 + 1 + 4 = 37\text{ bytes}
\]

consisting of four float64 numbers (32 bytes), one byte for the active mask, and four bytes for the slot ID. This **does not include** the registry tables, free list, padding/allocator overhead, reserved unused backing arrays, runtime bookkeeping, snapshots, or GC.

With capacity \(C\), the ideal SoA payload alone is roughly \(37C\) bytes, not \(37\times size\) when more capacity is reserved than currently used.

## 5. Implementation Roadmap

We will build the lab in sequence:

1. Define `EntityHandle`, `Particle`, and `LocationSnapshot`.
2. Create the columns and registry.
3. Grow capacity by synchronously copying all columns.
4. Validate handle/generation.
5. Insert at the end of the dense region.
6. Get/set via handle without exposing writable columns.
7. Remove via swap-and-pop, updating the slot pulled into the hole.
8. Increment epoch and detect stale cached locations.
9. Iterate by row with a structural guard.
10. Snapshot by stable handle.
11. Assert bidirectional invariants.
12. Write tests for middle deletion and slot reuse.
13. Run seeded operations against a reference model.
14. Measure benchmarks and analyze tradeoffs.

Sections 6–17 provide **consecutive code fragments belonging to the same class**. When copying to compile, assemble them in exact order; the Markdown commentary between them does not belong inside the class. Test fragments from section 19 onward live outside the class.

## 6. Types, Sentinels, and Limits

```typescript
export type EntityHandle = Readonly<{
  slot: number;
  generation: number;
}>;

export type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
  active: boolean;
}>;

export type LocationSnapshot = Readonly<{
  slot: number;
  generation: number;
  row: number;
  epoch: number;
}>;

export type EntityRecord = Readonly<{
  handle: EntityHandle;
  value: Particle;
}>;

export type StoreSnapshot = Readonly<{
  epoch: number;
  records: readonly EntityRecord[];
}>;

const MAX_PARTICLES = 1_000_000;
const NO_ROW = -1;
```

### 6.1. Choosing Non-Negative Integers for Slots

Here, slot is an index into the registry table, bounded by `MAX_PARTICLES`. Because `MAX_PARTICLES` is smaller than \(2^{32}\), `Uint32Array` suffices for slot IDs. Generation is a safe integer `number`, incremented on destroy; before incrementing, overflow must be prevented so an old-generation handle cannot be recreated.

**Do not use modulo-256 or modulo-65536 generations** if a slot can be reused many times: after enough cycles, an old handle can accidentally match a new generation (*ABA*).

### 6.2. A Handle Is Not a Security Token

A `{slot,generation}` object carries no access permissions and is insufficient to authenticate a user. If exposing handles across a multi-tenant API, ownership/authorization checks must be enforced separately. Generations guard against stale references, **not forged credentials**.

### 6.3. Why Use Sentinel `-1`?

Row 0 is valid. Do not use a numeric array's default value of 0 to mean "non-existent", as that confuses a dead slot with an entity at the first row. `rowOfSlot[slot] === -1` means the slot does not own any row.

## 7. Class Definition and Storage Containers

```typescript
export class DenseParticleStore {
  // Dense columns: only rows [0, size) are active.
  private slotByRow: Uint32Array;
  private xs: Float64Array;
  private ys: Float64Array;
  private vxs: Float64Array;
  private vys: Float64Array;
  private activeBits: Uint8Array;

  // Sparse slot registry.
  private readonly rowOfSlot: number[] = [];
  private readonly generationOfSlot: number[] = [];
  private readonly occupied: boolean[] = [];
  private readonly freeSlots: number[] = [];

  private _size = 0;
  private _epoch = 0;
  private activeIterators = 0;

  constructor(initialCapacity = 4) {
    if (
      !Number.isSafeInteger(initialCapacity) ||
      initialCapacity < 0 ||
      initialCapacity > MAX_PARTICLES
    ) {
      throw new RangeError("Invalid initialCapacity");
    }

    this.slotByRow = new Uint32Array(initialCapacity);
    this.xs = new Float64Array(initialCapacity);
    this.ys = new Float64Array(initialCapacity);
    this.vxs = new Float64Array(initialCapacity);
    this.vys = new Float64Array(initialCapacity);
    this.activeBits = new Uint8Array(initialCapacity);
  }

  get size(): number {
    return this._size;
  }

  get capacity(): number {
    return this.slotByRow.length;
  }

  get structureEpoch(): number {
    return this._epoch;
  }

  private validateParticle(value: Particle): void {
    if (
      value === null ||
      typeof value !== "object" ||
      typeof value.active !== "boolean" ||
      !Number.isFinite(value.x) ||
      !Number.isFinite(value.y) ||
      !Number.isFinite(value.vx) ||
      !Number.isFinite(value.vy)
    ) {
      throw new TypeError("Invalid Particle");
    }
  }

  private assertStructureWritable(): void {
    if (this.activeIterators !== 0) {
      throw new Error(
        "Cannot mutate layout during forEach"
      );
    }

    if (this._epoch >= Number.MAX_SAFE_INTEGER) {
      throw new Error("Structural epoch overflow");
    }
  }
```

This opening block starts `class DenseParticleStore`; subsequent methods stay **inside the same class** until section 17 closes `}`.

### 7.1. Do Not Expose Backing Arrays

The arrays are marked `private` in TypeScript. This is primarily a type-checking barrier; if the environment allows reflective code/casts into internals or bypasses TypeScript `private`, do not treat it as a security sandbox. A production API can use ECMAScript `#private` fields or module closures if stronger runtime encapsulation is needed.

The core design principle is **never returning raw mutable views from the public API**: ordinary callers pass and receive values and handles only.

### 7.2. Single-Threaded Contract

`activeIterators` is a guard against *structural reentrancy* on the same JS thread. It is **not a multi-threaded lock** and does not make the class safe when sharing memory across workers. A later lab will look at phase/snapshot separation for concurrency.

## 8. Growing Capacity Without Changing Identity

```typescript
  private ensureCapacity(required: number): void {
    if (required <= this.capacity) return;

    if (
      !Number.isSafeInteger(required) ||
      required < 0 ||
      required > MAX_PARTICLES
    ) {
      throw new RangeError("Capacity out of bounds");
    }

    const next = Math.min(
      MAX_PARTICLES,
      Math.max(required, Math.max(1, this.capacity * 2))
    );

    const newSlotByRow = new Uint32Array(next);
    const newXs = new Float64Array(next);
    const newYs = new Float64Array(next);
    const newVxs = new Float64Array(next);
    const newVys = new Float64Array(next);
    const newActiveBits = new Uint8Array(next);

    // Copy ONLY the active slice; omit unused slack capacity.
    newSlotByRow.set(this.slotByRow.subarray(0, this._size));
    newXs.set(this.xs.subarray(0, this._size));
    newYs.set(this.ys.subarray(0, this._size));
    newVxs.set(this.vxs.subarray(0, this._size));
    newVys.set(this.vys.subarray(0, this._size));
    newActiveBits.set(
      this.activeBits.subarray(0, this._size)
    );

    // Publish all new backing arrays once all are ready.
    this.slotByRow = newSlotByRow;
    this.xs = newXs;
    this.ys = newYs;
    this.vxs = newVxs;
    this.vys = newVys;
    this.activeBits = newActiveBits;
  }
```

### 8.1. Why Not Use `Float64Array.push`?

Typed arrays have fixed sizes for ordinary backing buffers. There is no `push` like `number[]`. This illustrative model allocates a larger buffer and copies the data. An optimized engine may use chunked storage, an allocator, or resizable buffers with different contracts; **entity identity still must never be conflated with backing addresses**.

### 8.2. Capacity Grows and Rows Stay Valid, Yet Old Views Can Break

If all data is copied at the same row indices, `rowOfSlot` still points to the corresponding row in the new storage. However, a consumer holding a previously returned `Float64Array` will **not automatically switch** to the new view. That is why the class never hands out raw column buffers.

`ensureCapacity` is only called internally by `insert` in this lab; `insert` increments the epoch upon completion. If a public `reserve()` method is later added that can replace backing arrays even when `size` does not change, **`reserve` must also increment the epoch** to invalidate cached locations/view leases appropriately.

### 8.3. Limited Exception Safety

The code allocates all six arrays before publishing them, so if allocation fails prior to assignment, the old storage typically remains untouched. However, this example **does not promise a program-wide strong exception guarantee**, particularly for allocation failures in registry arrays and subsequent mutations. A production engine needs explicit reserve/rollback/error-containment strategies.

### 8.4. Doubling Growth Rate and Tradeoffs

Doubling capacity amortizes copy cost across many inserts in an amortized O(1) model, while peak memory and unused slack capacity can rise significantly. When a single growth step has to copy many large columns, growth spikes can also hurt latency.

A production benchmark must measure *peak bytes*, allocation rate, and growth stalls, not merely steady-state insert time.

## 9. Validating Handles and Looking Up the Current Dense Row

```typescript
  private resolve(handle: EntityHandle): number {
    if (
      handle === null ||
      typeof handle !== "object" ||
      !Number.isSafeInteger(handle.slot) ||
      !Number.isSafeInteger(handle.generation) ||
      handle.slot < 0 ||
      handle.generation < 1 ||
      this.occupied[handle.slot] !== true ||
      this.generationOfSlot[handle.slot] !==
        handle.generation
    ) {
      throw new Error("Invalid or stale EntityHandle");
    }

    const row = this.rowOfSlot[handle.slot];

    if (
      !Number.isSafeInteger(row) ||
      row < 0 ||
      row >= this._size ||
      this.slotByRow[row] !== handle.slot
    ) {
      throw new Error("Broken registry↔dense invariant");
    }

    return row;
  }

  isAlive(handle: EntityHandle): boolean {
    if (
      handle === null ||
      typeof handle !== "object" ||
      !Number.isSafeInteger(handle.slot) ||
      !Number.isSafeInteger(handle.generation) ||
      handle.slot < 0 ||
      handle.generation < 1
    ) {
      return false;
    }

    return (
      this.occupied[handle.slot] === true &&
      this.generationOfSlot[handle.slot] ===
        handle.generation
    );
  }
```

### 9.1. Why Does `resolve` Also Check `slotByRow[row]`?

Due to a bug in `remove`, `rowOfSlot[E4]` might still equal 3 after E4 was moved to row 1. If we only checked that the slot is alive and the row is in range, the function could return the wrong value. Reverse-checking `slotByRow[row]===slot` catches an entire class of mapping bugs early.

### 9.2. `isAlive` Queries Lifetime, Not Data

`isAlive` only checks liveness/generation; in a valid class state, that suffices to distinguish living entities. When internal state is corrupted, `resolve` additionally verifies the mapping and throws an invariant error; therefore tests should call `get` to guarantee data can actually be retrieved, rather than checking `isAlive===true` alone.

### 9.3. Each Handle Names "Which Entity", Not "Which Row"

A handle retained across many inserts and removes can still use `resolve` to find the living entity's new row. **Never cache the result of `resolve` across structural changes** unless guarded by a version or ownership contract.

## 10. Appending to the End of the Dense Region

```typescript
  insert(value: Particle): EntityHandle {
    this.assertStructureWritable();
    this.validateParticle(value);

    if (this._size >= MAX_PARTICLES) {
      throw new RangeError("Store limit reached");
    }

    // Ensure capacity BEFORE mutating the free list.
    this.ensureCapacity(this._size + 1);

    let slot = this.freeSlots.pop();

    if (slot === undefined) {
      slot = this.generationOfSlot.length;

      if (slot >= MAX_PARTICLES) {
        throw new RangeError("No free slots remaining");
      }

      this.generationOfSlot.push(1);
      this.rowOfSlot.push(NO_ROW);
      this.occupied.push(false);
    }

    const row = this._size;

    this.slotByRow[row] = slot;
    this.xs[row] = value.x;
    this.ys[row] = value.y;
    this.vxs[row] = value.vx;
    this.vys[row] = value.vy;
    this.activeBits[row] = value.active ? 1 : 0;

    this.rowOfSlot[slot] = row;
    this.occupied[slot] = true;
    this._size++;
    this._epoch++;

    return Object.freeze({
      slot,
      generation: this.generationOfSlot[slot],
    });
  }
```

### 10.1. New Data Always Appends at the End

Because `row=this._size`, continuous inserts keep active rows contiguous over `[0,size)`. There is no need to scan empty rows to find an insertion slot.

### 10.2. The Slot May Be Old, But the Handle Must Be New

When `freeSlots` holds a previously deleted slot, `insert` reuses the **slot** while preserving the generation incremented by `remove`. Failing to increment generation on destroy would allow an old handle to point to a new entity by mistake.

### 10.3. Why Validate Input Before Mutating the Store?

The function invokes `validateParticle` before mutating any mapping or free list. Given invalid data, `insert` must throw without creating a half-initialized entity. OOM errors occurring mid-way through JavaScript array operations are a separate case requiring stronger exception safety in production code.

### 10.4. Checkpoint After This Step

At this point, you should be able to answer:

- What is the newly inserted row?
- How do you look up the slot from that row?
- If no free slots remain, how must the registry expand?
- If a free slot is available, where does the generation come from?
- After insert, how does `_epoch` change?

## 11. Reading and Writing Values by Handle

```typescript
  private valueAtRow(row: number): Particle {
    return {
      x: this.xs[row],
      y: this.ys[row],
      vx: this.vxs[row],
      vy: this.vys[row],
      active: this.activeBits[row] === 1,
    };
  }

  get(handle: EntityHandle): Particle {
    const row = this.resolve(handle);
    return this.valueAtRow(row);
  }

  set(handle: EntityHandle, value: Particle): void {
    this.validateParticle(value);
    const row = this.resolve(handle);

    this.xs[row] = value.x;
    this.ys[row] = value.y;
    this.vxs[row] = value.vx;
    this.vys[row] = value.vy;
    this.activeBits[row] = value.active ? 1 : 0;
  }
```

### 11.1. Value Copy Is an Intentional Choice

`get` returns a fresh object of numbers and a boolean, **not a pointer to a row**. Callers can retain this copy across structural changes without reading the wrong entity, though it is an old snapshot rather than live state. To write an update, callers invoke `set(handle,newValue)` and resolve the current position.

### 11.2. Do Not Increment Structural Epoch on Value-Only Updates

`set` alters neither row count, membership, nor backing arrays. Thus the example does not increment `_epoch`. If optimistic concurrency checks on **values** are needed, add a `dataVersion` or per-entity revision. Structural epoch **does not prove a data snapshot is unchanged**.

### 11.3. Do Not Confuse `Readonly` with Deep Immutability

`Readonly<Particle>` restricts operations at the type level. Backing typed arrays remain mutable, and `set` intentionally mutates them. DOP design focuses on **mutations with clear ownership and boundaries**, not necessarily forcing every hot-loop value into an immutable object.

## 12. Removing via Swap-and-Pop: Core of the Lab

```typescript
  remove(handle: EntityHandle): void {
    this.assertStructureWritable();
    const row = this.resolve(handle);

    const slot = handle.slot;

    if (
      this.generationOfSlot[slot] >=
      Number.MAX_SAFE_INTEGER
    ) {
      throw new Error("Generation overflow");
    }

    const lastRow = this._size - 1;

    if (row !== lastRow) {
      // Find the entity pulled from the last row into the hole.
      const movedSlot = this.slotByRow[lastRow];

      // Keep ALL columns of the same entity moving together.
      this.slotByRow[row] = movedSlot;
      this.xs[row] = this.xs[lastRow];
      this.ys[row] = this.ys[lastRow];
      this.vxs[row] = this.vxs[lastRow];
      this.vys[row] = this.vys[lastRow];
      this.activeBits[row] = this.activeBits[lastRow];

      // Critical: fix the mapping of the moved entity.
      this.rowOfSlot[movedSlot] = row;
    }

    // Clear stale data at the last row leaving the active region.
    this.slotByRow[lastRow] = 0;
    this.xs[lastRow] = 0;
    this.ys[lastRow] = 0;
    this.vxs[lastRow] = 0;
    this.vys[lastRow] = 0;
    this.activeBits[lastRow] = 0;

    this.rowOfSlot[slot] = NO_ROW;
    this.occupied[slot] = false;
    this.generationOfSlot[slot]++;
    this.freeSlots.push(slot);

    this._size--;
    this._epoch++;
  }
```

### 12.1. Step-by-Step Trace with Four Entities

```text
Before:
row       0     1     2     3
slot      0     1     2     3
x        10    20    30    40
rowMap    0     1     2     3

remove({slot:1,generation:1})

After:
row       0     1     2
slot      0     3     2
x        10    40    30

rowOfSlot[1] = -1
rowOfSlot[3] =  1
generationOfSlot[1] = 2
occupied[1] = false
freeSlots = [1]
```

If we forget to update `rowOfSlot[3] = 1`, entity 3 is alive yet its registry points to row 3, which is now outside `size`.

If we forget to copy `vxs/vys/activeBits`, entity 3 will inherit part of entity 1's data — still finite numbers, making it very hard to detect via bounds checks.

### 12.2. Removing the Last Row

When `row===lastRow`, no entity needs to be moved. We only clear the last row, update the deleted slot, and decrement size. Do not try to update a spurious `movedSlot`.

### 12.3. Insertion Order Is Not Preserved

Swap-and-pop does not preserve row order. If an API requires order, sort when producing output by a stable key, use an ordered structure, or choose a different erase algorithm. **Do not replace swap-and-pop with `splice` without reviewing cost and invariants.**

### 12.4. Why Clear the Last Row?

The lab columns hold numbers/booleans, so clearing the last row is not needed for GC to reclaim object references (none exist), but it:

- Makes debugging easier to follow.
- Prevents stale data from lingering in the inactive region where buggy code might read it accidentally.
- Sets the foundation for data-scrubbing rules when security policies require them.

In a real store with object-reference columns, failing to clear inactive rows can **keep object graphs alive** beyond the entity's lifecycle.

### 12.5. Not a Full Transaction

This method is designed for a single-threaded store and primitive data. In a concurrent engine, readers must not observe intermediate states while columns are being copied and mappings updated. With resource-bearing components, move/destruction may throw; separate transaction/barrier and cleanup mechanisms are required.

## 13. Cached Locations and Structural Epoch

We intentionally provide a **debug/guarded** API to illustrate the difference between a handle and a cached row.

```typescript
  snapshotLocation(
    handle: EntityHandle
  ): LocationSnapshot {
    const row = this.resolve(handle);

    return Object.freeze({
      slot: handle.slot,
      generation: handle.generation,
      row,
      epoch: this._epoch,
    });
  }

  readFromLocation(
    snapshot: LocationSnapshot
  ): Particle {
    if (snapshot.epoch !== this._epoch) {
      throw new Error("Cached location has expired");
    }

    const handle: EntityHandle = {
      slot: snapshot.slot,
      generation: snapshot.generation,
    };

    const currentRow = this.resolve(handle);

    if (currentRow !== snapshot.row) {
      throw new Error("Cached row no longer matches entity");
    }

    return this.valueAtRow(currentRow);
  }
```

### 13.1. When Does Epoch Increment?

In this lab:

- `insert`: increments.
- `remove`: increments.
- `set`: does **not** increment.
- `ensureCapacity`: called only from `insert`, covered by insert's epoch.

When later adding public `compact`, `sort`, or `reserve`, you must determine whether they invalidate cached locations/views. If so, increment the epoch or use a finer-grained invalidation mechanism.

### 13.2. Global Epoch Is a Conservative Choice

An insert at the end does not change an existing entity's row, yet the epoch still increments. This causes all cached snapshots to be rejected, even when a given entity's row did not move. This policy is simple and safe for the lab, at the trade-off of extra re-resolutions.

In large engines, per-chunk/per-archetype epochs may be used, but **only** when a stricter contract still guarantees no missed invalidations.

### 13.3. Do Not Turn Version Double-Checks into Synchronization

A concurrent reader checking `epoch` and then reading a row can still race with a writer altering layout between the two steps. In native code, reading concurrently mutated structures without synchronization can be a data race/undefined behavior. Handling concurrency requires read/write locks, phase barriers, immutable snapshots, pinned chunks, or memory-model-sound epoch reclamation.

**This API is designed for single-threaded use, not lock-free multi-threading.**

## 14. Iterating the Dense Store Without Mid-Loop Layout Changes

```typescript
  forEach(
    visitor: (
      handle: EntityHandle,
      value: Particle
    ) => void
  ): void {
    this.activeIterators++;

    try {
      for (let row = 0; row < this._size; row++) {
        const slot = this.slotByRow[row];

        visitor(
          Object.freeze({
            slot,
            generation: this.generationOfSlot[slot],
          }),
          this.valueAtRow(row)
        );
      }
    } finally {
      this.activeIterators--;
    }
  }
```

### 14.1. Why Block Insert/Remove Inside the Callback?

If a callback deletes the entity currently being visited, swap-and-pop moves the last entity into the current row. After `row++`, the pulled-in entity can be **skipped**. If the callback appends elements, the loop can unexpectedly visit entities that did not exist at the start of the phase.

In this lab, `insert` and `remove` call `assertStructureWritable` and throw during `forEach`. This keeps behavior predictable.

### 14.2. Mutating Values Without Changing Structure

`set` does not change layout, so calling it inside the callback is allowed by design. However, the callback receives a **value copy at call time**; if multiple code paths update the same entity, you still must define read/write ordering and a race policy.

### 14.3. Why Use `try/finally`?

If the visitor throws, the `activeIterators` counter is still decremented so the class is not permanently locked against mutations.

### 14.4. Callbacks Do Not Support `await`

`visitor` has return type `void`; in TypeScript, an `async` function can be passed where a `void`-returning callback is expected in some contexts, yet `forEach` **does not await the result**. When an async callback resumes after `await`, iteration has already finished and structural changes may have occurred. The API contract must **forbid async visitors** or design a separate async API with explicit snapshots/leases and lifetimes.

This is an example of the gap between type-level constraints and runtime constraints; do not treat a plain `void` return type as a reliable mechanism for preventing Promises.

## 15. Creating Snapshots by Identity

```typescript
  snapshot(): StoreSnapshot {
    const records: EntityRecord[] = [];

    this.forEach((handle, value) => {
      records.push({
        handle: { ...handle },
        value: { ...value },
      });
    });

    // Presentation order is normalized by SLOT; the internal
    // dense store may still reorder via swap-and-pop.
    records.sort(
      (a, b) =>
        a.handle.slot - b.handle.slot ||
        a.handle.generation - b.handle.generation
    );

    return {
      epoch: this._epoch,
      records,
    };
  }
```

### 15.1. What Does Snapshot Mean?

`snapshot()` is a copy of numeric/boolean values and handles taken at a **single-threaded traversal point**, used for per-entity comparison. It is not a live view; calling `get(handle)` later may return different values because `set` ran.

Because `_epoch` tracks structural changes only, two snapshots with the same epoch can still **differ in data values**. If you need optimistic data versioning, add an appropriate data revision or snapshot hash.

### 15.2. Do Not Serialize Row Indices

When exporting to a DTO, database, or file, persist the contract's logical entity handle/ID together with component data — do not persist `row=7` and expect that row to remain valid after reload or compaction.

### 15.3. Sorting on Output

`records.sort` produces a presentation order; it does **not** move entities inside the SoA. This lets kernels continue using optimal dense order while giving APIs and differential tests a deterministic display order.

## 16. Checking Bidirectional Invariants

This is the most important step after `remove`. A program can run through many operations without crashing, yet if mappings are wrong every subsequent computation can be poisoned.

```typescript
  assertInvariants(): void {
    const cap = this.capacity;

    if (
      !Number.isSafeInteger(this._size) ||
      this._size < 0 ||
      this._size > cap ||
      cap > MAX_PARTICLES ||
      this.xs.length !== cap ||
      this.ys.length !== cap ||
      this.vxs.length !== cap ||
      this.vys.length !== cap ||
      this.activeBits.length !== cap
    ) {
      throw new Error("Invalid capacity or row count");
    }

    const slotCount = this.generationOfSlot.length;

    if (
      this.rowOfSlot.length !== slotCount ||
      this.occupied.length !== slotCount ||
      slotCount > MAX_PARTICLES
    ) {
      throw new Error("Slot registry length mismatch");
    }

    const seen = new Set<number>();

    // Check dense -> sparse.
    for (let row = 0; row < this._size; row++) {
      const slot = this.slotByRow[row];

      if (
        !Number.isSafeInteger(slot) ||
        slot >= slotCount ||
        seen.has(slot) ||
        this.occupied[slot] !== true ||
        this.rowOfSlot[slot] !== row
      ) {
        throw new Error(
          "Broken dense→sparse at row " + row
        );
      }

      const validNumeric =
        Number.isFinite(this.xs[row]) &&
        Number.isFinite(this.ys[row]) &&
        Number.isFinite(this.vxs[row]) &&
        Number.isFinite(this.vys[row]);

      if (
        !validNumeric ||
        (this.activeBits[row] !== 0 &&
         this.activeBits[row] !== 1)
      ) {
        throw new Error(
          "Invalid column value at row " + row
        );
      }

      seen.add(slot);
    }

    const freeSet = new Set(this.freeSlots);

    if (freeSet.size !== this.freeSlots.length) {
      throw new Error("Duplicate free slot");
    }

    // Check sparse -> dense and generations.
    for (let slot = 0; slot < slotCount; slot++) {
      const generation = this.generationOfSlot[slot];
      const row = this.rowOfSlot[slot];

      if (
        !Number.isSafeInteger(generation) ||
        generation < 1
      ) {
        throw new Error(
          "Invalid generation at slot " + slot
        );
      }

      if (this.occupied[slot]) {
        if (
          !Number.isSafeInteger(row) ||
          row < 0 ||
          row >= this._size ||
          this.slotByRow[row] !== slot ||
          !seen.has(slot) ||
          freeSet.has(slot)
        ) {
          throw new Error(
            "Broken sparse→dense at slot " + slot
          );
        }
      } else if (
        row !== NO_ROW ||
        !freeSet.has(slot)
      ) {
        throw new Error(
          "Dead slot missing from free list"
        );
      }
    }

    for (const slot of this.freeSlots) {
      if (
        !Number.isSafeInteger(slot) ||
        slot < 0 ||
        slot >= slotCount ||
        this.occupied[slot] !== false
      ) {
        throw new Error("Invalid free list");
      }
    }

    if (seen.size !== this._size) {
      throw new Error("Live slot count differs from size");
    }
  }
```

### 16.1. Complexity

The checker scans O(N) active rows and O(S) ever-allocated slots, using a `Set` to catch duplicates. It suits tests, debugging, and fuzzing after structural changes; **do not insert it into every production kernel inner loop** without measuring cost.

### 16.2. Why Check the Free List Too?

A destroyed slot must appear in the free list exactly once; if a duplicate free slot exists, two inserts can reuse the same slot for two living entities. If a dead slot is missing from the free list, the registry leaks slots and can eventually exhaust the namespace even when the dense region is small.

### 16.3. Checker Limitations

It does not check:

- Object-reference types or ownership, because the store only holds primitive values.
- Peak memory or allocations caused by typed array growth.
- Concurrency races or snapshot consistency across workers.
- Failpoints when out-of-memory happens mid-way through JavaScript array operations.
- Domain data state beyond Position/Velocity/Active.
- External code mutating internals via reflection or casts.
- Security against external callers guessing slot/generation to forge handles.

These are reasonable extensions for a production engine, not reasons to skip an invariant checker.

## 17. Closing the Class and Assembling the File

After `assertInvariants`, close the class:

```typescript
} // End class DenseParticleStore.
```

A complete `dense-store.ts` file is assembled in order:

```text
1. Types and constants from section 6.
2. Line "export class DenseParticleStore {" from section 7.
3. Constructor, accessors, validate, guard (section 7).
4. ensureCapacity (section 8).
5. resolve/isAlive (section 9).
6. insert (section 10).
7. valueAtRow/get/set (section 11).
8. remove (section 12).
9. snapshotLocation/readFromLocation (section 13).
10. forEach (section 14).
11. snapshot (section 15).
12. assertInvariants (section 16).
13. Closing } of the class (section 17).
```

**Do not copy fragments as multiple classes with the same name.** Examples in section 5 are only illustrations of typical array bugs and do not belong in the main class file.

### 17.1. Smoke Check Before Writing Tests

Once the class compiles, try the basic path:

```typescript
const store = new DenseParticleStore(2);

const e = store.insert({
  x: 10, y: 20,
  vx: 1, vy: -1,
  active: true,
});

store.assertInvariants();

console.log(store.get(e));
// {x:10,y:20,vx:1,vy:-1,active:true}

store.set(e, {
  x: 11, y: 19,
  vx: 1, vy: -1,
  active: true,
});

console.log(store.get(e).x); // 11

store.remove(e);
store.assertInvariants();

console.log(store.isAlive(e)); // false
```

### 17.2. Checkpoint Criteria

This checkpoint is passed when:

- TypeScript code produces no type errors under the chosen configuration.
- `insert/get/set/remove` produce outputs matching the contract.
- `assertInvariants` does not throw on valid operations.
- `get` after `remove` throws on the stale handle.
- `size` decreases while capacity may remain unchanged — do not expect RSS to drop immediately after deletion.

**Do not move on to SIMD optimization or chunk storage until the store correctness checkpoint passes.**

## 18. Test Suite Setup and Data Helpers

In the test file, import `DenseParticleStore` and its types. With `tsx` in a standard TypeScript project, you can write the following, adjusting file extensions according to your chosen `tsconfig`/module system.

```typescript
import { strict as assert } from "node:assert";
import {
  DenseParticleStore,
  type EntityHandle,
  type Particle,
} from "./dense-store";

function particle(
  x: number,
  active = true
): Particle {
  return {
    x,
    y: x + 0.5,
    vx: x / 10,
    vy: -x / 10,
    active,
  };
}

function handleKey(h: EntityHandle): string {
  return h.slot + ":" + h.generation;
}
```

### 18.1. Running a Test File

Example command for **learners to run themselves**:

```text
npx tsx dense-store.test.ts
```

Assertions throw if behavior violates the contract. In CI, you can use Node's test runner, Vitest, or a suitable framework; no dedicated test library is needed to understand the algorithm.

### 18.2. Do Not Put Performance Measurements in Correctness Unit Tests

Unit tests may run in slow or heavily loaded CI environments. Asserting fixed timing thresholds like "insert under 1 microsecond" easily becomes *flaky*. Correctness tests verify invariants, while statistical benchmarks run separately and record runtime/hardware/workload.

## 19. Golden Test: Insert, Read, Update, and Remove

```typescript
function testBasicOperations(): void {
  const store = new DenseParticleStore(2);

  assert.equal(store.size, 0);
  assert.equal(store.capacity, 2);

  const a = store.insert(particle(10));
  const b = store.insert(particle(20, false));

  assert.equal(store.size, 2);
  store.assertInvariants();

  assert.deepEqual(store.get(a), particle(10));
  assert.deepEqual(store.get(b), particle(20, false));

  store.set(a, particle(11));
  assert.deepEqual(store.get(a), particle(11));

  // set does not alter layout.
  const before = store.structureEpoch;
  store.set(b, particle(21, true));
  assert.equal(store.structureEpoch, before);

  store.remove(b);
  store.assertInvariants();

  assert.equal(store.size, 1);
  assert.equal(store.isAlive(b), false);

  assert.throws(
    () => store.get(b),
    /Invalid or stale EntityHandle/
  );

  assert.deepEqual(store.get(a), particle(11));

  store.remove(a);
  store.assertInvariants();

  assert.equal(store.size, 0);
  assert.deepEqual(store.snapshot().records, []);
}

testBasicOperations();
```

### 19.1. Why Check Execution Order?

The test does not merely ask "does delete reduce size?", it also asks "do other living entities keep their values?". If data gets mixed after compaction, operation order pinpoints when the invariant breaks.

### 19.2. Testing Invalid Input and Unchanged State

```typescript
function testInvalidInsert(): void {
  const store = new DenseParticleStore(1);

  const before = store.snapshot();

  assert.throws(
    () => store.insert({
      ...particle(5),
      x: Number.NaN,
    }),
    /Invalid Particle/
  );

  assert.throws(
    () => store.insert({
      ...particle(6),
      vx: Number.POSITIVE_INFINITY,
    }),
    /Invalid Particle/
  );

  assert.deepEqual(store.snapshot(), before);
  store.assertInvariants();
}

testInvalidInsert();
```

`validateParticle` validates values before modifying the store; thus validation errors must not create a slot or row.

### 19.3. Empty Store Is Not a Strange Edge Case

`snapshot` on an empty store must return an empty list; `remove` with an invalid handle must throw; code must never read `slotByRow[-1]` or treat zeroed typed-array values as a living entity.

## 20. The Most Important Test: Valid Row Index Now Belonging to Another Entity

To detect *wrong-but-valid* bugs, we must remove a **non-last** row and verify that the identity at that row changes.

```typescript
function testWrongButValidRow(): void {
  const store = new DenseParticleStore(4);

  const a = store.insert(particle(10));
  const b = store.insert(particle(20));
  const c = store.insert(particle(30));
  const d = store.insert(particle(40));

  const oldB = store.snapshotLocation(b);
  const oldD = store.snapshotLocation(d);

  assert.equal(oldB.row, 1);
  assert.equal(oldD.row, 3);

  store.remove(b);

  // B is dead; D stays alive but moves row 3 -> row 1.
  assert.equal(store.isAlive(b), false);
  assert.equal(store.isAlive(d), true);

  assert.equal(store.snapshotLocation(d).row, 1);
  assert.deepEqual(store.get(d), particle(40));

  // Cached row 1 is still an integer in [0, size),
  // yet no longer a valid location for B.
  assert.ok(oldB.row < store.size);
  assert.throws(
    () => store.readFromLocation(oldB),
    /Cached location has expired/
  );

  assert.throws(
    () => store.readFromLocation(oldD),
    /Cached location has expired/
  );

  assert.deepEqual(store.get(a), particle(10));
  assert.deepEqual(store.get(c), particle(30));
  store.assertInvariants();
}

testWrongButValidRow();
```

### 20.1. Meaning of the Test

A bounds check like `row >= 0 && row < size` **cannot catch** the identity mix-up here because `oldB.row=1` is still in range. Comparison against a **stable handle** or versioned location is needed to tell which entity currently lives at that row.

### 20.2. When Forgetting to Fix D's Mapping

If in `remove` we omit:

```typescript
// Bug: missing this step after copying the last row.
this.rowOfSlot[movedSlot] = row;
```

then `get(d)` will attempt to resolve row 3 in a size-3 store and throw an invariant error. Testing D directly catches the bug earlier than waiting for some other system to touch D by chance.

### 20.3. Also Test Removing the Last Row

```typescript
function testRemoveLastRow(): void {
  const store = new DenseParticleStore();

  const e1 = store.insert(particle(1));
  const e2 = store.insert(particle(2));

  store.remove(e2);
  store.assertInvariants();

  assert.equal(store.size, 1);
  assert.deepEqual(store.get(e1), particle(1));
  assert.equal(store.isAlive(e2), false);
}

testRemoveLastRow();
```

This case has no displaced entity. It needs to be tested separately, though it **never substitutes** for testing middle deletion.

## 21. Slot Reuse and the ABA Problem

A handle containing only `slot` breaks when an entity is removed and its slot is reused for another entity.

```typescript
function testGenerationReuse(): void {
  const store = new DenseParticleStore(1);

  const old = store.insert(particle(100));
  const oldSlot = old.slot;
  const oldGeneration = old.generation;

  store.remove(old);

  assert.equal(store.isAlive(old), false);

  const current = store.insert(particle(999));
  store.assertInvariants();

  assert.equal(current.slot, oldSlot);
  assert.equal(current.generation, oldGeneration + 1);

  // Having the same slot does not make an old-generation handle valid.
  assert.equal(store.isAlive(old), false);

  assert.throws(
    () => store.get(old),
    /Invalid or stale/
  );

  assert.deepEqual(store.get(current), particle(999));
}

testGenerationReuse();
```

### 21.1. Generation Increments on Destroy, Not on Compaction

If entity A is only compacted from row 5 to row 1, A's handle must stay unchanged. Generation changes only when **an entity's lifetime in the slot ends**, not every time its position changes.

### 21.2. Never Silently Wrap Generation

A design using `Uint8Array` generations modulo 256 will repeat old generations after enough cycles. Real systems may use wider generations, quarantine slots, or allocate fresh IDs when nearing overflow. This lab uses safe integers and refuses destruction if generation has reached the maximum incrementable bound.

### 21.3. Recreating an Entity After Removing the Last Row

Add a scenario removing the sole remaining entity, then inserting again: `size` goes 1→0→1 and the slot may be reused, yet the old handle must still be rejected. Never take `size===1` as proof that the old entity is still alive.

## 22. Testing Capacity Growth and Cached Locations Across Growth

Because typed arrays allocate new backing buffers when growing capacity, we must verify that data **does not change** and only permitted references survive growth.

```typescript
function testCapacityGrowth(): void {
  const store = new DenseParticleStore(1);

  const a = store.insert(particle(1));
  const oldA = store.snapshotLocation(a);

  const capBefore = store.capacity;

  const b = store.insert(particle(2));
  const c = store.insert(particle(3));
  const d = store.insert(particle(4));

  assert.ok(store.capacity > capBefore);
  assert.ok(store.capacity >= store.size);

  store.assertInvariants();

  assert.deepEqual(store.get(a), particle(1));
  assert.deepEqual(store.get(b), particle(2));
  assert.deepEqual(store.get(c), particle(3));
  assert.deepEqual(store.get(d), particle(4));

  // A's row index may still be 0, yet the epoch differs:
  // the lab policy invalidates all cached locations.
  assert.equal(store.snapshotLocation(a).row, oldA.row);

  assert.throws(
    () => store.readFromLocation(oldA),
    /Cached location has expired/
  );
}

testCapacityGrowth();
```

### 22.1. "Unchanged Row" Does Not Guarantee Unchanged Backing Buffer

In `ensureCapacity`, the `xs` column receives new memory. Any prior raw view/pointer (had one been exposed) would still point to the old region and no longer be authoritative. The class deliberately returns only **value copies** and guarded locations to avoid this issue.

### 22.2. Is It Strictly Necessary to Invalidate All Cached Locations on Tail Insert?

At the row-mapping level, A remains at row 0. However, the lab uses **one global epoch**, so insert also invalidates cached locations. A conservative policy makes code easier to test. Finer-grained epochs should only be introduced after measuring resolution cost and strictly specifying which operations can move/replace storage.

### 22.3. Test Zero Initial Capacity

`new DenseParticleStore(0)` must create a valid empty store. The first `insert` calls `ensureCapacity(1)`, allocating at least one row. This boundary case is easy to miss if code only uses `capacity * 2` without `Math.max(1, ...)`.

## 23. Iteration and Blocking Structural Modification

```typescript
function testIterationGuard(): void {
  const store = new DenseParticleStore(2);

  const a = store.insert(particle(1));
  const b = store.insert(particle(2));

  const visited: number[] = [];

  store.forEach((handle, value) => {
    visited.push(value.x);

    assert.equal(store.isAlive(handle), true);

    if (value.x === 1) {
      assert.throws(
        () => store.remove(a),
        /Cannot mutate layout during forEach/
      );
    }
  });

  assert.deepEqual(visited, [1, 2]);

  store.assertInvariants();
  assert.equal(store.size, 2);

  // After finally, the guard must be released.
  store.remove(b);
  store.assertInvariants();
}

testIterationGuard();
```

### 23.1. What If the Visitor Throws?

Add a test:

```typescript
function testIteratorFinally(): void {
  const store = new DenseParticleStore();
  const h = store.insert(particle(3));

  assert.throws(
    () => store.forEach(() => {
      throw new Error("Visitor failed");
    }),
    /Visitor failed/
  );

  // Removing is still allowed because activeIterators was
  // decremented in finally.
  store.remove(h);
  store.assertInvariants();
}

testIteratorFinally();
```

### 23.2. Deferred Commands: Extension Exercise

A system that needs structural changes during a scan should **collect commands first, apply them afterward**:

```typescript
function removeInactive(
  store: DenseParticleStore
): void {
  const commands: EntityHandle[] = [];

  store.forEach((handle, value) => {
    if (!value.active) commands.push(handle);
  });

  // Structural phase: no visitor holds row indices anymore.
  for (const handle of commands) {
    if (store.isAlive(handle)) store.remove(handle);
  }

  store.assertInvariants();
}
```

Store handles rather than row numbers in commands. When one `remove` pulls the last row elsewhere, handles of not-yet-deleted entities still resolve properly. If duplicate delete commands exist for the same handle, the `isAlive` guard here skips them, though production code must define clear semantics: whether *duplicate commands* are ignored or logged as errors.

### 23.3. Never Use Async Callbacks for Borrowed Rows

An `async` callback can resume **after** `forEach` has returned because the method does not await. An `await` point can therefore invalidate previously read locations. The lab requires synchronous visitors. Allowing async requires snapshots or lease pins guarding lifetimes until all Promises settle.

## 24. Running Seeded Random Operation Sequences

A few golden cases are not enough. A compaction bug may surface only after 300 interleaved inserts, removes, and updates. We will compare the store against a **Map-based reference model** that uses no dense rows.

### 24.1. Deterministic PRNG for Testing

```typescript
class XorShift32 {
  private state: number;

  constructor(seed: number) {
    if (
      !Number.isSafeInteger(seed) ||
      seed < 0 ||
      seed > 0xffff_ffff
    ) {
      throw new RangeError("seed must be uint32");
    }

    this.state = (seed >>> 0) || 0x9e37_79b9;
  }

  next(): number {
    let x = this.state;
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;

    this.state = x >>> 0;
    return this.state / 0x1_0000_0000;
  }

  int(n: number): number {
    if (!Number.isSafeInteger(n) || n < 1) {
      throw new RangeError("Invalid n");
    }
    return Math.floor(this.next() * n);
  }
}

function randomParticle(rng: XorShift32): Particle {
  const x = rng.int(2001) - 1000;
  const y = rng.int(2001) - 1000;

  return {
    x,
    y,
    vx: rng.int(201) / 100 - 1,
    vy: rng.int(201) / 100 - 1,
    active: rng.int(2) === 0,
  };
}
```

This is a PRNG for reproducible testing, **not for security tokens**. Mapping a 32-bit value to an index via `Math.floor(next()*n)` introduces slight modulo bias for some `n`; it is unsuitable for statistical tests demanding strict uniformity. The goal here is a diverse, reproducible seeded input set.

### 24.2. Layout-Independent Reference Model

```typescript
type ModelEntry = Readonly<{
  handle: EntityHandle;
  value: Particle;
}>;

function compareWithModel(
  store: DenseParticleStore,
  model: ReadonlyMap<string, ModelEntry>
): void {
  store.assertInvariants();

  const actual = store.snapshot().records
    .map(r => ({
      key: handleKey(r.handle),
      value: r.value,
    }))
    .sort((a, b) => a.key.localeCompare(b.key));

  const expected = Array.from(
    model.values(),
    entry => ({
      key: handleKey(entry.handle),
      value: entry.value,
    })
  ).sort((a, b) => a.key.localeCompare(b.key));

  assert.deepEqual(actual, expected);
  assert.equal(store.size, model.size);
}
```

The reference model stores entries by `slot:generation`, without dense rows. It is independent of the swap-and-pop algorithm and detects mapping corruption.

**Never compare via `JSON.stringify(store.internalArrays)`**: dense row order is allowed to differ from entity creation order. Always compare **values by stable identity**.

### 24.3. Generating Valid Command Sequences

```typescript
function fuzzStore(
  seed: number,
  steps = 3000
): void {
  const rng = new XorShift32(seed);
  const store = new DenseParticleStore(0);
  const model = new Map<string, ModelEntry>();
  const staleHandles: EntityHandle[] = [];

  for (let step = 0; step < steps; step++) {
    const chooseInsert =
      model.size === 0 ||
      (model.size < 200 && rng.int(100) < 40);

    if (chooseInsert) {
      const value = randomParticle(rng);
      const handle = store.insert(value);

      assert.equal(model.has(handleKey(handle)), false);
      model.set(handleKey(handle), {
        handle,
        value,
      });
    } else {
      const keys = Array.from(model.keys());
      const key = keys[rng.int(keys.length)];
      const entry = model.get(key);

      if (entry === undefined) {
        throw new Error("Inconsistent model");
      }

      const mode = rng.int(3);

      if (mode === 0) {
        const value = randomParticle(rng);
        store.set(entry.handle, value);

        model.set(key, {
          handle: entry.handle,
          value,
        });
      } else if (mode === 1) {
        assert.deepEqual(
          store.get(entry.handle),
          entry.value
        );
      } else {
        store.remove(entry.handle);
        model.delete(key);
        staleHandles.push(entry.handle);

        assert.equal(store.isAlive(entry.handle), false);
        assert.throws(
          () => store.get(entry.handle),
          /Invalid or stale/
        );
      }
    }

    compareWithModel(store, model);

    // Check some dead handles after subsequent reuses.
    if (staleHandles.length > 0) {
      const old = staleHandles[
        rng.int(staleHandles.length)
      ];
      assert.equal(store.isAlive(old), false);
    }
  }
}

for (const seed of [1, 2, 3, 42, 2026, 98765]) {
  fuzzStore(seed, 3000);
}
```

This test suite runs on a single-threaded store, holds up to around 200 live entities in the model, and checks invariants **after every step**. It does not test concurrency, allocation failures, or the entire real-number domain. There is no guarantee that six seeds catch every bug, but it expands coverage well beyond manual fixtures.

### 24.4. Seeds Alone Do Not Suffice for Long-Term Reproducibility

You must retain the generator algorithm/version, TypeScript/runtime version where relevant, test parameters, and the minimized sequence after discovering a bug. If you change the PRNG or command-selection logic, seed 42 can produce a different sequence.

## 25. Minimizing Failures and Placing Phase Checkpoints

If a fuzz test fails at step 1742, record:

```text
seed: 42
step: 1742
operation: REMOVE slot=17 generation=4
sizeBefore: 82
sizeAfter: 81
structureEpochBefore: 1742
structureEpochAfter: 1743
firstInvariantError: rowOfSlot[31] != expectedRow
```

These numbers only **illustrate report structure**, not actual executed test output.

### 25.1. Shrinking the Operation Sequence

- Drop unrelated commands while preserving preconditions.
- Reduce the number of entities and slot-reuse cycles.
- Shrink Position/Velocity values while keeping the bug reproducible.
- Preserve handle uniqueness and lifetime preconditions; do not turn the test into an unrelated sequence of invalid operations.
- Keep the minimal case in the regression suite.

For example, a failure might shrink down to:

```text
insert A
insert B
insert C
remove B
get C
```

Even a five-command sequence can catch forgetting to update C's location.

### 25.2. Checkpoints After Each Structural Operation

In debug/test builds, call `assertInvariants` after `insert/remove`. If you wait until the end of a 100,000-frame simulation to check, an early mapping bug can be masked or propagated by countless later writes.

### 25.3. Failure Paths Must Also Be Tested

For example, `set` with NaN must throw without changing data. `remove` with a stale handle must throw without corrupting the free list. `insert` while `forEach` is active must throw before mutating capacity or free slots.

### 25.4. Do Not Treat "No Crash" as an Oracle

A mapping bug can read the wrong particle whose numeric fields are all still finite. Only comparison against a reference model by stable handle proves identity correctness.

## 26. Row-Wise SoA Scanning and Batch Processing

Now that the store has correct identity, we examine how processing can benefit from dense storage.

### 26.1. A Kernel That Reads Only Needed Columns

Add **an optional method** inside `class DenseParticleStore`, before the closing `}` in section 17:

```typescript
  sumActiveSpeedSquared(): number {
    let sum = 0;

    for (let row = 0; row < this._size; row++) {
      if (this.activeBits[row] !== 0) {
        const vx = this.vxs[row];
        const vy = this.vys[row];
        sum += vx * vx + vy * vy;
      }
    }

    return sum;
  }
```

This kernel:

- Reads only `activeBits`, `vxs`, and `vys`.
- Allocates no per-entity snapshot objects.
- Performs no `rowOfSlot` or generation lookups on each iteration.
- Does not alter layout.
- Can benefit from contiguous columns and cache locality depending on runtime/CPU/JIT.

**Do not automatically assume SIMD vectorization** merely because typed arrays are used. The compiler/JIT/hardware and expression shape determine whether vectorization happens.

### 26.2. Batched Kernels

A system can process rows in blocks:

```text
size = 1005
batchSize = 256

batch 0: rows   0..255
batch 1: rows 256..511
batch 2: rows 512..767
batch 3: rows 768..1004   (tail 237 rows)
```

Invariant: every row in `[0,size)` is processed exactly once, and unused rows in `[size,capacity)` are never read.

### 26.3. Index Is an Optimization Within Scope; Handle Is the Contract Outside

Inside a hot loop, reading `vxs[row]` is sound because layout is pinned for the phase. Yet a UI system, job queue, or other component **should not save that row to use next frame**; they must hold the handle and re-resolve it.

This is the balance between performance and safety in a data-oriented design.

### 26.4. Floating-Point Rounding Error

The sum `vx²+vy²` uses `number`, subject to IEEE 754 rounding. With many rows or parallel chunk reductions, addition order can change, so results need not be bit-for-bit identical to a reference version. Tests should assert exact equality when operation order matches and values are cleanly representable; when reduction order changes, choose a domain-appropriate tolerance — never apply tolerances to stable IDs or integer monetary amounts.

## 27. Comparing Against an Object-Based Representation

To understand tradeoffs, build an object-array baseline with the exact same logical values.

```typescript
function activeSpeedSquaredOfObjects(
  values: readonly Particle[]
): number {
  let sum = 0;

  for (const p of values) {
    if (p.active) {
      sum += p.vx * p.vx + p.vy * p.vy;
    }
  }

  return sum;
}

const exampleValues: Particle[] = [
  particle(1, true),
  particle(2, false),
  particle(3, true),
];

const exampleStore = new DenseParticleStore();

for (const value of exampleValues) {
  exampleStore.insert(value);
}

const objectResult =
  activeSpeedSquaredOfObjects(exampleValues);

const columnarResult =
  exampleStore.sumActiveSpeedSquared();

assert.equal(columnarResult, objectResult);
```

This section assumes you have added `sumActiveSpeedSquared` inside the class per section 26. Do not keep `sumActiveSpeedSquared` as an external function and bypass `private` properties via type casts in a proper solution.

### 27.1. Two Different Measurements

**Kernel-only:** SoA and object-array inputs are already prepared; only the scan is timed.

**End-to-end:** includes data creation, validation, packing into SoA, running \(F\) passes, and exporting/serializing results.

If a workload scans only once, packing cost can wipe out kernel gains. If data is retained and scanned over many frames, packing cost is amortized over time.

### 27.2. Do Not Confuse Random Access with Full Scan

If production primarily accesses entities via handles with a hot/cold distribution, you must benchmark `get(handle)` over a representative access stream, not merely benchmark full scans. With the same N entities, different locality and indirection patterns can yield different conclusions.

### 27.3. Memory Footprint

Report:

- Live particle count.
- Capacity and unused rows.
- Bytes of SoA backing arrays.
- Registry arrays and free list.
- Object wrapper count in the baseline.
- GC allocation rate and pauses.
- Peak RSS/heap/external according to the runtime.

Do not take `capacity * 37` alone and call it total process memory.

## 28. A Minimal Benchmark Harness

No speed numbers are claimed in this guide because benchmarks must run on real hardware and runtimes. Learners can use `performance.now()` in Node.js to gather raw timings.

```typescript
import { performance } from "node:perf_hooks";

function bench(
  label: string,
  task: () => number,
  warmups = 5,
  trials = 15
): void {
  if (warmups < 0 || trials < 3) {
    throw new Error("Invalid trial counts");
  }

  for (let i = 0; i < warmups; i++) task();

  const measured: number[] = [];
  let result = 0;

  for (let i = 0; i < trials; i++) {
    const begin = performance.now();
    result = task();
    const end = performance.now();

    measured.push(end - begin);
  }

  measured.sort((a, b) => a - b);

  console.log({
    label,
    medianMs:
      measured[Math.floor(measured.length / 2)],
    minMs: measured[0],
    maxMs: measured[measured.length - 1],
    result,
  });
}
```

Example input preparation with identical `Particle` values:

```typescript
const values: Particle[] = [];

for (let i = 0; i < 100_000; i++) {
  values.push(particle(i % 1000, i % 5 !== 0));
}

const dense = new DenseParticleStore();

for (const value of values) dense.insert(value);

dense.assertInvariants();

assert.equal(
  dense.sumActiveSpeedSquared(),
  activeSpeedSquaredOfObjects(values)
);

bench("object array full scan", () =>
  activeSpeedSquaredOfObjects(values)
);

bench("SoA full scan", () =>
  dense.sumActiveSpeedSquared()
);
```

### 28.1. Harness Limitations

This is a **minimal empirical example**, insufficient to declare one layout always faster. You should:

- Run multiple independent processes/forks and inspect variance.
- Alternate A/B execution order to reduce cache/order bias.
- Keep generator/packing outside the kernel-only timer.
- Record CPU, Node/V8, OS, GC, warm-up, and thermal/frequency state.
- Use identical inputs and work amounts, checking outputs first.
- Account for compiler optimization/dead-code elimination as applicable to the runtime.
- If the kernel is too short, repeat multiple times inside one trial and normalize per operation.
- Benchmark both cache-resident and cache-exceeding sizes as well as concurrent workloads.

### 28.2. Comparing Absolute and Relative Values

Suppose a **hypothetical illustrative** benchmark shows object scan 6 ms and SoA scan 4 ms after warm-up. That only describes the kernels under those measured conditions. If packing takes 25 ms and there are only 5 scans, total time is:

\[
T_{\text{objects}}=5\times6=30\text{ ms},
\]

\[
T_{\text{SoA}}=25+5\times4=45\text{ ms}.
\]

SoA is slower end-to-end in this model. Only when \(F>12.5\) scans does SoA break even, **under those specific hypothetical numbers**. Real systems also face parsing, serialization, cache misses, memory pressure, and invalid data.

### 28.3. Benchmarking Workloads with Churn

An ECS engine may continuously spawn and despawn entities; capacity growth, free lists, compaction, and mapping updates also consume resources. Benchmarking 10 million full scans without benchmarking structural mutations measures only part of the store's true cost.

## 29. Correlation Between Entity Count and Access Frequency

A dataset of N=100,000 entities says nothing about how users access it. 80% of reads may hit 1% hot entities, or every entity may be read roughly uniformly.

A `get(handle)` benchmark should cover:

- **Uniform random:** live handles chosen roughly uniformly.
- **Hot/cold:** a small subset of handles receives a higher request share.
- **Sequential:** scanning dense rows or stable IDs with clear mappings.
- **Mixed:** interleaved scans, point lookups, and structural changes.
- **Temporal locality:** repeating recently read handles.
- **Read/write ratio:** realistic rates of `set`, `get`, and `remove`.
- **Working set:** multiple sizes aligned with cache/memory budgets.

Do not let synthetic test profiles pre-judge "SoA always wins". Measured workloads should tell you **when locality gains outweigh indirection and compaction overhead**.

## 30. Extending a Dense Store to ECS Archetype Storage

`DenseParticleStore` currently has a single archetype containing all columns. An ECS can have multiple archetypes:

```text
Position only:
  entitySlots[] | x[] | y[]

Position + Velocity:
  entitySlots[] | x[] | y[] | vx[] | vy[]

Position + Velocity + Health:
  entitySlots[] | x[] | y[] | vx[] | vy[] | hp[]
```

### 30.1. Stable Handles and Multi-Component Locations

The registry needs:

```typescript
type ArchetypeLocation = Readonly<{
  archetypeId: number;
  chunkIndex: number;
  row: number;
}>;

type EntityRegistryEntry = Readonly<{
  generation: number;
  alive: boolean;
  location: ArchetypeLocation | null;
}>;
```

The handle remains `{slot,generation}`. Adding Velocity to an entity **changes its archetype/chunk/row** without changing its generation.

### 30.2. Moving One Entity Affects Another

```text
Before:
A (Position): [E1, E2, E3]
B (Position + Velocity): [E4]

Add Velocity(E2)

After:
A: [E1, E3]
B: [E4, E2]
```

Must update:
- `location(E2)` to B/row1.
- `location(E3)` to A/row1 due to swap-and-pop at the source.
- E2's Position component copied properly.
- E2's new Velocity component initialized properly.
- Query/signature indices updated at the barrier.

Merely calling source `remove` and destination `insert` as two separate **entity-handle destroy/create** operations destroys stable identity; a world coordinator registry must manage unified identity while letting stores manage component rows.

### 30.3. Boundary Choices and Exception Safety

If destination allocation fails after source deletion, the entity is lost. If the destination row is created before the registry commits, the entity can temporarily appear in two places. A production ECS needs a prepare→copy/move→commit→cleanup protocol with clear memory ownership and concurrency barriers. The lab example does not solve atomic archetype migration.

## 31. Serialization and Identity Recovery

When persisting a columnar store, one might serialize:

```json
{
  "schemaVersion": 1,
  "entities": [
    {
      "slot": 0,
      "generation": 1,
      "x": 10,
      "y": 20,
      "vx": 1,
      "vy": -1,
      "active": true
    }
  ]
}
```

This is an **illustrative format**, not a standardized protocol.

### 31.1. Never Use Raw Rows as Persistent Identity

Do not serialize `{row:3}` intending to reuse it after loading, sorting, or compacting. Persist the **business ID or contract entity ID**, component values, and version. On restore, rebuild mappings to match the new layout.

### 31.2. Should Slot and Generation Persist Across Reloads?

There are two strategies:

- **World-local handles:** handles are valid only within one process/world lifetime. When reloading creates a new world, all old handles become invalid; data needs stable external IDs to re-map.
- **Persisted handles:** preserve slot/generation across snapshots and rebuild the free list/registry so external references keep their meaning. This demands strict schema, ID namespace, overflow policy, transaction/version, and recovery design.

Never automatically treat `{slot,generation}` in this demo as a durable ID across server restarts. Distributed systems may require `worldId/tenantId/entityId` or a UUID/business key mapped to local handles.

### 31.3. Snapshot Consistency

A snapshot holds value copies taken at a single-threaded point. If data is concurrently updated or has external writers, you need locking, copy-on-write, or versioned publication so you do not serialize half new state and half old state.

### 31.4. Do Not Persist Free Slots as Living Entities

`snapshot().records` includes only living entities. If full persistence of generations/free slots is required, use a dedicated registry format. When consumers only need business data, an exported snapshot may omit internal free lists, while local generation reconstruction follows a new contract.

## 32. Sharing Across Threads: Requires a New Design, Not Just `Atomics`

The sample class is single-threaded. If two workers mutate `rowOfSlot` or the typed arrays simultaneously, adding `Atomics` to a few fields does not make the entire swap-and-pop operation atomic.

### 32.1. A Classic Race Condition

```text
Worker A:
  handle H -> row 7
  prepares to read x[7], vx[7]

Worker B:
  removes another entity
  pulls last entity into row 7
  updates rowOfSlot and size

Worker A:
  continues reading row 7 under stale assumption
```

Without synchronization on shared data, Worker A can read the wrong entity; in native C++/Rust code there is also data race/undefined behavior risk.

### 32.2. Common Designs

- **Single structural owner:** one thread/actor owns layout changes; workers submit commands.
- **Phase barriers:** worker kernels finish before the coordinator inserts/removes/compacts.
- **Immutable snapshots:** readers process a stable version; the writer builds a new version.
- **Chunk pinning/leases:** never reallocate/free chunks while readers hold views.
- **Partitioned ownership:** each worker mutates disjoint regions, merging at a barrier.
- **Read/write locks:** protect the entire resolve→read or mutation scope as needed.

Never read `structureEpoch` before and after and claim it as a lock-free proof: a writer can change layout between checks; if memory is reclaimed or concurrently written, the read itself was already unsafe before re-checking the version.

### 32.3. False Sharing and Performance

Two workers writing distinct values within the same cache line can suffer cache-coherence contention even without a logical data race. Partition rows by chunk, avoid shared counters inside hot loops, and mitigate false sharing when benchmarks justify it.

### 32.4. Beware of Async Callbacks

Even in single-threaded Node.js, an `await` lets another task mutate state before the continuation resumes. A cached location must not live across an `await` unless pinned/snapshotted or re-validated and re-resolved upon resume.

## 33. Policies for Allocation Failures and Generation Limits

This lab does not attempt to provide a full transactional allocator. Nevertheless, a production design must define explicit failure policies.

### 33.1. Allocation Failure

Growing typed-array capacity can trigger OOM. Depending on environment and memory state, the JavaScript runtime may throw or terminate the process. You cannot guarantee `try/catch` handles every OOM condition.

Mitigations:

- Set maximum entity counts and per-request budgets.
- Validate inputs prior to allocation.
- Estimate capacity and peak memory usage.
- Design reserve/staging to reduce half-completed states.
- Run fault-injection tests where supported.
- Never continue running the engine once an invariant is broken.

### 33.2. Strong Exception Guarantee

If `insert` mutates the free list/registry and a subsequent allocation fails, state can end up half-updated. In the lab we call `ensureCapacity` before popping from `freeSlots`, which reduces risk. Even so, `push` operations on `number[]` can still fail, so the example **does not prove full strong exception guarantee**.

A production store can reserve both slot metadata and dense capacity prior to commit or use transactional structures. Never claim a method is "atomic" in design docs unless rollback is proven at every failure point.

### 33.3. Generation Overflow

When a generation reaches the safe-integer limit, `remove` currently refuses deletion because the generation cannot be incremented validly. This is a strict **fail-closed** policy, not an ideal operational one: production systems may quarantine the slot, mark it non-reusable, allocate wider IDs, or switch to BigInt-backed generations.

What matters is **never wrapping generations and resurrecting a stale handle**.

### 33.4. Epoch Overflow

Likewise, structural epoch requires a policy. In the lab, `assertStructureWritable` blocks mutations when epoch cannot safely increment. Real systems can use unsigned 64-bit integers/BigInt or require invalidating cached locators before resetting epoch under protocol rules — never reset to 0 silently without considering ABA.

## 34. Tracking Performance and Memory Without Hiding Bugs

Useful metrics for the lab:

| Metric | Meaning | Further Context |
| --- | --- | --- |
| `size` | Living entity count | Not capacity |
| `capacity` | Allocated row count | Can greatly exceed size |
| `slotCount` | Ever-allocated slot count | Can exceed current entity count |
| `freeSlots.length` | Dead slots available for reuse | Internal/debug metric only |
| `structureEpoch` | Valid structural operations since start | Not a dataVersion |
| `swapMoves` | Times the last row was pulled into a hole | Does not equal remove count |
| `growthEvents` | Column reallocation count | Impacts latency and peak RAM |
| `activeShare` | Ratio of active particles | Affects kernel branch mix |
| `kernelTime` | Hot-column processing latency | Excludes packing/projection |
| `memoryPeak` | Memory pressure under workload | Runtime/allocator-dependent |
| `invariantErrors` | Detected mapping errors | Must fail fast in tests |
| `staleHandleRejects` | Calls using dead handles | Distinguish misuse vs expected behavior |

Some counters like `swapMoves` and `growthEvents` are not yet in the core implementation; they are **instrumentation extension suggestions**. Never report figures as measured if the code does not actually count them.

### 34.1. Separating Identity and Storage Telemetry

When logging a move operation, minimal useful details include:

```json
{
  "operation": "REMOVE",
  "removedSlot": 12,
  "removedGeneration": 4,
  "removedRow": 7,
  "movedSlot": 42,
  "movedFromRow": 99,
  "movedToRow": 7,
  "newSize": 99,
  "newStructureEpoch": 631
}
```

The numbers above are an **example log schema**, not real log output. Never log sensitive user data or turn unbounded-cardinality IDs into metric labels.

### 34.2. Avoid Retaining All Snapshots in Debug History

A diagnostic helper executing `snapshots.push(store.snapshot())` every frame can itself cause memory to balloon, even when the dense store leaks nothing. Bound history by bytes, count, or TTL, and avoid retaining unnecessary references to old buffers.

## 35. Common Pitfalls When Building a Dense Store

**"Index is ID."** False whenever rows can shift due to compact/sort/remove.

**"If the index is still in range, it is still the same entity."** No; the row may hold a displaced entity.

**"Just delete the ID from the registry."** No; you must remap the entity pulled from the last row and synchronize all columns.

**"Increment generation on every move."** No. Generation is tied to an entity's lifetime in a slot, not its row location.

**"Matching generation is enough to read a cached row."** No; a living entity may still have changed rows.

**"Slot reuse does not affect old handles."** False if handles lack generations or generations wrap.

**"Assign `rowOfSlot[slot]=0` to mark an empty slot."** No; row 0 is valid.

**"When capacity grows, cached views still represent the new storage."** No; once backing arrays are replaced, old views stay pointing at old buffers.

**"`Readonly` guarantees typed arrays cannot change."** No. TypeScript type-level readonly is neither memory ownership nor concurrency synchronization.

**"Equal column lengths guarantee matching identity."** No; columns may have been swapped out of sync.

**"Summing all Positions proves correctness."** No; two entities with swapped data still yield the same sum.

**"A single unit test deleting the last row suffices."** No; only non-last deletion exercises displaced mapping.

**"Passing an async callback to `forEach` keeps the callback protected."** No; the method does not await Promises and the scope guard exits immediately.

**"Switching `Map` to typed arrays is always faster."** No; lookup indirection, pack/project cost, working set, and churn can reverse the tradeoff.

**"Not exposing raw rows in the API loses all performance."** No; use direct rows inside a layout-stable processing phase and expose handles at boundaries.

**"Having an epoch makes multi-threaded reads safe."** No; epoch checks do not replace locks, barriers, or memory ordering.

**"A duplicate slot in the free list merely wastes a bit of RAM."** No; it can assign the same slot to two living entities and corrupt identity.

**"GC will collect raw component objects once the row is deleted."** Not if component references remain inside arrays, caches, or pools.

**"No need to check registry corruption because JS has bounds checks."** False; wrong-but-valid logic bugs trigger no bounds exception.

**"OOM can always be rolled back with try/catch."** No; the process may be killed, and allocations/commits require deliberate exception safety.

**"Handles with slot/generation are durable business IDs across servers."** Not unless namespace, persistence, versioning, and recovery are explicitly designed.

**"A microkernel benchmark suffices to justify migration."** No; verify correctness, memory/GC, and end-to-end workloads first.

## 36. Acceptance Checklist and Self-Assessment

Before marking the lab complete, run the entire test suite yourself and verify that fixing one bug does not regress another path.

### 36.1. Requirements Matrix

| Item | What Must Be Proven | Verification Method |
| --- | --- | --- |
| **Insert** | New entity sits at last row, valid handle | Golden + invariant |
| **Get/Set** | Always acts on the right entity via handle | Per-ID value tests |
| **Remove middle** | Last entity pulled up, mapping updated | Wrong-but-valid test |
| **Remove last** | No displaced entity | Boundary test |
| **Dense size** | Active rows always `[0,size)` | Invariant check |
| **Capacity grow** | Values and identity unchanged | Growth test |
| **Free list** | Each dead slot tracked exactly once | Invariant + fuzz |
| **Generation** | Stale handle rejected after slot reuse | ABA test |
| **Structural epoch** | Stale cached location rejected | Snapshot-location test |
| **Iteration** | No layout changes during `forEach` | Guard/finally tests |
| **SoA alignment** | All columns at a row belong to one entity | Per-handle comparison |
| **Snapshot** | Never returns raw mutable column views | API/type review |
| **Reference model** | Command sequences preserve invariants | Seeded fuzz |
| **Numeric contract** | NaN/Infinity and invalid inputs rejected | Negative tests |
| **Benchmark** | Same workload and verified output | Differential check + measurements |
| **Memory** | Capacity, registry, allocations bounded | Memory accounting |
| **Concurrency** | Single-threaded class not misused as shared mutable store | Architecture review |
| **Persistence** | Dense row never used as persistent ID | Serialization test |
| **Failure policy** | No false claim of atomic OOM recovery | Design review |

### 36.2. Sequential Acceptance Milestones

**Milestone A – Structure:** data can be created and read back field-for-field. Run basic operations tests.

**Milestone B – Identity:** delete a middle row, verify the displaced entity retains exact Position/Velocity/Active and stale handles are rejected. Run wrong-but-valid and generation tests.

**Milestone C – Scalability:** grow capacity, perform repeated insert/remove/reuse cycles, verify snapshots and free list. Run seeded fuzzing across multiple seeds.

**Milestone D – API Contract:** external systems retain only handles or value snapshots, never raw rows. Iterate with the structural guard and execute deferred commands.

**Milestone E – Measurement:** add the hot-column scan, verify output equivalence, and measure kernel and end-to-end timings on published workloads. Document benchmark limitations clearly.

### 36.3. Final Code Review Questions

1. If an entity at row 1 is deleted, **what updates the entity pulled from the last row**?
2. If slot 17 is reused 100 times, **can a first-generation handle still access anything**?
3. If capacity grows from 4 to 8, **do all columns and mappings remain synchronized**?
4. If a callback creates/deletes an entity while `forEach` runs, **could any entity be skipped**?
5. If serialized across a restart, **could local slots be mistaken for business identity**?
6. If a worker is reading a chunk, **what prevents memory from being moved or reclaimed**?
7. If output is wrong without crashing, **which test comparing values by stable ID will catch it**?
8. If an SoA benchmark is faster, **have packing, growth, free list, and memory footprint costs been accounted for**?

**If any of the above cannot be answered, the new implementation is not ready to serve as the authoritative data source in production.**

## 37. Extension Practice Exercises

The exercises below can serve as end-of-chapter deliverables. Each includes **requirements**, **completion evidence**, and **hints**. Do them in order, as later exercises build upon invariants from earlier ones.

### Exercise 1: Diagram Three Kinds of Identity

A store has slot 2, generation 7, row 5. After removing another entity, slot 2's row becomes 1.

**Requirement:** Draw two before/after diagrams; highlight what stays unchanged and what changes.

**Evidence:** Handle `{slot:2,generation:7}` remains valid and resolves to row 1; the old location snapshot is rejected.

**Hint:** Distinguish identity from storage location, and note that epoch changes even when the entity stays alive.

### Exercise 2: Write a Single-Column Store

Before implementing all five columns, write a prototype with `ids:Uint32Array` and `xs:Float64Array`, plus registry/free list.

**Requirement:** Provide `insert/get/remove` by handle without exposing raw columns.

**Evidence:** Test inserting A, B, C; removing B; C preserves its `x`.

**Hint:** Implement swap-and-pop and `rowOfSlot[movedSlot]=deletedRow` right in the minimal version.

### Exercise 3: Expand SoA to Multiple Columns

Extend the prototype to `x,y,vx,vy,active`.

**Requirement:** Ensure remove and capacity growth copy all columns of an entity together.

**Evidence:** Fixture where each entity has distinct field sets so any column mismatch is caught.

**Hint:** Avoid all-zero fixtures because zeros hide alignment bugs.

### Exercise 4: Grow Capacity From Zero

Initialize `new DenseParticleStore(0)`.

**Requirement:** Insert three entities and check that capacity is at least size; verify values after growth.

**Evidence:** `assertInvariants()` succeeds and all `get(handle)` return expected values.

**Hint:** Avoid `next=capacity*2` when initial capacity is 0.

### Exercise 5: Remove the Last Row

Create two entities; remove the entity at the last row.

**Requirement:** Do not mistakenly run displaced-entity remapping or read `lastRow=-1`.

**Evidence:** The first entity remains alive; store size is 1; the last entity's handle is rejected.

**Hint:** `if (row !== lastRow) { ... }`.

### Exercise 6: Middle Deletion

Create four particles with distinct values, delete the entity at row 1.

**Requirement:** Prove the last entity is pulled into row 1 with accurate Position/Velocity/Active.

**Evidence:** Golden test `testWrongButValidRow` passes and `assertInvariants` does not throw.

**Hint:** Check both the slot at the row and values via handle after deletion.

### Exercise 7: Prevent Stale Handle Resurrection

Insert E, remove E, insert F into the freed slot.

**Requirement:** E and F share the same slot with different generations; all `get(E)` calls are rejected.

**Evidence:** Test at least 1,000 reuse cycles on the same slot with zero ABA in the test range.

**Hint:** Increment generation on remove; never wrap.

### Exercise 8: Detect Free-List Corruption

Deliberately introduce a duplicate slot in `freeSlots` via a test-variant bug.

**Requirement:** Write an invariant catching duplicate free slots before two inserts reuse the same slot.

**Evidence:** The test fails immediately inside the checker rather than waiting for state corruption many operations later.

**Hint:** Compare a `Set` size against the free list length.

### Exercise 9: Build Epoch-Guarded Cached Locations

Hold `snapshotLocation(E)`, then insert a new entity even though E's row does not change.

**Requirement:** Explain why `readFromLocation` rejects it. If invalidation should happen only when the row truly moves, how should finer-grained epochs be designed?

**Evidence:** Test stale vs current epoch and document coarse-invalidation tradeoffs.

**Hint:** Global epoch is simple yet conservative; per-chunk epochs require strict contracts.

### Exercise 10: Block Layout Mutation Inside Iterator

Inside `forEach`, have the callback attempt to delete an entity.

**Requirement:** The store must reject the operation, and after the exception is caught, valid mutations outside the loop must work again.

**Evidence:** Iteration guard test and `finally` test pass.

**Hint:** Scoped counter and `try/finally`.

### Exercise 11: Deferred Commands

Create particles containing both active and inactive entries.

**Requirement:** Implement `removeInactive` by collecting handles during the scan and removing afterward.

**Evidence:** Each inactive entity is removed exactly once; active entities retain exact values; invariants PASS.

**Hint:** Do not store `rowIndex` in the command buffer.

### Exercise 12: Snapshot by Stable ID

A store after many removes/inserts has a dense order differing from creation order.

**Requirement:** Export a snapshot sorted by `slot,generation` and compare against a Map reference.

**Evidence:** No duplicated IDs, missing IDs, or value mismatches.

**Hint:** Canonicalization must not silently merge duplicates.

### Exercise 13: Seeded Property-Based Testing

Run `fuzzStore` across at least five seeds and multiple operation kinds.

**Requirement:** Compare against the model after every step; maintain separate positive and invalid-command tests.

**Evidence:** Record seed/version on failure; add minimized failing cases to the regression suite.

**Hint:** Shrink sequences while keeping handle preconditions intact.

### Exercise 14: Invalid Input Type Tests

Test NaN, Infinity, negative/invalid slots, unsafe generations, non-boolean `active`, and oversized counts.

**Requirement:** All input errors must be cleanly rejected without creating half-initialized entities.

**Evidence:** Compare `snapshot` before and after each invalid operation; assert invariants.

**Hint:** Validate before mutation and distinguish validation errors from allocation failures.

### Exercise 15: Hot-Column Scan Kernel

Add `sumActiveSpeedSquared()` to the class.

**Requirement:** Compare against the object-array computation using identical inputs and order.

**Evidence:** Correctness PASSES for active=true/false and N=0/1/large N; if using parallel reduction, use an approved tolerance.

**Hint:** Read only `vxs,vys,activeBits` in the hot loop.

### Exercise 16: Benchmark Capacity Growth

Create 10, 1,000, and 100,000 entities with varying initial capacities.

**Requirement:** Measure insert latency distribution, growth event counts, capacity/size ratios, and peak memory.

**Evidence:** Actual measurement table recorded on your machine with CPU/Node/OS and workload noted; never fabricate numbers.

**Hint:** Estimate payload memory from capacity, yet measure actually to observe overhead.

### Exercise 17: SoA vs AoO Across Distinct Workloads

Run both a full scan and a hot-key random lookup workload.

**Requirement:** Compare kernel-only vs end-to-end, explaining when direct rows vs stable handles are appropriate.

**Evidence:** Two separate benchmark groups with identical operation counts, a correctness oracle, and memory/GC metrics.

**Hint:** Never let SoA scan sequentially while AoO accesses randomly and call it a fair comparison.

### Exercise 18: Simulate ECS Archetype Migration

Split storage into `STATIC(Position)` and `MOVING(Position,Velocity)`.

**Requirement:** Add Velocity to E2 in STATIC, migrate E2 to MOVING, and update the entity displaced inside STATIC.

**Evidence:** E2's handle and generation remain intact, E2's Position is unchanged, and registries across both stores stay consistent.

**Hint:** The world registry owns handles; archetype stores own component rows.

### Exercise 19: Concurrency and Lifetime

One worker scans Position/Velocity while another wants to remove an entity.

**Requirement:** Sketch a structural-barrier protocol or pinned-chunk lease; explain why checking epoch before/after alone does not suffice.

**Evidence:** A sequence diagram for read/structural/commit phases explicitly showing who owns permission to free/reallocate backing buffers.

**Hint:** Data race/lifetime safety differs from checking counter equality.

### Exercise 20: Production Design Note

Design a dense store with stable identity for a 1-million-entity simulation with multiple component signatures, hot/cold access patterns, and snapshot support.

**Requirement:** Write a design note covering:
- ID namespace, slot/generation width, and overflow policy.
- Registry, archetype/chunk storage, mappings, and free list.
- Timing of structural changes/barriers.
- How component columns stay synchronized.
- Ownership of mutable values and borrowed buffers.
- Fault handling, growth strategy, and memory budget.
- Serialization/recovery contract.
- Golden, model-based, and differential tests.
- Multi-profile end-to-end benchmarks and rollback criteria.

**Evidence:** Data diagrams, at least 10 invariants, a regression corpus, and defined metric tables. Do not fabricate unmeasured benchmark numbers.

**Hint:** Prove identity and lifecycle first; locality, batching/SIMD, and concurrency optimize atop a sound contract.

## 38. Key Takeaways and Deliverables

**A dense store with stable identity has two distinct layers:** internally, contiguous columns/rows for efficient processing; externally, stable handles permitting entity references across position changes.

The crucial point is not the `pop` operation, but **preserving accurate mappings between those two layers across every structural change**.

- **Slot + generation defines one entity lifecycle's identity.** Row is only a current location; a slot may be reused, yet an old handle must never revive.
- **Swap-and-pop is a storage optimization, not an unconditional free lunch.** Middle deletion must remap the last entity and move all component columns in sync.
- **SoA columns share one collective invariant.** One row must hold all values of the same entity; equal lengths alone do not prove valid identity.
- **Capacity and size differ.** Backing arrays may be replaced on growth; stale raw views do not become new views automatically.
- **Structural epoch catches stale cached locations.** It does not replace generation, data revision, locks, or barriers.
- **Use direct rows inside layout-stable hot phases and stable handles at boundaries.** This reconciles locality with correctness.
- **Mutations have explicit owners.** Guards, deferred commands, and snapshots prevent structural changes from slipping mid-scan.
- **Tests must compare by stable identity.** Golden, ABA, wrong-but-valid, and seeded model-based tests catch bugs missed by bounds checks and aggregate sums.
- **Benchmark only after correctness PASSES.** SoA can speed up column scans yet carries growth, registry, pack/project, and memory-retention overhead.
- **Extending to ECS requires a world-level registry and structural migration.** An entity changing archetypes is not a new entity; the entity compacted at the source also needs remapping.
- **Persistence and concurrency are separate contracts.** Local handles are not automatically durable business IDs across restarts, and epoch checks do not replace synchronization.

### Minimum Deliverable

Learners should submit the **`DenseParticleStore` code**, test script verifying the checkpoints, invariant descriptions, and a short report recording:

```text
PROJECT: Dense Particle Store with Stable Handles
LANGUAGE: TypeScript

Correctness
  - Insert/get/set/remove: PASS/FAIL
  - Remove-middle remapping: PASS/FAIL
  - Generation / ABA: PASS/FAIL
  - Capacity growth: PASS/FAIL
  - Epoch invalidation: PASS/FAIL
  - Iteration guard: PASS/FAIL
  - Seeded fuzz vs reference Map: PASS/FAIL

Reproducibility
  - Test seeds:
  - Runtime/TypeScript version:
  - Minimal failing counterexample, if any:

Performance (only if actually executed and measured)
  - Workload profile:
  - Object baseline:
  - SoA kernel:
  - End-to-end:
  - Memory/GC observations:
  - Limitations:

Architecture
  - Ownership/lifetime boundaries:
  - Future ECS/chunk/parallelization constraints:
```

**Final message:** In **DATA_ORIENTED_PROGRAMMING**, dense data unlocks opportunities for locality, batch processing, and SIMD, yet **identity contracts must exist independently of memory layout**. Once you design stable handles, update mappings cleanly, and prove behavior through tests, you can reshape layouts for performance without sacrificing data meaning or system correctness.
