# Keeping Multiple Arrays Index-Synchronized in Columnar Layouts

In **Data-Oriented Programming (DOP)**, data is often organized to match its processing operations. A common choice is **Structure of Arrays (SoA)**: instead of storing one object per record, you store each field in its own array. For example, measurement data might be stored as `entityId[]`, `timestamp[]`, `value[]`, and `present[]`. When a computation needs only the `value[]` column, it can iterate contiguously without reading other fields.

In exchange, the arrays must always describe **the same set of records in the same row order**. If you sort `timestamp[]` and forget to sort `value[]`, a value gets paired with the wrong entity. If you remove a row from `entityId[]` without removing the same row from the other columns, the data loses consistency even though each individual array remains valid in type and length.

This lesson belongs to the **Java and JVM** chapter of the `DATA_ORIENTED_PROGRAMMING` module. Data-centric thinking clarifies contracts, reduces shared mutable state, and separates processing from data models. When using columnar layouts to improve locality, ECS, batch processing, or SIMD, you need strict rules to **keep indexes synchronized across every data lifecycle operation**.

After this lesson, you will be able to:

1. Explain the invariant "same index means same record" in SoA.
2. Distinguish **stable business IDs** from **physical row indexes** in arrays.
3. Update multiple columns properly during append, update, remove, permute, sort, filter, and compact operations.
4. Preserve missing-value state accurately using a validity column or bitmap.
5. Design a Java 17 class encapsulating the arrays so callers cannot mutate columns out of alignment.
6. Weigh copy costs, index maps, synchronization, and snapshots under multithreading.

## 1. Columnar Layout and the Synchronization Invariant

Suppose we have three records:

```text
entityId[]  = [101, 102, 103]
timestamp[] = [1000, 1001, 1002]
value[]     = [12.5,   0,   8.0]
present[]   = [true, false, true]

row 0 -> (101, 1000, 12.5, true)
row 1 -> (102, 1001,    0, false)
row 2 -> (103, 1002,  8.0, true)
```

**Core invariant:** at every index `i` within the active data range, all columns belong to the same logical record:

\[
row(i) = (entityId[i], timestamp[i], value[i], present[i])
\]

If the active row count is `size`, every column must have at least `size` accessible elements. Elements from `0` to `size - 1` must be synchronized; trailing spare capacity does not belong to logical data.

### 1.1. Same Index Does Not Mean Same Data Semantics

Each column has its own type and contract:

| Column | Example Type | Contract |
| --- | --- | --- |
| `entityId[]` | `int[]` or `long[]` | Stable logical ID, unique within the specified scope. |
| `timestamp[]` | `long[]` | Timestamp in consistent units, e.g., epoch milliseconds. |
| `value[]` | `double[]` | Measured value; meaningful only when `present[i]` is true. |
| `present[]` | `boolean[]` or bitmap | Distinguishes "no data" from a valid value of 0. |

`value[i] == 0` is not enough to conclude data is missing. If `present[i] == false`, the numeric slot may hold a default or meaningless value; if `present[i] == true`, `0` can be a valid measurement.

### 1.2. Equal Lengths Are Necessary, Not Sufficient

If all four arrays have length 100,000, that does not prove row 20,000 in each column belongs to the same entity. Arrays may have been sorted in different orders while coincidentally keeping identical lengths.

Therefore, the contract must preserve all of:

- **Same row range:** `0 <= i < size`.
- **Same row mapping:** all columns undergo the exact same permutation or filter.
- **Same lifecycle:** append/remove/compact update all columns as one logical operation.
- **Same version:** consumers must not read one column from an old state and another from a new state.
- **Same ownership:** external code must not directly mutate an individual array if doing so can break invariants.

## 2. Stable IDs Differ from Row Indexes

This is one of the most important distinctions when working with SoA.

- **Logical ID** identifies an entity/record over time. For instance, `entityId = 103` remains entity 103 after the data is reordered.
- **Row index** is the record's current position in the arrays. After sorting, filtering, or compaction, a row index can change.

Example:

```text
Before reorder:
row:       0    1    2
entityId: 101  102  103

After reorder by descending timestamp:
row:       0    1    2
entityId: 103  102  101
```

