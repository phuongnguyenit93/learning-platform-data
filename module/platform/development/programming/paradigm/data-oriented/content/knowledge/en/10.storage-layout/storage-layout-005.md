# Positional Indexing and Mapping Identifiers to Positions

In **Data Oriented Programming (DOP)**, finding an entity by identifier and iterating over millions of values to compute are **two distinct access patterns**. A learning platform may need to look up progress by `learnerId`, while a simulation must update every entity's position every frame. Using the identifier directly as an array index wastes memory when IDs are large or sparse; keeping only a dense array requires scanning many elements to find an arbitrary ID.

The common solution is to **separate logical identity from storage position**, using an `ID → index` mapping to bridge the two worlds: APIs operate on stable IDs; batch algorithms operate on contiguous indexes. This can improve memory locality and pave the way for SoA, ECS, or SIMD, while introducing critical consistency contracts whenever elements are added, removed, moved, or reused.

This lesson belongs to the **Storage Layout** chapter and focuses on building correct indexes, choosing representations by access needs, and understanding optimization limits. All examples use Java 17 or language-neutral pseudocode without assuming JVM object layout matches systems-language structs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **business/logical ID**, **internal slot/index**, and **memory address**.
2. State the bidirectional invariant between an `idToIndex` map and data arrays.
3. Implement insertion, lookup, and fast deletion via **swap-remove** without corrupting indexes.
4. Explain why a cached index can become a *stale index*.
5. Compare direct lookup arrays, hash maps, sparse sets, stable slots, and generational handles.
6. Apply ID-to-index mapping in SoA and ECS stores, including when component types have different slot orders.
7. Analyze trade-offs in memory, cache locality, concurrency correctness, and index-update overhead.

## 2. Identity Does Not Mean Position

Suppose a system has four active entities:

~~~text
Slot/index       0      1      2      3
ids[]           101    205    307    409
xs[]            1.0    5.0    2.0    8.0
ys[]            2.0    3.0    4.0    9.0

idToIndex:
  101 -> 0
  205 -> 1
  307 -> 2
  409 -> 3
~~~

To read entity `307`:

~~~text
index = idToIndex[307]      // 2
position = (xs[2], ys[2])  // (2.0, 4.0)
~~~

**ID** answers "which entity is this?". **Index** answers "which slot in this store currently holds it?". The index can change when the structure is compacted, deleted from, or sorted. **Memory address** is a physical or virtual location managed by the runtime—neither the index nor the ID.

| Concept | Example | Should it be exposed in long-lived APIs? |
| --- | --- | --- |
| Logical identifier | `entityId=307`, `learnerId="U307"` | Yes, if designed to be stable and properly scoped |
| Slot/index | `2` in a system's array | Usually no: can change after insert/delete |
| Memory address | Where the JVM places data | No: runtime- and memory-management-dependent |
| Generational handle | `(stableSlot=7, generation=3)` | Possibly, if lifecycle validation is enforced |

Note: two different stores can both have a slot `2` without **holding the same entity**. An index only has meaning within the **exact storage structure** that issued it.

### 2.1. Why `data[id]` Does Not Always Make Sense

If IDs are `0, 1, 2, ..., 999` and nearly all entities exist, direct `data[id]` can work. But suppose there are only 3 entities with IDs `101`, `50_000_000`, and `2_000_000_000`: placing each entity at `slot == id` would allocate an enormous array that is almost entirely empty.

With UUIDs or string IDs, `data[id]` isn't even direct array indexing. A mapping layer into dense indexes solves this.

## 3. Two Primary Access Patterns: Dense Scan and ID Lookup

To update all positions:

~~~java
for (int i = 0; i < size; i++) {
    xs[i] += vxs[i] * dt;
    ys[i] += vys[i] * dt;
}
~~~

This loop does not need to know any entity's ID. It sweeps `[0, size)` contiguously, suited for batch processing.

To find the position of an entity with a given ID, the naive approach scans:

~~~java
static int findIndex(long[] ids, int size, long target) {
    for (int i = 0; i < size; i++) {
        if (ids[i] == target) return i;
    }
    return -1;
}
~~~

Worst-case search cost is `O(n)`. If the workload performs many lookups, we can build a map:

