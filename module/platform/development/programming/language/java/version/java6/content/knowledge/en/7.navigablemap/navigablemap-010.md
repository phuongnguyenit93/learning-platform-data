# Testing Boundary Keys, Empty Ranges, and Reversed Order

## 1. What to Test Instead of Just Printing the Map?

With `NavigableMap`, inputs sitting between two keys usually produce predictable results. Common bugs instead show up where conditions change:

- A query target equal to an existing key.
- A target lying before the smallest key or after the largest key.
- Equal range bounds.
- A valid range containing no data.
- A map using reversed order.

If you only print results and inspect them by eye, an incorrect change can slip past. A test needs **concrete inputs, expected outputs, and clear failure conditions**.

This article uses `TreeMap<Integer,String>` to keep the model small and controllable. The goal is to test the observable contract of `NavigableMap`, not internal JDK tree shapes. Both APIs and syntax apply in modern Java; the standalone program uses Java 17 or later.

## 2. Small Datasets Must Contain Distinguishing Points

Use an ascending map:

```text
10 -> A
20 -> B
30 -> C
```

Purposeful query targets:

| Target | Role |
| --- | --- |
| 5 | Before all keys |
| 10 | Exact first key |
| 20 | Exact middle key |
| 25 | Absent, between 20 and 30 |
| 30 | Exact last key |
| 35 | After all keys |

Example at target 20:

```text
lowerEntry(20)   -> 10=A
floorEntry(20)   -> 20=B
ceilingEntry(20) -> 20=B
higherEntry(20)  -> 30=C
```

At target 25, `lower` and `floor` both pick 20; `ceiling` and `higher` both pick 30. Therefore, testing only 25 will not catch accidentally replacing `floor` with `lower`.

The four methods return null when no key qualifies; whether equality with the target is accepted differs by method name. See [NavigableMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableMap.html).

When a requirement needs both key and value, do not verify only the key. Also verify the value paired with the selected key to catch mismatched result pairing.

## 3. Separating Four Meanings of "Empty"

### The Backing Map Has No Mappings

Neighbor queries find no Entry, regardless of which valid target is chosen.

### A Valid Range Contains No Keys Inside

For example, `[11,19]` contains no keys of the sample data. It is a valid range, not an error.

### Equal Bounds Excluded on at Least One Side

The range `[20,20]` contains key 20 if present; `[20,20)`, `(20,20]`, and `(20,20)` are empty. All combinations must be tested to catch mixed-up inclusivity flags.

### Out-of-Order Bounds

On an ascending map, from 30 to 10 is not a valid empty range. The request is rejected with `IllegalArgumentException`.

These cases must not be collapsed into a single "no data" branch. The range contract of [TreeMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html) distinguishes valid empty ranges, out-of-order bounds, and inserting keys outside a view's range.

## 4. Reversed Order Must Test Navigation Direction as Well

The descending map of the sample data has key order `[30,20,10]`. Not only does iteration reverse direction; navigation relations reverse accordingly.

| Query on descending map | Key result |
| --- | --- |
| lowerKey(20) | 30 |
| floorKey(20) | 20 |
| ceilingKey(20) | 20 |
| higherKey(20) | 10 |

With a map and its own `descendingMap()`, you can verify the symmetry relations on the same target k:

```text
descending.lowerEntry(k)   = ascending.higherEntry(k)
descending.floorEntry(k)   = ascending.ceilingEntry(k)
descending.ceilingEntry(k) = ascending.floorEntry(k)
descending.higherEntry(k)  = ascending.lowerEntry(k)
```

Null results must also obey these relations. Choosing multiple targets, including boundaries and absent keys, helps prevent a single lucky pair of inputs from masking bugs.

At the same time, range bound order must be reversed properly. On a descending map, from 30 to 10 is valid; from 10 to 30 is no longer in order.

## 5. Standalone Test Program

The program explicitly throws `AssertionError` when a result is wrong, so it does not require the `-ea` flag. It does not use Java's `assert` keyword and does not require JUnit to run.

