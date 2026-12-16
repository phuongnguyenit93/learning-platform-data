# Ordering Data by Processing Key or Usage Location

A list can contain the exact required records and still run slowly because **elements used together lie far apart in storage layout or are processed interleaved**. An event system constantly switches between handler types; a game queries nearby entities whose data is scattered; an analytics pipeline scans a few numeric columns across millions of records mixed with unrelated fields.

In **Data Oriented Programming (DOP)**, we can change the *physical data layout order* to match the *actual access pattern*. Two common organizational approaches are:

- **By processing key:** placing together elements that require the same algorithm, component set, rule, or type code.
- **By usage/access location:** placing together elements frequently accessed consecutively by a task, such as the same spatial grid cell, working region, data partition, or query sequence.

The goal is to improve **data locality**, cut unnecessary memory accesses, and enable batching, SIMD, or contiguous data processing. However, **ordering is not free**: it incurs costs for computing the order, moving data, updating indices, invalidating cached slots, and sometimes breaking business order. This lesson explains how to decide and implement ordering safely without treating "sort everything" as a universal rule.

This lesson belongs to the **Data Locality** chapter of the **DATA_ORIENTED_PROGRAMMING** module. The primary examples use Java 17, separating data contracts from processing algorithms and explaining workload-driven measurement instead of guessing from syntax.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **spatial** and **temporal** locality and their relationship with caches, contiguous access, and *prefetching*.
2. Distinguish **grouping by processing key** from **organizing by actual usage order**.
3. Choose the sorting key from a concrete workload, even when consumers have conflicting needs.
4. Implement permutation-based sorting across **Structure of Arrays (SoA)** columns without misaligning IDs and attributes.
5. Compare physical sorting, index/view sorting, stable partitioning, and grouped/chunked storage.
6. Explain why addresses, IDs, dense slots, and indices in relational structures have distinct lifecycles.
7. Pick designs suited to ECS, spatial queries, batch processing, and SIMD, while recognizing group-migration costs.
8. Calculate the break-even point of sorting and design benchmarks measuring the **full pipeline**.

## 2. What Is Locality?

CPUs typically read data from memory through a hierarchy of registers, multi-level caches, and RAM. Accessing data already in cache is usually cheaper than fetching from farther tiers. Many systems load data in **cache lines**, transferring a block of adjacent bytes rather than a single isolated variable.

Two key properties:

**Spatial locality:** after accessing an address, the program tends to use nearby addresses.

~~~text
Sequential access:
values[0] -> values[1] -> values[2] -> values[3] -> ...
~~~

**Temporal locality:** recently used data is likely to be reused soon.

~~~text
Read coefficient table A
Compute multiple operations with A
Read A again before it is evicted from cache
~~~

Placing data close together does not **guarantee** high cache hits: working set size, cache contention, thread count, runtime layout, and access habits all affect the result. Conversely, a traversal lacking locality at the logical level may still run fine if the entire dataset fits in cache.

### 2.1. Numeric Array Example

Assume a 64-byte cache line — a common size across many CPUs, **not a guarantee for every architecture**. A Java `double` holds 8 bytes of value, so a contiguous 64-byte region can hold up to 8 `double` values if aligned and excluding array headers.

~~~java
double total = 0.0;
for (int i = 0; i < values.length; i++) {
    total += values[i];
}
~~~

The loop scans a contiguous region, making it easy for hardware and the runtime to exploit block loading. Compared to jumping randomly among separate objects, this access pattern **may** exhibit more favorable locality.

However, Java manages object placement in memory. A `List<Record>` holds references to objects rather than laying out primitive fields contiguously like a C struct array. When evaluating layout, distinguish the **logical model** from the **actual memory layout**.

### 2.2. DOP Does Not Mean "Use Arrays at All Costs"

If an application simply looks up one record by ID, a `Map<ID, Record>` or database index may fit better than a complex SoA setup. SoA and reordering make more sense when a system performs **many similar operations over a large set of elements**.

The starting question must be: **which data is used together, how often, and in what order?**

## 3. Two Ordering Strategies to Distinguish

| Aspect | By processing key | By usage location |
| --- | --- | --- |
| Goal | Group elements processed the same way | Group elements frequently accessed near each other |
| Typical keys | Event type, state, system code, component set | Grid cell, spatial region, query order, partition |
| Consumer | Kernel/system processing by type | Task querying by region or access sequence |
| Potential benefits | Fewer branches, homogeneous batches, upfront group selection | More contiguous accesses, better cache/prefetch use |
| Cost | Migrating groups when processing type changes | Reordering when location or workload changes |
| Risks | Losing business order and event arrival order | Other consumers may experience more scattered access |

Both strategies can complement each other: first group by `processingKey`, then sort **within each group** by `cellY, cellX`. In many cases, however, they conflict because one linear order cannot simultaneously optimize every access pattern.

### 3.1. One Dataset, Multiple Consumers

Suppose an entity store has the following fields:

~~~text
entityId | processingKey | cellX | cellY | value
---------+---------------+-------+-------+------
101      | MOVE          | 0     | 0     | ...
102      | HEAL          | 3     | 0     | ...
103      | MOVE          | 0     | 1     | ...
104      | ATTACK        | 0     | 0     | ...
105      | HEAL          | 3     | 1     | ...
~~~

The simulation system wants to process all `MOVE` entities together. The spatial query system wants to read entities near grid cell `(0,0)` together. Sorting by `processingKey` helps the first system, yet spreads spatially nearby entities apart. Sorting by grid cell helps the second system, yet interleaves processing keys.

Hence a sound design may maintain **one physical storage order** alongside **one or more secondary views/indices**, rather than physically reordering the entire dataset for every query.

## 4. Ordering by Processing Key: Reducing Interleaved Work

Consider operation kinds `MOVE`, `HEAL`, and `ATTACK`. If data arrives in this order:

~~~text
MOVE, HEAL, ATTACK, MOVE, HEAL, MOVE, ATTACK, HEAL
~~~

the loop has to pick a code path per element:

~~~java
for (Event event : events) {
    switch (event.processingKey()) {
        case MOVE -> updatePosition(event);
        case HEAL -> restoreHealth(event);
        case ATTACK -> calculateDamage(event);
    }
}
~~~

When grouped by key:

~~~text
MOVE, MOVE, MOVE | HEAL, HEAL, HEAL | ATTACK, ATTACK
~~~

we can process **homogeneous ranges**:

~~~text
MOVE range   -> MOVE kernel
HEAL range   -> HEAL kernel
ATTACK range -> ATTACK kernel
~~~

Potential benefits:

- Select the algorithm at the **group** level instead of branching per element.
- Run the same processing code across many contiguous elements, potentially favoring cache and SIMD.
- Dispatch batches to different workers if elements are independent.
- Skip entire irrelevant groups for a given task.

However, if the original operations **depend on chronological order** (e.g., `MOVE` before `ATTACK` changes the outcome), grouping them arbitrarily **breaks business logic**. Reorder only when operations are equivalent under the new order or within an explicitly safe batch/dependency boundary.

### 4.1. Processing Order and Storage Order Need Not Match

A system can keep `events` in chronological order and build `indicesByType`:

~~~text
Input order: [MOVE, ATTACK, HEAL, MOVE]

Indices:
  MOVE   -> [0, 3]
  ATTACK -> [1]
  HEAL   -> [2]
~~~

If consumers are read-only or operations are independent, they can traverse by index to get type-grouped processing. For commands with order-dependent side effects, preserve the original order or prove reordering does not alter the outcome.

**Separate three concepts:** arrival order, storage order, and execution order. They are not always interchangeable.

## 5. Grouping via Sort, Partition, or Buckets?

Not every grouping problem requires an `O(n log n)` sort.

### 5.1. Comparison Sort by Key

When keys take many values or ordering across groups matters:

~~~text
sortKey = (processingKey ascending, entityId ascending)
~~~

A general comparison sort typically costs `O(n log n)`. Including `entityId` as a tiebreaker keeps results reproducible when items share a processing key; a plain stable sort merely retains their prior relative order.

### 5.2. Group Partitioning

If there are only three fixed processing kinds, you can:

1. Count elements of each kind.
2. Compute the starting offset of each range.
3. Distribute elements into their corresponding ranges.
4. Pass each range to its respective kernel.

With `K` kinds encoded consecutively from `0` to `K-1`, this takes `O(n + K)` time and `O(n + K)` memory for the copy/permutation. It is a **counting partition** or **bucketization**, avoiding pairwise comparisons.

### 5.3. Stable Partition Algorithm on Numeric Keys

The following example returns a **new index → old index** permutation preserving relative order within each group:

~~~java
static int[] stableGroupOrder(int[] keys, int kindCount) {
    if (kindCount <= 0) {
        throw new IllegalArgumentException("kindCount must be positive");
    }

    int[] counts = new int[kindCount];
    for (int key : keys) {
        if (key < 0 || key >= kindCount) {
            throw new IllegalArgumentException("Key out of range");
        }
        counts[key]++;
    }

    int[] starts = new int[kindCount];
    int offset = 0;
    for (int kind = 0; kind < kindCount; kind++) {
        starts[kind] = offset;
        offset += counts[kind];
    }

    int[] cursor = starts.clone();
    int[] newToOld = new int[keys.length];
    for (int old = 0; old < keys.length; old++) {
        int key = keys[old];
        newToOld[cursor[key]++] = old;
    }
    return newToOld;
}
~~~

Example:

~~~text
keys:     [1, 0, 2, 0, 1]
newToOld: [1, 3, 0, 4, 2]

Reading keys via newToOld:
          [0, 0, 1, 1, 2]
~~~

Both `key=0` items remain in their original order: `1` followed by `3`. This fits well when the number of kinds is modest and every key is validated within range.

**Caution:** if `kindCount` is huge relative to `n`, allocating `counts` across the full range can be wasteful. Hash buckets or comparison sorting may then be more appropriate.

## 6. Ordering by Usage Location: Co-Locating Data Accessed Together

"Usage location" does not necessarily mean the current array index. It can be **spatial location**, **working region**, **the order an algorithm traverses data**, or **vertex communities in a graph**.

### 6.1. Spatial Query Example

Suppose entities occupy a grid:

~~~text
Entity | cellX | cellY
-------+-------+------
A      | 0     | 0
B      | 5     | 0
C      | 0     | 1
D      | 1     | 0
E      | 5     | 1
F      | 1     | 1
~~~

If tasks typically process **grid cells**, we can group by:

~~~text
sortKey = (cellY, cellX, entityId)
~~~

Example outcome:

~~~text
A(cell 0,0), D(cell 1,0), B(cell 5,0),
C(cell 0,1), F(cell 1,1), E(cell 5,1)
~~~

Entities **within the same cell** sit contiguously when multiple elements share cell coordinates. Neighboring cells along a row can also sit close together in this order.

However, **closeness in the plane does not guarantee closeness in the array after a row-major sort**. Cells adjacent across row boundaries can be far apart in linear order; a winding path or radius query is not guaranteed to align well with row-major ordering.

### 6.2. Cell Buckets Often Avoid Global Sorting

A grid-based spatial index can store:

~~~text
cell (0,0) -> list of entity IDs/slots
cell (1,0) -> list of entity IDs/slots
cell (0,1) -> list of entity IDs/slots
...
~~~

When querying a region, locate the intersecting cells and process their lists. For cell-based lookups alone, a **bucket index** can outperform periodically sorting all entities.

If data must be scanned in cell order frequently, buckets can be compacted into contiguous ranges inside SoA arrays, recording `start/end` per cell. When an entity changes cells, update the buckets or rebuild the layout.

### 6.3. Morton/Z-Order and Space-Filling Paths

For 2D or 3D data, space-ordering keys like **Morton codes (Z-order)** or space-filling curve variants can help keep some local neighborhoods relatively close in 1D order.

This is a **locality heuristic**, not a guarantee that any two Euclidean neighbors sit adjacent after sorting. Account for cell size, point distribution, query radius, cell-boundary cases, and movement frequency.