~~~java
Map<Long, Integer> idToIndex = new HashMap<>();
idToIndex.put(101L, 0);
idToIndex.put(205L, 1);
idToIndex.put(307L, 2);

Integer i = idToIndex.get(307L); // 2
~~~

Hash map lookup typically has **expected near-`O(1)`** cost given good hash distribution, though constant time is not guaranteed in every scenario. A map also consumes memory for hash buckets, entries, and potential `Long`/`Integer` boxing in Java.

**DOP does not require using a map.** If you only scan the dataset once per second and rarely look up by ID, the cost of building and maintaining a map can outweigh its benefit. Base indexing choices on the **access pattern**.

## 4. Invariants to Maintain Between Map and Arrays

Consider a store consisting of:

~~~text
ids[0..size)
xs[0..size)
ys[0..size)
vxs[0..size)
vys[0..size)
idToIndex
~~~

Here `[0..size)` are active indexes from `0` to `size-1`. Slots from `size` to `capacity-1` are spare capacity, **not active entities**.

Core invariant set:

1. `0 <= size <= capacity`; every array has sufficient capacity.
2. `ids[0..size)` contains no duplicate IDs.
3. For every valid slot `i`: `idToIndex.get(ids[i]) == i`.
4. For every key `id` in the map, letting `i = idToIndex.get(id)`: `0 <= i < size` and `ids[i] == id`.
5. If each entity occupies one slot, `idToIndex.size() == size`.
6. All data columns share the same entity ordering: `xs[i]`, `ys[i]`, and `vxs[i]` all belong to `ids[i]`.

Concisely:

~~~text
idToIndex[ids[i]] == i               for every active slot
ids[idToIndex[id]] == id             for every ID in the index
~~~

Updating `ids[]` while forgetting `idToIndex` causes an ID lookup to return a stale slot. Updating only the map without copying the columns points the map at another entity's attributes.

### 4.1. Checking Invariants in Unit Tests

A method inside the owning class can verify:

~~~java
void assertConsistent() {
    if (idToIndex.size() != size) {
        throw new IllegalStateException("Map and array sizes disagree");
    }
    for (int i = 0; i < size; i++) {
        Integer mapped = idToIndex.get(ids[i]);
        if (mapped == null || mapped != i) {
            throw new IllegalStateException(
                    "ID does not point to slot " + i
            );
        }
    }
}
~~~

This assumes the class holds `ids`, `size`, and `idToIndex`. It takes `O(n)` per run, making it especially useful in tests or debugging rather than after every production operation.

## 5. Complete Java 17 Example: Dense Store with ID-to-Index

The program below implements a single-threaded store. Entities have `long` IDs, while coordinates and velocities live in separate `double[]` arrays (SoA).

- External callers interact via **ID**, never holding slots.
- `get` returns a fresh `Particle` record without exposing internal arrays.
- `add` rejects duplicate IDs, non-finite inputs, and non-positive IDs.
- `remove` uses swap-remove and updates the moved element's mapping.
- `advance` updates all entities in a batch.