Entity 103 is still entity 103; only its physical slot changed. Never treat a row index as a durable long-lived ID when reorder or removal operations can occur.

### 2.1. When Do You Need an ID → Row Lookup Map?

If you frequently look up an entity by ID, you can maintain a secondary index:

`rowById: entityId -> rowIndex`

On append, insert the ID/row pair. On swap-remove, update the row of the entity moved into the vacated slot. On stable remove or reorder, update shifted rows. A secondary index speeds up lookups, but is another structure that must be kept synchronized.

| Strategy | ID Lookup Cost | Cost After Reorder/Remove |
| --- | --- | --- |
| Scan `entityId[]` | `O(N)` | No secondary index needed. |
| `HashMap<ID, row>` | Near `O(1)` average | Must update map entries for shifted rows. |
| ID with slot/generation + sparse index | Fast slot-based lookup | Must manage generations and slot reuse. |

Do not create a `HashMap` just because "lookups are faster" if the program almost always scans sequentially. It consumes memory, allocations, and adds another invariant. Choose based on actual ID query frequency.

### 2.2. Generational Handles in Entity Systems

In ECS, an ID may consist of an `index` and a `generation`. When a slot is reused, the generation increments so stale handles cannot accidentally point to a new entity. The row index in SoA remains a physical position; it does not replace logical handles. If a mapping table changes rows, stable handles must still resolve to the current slot.

## 3. Modeling SoA Safely in Java

Java has no automatic SoA syntax for a record. With:

```java
record Measurement(int entityId, long timestamp, double value) {}
Measurement[] rows = new Measurement[100_000];
```

In standard Java 17, `Measurement[]` is an array of references to `Measurement` objects; it does not automatically lay out all `entityId`s, then all `timestamp`s, then all `value`s contiguously. If you want primitive columns, you must organize them explicitly:

```java
int[] entityIds = new int[100_000];
long[] timestamps = new long[100_000];
double[] values = new double[100_000];
boolean[] present = new boolean[100_000];
```

### 3.1. Encapsulate Columns Inside One Abstraction

Do not expose four mutable arrays for multiple modules to mutate directly:

```java
// Easy to break invariants:
public int[] entityIds;
public long[] timestamps;
public double[] values;
public boolean[] present;
```

One module might sort `timestamps` alone while another removes elements from `values` alone. It is better to encapsulate the arrays inside a type providing **logical-row** operations: `append`, `removeAt`, `reorder`, `readingAt`, `findRowById`. Internal arrays are accessed only through the abstraction that owns the invariant.

### 3.2. Capacity Differs from Size

Arrays often hold greater capacity than the current active row count to reduce reallocations:

```text
capacity = 8
size     = 5

index:      0  1  2  3  4 | 5  6  7
logical:    [ active rows ] [ spare capacity ]
```

Only rows from `0` to `size - 1` belong to active data. Every business loop must stop at `size`, not `array.length`. On append, ensure all columns have sufficient capacity before incrementing `size`.

### 3.3. Missing Values: Boolean Column vs. Bitmap?

Two common options:

- `boolean[] present`: readable, one flag per row; actual physical size is JVM-dependent, but manipulation is straightforward.
- `BitSet` or `long[]` bitmap: packs flags into bits, saving memory; however, removal, shifting, and permutation require bit-level operations.

When reordering, validity flags must undergo the exact same permutation as numeric columns. When removing, removed rows' bits must shift/compact alongside data. Never let a new `value[i]` pair with an old `present[i]`.

## 4. Row-Mutating Operations Must Update All Columns

### 4.1. Append

Appending a logical record appends to **every column** at the same index `size`, and only then increments `size`:

```text
row = size
entityId[row]  = id
timestamp[row] = time
value[row]     = reading or default value
present[row]   = whether reading is present
size = size + 1
```

This ordering matters: if `size` incremented first and a write failed, consumers could observe a half-written row. Before writing, validate inputs and grow capacity for all arrays.

### 4.2. Updating a Single Field

If only `value[row]` is updated, other columns do not move, yet presence state must be updated in the same operation:

- New value is `null`/missing: write default value and set `present[row] = false`.
- New value is 0: write `0` and set `present[row] = true`.
- New value is another number: write number and set `present[row] = true`.

Do not expose these two steps to concurrent readers if they could observe an intermediate state. Use appropriate locking or snapshot/publication.