A query to "find all entities within radius `r`" must still check exact distance or geometric predicates; data ordering only helps gather candidates, never replacing correctness checks.

## 7. Real Access Order Can Differ from Spatial Order

Space is a helpful example, yet many systems have usage patterns **unrelated to coordinates**.

For instance, a graph model often visits vertices in chains:

~~~text
A -> C -> H -> D -> ...
~~~

A layout sorted alphabetically by ID can scatter vertices frequently traversed back-to-back. Reordering vertices by traversal order, community, or neighborhood groups can improve locality.

Keep in mind:

- A graph has many traversal paths; optimizing for one can hurt another.
- Moving vertices can render **vertex indices in edge lists** stale.
- If edges store stable IDs, you need an `ID → new position` lookup on read.
- If edges store dense indices directly, you must **remap every reference** after reordering.
- Continuously mutating graphs can make rebuild costs exceed query gains.

General lesson: **ordering by usage location must start from measured access patterns**, not from an aesthetic notion of grouping data.

## 8. Distinguishing Physical Sort vs. Traversal-Order Sort

There are two very different ways to establish a processing order:

**Physical sort:** move actual values in SoA arrays to new positions, updating ID-to-index maps and any slot-dependent references.

**View/index sort:** leave columns in place and build an `order[]` array for consumers to traverse in the desired order.

| Criterion | Physical sort | View/index sort |
| --- | --- | --- |
| Moves data columns | Yes | No |
| Primary store's `idToIndex` | Must be updated | Unchanged |
| Scanning in new order | Can be contiguous | Indirect access via `order[]` |
| Maintaining multiple orders | Expensive back-and-forth reordering | Can hold multiple views |
| When source mutates | Needs updates or re-sorting | Views can go stale |
| Extra memory | Copy buffers or in-place algorithm | Index arrays, secondary indices |
| When suitable | One hot order, many scans | Multiple consumers, each order used rarely |

For example, a report needs learners sorted by score while the progress pipeline continues using ID order. You can sort only a **position list** for report export without altering the pipeline's hot layout.

If an index list is used repeatedly and data access remains scattered, physical sorting may be worth measuring. **No single choice fits every workload.**

## 9. SoA Invariants When Reordering

Suppose a store holds:

~~~text
slot          0    1    2    3
ids         [101, 205, 307, 409]
kinds       [  2,   0,   1,   0]
values      [ 10,  20,  30,  40]
cellX       [  3,   0,   1,   0]
~~~

If you sort `kinds[]` alone:

~~~text
ids         [101, 205, 307, 409]
kinds       [  0,   0,   1,   2]
~~~

then `101` has been assigned the wrong kind. To sort by key, you must **move the entire logical row**, not a single column.

Store invariants:

1. For every slot `i` in `[0, size)`, all columns `ids[i], kinds[i], values[i], cellX[i], ...` describe the same entity.
2. IDs are unique in the store if the contract requires uniqueness.
3. If `idToIndex` exists, every pair must satisfy `idToIndex[ids[i]] == i` and `ids[idToIndex[id]] == id`.
4. A pure sort **neither drops, adds, nor alters attributes per ID**.
5. If sorted by key, row keys in the new order must be non-decreasing under the chosen comparator.
6. For slot-based relationships, all prior slot references must be updated or invalidated.

### 9.1. Shared Permutation Across All Columns

Define `newToOld[i]` as the **old position** of the row placed at new position `i`:

~~~text
newIndex       0   1   2   3
newToOld       1   3   2   0
~~~

All columns use the same source:

~~~text
newIds[i]    = oldIds[newToOld[i]]
newKinds[i]  = oldKinds[newToOld[i]]
newValues[i] = oldValues[newToOld[i]]
newCellX[i]  = oldCellX[newToOld[i]]
~~~

The result is a gather (*collecting from old positions*). If even one column uses a different permutation, cross-attribute consistency breaks.

### 9.2. Inverse Mapping for Fixing Slot References

`oldToNew[j]` returns the **new** position of the row formerly at position `j`.

~~~text
newToOld = [1, 3, 2, 0]
oldToNew = [3, 0, 2, 1]

oldToNew[newToOld[i]] == i
~~~

If another structure holds an edge from old slot `0` to old slot `2`, after sorting it must point from new slot `3` to new slot `2`, **if** that structure stores slots rather than logical IDs.

If the system stores stable IDs for edge endpoints, only the ID-to-index table needs updating on lookup; the IDs themselves need no remapping.

## 10. Complete Java 17 Example: Two Orderings, One Data Contract

The main example below stores data in SoA arrays:

- `ids[]`: entity IDs.
- `kinds[]`: processing keys `0`, `1`, `2`.
- `cellXs[]` and `cellYs[]`: grid cells frequently accessed by region.
- `values[]`: numeric attribute to update.
- `idToIndex`: `ID → current slot` mapping.

We implement two sorts:

1. `sortByProcessingKey()`: sorts by `(kind, id)` for homogeneous group processing.
2. `sortByUsageCell()`: sorts by `(cellY, cellX, id)` so entities in the same cell sit contiguously.

Then we compare updated results **by ID**, not by slot, proving that changing layout does not alter business data.

