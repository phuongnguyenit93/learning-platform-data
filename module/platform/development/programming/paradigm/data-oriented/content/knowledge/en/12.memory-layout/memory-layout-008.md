# Synchronizing Indices Across Arrays on Add, Remove, or Sort

In **Data Oriented Programming (DOP)**, data can be stored as **Structure of Arrays (SoA)**: each attribute sits in its own array. For example, an entity store has columns `ids[]`, `xs[]`, `ys[]`, `vxs[]`, `vys[]`, and `scores[]`. This storage works well when systems scan a subset of columns with sequential loops instead of loading whole records for each step.

Yet SoA carries an essential contract: **all values at the same index must belong to the same logical entity**. Sorting only `scores[]`, forgetting to move `xs[]` on removal, or mis-updating the ID map after compaction can silently assign one entity's coordinates to another entity's ID. Such bugs can linger for a long time because every array remains the same length and holds type-valid numbers.

This lesson belongs to the **Memory Layout** chapter. You will learn how to synchronize columns across **append, swap-remove, shift-remove, sort, and compact**, apply one shared permutation, keep IDs stable across position changes, verify consistency, and choose layouts based on real performance. Examples use Java 17; the principles apply equally to C++, Rust, ECS architectures, and batch processors.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **logical identifier**, **positional index**, **logical record**, and **memory address**.
2. State invariants for synchronization across arrays in an SoA store.
3. Append a new row so all columns receive data at the same index.
4. Remove using **swap-remove** or **shift-remove**, properly updating the ID → position mapping.
5. Sort using **a single shared permutation**, never sorting individual columns independently.
6. Distinguish `newToOld` and `oldToNew` permutations, understand gather/scatter, and refresh indexes.
7. Recognize when cached slots become stale and require snapshots, versioning, or synchronization.
8. Design ID-based tests, measure layout-maintenance costs, and evaluate AoS/SoA, ECS, and batch/SIMD benefits.

## 2. One Logical Row, Multiple Physical Columns

Suppose a store holds four particles:

| Slot | ID | X | Y | Score |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 101 | 1.0 | 2.0 | 78 |
| 1 | 205 | 5.0 | 3.0 | 40 |
| 2 | 307 | 2.0 | 4.0 | 95 |
| 3 | 409 | 8.0 | 9.0 | 60 |

SoA representation:

~~~text
slot       0     1     2     3
ids      [101,  205,  307,  409]
xs       [1.0,  5.0,  2.0,  8.0]
ys       [2.0,  3.0,  4.0,  9.0]
scores   [ 78,   40,   95,   60]
~~~

Row at slot `2` is:

~~~text
Particle(id=307, x=2.0, y=4.0, score=95)
~~~

We can describe the logical row:

~~~text
Row(i) = (ids[i], xs[i], ys[i], scores[i], ...)
~~~

The contract is that components of `Row(i)` always belong to **one entity**, not independent values happening to share an index.

### 2.1. Distinguishing IDs and Array Positions

- A **logical ID** like `307` identifies an entity in the domain.
- A **slot** like `2` is the current position inside a store.
- A **memory address** is decided by the runtime/allocator; it is neither the ID nor the slot.

After sorting, `307` may move from slot `2` to slot `3` while keeping its ID and attributes. Hence long-lived APIs should exchange **IDs**, never treating slots as permanent references.

For ID lookups, the store can maintain:

~~~text
idToIndex:
  101 -> 0
  205 -> 1
  307 -> 2
  409 -> 3
~~~

Diagram:

~~~mermaid
flowchart LR
    A["Entity ID 307"] --> B["idToIndex[307] = 2"]
    B --> C["ids[2] = 307"]
    C --> D["xs[2], ys[2], scores[2]"]
~~~

## 3. Invariants That Must Hold Before and After Every Operation

Assume all columns have capacity `capacity` and the active range is `[0,size)`.

Minimum conditions:

1. `0 <= size <= capacity`; all arrays have enough room for `[0,size)`.
2. Every active slot is **a complete record** per schema, with no column shifted independently.
3. No duplicate IDs in `ids[0..size)` when the contract states each ID identifies one row.
4. For every active `i`: `idToIndex.get(ids[i]) == i`.
5. For every `id → i` entry in the map: `0 <= i < size` and `ids[i] == id`.
6. `idToIndex.size() == size` when each entity has exactly one ID.
7. Values in every column satisfy type and domain invariants, such as finite scores and coordinates.

In equation form:

~~~text
idToIndex[ids[i]] = i                 for every active slot
ids[idToIndex[id]] = id               for every ID in the map
~~~

**Equal array lengths are not enough.** If `ids[]` keeps old order while `scores[]` is sorted, all arrays may still have length 4 while data is corrupted.

### 3.1. Classic Mistake: Sorting Only the Score Column

~~~text
Before:
ids      = [101, 205, 307]
scores   = [ 78,  40,  95]

Sorting scores alone:
ids      = [101, 205, 307]
scores   = [ 40,  78,  95]
~~~

