# Testing Insert, Remove, and Sort When Multiple Arrays Share Indices

In a **Structure of Arrays (SoA)** layout, fields of a record are split into separate arrays. For example, sensor data can be stored in `sensorId[]`, `timestamp[]`, `reading[]`, and `present[]`. Each array can have valid types and matching lengths, yet **the whole dataset is still wrong** if columns no longer share the exact same index mapping. Simply sorting `timestamp[]` without moving the other columns can assign a reading to the wrong sensor.

Therefore, testing **insert, remove, and sort** operations is not just asking "does the function run?" or "are the array lengths right?". The deeper question is: **after every operation, at row `i`, do the values across all columns still belong to the same logical record?**

This lesson belongs to the **Testing** chapter of the `DATA_ORIENTED_PROGRAMMING` module. The module explores expressing data contracts explicitly, minimizing shared mutable state, separating processing from data models, while considering memory layouts, locality, ECS, batching, and SIMD to achieve suitable performance. For columnar data, those optimizations are trustworthy only when the invariant binding columns together is **proven by tests**, not merely documented.

After this lesson, you can:

1. State the "same index → same record" invariant and distinguish `row index` from persistent logical IDs.
2. Build a test matrix for append, update, stable remove, swap-remove, reorder, sort, and compact.
3. Properly test `missing` versus `0`, logical size versus capacity, and records with duplicate sort keys.
4. Use an independent reference model (*oracle*) to test multiple parallel arrays.
5. Write a Java 17 and JUnit Jupiter 5 example with both deterministic tests and seeded random operation traces.
6. Distinguish correctness testing from performance benchmarking and multithreaded consistency guarantees.

## 1. Defining the Subject Under Test

Suppose each logical measurement has three fields and a presence flag:

```text
sensorId[]    = [101, 102, 103]
timestamp[]   = [7000, 7010, 7020]
reading[]     = [  15,    0,   -2]
present[]     = [true, false, true]
size          = 3

row 0 = (id=101, time=7000, reading=15)
row 1 = (id=102, time=7010, reading=MISSING)
row 2 = (id=103, time=7020, reading=-2)
```

Here, `present[1] = false` means **there is no reading**, even though `reading[1]` holds `0` in memory. Conversely, `present[i] = true` and `reading[i] = 0` represent **a valid reading equal to 0**.

### 1.1. Core Invariant: Row Alignment

For active row count `size`:

\[
\forall i\in[0,size):
\operatorname{row}(i)=
(\operatorname{id}[i],\operatorname{time}[i],
\operatorname{value}[i],\operatorname{present}[i]).
\]

All columns must have **at least** `size` accessible elements. Yet **equal lengths are only a structural precondition**; they do not prove elements at the same position belong to the same record. You must also verify **the relationships among ID, timestamp, value, and presence**.

Counterexample:

```text
Initial:
id[]       = [101, 102, 103]
time[]     = [ 30,  10,  20]
value[]    = [  7,   8,   9]

Bug: sort only time[]
id[]       = [101, 102, 103]
time[]     = [ 10,  20,  30]
value[]    = [  7,   8,   9]

Lengths still match, yet id=101 now gets time=10 instead of 30.
```

A test asserting only `assertEquals(3, size)` or checking that timestamps are ascending **will miss this bug**.

### 1.2. Additional Invariants to Define Before Writing Tests

| Invariant | What Must Be Proven | Example Bug If Violated |
| --- | --- | --- |
| **Row domain** | Only indices `0 <= i < size` hold logical data. | Scanning full capacity and treating empty slots as records. |
| **Identity** | Each `sensorId` is positive and unique in the active set in this example. | Appending duplicate IDs makes lookup ambiguous. |
| **Column linkage** | All columns move together for each row on permutation/shift. | Sorting `timestamp[]` alone. |
| **Presence** | `missing` differs from `0`; flag moves with `reading`. | Copying values yet forgetting `present`. |
| **Append** | Forms one complete row and increments `size` by exactly one. | Incrementing `size` before writing all columns. |
| **Stable remove** | Removes target row while preserving relative order of remaining rows. | Wrong shift offset or shifting only some columns. |
| **Swap-remove** | Removes target row by moving the last row into the gap; order need not hold. | Forgetting to move validity or ID. |
| **Sort** | Correct order by key while preserving every record intact. | Ordered keys yet mismatched values. |
| **Permutation** | Bijection from old rows to new rows. | Repeating one index and dropping a row. |
| **Unchanged on failure** | Invalid input never causes partial state mutation. | Invalid reorder mutates two columns before throwing. |
| **Version/snapshot** | Readers never observe columns from two different points in time. | Writer sorts while reader accesses. |

A good test checks **values and identity**, not merely order or counts.

### 1.3. Stable ID Is Not Row Index

`sensorId = 103` still identifies the same sensor before and after sorting. However, sensor 103's row index may change from 2 to 0. If a caller cached `row = 2` prior to sorting and continues treating it as an ID, it reads the wrong sensor.

Distinguish:

- **Logical ID:** used to reconcile data across operations.
- **Row index:** current position, which can shift after remove/sort/compact.
- **Generation handle (in ECS):** can pair slot and generation to stop stale references from pointing to a new entity when a slot is reused.

When testing, use **logical IDs** to trace field provenance and row indices to check physical layout at the current moment.

## 2. Building an Operation Test Matrix

A single test "append three rows then delete the middle row" is insufficient. Different operations carry distinct risks and postconditions.

| Operation | Preconditions | Postconditions to Test | Edge Cases |
| --- | --- | --- | --- |
| Append | Valid non-duplicate ID; in-domain data. | All columns at new row match, `size+1`, old rows unchanged. | Capacity 0; capacity growth; `missing`; `0`. |
| Set reading | Valid row; value present or missing. | `value` and `present` update on same row; ID/time unchanged. | `null` → 0 and 0 → `null`. |
| Stable remove | `0 <= row < size`. | Target ID gone; remaining relative order intact; all columns shift together. | First, middle, last; single row; down to empty. |
| Swap-remove | Valid row; order preservation not required. | Target ID gone; last row moves into gap; `size-1`. | Removing last row; single row; index 0. |
| Reorder | Complete, duplicate-free, in-range permutation. | New row gets exact old row per `order[new]=old`. | Identity, reverse, empty, duplicates, out-of-range. |
| Sort | Comparator and tie-breaker defined. | Rows ordered properly, **no records lost or duplicated**. | Duplicate keys, negatives, extremes, missing values in other columns. |
| Compact/filter | Explicit predicate; ordered or unordered. | Only matching rows remain; all columns and secondary indices synced. | Keep all, drop all, alternating keep. |