Save the following as `LocalityOrderingDemo.java` and run with Java 17 or later:

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class LocalityOrderingDemo {
    private LocalityOrderingDemo() {}

    public record Entity(
            long id, int kind,
            int cellX, int cellY, double value
    ) {
        public Entity {
            if (id <= 0) {
                throw new IllegalArgumentException("ID must be positive");
            }
            if (kind < 0 || kind > 2) {
                throw new IllegalArgumentException("Kind must be between 0 and 2");
            }
            if (cellX < 0 || cellY < 0) {
                throw new IllegalArgumentException("Cell coordinates must be >= 0");
            }
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException("Value must be finite");
            }
        }
    }

    public static final class SoaStore {
        private long[] ids;
        private int[] kinds;
        private int[] cellXs;
        private int[] cellYs;
        private double[] values;

        private Map<Long, Integer> idToIndex;
        private final int size;
        private boolean groupedByKind;

        public SoaStore(List<Entity> entities) {
            Objects.requireNonNull(entities, "entities");
            size = entities.size();

            ids = new long[size];
            kinds = new int[size];
            cellXs = new int[size];
            cellYs = new int[size];
            values = new double[size];
            idToIndex = new HashMap<>();

            for (int i = 0; i < size; i++) {
                Entity e = Objects.requireNonNull(
                        entities.get(i), "entity"
                );

                if (idToIndex.putIfAbsent(e.id(), i) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate ID: " + e.id()
                    );
                }

                ids[i] = e.id();
                kinds[i] = e.kind();
                cellXs[i] = e.cellX();
                cellYs[i] = e.cellY();
                values[i] = e.value();
            }
        }

        public int indexOf(long id) {
            Integer index = idToIndex.get(id);
            if (index == null) {
                throw new IllegalArgumentException(
                        "ID does not exist: " + id
                );
            }
            return index;
        }

        public Map<Long, Double> valuesById() {
            Map<Long, Double> result = new HashMap<>();
            for (int i = 0; i < size; i++) {
                result.put(ids[i], values[i]);
            }
            return Map.copyOf(result);
        }

        public long[] currentIds() {
            return ids.clone();
        }

        private Integer[] makeOrder() {
            Integer[] order = new Integer[size];
            for (int i = 0; i < size; i++) {
                order[i] = i;
            }
            return order;
        }

        private void applyOrder(Integer[] newToOld) {
            long[] newIds = new long[size];
            int[] newKinds = new int[size];
            int[] newCellXs = new int[size];
            int[] newCellYs = new int[size];
            double[] newValues = new double[size];
            Map<Long, Integer> newIndex = new HashMap<>();

            // newToOld[i] gives the old row index for new row i.
            for (int i = 0; i < size; i++) {
                int old = newToOld[i];

                newIds[i] = ids[old];
                newKinds[i] = kinds[old];
                newCellXs[i] = cellXs[old];
                newCellYs[i] = cellYs[old];
                newValues[i] = values[old];

                newIndex.put(newIds[i], i);
            }

            // Intended for single-owner / single-threaded use only.
            ids = newIds;
            kinds = newKinds;
            cellXs = newCellXs;
            cellYs = newCellYs;
            values = newValues;
            idToIndex = newIndex;
        }

        // Group entities sharing the same kernel.
        public void sortByProcessingKey() {
            Integer[] order = makeOrder();
            Arrays.sort(order, (a, b) -> {
                int c = Integer.compare(kinds[a], kinds[b]);
                return c != 0 ? c : Long.compare(ids[a], ids[b]);
            });

            applyOrder(order);
            groupedByKind = true;
        }

        // Group entities by cellY then cellX.
        public void sortByUsageCell() {
            Integer[] order = makeOrder();
            Arrays.sort(order, (a, b) -> {
                int c = Integer.compare(cellYs[a], cellYs[b]);
                if (c != 0) return c;

                c = Integer.compare(cellXs[a], cellXs[b]);
                return c != 0 ? c : Long.compare(ids[a], ids[b]);
            });

            applyOrder(order);
            groupedByKind = false;
        }

        // Baseline: choose calculation per entity.
        public void updatePerEntity(double dt) {
            if (!Double.isFinite(dt)) {
                throw new IllegalArgumentException("dt is not finite");
            }

            for (int i = 0; i < size; i++) {
                switch (kinds[i]) {
                    case 0 -> values[i] += dt;
                    case 1 -> values[i] *= 1.25;
                    case 2 -> values[i] -= dt;
                    default -> throw new IllegalStateException(
                            "Invalid kind"
                    );
                }
            }
        }

        // After sorting by kind, process homogeneous ranges.
        public void updateByGroup(double dt) {
            if (!Double.isFinite(dt)) {
                throw new IllegalArgumentException("dt is not finite");
            }
            if (!groupedByKind) {
                throw new IllegalStateException(
                        "Must group by kind before running"
                );
            }

            int start = 0;
            while (start < size) {
                int kind = kinds[start];
                int end = start + 1;

                while (end < size && kinds[end] == kind) {
                    end++;
                }

                switch (kind) {
                    case 0 -> {
                        for (int i = start; i < end; i++) {
                            values[i] += dt;
                        }
                    }
                    case 1 -> {
                        for (int i = start; i < end; i++) {
                            values[i] *= 1.25;
                        }
                    }
                    case 2 -> {
                        for (int i = start; i < end; i++) {
                            values[i] -= dt;
                        }
                    }
                    default -> throw new IllegalStateException(
                            "Invalid kind"
                    );
                }

                start = end;
            }
        }

        public int countCellRuns() {
            if (size == 0) return 0;

            int runs = 1;
            for (int i = 1; i < size; i++) {
                if (cellXs[i] != cellXs[i - 1]
                        || cellYs[i] != cellYs[i - 1]) {
                    runs++;
                }
            }
            return runs;
        }

        public void assertIndexConsistent() {
            if (idToIndex.size() != size) {
                throw new IllegalStateException("ID count mismatch");
            }

            for (int i = 0; i < size; i++) {
                Integer mapped = idToIndex.get(ids[i]);
                if (mapped == null || mapped != i) {
                    throw new IllegalStateException(
                            "Wrong ID mapping at slot " + i
                    );
                }
            }
        }
    }

    public static void main(String[] args) {
        List<Entity> input = List.of(
                new Entity(101, 0, 0, 0, 10),
                new Entity(102, 1, 3, 0, 20),
                new Entity(103, 2, 0, 1, 30),
                new Entity(104, 0, 0, 0, 40),
                new Entity(105, 1, 3, 1, 50),
                new Entity(106, 0, 1, 0, 60),
                new Entity(107, 2, 0, 1, 70),
                new Entity(108, 1, 3, 1, 80)
        );

        SoaStore baseline = new SoaStore(input);
        SoaStore byKind = new SoaStore(input);
        SoaStore byCell = new SoaStore(input);

        int beforeSlot = byKind.indexOf(104);

        baseline.updatePerEntity(2.0);

        byKind.sortByProcessingKey();
        byKind.assertIndexConsistent();
        byKind.updateByGroup(2.0);

        if (!baseline.valuesById().equals(
                byKind.valuesById()
        )) {
            throw new AssertionError(
                    "Reordering must not alter results by ID"
            );
        }

        byCell.sortByUsageCell();
        byCell.assertIndexConsistent();

        System.out.println(
                "IDs by kind: "
                        + Arrays.toString(byKind.currentIds())
        );
        System.out.println(
                "IDs by cell: "
                        + Arrays.toString(byCell.currentIds())
        );
        System.out.println(
                "Contiguous cell runs: " + byCell.countCellRuns()
        );
        System.out.println(
                "Slot 104 before/after kind sort: "
                        + beforeSlot + "/" + byKind.indexOf(104)
        );
        System.out.println("Results by ID matched");
    }
}
~~~

