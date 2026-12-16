# Dense Storage and Sparse Storage

> **Chapter:** Storage Layout  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Choosing data representations based on element density, access patterns, identifier lifecycles, and memory cost; understanding why dense storage favors sequential iteration while sparse storage can save resources when most positions hold no value.

Suppose a simulation manages one million entities, yet only 20,000 entities have velocity. Should you reserve a `Velocity` slot for **all** one million entities? Conversely, if you must update the velocity of those 20,000 entities every frame, should you store them in a hash table and perform 20,000 scattered lookups?

No single answer fits every problem. **Storage layout** must match what the program does most often: **full iteration**, **lookup by ID**, **random updates**, **frequent insertions/deletions**, **intersecting component sets**, or **network serialization**.

In Data-Oriented Programming (DOP), data and contracts are represented explicitly, and processing is separated from the structures owning the data. With Data-Oriented Design (DOD), memory layout choices are evaluated by actual access patterns, cache locality, allocation counts, and batch/SIMD potential. **Dense storage** and **sparse storage** are two essential tools, not mutually exclusive schools of thought.

This lesson builds a comparison model, walks through concrete structures, introduces a **sparse set combining a dense array with a sparse index**, and explains pitfalls around memory, IDs, consistency, and performance measurement.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **density of existing values** from **contiguity of storage**, avoiding confusing "dense" with "no gaps in the ID space."
2. Identify trade-offs of dense arrays, gapped arrays, bitsets, hash maps, sparse sets, and sparse matrix structures.
3. Compute rough memory costs from **index-domain size**, **active element count**, and **metadata**.
4. Explain the impact of cache lines, sequential traversal, indirect access, allocations, and vectorization.
5. Implement, verify invariants for, and use a simple **sparse set** with dense arrays and an ID → position map.
6. Distinguish **stable IDs** from **array positions**; properly handle swap-and-pop removal and ID reuse.
7. Select layouts by workload with concrete measurement criteria rather than by structure name alone.

## 2. What Do Dense and Sparse Refer To?

Suppose an ID domain is allocated from 0 to 15, but only IDs `1`, `5`, and `12` have a `Velocity` component.

A logical view:

```text
ID:        0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15
Has data:  .  X  .  .  .  X  .  .  .  .  .  .  X  .  .  .
```

We call the **fill density** of the ID domain:

\[
d = \frac{K}{U}
\]

Where:

- \(U\) is the **number of addressable slots** in the domain under consideration.
- \(K\) is the **number of slots currently holding data**.
- \(d\) is the fill ratio, typically between 0 and 1.

In the example, \(U = 16\), \(K = 3\), so \(d = 3/16 = 18.75\%\).

**Distinguish two concepts:**

- **Logically sparse data:** many slots in the domain have no value.
- **Physically dense layout:** the values that *do exist* are packed right next to each other in memory.

A logically very sparse set **can still use a physically dense array** by storing `denseIds = [1, 5, 12]` and `values = [...]` separately. Conversely, a direct ID-indexed array can span the entire index domain while most slots only hold an "absent" sentinel.

### 2.1. Same Data, Multiple Representations

```text
A. Direct array by ID, with empty slots:

velocity[0]  = absent
velocity[1]  = v1
velocity[2]  = absent
...
velocity[5]  = v5
...
velocity[12] = v12

B. Packed list of pairs:

ids:    [ 1,  5,  12 ]
values: [ v1, v5, v12 ]

C. Hash map:

1  → v1
5  → v5
12 → v12
```

A supports ID lookup via indexing; B favors iterating over existing elements; C avoids allocating a large index array when the ID space is huge or unpredictably distributed.

The terms "dense" and "sparse" appear in multiple contexts. In technical discussions, clarify whether you mean **domain density, allocated slots, or the layout storing active values**.

## 3. Two Access Patterns Decide Most Problems

Two very different questions commonly arise.

**Question A — Iteration:** "Advance positions for every entity with Velocity."

```text
for each active velocity:
    position += velocity * dt
```

This is a **scan over the active set**. When data is contiguous, the CPU has a chance to leverage cache, prefetching, and vector operations. An array reserving a million slots when only 20,000 are meaningful can force the program to inspect huge numbers of empty slots.

**Question B — Lookup:** "Does entity `E-12480` have Velocity; if so, what is its value?"

```text
velocity = lookup(entityId)
```

This is **random access by key**. A direct ID-indexed array can answer quickly when IDs are small, dense, and bounded. A pair list sorted only by ID requires searching; a hash map or sparse index has its own profile.

Insertions and deletions also alter the choice: a structure great for sequential scans may incur element-shifting costs on deletion.

| Critical operation | Potentially suitable structure | Notes |
| --- | --- | --- |
| Iterate all active elements every frame | Packed array, SoA, dense portion of sparse set | Locality also depends on which fields are accessed |
| Lookup by ID in a small/dense ID domain | Direct-index array | Must distinguish populated slots from empty slots |
| Lookup scattered keys in a huge space | Hash map, search tree | Node/bucket overhead, cache locality |
| Both fast iteration and fast ID lookup | Sparse set / dense + index | Sparse table requires a manageable index space |
| Matrix data with mostly zeros | COO, CSR, CSC | Best suited for operations over non-zero values |
| Checking flag presence | Bitset | Efficient bit access and set operations |
| Nearly full data, fixed size | Dense numeric array | Vectorization-friendly, minimal metadata |

These are **hypotheses to measure**, not speed guarantees across every language, runtime, or machine.

## 4. Dense Storage: Contiguous Arrays and Loops

Dense arrays (in the sense of packing active elements together) are usually chosen when the program **processes in bulk**.

For instance, 5,000 1D velocities:

```typescript
const velocities = new Float32Array(5_000);
const positions = new Float32Array(5_000);

function advance(dt: number): void {
  for (let i = 0; i < positions.length; i++) {
    positions[i] += velocities[i] * dt;
  }
}
```

`Float32Array` stores numeric elements in 32-bit binary format inside an `ArrayBuffer`; each element takes 4 bytes. The loop accesses data sequentially.

Useful properties:

- **Minimal per-element metadata:** no separate object header per number.
- **Sequential access:** the next element usually sits next to the current one.
- **Easy chunking:** a worker processes an exclusively owned index range `[a, b)`.
- **Vectorization-friendly:** compilers/runtimes may optimize under suitable conditions, though TypeScript/JavaScript does not guarantee automatic SIMD emission.
- **SoA-friendly:** fields needed in the loop are stored as separate column arrays.