Save as `DenseParticles.java` and run on Java 17 or newer:

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class DenseParticles {
    private long[] ids = new long[4];
    private double[] xs = new double[4];
    private double[] ys = new double[4];
    private double[] vxs = new double[4];
    private double[] vys = new double[4];

    private final Map<Long, Integer> idToIndex = new HashMap<>();
    private int size;

    public record Particle(
            long id, double x, double y, double vx, double vy
    ) {}

    private static void requireFinite(double v, String field) {
        if (!Double.isFinite(v)) {
            throw new IllegalArgumentException(field + " is not finite");
        }
    }

    private void ensureCapacity(int required) {
        if (required <= ids.length) return;

        int next = Math.max(
                required, Math.multiplyExact(ids.length, 2)
        );

        // Prepare all new arrays before assigning fields.
        long[] newIds = Arrays.copyOf(ids, next);
        double[] newXs = Arrays.copyOf(xs, next);
        double[] newYs = Arrays.copyOf(ys, next);
        double[] newVxs = Arrays.copyOf(vxs, next);
        double[] newVys = Arrays.copyOf(vys, next);

        ids = newIds;
        xs = newXs;
        ys = newYs;
        vxs = newVxs;
        vys = newVys;
    }

    public int size() {
        return size;
    }

    public boolean contains(long id) {
        return idToIndex.containsKey(id);
    }

    public boolean add(
            long id, double x, double y, double vx, double vy
    ) {
        if (id <= 0) {
            throw new IllegalArgumentException("ID must be positive");
        }
        requireFinite(x, "x");
        requireFinite(y, "y");
        requireFinite(vx, "vx");
        requireFinite(vy, "vy");

        if (idToIndex.containsKey(id)) return false;
        if (size == Integer.MAX_VALUE) {
            throw new IllegalStateException("No available slots");
        }
        ensureCapacity(size + 1);

        int i = size;
        ids[i] = id;
        xs[i] = x;
        ys[i] = y;
        vxs[i] = vx;
        vys[i] = vy;
        idToIndex.put(id, i);
        size++;
        return true;
    }

    public Optional<Particle> get(long id) {
        Integer index = idToIndex.get(id);
        if (index == null) return Optional.empty();

        int i = index;
        return Optional.of(new Particle(
                ids[i], xs[i], ys[i], vxs[i], vys[i]
        ));
    }

    public boolean remove(long id) {
        Integer removedIndex = idToIndex.remove(id);
        if (removedIndex == null) return false;

        int i = removedIndex;
        int last = size - 1;

        if (i != last) {
            long movedId = ids[last];

            ids[i] = movedId;
            xs[i] = xs[last];
            ys[i] = ys[last];
            vxs[i] = vxs[last];
            vys[i] = vys[last];

            // Must update the position of the moved entity.
            idToIndex.put(movedId, i);
        }

        ids[last] = 0L;
        xs[last] = 0.0;
        ys[last] = 0.0;
        vxs[last] = 0.0;
        vys[last] = 0.0;
        size--;
        return true;
    }

    public void advance(double dt) {
        requireFinite(dt, "dt");
        if (dt < 0) {
            throw new IllegalArgumentException("dt must be >= 0");
        }

        for (int i = 0; i < size; i++) {
            xs[i] += vxs[i] * dt;
            ys[i] += vys[i] * dt;
        }
    }

    public void assertConsistent() {
        if (idToIndex.size() != size) {
            throw new IllegalStateException("Element count mismatch");
        }

        for (int i = 0; i < size; i++) {
            Integer mapped = idToIndex.get(ids[i]);
            if (mapped == null || mapped != i) {
                throw new IllegalStateException(
                        "Invalid mapping at slot " + i
                );
            }
        }
    }

    public static void main(String[] args) {
        DenseParticles store = new DenseParticles();

        store.add(101, 1, 2, 0.5, 0.0);
        store.add(205, 5, 3, 0.0, 0.5);
        store.add(307, 2, 4, 1.0, 0.0);
        store.add(409, 8, 9, 0.0, 1.0);

        System.out.println(store.get(307).orElseThrow().x()); // 2.0

        store.remove(205); // 409 moves from slot 3 to slot 1.
        store.assertConsistent();

        System.out.println(store.contains(205)); // false
        System.out.println(store.contains(409)); // true
        System.out.println(store.size()); // 3

        store.advance(2.0);
        System.out.println(store.get(307).orElseThrow().x()); // 4.0
    }
}
~~~

### 5.1. Contracts and Ownership in the Example

**Positive IDs** are merely an example convention. Another system may allow ID 0, UUIDs, or strings. The core requirement is that every insert, lookup, and delete path agrees on ID semantics and uniqueness.

`get` returns a record holding primitives, so the returned snapshot never changes when internal arrays are later updated. No method exposes `xs`, `ys`, or `idToIndex` directly, preventing callers from breaking invariants.

`advance` intentionally mutates **store-owned** arrays for efficient computation; this is bounded mutation inside a processing scope, not arbitrary shared mutable state. It also demonstrates that DOP does not require copying on every single operation.

### 5.2. Limitations of the Illustrative Program

`advance` validates finite inputs, yet multiplying/adding very large numbers **can still produce `Infinity`**. If the contract requires post-step state to remain finite, compute into a temporary buffer, validate all results before committing, or design rollback on failure. Throwing mid-loop can leave the dataset partially updated.

`ensureCapacity` prepares all new arrays before assigning fields, reducing the chance of one column resizing while others do not. In production, severe errors like out-of-memory still require operational policies; this is not a full transactional mechanism.

