# Range Views and Data Updates Through NavigableMap Views

## 1. What Problem Do Range Views Solve?

Suppose a `NavigableMap<Integer, String>` stores data by numeric ID. A task only needs to process IDs from 20 up to before 50. You could copy the qualifying mappings into a new map, but when the goal is to operate directly on the source data within that span, a **range view** expresses the requirement more clearly.

`subMap`, `headMap`, and `tailMap` return views based on key order. They maintain a live connection to the backing map:

- Inserting or updating through the view changes the backing map.
- Inserting or updating through the backing map is reflected in the view if the key is in range.
- Removing through the view removes the corresponding mapping from the backing map.
- The range bounds continue to exist even when no elements currently fall within the span.

Therefore, "the view only shows part of the data" does not mean "editing it does not affect the source data". The shared-data contract still applies in modern Java; see [NavigableMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableMap.html).

## 2. Selecting Ranges and Bound Inclusivity

With integer keys in natural order:

| Call | Visible keys |
| --- | --- |
| `map.subMap(a, true, b, false)` | `a <= key && key < b` |
| `map.subMap(a, true, b, true)` | `a <= key && key <= b` |
| `map.headMap(b, false)` | `key < b` |
| `map.headMap(b, true)` | `key <= b` |
| `map.tailMap(a, true)` | `key >= a` |
| `map.tailMap(a, false)` | `key > a` |

A `true` flag allows a key equal to the bound to participate; `false` excludes that point. Bounds are **key values**, not index positions. Bounds also do not need to exist in the map beforehand.

Example:

```java
// base la NavigableMap<Integer, String>.
NavigableMap<Integer, String> range =
        base.subMap(20, true, 50, false);
```

The interval `[20, 50)` allows keys such as 20, 25, and 49; it disallows 19 or 50. If the backing map uses a custom comparator, all relations must be evaluated according to that comparator. See [TreeMap: range-view methods](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html).

The short overloads use fixed conventions: `subMap(a,b)` is `[a,b)`, `headMap(b)` excludes b, and `tailMap(a)` includes a. Use the overloads with flags when you need to express bounds explicitly and preserve the `NavigableMap` result type in caller code.

## 3. How Do Updates Through a View Work?

Suppose the backing map is:

```text
{10=A, 20=B, 30=C, 40=D, 50=E}
```

The view `[20, 50)` sees `{20=B, 30=C, 40=D}`.

| Operation through range | Behavior in TreeMap example |
| --- | --- |
| `put(25, "X")` | Inserts `25=X` into the backing map |
| `put(30, "C2")` | Replaces the value of key 30 in the backing map |
| `remove(30)` | Deletes the key 30 mapping from the backing map |
| `clear()` | Deletes mappings within the range; keeps data outside the range |
| `get(10)` | Returns null because key 10 is outside the visible portion |
| `remove(10)` | Does not delete key 10 in the backing map |
| `put(50, "BAD")` | Throws `IllegalArgumentException` because 50 is excluded from the range |

You must distinguish **an invisible key** from **a key absent in the backing map**. A null result from a view is not enough to conclude the source data lacks that key.

With maps permitting null values, `get` or `remove` returning null also needs to be interpreted according to the map's contract and context. Examples in this article use only non-null String values so range relationships are easy to follow.

## 4. Complete Program Running on Java 17+

File `NavigableMapRangeUpdates.java`:

```java
import java.util.Collections;
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;

public class NavigableMapRangeUpdates {
    private static void expectRangeError(String label, Runnable action) {
        try {
            action.run();
            throw new AssertionError(label + ": missing exception");
        } catch (IllegalArgumentException expected) {
            System.out.println(label + "=IllegalArgumentException");
        }
    }

    private static void expectReadOnlyError(String label, Runnable action) {
        try {
            action.run();
            throw new AssertionError(label + ": missing exception");
        } catch (UnsupportedOperationException expected) {
            System.out.println(label + "=UnsupportedOperationException");
        }
    }

    public static void main(String[] args) {
        NavigableMap<Integer, String> base = new TreeMap<>();
        base.put(10, "A");
        base.put(20, "B");
        base.put(30, "C");
        base.put(40, "D");
        base.put(50, "E");

        NavigableMap<Integer, String> range =
                base.subMap(20, true, 50, false);
        System.out.println("initial range=" + range);

        range.put(25, "X");
        System.out.println("base after range insert=" + base);
        base.put(35, "Y");
        System.out.println("range after base insert=" + range);
        System.out.println("previous value=" + range.put(30, "C2"));

        for (Map.Entry<Integer, String> entry : range.entrySet()) {
            if (entry.getKey() == 20) {
                entry.setValue("B2");
                break;
            }
        }
        System.out.println("base after value updates=" + base);
        System.out.println("range get(10)=" + range.get(10));
        System.out.println("range remove(10)=" + range.remove(10));
        System.out.println("base still contains 10=" + base.containsKey(10));

        expectRangeError("put excluded upper", () -> range.put(50, "BAD"));
        expectRangeError("nested outside bounds",
                () -> range.subMap(10, true, 30, true));

        Map.Entry<Integer, String> snapshotEntry = range.firstEntry();
        expectReadOnlyError("firstEntry setValue",
                () -> snapshotEntry.setValue("BAD"));

        NavigableMap<Integer, String> readOnly =
                Collections.unmodifiableNavigableMap(range);
        expectReadOnlyError("readOnly put", () -> readOnly.put(25, "BAD"));
        base.put(45, "Z");
        System.out.println("readOnly after base insert=" + readOnly);

        NavigableMap<Integer, String> copy = new TreeMap<>(range);
        range.headMap(30, false).clear();
        System.out.println("base after head clear=" + base);
        range.tailMap(40, true).clear();
        System.out.println("base after tail clear=" + base);
        range.clear();
        System.out.println("base after range clear=" + base);
        System.out.println("readOnly after range clear=" + readOnly);
        System.out.println("copy after range clear=" + copy);

        range.put(20, "NEW");
        System.out.println("base after range reuse=" + base);
    }
}
```