### 2.1. Stable Remove and Swap-Remove Have Different Contracts

Before removing row 1:

```text
row:      0   1   2   3
id[]:    10  20  30  40
value[]:  1   2   3   4
```

**Stable remove(1):**

```text
id[]:    10  30  40
value[]:  1   3   4
```

**Swap-remove(1):**

```text
id[]:    10  40  30
value[]:  1   4   3
```

Both remove ID 20, yet only stable remove preserves relative order. A test checking only "ID 20 is gone" **does not fully test the contract** of either approach.

### 2.2. When Is Order Part of the Contract?

Some systems require:

- Ascending timestamps for window calculations.
- Rows ordered by event sequence, where reversing rows changes playback order.
- Displaying a list sorted by priority then ID.
- An ECS without physical order requirements; only IDs and matching components matter.

Define the `sort key`, handling of equal keys, and whether sorting must be **stable**. Never assume Java `Arrays.sort` on primitives and objects shares identical stability properties; verify the specific algorithm contract and use an explicit tie-breaker when deterministic output order is desired.

### 2.3. Test What Operations Must Not Do

For invalid inputs, the API needs an error policy. For instance, in this lesson:

- Appending non-positive or duplicate IDs: throw `IllegalArgumentException`, do not increment `size`.
- Removing at `row = -1` or `row = size`: throw `IndexOutOfBoundsException`, do not alter any row.
- Permutation with duplicate/missing/out-of-range indices: reject **before** replacing data.

If an operation can fail mid-way (memory allocation, I/O, callbacks), **strong exception safety** must be designed explicitly; never assume arbitrary mutable Java structures roll back automatically. The example APIs prepare data and validate inputs before committing, still assuming a **single writer**.

## 3. Testing Needs an Independent Oracle

A common mistake is writing tests using **the same buggy array-indexing math** as the code under test:

```java
// Weak check: builds "expected" using the same index-copy
// formula as implementation, so both can share the exact same bug.
expectedValue[i] = oldValue[permutation[i]];
actual.reorder(permutation);
assertArrayEquals(expectedValue, actual.valueColumn());
```

If both implementation and test setup omit the validity column, tests pass green while data is wrong. Instead, use a **record-level reference model** with a different representation and transformations from the implementation.

Example oracle:

```java
record Sample(long id, long timestampMillis, Integer reading) {}
List<Sample> expectedRows = new ArrayList<>();
```

With `List<Sample>`, append is `expectedRows.add(sample)`; stable remove is `expectedRows.remove(index)`; sort is `expectedRows.sort(comparator)`. These operate on **logical rows**, while the implementation under test moves **four primitive arrays**. Two different implementations lower the risk of sharing column-misalignment bugs.

### 3.1. Read Back Full Rows, Not Just One Column

To compare against the oracle, the implementation should expose a safe observation method:

```java
List<Sample> observedRows = columns.rows();
assertEquals(expectedRows, observedRows);
```

`rows()` builds fresh immutable records from `id[i]`, `time[i]`, `value[i]`, and `present[i]` for all `i < size`. That catches:

- Right values attached to the wrong ID.
- Ordered timestamps attached to another row's value.
- Value `0` confused with `missing`.
- Duplicated, dropped, or out-of-range rows beyond `size`.

The oracle still needs independent review: if the test author misunderstood sort or delete rules, two different implementations can still agree on the wrong result. Combine the oracle with **hand-computed examples** and **mathematical invariants**.

### 3.2. Operation-Trace Testing Flow

```mermaid
flowchart TD
    C["Command: append / remove / reorder / sort"] --> S["SoA implementation: 4 arrays"]
    C --> O["Oracle: List<Sample>"]
    S --> R["Read full row snapshot"]
    O --> E["Expected rows per contract"]
    R --> A{"Do both lists match?"}
    E --> A
    A -->|"Yes"| N["Proceed to next command"]
    A -->|"No"| F["Record seed + command + failing step"]
```

In randomized tests, **compare after every step**, not just after the final command. If a bug occurs and a later operation accidentally "fixes" it, checking only at the end can miss the defect.

## 4. Properties Testable Without Knowing Full Outputs Upfront

Alongside an oracle, **metamorphic relations** expand coverage:

### 4.1. Append Then Stable-Remove the Newly Added Row

If append succeeds and we remove **the last row just added**, logical state must return to the previous row list:

\[
\operatorname{removeStable}(
  \operatorname{append}(S,x), |S|)=S.
\]

Check every field after the transformation. This holds when `x`'s ID was not already in `S` and no other side effects (such as bumping generation or emitting events) belong to tested state.

### 4.2. Reorder Identity

With `order = [0,1,\ldots,size-1]`:

\[
\operatorname{reorder}(S,\operatorname{identity})=S.
\]

For an empty list, an empty permutation is valid. If an implementation handles `size=0` by dividing by zero or reading `order[0]`, this test catches it.

### 4.3. Reorder and Inverse Permutation

If `order[newRow] = oldRow` is bijective, construct `inverse[oldRow] = newRow`. Applying `order` then `inverse` must restore **every row**:

\[
\operatorname{reorder}(
  \operatorname{reorder}(S,p),p^{-1})=S.
\]

This is a strong property, yet still check both `present` and `value`. It does not replace hand-verified permutation tests, as a buggy reorder can accidentally be symmetric on some inputs.

### 4.4. Sorting Twice Must Be Stable in Result

If the comparator defines a total order:

\[
\operatorname{sort}(\operatorname{sort}(S))=
\operatorname{sort}(S).
\]

If sorting only by timestamp when multiple rows share timestamps, deterministic order may require tie-breaking by ID. If the contract allows arbitrary order within tied groups, do not assert absolute positions; verify **record multisets** and non-decreasing keys, or choose a stable sort with explicit rules.

### 4.5. Removal Creates No New Values

After remove/compact, the set or multiset of **logical IDs** must equal the previous set minus removed IDs. No new IDs appear; every remaining ID keeps its associated values unless the contract says removal has side effects.

### 4.6. Capacity Growth Is a Physical Change, Not a Value Change

When capacity grows, all prior `rows()` must remain intact. `size` grows only on valid row appends, never from allocating extra capacity. Never use `array.length` in place of `size` when checking record counts.

## 5. Java 17: An SoA Subject Under Test