Save the file as `NavigableMapBoundaryTest.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Objects;
import java.util.TreeMap;

public class NavigableMapBoundaryTest {
    static NavigableMap<Integer, String> sample() {
        NavigableMap<Integer, String> map = new TreeMap<>();
        map.put(10, "A");
        map.put(20, "B");
        map.put(30, "C");
        return map;
    }

    static void equal(Object expected, Object actual, String label) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                    label + ": expected=" + expected + ", actual=" + actual);
        }
    }

    static List<Integer> keys(NavigableMap<Integer, String> map) {
        return new ArrayList<>(map.navigableKeySet());
    }

    static void expectIllegalArgument(Runnable action, String label) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError(label + ": expected IllegalArgumentException");
    }

    static void testNavigation() {
        NavigableMap<Integer, String> map = sample();
        equal(10, map.lowerKey(20), "lower at existing key");
        equal(20, map.floorKey(20), "floor at existing key");
        equal(20, map.ceilingKey(20), "ceiling at existing key");
        equal(30, map.higherKey(20), "higher at existing key");

        equal(20, map.lowerKey(25), "lower in gap");
        equal(20, map.floorKey(25), "floor in gap");
        equal(30, map.ceilingKey(25), "ceiling in gap");
        equal(30, map.higherKey(25), "higher in gap");

        equal(null, map.lowerEntry(10), "lower before first");
        equal(10, map.floorKey(10), "floor includes first");
        equal(30, map.ceilingKey(30), "ceiling includes last");
        equal(null, map.higherEntry(30), "higher after last");
        equal(null, map.floorEntry(5), "floor below all");
        equal(null, map.ceilingEntry(35), "ceiling above all");

        Map.Entry<Integer, String> found = map.floorEntry(25);
        equal(Map.entry(20, "B"), found, "entry key and value");
        equal(3, map.size(), "lookups do not remove");

        NavigableMap<Integer, String> empty = new TreeMap<>();
        equal(null, empty.lowerEntry(20), "empty lower");
        equal(null, empty.floorEntry(20), "empty floor");
        equal(null, empty.ceilingEntry(20), "empty ceiling");
        equal(null, empty.higherEntry(20), "empty higher");

        map.put(20, null);
        Map.Entry<Integer, String> nullValue = map.floorEntry(20);
        equal(true, nullValue != null, "null value is an existing entry");
        equal(null, nullValue.getValue(), "existing entry has null value");
    }

    static void testRanges() {
        NavigableMap<Integer, String> map = sample();

        equal(List.of(10, 20, 30),
                keys(map.subMap(10, true, 30, true)), "closed");
        equal(List.of(10, 20),
                keys(map.subMap(10, true, 30, false)), "left closed");
        equal(List.of(20, 30),
                keys(map.subMap(10, false, 30, true)), "right closed");
        equal(List.of(20),
                keys(map.subMap(10, false, 30, false)), "open");

        equal(List.of(10), keys(map.headMap(20, false)), "head excludes");
        equal(List.of(10, 20), keys(map.headMap(20, true)), "head includes");
        equal(List.of(30), keys(map.tailMap(20, false)), "tail excludes");
        equal(List.of(20, 30), keys(map.tailMap(20, true)), "tail includes");

        equal(List.of(20),
                keys(map.subMap(20, true, 20, true)), "equal closed");
        equal(List.of(),
                keys(map.subMap(20, true, 20, false)), "equal right open");
        equal(List.of(),
                keys(map.subMap(20, false, 20, true)), "equal left open");
        equal(List.of(),
                keys(map.subMap(20, false, 20, false)), "equal both open");

        NavigableMap<Integer, String> gap =
                map.subMap(11, true, 19, true);
        equal(true, gap.isEmpty(), "valid empty range");
        gap.put(15, "X");
        equal("X", map.get(15), "empty view accepts in-range key");

        expectIllegalArgument(
                () -> map.subMap(30, true, 10, true), "reversed bounds");

        NavigableMap<Integer, String> restricted =
                map.subMap(10, true, 30, false);
        expectIllegalArgument(
                () -> restricted.put(30, "NEW"), "excluded endpoint");
        equal("C", map.get(30), "failed endpoint write preserves value");
    }

    static void testReverse() {
        NavigableMap<Integer, String> ascending = sample();
        NavigableMap<Integer, String> descending = ascending.descendingMap();

        equal(List.of(30, 20, 10), keys(descending), "descending keys");
        equal(30, descending.lowerKey(20), "descending lower");
        equal(10, descending.higherKey(20), "descending higher");

        for (int query : new int[] {5, 10, 20, 25, 30, 35}) {
            equal(ascending.higherEntry(query),
                    descending.lowerEntry(query), "reverse lower " + query);
            equal(ascending.ceilingEntry(query),
                    descending.floorEntry(query), "reverse floor " + query);
            equal(ascending.floorEntry(query),
                    descending.ceilingEntry(query), "reverse ceiling " + query);
            equal(ascending.lowerEntry(query),
                    descending.higherEntry(query), "reverse higher " + query);
        }

        equal(List.of(30, 20),
                keys(descending.subMap(30, true, 10, false)),
                "descending range");
        expectIllegalArgument(
                () -> descending.subMap(10, true, 30, false),
                "wrong descending bounds");
        equal(ascending, descending.descendingMap(), "reverse twice");
    }

    public static void main(String[] args) {
        testNavigation();
        System.out.println("navigation=PASS");
        testRanges();
        System.out.println("ranges=PASS");
        testReverse();
        System.out.println("reverse=PASS");
        System.out.println("ALL PASS");
    }
}
```

