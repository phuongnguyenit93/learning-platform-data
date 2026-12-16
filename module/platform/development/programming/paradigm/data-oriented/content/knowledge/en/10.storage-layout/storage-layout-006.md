# Insertion, Deletion, Sorting, and Their Impact on Positional Stability

In **Data Oriented Programming (DOP)**, storage structure determines not only traversal speed: it also determines **what happens to a record's position** when the dataset changes. Inserting an element at the start of an array can shift hordes of trailing elements; fast deletion by moving the last element into the gap can alter ordering; in-place sorting changes the meaning of every previously stored index. If a system confuses **physical position** with **logical identity**, a seemingly harmless optimization can introduce very hard-to-trace reference bugs.

This lesson belongs to the **Storage Layout** chapter of **DATA_ORIENTED_PROGRAMMING**: data-centric thinking, explicit contracts, minimizing hard-to-control mutable state, and separating processing from data models—while accounting for memory layout, locality, ECS, batch processing, and SIMD. The focus here is **insertion, deletion, sorting, and their impact on positional stability**, rather than picking a universally fastest structure.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **entity ID**, **array index**, **memory address**, and **handle**; state which remain stable across a mutation.
2. Explain the effects of `insert`, `erase`, `swap-remove`, and `sort` on ordering, positions, references, and complexity.
3. Choose a deletion strategy by need: order-preserving, fast deletion, fixed slots, or handles capable of detecting stale references.
4. Maintain an accurate **ID → current position** mapping after every mutation, or design systems without long-lived index dependencies.
5. Understand why AoS/SoA layouts must move columns synchronously and why containers differ in reference-invalidation rules.
6. Write testable transformations and evaluate trade-offs across correctness, locality, memory, batching, ECS, and SIMD.

## 2. Four Frequently Confused Concepts

Suppose an entity logically named `E-B` currently sits at position `1` in an array:

~~~text
Index:   0      1      2      3
Value:  [E-A,   E-B,   E-C,   E-D]
                 ^
               index 1
~~~

| Concept | Meaning | Can change on insert/delete/sort? |
| --- | --- | --- |
| **Logical identifier (ID)** | Answers "which entity is this?"; e.g., `E-B`. | Should remain invariant across the entity's lifecycle, per ID contract. |
| **Index** | Current position in an ordered structure; e.g., `1`. | Yes. The record can move to a different position. |
| **Memory address / reference** | How a language/runtime accesses a memory region or object. | Depends on container type, reallocation, and language model. |
| **Handle** | A value used to locate an entity; may be just an index or a `(slot, generation)` pair. | Can keep stable meaning if lifecycle and validation are managed properly. |

**Position is not identity.** The numbers `0, 1, 2, 3` describe the current storage order, not a durable identity contract. When order changes, an old index may still fall within valid bounds yet point to **a different entity**—more dangerous than an out-of-bounds index because the program keeps running.

### Stability Has Multiple Meanings

A design may guarantee some properties while not guaranteeing others:

- **Order stability:** remaining elements keep their relative order after deletion.
- **Position/index stability:** the same entity stays in the same slot or index.
- **Address stability:** pointers or references to memory are not invalidated.
- **Identity stability:** an ID still identifies the right logical entity, even when position changes.

Never just write "this structure is stable"; specify **stable with respect to what, across which operations, and for how long**.

## 3. Inserting into a Contiguous Array: Elements Can Shift

A dynamic array stores elements in an ordered sequence. Inserting before an element typically creates space by shifting trailing elements backward:

~~~text
Before: index 0    1    2    3
              [A,  B,   C,   D]

Insert X at index 1:
After:  index 0    1    2    3    4
              [A,  X,   B,   C,   D]

Position of B: 1 -> 2
Position of C: 2 -> 3
Position of D: 3 -> 4
~~~

TypeScript example:

~~~typescript
type RecordItem = Readonly<{
  id: string;
  score: number;
}>;

const records: RecordItem[] = [
  { id: "A", score: 10 },
  { id: "B", score: 30 },
  { id: "C", score: 20 }
];