Now the system thinks entity `101` has score `40`, even though previously it was `78`. This is not merely a display order change; it **alters the relationship between ID and data**.

## 4. Operations That Affect Layout

| Operation | Positions That Can Change | Synchronization Duty |
| --- | --- | --- |
| Append | One new trailing slot | Write all columns, map ID → slot, increment size |
| Swap-remove | Deleted slot and last slot | Move entire last row, update map |
| Shift-remove | Trailing slots | Shift all columns, update affected map entries |
| Sort/reorder | Potentially all slots | Use the same permutation for every column |
| Compact | All surviving elements may pack | Use the same source row list, rebuild index |
| Update `x[i]` only | Slot unchanged | No map update needed; must target right ID |

Distinguish **row alignment** from **sortedness**. Updating one entity's score after sorting can break sorted order, yet columns remain aligned because the new attribute still belongs to the right ID.

## 5. Appending Elements: Same Slot Across All Arrays

Suppose `size=3` and we need to add entity `502`:

~~~text
Before:
slot     0    1    2    3
ids    [101, 205, 307, _]
xs     [1.0, 5.0, 2.0, _]
scores [ 78,  40,  95, _]

Append 502 at slot=3:
ids    [101, 205, 307, 502]
xs     [1.0, 5.0, 2.0, 7.0]
scores [ 78,  40,  95,  60]
size=4
idToIndex[502]=3
~~~

Steps:

1. Validate input data, ID rules, and uniqueness.
2. Ensure **all columns** have sufficient capacity.
3. Take `index = size`.
4. Write all fields at `index`.
5. Update map `idToIndex[id] = index`.
6. Publish `size + 1` within the proper ownership boundary.

If `size` is incremented before all columns are ready and a concurrent reader exists, the reader can observe a **half-written** new row.

Adding an already-existing ID needs an explicit policy: **reject**, **update existing row (upsert)**, or **assign a new ID**. Never blindly overwrite the map entry for a new slot while leaving the old slot with the same ID unreachable from the map.

## 6. Deleting via Swap-Remove: Keeping Data Dense

Before removal:

~~~text
slot      0    1    2    3
ids     [101, 205, 307, 409]
xs      [1.0, 5.0, 2.0, 8.0]
scores  [ 78,  40,  95,  60]
map     101:0,205:1,307:2,409:3
~~~

Delete `205` at slot `1`. Instead of shifting every subsequent row, move the **last row** `409` from slot `3` into slot `1`:

~~~text
slot      0    1    2
ids     [101, 409, 307]
xs      [1.0, 8.0, 2.0]
scores  [ 78,  60,  95]
map     101:0,409:1,307:2
~~~

Procedure:

1. Look up position to remove via the map.
2. Remove the deleted ID's mapping.
3. If this is **not** the last slot, copy **all columns** from the last slot to the deleted slot.
4. Update the map for the moved last entity.
5. Decrement size and clear the trailing slot if needed.

With a fixed column count, expected constant-time hash lookup/put, and no capacity shrinking, swap-remove typically has expected `O(1)` cost. **Trade-off:** it does not preserve row order.

### 6.1. Deleting the Last Element Itself

If `removeIndex == lastIndex`, do not re-insert the removed entity's map entry. Simply delete its mapping, clear leftover data if desired, and decrement size.

~~~java
if (removeIndex != lastIndex) {
    // copy all columns from lastIndex to removeIndex
    // update map for movedId
}
~~~

Omitting this guard risks accidentally putting the deleted ID back into the map.

### 6.2. Forgetting One Column Corrupts the Row

When adding `temperature[]` to a model that previously had only `x/y/velocity`, swap-remove must also move `temperature[last]` to `temperature[removeIndex]`. Otherwise all `ID → slot` checks can pass while temperature belongs to the wrong entity.

This is why layout mutations should live inside **one owning module** with ID-level tests, rather than letting multiple systems edit individual arrays directly.

## 7. Deleting via Shift-Remove: Preserving Order

When record order is a domain requirement, delete by shifting:

~~~text
Before:
ids     [101, 205, 307, 409]
scores  [ 78,  40,  95,  60]

Delete 205, shift left:
ids     [101, 307, 409]
scores  [ 78,  95,  60]
~~~

Shift **every column** across the exact same range, then update the map for every shifted entity:

~~~text
idToIndex[307] = 1
idToIndex[409] = 2
~~~

In Java, you can use `System.arraycopy`:

~~~java
int count = size - removeIndex - 1;

System.arraycopy(ids, removeIndex + 1, ids, removeIndex, count);
System.arraycopy(xs, removeIndex + 1, xs, removeIndex, count);
System.arraycopy(ys, removeIndex + 1, ys, removeIndex, count);
// Same for every remaining column.
~~~

`System.arraycopy` handles overlapping regions in the same array per contract. Yet if start, destination, or length parameters differ across columns, row alignment breaks.