The `DenseParticles` store is **not thread-safe**: multiple threads must not concurrently call `add`, `remove`, `get`, and `advance` without store-wide synchronization.

## 6. Adding Data: Do Not Overwrite Existing IDs

The flow for adding an entity typically goes:

~~~text
validate ID and values
       |
       v
verify ID does not already exist
       |
       v
ensure all arrays have capacity
       |
       v
index = size
       |
       v
write every column at index
       |
       v
idToIndex[id] = index
       |
       v
size++
~~~

Calling `idToIndex.put(id, newIndex)` when the ID already exists without handling the old entry leaves the map pointing at the new slot while the old slot remains in the active region. Map and arrays fall out of sync: two slots hold the same ID, or one slot has no mapping.

An API can **reject duplicate IDs**, **upsert** fields of the existing entity, or **allocate a new ID**. Whichever rule you pick must be explicit. Never let `Map.put` returning an old value silently dictate business policy.

### 6.1. Cost of Expanding Capacity

When dense arrays fill up, the program typically allocates larger arrays and copies contents. With exponential capacity growth, the **amortized** append cost can be near `O(1)`, yet any single expansion still takes `O(n)` copy time.

In multi-column structures, all arrays must grow consistently. For very large datasets, chunked arrays, partitions, or fixed-size blocks can avoid copying one huge contiguous block.

## 7. Fast Deletion with Swap-Remove

Suppose we have:

~~~text
index       0    1    2    3
ids       [101, 205, 307, 409]
map        101:0, 205:1, 307:2, 409:3
size = 4
~~~

To remove `205` at slot `1` while keeping the active region dense, **move the last entity into the vacated slot**:

~~~text
Step 1: remove map[205]
Step 2: movedId = ids[3] = 409
Step 3: copy ID and ALL columns at slot 3 to slot 1
Step 4: map[409] = 1
Step 5: size = 3

Result:
index       0    1    2
ids       [101, 409, 307]
map        101:0, 409:1, 307:2
~~~

Expected cost is near **O(1)** when the column count is fixed and hash-map access is expected constant time.

The trade-off is that **iteration order changes**. Entity `409` keeps its ID yet moves from slot `3` to slot `1`. Any holder caching index `3` for `409` now holds a stale position.

### 7.1. Deleting the Last Element Differs from Deleting a Middle Element

If `removedIndex == size - 1`, simply remove the ID from the map, clear the trailing slot if desired, and decrement `size`. Never "move" the deleted entity itself and re-insert it into the map.

That is why the Java code checks:

~~~java
if (i != last) {
    // Move the last element and update idToIndex[movedId].
}
~~~

### 7.2. When Order Must Be Preserved, Swap-Remove Does Not Fit

If a contract states "iteration order matches insertion order," deleting `205` via swap-remove breaks the contract. Alternatives:

| Strategy | Typical removal cost | Order / slots | Trade-off |
| --- | --- | --- | --- |
| **Swap-remove** | Expected near `O(1)` | Order changes | Must fix mapping of moved entity |
| **Shift-remove** | `O(n)` worst case | Preserves relative order | Must fix map entries for many shifted entities |
| **Tombstone + free list** | Can be near `O(1)` | Few moves of live entities | Leaves holes, complicates scans |
| **Stable slot + dense indirection** | Implementation-dependent | More stable handle | Extra indirection and memory |

Choose the structure according to ordering and reference-lifetime constraints **before** optimizing deletion speed.

## 8. Stale Index: Yesterday's Valid Index May Be Wrong Today

Example:

~~~text
cachedIndexOf409 = 3
remove(205)          // 409 moves to index 1
xs[cachedIndexOf409] // NO longer points to 409
~~~

A **stale index** is an index that used to be correct but no longer refers to the intended entity after a layout change. Because it may still fall within array bounds, the bug need not throw an exception; the software can silently read the wrong entity.

Mitigations:

- **Prefer storing IDs across boundaries that can mutate layout**, looking up in the map whenever needed.
- Restrict raw slots to a single compute phase during which the store neither adds, removes, nor sorts.
- Use a **layoutVersion** to detect structural changes and force re-lookup.
- If stable references are required, use an indirection slot table or generational handles.
- Under multiple threads, synchronize the entire "check index → read array" sequence; a one-off re-lookup does not prevent races.

### 8.1. Layout Version