### 4.3. Stable Remove

Removing row `r` while preserving relative order of remaining rows:

```text
Before:
ids   = [101, 102, 103, 104]
value = [  1,   2,   3,   4]

remove row 1:
ids   = [101, 103, 104]
value = [  1,   3,   4]
```

Every column must left-shift the exact same slice. The cost is `O(N-r)` per column. Calling `removeAt` repeatedly in a large batch can shift a huge total number of elements.

### 4.4. Swap-Remove

If row order does not matter, you can copy the last row into the removed slot and decrement `size`:

```text
Before:
ids   = [101, 102, 103, 104]
value = [  1,   2,   3,   4]

remove row 1 via swap-remove:
ids   = [101, 104, 103]
value = [  1,   4,   3]
```

This operation can be `O(1)` for a fixed number of columns, but **alters order**. Any secondary `ID -> row` index must update the row of the last entity that was moved into the vacated slot. Never use swap-remove if order is part of the contract.

### 4.5. Sort and Reorder

Sorting by `timestamp` must produce a new row order and apply that exact same order across all columns. Two approaches:

1. Build a permutation `order[newRow] = oldRow`, then rebuild all columns according to that permutation.
2. Use a row-swapping sort algorithm where every swap swaps across all columns and updates related secondary indexes.

Never sort individual columns separately. If stability, tie-breaking, or preserving original order on equal keys is required, define it in the comparator.

### 4.6. Filter and Compact

Filtering retains rows matching a predicate. An efficient approach builds a mask/bitmap or runs a single pass with two cursors:

- `read`: scans source rows.
- `write`: next slot where a retained row is written.

If row `read` is kept, copy **all columns** to `write` when the two indexes differ, then increment `write`. Finally, set `size = write` and clear trailing slots if needed. This preserves relative order and typically requires a single read pass.

### 4.7. Batch Update

If many rows must be deleted or filtered, collecting conditions into a batch and compacting once is usually much cheaper than repeated stable removes. However, if commands or operations depend on order, never batch or reorder arbitrarily. Clearly define retained rows, output order, and secondary indexes to update.

## 5. Permutation Is the Shared Contract Across All Columns

A permutation expresses the new row order in terms of old row indexes:

```text
order = [2, 0, 1]

new row 0 takes old row 2
new row 1 takes old row 0
new row 2 takes old row 1
```

Applied to columns:

```text
Before:
ids       = [101, 102, 103]
timestamp = [1000, 1001, 1002]
value     = [  12,   20,   30]

After same permutation [2, 0, 1]:
ids       = [103, 101, 102]
timestamp = [1002, 1000, 1001]
value     = [  30,   12,   20]
```

**The invariant is preserved** because every column uses the exact same `order`. If only `ids` changed to `[103, 101, 102]` while `value` stayed unchanged, the data would become corrupted even though each array still has three elements.

### 5.1. Validate Permutations Before Applying

A valid permutation of `N` rows must:

- Have length exactly `N`.
- Have every index in `[0, N)`.
- Contain each index exactly once.

If an index is duplicated, one row is duplicated and another is dropped. If an index is missing or out of bounds, the operation can fail or corrupt data. Validate before writing into published state.

### 5.2. Computing a Permutation Separately from Sorting Data

You can sort an index array using a multi-column comparator, then apply that permutation to the entire SoA. This separates **ordering decisions** from **data movement**. However, the permutation array consumes memory, and index sorting can cause boxing if using `Integer[]` or collections. At large scale, consider primitive index sorting or direct row-wise sorting.

## 6. Java 17 Example: An SoA Class Keeping Synchronization Across Append, Reorder, and Remove

The example below uses `int[]`, `long[]`, `double[]`, and `boolean[]` arrays. It illustrates appending a row by writing all columns before incrementing `size`, distinguishing missing measurements from `0.0`, validating a permutation before applying it uniformly across all columns, stable removal by shifting all columns together, and keeping internal arrays private.

### 6.1. Standalone Java 17 Code