Compile and run with JDK 17 or newer:

```shell
javac -encoding UTF-8 NavigableMapRangeUpdates.java
java NavigableMapRangeUpdates
```

Output:

```text
initial range={20=B, 30=C, 40=D}
base after range insert={10=A, 20=B, 25=X, 30=C, 40=D, 50=E}
range after base insert={20=B, 25=X, 30=C, 35=Y, 40=D}
previous value=C
base after value updates={10=A, 20=B2, 25=X, 30=C2, 35=Y, 40=D, 50=E}
range get(10)=null
range remove(10)=null
base still contains 10=true
put excluded upper=IllegalArgumentException
nested outside bounds=IllegalArgumentException
firstEntry setValue=UnsupportedOperationException
readOnly put=UnsupportedOperationException
readOnly after base insert={20=B2, 25=X, 30=C2, 35=Y, 40=D, 45=Z}
base after head clear={10=A, 30=C2, 35=Y, 40=D, 45=Z, 50=E}
base after tail clear={10=A, 30=C2, 35=Y, 50=E}
base after range clear={10=A, 50=E}
readOnly after range clear={}
copy after range clear={20=B2, 25=X, 30=C2, 35=Y, 40=D, 45=Z}
base after range reuse={10=A, 20=NEW, 50=E}
```

## 5. Tracing Each Update Path in the Program

### Inserting Through the View, Then Through the Source

`range.put(25, "X")` adds 25 to the backing map. Next, `base.put(35, "Y")` makes the view see 35 because this key falls within `[20, 50)`.

There is no manual refresh or sync step between the two variables. They are two ways to access the same underlying data.

If you add `base.put(60, "...")`, the backing map can accept that value while `range` does not see 60. The view only reflects data meeting its bounds.

### Updating an Existing Key

`range.put(30, "C2")` replaces value C with C2 and returns the old value C. It does not create a second key 30.

In `TreeMap`, duplicate keys are determined by comparison order. The comparator must be designed consistently with `equals` to maintain the full map contract. Do not treat range bounds on a view as a mechanism that validates all other business rules.

### Deleting by Sub-Ranges

After populating all data, `range.headMap(30, false).clear()` deletes keys smaller than 30 **within range's span**: 20 and 25. Key 10 remains because it is outside the parent `range`.

`range.tailMap(40, true).clear()` next deletes 40 and 45. Key 50 remains because it was excluded from the start at `range`'s upper bound.

Finally, `range.clear()` deletes the remainder in the span: 30 and 35. The backing map ends up with `{10=A, 50=E}`.

### An Empty View Can Still Be Reused

After being cleared, `range.put(20, "NEW")` is valid because 20 still lies within `[20, 50)`. The backing map receives the new mapping.

The span is tied to the **declared bounds**, not shrunk to the span of keys currently present. Clearing all data does not destroy the view either.

## 6. Why Are Some Entries Modifiable and Others Not?

In the loop over `range.entrySet()`, the example uses `entry.setValue("B2")` to replace the value of key 20. With a modifiable `TreeMap`, entries obtained directly during iteration are linked to the map; value updates through this mechanism propagate back to the source.

Do not retain that entry and use it arbitrarily after the map has undergone structural changes. The entry contract is tied to valid iteration and the specific map's support; see [Map.Entry](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.Entry.html).

Conversely:

```java
Map.Entry<Integer, String> snapshotEntry = range.firstEntry();
```