const savedIndex = 1;
console.log(records[savedIndex].id); // "B"

records.splice(0, 0, { id: "X", score: 5 });
console.log(records[savedIndex].id); // "A": old index is wrong
console.log(records.find(item => item.id === "B")?.id); // "B"
~~~

`splice` mutates the JavaScript array in place. After prepending, the same `B` object still exists but has moved to a different index. If another part of the program holds only `savedIndex=1`, it cannot assume it still points to `B`.

### Insertion and Reallocation Are Not the Same Issue

In expandable contiguous containers like C++'s `std::vector`:

1. **Shifting elements** changes the logical positions of elements after the insertion point.
2. **Reallocation** upon exceeding capacity moves the entire data buffer elsewhere, invalidating iterators, pointers, and references to earlier elements.

Even **without** reallocation, inserting in the middle of a `std::vector` invalidates iterators/references at or after the insertion point under container rules. Exact rules vary across structures and languages; do not extrapolate from JavaScript to C++ or vice versa.

**JavaScript note:** a variable holding a **direct reference to an object** stored in an array continues to reference that same object after `splice` or `sort`, due to JavaScript's object-reference semantics. However, stored **indexes**, as well as external structures tracking relationships by index, still risk breaking.

## 4. Order-Preserving Deletion: Trailing Elements Shift Forward

When relative order is part of the requirements (playlists, document line items, display queues...), we typically delete and shift trailing elements forward:

~~~text
Before: [A, B, C, D]
Delete B:
After:  [A, C, D]

C: index 2 -> 1
D: index 3 -> 2
Order A < C < D is preserved.
~~~

~~~typescript
const names = ["A", "B", "C", "D"];
const savedIndexOfC = 2;

names.splice(1, 1);

console.log(names);               // ["A", "C", "D"]
console.log(names[savedIndexOfC]); // "D", no longer "C"
~~~

This operation typically incurs **O(n)** shifting cost when deleting from the front or middle of a contiguous array. Deleting from the end is typically **O(1)**. In linked-list structures, deleting a node once you hold a link to it can be **O(1)**, yet finding a node by index is typically **O(n)**, and traversal locality can be worse than an array.

**Preserving order is not the same as preserving indexes.** Those are two different guarantees.

## 5. Swap-Remove: Fast Deletion, Accepting Order Changes

If element order **carries no meaning**, you can delete the element at index `i` by:

1. Moving the last element into position `i`.
2. Popping the last element from the array.

~~~text
Before: index 0    1    2    3
             [A,   B,   C,   D]

Delete B at index 1, move D into its spot:
After:  index 0    1    2
             [A,   D,   C]

B is gone; D: 3 -> 1; order has changed.
~~~

Given a known index, moving one element and shrinking size can be **O(1)** without shifting the entire tail. This technique is common in **packed arrays**, sparse sets, and ECS when you only need to iterate over the active entity set.

### Deleting via Swap While Maintaining an ID → Index Map

~~~typescript
type Entity = Readonly<{ id: string; hp: number }>;

function indexEntities(
  rows: readonly Entity[]
): Map<string, number> {
  const byId = new Map<string, number>();
  for (let i = 0; i < rows.length; i++) {
    if (byId.has(rows[i].id)) {
      throw new Error("Duplicate ID: " + rows[i].id);
    }
    byId.set(rows[i].id, i);
  }
  return byId;
}

function swapRemove(
  rows: Entity[],
  byId: Map<string, number>,
  id: string
): boolean {
  const index = byId.get(id);
  if (index === undefined) return false;

  const lastIndex = rows.length - 1;
  const moved = rows[lastIndex];

  if (index !== lastIndex) {
    rows[index] = moved;
    byId.set(moved.id, index);
  }
  rows.pop();
  byId.delete(id);
  return true;
}

const living: Entity[] = [
  { id: "A", hp: 10 }, { id: "B", hp: 20 },
  { id: "C", hp: 30 }, { id: "D", hp: 40 }
];
const byId = indexEntities(living);

