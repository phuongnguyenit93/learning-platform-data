# NavigableMap: Key-Ordered Maps and Navigation Queries

## 1. When Exact Key Lookup Is Not Enough

A `Map<K, V>` stores **key → value** associations. For example:

```text
0   -> "base"
100 -> "standard"
500 -> "premium"
```

`get(100)` retrieves the value associated with the exact key 100. However, if a user enters 320 and we need the nearest configuration that becomes effective without exceeding 320, the key to find is 100. `get(320)` does not do that on its own.

`NavigableMap<K, V>` adds queries based on key order: the key immediately before a target, the greatest key not exceeding a target, the first key reaching a target, or the key immediately after a target. When the associated data is also needed, it directly returns the corresponding key–value pair.

Distinguish the roles:

| Type | Focus |
| --- | --- |
| `Map<K, V>` | Mapping and exact-key lookup |
| `SortedMap<K, V>` | Key-ordered mapping, endpoints, and range views |
| `NavigableMap<K, V>` | Adds neighbor lookup, inclusive/exclusive bound selection, and reverse order |
| `TreeMap<K, V>` | A concrete implementation based on a balanced tree |

We usually declare variables according to the needed behavior:

```java
// Illustrative snippet; requires importing java.util.NavigableMap and TreeMap.
NavigableMap<Integer, String> tiers = new TreeMap<>();
```

If the variable only has type `Map`, methods such as `floorEntry` are not present on that type, even if the actual object is a `TreeMap`.

The examples in this article run on Java 17 or later and use current APIs.

## 2. What Does Key-Ordered Mean?

### 2.1. Not Insertion Order or Value Order

Inserting keys in the order 500, 0, 100 still produces the natural key order:

```text
{0=base, 100=standard, 500=premium}
```

The order is determined by:

- The natural ordering of K, if no comparator is provided.
- Or the `Comparator<? super K>` configured when creating the map.

The value V does not need to be comparable and does not participate in determining position. Replacing `"standard"` with `"updated"` does not move key 100 to another position. Two different keys are also allowed to map to the same value.

This is not a way to "sort a map by value". If you need to find the minimum value or rank prices by an attribute in V, another suitable index structure or algorithm is required.

### 2.2. Key Uniqueness Also Follows Key Comparison

With `TreeMap`, keys whose comparison result is 0 are treated as the same mapping position. Calling `put` at that position replaces the previous value instead of adding an independent mapping.

The ordering should be consistent with the key's `equals` method to comply with the general `Map` contract. Do not use a comparator based on only a single field and assume that all objects unequal by `equals` still have separate keys. Also, do not mutate a field involved in comparison of a key while it is in the tree: the structure does not automatically re-sort itself after the object changes.

These characteristics regarding ordering and key equality are described in the [TreeMap API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html).

## 3. Four Search Directions Around a Target

Suppose the map uses ascending numeric keys. For a target x, the rules are:

| Search side | Condition on key k | Key only | Both key and value |
| --- | --- | --- | --- |
| Immediately before, exclusive | Greatest k with `k < x` | `lowerKey(x)` | `lowerEntry(x)` |
| Before, inclusive | Greatest k with `k <= x` | `floorKey(x)` | `floorEntry(x)` |
| After, inclusive | Least k with `k >= x` | `ceilingKey(x)` | `ceilingEntry(x)` |
| Immediately after, exclusive | Least k with `k > x` | `higherKey(x)` | `higherEntry(x)` |

If there is no candidate, the method returns `null`. The target does not need to exist in the map. These methods only search; they do not remove mappings. The contract is specified in the [NavigableMap API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableMap.html).

With keys `[0, 100, 500]`:

| x | lowerKey | floorKey | ceilingKey | higherKey |
| --- | --- | --- | --- | --- |
| -1 | null | null | 0 | 0 |
| 0 | null | 0 | 0 | 100 |
| 100 | 0 | 100 | 100 | 500 |
| 320 | 100 | 100 | 500 | 500 |
| 500 | 100 | 500 | 500 | null |
| 600 | 500 | 500 | null | null |

At x = 100, `floor` and `ceiling` accept the target 100 itself; `lower` and `higher` skip it. At x = 320, no key equals the target, so the two methods on each side return the same key.

The terms "before", "after", "smaller", and "larger" must always be understood according to the map's comparator. Under a reversed order, they are no longer directly synonymous with smaller/larger in numeric value.

## 4. Choosing Key or Entry?