```java
import java.util.Arrays;
import java.util.Objects;
import java.util.OptionalDouble;

public final class SynchronizedColumnsDemo {
    static final class Measurements {
        private int[] entityIds;
        private long[] timestamps;
        private double[] values;
        private boolean[] present;
        private int size;

        Measurements(int initialCapacity) {
            if (initialCapacity < 0) {
                throw new IllegalArgumentException("Negative capacity");
            }
            entityIds = new int[initialCapacity];
            timestamps = new long[initialCapacity];
            values = new double[initialCapacity];
            present = new boolean[initialCapacity];
        }

        int size() {
            return size;
        }

        void append(int entityId, long timestamp, Double reading) {
            if (entityId <= 0 || timestamp < 0) {
                throw new IllegalArgumentException("Invalid ID/timestamp");
            }
            if (findRowById(entityId) >= 0) {
                throw new IllegalArgumentException("Duplicate ID: " + entityId);
            }

            int nextSize = Math.addExact(size, 1);
            ensureCapacity(nextSize);

            // Write all columns at the same row; increment size only after writes complete.
            entityIds[size] = entityId;
            timestamps[size] = timestamp;
            if (reading == null) {
                values[size] = 0.0;
                present[size] = false;
            } else {
                values[size] = reading;
                present[size] = true;
            }
            size = nextSize;
        }

        private void ensureCapacity(int required) {
            if (required <= entityIds.length) {
                return;
            }
            long grown = entityIds.length == 0
                ? 1L
                : (long) entityIds.length + (entityIds.length >> 1) + 1L;
            int newCapacity = (int) Math.min(
                Integer.MAX_VALUE, Math.max((long) required, grown));

            // Allocate all new arrays before replacing active references.
            int[] newIds = Arrays.copyOf(entityIds, newCapacity);
            long[] newTimestamps = Arrays.copyOf(timestamps, newCapacity);
            double[] newValues = Arrays.copyOf(values, newCapacity);
            boolean[] newPresent = Arrays.copyOf(present, newCapacity);

            entityIds = newIds;
            timestamps = newTimestamps;
            values = newValues;
            present = newPresent;
        }

        int findRowById(int entityId) {
            for (int row = 0; row < size; row++) {
                if (entityIds[row] == entityId) {
                    return row;
                }
            }
            return -1;
        }

        int entityIdAt(int row) {
            Objects.checkIndex(row, size);
            return entityIds[row];
        }

        long timestampAt(int row) {
            Objects.checkIndex(row, size);
            return timestamps[row];
        }

        OptionalDouble readingAt(int row) {
            Objects.checkIndex(row, size);
            return present[row]
                ? OptionalDouble.of(values[row])
                : OptionalDouble.empty();
        }

        void setReadingAt(int row, Double reading) {
            Objects.checkIndex(row, size);
            if (reading == null) {
                values[row] = 0.0;
                present[row] = false;
            } else {
                values[row] = reading;
                present[row] = true;
            }
        }

        void removeAt(int row) {
            Objects.checkIndex(row, size);
            int moved = size - row - 1;
            if (moved > 0) {
                System.arraycopy(entityIds, row + 1, entityIds, row, moved);
                System.arraycopy(timestamps, row + 1, timestamps, row, moved);
                System.arraycopy(values, row + 1, values, row, moved);
                System.arraycopy(present, row + 1, present, row, moved);
            }

            int last = --size;
            entityIds[last] = 0;
            timestamps[last] = 0L;
            values[last] = 0.0;
            present[last] = false;
        }

        // order[newRow] = oldRow
        void reorder(int[] requestedOrder) {
            Objects.requireNonNull(requestedOrder, "order");
            int[] order = requestedOrder.clone();
            if (order.length != size) {
                throw new IllegalArgumentException("Permutation has wrong length");
            }

            boolean[] seen = new boolean[size];
            for (int oldRow : order) {
                if (oldRow < 0 || oldRow >= size || seen[oldRow]) {
                    throw new IllegalArgumentException(
                        "Invalid or duplicate permutation index: " + oldRow);
                }
                seen[oldRow] = true;
            }

            int[] newIds = new int[entityIds.length];
            long[] newTimestamps = new long[timestamps.length];
            double[] newValues = new double[values.length];
            boolean[] newPresent = new boolean[present.length];

            for (int newRow = 0; newRow < size; newRow++) {
                int oldRow = order[newRow];
                newIds[newRow] = entityIds[oldRow];
                newTimestamps[newRow] = timestamps[oldRow];
                newValues[newRow] = values[oldRow];
                newPresent[newRow] = present[oldRow];
            }

            // Publish new column set after all arrays are constructed.
            entityIds = newIds;
            timestamps = newTimestamps;
            values = newValues;
            present = newPresent;
        }
    }

    public static void main(String[] args) {
        Measurements rows = new Measurements(2);
        rows.append(101, 1_000L, 12.5);
        rows.append(102, 1_001L, null);
        rows.append(103, 1_002L, 0.0);

        rows.reorder(new int[] {2, 0, 1});
        if (rows.entityIdAt(0) != 103 ||
            rows.entityIdAt(1) != 101 ||
            rows.entityIdAt(2) != 102) {
            throw new AssertionError("Reorder corrupted IDs");
        }
        if (rows.readingAt(0).orElseThrow() != 0.0 ||
            rows.readingAt(2).isPresent()) {
            throw new AssertionError("Lost missing/zero distinction");
        }

        rows.removeAt(1);
        if (rows.size() != 2 ||
            rows.entityIdAt(0) != 103 ||
            rows.entityIdAt(1) != 102 ||
            rows.readingAt(1).isPresent()) {
            throw new AssertionError("Remove misaligned columns");
        }

        System.out.println(rows.entityIdAt(0)); // 103.
        System.out.println(rows.readingAt(0));  // OptionalDouble[0.0].
        System.out.println(rows.readingAt(1));  // OptionalDouble.empty.
    }
}
```