Increment `layoutVersion` on every add, remove, compaction, or sort. Cached positions store:

~~~text
CachedPosition(id=409, slot=3, layoutVersion=12)
~~~

If the store is now at `layoutVersion=13`, the cache entry must be invalidated and re-queried. This coarse check invalidates caches even when only one unrelated element moved, yet it is simple and easy to test.

**Important:** a version check is not a synchronization lock. If one thread checks the version and another deletes an element before the first thread reads the array, a misread can still happen. Proper ownership or synchronization is required.

## 9. Generational Handles and Slot Reuse

A system needing identifiers for **allocation slots that stay more stable than dense indexes** can use handles made of:

~~~text
Handle = (stableSlot, generation)
~~~

When slot `5` holds entity A at generation `7`:

~~~text
handleA = (5, 7)
~~~

Delete A, increment the slot's generation, and reuse the slot for B:

~~~text
handleB = (5, 8)
~~~

If code retains `handleA` and looks it up, `generation[5] == 7` fails. This prevents mistaking a new entity for an old one merely because the slot number matches—a form of **ABA problem** prevention.

### 9.1. Do Not Mix Stable Handles with Dense Slots

With swap-remove, deleting an entity moves **the last entity into the vacated slot**. If handles held only dense slots without an update rule, the moved entity's handle would break too.

A common design uses **two levels of mapping**:

~~~text
Handle(stableSlot, generation)
            |
            v
slotToDense[stableSlot] -----> denseIndex
                                    |
                                    v
                            SoA columns at denseIndex
~~~

`denseIndex` may shift during compaction; `stableSlot` and `generation` remain internal lifecycle identifiers. When an entity moves to a new dense index, update `slotToDense` accordingly.

The cost is an extra indirection per lookup plus free-list/generation management. Generations can overflow if reused excessively, so production implementations must define counter-exhaustion handling.

**Business IDs and internal handles need not be the same.** An ID like `courseId="C01"` can be managed under its own rules, independent of memory slot counts.

## 10. Sparse Set: Sparse Array Leading to Dense Data

When IDs are non-negative integers within **a reasonably bounded domain**, a hash map can be replaced by an array `sparseIndex[id]` pointing to the dense index.

~~~text
denseIds      = [2, 7, 5]
denseData     = [A, B, C]
size          = 3

sparseIndex[2] = 0
sparseIndex[7] = 1
sparseIndex[5] = 2
absent ID      = -1
~~~

Look up ID `7`:

~~~text
i = sparseIndex[7]    // 1
denseIds[i] == 7      // true
=> denseData[1] = B
~~~

A safe presence check even if a sparse entry holds stale data:

~~~text
id >= 0
AND id < sparseIndex.length
AND i = sparseIndex[id] satisfies 0 <= i < size
AND denseIds[i] == id
~~~

Cross-checking `denseIds[i] == id` prevents using a stale index if a dense slot was reused for a different ID.

### 10.1. Simple Sparse Index Example

~~~java
import java.util.Arrays;

final class SparseIndex {
    private final int[] indexById;
    private final int[] denseIds;
    private int size;

    SparseIndex(int maxIdInclusive) {
        if (maxIdInclusive < 0
                || maxIdInclusive == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid ID domain");
        }

        indexById = new int[maxIdInclusive + 1];
        Arrays.fill(indexById, -1);
        denseIds = new int[maxIdInclusive + 1];
    }

    boolean contains(int id) {
        if (id < 0 || id >= indexById.length) return false;
        int index = indexById[id];
        return index >= 0 && index < size && denseIds[index] == id;
    }

    boolean add(int id) {
        if (id < 0 || id >= indexById.length) {
            throw new IllegalArgumentException("ID out of range");
        }
        if (contains(id)) return false;

        denseIds[size] = id;
        indexById[id] = size;
        size++;
        return true;
    }

    boolean remove(int id) {
        if (!contains(id)) return false;

        int index = indexById[id];
        int last = size - 1;
        int movedId = denseIds[last];

        denseIds[index] = movedId;
        indexById[movedId] = index;

        indexById[id] = -1;
        size--;
        return true;
    }
}
~~~

This models **the ID-set index**, not yet a store holding component columns. To store `Position`/`Velocity`, deletion must move the corresponding columns alongside `denseIds`.