### 4.1. When the Associated Value Is Needed, Entry Expresses Intent More Directly

You can retrieve the key and then call `get`:

```java
// Illustrative snippet; tiers has type NavigableMap<Integer, String>.
Integer key = tiers.floorKey(320);
if (key != null) {
    String value = tiers.get(key);
    System.out.println(value);
}
```

However, if the goal is to find the effective configuration, `floorEntry` expresses it more completely:

```java
// Illustrative snippet.
Map.Entry<Integer, String> selected = tiers.floorEntry(320);
if (selected != null) {
    System.out.println(selected.getKey());
    System.out.println(selected.getValue());
}
```

Using Entry avoids looking up the key a second time and keeps the selected key–value association clear for that call. It does not turn an entire multi-step business operation into a transaction or lock the data against concurrent modification.

If only the key threshold is needed for display or further calculation, the Key form is sufficient.

### 4.2. A Null Entry Differs from an Entry with a Null Value

`TreeMap` allows null values. Therefore, you must distinguish:

```text
entry == null
    -> No mapping satisfies the navigation condition.

entry != null and entry.getValue() == null
    -> A mapping exists; the value stored there is null.
```

Meanwhile, `get(key)` returning null can mean either the key is absent or the key is present with a null value. Use `containsKey` when you need to distinguish those two cases.

With `Integer`-keyed maps, avoid assigning a potentially null navigation result directly to `int`: unboxing will throw `NullPointerException`.

The main examples do not use null keys. A `TreeMap` using natural ordering does not accept null keys; the policy of a custom comparator or another implementation must be examined separately.

### 4.3. A Navigation Entry Is a Snapshot of the Mapping

An entry returned by `floorEntry`, `ceilingEntry`, `lowerEntry`, `higherEntry`, `firstEntry`, or `lastEntry` represents the mapping at the time of the call. On `TreeMap`, they do not support `setValue`; to update the map, use an appropriate map operation such as `put`.

For example:

```text
Call floorEntry(320) -> 100=standard
Then put(100, "updated")

Saved entry          -> still 100=standard
Current mapping      -> 100=updated
```

This is a **shallow** snapshot of the reference pair. If V is a mutable object, modifying that object itself can still be observed through the retrieved reference. It is not a deep copy of all data.

Do not infer that every `Map.Entry` in Java has the same mutability. Entries obtained through other APIs, such as an iterator of a specific map implementation, may have a different contract.

## 5. First, Last, and Poll Operations

| Purpose | Method | When map is empty |
| --- | --- | --- |
| View first mapping | `firstEntry()` | `null` |
| View last mapping | `lastEntry()` | `null` |
| Get first key | `firstKey()` | Throws `NoSuchElementException` |
| Get last key | `lastKey()` | Throws `NoSuchElementException` |
| Get and remove first mapping | `pollFirstEntry()` | `null` |
| Get and remove last mapping | `pollLastEntry()` | `null` |

"First" and "last" follow the current ordering. On a map with ascending natural keys, first has the smallest key and last has the largest key.

Do not replace `lastEntry` with `pollLastEntry` just to read the last element: `poll` mutates the data. Removal operations also depend on whether the map or view allows modification.

## 6. Order-Related Views

### 6.1. Navigable Key Set

`navigableKeySet()` returns a `NavigableSet<K>` that is a view of the keys. It is useful when you only need to navigate among key bounds without needing V.

`descendingKeySet()` gives the reversed key order; `descendingMap()` gives the entire map in reversed order.

These are backed views. Removing a key through a key set that supports removal removes the corresponding mapping from the map. You cannot add a key through the key set to invent an unspecified V; add mappings using `put`.

### 6.2. Ranges with Inclusive or Exclusive Bounds

With ascending keys:

```java
// Illustrative snippet.
NavigableMap<Integer, String> window =
        tiers.subMap(100, true, 500, false);
```

The view accepts only keys in `[100, 500)`. The two booleans decide whether each endpoint is included.

- Changing a mapping through window affects the backing map.
- Inserting a key outside the range through window is rejected.
- Navigation queries on window only consider keys within that range.

If the backing map has key 500 but window excludes 500, `window.ceilingKey(300)` may return null even though `tiers.ceilingKey(300)` returns 500.

This is not an independent copy; changes to the backing map within the range also appear in window. `headMap` and `tailMap` create similar one-sided views.

### 6.3. Reversed Order Also Reverses Navigation Direction

If the existing keys are `[0, 100, 200, 500]`, the reversed view has the order `[500, 200, 100, 0]`.