### 4.1. JavaScript `Array` Does Not Necessarily Have the Same Physical Properties

```typescript
const numbers = [1, 2, 3, 4];
const typed = new Float32Array([1, 2, 3, 4]);
```

Both are indexable, yet **you must not assume** `number[]` is stored as four contiguous float32 values. JavaScript arrays are dynamic structures; engines choose different backing representations based on element types and mutation history.

`Float32Array` explicitly specifies IEEE 754 32-bit floats in a buffer; it is a more reliable basis when analyzing raw payload size. Even so, wrapper objects, buffers, alignment, and runtime overhead exist that simple back-of-the-envelope calculations omit.

### 4.2. Holey Arrays Are Not Automatically Optimal Sparse Storage

```javascript
const data = [];
data[1_000_000] = 42;

console.log(data.length);  // 1000001
console.log(0 in data);     // false
```

A JavaScript array with **holes** (missing properties) differs from a packed 1,000,001-element array. The engine may switch internal storage strategies to handle sparse arrays; you cannot infer RAM usage or speed from `length` alone.

If the ID domain is huge and sparse, a hash map or purpose-built structure is usually more predictable than creating JS arrays with giant indexes.

## 5. Sparse Storage: Keeping Only Populated Positions

Instead of reserving a data slot for every ID, you can store **only existing (ID, value) pairs**:

```typescript
const velocityByEntity = new Map<number, number>();

velocityByEntity.set(1, 2.5);
velocityByEntity.set(5, -1.0);
velocityByEntity.set(12, 7.0);

console.log(velocityByEntity.get(5));  // -1
console.log(velocityByEntity.has(9));  // false
```

Benefits:

- No need to preallocate storage proportional to `maxId + 1`.
- Convenient insertion/deletion of scattered entities.
- Supports string keys or composite IDs when the ID space does not fit direct indexing.

Costs:

- Hash maps usually need tables/buckets and metadata; many runtimes add object and pointer overhead.
- Iteration can be less contiguous than a packed numeric array.
- Element order is not ID order by default; JavaScript `Map` preserves insertion order, which is not the same as ID order.
- Access efficiency depends on implementation and key distribution.

A structure that is sparse in the sense of **not storing the whole ID domain** will not necessarily save RAM if active elements approach the domain size and each carries substantial metadata.

### 5.1. Sparse Data Does Not Automatically Mean Hash Map

Sparse data can also use:

- **Sorted vector of pairs:** `(id, value)` pairs sorted ascending by ID; binary search, sequential scan, though middle insertion can shift many elements.
- **Bitset + packed values:** a bitmap marks present slots while values sit in a packed array; ID lookup requires mapping bit position to packed position.
- **Sparse set:** a dense array for iteration and a mapping table for lookup.
- **Sparse matrix:** stores only coordinates with non-zero or non-default values.
- **Trees / range indexes:** suited for ordered queries, range queries, or key domains unsuitable for a giant array.

"Sparse" describes a **property of the data**; the concrete structure must be chosen by operations.

## 6. Memory Cost Model: When Does Sparse Actually Save Memory?

Let:

- \(U\): number of addressable slots in the ID domain.
- \(K\): number of populated slots, \(0 \le K \le U\).
- \(S\): value size per slot (bytes) in the chosen representation.
- \(I\): size of one ID or index (bytes).
- \(H\): average per-element overhead of a lookup structure such as a hash map (bytes, implementation-dependent).

**Approximate payload** models, excluding alignment, object headers, allocator metadata, or GC overhead:

| Storage layout | Rough size | Meaning |
| --- | --- | --- |
| Full direct array | \(U \times S\) | Every slot has preallocated space; needs a rule for empty slots |
| Direct array + validity bitmap | \(U \times S + \lceil U/8\rceil\) | Decouples data from presence flag |
| Packed ID/value pairs | \(K \times (I+S)\) | Excludes search index |
| Hash map | Roughly \(K \times (I+S+H)\) | `H` is not a universal constant |
| Sparse set: index table + dense values + dense IDs | \(U \times I + K \times (I+S)\) | With fixed index width; excludes spare capacity |
| Dense values + presence bitset | \(K \times S + \lceil U/8\rceil\) | Needs a way to map ID → value position |

These models help ask questions; they are **not exact RAM formulas in JS**. In particular, `number[]` costs differ from `Float32Array`, and `Map` overhead varies across engines and runtime versions.

### 6.1. Quantitative Example

Suppose:

- \(U = 1,000,000\) addressable slots.
- \(K = 10,000\) active slots — 1% density.
- Each value takes \(S = 16\) bytes.
- IDs and indexes use 4 bytes.

**Direct array:** payload roughly \(1,000,000 \times 16 = 16,000,000\) bytes, about **16 MB** decimal, excluding empty-slot tracking.

**Packed ID/value:** payload \(10,000 \times (4 + 16) = 200,000\) bytes, about **0.2 MB**, though fast ID lookup requires an extra structure.

**Sparse set using a 32-bit direct index:** sparse table `1,000,000 × 4 = 4 MB`; dense region about `0.2 MB`, totaling roughly **4.2 MB** plus capacity/overhead.

The takeaway **is not** "sparse sets are always lightweight": if the ID domain grows to a billion slots with only 10,000 elements, a billion-slot direct index table becomes impractical. In that case, a hash map or paged index may fit better.

### 6.2. The Dense/Sparse Threshold Depends on Structure

For the simple packed-pairs model ignoring overhead, saving memory over a direct array requires:

\[
K(I+S) < US
\]

Dividing by \(U\) gives:

\[
d = \frac{K}{U} < \frac{S}{I+S}.
\]

If \(S = 16\) bytes and \(I = 4\) bytes, the right-hand side is \(16/20 = 0.8\). **This is merely the crossover for two specific payload models**, not a rule saying "always use sparse below 80%." Once hash overhead, allocations, lookup requirements, cache misses, and insert/delete costs are included, the actual break-even point shifts dramatically.

Beyond memory, ask **which operations dominate runtime**. A layout saving many megabytes can still be slower if every frame performs scattered random accesses.

## 7. Cache Locality: Why Data Placement Affects Speed

CPUs typically transfer data from memory into cache in **cache lines**, rather than just the single value requested. When a loop reads adjacent elements, one fetched line can supply multiple upcoming values.

A conceptual illustration:

```text
Dense layout:
  [v0 v1 v2 v3][v4 v5 v6 v7][v8 v9 v10 v11] ...
   └── line A ┘ └── line B ┘

Traversal: v0 → v1 → v2 → v3 → v4 → ...
           Many accesses hit already-loaded lines.

Scattered pointer-based layout:
  node A → node Q → node D → node M → ...
  Each node may reside in a different memory region.
```

Cache lines are commonly 64 bytes on many modern CPUs, **but do not hardcode that assumption across all hardware**. CPUs also have multiple cache levels, hardware prefetchers, and distinct access characteristics.

Factors to evaluate:

- **Spatial locality:** needed data lies close together in memory.
- **Temporal locality:** recently used data is likely to be reused soon.
- **Pointer chasing:** lookups follow multiple references to unpredictable locations.
- **Data dependency:** does the loop need this lookup's result before knowing the address of the next lookup?
- **Branching:** must the loop test many empty slots or poorly predictable branches?
- **Bandwidth:** how many bytes must be read/written per unit of work?
- **Vectorization:** do element types and layout permit operating on multiple elements at once?

**Iterating 20,000 packed values** can outperform scanning a million slots and skipping 980,000 empty ones. However, if each velocity must look up a position in another table via random lookups, indirect access costs can dominate and erode the benefit of dense traversal.

### 7.1. "Reading Fewer Bytes" and "Reading More Contiguously" Are Not the Same

A structure may hold only 10,000 values yet scatter each in a separate node: little logical data, yet many cache misses. Conversely, a larger array may be scanned sequentially with hardware prefetching.

Therefore, benchmarks must measure **time/throughput of real operations**, not merely compare payload sizes.

## 8. Bitsets: Dense Presence Representation Using Bits

When each ID only needs a **present/absent** state, dedicating a byte or object per slot can be wasteful. A **bitset** uses one bit per slot:

```text
ID:     0 1 2 3 4 5 6 7
Has:    0 1 0 0 0 1 0 0

First bitmap byte:
  bit 0 = 0
  bit 1 = 1
  bit 2 = 0
  bit 3 = 0
  bit 4 = 0
  bit 5 = 1
  bit 6 = 0
  bit 7 = 0
```

One million flags require roughly \(1,000,000/8 = 125,000\) payload bytes, or **125 kB** decimal.

### 8.1. Bounded-ID-Domain Bitset Example

```typescript
class PresenceBits {
  private readonly bytes: Uint8Array;
  private readonly capacity: number;

  constructor(capacity: number) {
    if (
      !Number.isSafeInteger(capacity) ||
      capacity < 0 ||
      capacity > 1_000_000
    ) {
      throw new RangeError("Invalid capacity");
    }
    this.capacity = capacity;
    this.bytes = new Uint8Array(Math.ceil(capacity / 8));
  }

  private checkId(id: number): void {
    if (
      !Number.isSafeInteger(id) ||
      id < 0 ||
      id >= this.capacity
    ) {
      throw new RangeError("id out of range");
    }
  }

  has(id: number): boolean {
    this.checkId(id);
    const byte = id >>> 3;
    const bit = id & 7;
    return (this.bytes[byte] & (1 << bit)) !== 0;
  }

  set(id: number, present: boolean): void {
    this.checkId(id);
    const byte = id >>> 3;
    const mask = 1 << (id & 7);

    if (present) {
      this.bytes[byte] |= mask;
    } else {
      this.bytes[byte] &= ~mask;
    }
  }
}

const live = new PresenceBits(16);
live.set(1, true);
live.set(5, true);
console.log(live.has(1)); // true
console.log(live.has(2)); // false
live.set(1, false);
console.log(live.has(1)); // false
```

Bitsets fit **presence tracking**, status flags, query masks, and bitwise set operations. If you also need to store a value like velocity, a bitset only solves half the problem. The system still needs a way to locate the value corresponding to an ID.

### 8.2. Bitset and Packed Values

One option:

```text
presenceBits: 0100010000001000
packedIds:    [1, 5, 12]
packedValues: [v1, v5, v12]
```

The bitset quickly answers "Is ID present?". Yet jumping from ID `12` directly to `v12` in `packedValues` requires:

- searching for the ID's position in the list,
- a direct mapping table,
- or a **rank** operation (counting set bits before that position) with supporting structures.

To stay valid, packed-value order and the bitset must share one contract, especially across insertions/deletions. Some systems use *compressed bitmaps* when ID sets have contiguous runs or special distributions; actual memory savings depend on real data.

## 9. Sparse Set: Combining Two Storage Spaces

A **sparse set** in ECS and data containers typically combines:

- A **dense** region holding the IDs and values of active elements.
- A **sparse** table mapping from ID to position in the dense region.

Example:

```text
Entity IDs with Velocity: 2, 7, 10

denseIds:     [  2,   7,  10 ]
denseValues:  [ v2,  v7, v10 ]

sparseIndex (id → denseIndex + 1):
  sparseIndex[2]  = 1
  sparseIndex[7]  = 2
  sparseIndex[10] = 3
  other IDs       = 0

Meaning:
  sparseIndex[id] = 0  → absent
  sparseIndex[id] > 0  → dense position = sparseIndex[id] - 1
```

Storing a **one-based index** in the sparse table lets `0` act as the "absent" sentinel, avoiding confusion between dense position `0` and an empty slot.

### 9.1. Three Crucial Invariants

For every active ID `id`:

1. `denseIds` and `denseValues` have the **same length**.
2. If `sparseIndex[id] = p + 1`, then `denseIds[p] === id` and `denseValues[p]` is that ID's value.
3. Each active ID appears **exactly once** in the dense array.

Inactive IDs have a sparse index value of 0.

If the sparse table is modified without updating `denseIds`/`denseValues` accordingly, lookups can return data belonging to **another ID**. Encapsulate all three arrays inside a single-responsibility structure without exposing direct write access to callers.

### 9.2. ID Lookup

```text
lookup(id):
  pPlusOne = sparseIndex[id]
  if pPlusOne == 0:
    return absent
  p = pPlusOne - 1
  assert denseIds[p] == id
  return denseValues[p]
```

Algorithmically, lookup takes a bounded number of steps independent of element count \(K\), provided the ID lies within the sparse table's domain. However, it incurs an extra indirection compared to a direct `value[id]` array.

### 9.3. Fast Iteration