### 6.2. Why Does `size` Increment Only After Writing All Columns?

`append` validates ID and timestamp, checks for duplicate IDs, computes `nextSize`, and ensures capacity first. Then it writes all four columns at the same row before updating `size`. Readers relying on `size` will not treat a partially written slot as a valid row.

`ensureCapacity` allocates all new arrays into local variables before reassigning fields. If an allocation fails, old references remain intact. Only once all new arrays are constructed do the reference assignments complete the capacity change.

This protects **logical consistency for a single owning thread**; it does not make the class thread-safe. Multiple threads concurrently calling `append`, `removeAt`, or `reorder` still require synchronization.

### 6.3. Why Does `reorder` Build a New Column Set?

`reorder` validates the permutation first, then allocates four new arrays and copies every column using the same `oldRow`. Only once construction finishes does it swap the active column references. This prevents a validation error from leaving active data half-reordered.

It requires temporary memory roughly equal to active column storage and performs `O(N)` reads/writes per column. For very large datasets, an in-place cycle-following permutation algorithm reduces temporary memory, though cycles must be handled carefully and all columns updated together.

### 6.4. Limitations of This Example

- `findRowById` performs an `O(N)` linear scan to keep the example short and avoid a secondary index. Systems with frequent lookups should consider an ID → row map.
- `reorder` accepts an already-built permutation; it does not implement sorting itself.
- `boolean[]` illustrates validity; if using a bitmap, remove/reorder operations must shift bits in lockstep.
- The class assumes single-thread ownership. Internal arrays must never be shared directly with external writers.
- IDs in the example are positive and unique within the current set; real ECS implementations may require generational handles.

## 7. Sorting, Filtering, and Compacting Multiple Columns

### 7.1. Sorting by One Column While Keeping Other Columns Aligned

Suppose you want to sort by ascending `timestamp`. You can:

1. Create an `order` array of indexes `0..size-1`.
2. Sort `order` by `timestamp[order[i]]`, using `entityId` as a tie-breaker if needed.
3. Call `reorder(order)` so all columns move together.

Example building a permutation with wrappers at moderate scale:

```java
import java.util.Arrays;
import java.util.Comparator;

Integer[] boxedOrder = new Integer[size];
for (int i = 0; i < size; i++) {
    boxedOrder[i] = i;
}
Arrays.sort(boxedOrder,
    Comparator.comparingLong((Integer row) -> timestamps[row])
              .thenComparingInt(row -> entityIds[row]));
```

This snippet only illustrates how to compute the ordering; it uses `Integer[]` and a comparator, introducing boxing and indirection. For large datasets, consider a primitive index sort or direct row-based sort strategy. Either way, **the final output must be a permutation applied uniformly across all columns**.