### 10.1. Illustrative Output

With the dataset above, sorting by processing key then ID yields:

~~~text
IDs by kind: [101, 104, 106, 102, 105, 108, 103, 107]
~~~

Sorting by `(cellY, cellX, id)`:

~~~text
IDs by cell: [101, 104, 106, 102, 103, 107, 105, 108]
Contiguous cell runs: 5
~~~

Entity `104` starts at slot `3`; after sorting by kind, it moves to slot `1`. **The ID remains 104**, and its value is never mixed with another entity's data.

### 10.2. Why Must Both Updates Yield the Same Result?

`updatePerEntity` applies the `kind`-dependent operation per entity. `updateByGroup` runs the **exact same operation** over ranges of identical kind, changing only the execution order across entities.

In this example, each entity updates only **its own value**, without reading/writing other entities and with no order dependency. Therefore, after one update pass, `valuesById()` must compare equal.

In applications with cross-entity interactions, shared resource accesses, or business ordering rules, you cannot assume equivalence merely from "processing the same number of records." You must identify dependencies and safe reordering boundaries.

### 10.3. Intentional Limitations of This Example

- `SoaStore` here is a **single-owner, single-threaded** design, without concurrent read/write support.
- Array lengths are fixed to the input snapshot; no inserts/deletes occur between sorts.
- `Integer[] order` is simple and clear, yet allocates/boxes indices; large datasets may require primitive permutations or bucket partitioning.
- Sorting by cell does not guarantee every spatially close pair of entities sits adjacent in the array.
- `double` follows rounding rules and can overflow to infinity on huge values; the example uses small, independent inputs. If computations require finite numbers after every step, validate results before publishing.
- `assertIndexConsistent` checks map structure; consistency between **values and IDs** also needs ID-keyed assertions as in `main`.
- `groupedByKind` is set accurately right after sorting by kind. If items are later inserted, deleted, or change kind, a full implementation must invalidate this flag or maintain the grouping invariant via appropriate updates.

## 11. Properly Ordered Does Not Automatically Mean Faster

Changing layout pays off only if processing-time savings exceed overhead:

- Building permutations or counting buckets.
- Allocating/copying data columns.
- Rebuilding `idToIndex` and secondary indices.
- Invalidating cached slots and updating slot-based relations.
- Losing locality for consumers preferring the previous order.
- Group-migration work when `kind` or usage location changes.

### 11.1. Break-Even Formula

Let:

- `Tprepare`: time to group/sort/copy/update indices.
- `Told`: time for one processing pass on the old layout.
- `Tnew`: time for one processing pass on the new layout.
- `k`: number of passes reusing the same layout before it must be rebuilt.

Sorting pays off in total time when:

~~~text
Tprepare + k * Tnew < k * Told
~~~

If `Told > Tnew`, then:

~~~text
k > Tprepare / (Told - Tnew)
~~~

Hypothetical numbers (not real measurements):

~~~text
Layout preparation:        12 ms
Per-pass time before:       5 ms
Per-pass time after:        3 ms
Gain per pass:              2 ms
Break-even point:           k > 6 passes
~~~

At 2 passes, sorting fails to pay back its cost; at 100 passes, it may be worthwhile **if** the layout does not require constant rebuilding and other consumers are not slowed down significantly.

### 11.2. Multiple Consumers Must Be Summed

If system A benefits from sorting by kind while system B slows down on cell queries:

~~~text
TotalOld = Aold + Bold + other costs

TotalNew = Tprepare + kA * Anew + kB * Bnew
           + other costs
~~~

Do not benchmark system A alone and conclude the layout change benefits the whole application. One option is a **primary physical layout aligned with the hottest consumer**, while other consumers use secondary indices/views.

### 11.3. Memory Footprint Is Also a Constraint

Physical sorting via gather can temporarily require **two copies** of the data during preparation. With many columns and millions of rows, peak live memory can grow substantially, increasing GC pressure or causing allocation failures.

Bucket partitioning can also require output arrays and counters, whereas view sorting needs only indices at the cost of indirect access. Weigh RAM budgets alongside CPU latency.

## 12. Sorting by Processing Key May Reduce Branches, Without Guarantee

A `switch(kind)` over random kinds can cause control flow to jump unpredictably. After grouping, homogeneous kind ranges can allow:

- Hoisting the `switch` outside the inner loop, picking the kernel once per group.
- Letting the JIT see separate, uniform loops.
- Potentially improving instruction cache and data locality.
- Easier batching or SIMD when operations fit.

However, **a Java `switch` statement does not guarantee CPU branch mispredictions**. The JIT may optimize, inline, or specialize code based on profiles. And grouping can actually be slower if:

- Each group is too small.
- Processing work is tiny and sorting is too expensive.
- Memory, not branching, is the main bottleneck.
- Too many kinds yield many tiny ranges/calls.
- Entities constantly change groups.

Measure timings alongside branch/cache counters where supported; do not infer a speedup simply from seeing fewer `if` statements in source code.

## 13. SoA, AoS, and Selecting Used Columns

**Array of Structures (AoS)** is often convenient when a consumer needs an entity's full record:

~~~text
Entity(101, kind=0, x=0, y=0, value=10)
Entity(102, kind=1, x=3, y=0, value=20)
...
~~~

**Structure of Arrays (SoA)** splits fields:

~~~text
ids     [101, 102, 103, ...]
kinds   [  0,   1,   2, ...]
cellXs  [  0,   3,   0, ...]
cellYs  [  0,   0,   1, ...]
values  [ 10,  20,  30, ...]
~~~

If a system only reads `kinds[]` and `values[]`, SoA avoids dragging unrelated fields into the working set. Physically sorting every column still requires **moving fields not on the hot path**.

Another option is sorting only a **reference/index table** for the consumer to traverse, or applying a **hot/cold split**:

~~~text
Hot columns:  id, kind, value, processing location
Cold columns: display name, description, rarely used metadata
~~~

Not every column has to be copied when grouping hot data if cold fields remain accessible via ID. In exchange, ID relationships and versions must stay accurate.

### 13.1. Do Not Equate Java Array Positions with Physical Addresses

Java primitive arrays store elements of uniform type laid out per JVM array rules. By contrast, `List<Record>` stores object references, and each object's address is decided by the JVM. A logical sort on `List<Record>` does not necessarily place all object bytes close together in RAM.

Hence identify **what is actually being sorted**: references, value records inside a container, or primitive columns physically copied. Locality outcomes can differ sharply.

## 14. ECS: Grouping by Component and Archetype Layout

In an **Entity–Component–System (ECS)**, systems may care only about entities carrying specific components.

For example:

~~~text
Archetype A: Position + Velocity
Archetype B: Position + Health
Archetype C: Position + Velocity + Health
~~~

A physics system needing `Position + Velocity` can iterate A and C while skipping B. If entities of the same archetype reside in contiguous chunks, the system avoids checking component presence per entity.

This is a form of **ordering by processing key**: the key is the component set/archetype rather than a single integer.

**Potential benefits:** fewer branches, fewer cross-component-store lookups, and bulk processing of co-accessed columns.

**Costs:** adding/removing components can force an entity to migrate archetypes, copying data and updating `entityId → archetype/chunk/slot`. In an ECS using sparse sets, components may sit at independent slots; the system must join by entity ID.

### 14.1. Never Use One Component's Slot to Read Another Component

~~~text
Position store: ids [101, 205, 307]
Velocity store: ids [205, 307]
~~~

Entity `307` is at Position slot `2` but Velocity slot `1`. Sorting the Position store does not sort the Velocity store. Reading Velocity with Position's index fetches the wrong entity's data.

**Invariant scope:** columns within **one SoA store** share slots; two independent ECS stores do not share slots by default. Joining them must rely on IDs or a consistently maintained archetype layout.

## 15. Relationships and References Can Break After Reordering

A hazard of physical sorting is that **old indices no longer point to the right entities**.

Suppose a graph stores edges by dense indices:

~~~text
initial ids: [A, B, C]
edge: 0 -> 2     // A -> C
~~~

After reordering:

~~~text
newToOld = [2, 0, 1]
new ids  = [C, A, B]
oldToNew = [1, 2, 0]
~~~

The old edge `0 → 2` **must become `1 → 0`** if still stored by slot. Leaving `0 → 2` turns it into `C → B` — completely wrong.

If edges instead store `A → C` by logical ID, edges need not change on sort; only the `ID → slot` index must update so data is read at the new positions.

For systems with rich relationships and frequent layout changes, **stable IDs + an index to dense positions** can be simpler than remapping every slot-based link.

### 15.1. Cached Indices and Layout Versions

If a consumer caches `cachedIndex(id=307, slot=4)` and the store sorts, the cached slot becomes stale. You can:

- Retain only IDs across layout-changing operations.
- Re-query `idToIndex[id]` after sorting/compacting.
- Tag caches with `layoutVersion` and invalidate when the version changes.
- Use stable handles/generations for long-lived references.

**Version checks do not replace multithreaded synchronization**: a writer can still mutate layout between a reader's version check and its data read without locks, snapshots, or an appropriate concurrency protocol.

## 16. Ordering Data That Changes Over Time

If processing keys or usage locations change continuously, the new order goes stale quickly.

For example, an entity moves from cell `(0,0)` to `(10,10)`. A cell-sorted layout no longer accurately reflects cell groupings unless the entity's position is updated in an index or the store is re-sorted.

Strategies:

| Change pattern | Organization to consider |
| --- | --- |
| Mostly static data, very many scans | Sort/compact once and reuse |
| Periodic batch changes | Rebuild groups/indices at batch boundaries |
| Few entities change groups per pass | Update buckets or migrate affected entities |
| Many entities change groups constantly | Accept conditional scans or dynamic indices |
| Multiple consumers need different orders | Keep stable layout + separate views/indices |
| Output requires original order | Retain `originalIndex` to reconstruct outputs |

When moving items between groups, decide whether **output order matters**. A `swap-remove` in a bucket is fast but breaks relative ordering. If business order must remain stable, pick another method or maintain an explicit ordering key.

## 17. Partitioning, Batching, and Parallel Processing

Grouping by key often produces **independent ranges or buckets** assignable to workers:

~~~text
Kinds:
  MOVE   [0 .. 29999]
  HEAL   [30000 .. 54999]
  ATTACK [55000 .. 74999]
~~~

If each entity is processed independently without writing to uncontrolled shared state, the system can dispatch batches by range. Same-kind data allows workers to run a uniform kernel.

Three critical requirements apply:

1. **Data dependencies:** if two entities update a shared value, they cannot freely run in parallel just because they sit in different groups.
2. **Load balancing:** a group of 70,000 items dwarfs groups of 2,000; naively assigning one kind per worker leaves some workers idle and others overloaded.
3. **Split/merge overhead:** on small batches, scheduling, synchronization, and combining can cost more than the computation itself.

A large group can be split further into chunks, provided chunks uphold equivalence contracts when merging results or preserving order.

### 17.1. SIMD Is an Opportunity, Not a Default Outcome

A homogeneous group running linear arithmetic over primitive arrays creates favorable conditions for vectorization:

~~~java
for (int i = start; i < end; i++) {
    values[i] += delta;
}
~~~