```text
for i = 0 ... denseValues.length - 1:
    process(denseIds[i], denseValues[i])
```

No empty IDs are visited. This is particularly helpful when full active-set scans are frequent.

## 10. Implementing a Sparse Set in TypeScript

The implementation below illustrates a **single-owner, single-process** structure with non-negative integer IDs and a **bounded ID domain** to prevent unbounded allocation.

It uses `Int32Array` for the sparse table, `number[]` for the dense ID list, and `T[]` for values. For large-scale numeric data, `T[]` can be replaced with typed arrays or SoA to improve physical contiguity and cut object overhead.

### 10.1. Structure and Core Operations

```typescript
class SparseSet<T> {
  private readonly sparse: Int32Array;
  private readonly denseIds: number[] = [];
  private readonly denseValues: T[] = [];

  constructor(maxId: number) {
    if (
      !Number.isSafeInteger(maxId) ||
      maxId < 0 ||
      maxId > 1_000_000
    ) {
      throw new RangeError("Invalid maxId");
    }
    this.sparse = new Int32Array(maxId + 1);
  }

  private checkId(id: number): void {
    if (
      !Number.isSafeInteger(id) ||
      id < 0 ||
      id >= this.sparse.length
    ) {
      throw new RangeError("id out of index domain");
    }
  }

  has(id: number): boolean {
    this.checkId(id);
    const posPlusOne = this.sparse[id];

    return (
      posPlusOne !== 0 &&
      this.denseIds[posPlusOne - 1] === id
    );
  }

  get(id: number): T | undefined {
    return this.has(id)
      ? this.denseValues[this.sparse[id] - 1]
      : undefined;
  }

  set(id: number, value: T): void {
    this.checkId(id);

    if (this.has(id)) {
      const position = this.sparse[id] - 1;
      this.denseValues[position] = value;
      return;
    }

    const position = this.denseIds.length;
    this.denseIds.push(id);
    this.denseValues.push(value);
    this.sparse[id] = position + 1;
  }

  delete(id: number): boolean {
    if (!this.has(id)) return false;

    const position = this.sparse[id] - 1;
    const lastPosition = this.denseIds.length - 1;

    if (position !== lastPosition) {
      const lastId = this.denseIds[lastPosition];
      const lastValue = this.denseValues[lastPosition];

      // Move the last element into the slot being removed.
      this.denseIds[position] = lastId;
      this.denseValues[position] = lastValue;
      this.sparse[lastId] = position + 1;
    }

    this.denseIds.pop();
    this.denseValues.pop();
    this.sparse[id] = 0;
    return true;
  }

  get size(): number {
    return this.denseIds.length;
  }

  *entries(): IterableIterator<Readonly<{
    id: number;
    value: T;
  }>> {
    for (let i = 0; i < this.denseIds.length; i++) {
      yield {
        id: this.denseIds[i],
        value: this.denseValues[i],
      };
    }
  }
}
```

**Limitations of the example:** `get` returns `undefined` when an ID is absent; if `T` itself can be `undefined`, callers must use `has` to distinguish. Values `T` may be mutable objects—in that case `get` or `entries` returns references to those objects. The structure protects its **internal arrays and index**, not deep immutability of `T`.

Also, **do not insert or delete on the container while iterating `entries()`** if stable traversal is expected: deletion can move the last element into another position and cause the iterator to skip or revisit an element. Enforce a "no structural mutation during iteration" contract, snapshot the ID list, or defer mutations until the end of the phase.

### 10.2. Usage Example

```typescript
const velocity = new SparseSet<number>(100);

velocity.set(2, 1.5);
velocity.set(7, -2.0);
velocity.set(10, 0.25);

console.log(velocity.has(7)); // true
console.log(velocity.get(7)); // -2

velocity.set(7, -3.0); // Update value, keep ID

for (const { id, value } of velocity.entries()) {
  console.log(id, value);
}

console.log(velocity.delete(7)); // true
console.log(velocity.has(7));    // false
console.log(velocity.size);      // 2
```

After deleting ID `7`, the dense array moves ID `10` from position 2 to position 1. **This is valid** because dense position is not entity identity.

### 10.3. Why Must You Update the Index on Swap-and-Pop?

Suppose:

```text
Before:
  denseIds    = [2, 7, 10]
  denseValues = [A, B, C]
  sparse[2] = 1; sparse[7] = 2; sparse[10] = 3

Delete ID 7:
  move last element (ID 10, C) into ID 7's old position

After:
  denseIds    = [2, 10]
  denseValues = [A, C]
  sparse[2] = 1; sparse[7] = 0; sparse[10] = 2
```

If you forget to set `sparse[10] = 2`, looking up ID `10` reads position 2—which is now past the end of the dense array. That is a **desynchronization bug between the two representations**.

### 10.4. Operation Costs

Assuming sufficient capacity and standard dynamic-array amortized behavior:

| Operation | Typical algorithmic cost | Key note |
| --- | --- | --- |
| `has(id)` | \(O(1)\) | Reads sparse table; ID must be in range |
| `get(id)` | \(O(1)\) | One indirection and dense read |
| `set(id, value)` | Amortized \(O(1)\) | Appending may trigger periodic reallocation |
| `delete(id)` | \(O(1)\) | Swap-and-pop **does not preserve order** |
| Iterate `entries()` | \(O(K)\) | Visits only active elements |
| Memory | \(O(U + K)\) | Direct sparse table scales with ID domain |

Asymptotic notation omits runtime details, cache behavior, GC, and callbacks. With `T[]` holding objects, contiguity of **the underlying object values** is not guaranteed merely because references sit in an array.

## 11. Sparse Sets Do Not Fit Every Situation

The structure excels when:

- IDs are small integers with a practical upper bound.
- The active set is significantly smaller than the ID domain.
- Both **active scans** and **ID lookups** are needed.
- Insertions/deletions are frequent and dense array order need not be preserved.

However, it is a poor fit in these cases:

**Very large, sparse IDs:** 64-bit IDs or UUIDs cannot directly index a multi-billion-element `Int32Array`. You may need a hash map from ID → dense position, a paged index, or separate compact internal IDs.

**Insertion order or business order must be preserved:** swap-and-pop alters order. You can store order separately, use an order-preserving structure, or sort a copy on export.

**Nearly all IDs populated, uniform value size:** a direct array may have less metadata and faster lookup.

**Dataset rarely changes:** a sorted vector + binary search can be simpler, smaller, and better for reads than an index-heavy structure built for mutation.