| Strategy | Typical Deletion Complexity | Ordering |
| --- | --- | --- |
| Swap-remove | Expected near `O(1)` | Not preserved |
| Shift-remove | `O(n)` worst case | Relative order preserved |
| Tombstone/free list | Can be near `O(1)` | Other slots rarely moved |
| Periodic compaction | `O(n)` per compaction | Depends on selection and order rules |

DOP encourages choosing a strategy **that fits the contract first**, then measuring speed on the specific workload.

## 8. Sorting: One Single Permutation for Every Column

Sorting changes the positions of many rows, so we must determine **one row order** and apply it consistently.

Initial data:

~~~text
oldIndex:    0     1     2     3
ids:       [101,  205,  307,  409]
scores:    [ 78,   40,   95,   60]
xs:        [1.0,  5.0,  2.0,  8.0]
~~~

Sorting ascending by score takes old rows in order `1, 3, 0, 2`:

~~~text
newIndex:       0   1   2   3
orderNewToOld:  1   3   0   2
~~~

Using the same `orderNewToOld` array:

~~~text
new.ids[i]    = old.ids[orderNewToOld[i]]
new.scores[i] = old.scores[orderNewToOld[i]]
new.xs[i]     = old.xs[orderNewToOld[i]]
new.ys[i]     = old.ys[orderNewToOld[i]]
~~~

Result:

~~~text
newIndex:    0     1     2     3
ids:       [205,  409,  101,  307]
scores:    [ 40,   60,   78,   95]
xs:        [5.0,  8.0,  1.0,  2.0]
~~~

Rows remain intact: `205` still stays paired with score `40` and x `5.0`. Only **positions** changed.

### 8.1. Gather: New Index → Old Index

Where `orderNewToOld[i]` gives the old position moved to new position `i`:

~~~text
for i = 0..n-1:
    source = orderNewToOld[i]
    newColumn[i] = oldColumn[source]
~~~

Destination writes sequentially; this is simple and easy to test. It requires new buffers or aliasing handling so source values are not overwritten before being read.

### 8.2. Scatter: Old Index → New Index

The inverse permutation `oldToNew[j]` gives the new slot of old row `j`:

~~~text
orderNewToOld = [1, 3, 0, 2]
oldToNew      = [2, 0, 3, 1]
~~~

Scatter formula:

~~~text
for j = 0..n-1:
    destination = oldToNew[j]
    newColumn[destination] = oldColumn[j]
~~~

Inverse identity:

~~~text
oldToNew[orderNewToOld[i]] == i
~~~

**Never confuse the two mapping directions.** On self-inverse permutations, using the wrong direction can accidentally produce the same result; test with permutations that are not involutions.

### 8.3. The Permutation Must Be Valid

For `n` rows, a valid permutation must have `n` elements, each in `[0,n)`, with every old index appearing exactly once.

~~~text
Wrong: [1, 1, 0]  // old row 1 used twice; row 2 vanishes
Right: [2, 1, 0]
~~~

If sorting indexes can arrive externally or across multiple steps, validate uniqueness and bounds to prevent dropping or duplicating rows.

## 9. Stable Sort and Handling Equal Keys

Two entities can have equal scores. If sorting only by score, their relative order can depend on input order or algorithm.

**Stable sort** preserves the relative order of elements considered equal by the comparator. Yet if reports must be independent of input order, use a **deterministic tie-breaker key**, such as:

~~~text
sortKey = (score ascending, id ascending)
~~~

When scores match, ID breaks the tie. With unique IDs, no two distinct entities share the full key `(score,id)`.

Java example using `Integer[]` holding **old positions**, without sorting columns directly:

~~~java
Integer[] order = new Integer[size];
for (int i = 0; i < size; i++) {
    order[i] = i;
}

Arrays.sort(order, (a, b) -> {
    int byScore = Double.compare(scores[a], scores[b]);
    return byScore != 0
            ? byScore
            : Long.compare(ids[a], ids[b]);
});
~~~

After sorting `order`, gather all columns using the same old indexes. Note that `Arrays.sort(Object[], Comparator)` is stable for object arrays in Java, while including a unique ID tie-breaker encodes determinism directly in the comparator.

## 10. Java 17: Complete Program Synchronizing Columns

The following example manages:

- `ids[]`: logical IDs;
- `xs[]`, `ys[]`: coordinates;
- `vxs[]`, `vys[]`: velocities;
- `scores[]`: sort key;
- `idToIndex`: current position by ID.

The store is designed as **single-threaded**, with mutable arrays belonging to one owner. Reading `Particle` returns a record of primitives without leaking internal arrays.

Save as `AlignedColumnsDemo.java` and run on Java 17 or later.

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

public final class AlignedColumnsDemo {
    private long[] ids = new long[4];
    private double[] xs = new double[4];
    private double[] ys = new double[4];
    private double[] vxs = new double[4];
    private double[] vys = new double[4];
    private double[] scores = new double[4];

    private Map<Long, Integer> idToIndex = new HashMap<>();
    private int size;