On that view, `lowerKey(100)` returns 200: 200 comes before 100 in the reversed order. When creating a range on a reversed map, the two bounds must also be valid according to the reversed comparator, not the default ascending numeric order.

## 7. Complete Program

Save as **NavigableMapOverview.java**. The `pollLastEntry` part intentionally runs on a copy so we can observe the get-and-remove operation without losing a mapping in `tiers` used for comparison.

```java
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;

public class NavigableMapOverview {
    static void printKeys(NavigableMap<Integer, String> map, int target) {
        System.out.printf("%d | %s | %s | %s | %s%n",
                target, map.lowerKey(target), map.floorKey(target),
                map.ceilingKey(target), map.higherKey(target));
    }

    public static void main(String[] args) {
        NavigableMap<Integer, String> tiers = new TreeMap<>();
        tiers.put(500, "premium");
        tiers.put(0, "base");
        tiers.put(100, "standard");
        System.out.println("Map: " + tiers);
        System.out.println("Keys: " + tiers.navigableKeySet());
        System.out.println("x | lower | floor | ceiling | higher");
        for (int target : new int[]{-1, 0, 100, 320, 500, 600}) {
            printKeys(tiers, target);
        }

        Map.Entry<Integer, String> selected = tiers.floorEntry(320);
        if (selected == null) throw new AssertionError("Missing base tier");
        System.out.println("Tier for 320: " + selected);
        tiers.put(100, "updated");
        System.out.println("Saved entry: " + selected);
        System.out.println("Current mapping: " + tiers.get(100));
        try {
            selected.setValue("illegal");
        } catch (UnsupportedOperationException ex) {
            System.out.println("Navigation entry cannot setValue");
        }

        NavigableMap<Integer, String> window =
                tiers.subMap(100, true, 500, false);
        System.out.println("Window: " + window);
        window.put(200, "extra");
        System.out.println("Base after view.put: " + tiers);
        System.out.println("Window ceilingKey(300): " + window.ceilingKey(300));
        System.out.println("Base ceilingKey(300): " + tiers.ceilingKey(300));
        System.out.println("Descending: " + tiers.descendingMap());
        System.out.println("Descending lowerKey(100): " +
                tiers.descendingMap().lowerKey(100));

        NavigableMap<Integer, String> copy = new TreeMap<>(tiers);
        System.out.println("Polled last from copy: " + copy.pollLastEntry());
        System.out.println("Copy after poll: " + copy);
        System.out.println("Base still has 500: " + tiers.containsKey(500));

        NavigableMap<Integer, String> nullableValues = new TreeMap<>();
        nullableValues.put(10, null);
        Map.Entry<Integer, String> nullableEntry =
                nullableValues.floorEntry(10);
        System.out.println("Entry exists: " + (nullableEntry != null));
        System.out.println("Entry value: " + nullableEntry.getValue());
        System.out.println("get missing: " + nullableValues.get(99));
        System.out.println("get present null: " + nullableValues.get(10));

        NavigableMap<Integer, String> empty = new TreeMap<>();
        System.out.println("Empty firstEntry: " + empty.firstEntry());
        System.out.println("Empty floorKey: " + empty.floorKey(10));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 NavigableMapOverview.java
java NavigableMapOverview
```

Expected output:

```text
Map: {0=base, 100=standard, 500=premium}
Keys: [0, 100, 500]
x | lower | floor | ceiling | higher
-1 | null | null | 0 | 0
0 | null | 0 | 0 | 100
100 | 0 | 100 | 100 | 500
320 | 100 | 100 | 500 | 500
500 | 100 | 500 | 500 | null
600 | 500 | 500 | null | null
Tier for 320: 100=standard
Saved entry: 100=standard
Current mapping: updated
Navigation entry cannot setValue
Window: {100=updated}
Base after view.put: {0=base, 100=updated, 200=extra, 500=premium}
Window ceilingKey(300): null
Base ceilingKey(300): 500
Descending: {500=premium, 200=extra, 100=updated, 0=base}
Descending lowerKey(100): 200
Polled last from copy: 500=premium
Copy after poll: {0=base, 100=updated, 200=extra}
Base still has 500: true
Entry exists: true
Entry value: null
get missing: null
get present null: null
Empty firstEntry: null
Empty floorKey: null
```

Comparing the `Saved entry` line with `Current mapping` shows that an entry snapshot differs from a backed map view. The `Base after view.put` line shows that a window can modify the backing data. These two mechanisms should not be confused merely because both return a Java object.