**One ID holds multiple values of the same kind:** a sparse set typically models one value per ID; one-to-many relationships need another data type or separate IDs for child records.

In particular, if you must iterate `Position` and `Velocity` together, one sparse set per type does not guarantee the two dense arrays have the **same ID order**. Never pair `positionValues[i]` with `velocityValues[i]` solely because `i` matches.

## 12. Component Intersection in ECS

In Entity–Component–System (ECS), a system often needs entities having **both Position and Velocity**.

Example:

```text
Position has entities:  [1, 2, 4, 7, 10]
Velocity has entities:  [2, 7, 10]

Position-update system needs: [2, 7, 10]
```

A simple strategy is to **iterate the smaller dense set** and probe the other set by ID:

```typescript
type Position = Readonly<{ x: number }>;

const positions = new SparseSet<Position>(1000);
const velocities = new SparseSet<number>(1000);

positions.set(1, { x: 10 });
positions.set(2, { x: 20 });
positions.set(7, { x: 70 });

velocities.set(2, 2.5);
velocities.set(7, -1.0);
velocities.set(10, 3.0);

function integrate(dt: number): void {
  for (const { id, value: velocity } of velocities.entries()) {
    const position = positions.get(id);
    if (position === undefined) continue;

    positions.set(id, {
      x: position.x + velocity * dt,
    });
  }
}
```

This is a simple update: it allocates a new `Position` object while modifying only the **data owned for writing by the system**. If coordinate data is large and updated continuously, `Position` can be stored in typed arrays and updated in place during an exclusively owned processing phase.

The crucial point is to **join by ID**, not by dense position.

### 12.1. Cost of Joining

The loop in the example:

1. Sequentially iterates entities with velocity.
2. For each ID, looks up position.
3. Reads/writes the position value, potentially at non-contiguous locations.

Thus, even though velocity is scanned densely, position accesses may lack locality due to lookups. If most systems run the same component query, an **archetype/chunk** ECS can group entities sharing a component set into more contiguous memory, reducing lookups.

**Sparse sets and archetype storage are two different ECS design choices.** One suited for flexible component add/remove may not be optimal for systems repeatedly scanning fixed component sets.

### 12.2. Changing Components and Mutating the Entity Set

When adding/removing `Velocity`, an entity can enter or leave the set processed by `MovementSystem`. If the system is currently iterating `velocities.entries()`, mid-loop removal can shift dense ordering.

One management pattern:

- Finish the update phase over the determined set.
- Record add/remove requests in a **command buffer**.
- Apply structural changes after the phase.

This preserves ownership, determinism, and avoids iterator invalidation.

## 13. Identifiers, Generations, and Slot Reuse

In ECS, some engines use an **entity handle** consisting of:

```text
EntityHandle = (index, generation)
```

Suppose slot `index = 42` once belonged to entity A. After A is deleted, slot 42 is reused for entity B. If another place holds only the number 42, it may **mistake B for A**.

A generational handle detects this:

```text
A: (index=42, generation=3)
A is deleted → slot 42 is freed
B: (index=42, generation=4)

Old handle (42,3) must be rejected as invalid.
```

The sparse set example in Section 10 **stores plain integer IDs** and does not manage generations itself. If IDs can be reused, entity management must:

1. Check the generation when accepting a handle.
2. Clear old components before assigning a slot to a new entity.
3. Separate runtime handles from **durable business IDs** when persisting to a database or sending over a network.
4. Define behavior if generation overflows its integer range so it never wraps silently.

Never conflate dense position, ECS index, and business ID.

## 14. Sparse Matrices: COO, CSR, and CSC

Dense/sparse is not limited to entities or components. A matrix with millions of cells and very few non-zero values is also a sparse storage problem.

Example \(3 \times 4\) matrix:

\[
A =
\begin{bmatrix}
10 & 0 & 0 & 20\\
0 & 0 & 0 & 0\\
0 & 30 & 0 & 0
\end{bmatrix}
\]

A dense array has 12 values; only 3 are non-zero.

### 14.1. Coordinate Format (COO)

COO stores tuples:

```text
(row, col, value)
(0, 0, 10)
(0, 3, 20)
(2, 1, 30)
```

Pros: intuitive, convenient to build from a list of coordinates. Cons: row/column metadata per value; row lookup or matrix multiplication may require sorting or conversion.

### 14.2. Compressed Sparse Row (CSR)

CSR stores:

```text
rowPtr  = [0, 2, 2, 3]
colIdx  = [0, 3, 1]
values  = [10, 20, 30]

Row 0: [rowPtr[0], rowPtr[1]) = [0, 2)
       → (col 0, 10), (col 3, 20)

Row 1: [2, 2) → no non-zero elements

Row 2: [2, 3) → (col 1, 30)
```

**CSR invariants:**

- `rowPtr.length = numberOfRows + 1`.
- `rowPtr[0] = 0`; last element equals the number of stored non-zeros.
- `rowPtr` is non-decreasing; each slice defines one row's values.
- `colIdx.length = values.length`.
- Every `colIdx` is within valid column bounds.
- A policy for duplicate coordinates must be defined: merge, sum, or reject.

CSR typically favors **row-wise traversal**, such as matrix–vector multiplication. **CSC (Compressed Sparse Column)** is the column-oriented counterpart, suited for column-wise operations.

### 14.3. CSR Matrix–Vector Multiplication Example

```typescript
type CsrMatrix = Readonly<{
  rows: number;
  cols: number;
  rowPtr: Int32Array;
  colIdx: Int32Array;
  values: Float64Array;
}>;

function multiplyCsrVector(
  a: CsrMatrix,
  x: Float64Array
): Float64Array {
  // Assumes CSR has been validated for all invariants.
  if (x.length !== a.cols) {
    throw new Error("Vector dimension mismatch");
  }

  const result = new Float64Array(a.rows);

  for (let row = 0; row < a.rows; row++) {
    let sum = 0;
    for (
      let p = a.rowPtr[row];
      p < a.rowPtr[row + 1];
      p++
    ) {
      sum += a.values[p] * x[a.colIdx[p]];
    }
    result[row] = sum;
  }

  return result;
}
```

This illustrates CSR's strength: the loop visits only stored elements rather than checking every zero in the full matrix. However, vector `x` may be accessed non-contiguously via `colIdx`, and floating-point arithmetic has summation-order sensitivity.