swapRemove(living, byId, "B");
console.log(living.map(row => row.id)); // ["A", "D", "C"]
console.log(byId.get("D"));            // 1, no longer 3
console.log(byId.has("B"));            // false
~~~

**Invariant:** for every living ID `id`, `rows[byId.get(id)!].id === id`; deleted records no longer appear in the map. Every positional change must update the map atomically alongside it; you cannot just mutate the array and hope `Map` updates itself.

Here the function deliberately mutates the array and `Map` owned by the same processing step. **DOP does not forbid all mutation**: what matters is that mutation has a clear scope, is encapsulated, and preserves invariants. For data shared across threads, add synchronization or buffer-ownership transfer.

### When Should You Avoid Swap-Remove?

- Screen order or chronological order carries meaning.
- Data is paired positionally with another array that is not moved alongside it.
- External consumers retain `index` instead of a verifiable ID/handle.
- The system requires positional stability or stores indexes for long-term references.

If preserving order is a mandatory contract, choose order-preserving deletion and pay its cost, or use another structure.

## 6. Sorting: New Order Is Not New Identity

Sorting changes the mapping between positions and records, even though the set of elements stays the same:

~~~text
Before: 0:A(10)   1:B(30)   2:C(20)
After:  0:A(10)   1:C(20)   2:B(30)
~~~

~~~typescript
type Scored = Readonly<{ id: string; score: number }>;

const ranked: Scored[] = [
  { id: "A", score: 10 },
  { id: "B", score: 30 },
  { id: "C", score: 20 }
];
const indexOfB = 1;

ranked.sort((a, b) => a.score - b.score);
console.log(ranked[indexOfB].id); // "C", B's index changed
~~~

In JavaScript, `Array.prototype.sort` **mutates the original array**. If you need to preserve source data, copy first:

~~~typescript
function sortedByScore(
  input: readonly Scored[]
): Scored[] {
  return [...input].sort(
    (a, b) => a.score - b.score || a.id.localeCompare(b.id)
  );
}
~~~

This function mutates a local copy and returns a new result. The secondary tie-breaker `id` ensures deterministic order when two `score` values tie, assuming IDs are normalized and unique. If order carries business significance, publish the exact sorting rules.

### "Stable Sort" Does Not Mean "Stable Index"

A **stable sort** preserves the relative order of elements with **equal sort keys**. It **does not** guarantee any element keeps its original index.

~~~text
Before: [A(score=1), B(score=2), C(score=1)]
Stable sort by score:
After:  [A(score=1), C(score=1), B(score=2)]

A still precedes C within score=1,
yet B moved from index 1 to index 2.
~~~

JavaScript's `Array.prototype.sort` is required to be stable under modern ECMAScript standards; even so, records with distinct keys still move. **Tie-order stability** differs from **positional stability** and from **ID stability**.

## 7. Common Complexities and Trade-Offs

The costs below are a directional model for a **contiguous dynamic array** of `n` elements; real timings depend on runtime, record size, allocation count, and locality.

| Operation | Typical cost | Effect on positions |
| --- | --- | --- |
| Read by index | `O(1)` | No shifting. |
| Append when capacity remains | `O(1)` | Existing indexes unchanged, though address guarantees depend on container. |
| Append requiring capacity growth | `O(n)` on growth; amortized may approach `O(1)` | May reallocate the entire memory region. |
| Insert at front/middle | `O(n)` | Trailing elements change index. |
| Order-preserving delete in middle | `O(n)` | Trailing elements change index. |
| Swap-remove given known index | `O(1)` | Last element may move to deleted slot; order changes. |
| Typical comparison sort | Usually `O(n log n)` | Many elements change index. |
| Rebuild ID → index map | Expected `O(n)` with hash table | Restores ID lookup after moves. |

**Do not optimize only a single operation's cost.** A system with `O(1)` deletion that rebuilds the whole `O(n)` index after every single deletion can be slower than updating the map in place. Conversely, if deletions are rare and ordering is critical, a clear `splice` may be the right choice.