The example below models a sensor measurement table using four arrays:

- `long[] ids`: positive, unique IDs.
- `long[] timestamps`: non-negative milliseconds.
- `int[] readings`: integer values; `0` and negatives can be valid.
- `boolean[] present`: distinguishes present values from `null`.

The class never returns mutable arrays to callers, and every structural operation updates **all four columns**. It includes stable remove, swap-remove, and reorder by permutation `order[newRow] = oldRow`. Sorting orders by ascending `timestampMillis`, then ascending `id` to resolve timestamp ties.

This is a **self-contained test fixture**, not a claim that every application should implement SoA this way. Using a temporary `Integer[]` for sorting and linear scans for ID lookup prioritizes clarity; production systems can use index maps or primitive sorts and must re-test all corresponding invariants.

### 5.1. Illustrative File `SensorColumns.java`

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public final class SensorColumns {
    // Oracle logical row: null differs from integer 0.
    public record Sample(long id, long timestampMillis, Integer reading) {}

    private long[] ids;
    private long[] timestamps;
    private int[] readings;
    private boolean[] present;
    private int size;

    public SensorColumns(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("Negative capacity");
        }
        ids = new long[initialCapacity];
        timestamps = new long[initialCapacity];
        readings = new int[initialCapacity];
        present = new boolean[initialCapacity];
    }

    public int size() {
        return size;
    }

    public int indexOfId(long id) {
        for (int row = 0; row < size; row++) {
            if (ids[row] == id) {
                return row;
            }
        }
        return -1;
    }

    public void append(long id, long timestampMillis, Integer reading) {
        if (id <= 0 || timestampMillis < 0) {
            throw new IllegalArgumentException("Invalid ID/timestamp");
        }
        if (indexOfId(id) >= 0) {
            throw new IllegalArgumentException("Duplicate ID: " + id);
        }
        int nextSize = Math.addExact(size, 1);
        ensureCapacity(nextSize);

        ids[size] = id;
        timestamps[size] = timestampMillis;
        readings[size] = reading == null ? 0 : reading;
        present[size] = reading != null;
        size = nextSize;
    }

    private void ensureCapacity(int required) {
        if (required <= ids.length) {
            return;
        }
        long target = Math.max(
            (long) required, Math.min(
                (long) Integer.MAX_VALUE, (long) ids.length * 2 + 1));
        int capacity = (int) target;
        // Allocate all first; does not alter logical size.
        long[] newIds = Arrays.copyOf(ids, capacity);
        long[] newTimestamps = Arrays.copyOf(timestamps, capacity);
        int[] newReadings = Arrays.copyOf(readings, capacity);
        boolean[] newPresent = Arrays.copyOf(present, capacity);
        ids = newIds;
        timestamps = newTimestamps;
        readings = newReadings;
        present = newPresent;
    }

    public void setReading(int row, Integer reading) {
        Objects.checkIndex(row, size);
        readings[row] = reading == null ? 0 : reading;
        present[row] = reading != null;
    }

    private void copyRow(int from, int to) {
        ids[to] = ids[from];
        timestamps[to] = timestamps[from];
        readings[to] = readings[from];
        present[to] = present[from];
    }

    private void clearRow(int row) {
        ids[row] = 0L;
        timestamps[row] = 0L;
        readings[row] = 0;
        present[row] = false;
    }

    // Stable: trailing rows shift left by one slot.
    public void removeStable(int row) {
        Objects.checkIndex(row, size);
        int count = size - row - 1;
        if (count > 0) {
            System.arraycopy(ids, row + 1, ids, row, count);
            System.arraycopy(timestamps, row + 1, timestamps, row, count);
            System.arraycopy(readings, row + 1, readings, row, count);
            System.arraycopy(present, row + 1, present, row, count);
        }
        size--;
        clearRow(size);
    }

    // Swap-remove: does not preserve row order.
    public void removeSwap(int row) {
        Objects.checkIndex(row, size);
        int last = size - 1;
        if (row != last) {
            copyRow(last, row);
        }
        size--;
        clearRow(size);
    }

    // order[newRow] = oldRow. Must validate permutation before mutating.
    public void reorder(int[] requestedOrder) {
        Objects.requireNonNull(requestedOrder, "order");
        if (requestedOrder.length != size) {
            throw new IllegalArgumentException("Wrong permutation length");
        }
        int[] order = requestedOrder.clone();
        boolean[] seen = new boolean[size];
        for (int oldRow : order) {
            if (oldRow < 0 || oldRow >= size || seen[oldRow]) {
                throw new IllegalArgumentException(
                    "Permutation out of range or has duplicate index");
            }
            seen[oldRow] = true;
        }

        long[] nextIds = new long[ids.length];
        long[] nextTimes = new long[timestamps.length];
        int[] nextReadings = new int[readings.length];
        boolean[] nextPresent = new boolean[present.length];
        for (int newRow = 0; newRow < size; newRow++) {
            int oldRow = order[newRow];
            nextIds[newRow] = ids[oldRow];
            nextTimes[newRow] = timestamps[oldRow];
            nextReadings[newRow] = readings[oldRow];
            nextPresent[newRow] = present[oldRow];
        }
        // Single writer: swap arrays only after building completely.
        ids = nextIds;
        timestamps = nextTimes;
        readings = nextReadings;
        present = nextPresent;
    }

    public void sortByTimeThenId() {
        Integer[] order = new Integer[size];
        for (int row = 0; row < size; row++) {
            order[row] = row;
        }
        Arrays.sort(order,
            Comparator.comparingLong((Integer row) -> timestamps[row])
                .thenComparingLong(row -> ids[row]));
        int[] permutation = new int[size];
        for (int row = 0; row < size; row++) {
            permutation[row] = order[row];
        }
        reorder(permutation);
    }

    public Sample sampleAt(int row) {
        Objects.checkIndex(row, size);
        return new Sample(
            ids[row],
            timestamps[row],
            present[row] ? readings[row] : null);
    }

    // Independent value snapshot for tests; never exposes internal arrays.
    public List<Sample> rows() {
        List<Sample> result = new ArrayList<>(size);
        for (int row = 0; row < size; row++) {
            result.add(sampleAt(row));
        }
        return List.copyOf(result);
    }
}
```

### 5.2. Why Is This a Good Subject for Testing?

All operations have clear verification points:

- `append` validates IDs and allocates capacity before incrementing `size`.
- `removeStable` shifts **all columns** by the same count; `removeSwap` moves the **entire row**.
- `reorder` verifies bijectivity before allocating four new arrays and applying the same source index.
- `sortByTimeThenId` computes a permutation from sort keys rather than sorting `timestamps[]` alone.
- `sampleAt` and `rows()` use `present` to restore `null` without confusing it with `0`.

**Limitation:** this mutable class is **not thread-safe**. Updating multiple fields is not an atomic write in the Java Memory Model. Multithreaded tests must pair with real synchronization such as locks, immutable snapshots, or a single-writer barrier; never treat passing single-threaded unit tests as proof of thread safety.

## 6. JUnit Jupiter 5: Testing Each Operation Against an Oracle

Below is a full test class for `SensorColumns`. Every assertion compares immutable `Sample`s, including ID, timestamp, and nullable reading.

Suppose a Java 17 project has **JUnit Jupiter 5** configured with two illustrative files:

```text
src/main/java/SensorColumns.java
src/test/java/SensorColumnsTest.java
```

Place both classes in the same package (or default package as shown). The build needs JUnit Jupiter dependencies and an appropriate test runner. **Do not confuse a test existing in documentation with a test having been compiled/executed**: execute them in your project environment to confirm.

### 6.1. Illustrative File `SensorColumnsTest.java`

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Random;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SensorColumnsTest {
    private static SensorColumns.Sample s(
            long id, long timestamp, Integer reading) {
        return new SensorColumns.Sample(id, timestamp, reading);
    }

    @Test
    void appendGrowingCapacityMustPreserveWholeRows() {
        SensorColumns columns = new SensorColumns(0);
        // Capacity = 0, then grows multiple times.
        columns.append(11, 200, null);
        columns.append(12, 100, 0);
        columns.append(13, 300, -7);

        List<SensorColumns.Sample> expected = List.of(
            s(11, 200, null),
            s(12, 100, 0),
            s(13, 300, -7)
        );
        assertEquals(3, columns.size());
        assertEquals(expected, columns.rows());
        assertEquals(0, columns.indexOfId(11));
        assertEquals(1, columns.indexOfId(12));

        // Missing differs from an actual reading of 0.
        assertNull(columns.sampleAt(0).reading());
        assertEquals(Integer.valueOf(0), columns.sampleAt(1).reading());

        // Errors must not alter existing rows.
        assertThrows(IllegalArgumentException.class,
            () -> columns.append(12, 400, 9));  // Duplicate ID.
        assertThrows(IllegalArgumentException.class,
            () -> columns.append(0, 400, 9));   // Invalid ID.
        assertThrows(IllegalArgumentException.class,
            () -> columns.append(14, -1, 9));  // Negative timestamp.
        assertEquals(expected, columns.rows());
        assertEquals(3, columns.size());
    }

    @Test
    void stableRemoveMustShiftEveryColumnTogether() {
        SensorColumns columns = new SensorColumns(2);
        columns.append(10, 40, 1);
        columns.append(20, 30, null);
        columns.append(30, 20, 0);
        columns.append(40, 10, -4);

        columns.removeStable(1); // Remove ID=20, keep remaining order.
        assertEquals(List.of(
            s(10, 40, 1),
            s(30, 20, 0),
            s(40, 10, -4)
        ), columns.rows());

        columns.removeStable(0); // Remove first.
        assertEquals(List.of(
            s(30, 20, 0),
            s(40, 10, -4)
        ), columns.rows());

        columns.removeStable(1); // Remove last.
        columns.removeStable(0); // Remove sole remaining row.
        assertEquals(List.of(), columns.rows());
        assertEquals(0, columns.size());
        assertThrows(IndexOutOfBoundsException.class,
            () -> columns.removeStable(0));
    }

    @Test
    void swapRemoveMustMoveWholeLastRowNotJustOneField() {
        SensorColumns columns = new SensorColumns(4);
        columns.append(10, 40, 1);
        columns.append(20, 30, 2);
        columns.append(30, 20, null);
        columns.append(40, 10, 0);

        columns.removeSwap(1); // Last row (ID=40) moves to row 1.
        assertEquals(List.of(
            s(10, 40, 1),
            s(40, 10, 0),
            s(30, 20, null)
        ), columns.rows());
        assertEquals(-1, columns.indexOfId(20));
        assertEquals(1, columns.indexOfId(40));

        columns.removeSwap(2); // Remove exact last row.
        assertEquals(List.of(
            s(10, 40, 1),
            s(40, 10, 0)
        ), columns.rows());

        columns.removeSwap(0);
        assertEquals(List.of(s(40, 10, 0)), columns.rows());
        columns.removeSwap(0);
        assertEquals(List.of(), columns.rows());
    }

    @Test
    void sortMustKeepReadingAndPresenceWithTheirIds() {
        SensorColumns columns = new SensorColumns(0);
        columns.append(40, 200, null);
        columns.append(20, 100, 0);
        columns.append(30, 200, -5);
        columns.append(10, 100, 7);

        assertEquals(3, columns.indexOfId(10));
        List<SensorColumns.Sample> beforeSort = columns.rows();
        columns.sortByTimeThenId();

        assertEquals(List.of(
            s(10, 100, 7),
            s(20, 100, 0),
            s(30, 200, -5),
            s(40, 200, null)
        ), columns.rows());
        assertEquals(0, columns.indexOfId(10));
        assertEquals(3, columns.indexOfId(40));
        assertEquals(beforeSort.size(), columns.size());

        // Old snapshot is not mutated when internal arrays are sorted.
        assertEquals(s(40, 200, null), beforeSort.get(0));

        List<SensorColumns.Sample> sorted = columns.rows();
        columns.sortByTimeThenId(); // Idempotence.
        assertEquals(sorted, columns.rows());
    }

    @Test
    void permutationMustBeBijectiveAndInvalidOnesDoNothing() {
        SensorColumns columns = new SensorColumns(3);
        columns.append(11, 10, 0);
        columns.append(22, 20, null);
        columns.append(33, 30, 8);

        List<SensorColumns.Sample> original = columns.rows();
        columns.reorder(new int[] {2, 0, 1});
        assertEquals(List.of(
            s(33, 30, 8), s(11, 10, 0), s(22, 20, null)
        ), columns.rows());

        // Inverse of [2,0,1] is [1,2,0].
        columns.reorder(new int[] {1, 2, 0});
        assertEquals(original, columns.rows());

        assertThrows(IllegalArgumentException.class,
            () -> columns.reorder(new int[] {0, 0, 2}));
        assertThrows(IllegalArgumentException.class,
            () -> columns.reorder(new int[] {0, 1, 3}));
        assertThrows(IllegalArgumentException.class,
            () -> columns.reorder(new int[] {1, 0}));
        assertThrows(NullPointerException.class,
            () -> columns.reorder(null));
        assertEquals(original, columns.rows());

        // Identity leaves data unchanged.
        columns.reorder(new int[] {0, 1, 2});
        assertEquals(original, columns.rows());
    }

    @Test
    void changingPresenceMustNotChangeRowIdentity() {
        SensorColumns columns = new SensorColumns(1);
        columns.append(7, 1234, null);

        columns.setReading(0, 0);
        assertEquals(List.of(s(7, 1234, 0)), columns.rows());

        columns.setReading(0, -9);
        assertEquals(List.of(s(7, 1234, -9)), columns.rows());

        columns.setReading(0, null);
        assertEquals(List.of(s(7, 1234, null)), columns.rows());
        assertThrows(IndexOutOfBoundsException.class,
            () -> columns.setReading(1, 5));
        assertEquals(List.of(s(7, 1234, null)), columns.rows());
    }

    @Test
    void emptyAndInvalidOperationsHaveDefinedBehavior() {
        assertThrows(IllegalArgumentException.class,
            () -> new SensorColumns(-1));

        SensorColumns empty = new SensorColumns(0);
        empty.sortByTimeThenId();
        empty.reorder(new int[0]);
        assertEquals(List.of(), empty.rows());
        assertEquals(-1, empty.indexOfId(99));
        assertThrows(IndexOutOfBoundsException.class,
            () -> empty.sampleAt(0));
        assertThrows(IndexOutOfBoundsException.class,
            () -> empty.removeSwap(-1));
        assertEquals(List.of(), empty.rows());
    }

    @Test
    void randomizedOperationTraceMatchesIndependentRowModel() {
        Comparator<SensorColumns.Sample> comparator =
            Comparator.comparingLong(
                SensorColumns.Sample::timestampMillis)
                .thenComparingLong(SensorColumns.Sample::id);

        // Fixed seed ensures exact reproduction on failure.
        for (int trial = 0; trial < 24; trial++) {
            long seed = 0x5EED_2026L + trial;
            Random random = new Random(seed);
            SensorColumns actual = new SensorColumns(0);
            List<SensorColumns.Sample> expected = new ArrayList<>();
            long nextId = 1L;

            for (int step = 0; step < 700; step++) {
                // Balance insert/delete probability to cover multi-row tables too.
                int op = expected.isEmpty() ? 0 : random.nextInt(7);
                switch (op) {
                    case 0, 6 -> { // Append.
                        long id = nextId++;
                        long time = random.nextInt(80);
                        Integer reading = random.nextInt(4) == 0
                            ? null : random.nextInt(21) - 10;
                        actual.append(id, time, reading);
                        expected.add(s(id, time, reading));
                    }
                    case 1 -> { // Stable remove.
                        int row = random.nextInt(expected.size());
                        actual.removeStable(row);
                        expected.remove(row);
                    }
                    case 2 -> { // Swap-remove.
                        int row = random.nextInt(expected.size());
                        int last = expected.size() - 1;
                        actual.removeSwap(row);
                        expected.set(row, expected.get(last));
                        expected.remove(last);
                    }
                    case 3 -> { // Sort.
                        actual.sortByTimeThenId();
                        expected.sort(comparator);
                    }
                    case 4 -> { // Reorder with random permutation.
                        int n = expected.size();
                        int[] order = new int[n];
                        for (int i = 0; i < n; i++) {
                            order[i] = i;
                        }
                        for (int i = n - 1; i > 0; i--) {
                            int j = random.nextInt(i + 1);
                            int temp = order[i];
                            order[i] = order[j];
                            order[j] = temp;
                        }
                        actual.reorder(order);
                        List<SensorColumns.Sample> old =
                            new ArrayList<>(expected);
                        for (int i = 0; i < n; i++) {
                            expected.set(i, old.get(order[i]));
                        }
                    }
                    case 5 -> { // Update presence/value.
                        int row = random.nextInt(expected.size());
                        SensorColumns.Sample old = expected.get(row);
                        Integer reading = random.nextInt(4) == 0
                            ? null : random.nextInt(21) - 10;
                        actual.setReading(row, reading);
                        expected.set(row,
                            s(old.id(), old.timestampMillis(), reading));
                    }
                    default -> throw new AssertionError("Invalid command kind");
                }
                assertEquals(expected, actual.rows(),
                    "seed=" + seed + ", step=" + step + ", op=" + op);
                assertEquals(expected.size(), actual.size());
            }
        }
    }
}
```

