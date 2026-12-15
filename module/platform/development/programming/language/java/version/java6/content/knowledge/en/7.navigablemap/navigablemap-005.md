# subMap, headMap, tailMap, and Bound Flags

## 1. Selecting a Key Range While Keeping Both Keys and Values

Suppose a data map has the mappings:

```text
100 -> A
200 -> B
300 -> C
400 -> D
500 -> E
```

The application needs to work with records whose keys are from 200 to 400. That requirement does not yet clarify whether key 200 and key 400 are included.

`NavigableMap<K,V>` provides three method groups to express key-based ranges:

- `subMap`: between two bounds.
- `headMap`: the leading portion up to a bound.
- `tailMap`: the trailing portion from a bound.

`boolean` flags specify whether a key equal to the corresponding bound is included. The result preserves the qualifying key–value pairs, rather than taking only the keys.

The model to understand is: **key order → range condition → flags at each endpoint → a view over the qualifying mappings**. This article uses APIs still applicable in modern Java; the standalone program runs on Java 17 or later.

## 2. Reading Parameters and the Role of Flags Correctly

With integer keys in ascending natural order:

| Call | Selection condition for key k |
| --- | --- |
| `subMap(from, fromInclusive, to, toInclusive)` | Between from and to; each flag decides whether to include/exclude its bound |
| `headMap(to, true)` | k ≤ to |
| `headMap(to, false)` | k < to |
| `tailMap(from, true)` | k ≥ from |
| `tailMap(from, false)` | k > from |

A `true` flag includes a key equal to the bound; `false` excludes it. The overloads with flags return `NavigableMap<K,V>`. See [NavigableMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableMap.html).

Illustrative snippet inside a method, where `records` is the map from the beginning of the article:

```java
NavigableMap<Integer, String> middle =
        records.subMap(200, true, 400, false);
NavigableMap<Integer, String> earlier =
        records.headMap(300, true);
NavigableMap<Integer, String> later =
        records.tailMap(300, false);
```

Results:

```text
middle  = {200=B, 300=C}
earlier = {100=A, 200=B, 300=C}
later   = {400=D, 500=E}
```

The bounds here are **key bounds**, not record count limits, storage capacities, or comparison conditions on the values B/C/D.

## 3. Four Intervals of subMap

With the initial data:

| Call | Key interval notation | Result |
| --- | --- | --- |
| `subMap(200, true, 400, true)` | [200, 400] | {200=B, 300=C, 400=D} |
| `subMap(200, true, 400, false)` | [200, 400) | {200=B, 300=C} |
| `subMap(200, false, 400, true)` | (200, 400] | {300=C, 400=D} |
| `subMap(200, false, 400, false)` | (200, 400) | {300=C} |

Square brackets include the endpoint; parentheses exclude the endpoint. In the Java call, each flag sits immediately after the bound it controls.

One way to prevent mistakes is to write out the inequality first:

```text
Want: 200 <= k < 400
Thus: from=200, fromInclusive=true
      to=400,   toInclusive=false
```

If splitting data into two contiguous intervals, the half-open form partitions the shared boundary cleanly. For example, `[100,300)` and `[300,500)` place key 300 only into the second interval.

Do not manually increment bound 400 to 401 in order to include key 400. That approach is tied to a specific key type and can overflow the value domain; the inclusive flag expresses the intent directly.

## 4. Bounds Do Not Need to Exist in the Map

`subMap(210, true, 390, true)` on the initial data returns `{300=C}`. No mapping needs to exist for 210 or 390.

A valid range can also contain no records initially. For instance, `subMap(210, true, 290, true)` is initially empty, but once key 250 is added to the backing map, that record will appear in the view.

If both bounds are equal to 300:

- `subMap(300, true, 300, true)` can contain the mapping at key 300, if that key exists.
- If either endpoint excludes 300, the result is empty.
- Flags do not synthesize mappings; including a bound only applies to matching data that actually exists.

One bound coming after the other according to the map's order makes the range request invalid and causes `IllegalArgumentException`. On an ascending map, `subMap(400, true, 200, true)` is an example of reversed bounds.

## 5. Conventions of the Flagless Overloads

The following overloads remain current APIs with fixed conventions:

| Call | Equivalent range |
| --- | --- |
| `subMap(from, to)` | `subMap(from, true, to, false)` |
| `headMap(to)` | `headMap(to, false)` |
| `tailMap(from)` | `tailMap(from, true)` |

These conventions belong to the [SortedMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/SortedMap.html) contract.

Thus, with the initial data:

```text
subMap(200, 400) -> {200=B, 300=C}
headMap(300)    -> {100=A, 200=B}
tailMap(300)    -> {300=C, 400=D, 500=E}
```

On a variable declared as `NavigableMap<K,V>`, the flagless overloads are declared to return `SortedMap<K,V>`. If you need to keep calling navigation methods on the result, prefer the overloads with flags instead of casting:

```java
SortedMap<Integer, String> ordinary =
        records.subMap(200, 400);
NavigableMap<Integer, String> navigable =
        records.subMap(200, true, 400, false);
```

This is an illustrative snippet inside a method; it requires importing `SortedMap` and `NavigableMap` from `java.util` and an initialized `records` variable.

## 6. The Result Is a Bounded View, Not a Copy

With `TreeMap`, range results are backed by the original map: matching changes in the original appear in the view; updates/removals through the view affect the original. Calling `put` with a key outside the view's range throws `IllegalArgumentException`. See [TreeMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html).

With view `[200,400)`:

- `put(250,"X")` is valid and inserts the mapping into the backing map.
- `put(200,"B2")` is valid and updates the value of the existing key.
- `put(400,"Z")` is invalid because the upper bound is excluded, even though key 400 exists in the backing map.
- `remove(300)` removes key 300 from the backing map.
- `clear()` removes the mappings belonging to the view, not the entire backing map.

If you need a separate map for independent edits, create `new TreeMap<>(view)`. When the source is typed as `NavigableMap`, the sorted-source constructor preserves the source's ordering. This is a structural copy of mappings, not a deep copy of key or value objects.

## 7. Complete Java Program

Save the file as `MapRangeDemo.java`:

```java
import java.util.Comparator;
import java.util.NavigableMap;
import java.util.SortedMap;
import java.util.TreeMap;

public class MapRangeDemo {
    public static void main(String[] args) {
        NavigableMap<Integer, String> records = new TreeMap<>();
        records.put(100, "A");
        records.put(200, "B");
        records.put(300, "C");
        records.put(400, "D");
        records.put(500, "E");

        NavigableMap<Integer, String> descending =
                new TreeMap<>(Comparator.reverseOrder());
        descending.putAll(records);

        System.out.println("closed="
                + records.subMap(200, true, 400, true));
        System.out.println("left.closed="
                + records.subMap(200, true, 400, false));
        System.out.println("right.closed="
                + records.subMap(200, false, 400, true));
        System.out.println("open="
                + records.subMap(200, false, 400, false));
        System.out.println("head.exclusive="
                + records.headMap(300, false));
        System.out.println("head.inclusive="
                + records.headMap(300, true));
        System.out.println("tail.exclusive="
                + records.tailMap(300, false));
        System.out.println("tail.inclusive="
                + records.tailMap(300, true));

        SortedMap<Integer, String> ordinary =
                records.subMap(200, 400);
        System.out.println("default.sub=" + ordinary);
        System.out.println("missing.bounds="
                + records.subMap(210, true, 390, true));
        System.out.println("equal.closed="
                + records.subMap(300, true, 300, true));
        System.out.println("equal.exclusive="
                + records.subMap(300, true, 300, false));

        NavigableMap<Integer, String> range =
                records.subMap(200, true, 400, false);
        range.put(250, "X");
        range.put(200, "B2");
        System.out.println("base.after.view.put=" + records);

        try {
            range.put(400, "Z");
        } catch (IllegalArgumentException ex) {
            System.out.println("excluded.put=IllegalArgumentException");
        }

        records.put(350, "Y");
        System.out.println("view.after.base.put=" + range);
        range.remove(300);
        System.out.println("base.after.view.remove=" + records);

        NavigableMap<Integer, String> copy = new TreeMap<>(range);
        range.clear();
        System.out.println("base.after.view.clear=" + records);
        System.out.println("copy.after.clear=" + copy);

        System.out.println("descending.range="
                + descending.subMap(400, true, 100, false));
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac --release 17 MapRangeDemo.java
java MapRangeDemo
```