### Two Other Options to Consider

**Linked lists:** when holding an iterator or node link, insertion/deletion may avoid shifting all elements. Yet indexed access is no longer fast and traversal can suffer cache misses as nodes sit scattered in memory.

**Tree / ordered index structures:** maintain key order and support faster search/insert/delete for dynamically sorted queries. The trade-off is higher memory and management complexity. Choose structures by **query pattern and update frequency**, not a single fastest operation.

## 8. Stable Slots and Free Lists: Keep Positions, Accept Holes

If a system needs surviving elements to keep their slots when another element is deleted, it can use a **slot array** with empty markers and a **free list**:

~~~text
Initial:  slot 0:A   slot 1:B   slot 2:C   slot 3:D
Delete B: slot 0:A   slot 1:--  slot 2:C   slot 3:D
Insert E: slot 0:A   slot 1:E   slot 2:C   slot 3:D
~~~

In this model, deleting `B` does not shift `C` or `D`. However, slot `1` was **reused** for `E`. A client holding index `1` from `B`'s lifetime may read `E` and believe it is still `B`. **Keeping live elements in place is not enough to protect references to dead elements.**

Two issues with slot arrays:

1. **Holes:** inactive slots must be skipped during scans; if holes accumulate, locality and throughput suffer.
2. **Slot reuse:** old references can point to new entities (**ABA bug**, in the sense of mistaking a new state for an old state when the same slot is reused).

A common ECS solution is a **generational handle**.

## 9. Generational Handles: Detecting Expired References

A handle pairs a **slot index** with a slot **generation**. On deletion, the generation increments; if the slot is reused, an old handle has a mismatched generation and is rejected.

~~~text
Create A: Handle(slot=5, generation=7)
Delete A: slot 5 freed, generation incremented to 8
Create B: Handle(slot=5, generation=8)

Handle (5, 7) -> NO longer valid, even though slot 5 holds data.
Handle (5, 8) -> valid while B is alive.
~~~

Self-contained TypeScript example with a pool storing simple entities:

~~~typescript
type Handle = Readonly<{ slot: number; generation: number }>;
type Unit = Readonly<{ id: string; hp: number }>;

class UnitPool {
  private values: (Unit | undefined)[] = [];
  private generations: number[] = [];
  private freeSlots: number[] = [];

  create(unit: Unit): Handle {
    const reused = this.freeSlots.pop();
    if (reused !== undefined) {
      this.values[reused] = unit;
      return { slot: reused, generation: this.generations[reused] };
    }

    const slot = this.values.length;
    this.values.push(unit);
    this.generations.push(0);
    return { slot, generation: 0 };
  }

  get(handle: Handle): Unit | undefined {
    const { slot, generation } = handle;
    if (!Number.isSafeInteger(slot) || slot < 0 ||
        !Number.isSafeInteger(generation) || generation < 0 ||
        slot >= this.values.length ||
        this.generations[slot] !== generation) {
      return undefined;
    }
    return this.values[slot];
  }

  remove(handle: Handle): boolean {
    if (this.get(handle) === undefined) return false;
    const nextGeneration = this.generations[handle.slot] + 1;
    if (!Number.isSafeInteger(nextGeneration)) {
      throw new Error("Generation exceeds safe integer range");
    }
    this.values[handle.slot] = undefined;
    this.generations[handle.slot] = nextGeneration;
    this.freeSlots.push(handle.slot);
    return true;
  }
}

const pool = new UnitPool();
const oldHandle = pool.create({ id: "E-A", hp: 10 });
pool.remove(oldHandle);
const newHandle = pool.create({ id: "E-B", hp: 20 });

console.log(oldHandle.slot === newHandle.slot); // true
console.log(pool.get(oldHandle));               // undefined
console.log(pool.get(newHandle)?.id);           // "E-B"
~~~

The example guards accesses through `UnitPool`'s API. Production use also needs generation-overflow policies, capacity bounds, access control, concurrency handling, and support across multiple component types. If generation is stored in a fixed-width integer, **wrap-around** can cause a very old handle to match a future generation after many reuses; that is part of the contract to evaluate.