    public record Particle(
            long id, double x, double y,
            double vx, double vy, double score
    ) {}

    public int size() {
        return size;
    }

    private static void finite(double value, String field) {
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException(
                    field + " is not finite"
            );
        }
    }

    private void ensureCapacity(int required) {
        if (required <= ids.length) return;

        int capacity = Math.max(
                required, Math.multiplyExact(ids.length, 2)
        );

        long[] newIds = Arrays.copyOf(ids, capacity);
        double[] newXs = Arrays.copyOf(xs, capacity);
        double[] newYs = Arrays.copyOf(ys, capacity);
        double[] newVxs = Arrays.copyOf(vxs, capacity);
        double[] newVys = Arrays.copyOf(vys, capacity);
        double[] newScores = Arrays.copyOf(scores, capacity);

        ids = newIds;
        xs = newXs;
        ys = newYs;
        vxs = newVxs;
        vys = newVys;
        scores = newScores;
    }

    public boolean add(
            long id, double x, double y,
            double vx, double vy, double score
    ) {
        if (id <= 0) {
            throw new IllegalArgumentException("ID must be positive");
        }
        finite(x, "x");
        finite(y, "y");
        finite(vx, "vx");
        finite(vy, "vy");
        finite(score, "score");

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
        scores[i] = score;

        idToIndex.put(id, i);
        size++;
        return true;
    }

    public Optional<Particle> get(long id) {
        Integer slot = idToIndex.get(id);
        if (slot == null) return Optional.empty();

        int i = slot;
        return Optional.of(new Particle(
                ids[i], xs[i], ys[i],
                vxs[i], vys[i], scores[i]
        ));
    }

    private void copyRow(int from, int to) {
        ids[to] = ids[from];
        xs[to] = xs[from];
        ys[to] = ys[from];
        vxs[to] = vxs[from];
        vys[to] = vys[from];
        scores[to] = scores[from];
    }

    private void clearRow(int i) {
        ids[i] = 0L;
        xs[i] = 0.0;
        ys[i] = 0.0;
        vxs[i] = 0.0;
        vys[i] = 0.0;
        scores[i] = 0.0;
    }

    // Fast removal, does not preserve order.
    public boolean removeSwap(long id) {
        Integer removed = idToIndex.remove(id);
        if (removed == null) return false;

        int i = removed;
        int last = size - 1;
        if (i != last) {
            long movedId = ids[last];
            copyRow(last, i);
            idToIndex.put(movedId, i);
        }

        clearRow(last);
        size--;
        return true;
    }

    // Removal preserving relative order.
    public boolean removeShift(long id) {
        Integer removed = idToIndex.remove(id);
        if (removed == null) return false;

        int i = removed;
        int moved = size - i - 1;

        System.arraycopy(ids, i + 1, ids, i, moved);
        System.arraycopy(xs, i + 1, xs, i, moved);
        System.arraycopy(ys, i + 1, ys, i, moved);
        System.arraycopy(vxs, i + 1, vxs, i, moved);
        System.arraycopy(vys, i + 1, vys, i, moved);
        System.arraycopy(scores, i + 1, scores, i, moved);

        size--;
        clearRow(size);

        for (int j = i; j < size; j++) {
            idToIndex.put(ids[j], j);
        }
        return true;
    }

    public void sortByScoreAscending() {
        if (size < 2) return;

        // order[newIndex] = oldIndex.
        Integer[] order = new Integer[size];
        for (int i = 0; i < size; i++) order[i] = i;

        Arrays.sort(order, (a, b) -> {
            int c = Double.compare(scores[a], scores[b]);
            return c != 0 ? c : Long.compare(ids[a], ids[b]);
        });

        int capacity = ids.length;
        long[] newIds = new long[capacity];
        double[] newXs = new double[capacity];
        double[] newYs = new double[capacity];
        double[] newVxs = new double[capacity];
        double[] newVys = new double[capacity];
        double[] newScores = new double[capacity];
        Map<Long, Integer> newIndex = new HashMap<>();

        for (int i = 0; i < size; i++) {
            int old = order[i];
            newIds[i] = ids[old];
            newXs[i] = xs[old];
            newYs[i] = ys[old];
            newVxs[i] = vxs[old];
            newVys[i] = vys[old];
            newScores[i] = scores[old];
            newIndex.put(newIds[i], i);
        }

        // Publish within single-threaded owner scope.
        ids = newIds;
        xs = newXs;
        ys = newYs;
        vxs = newVxs;
        vys = newVys;
        scores = newScores;
        idToIndex = newIndex;
    }

    public void advance(double dt) {
        finite(dt, "dt");
        if (dt < 0) {
            throw new IllegalArgumentException("Negative dt");
        }
        for (int i = 0; i < size; i++) {
            xs[i] += vxs[i] * dt;
            ys[i] += vys[i] * dt;
        }
    }

    public void assertConsistent() {
        if (size < 0 || size > ids.length
                || size > xs.length || size > ys.length
                || size > vxs.length || size > vys.length
                || size > scores.length) {
            throw new IllegalStateException("Invalid index range");
        }
        if (idToIndex.size() != size) {
            throw new IllegalStateException("Mismatched ID count");
        }

        Set<Long> seen = new HashSet<>();
        for (int i = 0; i < size; i++) {
            if (ids[i] <= 0 || !seen.add(ids[i])) {
                throw new IllegalStateException("Duplicate/invalid ID");
            }
            Integer mapped = idToIndex.get(ids[i]);
            if (mapped == null || mapped != i) {
                throw new IllegalStateException(
                        "Invalid map at slot " + i
                );
            }
        }
    }

    public static void main(String[] args) {
        AlignedColumnsDemo store = new AlignedColumnsDemo();

        store.add(101, 1, 2, 0.5, 0.0, 78);
        store.add(205, 5, 3, 0.0, 0.5, 40);
        store.add(307, 2, 4, 1.0, 0.0, 95);
        store.add(409, 8, 9, 0.0, 1.0, 60);

        Particle before = store.get(307).orElseThrow();
        store.removeSwap(205);
        store.add(502, 7, 1, 0.0, 0.0, 60);
        store.sortByScoreAscending();
        store.assertConsistent();

        // After sort: 409, 502, 101, 307.
        System.out.println(store.get(409).orElseThrow().score()); // 60.0
        System.out.println(store.get(307).orElseThrow().x()); // 2.0

        store.advance(2.0);
        System.out.println(store.get(307).orElseThrow().x()); // 4.0
        System.out.println(before.x()); // 2.0

        store.removeShift(502);
        store.assertConsistent();
        System.out.println(store.size()); // 3
    }
}
~~~