Stdout:

```text
closed={200=B, 300=C, 400=D}
left.closed={200=B, 300=C}
right.closed={300=C, 400=D}
open={300=C}
head.exclusive={100=A, 200=B}
head.inclusive={100=A, 200=B, 300=C}
tail.exclusive={400=D, 500=E}
tail.inclusive={300=C, 400=D, 500=E}
default.sub={200=B, 300=C}
missing.bounds={300=C}
equal.closed={300=C}
equal.exclusive={}
base.after.view.put={100=A, 200=B2, 250=X, 300=C, 400=D, 500=E}
excluded.put=IllegalArgumentException
view.after.base.put={200=B2, 250=X, 300=C, 350=Y}
base.after.view.remove={100=A, 200=B2, 250=X, 350=Y, 400=D, 500=E}
base.after.view.clear={100=A, 400=D, 500=E}
copy.after.clear={200=B2, 250=X, 350=Y}
descending.range={400=D, 300=C, 200=B}
```

How to verify:

1. The first four lines only change flags, so they differ strictly at the two boundary keys.
2. The `headMap` flag decides whether key 300 is in the head; the `tailMap` flag decides whether key 300 is in the tail.
3. Keys 210 and 390 do not exist yet still form a valid interval.
4. Adding/updating through `range` alters the backing data; key 400 is excluded, so it cannot receive value Z.
5. The copy created before clearing the view still holds its own mappings after `clear`.
6. `descending` is a separate map populated initially via `putAll`; it is not cleared alongside `records`.

## 8. Bounds Must Also Be Valid Under the Comparator

The words "head", "tail", "from", and "to" all follow the map's key order. With a descending comparator, key 400 comes before 300, 200, and 100.

Therefore, `subMap(400, true, 100, false)` on a descending map selects 400, 300, and 200. If you bring over an ascending map's call `subMap(100, true, 400, false)` verbatim, the bound order is no longer valid.

The comparator provides the ordering relation rather than changing the value type or flag meaning: `true` still includes a key equal to the bound, and `false` still excludes it. See [Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html).

For custom key types, you must understand the comparison criteria before stating a range. Filtering by a field inside the value V is not something these methods perform on their own.

## 9. Nested Ranges and Common Mistakes

### A Sub-View Cannot Expand Beyond Its Parent View

If `range` has span `[200,400)`, you can request a sub-range such as `[250,350]`. However, you cannot use it to request an upper bound of 450. This is not an "intersect ranges if possible" operation; a bound outside the parent's range throws `IllegalArgumentException`.

Flags also matter: if the parent excludes 400, the child cannot ask to include 400. If you need a wider range, start from an appropriate backing map.

### Bounds Are Not Positional Indices

`subMap(2, true, 5, false)` selects keys from 2 up to before 5, not the second through fourth records. If keys are sparse IDs, the number of resulting records may bear no relation to the difference between the two bounds.

### Creating a View Does Not Make Data Immutable

A view is backed by the original, does not automatically create a snapshot, and does not synchronize across threads. If you need a structurally stable result before further changes, you must copy intentionally. While iterating, you also cannot assume arbitrary structural modifications through another access path are permitted.

### Do Not Treat Flags as Data-Creation Operations

`true` does not insert a record at the endpoint. `false` does not delete that record from the original. Flags only specify which mappings belong within the view's scope.

## 10. Self-Practice

With the ascending map `{10=X, 20=Y, 30=Z, 40=W}`:

1. Retrieve keys greater than 10 and not exceeding 30.
2. Retrieve all keys before 30, excluding 30.
3. Retrieve all keys from 20 onward, including 20.
4. Create view `[20,40)`; is `put(40,"NEW")` through the view valid?
5. If you only want to edit the selected result without editing the original, what step is needed?

Guidance: (1) `subMap(10, false, 30, true)` → `{20=Y,30=Z}`; (2) `headMap(30, false)`; (3) `tailMap(20, true)`; (4) no, key 40 lies on the excluded bound; (5) create a separate map such as `new TreeMap<>(view)` before editing.

Before using a range result, check the key ordering, the inclusivity condition at each endpoint, and whether the result is allowed to affect the backing map.