**Runtime handles are not automatically persistent IDs.** When saving a game or sending entities across machines, slots and generations may only have meaning within one process run. Separate durable IDs from internal handles and map between them where needed.

## 10. Dense Storage + Sparse Lookup: Two Position Layers in ECS

A common ECS organization **stores components contiguously for fast iteration** alongside a lookup table by entity:

~~~text
Entity ID:          E10     E20     E30
ID -> row lookup:   E10->0  E20->1  E30->2

Dense entityIds:    [E10, E20, E30]
Dense positionsX:   [1.0, 2.0, 3.0]
Dense velocitiesX:  [0.4, 0.0, 1.2]
~~~

When removing `E20` via swap-remove, `E30` moves from row 2 to row 1. **All columns must move together:**

~~~text
After deleting E20:
entityIds:           [E10, E30]
positionsX:          [1.0, 3.0]
velocitiesX:         [0.4, 1.2]
ID -> row:           E10->0, E30->1
~~~

Updating `entityIds` without moving `positionsX` causes row 1 to assign E20's old position to E30. Transformation correctness **takes precedence over** locality gains.

### AoS and SoA

**Array of Structures (AoS)** places each element's attributes side by side:

~~~text
[{id:E10, x:1, vx:0.4},
 {id:E20, x:2, vx:0.0},
 {id:E30, x:3, vx:1.2}]
~~~

**Structure of Arrays (SoA)** places each attribute into its own column:

~~~text
id: [E10, E20, E30]
x:  [  1,   2,   3]
vx: [0.4, 0.0, 1.2]
~~~

SoA can improve **locality** when a system reads only `x` and `vx` across millions of entities. AoS is often handier when each step uses many fields of one entity. Either can be valid; deleting or sorting SoA must apply the **same permutation** to every related column.

## 11. Sorting SoA with a Shared Permutation

Instead of sorting `ids`, `x`, and `vx` independently, build an **index permutation array** and apply that single order to every column:

~~~typescript
type EntityColumns = Readonly<{
  ids: readonly string[];
  x: Float32Array;
  vx: Float32Array;
}>;

function sortColumnsByX(input: EntityColumns): EntityColumns {
  const { ids, x, vx } = input;
  if (ids.length !== x.length || x.length !== vx.length) {
    throw new Error("Column lengths do not match");
  }

  // Input contract assumes x contains finite numbers and IDs are unique.
  const permutation = Array.from(
    { length: ids.length }, (_, i) => i
  );
  permutation.sort(
    (a, b) => x[a] - x[b] || ids[a].localeCompare(ids[b])
  );

  return {
    ids: permutation.map(i => ids[i]),
    x: Float32Array.from(permutation, i => x[i]),
    vx: Float32Array.from(permutation, i => vx[i])
  };
}

const original: EntityColumns = {
  ids: ["E10", "E20", "E30"],
  x: new Float32Array([3, 1, 2]),
  vx: new Float32Array([0.3, 0.1, 0.2])
};

const sorted = sortColumnsByX(original);
console.log(sorted.ids);          // ["E20", "E30", "E10"]
console.log(Array.from(sorted.vx)); // ~[0.1, 0.2, 0.3]
~~~

Because the output uses `Float32Array`, numbers like `0.1` are rounded to the nearest binary float; floating-point comparisons or tests should use an appropriate tolerance. The example creates **column copies** to avoid mutating source data; if performance demands in-place sorting, apply a consistent permutation function and guarantee nobody reads the dataset mid-sort.

### Indexes Must Be Rebuilt or Updated

After sorting, the old `ID -> row` map is wrong. Rebuild it from `sorted.ids`:

~~~typescript
function positionsOf(ids: readonly string[]): ReadonlyMap<string, number> {
  const index = new Map<string, number>();
  ids.forEach((id, position) => {
    if (index.has(id)) throw new Error("Duplicate ID");
    index.set(id, position);
  });
  return index;
}