### 10.1. Decisions Made in the Example

**`add`** uses one trailing slot across all columns. **`removeSwap`** uses one `copyRow` helper to avoid forgetting a column during moves. **`removeShift`** uses identical `arraycopy` bounds for every column, then refreshes the map from the deleted slot to the end.

**`sortByScoreAscending`** does not sort `scores[]` alone. It sorts **old indexes**, gathers all columns with the same `order[]`, and rebuilds the map from `newIds[]`. Calling `get(id)` always retrieves the exact entity's values, regardless of position changes.

**`get`** returns a new record of primitives, so already-read snapshots do not change while internal arrays continue mutating. This fits DOP: **mutable workspace with clear ownership**, while read boundaries publish values with clear contracts.

### 10.2. Important Limitations

The program is a **single-threaded** example; there are no locks protecting fields under concurrent reads/writes. Methods also do not promise atomic rollback against arbitrary failures such as out-of-memory errors. To achieve transactional/strong exception safety, use an explicit prepare-and-commit protocol.

`advance` accepts finite inputs, yet `double` multiplication/addition can still produce infinity for huge values. If all post-update coordinates must remain finite, compute into temporary workspaces, validate everything, and commit; checking mid-loop while mutating in place leaves data partially updated.

`assertConsistent` checks uniqueness and bidirectional map consistency, yet **cannot by itself prove coordinates belong to the right ID if they were skewed earlier** without a reference model. That is why per-ID value tests are essential.

## 11. Sort Correctness Is More Than Valid Indexes

A sort method can return without throwing an exception yet still lose information. Properties to verify:

- **No lost or duplicated IDs:** set of IDs before and after are equal.
- **No content changes per ID:** for every ID, all fields stay identical when only sorting.
- **Correct order:** sort key is non-decreasing by `(score,id)`.
- **Valid map:** every ID returns its new index, and `ids[index] == id`.
- **Unchanged size:** `size` before and after are equal.
- **Output independent of unrelated fields:** changing `x` should not change order when sorting only by score and ID.

### 11.1. Per-ID Verification Pattern

Keep a reference snapshot before sorting:

~~~text
beforeById[101] = (x=1.0, score=78)
beforeById[205] = (x=5.0, score=40)
beforeById[307] = (x=2.0, score=95)
beforeById[409] = (x=8.0, score=60)
~~~

After sorting, look up by ID and compare values; do **not** require each ID to keep its old slot. If values by ID change meaning, sorting broke row alignment.

### 11.2. Mutating Sort Keys After Sorting

Suppose:

~~~text
scores = [40, 60, 78, 95]
ids    = [205,409,101,307]
~~~

After updating `205`'s score to `100`:

~~~text
scores = [100,60,78,95]
ids    = [205,409,101,307]
~~~

Columns remain **row-aligned**, though **no longer sorted**. The system must define when to re-sort, or maintain a secondary index by score without scrambling the base data.

## 12. Physical Sort vs. Index View Sort

Two different options:

**Physical sort:** move all columns along the permutation. Subsequent scans in the new order read data contiguously; however, multiple columns must be copied, the map updated, and cached slots invalidated.

**View sort:** maintain only an `order[]` array without moving base data:

~~~text
Original data:
slot     0   1   2   3
ids    101 205 307 409
score   78  40  95  60

order ascending by score = [1,3,0,2]
~~~