Memory for `indexById` and `denseIds` in this example scales with **the entire ID domain**, not the active element count. Hence it fits only small or reasonably bounded domains.

### 10.2. When to Choose a Sparse Set vs. a Hash Map?

| Characteristic | Sparse array/set | `ID → index` hash map |
| --- | --- | --- |
| ID domain | Bounded, relatively small integers | Sparse, huge integers, UUIDs, or strings |
| Lookup | Direct array access | Hash lookup, low expected cost |
| Index memory | Scales with **max supported ID** | Scales with stored ID count plus overhead |
| Adding ID past domain | Must resize or reject | Can add while resources permit |
| Active iteration | Iterate dense array | Iterate accompanying dense array |
| ID reuse | Needs clear policy | Also needs clear policy |
| Update after swap-remove | Update `sparse[movedId]` | Update `map[movedId]` |

Suppose there are 20,000 entities with IDs reaching billions: allocating an array sized by `maxId` is usually impractical. Conversely, with dense IDs in the hundreds of thousands and heavy querying, a sparse set can cut overhead vs. a hash map. This is a **performance hypothesis to measure**, not a universal law.

## 11. ECS: Components of the Same Entity Can Live in Different Slots

In **Entity–Component–System (ECS)**, each component type may have its own dense store:

~~~text
Position store:
  denseEntityIds = [101, 205, 307]
  Position slots = [  0,   1,   2]

Velocity store:
  denseEntityIds = [205, 307]
  Velocity slots = [  0,   1]

Health store:
  denseEntityIds = [101, 307, 409]
  Health slots   = [  0,   1,   2]
~~~

Entity `307` may sit at:

~~~text
positionIndex[307] = 2
velocityIndex[307] = 1
healthIndex[307]   = 1
~~~

**Never read `velocity[2]` merely because `position[2]` belongs to entity 307.** The two stores have independent indexes. To process entities having both Position and Velocity, the system must join by entity ID or use an archetype/chunk layout placing required components together.

### 11.1. Iterating the Smaller Component Set

A system updating Position with Velocity can:

~~~text
for entityId in denseEntityIds of the smaller store:
    if entityId exists in the other store:
        p = positionIndex[entityId]
        v = velocityIndex[entityId]
        positionX[p] += velocityX[v] * dt
        positionY[p] += velocityY[v] * dt
~~~

This is an **intersection of two entity ID sets**. When each store has a map or sparse index, presence checks can be fast; when many systems intersect the same component groups every frame, archetypes/chunks can reduce lookups and improve locality.

However, archetypes incur the cost of moving entities between groups when adding/removing components. Consider whether entities more frequently change **component values** or **component presence**.

## 12. AoS, SoA, and Memory Locality

**Array of Structures (AoS)** groups the fields of each entity together:

~~~text
Particle 101 = (x=1, y=2, vx=0.5, vy=0.0)
Particle 205 = (x=5, y=3, vx=0.0, vy=0.5)
Particle 307 = (x=2, y=4, vx=1.0, vy=0.0)
~~~

**Structure of Arrays (SoA)** groups the same field across entities:

~~~text
ids = [101, 205, 307]
xs  = [1.0, 5.0, 2.0]
ys  = [2.0, 3.0, 4.0]
vxs = [0.5, 0.0, 1.0]
vys = [0.0, 0.5, 0.0]
~~~

In Java, `List<ParticleRecord>` does not guarantee record primitives are laid out contiguously like an array of C structs. Using `double[]` creates true primitive columns; exact placement and alignment remain managed by the JVM.

| Access pattern | Potentially suitable representation |
| --- | --- |
| Read an entire entity | Readable record / AoS |
| Compute a few columns for millions of entities | SoA may be advantageous |
| Look up entity by ID | ID-to-index map or sparse index |
| Scan all active entities | Dense array / list |
| Multi-component intersection queries | Per-component index or archetype |
| Return API output | Explicitly typed record/snapshot without leaking mutable arrays |

`idToIndex.get(id)` can involve relatively random hash-table accesses; thus even when numeric arrays are densely stored, **continuous random lookups by ID can still hurt locality**. When the task permits, batching target IDs, resolving them to indexes, and processing in slot order can improve cache behavior, though grouping/sorting costs must also be measured.

## 13. Batch Processing and SIMD

A bulk update step need not consult a map:

~~~java
for (int i = 0; i < size; i++) {
    xs[i] += vxs[i] * dt;
    ys[i] += vys[i] * dt;
}
~~~

This loop visits `size` valid slots. When operations are uniform across primitive arrays, the compiler/JIT **may** leverage vectorization or **SIMD** (*Single Instruction, Multiple Data*) instructions under suitable conditions.

However, there is no guarantee a loop over arrays, records, or hash maps will auto-vectorize. Constraints such as evaluation order, conditional branches, indirect access, overflow detection, or loop-carried dependencies can inhibit optimization.

**Performance evaluation should separate at least:**

- ID → slot lookup cost.
- Insert/delete and index-update cost.
- Batch scan cost across representations.
- Allocation/GC cost and live memory.
- Conversion cost from API/AoS data to SoA.
- Synchronization/snapshot cost under multiple threads.
- End-to-end pipeline latency, not just the time of one addition loop.

Optimizing in DOP means **choosing a representation suited to frequent operations**, not reflexively applying every low-level trick.

## 14. Consistency Under Concurrent Access

The `DenseParticles` store in Section 5 contains mutable arrays and a `HashMap`. A reader thread could observe a new index before all data columns finish updating if another thread is deleting or moving an entity.

Valid strategies include:

**Single writer owns the store.** Other callers send commands or read snapshots at defined boundaries; they never mutate the arrays directly.

**Lock covering both map and arrays.** When using locks, guard the entire consistency-critical sequence, not merely `HashMap.get`.

**Immutable snapshots.** After batch processing, publish a stable read view. A snapshot holding references to arrays that keep mutating **is not an immutable snapshot**; copy or tightly manage buffer lifecycles.

**Version/generation.** Detects stale cached slots; the check itself provides no atomicity if a writer can interleave.

### 14.1. Write Ordering and Errors Across Multi-Column Updates

An add/remove may touch `ids[]`, `xs[]`, `ys[]`, `vxs[]`, `vys[]`, the map, and `size`. Failing midway can break invariants.

Therefore validate inputs and prepare capacity before publishing, confine writes to one owner, and define rollback or commit behavior when steps can fail. For workloads demanding strong atomicity, build the next state in a separate workspace before swapping the public reference.

**Do not mistake a map for a transaction mechanism.** A map is only an index structure; update protocols and ownership protect correctness.

## 15. Common Design Mistakes

**1. Using large IDs directly as array indexes.** Huge sparse memory waste or out-of-bounds access. Consider a map or sparse index based on ID domain.

**2. Swap-removing while forgetting to update the moved entity's map entry.** ID lookups return the old slot. Update both dense data and reverse mapping.

**3. Moving only one column.** `x[i]` and `y[i]` can end up belonging to two different entities. Encapsulate moving all columns in one operation.

**4. Caching slots long-term outside the store.** Slots can move after add/remove/compaction. Prefer IDs or lifecycle-checked handles.

**5. Allowing duplicate IDs without a policy.** `Map.put` overwrites the mapping, leaving an orphaned slot in the active region. Enforce uniqueness or choose an explicit multimap model.

**6. Assuming Position's slot equals Velocity's slot in ECS.** Two component stores have independent orderings. Join by ID or use an appropriate archetype layout.

**7. Using a sparse array over an overly wide ID domain.** Memory scales with max ID, not active entity count.

**8. Assuming `HashMap` is thread-safe.** Even a thread-safe map does not synchronize multiple columns together. Guard the whole logical update unit.

**9. Confusing layout index with memory address.** A slot is a logical position, not a stable pointer to persist or send over the network.

**10. Optimizing for batching without measuring index build/conversion cost.** Data transformation and missing-ID handling can outweigh scan savings.

## 16. Practice Exercises

### 16.1. Exercise 1 — Moving Slots with Swap-Remove

Given state:

~~~text
ids = [11, 22, 33, 44, 55]
map = {11:0, 22:1, 33:2, 44:3, 55:4}
size = 5
~~~

Perform:

1. Remove `22` using swap-remove.
2. Remove `11` using swap-remove.
3. Add `66` at the end.
4. Look up the indexes of `44` and `66`.
5. Name a previously cached index that is no longer valid.

**Hint:**

~~~text
After removing 22: [11, 55, 33, 44]
map: {11:0, 55:1, 33:2, 44:3}