const sortedPositions = positionsOf(sorted.ids);
console.log(sortedPositions.get("E10")); // 2
~~~

Rebuilding takes `O(n)`, so you do not necessarily re-sort after **every** single update. You can defer and batch updates before sorting once if the contract permits unsorted query results during that window.

## 12. TypedArray: Capacity and Operation Limits

`Float32Array`, `Uint32Array`, and other typed arrays fit contiguous numeric processing. Yet they lack `splice` like regular JS arrays and do not automatically shift columns on insert/delete. Over a fixed-size buffer, a typed-array view has fixed length; growing elements usually requires **allocating a new region and copying**, or managing a buffer with larger capacity alongside a logical length counter.

Example **capacity vs. length** model:

~~~text
capacity = 8 slots
length   = 5 active elements

buffer: [A, B, C, D, E, _, _, _]
          \_____length_____/
~~~

When appending with spare capacity, write into slot `length` and increment `length`. When full, depending on implementation, allocate or grow the buffer and update views/references. APIs built on **Resizable ArrayBuffer** can alter growth mechanics in supported environments, yet still do not eliminate the need to manage references and paired columns.

Checks to enforce:

- `length` never exceeds `capacity`.
- SoA columns share the exact same logical row count.
- On sort/delete, all columns for an entity move together.
- Slots past `length` are never read as valid records.
- When reusing memory, stale references are validated or invalidated.

## 13. Trade-Offs Between Positional Stability and Cache Locality

A fixed-slot layout simplifies internal reference tracking yet creates holes. A **packed/dense** layout eliminates holes and favors sequential scans, yet deletes/sorts alter positions.

| Primary goal | Commonly considered strategy | Cost paid |
| --- | --- | --- |
| Preserve display row order | Order-preserving delete, sort a copy or separate index | Element shifting or extra memory. |
| Fast delete, order irrelevant | Swap-remove on dense array | Last element moves; must update all mappings. |
| Never shift live entities' slots | Slot array + free list | Holes, active checks, and stale-handle risks. |
| Detect reused slots | Handle `(slot, generation)` | Extra metadata and lifecycle rules. |
| Very fast numeric column scans | Contiguous SoA / TypedArray | Must move multiple columns in lockstep, no built-in durable IDs. |
| Stable ID-based access | Logical ID + current `ID -> index` table | Extra memory and index maintenance cost. |
| Multiple concurrent read snapshots | Immutable copies or versioned snapshots | Higher memory creation/ownership cost. |

**No layout is optimal for every need.** For a small CRUD app, a `Map` by ID and a list array may be simpler than a packed ECS store. For a simulation updating millions of components per frame, contiguous layout and unordered deletion may pay off, provided handles and mappings remain safe.

## 14. SIMD, Batching, and Access Order

**SIMD** processes multiple similar numeric values in one instruction or instruction group. Contiguous buffers help CPUs feed data efficiently, yet **insert/delete/sort are structural management operations**, not inherently arithmetic suitable for vectorization.

Example in a motion simulation:

~~~typescript
function integrate(
  x: Float32Array,
  vx: Float32Array,
  dt: number
): void {
  if (x.length !== vx.length || !Number.isFinite(dt)) {
    throw new Error("Invalid update data");
  }
  for (let i = 0; i < x.length; i++) {
    x[i] += vx[i] * dt;
  }
}
~~~

This loop has a sequential access pattern worth **considering** for vectorization. Still, `TypedArray` does not guarantee the JavaScript engine emits SIMD, and `Float32` has rounding error. If another thread swap-removes an element or sorts columns while `integrate` runs, `x` and `vx` can **go out of row alignment**.

A safer batch schedule:

~~~mermaid
flowchart TD
    A["Receive create / delete / group-change commands"] --> B["Queue structural changes"]
    B --> C["Sync point: apply structural changes"]
    C --> D["Update ID -> position and columns"]
    D --> E["Seal snapshot or transfer buffer ownership"]
    E --> F["Systems scan data in batches"]
    F --> G["Emit outputs and batch next changes"]