### 7.2. Stable Filter Using Read/Write Cursors

Example filtering to retain valid measurements:

```java
int write = 0;
for (int read = 0; read < size; read++) {
    if (!present[read]) {
        continue;
    }
    if (write != read) {
        entityIds[write] = entityIds[read];
        timestamps[write] = timestamps[read];
        values[write] = values[read];
        present[write] = present[read];
    }
    write++;
}
size = write;
```

The loop preserves relative order among retained rows. In production classes, this belongs inside a private method or an abstraction's filter API so callers cannot compact just one column. You can clear trailing slots after updating `size`; for primitive arrays, clearing mainly aids clarity and avoids mistaking stale values for active rows.

### 7.3. Swap-Remove and Secondary Indexes

If `rowById` maps ID → row and row `r` is deleted by moving the last row into `r`, after copying all columns:

1. Capture `movedId = entityIds[last]` before overwriting.
2. Update `rowById.put(movedId, r)`.
3. Remove the deleted ID's entry.
4. Decrement `size`.

If using stable remove, every ID at rows after `r` gets a new row; the map must be updated for the entire shifted suffix. This is one reason secondary indexes are not free.

## 8. Bitmaps and Missing State in Columnar Layouts

With `boolean[]`, each row has an easily accessible presence value. With `BitSet`, flags are packed into bits. Either way, validity must be treated as a **synchronized logical column**.

When using `BitSet`:

- Append present value: `present.set(row)`.
- Append missing value: `present.clear(row)`.
- Reorder: build a new bitmap and set bit `newRow` according to bit `oldRow`.
- Stable remove: must shift subsequent bits left; you cannot just call `clear(row)` and leave other bits untouched.
- Compact/filter: copy bits only for retained rows.

Never assume `BitSet` automatically shifts indexes when a row is deleted. `clear(row)` only clears that single bit; bits at `row + 1` and beyond stay in place.

### 8.1. Default Values Do Not Replace Validity

Java initializes primitive arrays with 0/false. Using `double[] values` alone cannot distinguish whether `values[i] == 0.0` is an actual measurement of 0, an unwritten row, a deleted row not yet cleared, or spare capacity beyond `size`.

A validity column and `size` distinguish these states. Contracts may choose `NaN` as a sentinel in some numeric domains, but only if `NaN` is never valid data and all operations handle the sentinel consistently. Bitmaps usually express presence more cleanly.

## 9. Synchronization When Multiple Threads Read/Write

Preserving cross-column invariants on a single thread is insufficient when concurrent readers and writers exist.

### 9.1. Why `volatile size` Alone Is Not Enough

Suppose a writer replaces `entityIds`, then `timestamps`, then `values`, and finally updates `size`. If a reader interleaves, it can observe the new `entityIds` paired with the old `timestamps`. A single `volatile size` does not turn four reference assignments into an atomic operation.

Common solutions:

- **Single-writer ownership:** a single thread mutates structures; readers run after a barrier.
- **Lock:** guards all operations across all columns; readers and writers share the same lock.
- **Immutable snapshot:** builds a complete new state and publishes a single reference; readers hold that snapshot for their entire pass.
- **Double buffering:** writer writes to an inactive column set, then swaps the active snapshot at a synchronization point.

### 9.2. Publishing a Snapshot via a Single Reference

A design can use `volatile State current`, where `State` holds fully constructed arrays that are never modified after publication. The writer constructs a new `State` and assigns `current = next`; readers load `State snapshot = current` once and read all columns from that snapshot. Java Memory Model rules for `volatile` references publish prior writes to readers, but **do not make arrays automatically immutable**: if the writer keeps mutating published arrays, races still occur.

### 9.3. Partitioning by Row

If per-row calculations are independent, row ranges can be partitioned into disjoint slices. Each worker writes only indexes within its partition. However:

- No worker may sort or compact whole arrays while other workers are reading.
- Global appends or removals require a barrier or separate phase.
- Any secondary index updates must follow a synchronization policy.
- Multiple workers writing different columns of the same row still require clear ownership or merge rules.

**Command buffers or batches** can accumulate structural change intents and apply them at a barrier, though they do not replace ownership and synchronization for value writes.

## 10. Performance Optimization and Synchronization Overhead