## 8. Applications and Limits of Key-Based Lookup

### 8.1. Configurations Effective from a Threshold

If the configuration at key k takes effect from k until before the next threshold, use `floorEntry(x)`. At the exact threshold 100, the configuration for 100 must be chosen; `lowerEntry(100)` would pick the wrong previous threshold.

You must define the behavior when x is smaller than every threshold: whether there is a default configuration, the request is rejected, or missing data is reported. Do not assume there is always a key 0 if the domain also permits negative values.

### 8.2. Choosing the Minimum Level That Meets a Requirement

If the key is capacity and V is the service plan configuration, `ceilingEntry(requested)` chooses the smallest capacity that is still sufficient. If there is no candidate, it returns null; the out-of-supported-range case must be handled.

### 8.3. Navigating Across Versions or Thresholds

`higherEntry(currentKey)` gets the version with the next key, while `lowerEntry(currentKey)` gets the previous version. Do not use `ceilingEntry` if the requirement is to move past the current threshold; it can return the current threshold itself.

Navigation functions do not maintain traversal state. Repeated calls with the same target on unchanged data will continue to return the same result.

### 8.4. Do Not Infer Distance or Interval Semantics

"Closest" in the contract means the candidate adjacent to the target on one side according to the ordering, not the candidate with the smallest arithmetic distance. To get the closest by distance, you must fetch both sides and apply your own rule.

Similarly, if the key is the start time and V also holds the end time of an appointment, `floorEntry(time)` only finds the appointment with the nearest suitable start threshold. It does not prove that the appointment is still active or resolve overlapping intervals. You must check additional fields in V or use a different indexing model.

## 9. Cost and Concurrent Access

`TreeMap` is based on a red–black tree. `get`, `put`, `remove`, and `containsKey` run in O(log n) time. Navigation queries also search along the height of the tree, so they cost O(log n) comparisons; total cost also depends on the comparator.

If you only need exact-key lookup and do not need ordering relationships, consider the characteristics of a structure like `HashMap`. There is no benefit to choosing a tree expecting constant-time average key lookup.

To iterate over all mappings, use an iterator or for-each loop on `entrySet` in the desired order rather than repeatedly calling `higherEntry` for each key. Searching n times can cost O(n log n), whereas traversing the entire tree via an iterator takes O(n) time.

`NavigableMap` is an interface and does not force every implementation to have the same performance or concurrency policy. `TreeMap` does not synchronize multi-threaded access. A sequence of "find candidate, check, update" is not automatically atomic; an entry snapshot also does not lock that mapping for the caller. Under concurrent access, an ownership or synchronization mechanism appropriate for the entire business operation is required.

## 10. Common Mistakes and Practice

| Mistake | Fix |
| --- | --- |
| Thinking the map is sorted by value | Check the key comparator |
| Using `get` to find the nearest threshold | Choose the navigation method by side and inclusivity |
| Using `higher` instead of `ceiling` | Test with an input equal to an existing key |
| Unboxing a null result | Keep the wrapper type and check first |
| Confusing a null value with a missing mapping | Check the entry or `containsKey` appropriately |
| Calling `setValue` on a navigation entry | Update through the map, following its contract |
| Using `poll` just to peek | Use `firstEntry` or `lastEntry` |
| Treating `subMap` as a copy | Recognize the backed relationship and key bounds |
| Using a comparator on only part of the identity | Redefine what makes a key unique |
| Treating a selected entry as a reserved resource | Design synchronization for the whole business operation |

Self-check exercises:

1. With `{10=A, 30=B, 50=C}`, predict the four Key queries for targets 30 and 40. At 30 you should get `10, 30, 30, 50`; at 40 you should get `30, 30, 50, 50`.
2. Select `floorEntry(40)`, then change the value at key 30. Verify that the saved entry and the current value can differ.
3. Create `subMap(10, true, 50, false)`. Explain why querying `ceilingKey(40)` on the view returns null even though the backing map has key 50.
4. Add a key with a null value, then distinguish "an entry exists with a null value" from "no entry exists". Do not call `getValue` when the entry is null.
5. Use a copy of the map to test `pollFirstEntry` until empty. Verify that each poll reduces the number of mappings by one and the final call returns null.

When choosing a navigation query, clearly determine the key ordering, the search side, whether equality is accepted, whether only the key or both key and value are needed, and the behavior when no mapping exists. That is the foundation for using `NavigableMap` accurately with your business data.