After removing 11: [44, 55, 33]
map: {44:0, 55:1, 33:2}

After adding 66: [44, 55, 33, 66]
map: {44:0, 55:1, 33:2, 66:3}
~~~

So `44` now has slot `0` and `66` has slot `3`. A prior cache holding `slot=3` for `44` would mistakenly point to `66`.

### 16.2. Exercise 2 — Map or Sparse Set?

Two datasets:

~~~text
A: IDs in range 0..999_999, with 800_000 active entities
B: IDs scattered from 1 to 2_000_000_000, with 20_000 active entities
~~~

Compare index memory, lookup cost, domain extensibility, and active-entity scan complexity. Propose preliminary choices and design a validation benchmark.

**Hint:** A can fit a sparse array if RAM budget suffices; B generally fits a hash map better. Both also depend on element size, query frequency, deletion rate, and ordering needs.

### 16.3. Exercise 3 — ECS Query

~~~text
Position IDs: [101, 205, 307]
Velocity IDs: [205, 307]
Health IDs:   [101, 307, 409]
~~~

Determine:

- Which entities have both Position and Velocity?
- Which entities have both Position and Health?
- Why can't you read `velocity[2]` to process `position[2]` for `307`?
- When removing `205`'s Velocity via swap-remove, what does `307`'s Velocity index become?
- Which store should be iterated first when querying Position ∩ Velocity, and why?

**Hint:** Position ∩ Velocity is `205` and `307`; Position ∩ Health is `101` and `307`. Velocity of `307` starts at slot `1` and shifts to slot `0` after `205` is deleted. Typically iterate the smaller set and probe the other.

### 16.4. Exercise 4 — Invariant Testing

Write tests for `DenseParticles`:

1. Add a valid ID and look up the exact data.
2. Add a duplicate ID; verify `size` is unchanged and old data is not overwritten.
3. Remove a non-existent ID; confirm `false` is returned and other data is untouched.
4. Remove the first, middle, and last elements; call `assertConsistent()` after each operation.
5. Add after removal and verify the new slot does not overwrite any live entity.
6. Save a `Particle` snapshot, call `advance`, and confirm the old snapshot retains its captured values.
7. Test `NaN`, `Infinity`, negative `dt`, and non-positive IDs.
8. Add beyond initial capacity and verify all columns remain aligned.

Try extending with *property-based testing*: generate random operation sequences, maintain a simple `Map<Long, Particle>` reference model, and compare **the ID set and per-ID data**, not slot indexes since slots can change.

## 17. Self-Check Questions

1. How do logical identifier, index, and memory address differ?
2. Which bidirectional invariant keeps `idToIndex` and `ids[]` synchronized?
3. Why does `data[id]` fail to fit very large, sparse IDs?
4. When adding a duplicate ID, what bug can a bare `Map.put` cause?
5. How do swap-remove and shift-remove differ in ordering and complexity?
6. Why must deleting the last element not re-insert that ID into the map?
7. What is a stale index, and why does a version check not automatically synchronize multiple threads?
8. What does a handle composed of stable slot and generation help detect?
9. When using swap-remove, why must the moved entity's handle also be accounted for?
10. How does a sparse set differ from a hash map in ID domain and memory?
11. In ECS, do components of the same entity always sit at the same slot?
12. When does a `for i in 0..size` loop benefit from locality?
13. Why can returning an internal mutable array break the data contract?
14. Which metrics should be measured before choosing SoA and ID-to-index mapping?

## 18. Summary

**Logical IDs** represent entities; **indexes** represent current data positions. An **ID → index** mapping lets APIs retain stable keys while internal processing runs over dense arrays.

The value of this technique comes with the responsibility of preserving invariants: insertions, deletions, compactions, and moves must update **the map, IDs, data columns, and element count** consistently. Swap-remove enables fast deletion while changing slots. Sparse sets support direct lookup when the ID domain fits; stable slots and generations detect stale references. In ECS, each component store may have its own order, so joining components still relies on entity IDs or an equivalent layout.

In the spirit of **Data Oriented Programming**, separate identity contracts from layout details, confine mutation to one clear owner, publish stable snapshots when sharing is needed, and select hash maps, sparse sets, AoS, SoA, batching, or SIMD based on **access patterns and real performance measurements**.