**Correctness note:** the example assumes the CSR matrix was pre-validated. When reading from a file or API, a validator must check dimensions, indexes, `rowPtr` monotonicity, numeric values, element-count limits, and index overflow.

### 14.4. Payload Byte Comparison

For the example matrix, assuming 8-byte values and 4-byte indexes:

- Dense: \(3 \times 4 \times 8 = 96\) bytes.
- CSR: `values` 3×8 = 24 bytes, `colIdx` 3×4 = 12 bytes, `rowPtr` 4×4 = 16 bytes. Total **52 bytes** payload.

On a tiny matrix, the difference is minor compared to object overhead. On a huge low-density matrix with non-zero-driven multiplication, savings can be substantial.

On the other hand, random access to one cell in CSR is not necessarily as fast as `dense[row * cols + col]`; you must search within the row slice. Inserting/deleting elements mid-array can also shift elements. If the matrix is nearly full, dense storage often wins.

## 15. Empty Data Has Business Meaning: Zero or "Absent"?

A system must distinguish:

- **Zero value:** the component exists and holds the numeric value 0.
- **No component:** the entity does not carry that component type.
- **Unknown:** data has not been loaded, measured, or is hidden by permissions.
- **Default value:** may be computed on read without necessarily being stored.

Example in ECS:

```text
Entity A has Velocity = 0
Entity B does not have Velocity
```

If a system processes only entities **that have** Velocity, A belongs to the set and B does not. Using `0` as an "absent" sentinel confuses A with B.

In sparse matrices, **unstored entries are conventionally treated as 0**. That convention fits linear algebra, but cannot be imposed blindly on business data where "absent" and "unknown" have distinct semantics. When distinction is needed, store an explicit **presence mask**, status, or optional structure.

### 15.1. Rules for Choosing Sentinels

When using `0`, `-1`, `null`, or `undefined` as a sentinel, ensure the sentinel **is not a valid value** in the data domain, or maintain extra distinguishing metadata.

In the sparse set example, `sparseIndex[id] = 0` is a safe sentinel because valid dense indexes are encoded as `index + 1`, always greater than 0. **That is an index-structure design, not a rule about Velocity values.**

## 16. Insert/Delete, Resizing, and Fragmentation

A dense structure can manage deletions in several ways:

| Deletion strategy | Advantage | Trade-off |
| --- | --- | --- |
| **Shift left**: shift trailing elements | Preserves order | Can be \(O(K)\) near the front |
| **Swap-and-pop**: fill gap with last element | Usually \(O(1)\) | Alters order |
| **Tombstone**: mark slot deleted | Keeps remaining element positions until compaction | Creates holes, forcing loops to skip |
| **Free list**: reuse empty slots | Reduces unnecessary allocation/growth | Requires ID lifecycle management and stale-reference checks |
| **Chunked pages** | Grows page by page without one giant array allocation | Extra indirection layers, higher management cost |

**Tombstones** fit when positions must remain stable temporarily or elements cannot move immediately. Yet if the tombstone ratio climbs too high, loops inspect many dead slots, eroding dense iteration's advantage. A **compaction** pass may be needed above a threshold, with a contract updating all positional references.

### 16.1. A Stable ID Does Not Mean a Stable Memory Address

If the system compacts or swaps array elements, physical positions change. Other components must access via ID/handle rather than caching old indexes, or follow an index/version update protocol.

With typed arrays, growing capacity may require allocating a new buffer and copying data. Cost models should therefore include **spare capacity, growth factor, and resize frequency**.

### 16.2. Choosing a Compaction Threshold with Metrics

Suppose a system has 1,000,000 slots with only 250,000 live—75% tombstones. A full scan wastes most checks. Yet compacting after every single deletion may burn excessive CPU.

Monitor:

- Active slot ratio.
- Bytes occupied by tombstones.
- Scan duration and branch-miss rate if measurable.
- Compaction duration and number of references/indexes to update.
- Insert/delete rates, especially by workload phase.

Only then pick a compaction threshold.

## 17. Combining Dense Layouts with SoA and Batching

A list of objects:

```typescript
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

const particles: Particle[] = [
  { x: 0, y: 0, vx: 1, vy: 2 },
  { x: 3, y: 4, vx: 0, vy: -1 },
];
```

Readable and convenient for passing objects around, yet JavaScript objects can reside across different heap areas; a `Particle[]` does not guarantee numeric fields of all objects are packed contiguously.

A **Structure of Arrays (SoA)** style:

```typescript
type ParticleColumns = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

function updatePositions(
  columns: ParticleColumns,
  dt: number
): void {
  const n = columns.x.length;

  if (
    columns.y.length !== n ||
    columns.vx.length !== n ||
    columns.vy.length !== n
  ) {
    throw new Error("Inconsistent column lengths");
  }

  for (let i = 0; i < n; i++) {
    columns.x[i] += columns.vx[i] * dt;
    columns.y[i] += columns.vy[i] * dt;
  }
}
```

`x`/`vx` and `y`/`vy` can be read sequentially; the loop touches only needed columns. This is why SoA helps batch numeric processing, provided:

- TypeScript `Readonly<...>` **does not make typed arrays immutable at runtime**. `updatePositions` intentionally mutates buffers, so it must hold **write ownership**.
- All columns must represent the same **particle ordering**, share equal lengths, and stay synchronized on insert/delete.
- SoA does not automatically vectorize or outperform on every workload. If operations always need every field of a single object, AoS may be better.
- When adding an ID → dense index relation, update the mapping properly across swaps, compaction, and resizes.

### 17.1. Dense for Compute, Sparse for Identity

A common pattern:

```text
sparseIndex[entityId] → densePosition

entityIds:    [E2, E7, E10]
posX:         [ x2, x7, x10 ]
posY:         [ y2, y7, y10 ]
velocityX:    [vx2, vx7, vx10]
velocityY:    [vy2, vy7, vy10]
```

This structure can satisfy:

- ID lookup via the sparse table.
- Full active-entity traversal via dense arrays.
- Sequential access to selected columns during updates.
- Not reserving component storage for all entity IDs.

Condition: **every column at a given dense index must belong to the same entity**. When deleting an entity via swap-and-pop, swap **all related columns** and update the moved ID's index.

## 18. Concurrency and Storage Ownership

Dense data, sparse sets, or bitsets **do not automatically guarantee thread safety**. Two tasks concurrently modifying `denseIds`, `denseValues`, and `sparseIndex` can observe inconsistent intermediate states.