When displaying a report:

~~~java
for (int index : order) {
    // Read ids[index], scores[index], ...
}
~~~

**Advantages:** original data and map stay unchanged, and multiple views can coexist for different sort orders. **Trade-off:** access through `order[]` is indirect and non-contiguous; the view also goes stale when the store deletes/compacts or sort keys change.

| Need | Option Worth Considering |
| --- | --- |
| Many scans in one new order | Physical sort may amortize copy cost |
| Only one report needs ordering | View sort often leaves base data cleaner |
| Multiple simultaneous sort orders | Separate indexes/views |
| Frequent row updates by ID | Keeping original layout and an index may make sense |
| Continuously changing data | Measure view rebuild/update cost before deciding |

## 13. Compaction After Tombstones: Selecting Surviving Rows

Some systems delete by marking slots empty:

~~~text
slot     0    1    2    3    4
ids    [101,205,307,409,502]
alive    T    F    T    F    T
~~~

To compact surviving rows:

~~~text
selectedOldIndices = [0,2,4]

newIds    = [101,307,502]
newScores = [ 78, 95, 60]
~~~

This is **gathering over a subset**, unlike a full `n`-element permutation. Deleted rows have no new slot; `size` drops to 3. After compaction, rebuild `idToIndex` from surviving IDs.

Using `selectedOldIndices` for `ids[]` while using a different list for `scores[]` breaks alignment again. **Every move in SoA needs a single source of row selection.**

## 14. ID-to-Index and Cached Slots

A row can change slots after swap-remove, shift-remove, sort, or compaction. If System A caches:

~~~text
cachedSlotOf307 = 2
~~~

after sorting, `307` may sit at slot `3`. Using index `2` then reads another entity.

How to prevent this:

1. Hold **IDs** long-term, not slots when layout can change.
2. Re-lookup `idToIndex[id]` at usage boundaries.
3. If caching slots, attach `layoutVersion` and invalidate after layout changes.
4. During phases that do not alter layout, temporary slots may be held with clear lifecycles.
5. With multiple threads, version checks must pair with synchronization; checking then reading an array still races if a writer intervenes.

Systems needing more durable handles can use **stable slot + generation** pointing to a dense index. When a row changes dense index, the stable-slot-to-dense table updates; the stable handle itself need not contain the dense index directly.

## 15. Concurrency: Multiple Arrays Are Not One Atomic Update

A subtle bug: a writer allocates new arrays and assigns fields one by one:

~~~text
ids = newIds
xs = newXs
ys = newYs
scores = newScores
idToIndex = newIndex
~~~

If an unsynchronized reader reads concurrently, it may see **new `ids` with old `scores`**, even though the writer thought all assignments sat in the same method. Separate reference assignments **do not make the whole aggregate atomic**.

### 15.1. Single Writer and Processing Phases

An engine can split into phases:

~~~text
Receive add/remove commands
          |
          v
Update layout and index
          |
          v
Run layout-preserving systems
          |
          v
Publish snapshot for other readers
~~~

Phases need clear ownership rules. If one writer owns all columns and no readers access concurrently during mutation, implementation is much simpler.

### 15.2. Locking the Entire Store

If multiple threads must read/write directly, use a lock guarding **the map, `size`, and all arrays** as one logical unit. Simply swapping `HashMap` for `ConcurrentHashMap` does not protect consistency between the index and column data.

### 15.3. Publishing an Aggregate Snapshot

One strategy builds a **snapshot object** containing all arrays and the map of the same version, then publishes a single **snapshot reference** via `AtomicReference<Snapshot>` or an appropriate synchronization mechanism.

~~~text
Snapshot v7 = {ids[], xs[], scores[], idToIndex}
                  |
                  | build new data privately
                  v
Snapshot v8 = {newIds[], newXs[], newScores[], newIndex}

Publish a single reference v8
Old readers keep v7; new readers can fetch v8
~~~

Crucial condition: arrays/maps inside each snapshot **must not be mutated after publication**. If the writer reuses old buffers while readers still hold them, the snapshot stops being stable. Double buffering is safe only when ownership and buffer lifetimes are managed.

## 16. ECS: Only Columns in the Same Store Share Slots

In **Entity–Component–System**, different component types can have different dense stores:

~~~text
Position store:
  ids = [101,205,307]
  xs  = [1.0,5.0,2.0]

Velocity store:
  ids = [205,307]
  vx  = [0.5,1.0]
~~~

Entity `307` has Position slot `2` yet Velocity slot `1`. Never assume `velocity[2]` belongs to `307` just because `position[2]` does.

Correct:

~~~text
p = positionIndex[307]
v = velocityIndex[307]

positionX[p] += velocityX[v] * dt
~~~

Each component store is responsible for synchronizing **the columns within that store**. Across stores, links join by **entity ID** or are organized via archetypes/chunks under their own contracts.

When an entity moves between archetypes due to adding/removing components, kept data must migrate, ID → archetype/slot mappings must update, and vacated slots in the old group must be handled. That is a broader layout change than simply sorting one array.