SoA helps contiguous column scans, yet every structural operation must maintain multiple arrays. Evaluate both read costs and mutation costs:

| Operation | Typical Cost | Factors to Measure |
| --- | --- | --- |
| Single-column scan | `O(N)` over one primitive array | Cache locality, bandwidth, SIMD/JIT. |
| Append | Amortized `O(1)` within capacity | Resize frequency and number of columns copied. |
| Stable remove | `O(N-r)` per column | Shifted row count and column count. |
| Swap-remove | `O(1)` for fixed columns | Whether reordering is allowed; ID map update cost. |
| Reorder | `O(N × C)` for `C` columns | Temporary memory, bytes copied, allocation/GC. |
| Stable filter/compact | `O(N × C)` | Retention ratio, bytes moved. |
| ID lookup by scan | `O(N)` | Lookup frequency and dataset size. |
| Lookup via map | Near `O(1)` average | Index memory, cache misses, map update cost. |
| Snapshot | Often `O(N × C)` if deep-copying columns | Peak heap and snapshot frequency. |

### 10.1. Multi-Column Cost Scales with Field Count

If there are 20 columns, a reorder operation must maintain all 20 columns. Missing even one rarely used column corrupts data. You can group columns by **lifecycle and row key**: columns belonging to the same entity must reside in the same abstraction or share the same permutation mechanism.

Not all data in a system needs the same SoA. Some parts may be entity tables, others append-only logs, others secondary indexes. What matters is identifying **relational keys** and how regions stay synchronized.

### 10.2. Batch Updates Can Be Cheaper Than Individual Updates

If 10,000 rows out of 1 million must be deleted:

- Calling `removeAt` 10,000 times can shift the same elements repeatedly.
- Building a keep/delete mask and compacting once can scan and copy retained rows in one pass.

However, batching requires memory for masks/permutations and introduces latency before changes take effect. If contracts demand every deletion take effect immediately, you cannot defer it solely for prettier benchmarks.

### 10.3. SoA, Cache Locality, and SIMD

When a system needs only `values[]`, SoA avoids loading `entityIds[]` and `timestamps[]` in the hot loop. Contiguous primitive data can improve cache-line utilization and assist JIT auto-vectorization. However, if operations almost always need every field of a row, another layout may fit better.

SIMD processes multiple values in one instruction; it does not fix index misalignment. If `values[i]` is paired with the wrong `entityIds[i]`, vectorization merely computes wrong answers faster. **Row-relationship correctness must be proven before optimizing loops.**

## 11. Testing Invariants Across Every Operation

A test suite must verify not only element counts, but also **cross-column relationships**:

1. Append: every column holds the right data at the new row; `size` increases by exactly one.
2. Capacity growth: existing rows remain unchanged after all arrays grow.
3. Duplicate ID: rejected per contract without altering `size` or existing rows.
4. Set reading: `null`/missing differs from 0; validity column updates alongside value column.
5. Stable remove: all rows after the removed index shift together; remaining relative order is preserved.
6. Swap-remove: last row moves into the exact slot across all columns; ID map updates.
7. Reorder: valid permutation applies identically across all columns.
8. Invalid permutation: wrong length, out-of-range index, or duplicate index is rejected before active state changes.
9. Filter: retains only rows matching the predicate, with keys aligned across columns.
10. Snapshot: changes to source or new state do not alter old snapshots beyond contract.
11. Concurrency: readers never observe columns from two different versions.
12. Index map: every ID points to the right row after append/remove/reorder/compact.

### 11.1. Cross-Checking by ID

In tests, maintain a simple reference model such as `Map<Integer, ExpectedRow>` or an immutable `List<Measurement>`. After each random operation (append, remove, reorder, update), read the SoA row by row and compare against the reference model by **entity ID**, not merely by row index. This catches permutation bugs that length checks miss.

When using property-based testing, generate random operation sequences with a recorded seed so failures are reproducible. After every operation, verify invariants and all IDs/values. When a test fails, save the seed and command sequence for reproduction.

### 11.2. Boundary Cases

- Empty arrays, capacity 0, and first append.
- Removing first, middle, last, and sole remaining row.
- Identity reorder `[0, 1, 2, ...]` and reverse order.
- Reorder with duplicates, missing indexes, or negative indexes.
- All missing values; all present values; `0` values interleaved with missing values.
- Capacity growth triggered exactly on append.
- IDs at numeric type limits; negative or out-of-domain timestamps.
- Snapshots with active readers; writer publishing a new version while readers hold the old version.