Nevertheless, not every JVM, CPU, or loop automatically uses SIMD; branches, data dependencies, and floating-point semantics can inhibit optimization. **Grouping by key** can make loops easier to optimize, yet you must inspect generated code and measure performance rather than assuming vectorization occurred.

### 17.2. Does Cell Sorting Help Neighbor Queries?

Placing same-cell entities in a contiguous range helps locate candidates in a region, yet:

- You must identify the set of cells to inspect.
- Neighbor searches often require checking adjacent cells.
- Exact positions must still be checked for geometric predicates.
- Entities crossing cells require bucket/layout updates.
- Overcrowded cells can cause imbalance and huge candidate pairs.

A well-contracted spatial index can sometimes beat a one-off coordinate sort that merely assumes region queries will stay fast.

## 18. Choosing a Grouping Key from Access Traces and Real Workloads

Before changing layout, document:

1. **Who are the consumers?** Kind-based kernels, ID-lookup APIs, cell queries, or report exporters?
2. **Which fields does each consumer read?** Only `value`, or also IDs/metadata?
3. **What is the access order?** By ID, by cell, chronologically, or by component set?
4. **How many times per second?** Are there multiple passes over the same data?
5. **How often does data change?** Values changing, kinds changing, cells changing, rows added/removed?
6. **Is output order-dependent?** Is reordering semantically safe?
7. **If one consumer gains, do others lose?**
8. **What are the RAM and GC budgets** for permutations, column copies, and secondary indices?
9. **Does the working set fit in cache?** Locality optimizations on tiny datasets may yield negligible gains.
10. **Concurrency:** can a reader observe a layout currently being rebuilt?

Selection table:

| Workload | Approach to test | Caveats |
| --- | --- | --- |
| Three task types, many scan passes | Stable partition/buckets by type | Kind-change cost; business ordering |
| Many types, deterministic order needed | Sort `(kind, id)` | `O(n log n)`; copy or index |
| Mostly single-ID queries | ID-to-index/hash map | Reordering may not help |
| Spatial region queries | Cell buckets/spatial ordering | Movement updates; neighbor checks |
| Infrequent report needing another sort | Sorted view `order[]` | Indirect access |
| ECS systems needing component sets | Archetype/chunk or component queries | Archetype migrations |
| Large dataset reading few columns | SoA/columnar layout | Source conversion cost |
| Event order matters | Preserve source order, use secondary index | Never scramble business flow |

**Choose by evidence:** the right organization minimizes total cost while preserving data semantics.

## 19. Benchmarking Performance Reliably

To compare effectively, separate **correctness** from **speed**.

### 19.1. Verify Correctness First

With the same input, compare:

- Baseline processing in original order.
- Sorting by kind then processing per group.
- Sorting by cell then running cell-related tasks.
- Index view without moving data.

If every calculation is entity-independent, `Map<ID, Value>` results must match after equivalent updates. With floating-point sums whose addition order changes, establish error/precision tolerances; never assume bitwise equality across groupings.

### 19.2. Measure Preparation Cost Separately

Measure `Tprepare`:

- Key calculation time.
- Sort/bucket time.
- Gather/copy time.
- Map/secondary-index rebuild time.
- Bytes allocated and GC impact.

Then measure **per-pass processing time** on old and new layouts. Finally calculate full lifecycle time, including data changes and rebuilds.

### 19.3. Controlling Java Benchmarks

Use a tool like **JMH** when measuring small Java kernels. Ensure:

- Warm-up for JIT compilation and profiling.
- Multiple iterations/forks instead of relying on a single `System.nanoTime()` reading.
- Return values are consumed to prevent dead-code elimination.
- Data is prepared outside the measured region if isolating the hot loop.
- Identical multisets and kind/cell distributions across variants.
- Multiple dataset sizes, from cache-resident to exceeding cache.
- Same JVM version, CPU settings, and system conditions across comparisons.

CPU hardware counters, where supported, can test hypotheses: cache misses, instruction counts, branch misses, cycles, and memory bandwidth. Yet counters vary across architectures and cannot prove causation if multiple variables changed simultaneously.

### 19.4. Key Distribution Skew

A dataset where 90% of entities are kind `0` behaves very differently from one with three evenly distributed kinds. One huge group leaves other groups offering little benefit; many tiny groups raise kernel launch and partitioning overhead.

Likewise, dense spatial cells create large candidate sets despite good layout. Benchmarks should reflect **realistic key distributions**, not just element counts.

## 20. Common Pitfalls

**Pitfall 1 — Sorting because "closer together is always faster."** Ignoring workload, sort cost, and reuse count.

**Pitfall 2 — Grouping by kind when operation order matters.** Reordering corrupts business state.

**Pitfall 3 — Sorting a single SoA column.** IDs and attributes misalign. Always share one permutation.

**Pitfall 4 — Forgetting to rebuild `idToIndex` after a physical sort.** ID lookups return stale slots and read wrong entities.

**Pitfall 5 — Holding dense slot references across reorders.** Remap via `oldToNew`, re-resolve by ID, or invalidate caches.

**Pitfall 6 — Treating row-major sort as Euclidean distance sorting.** A 1D ordering is only a spatial locality heuristic.

**Pitfall 7 — Failing to keep layout synchronized with kind/cell changes.** Grouping assumptions become invalid.

**Pitfall 8 — Assuming a sorted view gives the same locality as a physical sort.** Views still perform indirect, potentially scattered reads.

**Pitfall 9 — Measuring the post-sort loop without sorting cost.** Full-pipeline execution may actually be slower.

**Pitfall 10 — Concluding SoA/JIT always triggers SIMD.** Verify on the target compiler and hardware.

**Pitfall 11 — Optimizing one consumer at every other consumer's expense.** Measure the whole pipeline across access patterns.

**Pitfall 12 — Using `ConcurrentHashMap` and assuming multiple SoA columns are thread-safe during reordering.** A thread-safe map does not synchronize a multi-array snapshot.

**Pitfall 13 — Skipping duplicate-ID and permutation validation.** Gather can silently drop or duplicate rows.

**Pitfall 14 — Comparing results via `Map<ID, Value>` when output order is part of the contract.** Tests must check ordering whenever consumers rely on it.

