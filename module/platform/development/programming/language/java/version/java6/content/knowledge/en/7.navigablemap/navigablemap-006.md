# descendingMap and navigableKeySet in NavigableMap

## 1. Same Data, Multiple Ways to Observe It

A `NavigableMap<K, V>` may need to serve two use cases:

- Iterating over all key–value pairs in reverse order.
- Looking up and processing only the keys, while still needing navigation capabilities.

`descendingMap()` and `navigableKeySet()` address those two needs through **views**. A view allows operating on the same underlying data through another interface or ordering; it does not automatically create an independent copy.

With the map `{10=A, 20=B, 30=C}` in natural order:

```java
// map la NavigableMap<Integer, String>.
NavigableMap<Integer, String> descending = map.descendingMap();
NavigableSet<Integer> keys = map.navigableKeySet();
```

`descending` observes the mappings in order `30, 20, 10`, while `keys` observes the keys in order `10, 20, 30`. These APIs remain part of modern Java; see [NavigableMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableMap.html).

## 2. descendingMap Reverses the Entire Meaning of Order

`descendingMap()` returns a `NavigableMap<K, V>`, preserving the mappings while reversing the key order relative to the map on which it is called. It does not sort by value `V`.

The effect goes beyond printing lines backward:

| On natural map with keys [10, 20, 30] | On reversed view |
| --- | --- |
| `firstKey()` is 10 | `firstKey()` is 30 |
| `lastKey()` is 30 | `lastKey()` is 10 |
| `lowerKey(20)` is 10 | `lowerKey(20)` is 30 |
| `higherKey(20)` is 30 | `higherKey(20)` is 10 |
| `floorKey(25)` is 20 | `floorKey(25)` is 30 |
| `ceilingKey(25)` is 30 | `ceilingKey(25)` is 20 |

Relations are evaluated according to the comparator of the view in use. "Less than" under a reversed order may be arithmetically larger. The `descendingMap` contract specifies reversing both iteration direction and navigation relations; see [NavigableMap.descendingMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableMap.html).

If the original map already uses a reverse comparator, `descendingMap()` reverses that ordering again. Do not assume "descending" always means larger numbers come first; it means the reverse of the **source ordering**.

Calling `map.descendingMap().descendingMap()` twice produces a view equivalent in ordering and data to the original map. Do not rely on reference comparison `==` to check this equivalence.

## 3. navigableKeySet Is a Key Set with Navigation

`navigableKeySet()` returns a `NavigableSet<K>`. Besides iterating over keys, callers can use:

- `lower/floor/ceiling/higher` to find keys around a target.
- `first/last` to view the two endpoints.
- `subSet/headSet/tailSet` to obtain key ranges.
- `descendingSet` or a reverse iterator to change traversal direction.

For example, with keys `[10, 25, 30, 40]`, `keys.floor(27)` is 25 and `keys.ceiling(27)` is 30. These operations work on keys; they do not return mapped values. See [NavigableSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableSet.html).