## 17. Locality, Batching, and SIMD Depend on Correct Layout

With an aligned store, a system can scan:

~~~java
for (int i = 0; i < size; i++) {
    xs[i] += vxs[i] * dt;
    ys[i] += vys[i] * dt;
}
~~~

Numeric columns access sequentially, favoring cache, prefetching, and potentially vectorization/SIMD depending on compiler and hardware. Yet there is no guarantee the JVM automatically emits SIMD for every loop.

DOP asks:

- Does the system mostly **scan the whole set** or **look up random IDs**?
- How many columns are needed in one computation?
- How many add/remove/sort operations happen per second?
- Must record order persist across phases?
- Does sorting or compacting improve locality enough to pay for moving data?
- Is multi-threaded synchronization needed, or can a single writer suffice?

A layout tuned for batch scans can be awkward for random ID lookups. Re-sorting every frame at `O(n log n)` can easily outweigh numeric loop gains.

### 17.1. Measurements to Separate

| Workload | What to Measure |
| --- | --- |
| Append many rows | Grow capacity, copy all columns, update map |
| Frequent deletion | Swap-remove vs. shift-remove |
| Sort by score | Sort indexes, gather columns, rebuild map |
| Large numeric scan | Cache locality and data reads |
| Random ID lookup | Hash/index overhead, non-contiguous access |
| View sort | Auxiliary index cost and indirect access |
| Multiple readers | Snapshots, copying, locks, or synchronization |
| Full operation chain | Total latency and total allocations/GC |

Do not conclude from one isolated microbenchmark that the whole application will run faster. Measure with representative element counts, ID distributions, update frequencies, and batch sizes.

## 18. Testing Synchronization by Per-ID Values

`assertConsistent()` verifies map and index ranges, yet cannot prove columns were never scrambled earlier. Thus test **record semantics**, not merely array structure.

### 18.1. Key Tests

1. Append several records, read all values back by ID.
2. Append a duplicate ID; verify `size` does not grow and old row is unchanged.
3. Delete start/middle/end via swap-remove; verify surviving IDs and all columns.
4. Delete start/middle/end via shift-remove; verify relative order is preserved.
5. Sort and verify ascending scores and ID tie-breaker.
6. After sort, verify **every row by ID still holds its original data**.
7. Test two rows with equal scores.
8. Test empty store, single element, and nonexistent ID.
9. Add enough rows to exceed initial capacity.
10. Read a record snapshot before update/sort and verify the old snapshot stays unchanged.

### 18.2. Reference Model to Catch Column Skew

Use a simple `Map<Long, Particle>` as a reference oracle.

~~~text
Before sort:
  expected[101] = (x=1.0, score=78)
  expected[205] = (x=5.0, score=40)
  expected[307] = (x=2.0, score=95)

After sort:
  store.get(101) must equal expected[101]
  store.get(205) must equal expected[205]
  store.get(307) must equal expected[307]
~~~

Do not compare slots before/after since slots are allowed to move. Comparing **the ID set and all field values per ID** catches bugs that pair entity A's score with entity B's coordinates.

### 18.3. Property-Based Testing

Generate random operation sequences:

~~~text
Add(id, particle)
RemoveSwap(id)
RemoveShift(id)
Sort()
Advance(dt)
Get(id)
~~~

After each operation, verify:

- No duplicate IDs.
- Row count equals map ID count.
- Bidirectional map is valid.
- Data per ID matches the reference model.
- Sorting neither creates nor loses entities.
- Deleting does not alter attributes of surviving entities.
- No accesses outside the active range.

When floating-point values are updated, define comparisons per arithmetic contract; for pure permutation tests, values are copied verbatim and can be compared directly.

## 19. Common Mistakes

**Mistake 1 — Sorting columns independently.** Breaks the link between ID and attributes. Use one shared permutation.

**Mistake 2 — Adding a column without updating remove/sort.** A new field is easily forgotten. Centralize layout changes in one owner.

**Mistake 3 — Swap-remove forgetting to update the last element's map.** ID lookups point to the old slot or another row.

**Mistake 4 — Shift-remove updating only one map entry.** Every shifted row needs its new index.

**Mistake 5 — Confusing `oldToNew` and `newToOld`.** Wrong permutations can produce subtle errors. Document direction and check the inverse.

**Mistake 6 — Sorting by score, mutating score, and still assuming sortedness.** Alignment and sortedness are two distinct invariants.

**Mistake 7 — Holding cached indexes across layout changes.** Use IDs, re-lookup, or invalidate caches by version.

**Mistake 8 — Equating slots of two ECS component stores.** Each store has its own indexes; join by entity ID.

**Mistake 9 — Using a thread-safe map and assuming the whole SoA is thread-safe.** All columns and `size` must be protected as one logical unit.

**Mistake 10 — Assuming assigning multiple new arrays is an atomic publish.** Readers can see mixed versions without synchronization.