## 21. Practice Exercises

### 21.1. Exercise 1 — Choosing Keys by Consumer

Given:

~~~text
ID   kind   cellX   cellY
11   MOVE      0       0
22   HEAL      5       0
33   MOVE      0       1
44   ATTACK    0       0
55   HEAL      5       1
66   MOVE      1       0
~~~

Design an appropriate ordering for:

1. A system processing only `MOVE` hundreds of times.
2. A system querying entities cell by cell.
3. An API querying any single ID.
4. A report requiring ascending ID order.
5. A scenario serving all four consumers.

**Hint:** the `MOVE` system can use kind-based buckets; region queries use spatial buckets; the API uses an ID-to-index map; the report uses a sorted view. For multiple consumers, one physical layout plus secondary indices can beat constant physical reordering.

### 21.2. Exercise 2 — Hand-Tracing Stable Partition

~~~text
keys = [2, 0, 1, 0, 2, 1, 0]
~~~

Compute `counts`, `starts`, and `newToOld` using stable counting partition for kinds `0, 1, 2`.

**Hint:**

~~~text
counts = [3, 2, 2]
starts = [0, 3, 5]

newToOld = [1, 3, 6, 2, 5, 0, 4]
keys after gather = [0, 0, 0, 1, 1, 2, 2]
~~~

### 21.3. Exercise 3 — Keeping Columns Aligned During Sort

Initially:

~~~text
ids     = [A, B, C, D]
kinds   = [2, 0, 1, 0]
values  = [9, 5, 7, 2]
~~~

Sort by `(kind, id)`. Write `newToOld`, `oldToNew`, the sorted columns, and the new `idToIndex`.

**Hint:**

~~~text
newToOld = [1, 3, 2, 0]
oldToNew = [3, 0, 2, 1]

ids     = [B, D, C, A]
kinds   = [0, 0, 1, 2]
values  = [5, 2, 7, 9]

idToIndex = {B:0, D:1, C:2, A:3}
~~~

### 21.4. Exercise 4 — Calculating the Break-Even Point

Suppose an application has:

~~~text
Tprepare = 20 ms
Told     = 8 ms per pass
Tnew     = 5 ms per pass
~~~

Find the minimum integer number of passes so total post-sort time is **strictly less** than pre-sort time. Then add a 2 ms/pass penalty for another consumer that lost locality and recalculate.

**Hint:** for the primary consumer alone, we need `20 + 5k < 8k`, so `k > 20/3`, giving minimum integer `7` passes. With the secondary consumer costing 2 ms/pass, total post-sort time is `20 + 7k`, requiring `k > 20`, or at least `21` passes.

### 21.5. Exercise 5 — Space and Indexing

Entities have positions:

~~~text
E1 = (0.1, 0.1)
E2 = (1.9, 0.1)
E3 = (0.2, 1.8)
E4 = (9.0, 9.0)
~~~

Partition space into unit-size grid cells; compute `cellX=floor(x)` and `cellY=floor(y)`, and list entities per cell.

Then answer:

- When querying radius 2 around E1, which cells must be checked?
- Does sorting by `(cellY,cellX)` replace exact distance checks?
- When E1 moves to `(2.1,0.1)`, which indices must be updated?
- What advantage do per-cell buckets have over re-sorting all entities on every move?

**Hint:** spatial buckets only select candidates; exact distance checks remain necessary, especially near cell boundaries. Moving an entity updates bucket membership or its slot in a sorted layout.

### 21.6. Exercise 6 — Proving Order-Independent Outputs

Using `LocalityOrderingDemo` from Section 10, add entities with varied kinds and cells. Compare the baseline against kind-sorted updates via `Map<Long, Double>`.

Next, replace the kernel with an **order-dependent** operation, such as a non-associative update to a shared value. Observe why sorting alters the output and state the conditions for valid reordering.

**Hint:** not every batch operation commutes. If each item updates shared state under order-dependent rules, you cannot reorder without defining combination rules or synchronization boundaries.

## 22. Self-Check Questions

1. How do spatial locality and temporal locality differ?
2. Why does the CPU cache make data placement and access order matter?
3. How do processing-key ordering and usage-location ordering differ in optimization goal?
4. When does grouping by kind break business semantics?
5. What complexity can a stable partition over a small key domain achieve?
6. Why is sorting `kinds[]` alone in SoA wrong?
7. How do `newToOld` and `oldToNew` differ?
8. How does a view sort differ from a physical sort in movement cost and locality?
9. Why does row-major spatial sorting not guarantee all nearby points are adjacent in the array?
10. When can sorting data once pay off across hundreds of scan passes?
11. How do component additions/deletions affect ECS archetype layouts?
12. Why can the same entity sit at different slots across separate component stores?
13. If relationships store dense indices, what must happen after reordering?
14. Why does mutating `kind` or `cell` invalidate a previous grouping?
15. Which metrics must be measured beyond hot-loop runtime?
16. Why does reducing `switch` statements alone not prove the branch predictor was a bottleneck?
17. In multi-consumer systems, which layout strategy avoids constant physical reordering?
18. Which tests prove sorting did not alter data keyed by ID?

## 23. Summary

**Ordering by processing key** co-locates entities sharing a kernel or rule, potentially reducing branches in hot loops and enabling batching. **Ordering by usage location** co-locates records frequently accessed together, such as entities in the same spatial region or vertices commonly traversed consecutively in a graph. Both aim to boost locality, yet may optimize for competing consumers.

To reorder safely, preserve **ID-keyed data contracts**, apply a **shared permutation** across all SoA columns, update `ID → slot` and any slot-based references — or choose a sorted view that leaves data in place. When grouping keys or usage locations change, update indices, rebuild layouts, or adopt a strategy requiring less reorganization.

In **Data Oriented Programming**, establish access patterns, ownership, access frequencies, and ordering requirements **before sorting**. AoS, SoA, ECS, batching, SIMD, and spatial ordering are tools to balance clarity, correctness, memory, and performance. Keep an optimization only when **measured net benefits** exceed preparation, maintenance, and cross-consumer costs.