Regarding return types, `Map.keySet()` provides `Set<K>`; `navigableKeySet()` directly provides `NavigableSet<K>`. When navigation is needed, use the appropriately typed API instead of casting the key set. See [Map.keySet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html#keySet()).

### Ways to Obtain Keys in Reverse Order

The following three expressions have the same meaning regarding keys and traversal direction:

```java
map.descendingKeySet();
map.descendingMap().navigableKeySet();
map.navigableKeySet().descendingSet();
```

They are all views over the source data. Behavioral equivalence does not require the returned objects to be the same reference.

## 4. Mutability Differs Between the Two Types of Views

With a modifiable `TreeMap`:

| Operation | Effect |
| --- | --- |
| `descending.put(k, v)` | Adds/updates the mapping in the backing map |
| `descending.remove(k)` | Removes the mapping from the backing map |
| `keys.remove(k)` | Also removes the mapping for key k in the backing map |
| `keys.clear()` | Removes mappings belonging to the visible key set |
| `keys.add(k)` | Not supported |
| `keys.addAll(...)` | Not supported |

A key set lacks information about the value `V` to perform a normal mapping insertion. Therefore, to insert a key and value, use `put` on the map.

A key set that does not support addition can still support removal. Do not infer that because `keys.add` is rejected, `keys.remove` or `clear` cannot mutate the data. This contract is explicitly documented at [TreeMap.navigableKeySet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html).

The table describes views of the modifiable `TreeMap` in the example. If the source is a read-only map or wrapper, mutations are further restricted by the source's contract.

## 5. Complete Example Running on Java 17+

File `NavigableMapViewsDemo.java`:

```java
import java.util.NavigableMap;
import java.util.NavigableSet;
import java.util.TreeMap;
import java.util.TreeSet;

public class NavigableMapViewsDemo {
    public static void main(String[] args) {
        NavigableMap<Integer, String> base = new TreeMap<>();
        base.put(10, "A");
        base.put(20, "B");
        base.put(30, "C");

        NavigableMap<Integer, String> descending = base.descendingMap();
        NavigableSet<Integer> keys = base.navigableKeySet();

        System.out.println("base=" + base);
        System.out.println("descending=" + descending);
        System.out.println("descending first/last="
                + descending.firstKey() + "/" + descending.lastKey());
        System.out.println("descending lowerKey(20)=" + descending.lowerKey(20));
        System.out.println("descending floorKey(25)=" + descending.floorKey(25));
        System.out.println("descending ceilingKey(25)="
                + descending.ceilingKey(25));
        System.out.println("descending higherKey(20)="
                + descending.higherKey(20));

        descending.put(40, "D");
        System.out.println("base after descending put=" + base);
        System.out.println("keys after descending put=" + keys);

        System.out.println("key remove(20)=" + keys.remove(20));
        System.out.println("base after key removal=" + base);
        base.put(25, "X");
        System.out.println("keys after base put=" + keys);
        System.out.println("keys floor(27)=" + keys.floor(27));
        System.out.println("keys ceiling(27)=" + keys.ceiling(27));
        System.out.println("descendingKeySet=" + base.descendingKeySet());
        System.out.println("descending navigableKeySet="
                + descending.navigableKeySet());

        NavigableMap<Integer, String> mapCopy = new TreeMap<>(descending);
        NavigableSet<Integer> keyCopy = new TreeSet<>(keys);

        try {
            keys.add(50);
            throw new AssertionError("keys.add should fail");
        } catch (UnsupportedOperationException expected) {
            System.out.println("keys.add=UnsupportedOperationException");
        }

        NavigableSet<Integer> tail = keys.tailSet(25, true);
        System.out.println("tail pollFirst=" + tail.pollFirst());
        System.out.println("base after poll=" + base);

        keys.subSet(10, true, 40, false).clear();
        System.out.println("base after range clear=" + base);
        System.out.println("descending after range clear=" + descending);
        System.out.println("mapCopy=" + mapCopy);
        System.out.println("keyCopy=" + keyCopy);
        System.out.println("double descending keys="
                + descending.descendingMap().navigableKeySet());
    }
}
```

Compile and run with JDK 17 or newer:

```shell
javac -encoding UTF-8 NavigableMapViewsDemo.java
java NavigableMapViewsDemo
```

Exact output:

```text
base={10=A, 20=B, 30=C}
descending={30=C, 20=B, 10=A}
descending first/last=30/10
descending lowerKey(20)=30
descending floorKey(25)=30
descending ceilingKey(25)=20
descending higherKey(20)=10
base after descending put={10=A, 20=B, 30=C, 40=D}
keys after descending put=[10, 20, 30, 40]
key remove(20)=true
base after key removal={10=A, 30=C, 40=D}
keys after base put=[10, 25, 30, 40]
keys floor(27)=25
keys ceiling(27)=30
descendingKeySet=[40, 30, 25, 10]
descending navigableKeySet=[40, 30, 25, 10]
keys.add=UnsupportedOperationException
tail pollFirst=25
base after poll={10=A, 30=C, 40=D}
base after range clear={40=D}
descending after range clear={40=D}
mapCopy={40=D, 30=C, 25=X, 10=A}
keyCopy=[10, 25, 30, 40]
double descending keys=[40]
```

## 6. Tracing the Shared-Data Relationship

### Inserting Through descendingMap

`descending.put(40, "D")` causes the backing map to gain `40=D`. The key set obtained **beforehand** also observes 40 because it looks at the same map.

There is no need to call `navigableKeySet()` again every time the map changes to get an updated key set. That also means the earlier key set is not a snapshot of the data at creation time.

### Removing Through the Key Set

`keys.remove(20)` causes the mapping `20=B` to disappear from both the backing map and the reversed view. The removal does not merely hide 20 from a temporary set.

Afterward, `base.put(25, "X")` makes the key set see 25. Updates propagating from map to key set and from key set back to map are both shown in the same program.

### Retrieving and Removing the First Key of a Key Range

`keys.tailSet(25, true)` is a view of keys not less than 25 in natural order. `pollFirst()` on it returns 25 and deletes the `25=X` mapping from the backing map.

This is a mutating operation. If you only want to view the first key of the range, use an appropriate read operation instead of `pollFirst`.

### clear on a Range Only Deletes the Visible Portion

After polling, the remaining keys are `[10, 30, 40]`. The call:

```java
keys.subSet(10, true, 40, false).clear();
```

removes 10 and 30, keeping 40 because the upper bound is excluded. At that point both `base` and `descending` contain only `40=D`.

If `keys.clear()` is called on the full key set, the entire map is cleared. You must be clear about whether the key set in use represents the full data or a bounded range.

## 7. Independent Copies and Preserving the Comparator

Before the final deletions, the program creates:

```java
NavigableMap<Integer, String> mapCopy = new TreeMap<>(descending);
NavigableSet<Integer> keyCopy = new TreeSet<>(keys);
```

The two new variables are no longer views of `base`. After the backing map retains only 40:

- `mapCopy` still holds `{40=D, 30=C, 25=X, 10=A}`.
- `keyCopy` still holds `[10, 25, 30, 40]`.

The `TreeMap` constructor taking a `SortedMap` preserves the source's comparator, so the copy from `descending` continues to have reversed order. See [TreeMap constructors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html).

The compile-time type of the source matters when overload resolution picks a constructor. If you only hold the source in a variable of type `Map`, `new TreeMap<>(source)` selects the `Map` constructor and uses natural ordering instead of preserving the comparator by default. When ordering must be preserved, express that requirement explicitly in the variable type or constructor.

A structural copy is not a deep copy. If keys or values are mutable objects, internal references may still be shared. In the example, `Integer` keys and `String` values are immutable objects.

If you only need a list to display in the current order, you can copy the key set into an `ArrayList`. If you need to continue neighbor lookups on the copy, `TreeSet` is a more appropriate choice.

## 8. Iterating and Mutating Through Views

The fact that an active view reflects the source data does not mean every iterator is allowed to continue when the source is modified.

Do not write:

```java
// Illustrates an improper mutation while a for-each loop is iterating.
for (Integer key : base.navigableKeySet()) {
    base.remove(key);
}
```

With `TreeMap`, modifying structure in that way can cause the iterator to throw `ConcurrentModificationException`. Do not rely on this exception as a synchronization mechanism or a guarantee that every concurrent modification bug will be detected. See [TreeMap iterator and concurrency contract](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html).

If the goal is conditional removal in a single-threaded program, you can use an iterator and `iterator.remove()` itself:

```java
// base is a TreeMap/NavigableMap that supports removal.
java.util.Iterator<Integer> iterator = base.navigableKeySet().iterator();
while (iterator.hasNext()) {
    Integer key = iterator.next();
    if (key < 20) {
        iterator.remove();
    }
}
```

The snippet above illustrates proper use of iterator removal rights, not a standalone program. When a contiguous range to delete is already known, `subSet(...).clear()` usually expresses the intent more concisely.

Views do not add thread safety to `TreeMap`. If there is concurrent access and modification, an appropriate access protocol must be designed; do not lock the backing map and a view with two unrelated locks.

## 9. Common Mistakes and Choosing the Right API

- **Treating descendingMap as a copy:** deleting through it removes data from the backing map. Create a new `TreeMap` if you need to modify an independent copy.
- **Treating navigableKeySet as a standalone TreeSet:** `add` is rejected; `remove` affects the map.
- **Interpreting lower/higher arithmetically after reversing:** write out the key order first and reason from the comparator.
- **Mistaking key order for value order:** `descendingMap` does not sort values by name, score, or another field.
- **Exposing the key set externally while forgetting removal rights:** recipients can delete mappings from the map owner's data. Choose deliberately among a modifiable view, a read-only view, or a copy.
- **Using Set.equals to prove identical ordering:** set equality does not check traversal order. If order matters in tests, collect the key sequence into a list and compare.

When you need both keys and values in reverse order, iterate over `map.descendingMap().entrySet()`. When you only need keys and navigation around bounds, use `navigableKeySet()`. When you only need keys in reverse order, `descendingKeySet()` expresses that intent directly.

## 10. Practice

1. Switch the backing map to a reverse comparator and predict the order of `descendingMap`. Check both `firstKey/lastKey` and `lowerKey/higherKey`.
2. Obtain a key view, add a mapping via the map, then remove via the key set. After each operation, compare the backing map, reversed map, and key set.
3. Call `clear()` on a key range and confirm mappings outside the range remain intact.
4. Copy the reversed map using the constructor accepting `SortedMap`, then modify the source. Verify that the copy is unchanged and still iterates in reverse order.
5. Write a test confirming that `keys.add` throws `UnsupportedOperationException`, while `keys.remove` removes the corresponding mapping. Do not conclude "unmodifiable" solely from a failed add.