Compile and run with JDK 17 or newer:

```shell
javac --release 17 NavigableMapBoundaryTest.java
java NavigableMapBoundaryTest
```

Stdout when all checks pass:

```text
navigation=PASS
ranges=PASS
reverse=PASS
ALL PASS
```

If a check fails, the program throws `AssertionError` with the label, expected value, and actual value. It does not print the PASS lines of uncompleted groups.

## 6. Why Is the Test Suite Organized This Way?

### Result Comparison Handles Nulls

The `equal` method uses `Objects.equals`, allowing null results to be checked without invoking methods on null. See [Objects.equals](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html#equals(java.lang.Object,java.lang.Object)).

In particular, `equal(Map.entry(20,"B"), found,...)` checks both key and value. `Map.entry` is not used to create pairs with nulls in the example; the null-value case is tested separately afterward.

### Exceptions Must Match the Expected Type

`expectIllegalArgument` only treats `IllegalArgumentException` as the expected outcome. If the action throws no error, the test helper itself fails. If a different error type occurs, that error is not swallowed.

This avoids tests that catch every `Exception` and report success even when the program failed for a completely different reason.

### Do Not Use Map.equals to Verify Iteration Order

Two maps with the same mappings can be equal under `Map.equals` even if their iteration orders differ. Therefore, the program converts keys to a `List` to verify `[30,20,10]` accurately.

The `reverse twice` check at the end only confirms the same mappings; the key-list check earlier is what verifies traversal direction.

### Each Group Has Its Own Data

`sample()` creates a fresh map for each group. Testing null values in the navigation group does not pollute data in the ranges group. Adding 15 to demonstrate that an empty view remains usable also does not affect the reverse group.

### Expected Results Do Not Re-Call the Operation Under Test

Checking `floorKey(20)` uses the concrete expectation 20, rather than calling `floorKey(20)` again to compute the "answer". The symmetry checks on the reversed map are only supplementary checks; concrete assertions such as `descending.lowerKey(20)=30` still explicitly define the required direction.

## 7. Scenarios to Add According to Your Application

The example suite covers core boundaries of integer keys, but business data may additionally need:

- Actual minimum/maximum keys of the type used, especially if application code manually adds/subtracts to form bounds.
- Composite keys sharing the primary criterion while differing in the secondary criterion.
- Custom comparators with keys considered equivalent.
- Sub-views at bounds already excluded by the parent, to verify they do not widen the scope.
- Clearing a range through a view and verifying that only qualifying mappings are removed from the backing map.
- Changing values in the map after obtaining an Entry to verify snapshot behavior per contract.
- Single-mapping maps and maps with large gaps between keys.

Do not synthesize "immediately before / immediately after" keys via arbitrary addition or subtraction when the key type lacks a well-defined successor rule. Choose sample data matching the defined ordering.

If the application uses concurrent structures, concurrency requirements must be tested separately. A single-threaded program printing ALL PASS does not prove multi-threaded operation sequences are safe.

## 8. Try Making Tests Fail to Confirm They Are Meaningful

You can practice on your own copy of the code:

1. In the first navigation check, replace `floorKey(20)` with `lowerKey(20)`. The check must report expected 20 but actual 10.
2. Change the upper bound flag of `[10,30)` to true while keeping expected `[10,20]`. The check must fail due to the extra 30.
3. Change `descending.lowerKey(20)` to `descending.higherKey(20)` while keeping expected 30. The check must catch that 10 is wrong.
4. Remove the call inside the lambda of an exception test so the action does nothing. The exception helper must fail.

These experiments help verify that the test suite catches the exact kinds of bugs you care about. Restore the valid code after each experiment so earlier failures do not mask later ones.

The goal is to confirm boundary equality behavior, distinguish emptiness from invalid bounds, and read every relation according to the map's actual ordering. Test count only matters when each case guards a concrete distinction.