### 6.2. What Do These Tests Verify?

**Append + capacity:** starting at capacity 0 forces resizing. Verifies old rows stay intact and duplicate/negative-ID/negative-timestamp errors never corrupt state.

**Stable remove:** deletes middle, first, last, and sole remaining rows; verifies relative order and all remaining fields. If only `ids[]` shifts and `present[]` is forgotten, `Sample` comparison fails.

**Swap-remove:** specifically checks that the vacated slot receives **all fields** of the last row, including `null`/0 states. It never uses stable-remove expectations because the two contracts differ.

**Sort:** duplicate timestamps force the comparator to tie-break by ID. `null`, `0`, and `-5` values catch single-column sorting bugs.

**Reorder:** one hand-computed permutation, inverse restoring original state, and invalid permutations rejected **without mutating data**.

**Random trace:** walks many intermediate states; the reference model uses `List<Sample>`, while the implementation uses separate arrays. On failure, messages report seed, step, and operation type for investigation.

### 6.3. Fixed Seeds Help Reproduce, Yet Do Not Guarantee Full Coverage

A fixed seed like `0x5EED_2026L` offers two benefits:

- Any failure can be replayed identically in CI and on a developer's machine.
- On failure, error reports can record seed, step, last command, expected, and actual.

Still, a finite set of seeds **does not prove** correctness across all operation sequences. Combine:

1. Handwritten edge cases.
2. Reproducible seeded randomized/property-based tests.
3. Mutation testing to verify tests catch intentional bugs.
4. Integration and concurrency tests suited to deployment architecture.

In broader pipelines, property-based testing libraries like jqwik or QuickTheories can be used, though **not required** to apply the oracle + seeded-trace idea in this example.

## 7. Analyzing a Specific Bug: Sorting One Column Still Passes Weak Tests

Suppose buggy code executes:

```java
Arrays.sort(timestamps, 0, size); // BUG if other columns do not move.
```

Weak test:

```java
assertEquals(4, columns.size());
assertTrue(isAscending(timestamps));
```

This test passes green once timestamps are sorted, even though `sensorId=40` may now carry `sensorId=10`'s timestamp.

Stronger tests use distinct values to identify provenance:

```text
Input:
  (id=40, time=200, reading=MISSING)
  (id=20, time=100, reading=0)
  (id=30, time=200, reading=-5)
  (id=10, time=100, reading=7)

Expected after sort by time, then id:
  (id=10, time=100, reading=7)
  (id=20, time=100, reading=0)
  (id=30, time=200, reading=-5)
  (id=40, time=200, reading=MISSING)
```

If only one column is sorted, at least one tuple differs from expected. The sample data is chosen so **sort keys are not all identical and readings are not all identical**, making column-misalignment bugs hard to hide.