## 12. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Sorting each array independently | Fields no longer match the same record | Sort a permutation and apply it to all columns. |
| Only checking that arrays have equal length | Rows may still be misaligned in content | Cross-check via stable IDs and reference data. |
| Using row index as a long-term ID | Remove/reorder makes references point to wrong entity | Use stable IDs/handles mapped to current rows. |
| Removing from one column but forgetting validity column | `0` and missing values get confused | Treat validity as part of the same logical record. |
| Incrementing `size` before writes finish | Readers may observe incomplete rows | Write all columns first, commit `size` last. |
| Exposing public arrays | Callers mutate one column individually | Encapsulate and expose row/batch APIs. |
| Repeatedly calling stable remove | Shifts data repeatedly, wastes bandwidth | Batch filter/compact in one pass when semantics allow. |
| Using swap-remove when order matters | Business ordering is destroyed | Choose stable remove or keep a sequence key. |
| Maintaining an ID map without updating on reorder | Lookups return wrong rows | Update map atomically with operation or rebuild after batch. |
| Using `volatile size` to synchronize multiple columns | Readers may observe array references from different versions | Lock or publish a single snapshot reference. |
| Using `BitSet` and only calling `clear(row)` on delete | Bits after the deleted row become misaligned | Shift/rebuild bitmap under the same permutation. |
| Copying full SoA for every tiny calculation | Allocation/GC outweighs gains | Measure buffer lifecycles and reuse with clear ownership. |

## 13. Design Checklist for Synchronized Multi-Array Structures

```text
Stable logical key/ID per row:
Columns belonging to the same logical record:
Type, unit, and value domain of each column:
Where size and capacity are managed:
Missing/null rules and validity column/bitmap:
Can row indexes change after sort/filter/remove:
Is an ID -> row map needed, and how is it updated:
Append: validate, reserve capacity, write columns, commit size:
Remove: stable shift or swap-remove; must order be preserved:
Sort/filter: which columns receive the permutation or mask:
Which secondary indexes, bitmaps, and metadata must stay synced:
Snapshot/publication and reader/writer ownership:
Concurrency partitions, barriers, and data-race protection:
Peak memory, bytes copied, and allocation/GC:
Cross-checks by ID, invalid permutations, and boundary cases:
Benchmarks for column scans, ID lookups, and batch updates:
```

**Practice exercise.** A telemetry system stores 2 million measurements with `deviceId`, `timestampMillis`, `temperature?`, and `quality`. `temperature?` may be missing; `0.0` is valid. The system needs to sort by time, filter out faulty measurements, and look up rows quickly by `deviceId`.

1. Design the primitive columns and validity bitmap, stating per-row invariants.
2. Distinguish stable `deviceId` from row indexes that change after sort/compact; decide whether a `deviceId -> row` map is needed.
3. Implement `append`, stable remove, swap-remove, and reorder. List the columns and secondary indexes updated in each operation.
4. Build a permutation by ascending `timestampMillis`, using `deviceId` as tie-breaker, and apply it to all columns.
5. Filter rows by `quality` using read/write cursors, ensuring `temperature` and validity stay aligned.
6. Design tests generating random sequences of append/update/remove/reorder and comparing against an ID-keyed reference model.
7. Propose how to publish snapshots to multiple readers while a writer prepares a new batch; explain why `volatile size` alone is insufficient.
8. Measure reorder/compact and index-lookup costs vs. sequential scanning. Identify cases where SoA is not worth it if data undergoes frequent structural updates.

**Conclusion:** Columnar layouts can improve locality and simplify primitive processing loops, but only stay correct when **every column preserves the exact same row mapping across the entire data lifecycle**. Separate logical IDs from row indexes, encapsulate arrays inside an abstraction owning the invariants, and apply identical permutations and compactions to values, validity flags, and secondary indexes alike. Under multithreading, publish consistent snapshots or synchronize the entire state. Once these rules are explicit, SoA becomes a reliable foundation for ECS, batching, and SIMD rather than a source of subtle data-misalignment bugs.