For example, when adding an ID:

```text
Step 1: push denseIds
Step 2: push denseValues
Step 3: set sparseIndex[id]

If another thread reads between steps,
it may see desynchronized arrays/mappings.
```

In JavaScript running on a single event loop, consecutive synchronous statements are not interleaved by another JS callback as in multi-threaded execution. However, with Web Workers, `SharedArrayBuffer`, native modules, or multi-threaded systems, concurrent access must be designed explicitly.

Strategies:

1. **Single storage owner:** only one worker/system has permission to mutate it.
2. **Read phase and write phase:** finish all reads before applying structural changes.
3. **Command buffer:** collect insertions/deletions and commit at a synchronization point.
4. **Partitioning:** split data into chunks exclusively owned by each worker during a phase.
5. **Snapshot/versioning:** readers inspect a stable version while writers publish a new version.
6. **Appropriate locks/atomics:** when shared writes are unavoidable, use language- and platform-appropriate synchronization primitives.

**Immutable data at boundaries plus owner-scoped mutable workspaces** work with both dense and sparse layouts. A sound design simultaneously answers **who can read**, **who can write**, **when data may be moved/compacted**, and **when results are published**.

## 19. Factors That Easily Skew Benchmarks

Benchmark results are only useful if they reflect real operations. To compare dense and sparse properly, specify:

- **ID domain size \(U\)** and active element count \(K\).
- **ID distribution:** clustered in ranges, random, or full of large gaps?
- **Value type:** integers, float32, 16-byte structs, or reference-heavy objects?
- **Operation mix:** ratio of iteration, `has/get`, insert, delete, update, and component joins.
- **Batch size:** 100, 10,000, or one million elements per pass?
- **Language/runtime:** JS typed arrays, JS Map, Rust, C++, or JVM all have different layouts.
- **Peak memory and GC:** account for spare capacity and temporary data costs.
- **Environment control:** warm-up, JIT, CPU scaling, background threads, and iteration counts.
- **Result correctness:** all implementations must produce identical output/semantics before comparing speed.

### 19.1. A Sensible Benchmark Matrix

| Scenario | \(U\) | \(K\) | Primary task | What to observe |
| --- | ---: | ---: | --- | --- |
| A: nearly full | 100,000 | 95,000 | Iterate and update all | Does a dense array pay off? |
| B: very sparse | 1,000,000 | 10,000 | Iterate active | Cost of scanning empty slots |
| C: random lookup | 1,000,000 | 10,000 | 100,000 ID queries | Direct index, sparse set, Map |
| D: heavy churn | 100,000 | 20,000 | Continuous add/delete | Swap-and-pop, tombstones, GC |
| E: component join | 100,000 | 30,000 and 10,000 | Position/Velocity intersection | Lookup cost and locality |
| F: ultra-wide IDs | 1 billion or UUID | 10,000 | Lookup + iterate | Hash map vs. large index table |

Not every structure is valid for every scenario: **do not try to allocate a one-billion-element `Int32Array` sparse index just to benchmark it**. Record that the model is infeasible due to index-domain cost and compare against practical deployable alternatives.

### 19.2. Metrics to Collect

- Time/throughput for each representative operation.
- p50/p95/p99 latency if the application needs interactive responsiveness.
- Memory before/after load and peak memory.
- Allocation counts, GC pauses, and spare capacity.
- Cache misses/bandwidth if supported by tooling and platform.
- Initial index-build, insert/delete, and compaction costs.
- Reproducibility and invariant-maintenance complexity.

If the workload is mostly sequential reads, measure sequential reads. If the app primarily processes ordered events preserving IDs, do not only benchmark float multiplication over an array.

## 20. Common Misconceptions

**"Dense is always faster than sparse."** False. Dense favors iterating packed values, yet wastes space and memory traffic if scanning a nearly empty ID domain. Sparse storage can be faster on very sparse data and matching workloads.

**"Sparse always saves memory."** No. A hash map with heavy metadata or a sparse set with a huge index table can use more RAM than a direct array, especially as density grows.

**"Dense means every entity must have the component."** No. A dense array can hold only active entities; a separate ID table or sparse index identifies which entity owns each value.

**"Storing in `number[]` gives a contiguous float buffer."** You cannot assume that in JavaScript. Typed arrays provide a much more explicit binary element contract.

**"Sparse set uses `O(1)` so it is always faster than Map."** `O(1)` describes asymptotic scaling, not constant factors, cache misses, CPU cache, or memory footprint. For ultra-wide IDs, a sparse table isn't even feasible.

**"Dense position is the entity's ID."** False. Swap-and-pop or compaction changes positions, whereas IDs must remain stable per lifecycle contract.

**"Deleting an element and keeping its old index is still safe."** It may point to a different entity after slot reuse. Use generational handles or proper identity checks.

**"Two dense arrays of two components at the same index belong to the same entity."** False if component sets and storage orders differ. Join by ID or use an archetype/chunk layout guaranteeing aligned rows by contract.

**"No stored value means the value is 0."** True only when the domain defines absence as 0, as in many sparse matrices. In business domains, "absent," "unknown," and `0` can be three distinct states.

**"SoA automatically uses SIMD."** No. SIMD depends on compiler/runtime, data types, alignment, vector width, branches, and execution environment; verify with real measurements.

**"Data immutability makes dense/sparse operations thread-safe."** Immutable snapshots are easy to share for reads, but actively mutating structures and mutable buffers still require write-ownership and synchronization design.

## 21. Process for Choosing a Storage Layout for a Feature

A practical process when designing or refactoring:

1. **Define logical data:** how many entities, what ID range, and what do default and absent values mean?
2. **Measure density:** estimate \(U\), \(K\), ID distribution, and how they may change over time.
3. **List operations:** ratios of full scan, ID lookup, random update, insert/delete, join, and range query.
4. **Define the identity contract:** are IDs durable, generational, reorderable, and compactable?
5. **Model memory:** value payload + IDs + index/bitmap + spare capacity + allocation overhead.
6. **Set safety bounds:** max ID, element count, buffer sizes, bounds checks, and capacity-limit handling.
7. **Pick a few viable candidates:** e.g., direct array, packed pairs, Map, or sparse set; no need to benchmark every conceivable structure.
8. **Verify invariants and ownership:** insert/delete never desync ID/value, never leak mutable buffers across boundaries.
9. **Benchmark the right workload:** use representative data and verify output equivalence across variants.
10. **Document the rationale:** which measurements drove the decision and which thresholds to monitor as the system grows.