### 7.1. Mutation Testing: Deliberately Introducing Skew

Simple mutations to evaluate test sensitivity:

| Mutation in Implementation | Tests That Should Fail |
| --- | --- |
| Remove `System.arraycopy(present, ...)` in stable remove. | `stableRemoveMustShiftEveryColumnTogether` and random trace. |
| Swap only `ids[]` without copying `readings[]`. | `swapRemoveMustMoveWholeLastRowNotJustOneField`. |
| Invert `order[newRow] = oldRow` to `order[oldRow] = newRow`. | Manual permutation test and random trace. |
| Sort only `timestamps[]`. | `sortMustKeepReadingAndPresenceWithTheirIds`. |
| Turn `null` into `0` in `rows()`. | Append, sort, and presence tests. |
| Allow duplicate IDs on append. | Append invalid-input test. |
| Forget to decrement `size` after remove. | Size and rows assertions. |
| Allow permutations with duplicate indices. | Invalid permutation test. |

Mutation testing does not mean keeping broken code in production. It evaluates whether the test suite **can catch intentional defects**. A "surviving" mutant may point to a missing test case or a semantically equivalent mutant; inspect it rather than chasing percentages blindly.

## 8. Testing Auxiliary Structures: Bitmaps, `ID → row`, and Physical Indices

In production, an SoA table often has more than four columns. It also holds a validity `BitSet`, an index `Map<ID, row>`, an ECS sparse set, off-heap offsets, or version metadata. **These auxiliary structures share the same row mapping** and must enter the test matrix.

### 8.1. Validity Bitmaps Must Shift with Rows, Not Just Clear One Bit

If `present` is stored in a `BitSet`:

```java
// Illustrates a BUGGY operation during removeStable(row):
present.clear(row); // Fails to shift bits at row+1 and beyond.
```

Example:

```text
Before stable remove(row 1):
id:          [10, 20, 30, 40]
reading:     [ 7,  0,  0, -3]
present:     [ T,  F,  T,  F]

Expected after removing ID=20:
id:          [10, 30, 40]
reading:     [ 7,  0, -3]
present:     [ T,  T,  F]
```

Calling only `clear(1)` leaves validity at row 1 false, erasing ID 30's valid reading of `0`. With bitmaps, tests must cover **bit shifting**, **bit swapping**, and **bit reordering** alongside all columns.

### 8.2. Index `ID -> row` Must Update After Sorting and Removal

If `rowById` exists, test it bidirectionally:

1. For every valid row, `rowById.get(ids[row]) == row`.
2. For every entry in `rowById`, row lies in `[0, size)` and `ids[row] == id`.
3. No deleted ID remains in the index.
4. Entry count equals valid logical ID count when IDs are unique.

For example, after swap-removing ID 20 in `[10,20,30,40]`, ID 40 moves from row 3 to row 1. Forgetting to update the map leaves lookup of 40 returning row 3 when `size` is now 3—or worse, returning a still-valid row belonging to another entity.

### 8.3. Generation Handles and the ABA Problem in ECS

In ECS, the same slot can be reused. If handles contain only a slot index, a stale reference can see a brand-new entity (**ABA problem**). If the contract uses `(slot, generation)`:

- Creating a new entity in a free slot must assign the appropriate generation.
- Deleting and reusing a slot must make the old handle stale.
- Looking up a stale handle must return "not found" or a defined error, never the new entity's components.
- Sorting/moving physical rows must never change the entity's logical identity.

**Note:** `SensorColumns` in the example enforces unique IDs **within the current active set**, yet does not forbid reusing a deleted ID on a later append. If a product requires IDs never to be reused or requires generation handles, add corresponding structures and tests; never assume the example provides that guarantee automatically.

### 8.4. Fixed-Size Arrays and Off-Heap Buffers

If using `ByteBuffer`, `IntBuffer`, or off-heap buffers instead of Java arrays, row invariants still apply, plus extra tests:

- Byte order, stride/alignment, and offset of each column.
- Buffer capacity and limit; never read/write outside the owned region.
- Resizing/compaction never leaves old views pointing into freed memory.
- Whether snapshots or shared views can observe data while a writer updates.

In particular, tests checking only Java array lengths will not cover offset bugs in flat buffers.

## 9. Atomicity, Mid-Operation Failures, and Failure Contracts

SoA is a group of arrays; a structural operation must act as **one logical change across the entire record**, even though multiple writes happen underneath. Unit tests can verify invalid inputs are rejected before logical state changes.

### 9.1. What Does Strong Exception Safety Mean?

For operations designed with this guarantee:

> If the operation errors, observable state afterward must equal state before the operation.

Example in this lesson:

```java
List<SensorColumns.Sample> before = columns.rows();
assertThrows(IllegalArgumentException.class,
    () -> columns.reorder(new int[] {0, 0, 2}));
assertEquals(before, columns.rows());
```

`SensorColumns` validates the permutation before replacing data, so this test catches partial mutations made before throwing on a duplicate index.

### 9.2. Never Use Exceptions to Mask Consistency Bugs

An anti-pattern:

```text
try:
    delete from ids[]
    delete from timestamps[]
    delete from readings[]  // exception mid-way
catch:
    log "failure"

System keeps using misaligned arrays.
```

If an operation can fail after mutating state, use proper mechanisms: validate/reserve upfront, build copies then commit, journal/rollback, transactions, or isolate unpublished write regions. **Catching an exception without restoring invariants is incomplete error handling.**

### 9.3. Fault Injection

If production code uses custom allocators, I/O, callbacks, persistence, or multi-step pipelines that can fail, inject *failure points* in tests:

```text
Failure point A: before reserving capacity
Failure point B: after allocating temporary columns, before commit
Failure point C: while rebuilding ID->row index
Failure point D: before publishing snapshot
```

At each point, verify expectations:

- Failure **before commit**: old snapshot remains unchanged.
- Failure **after commit**: new state is complete and consistently observable.
- If the system allows partial progress in batches, include checkpoints/idempotency for retries; never call it an atomic operation.

Triggering `OutOfMemoryError` as a fault-injection technique in the JVM is usually unreliable for unit tests. Use allocator/transaction adapter abstractions that simulate deterministic failures at boundaries instead of trying to exhaust the heap.

## 10. Multithreaded Testing: A Reader Must Never See Two Column Versions

Single-threaded tests verify row alignment in sequential command execution. Yet if a writer sorts `ids[]` then `timestamps[]` while a reader reads, the reader can observe **half-old, half-new** state. That happens even when the implementation is completely right in single-threaded runs.

### 10.1. Why `volatile size` Is Insufficient

Updating `volatile size` does not turn four writes/reference assignments into one atomic transaction. If a reader reads the arrays at slightly different moments, it can still fetch data from different versions. This is a **publication and ownership** issue that cannot be fixed merely by adding assertions after the writer finishes.

### 10.2. Valid Models to Design and Test

| Model | Rule | What Tests Must Verify |
| --- | --- | --- |
| **Single writer + barrier** | Writer finishes structural changes before readers start the next phase. | Readers in each phase observe only the committed version. |
| **Shared lock** | Both readers and writers hold the same lock across row-state access. | No observer reads half an operation while a writer holds the lock. |
| **Immutable snapshot** | Writer builds full new state then publishes **one reference**; never mutates internal arrays afterward. | Readers retain one snapshot handle across reads and see consistent data. |
| **Double-buffer + fence/barrier** | Writer writes to buffer unused by readers; swaps at barrier. | Buffer being read is never overwritten early; never reused before readers finish. |
| **Disjoint partitions** | Each worker writes its own row slice; no sort/remove between passes. | No overlap/write races; merged snapshot aligns accurately. |

Snapshot invariant diagram:

```mermaid
flowchart LR
    W["Writer: build complete State v2"] --> V["Validate invariants"]
    V --> P["Publish single State reference"]
    P --> R2["New readers hold v2"]
    OLD["Old readers hold State v1"] --> Q["Read all columns from v1"]
    R2 --> Q2["Read all columns from v2"]
```

### 10.3. Controlled Concurrency Testing Without `Thread.sleep`

To test an implementation using locks or snapshots:

1. Create state `v1` with two records distinct enough to tell apart.
2. Use `CountDownLatch`/`CyclicBarrier` to coordinate when the reader acquires a snapshot and when the writer prepares `v2`.
3. The reader holds **the same snapshot reference** while reading all columns; the writer publishes `v2` once per contract.
4. Assert readers that acquired `v1` see **all of `v1`**, and readers after publication see **all of `v2`**; never "ID from `v2`, value from `v1`".
5. Set timeouts so broken synchronization never hangs the test.

Do not test by running two threads a million times hoping a race shows up; passing proves no race-freedom. Stress tests and concurrency analyzers can supplement, yet the primary guarantee comes from **synchronization design and happens-before relationships**.

### 10.4. What Does a Snapshot Copy Mean?

`rows()` in our example constructs an immutable `List<Sample>` at **the moment an owning thread reads**. Once created, the list never changes when the table is sorted. Yet if a writer mutates arrays **while** `rows()` is executing, it can mix fields from two states. Never treat `rows()` as a multithreaded "atomic snapshot" unless the class enforces proper locking/publication.

## 11. Verify Structure Before Benchmarking

SoA is chosen to improve locality, cut object overhead, and enable batch/SIMD loops. Yet benchmarks are worthless if data alignment is broken.

### 11.1. Cost of Operations by Row Count

| Operation | General Complexity | Specific Costs |
| --- | --- | --- |
| Append within existing capacity | `O(1)` for fixed columns, excluding ID search | Our example scans for duplicate IDs in `O(N)`. |
| Append triggering resize | `O(N)` on resize | Copies all arrays. |
| Stable remove at row `r` | `O(N-r)` for fixed columns | Shifts array slices; memory bandwidth. |
| Swap-remove | `O(1)` for fixed columns | Copies one row, does not preserve order. |
| Sort by comparator | Typically `O(N\log N)` for comparison sort | Sorting `Integer[]` boxes ints; reorder takes another `O(N)`. |
| Reorder via new arrays | `O(N)` per column | Allocates scratch memory, copies by permutation. |
| Building `rows()` for tests | `O(N)` | Allocates objects for observation; keep off hot benchmark paths unless intentional. |
| ID lookup via scan | `O(N)` | Fast lookup needs an index plus index-sync tests. |

The `O(1)` figure for append holds **only excluding the linear duplicate-ID scan** in the illustrative code. A performance benchmark should separate factors: ID checks, capacity reservation, reorder copies, columnar compute loops, and GC costs.

### 11.2. Performance Comparisons Must Not Change Semantics

If replacing stable remove with swap-remove for speed, tests must confirm the workload **does not require order preservation**. If the app relies on chronological traversal, swap-remove can break outputs even while all columns remain aligned.

Likewise, switching `boolean[] present` to a bitmap saves RAM; yet `missing` vs. `0`, permutation, and compaction tests must stay green before accepting the memory win.

### 11.3. A Sound Benchmark Suite

Measure across multiple sizes and distributions:

- `N = 0, 1, 100, 10,000, 1,000,000`, per machine resources.
- Appends with/without resize; frequency of duplicate checks.
- Removals at start/middle/end; stable vs. swap per contract.
- Sorting pre-sorted, reversed, random data, and many duplicate timestamps.
- Alternating valid/missing values; working sets fitting in and exceeding cache.
- Identity, reverse, and random-permutation reorders.

On the JVM, use warmup, multiple iterations/forks, and tools like **JMH** for microbenchmark comparisons. Record allocation rate, GC, peak memory, and throughput/latency. Enabling SIMD/JIT is meaningful only when outputs **match the oracle on the same inputs**; never infer correctness from speed numbers.

### 11.4. ECS and Batch Structural Changes

In ECS, components may share an entity→row map or archetype/chunk storage. Adding/removing components or deleting entities shifts rows. Test:

- Every entity has the exact contracted components after command playback.
- Active queries never suffer invalidation outside engine policy.
- Entity IDs/generations are never paired with another entity's components.
- Command ordering and barrier points are defined; conflicting commands follow policy.
- If the engine runs batch compaction, all component columns and metadata move synchronously.

SIMD can speed up numeric column math, yet **never checks that columns still describe the same entity**. Semantic alignment tests must be independent of SIMD benchmarks.

## 12. Misconceptions When Testing Multiple Arrays Sharing Indices

| Misconception / Mistake | Why Tests Easily Miss It | Fix |
| --- | --- | --- |
| "All arrays have the same length, so they align." | Sorting one column still leaves equal lengths. | Compare full rows against oracle by ID. |
| "Row counts before/after remove match, so it's fine." | Deleting wrong row or shifting one fewer column keeps right `size`. | Check full tuples and removed ID. |
| "Ascending sort is right." | One column sorted alone does not preserve records. | Compare expected tuples; test duplicate timestamps and tie-breaks. |
| "Swap-remove and stable remove return the same order." | Two different contracts. | Write distinct expected outputs per strategy. |
| "Value `0` means no data." | Drops valid 0 readings. | Presence column/bitmap; test both `null` and `0`. |
| "After sorting, row index is still identity." | Row indices shift. | Use stable IDs or generation handles. |
| "An oracle using the same `arraycopy` is independent." | Same bug appears in expected and actual. | `List<Sample>` oracle, golden examples, properties. |
| "Tests passing once means race-free." | Races depend on scheduling. | Proper synchronization, latches/barriers, snapshot tests. |
| "`volatile size` makes four arrays atomic." | Writing multiple references does not commit together. | Publish one immutable State or lock. |
| "Invalid permutation tests only need to catch an exception." | State may already be partially mutated. | Save `before`, assert `after` equals `before`. |
| "Changing random seeds every run finds more bugs." | Failures become hard to reproduce and compare regressions. | Save seeds; use fixed seed suite + extra fuzzing. |
| "Faster benchmark means right algorithm." | Can skip rows, skip validity, or mis-sort. | Test semantic equivalence before measuring. |
| "`BitSet.clear(row)` automatically shifts subsequent bits." | Clears only that row's bit. | Test shifting/rebuilding validity alongside columns. |
| "Switching to SoA always speeds things up." | Layout depends on workload, column count, update patterns. | Measure reads, writes, copies, GC, and full pipeline. |

## 13. Pre-Delivery Testing Checklist

```text
Which columns share a row index?
Can row indices shift after remove/reorder/sort?
Over what scope is logical ID unique and stable?
Are generation handles or slot reuse involved?
Are row range [0, size) and capacity clearly separated?
How are null/missing/zero values represented?
Does append validate IDs/fields and commit the whole row?
Does capacity growth preserve all existing rows?
Does stable remove preserve order of remaining rows?
Does swap-remove copy the whole last row and update the ID map?
Which comparator/tie-breaker does sort use, and does it handle duplicate keys?
Are permutations checked for exact size, uniqueness, and bounds?
Do validity bitmaps move with every permutation/compaction?
Are invalid inputs rejected before mutating state?
Are first/middle/last/empty/single-row and numeric bounds tested?
Are there golden examples and a differently represented oracle?
Are there property tests and reproducible seeded operation traces?
Are there mutation tests to catch forgetting a column?
Do readers/writers use locks, barriers, or immutable snapshots?
Do snapshots keep consistency across all columns for every reader?
Are secondary indices, ECS handles, and stale references tested?
Do benchmarks preserve semantics and run after correctness passes?
Does CI store seeds, failing steps, inputs, expected, and actuals for debugging?
```

## 14. Comprehensive Exercise

A sensor module stores columns `id[]`, `time[]`, `reading[]`, and `present[]`. Rules: positive IDs, unique in the active set; non-negative timestamps; a measurement can be missing; `0` is a valid value.

**Initial operation trace:**

```text
append(id=10, time=300, reading=MISSING)
append(id=20, time=100, reading=0)
append(id=30, time=200, reading=9)
append(id=40, time=100, reading=-3)

sortByTimeThenId()
removeStable(row=1)
append(id=50, time=150, reading=-1)
removeSwap(row=0)
```

### 14.1. Requirements

1. Write the expected row list **after every command**, not only after the last command.
2. After sorting, explain the tie-breaker when `id=20` and `id=40` both have `time=100`.
3. After stable remove, identify which ID is removed and the remaining order.
4. After swap-remove at row 0, identify **every field** of the last row moved, including validity.
5. Write tests comparing actual `rows()` against a `List<Sample>` oracle.
6. Add permutation `[2,0,1]` and its inverse; test duplicate and negative permutations, confirming state stays unchanged on error.
7. Deliberately omit copying validity in swap-remove and prove the test fails.
8. Extend the model with `Map<ID, row>` and write a bidirectional invariant after every operation.
9. Simulate a writer sorting mid-read and design a **deterministically testable** snapshot publication mechanism.
10. If an alerting system requires preserving chronological order, explain why swap-remove may be unsuitable even if faster.

### 14.2. Reference Answer for the Operation Trace

After sorting by ascending `time`, then ascending `id`:

```text
(20, 100, 0)
(40, 100, -3)
(30, 200, 9)
(10, 300, MISSING)
```

After `removeStable(row=1)`, ID 40 is removed and the order of the other three rows stays intact:

```text
(20, 100, 0)
(30, 200, 9)
(10, 300, MISSING)
```

After appending ID 50:

```text
(20, 100, 0)
(30, 200, 9)
(10, 300, MISSING)
(50, 150, -1)
```

After `removeSwap(row=0)`, ID 20 is removed; the last row ID 50 moves to row 0:

```text
(50, 150, -1)
(30, 200, 9)
(10, 300, MISSING)
```

In the final result, data **is no longer sorted by timestamp** because swap-remove does not preserve order. This is not a bug in swap-remove if the contract permits reordering; it is a design bug if consumers continue assuming the arrays remain sorted.

**Conclusion:** When multiple arrays share indices, tests must prove that **every logical ID always travels with all of its fields and presence flags** across append, stable remove, swap-remove, reorder, sort, and compact. Checking only `size` or one column is insufficient. Combine golden examples, immutable row oracles, property tests, and seeded operation traces, alongside invalid inputs, auxiliary index/bitmap checks, and synchronization boundaries. Only after correctness is verified should you evaluate columnar layout impacts on cache locality, ECS, batching, SIMD, and JVM performance.