**Mistake 11 — Measuring only scan time.** Include sort/copy/GC and index-maintenance costs.

**Mistake 12 — Testing only row counts.** Correct length does not prove `score`, `x`, `y` still match the right ID.

## 20. Practical Exercises

### 20.1. Exercise 1 — Delete and Synchronize All Columns

Initial state:

~~~text
ids     [11,22,33,44,55]
xs      [ 1, 2, 3, 4, 5]
scores  [50,70,40,90,60]
map     {11:0,22:1,33:2,44:3,55:4}
~~~

Perform:

1. Delete `22` via swap-remove.
2. Delete `11` via shift-remove on the result of step 1.
3. Rewrite all arrays and the map after each step.
4. State which cached slots are no longer valid.

**Hint:**

~~~text
After swap-remove 22:
ids     [11,55,33,44]
xs      [ 1, 5, 3, 4]
scores  [50,60,40,90]
map     {11:0,55:1,33:2,44:3}

After shift-remove 11:
ids     [55,33,44]
xs      [ 5, 3, 4]
scores  [60,40,90]
map     {55:0,33:1,44:2}
~~~

### 20.2. Exercise 2 — Permutation and Inverse Mapping

Data:

~~~text
ids     [A,B,C,D]
scores  [8,3,8,5]
xs      [1,2,3,4]
~~~

Sort ascending by `(score,id)` using alphabetical ID order.

Find `newToOld`, `oldToNew`, and all three columns after sorting. Verify `oldToNew[newToOld[i]] == i` for all `i`.

**Hint:**

~~~text
newToOld = [1,3,0,2]
oldToNew = [2,0,3,1]

ids     [B,D,A,C]
scores  [3,5,8,8]
xs      [2,4,1,3]
~~~

### 20.3. Exercise 3 — Physical Sort or View Sort Only?

There are 2 million entities and 10 numeric columns. Every second sees 50,000 updates by ID, while only one report per minute sorts by score.

Compare:

- Re-sorting all columns after every update batch.
- Keeping base data untouched and creating `order[]` at report time.
- Maintaining a secondary index by score.

Propose a benchmark covering index build/update cost, memory, scan time, and update latency. Choose based on **total workload**, not just a single sort's cost.

### 20.4. Exercise 4 — ECS and Non-Uniform Slots

~~~text
Position:
  ids  [101,205,307]
  xs   [1.0,2.0,3.0]

Velocity:
  ids  [307,205]
  vxs  [0.5,1.5]
~~~

1. What slot is entity `205`'s Velocity at?
2. May we use `205`'s Position slot to read Velocity?
3. If deleting `307`'s Position, which mapping must change?
4. Does deleting Position force deleting Velocity?

**Hint:** `205`'s Velocity is at slot `1`, and the rule is always to look up the right map per store. Deleting `307` at the end of Position only changes the Position store; policies for deleting other components must be defined separately.

### 20.5. Exercise 5 — Write an Invariant Test

Write a test capturing a `Map<ID, Particle>` snapshot before sorting, calling sort, and comparing maps by ID before/after. Then remove an entity and confirm surviving entities keep their attributes; finally add a new entity and repeat the checks.

Extend the test with random operation sequences and `assertConsistent()`. The goal is proving **layout changes do not change data meaning**.

## 21. Self-Check Questions

1. Why can two arrays of the same length still suffer row misalignment?
2. What invariant binds `ids[i]` with `xs[i]` and `scores[i]`?
3. When appending, why must we write the same slot across every column?
4. Which row does swap-remove move, and whose map entry must update?
5. Shift-remove preserves order, yet which mappings must be updated?
6. Why is sorting `scores[]` alone wrong?
7. How do `newToOld` and `oldToNew` differ?
8. What happens if a permutation contains duplicate indexes?
9. How does a stable sort differ from having an ID tie-breaker?
10. After modifying a score, how do alignment and sortedness change?
11. When is view sorting more advantageous than physical permutation?
12. Why do cached slots go stale after sort or compact?
13. Why does `ConcurrentHashMap` not solve multi-column consistency?
14. In ECS, why can components of the same entity sit at different indexes?
15. To prove a sort correct, should you compare data by **ID** or by **slot**?

## 22. Summary

**Index synchronization across arrays** is the core requirement of SoA: each logical row is split across columns, yet values at the same slot must always belong to **the same entity**. When adding, removing, sorting, or compacting, every column must update in lockstep with IDs and row lookup indexes.

On **append**, write the same slot across all columns; on **swap-remove**, move the entire last row and update the map; on **shift-remove**, shift all columns and update affected indexes. On **sort**, use a single shared permutation applied to every column, or sort only a view when access patterns warrant it. Never treat cached slots as immutable IDs, and never let readers observe columns from different versions.

In **Data Oriented Programming**, specify clear data contracts and ownership, write equivalence tests **by ID rather than by slot**, and only then optimize locality, batching, ECS, or SIMD based on **access patterns, layout maintenance costs, and real performance measurements**.