The entry from the navigation query `firstEntry()` is a snapshot of the mapping at the time of the call and does not support modifying the map via `setValue`. Therefore, the program receives `UnsupportedOperationException` when attempting to do so. Entries from `floorEntry/ceilingEntry/lowerEntry/higherEntry` also belong to the snapshot query group described in [NavigableMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableMap.html).

When you want to replace a value located by a navigation query, you can usually take the key and call `put` or a suitable update API on the map, while ensuring state is not modified out of control between steps.

## 7. A Sub-Range Cannot Exceed the Parent Range

The call:

```java
range.subMap(10, true, 30, true);
```

does not mean "intersect with the parent range and return what remains". It requests bound 10, which lies outside `range`'s lower limit of 20, so the example throws `IllegalArgumentException`.

Similarly, `range.put(50, "BAD")` is not silently ignored even though 50 already exists in the backing map. The update operation must still pass the range access check of the receiver object.

When a sub-bound equals an excluded bound of the parent range, you must check the inclusivity flag as well. When using a reverse comparator, you must also check the order of the two bounds according to the comparator. For example, under descending order, the "from" bound of a `subMap` usually has a numerically larger value than the "to" bound.

Requirements regarding bounds, restricted ranges, and out-of-range keys are specified at [TreeMap.subMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html).

## 8. Modifiable Views, Read-Only Views, and Copies

These three options serve three distinct intents:

| Creation | Shares source data? | Modifiable through returned object? |
| --- | --- | --- |
| `base.subMap(...)` on a modifiable `TreeMap` | Yes | Yes, within range |
| `Collections.unmodifiableNavigableMap(range)` | Yes | No |
| `new TreeMap<>(range)` | No at the map structure level | Yes on the copy |

### Read-Only Does Not Mean Immutable Data

`readOnly` in the example rejects `put`, yet still sees 45 when `base` inserts 45. After `range.clear()`, it also becomes empty.

An unmodifiable wrapper blocks mutation through that access path; it does not prevent the map owner from mutating via other references. See [Collections.unmodifiableNavigableMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html#unmodifiableNavigableMap(java.util.NavigableMap)).

### Copies Do Not Retain Update Links

`copy` was created before the deletions, so it still holds all six mappings after the source has been cleared in that range. The constructor taking a `SortedMap` preserves the source's ordering.

A copy is a new map; it does not retain the range restrictions of `range`. Adding a key outside the old span may be valid on `copy` if it satisfies its comparator.

If you need both an independent copy and to prevent the recipient from modifying it, you can wrap a new `TreeMap` in `unmodifiableNavigableMap`. A structural copy still does not deep-copy mutable key/value objects.

## 9. Things to Control in Real-World Code

### Passing a View Means Passing an Access Path to Source Data

If a method accepts `range` and calls `clear()`, the caller's source data in that span is also deleted. The method contract should clearly state whether it mutates data; callers must choose between a view and a copy accordingly.

Do not use collection range views as a security authorization boundary between untrusted components. They are a modeling and collection-scoping tool, not a replacement for application permission checks.

### Multi-Step Operations Do Not Automatically Become Transactions

Creating a view does not make a read–check–update sequence atomic. Likewise, do not treat bulk update operations such as `putAll` as a transaction that automatically rolls back if an invalid key is encountered.

If the requirement is "either all updates succeed or nothing changes", you must design validation, updating, and concurrency coordination at the appropriate level. Range bounds are only one part of validity conditions.

### Iteration and Structural Mutation Must Follow the Contract

Do not add or remove arbitrarily via the backing map while running a for-each loop over `range.entrySet()`. With `TreeMap`, iterators have structural-modification detection, but you should not rely on it for synchronization.

When removal during iteration is needed, use the iterator itself if it supports removal; when clearing an entire range is needed, `clear` on the range expresses the intent more clearly. Views do not add thread safety to `TreeMap`; see [TreeMap iterator and concurrency rules](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html).

## 10. Testing and Practice

A meaningful test suite needs to cross-check **both the view and the source**, rather than only printing the view:

1. Insert a key within range through the view; verify the source receives the same mapping.
2. Update a key through the source; verify the view sees the new value if the key is in range.
3. Try inserting right on an excluded bound and outside the bounds; verify the exact exception type and that source data was not altered by that failed call.
4. Clear a sub-range; verify keys outside the range remain intact.
5. Clear the entire view, then insert a valid key again; verify the view still keeps its original bounds.
6. Compare a read-only wrapper with a copy: source changes must appear in the wrapper, without altering the structure of the copy.
7. Test an entry from an iteration loop and an entry from `firstEntry`; do not assume every `Map.Entry` has the same mutability.

Exercise: change the upper bound flag from `false` to `true` in the example, and predict the effect on key 50 and the `put excluded upper` case before running. Then write a version that only updates values within the range without adding or removing keys, and verify that all keys outside the range retain their values.