~~~

In multi-threaded architectures, sync points or buffer ownership are **mandatory for correctness**, not merely performance tweaks. Batching structural mutations into one phase can also reduce total shifts and sorts.

## 15. When Data Is Persisted: IDs and Query Ordering

"Current position" is not just an array concept. In relational databases:

- **Primary keys** identify records under an explicit contract.
- Physical row order can change due to updates, query optimizations, or storage engines.
- **SQL queries guarantee no ordering** without an explicit `ORDER BY`.
- A row's ordinal position in a query result is not a durable ID.

Example:

~~~sql
SELECT id, score
FROM players
ORDER BY score DESC, id ASC;
~~~

When `score` changes, display position changes while `id` still identifies the same player. For pagination over this ordering, `OFFSET` on continuously mutating datasets can duplicate or skip rows between queries; **keyset/cursor pagination** on the sort key tuple with a snapshot policy can be more appropriate.

Similarly, if an API returns products sorted by price, the client should not save "favorite product at index 3." Store **`productId`**; use the index only for UI navigation within a specific rendered view.

## 16. Designing Transformations Without Leaking Mutation

One way to avoid stale references is to keep **source data immutable to callers**, mutate locally if needed, and return a new result:

~~~typescript
type Item = Readonly<{ id: string; priority: number }>;

function withoutIdPreserveOrder(
  values: readonly Item[],
  id: string
): readonly Item[] {
  return values.filter(item => item.id !== id);
}

function insertAt(
  values: readonly Item[],
  index: number,
  item: Item
): readonly Item[] {
  if (!Number.isSafeInteger(index) ||
      index < 0 || index > values.length) {
    throw new Error("Invalid insertion index");
  }
  if (values.some(existing => existing.id === item.id)) {
    throw new Error("Duplicate ID");
  }
  return [
    ...values.slice(0, index),
    item,
    ...values.slice(index)
  ];
}

const source: readonly Item[] = [
  { id: "A", priority: 3 },
  { id: "B", priority: 1 }
];
const updated = insertAt(source, 1, { id: "C", priority: 2 });
console.log(source.map(x => x.id));  // ["A", "B"]
console.log(updated.map(x => x.id)); // ["A", "C", "B"]
~~~

These functions are predictable and easy to test, yet copy arrays—typically **O(n)** time and auxiliary space. For large datasets, DOP does not force this pattern on every operation. You can choose scoped mutation, **exclusive buffer ownership**, or versioned snapshots so readers never see half-updated state.

**Core lesson:** separate **logical contracts** from **physical movement details**. Callers only receive IDs or published data; storage management decides when to insert, shift, swap, reallocate, and update mappings.

## 17. Essential Invariants and Test Cases

Before optimizing, write down mandatory invariants:

| Invariant | How to verify |
| --- | --- |
| Live IDs are unique | No two rows share an ID; duplicate import throws. |
| Mapping is accurate | For every live `id`, `rows[index[id]].id === id`. |
| Deletion removes the exact target | Deleted ID disappears from data and index; other IDs keep their identities. |
| Order preserved when required | Order-preserving deletion does not reorder remaining elements. |
| Swap-remove updates moved element | Moved tail element gets its new index, even on middle deletion. |
| Old handles are not reused | Old handle fails to access slot after slot reallocation. |
| SoA columns stay synchronized | At any row, all columns belong to the same entity; logical lengths match. |
| Sorting loses no data | Pre/post ID sets are identical; each ID appears once. |
| No reads during invalid mutation | Snapshots or synchronization protect readers. |
| Numerics preserve contract | Check finiteness, range, units, and tolerances where needed. |

### A Direct Test for Swap-Remove

~~~typescript
function assertIndexConsistent(
  rows: readonly Entity[],
  byId: ReadonlyMap<string, number>
): void {
  if (rows.length !== byId.size) {
    throw new Error("ID count and row count do not match");
  }
  rows.forEach((row, i) => {
    if (byId.get(row.id) !== i) {
      throw new Error("Wrong index for ID " + row.id);
    }
  });
}