For instance, a system that starts with 80% of entities carrying Velocity and later drops to 2% may need re-evaluation. Keep access interfaces and ID contracts decoupled from physical layout so internal changes minimally affect callers.

## 22. Practice Exercises

### Exercise 1: Compute Density and Rough Payload Cost

A system has 500,000 valid IDs, with 15,000 IDs carrying a component. Each component has a 24-byte payload. IDs/indexes use 4 bytes.

**Task:** Compute density and rough payloads for a direct array, packed pairs, and a sparse set with a direct index table. Exclude runtime overhead.

**Hint:**

\[
d = 15,000 / 500,000 = 3\%.
\]

Direct array is about 12 MB, packed pairs about 0.42 MB; sparse set has an index table of about 2 MB plus packed pairs of about 0.42 MB. These are payload models, not measured process RAM.

### Exercise 2: Trace Swap-and-Pop Deletion

Given:

```text
denseIds    = [4, 9, 15, 20]
denseValues = [A, B, C, D]

sparse[4]  = 1
sparse[9]  = 2
sparse[15] = 3
sparse[20] = 4
```

**Task:** Delete ID 9 via swap-and-pop. Write out the three structures afterward and show that looking up ID 20 still succeeds.

**Hint:** Move ID 20 and value D to position 1 (0-based index), then set `sparse[20] = 2`, `sparse[9] = 0`, and pop the last element. Dense IDs become `[4, 20, 15]`.

### Exercise 3: Choose a Structure for Very Wide UIDs

An application has 5,000 connected devices. Each device has a UUID key and updates a few times per minute.

**Task:** Explain why a direct index table indexed by numeric UUID value is infeasible; propose how to store and look up devices.

**Hint:** Use a Map/hash map from ID → position or value, or assign a small internal handle per connection and manage a UUID/handle mapping. Define release, reuse, and stale-handle rules.

### Exercise 4: Choosing for a Multi-Million-Entity Scan Workload

A simulation has 2 million entities, but only 30,000 carry `Acceleration`. `PhysicsSystem` updates velocity for all entities with Acceleration every frame.

**Task:** Compare direct array, Map, and sparse set. Describe when a sparse set's cache locality may fall short of expectations.

**Hint:** A sparse set visits only 30,000 items. Yet when each ID must look up `Velocity` in another differently ordered structure, random lookups can become the bottleneck. Consider archetypes or grouping if the workload warrants it.

### Exercise 5: Convert a Matrix to CSR

Given the matrix:

```text
[0 5 0 0]
[7 0 0 8]
[0 0 0 0]
```

**Task:** Write `rowPtr`, `colIdx`, and `values` for CSR, keeping columns in ascending order within each row.

**Hint:** `rowPtr = [0, 1, 3, 3]`, `colIdx = [1, 0, 3]`, `values = [5, 7, 8]`.

### Exercise 6: Distinguish Zero Cell from Absent Cell

In ECS, entity A has `Velocity = 0`, while entity B has no `Velocity` component.

**Task:** Explain why 0 cannot be a sentinel if the two cases require different behavior. Design a query returning both presence state and value.

**Hint:** Use `has(entityId)` + `get(entityId)`, or a result type `{ found: true, value: 0 } | { found: false }`.

### Exercise 7: Verify Write Ownership in SoA

A system holds four typed arrays `x`, `y`, `vx`, `vy`. One worker wants to process half the entities while another processes the other half.

**Task:** State the constraints needed to prevent overlapping writes and column desynchronization.

**Hint:** Partition into non-overlapping index ranges if data is truly shared; forbid compact/insert/delete during processing; synchronize structural changes at a barrier. `SharedArrayBuffer` must follow the platform's synchronization model.

### Exercise 8: Evaluate a Layout Transition Threshold

A module starts at 5% density and grows to 90% over a few months. Most operations are random lookups, with occasional full scans.

**Task:** Propose metrics to measure before switching from a sparse set to a direct array, plus risks of changing layouts.

**Hint:** Measure RAM/capacity, lookup latency, full-scan time, conversion cost, max ID, mapping correctness, and caller caches/indexes. Never switch on density alone.

## 23. Checklist Before Optimizing Storage Layout

- **Density:** have you distinguished \(U\) and \(K\) instead of looking only at record count?
- **Identity:** are IDs stable, bounded, and generational as needed, independent of dense position?
- **Access pattern:** does the workload prioritize scan, lookup, insert/delete, or join?
- **Absence representation:** are absent, 0, null, and default clearly distinguished?
- **Physical layout:** typed array, object array, pointer-based nodes, or packed values?
- **Memory cost:** have you accounted for indexes, bitmaps, spare capacity, overhead, and resizing?
- **Structural mutations:** do swap-and-pop, tombstones, and compaction preserve invariants?
- **Component intersection:** do joins match by ID or enforce an explicit aligned-row invariant?
- **Ownership:** who may write, when can compaction run, and are iterators active?
- **Concurrency:** are phases, locks, command buffers, or snapshots in place where needed?
- **Measurement:** do benchmarks use representative data and verify correctness?
- **Replaceability:** do interfaces decouple the data contract from internal layout as workloads evolve?

## 24. Key Takeaways

**"Dense" and "sparse" alone are not enough to judge a structure.** Clarify **how sparse the logical data is**, **where physical values live**, **ID lookup cost**, and **the primary operations**.

- **Dense arrays / SoA** usually work well when most work scans, computes, and updates contiguously packed values.
- **Hash maps, sorted pairs, bitsets, and sparse representations** fit when the ID space is wide or most slots carry no data.
- **Sparse sets** combine *dense traversal* with *sparse-index ID lookup*, though the index table still scales with the ID domain and swap-and-pop does not preserve order.
- **CSR/COO/CSC** apply the same thinking to matrices: store only meaningful coordinates and pick the format matching the main operations.
- **Identity, generations, ownership, and multi-array consistency** are prerequisites for correctness; cache locality and SIMD only pay off when those conditions hold.
- **Measuring on the real workload** matters more than absolute claims like "dense is always fast" or "sparse always uses less RAM."

That is the mindset of **DATA_ORIENTED_PROGRAMMING**: represent data and contracts explicitly, separate processing from storage models, confine mutation to clear owners, and choose layouts from data, hardware, and real measurements—achieving **both correctness and appropriate performance**.