const testRows: Entity[] = [
  { id: "A", hp: 10 },
  { id: "B", hp: 20 },
  { id: "C", hp: 30 }
];
const testIndex = indexEntities(testRows);

assertIndexConsistent(testRows, testIndex);
swapRemove(testRows, testIndex, "B");
assertIndexConsistent(testRows, testIndex);
swapRemove(testRows, testIndex, "A");
assertIndexConsistent(testRows, testIndex);
~~~

Beyond nominal cases, test: empty arrays, deleting the last element, deleting non-existent IDs, repeated deletion, inserting at `0` / `length`, sorting with tied keys, duplicate IDs, slot reuse, and concurrent mutations. At large scale, add separate benchmarks for insert/delete, array scans, allocations, and cache locality.

## 18. Scenario Exercises

**Exercise 1 — Prepending.** Array `[A, B, C, D]` has a cached reference `index=2` to find C. Insert X at position 1. Where is C now? What does `index=2` point to now?

*Answer:* Result `[A, X, B, C, D]`. C moved to index 3; index 2 now points to B. To locate C stably, store its ID and re-lookup.

**Exercise 2 — Two deletion styles.** From `[A, B, C, D]`, delete B two ways: order-preserving and swap-remove. Where does D end up?

*Answer:* Order-preserving delete → `[A, C, D]`, D at index 2. Swap-remove → `[A, D, C]`, D at index 1. Both remove B cleanly under different ordering contracts.

**Exercise 3 — Stable sort.** Given `[A(2), B(1), C(2), D(1)]`. After ascending stable sort by value, what is the result? Is any element guaranteed to stay at its old index?

*Answer:* `[B(1), D(1), A(2), C(2)]`. Within tied values, B stays before D and A stays before C. There is no general guarantee that any element retains its original index.

**Exercise 4 — SoA bug.** Three columns `id`, `x`, `vx` have 100 rows. A function swap-removes entity 20 but only updates `id` and `x`. What can happen?

*Hint:* Row 20 now pairs one entity with another entity's `vx`. The simulation keeps running using the wrong velocity. You must move **all related columns** with the same permutation.

**Exercise 5 — Stale handle.** Slot 9 belonged to E-A generation 4; E-A is deleted, then slot 9 is assigned to E-B generation 5. Why must `(9,4)` be rejected even though `9` is an occupied valid index?

*Hint:* The slot was reused. Bounds-checking the index alone cannot verify identity and lifecycle.

**Exercise 6 — Choosing a structure.** A game updates positions of 500,000 entities every frame, adds/removes a few entities after each frame, and does not require preserving entity order. What priorities do you pick? What must you measure before switching from AoS to SoA?

*Hint:* Consider dense arrays + swap-remove, validated IDs/handles, and an explicit structural-change phase. Measure scan throughput, cache misses, insert/delete cost, memory, random query counts, and CPU behavior. Do not assume SIMD from array types alone.

## 19. Takeaways

- **Insertions, deletions, and sorting can change element positions** even when logical identity is unchanged. Never use indexes as long-lived IDs without an explicit contract guaranteeing stability.
- **Order-preserving deletion** typically shifts trailing elements; **swap-remove** deletes quickly by moving the last element into the gap, changing order.
- **Stable sort** preserves only the relative order of equal-key elements, not indexes or memory addresses.
- **Fixed slots** avoid shifting at the cost of holes; **generational handles** catch many stale references when slots are reused.
- **AoS/SoA, ECS, and batch processing** require moving all columns consistently and separating structural-change phases from read/scan phases on shared data.
- **Stable ID + `ID → current position` mapping** is often the cleanest way to decouple logical relationships from physical layout. Optimize memory, locality, and SIMD only after verifying correctness and measuring real workloads.

**Closing question:** Whenever you insert, delete, or sort a dataset, what places currently hold its **indexes, addresses, handles, or order**—and by what mechanism do you guarantee they never silently point to the wrong record?
