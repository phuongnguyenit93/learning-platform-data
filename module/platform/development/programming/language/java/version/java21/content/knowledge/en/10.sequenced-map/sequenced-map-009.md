# SortedMap, NavigableMap, and Explicit Entry Positioning Limits

In Java 21, `SortedMap` and `NavigableMap` both have an encounter order determined by key comparison order. `SortedMap` represents a map ordered ascending by natural ordering or a `Comparator`; `NavigableMap` adds closest-match search operations and range views. Both interfaces participate in Java 21's `SequencedMap` hierarchy, but do not support arbitrarily placing a mapping at the beginning or end with `putFirst()` and `putLast()`.

This limitation is a direct consequence of sorted order: a mapping's position is decided by its key and comparator. If placing an arbitrary key at the beginning or end were allowed, the map would no longer uphold its committed ordering. When you need to sort by business criteria, define a `Comparator`; when you need to control insertion or access order, choose a structure with an explicitly positionable encounter order such as `LinkedHashMap`.

## 1. SortedMap: Order Comes from Keys

`SortedMap<K,V>` extends `Map<K,V>` and `SequencedMap<K,V>`. The map maintains a total ordering on its keys in one of two ways:

- Natural ordering: uses the keys' natural order, meaning keys must implement `Comparable`.
- Comparator ordering: uses the `Comparator` provided when creating the map.

Every key in the map must be mutually comparable with the other keys. If comparisons are incompatible, insertion or lookup operations may throw `ClassCastException`. Comparison order should be consistent with `equals`; if a comparator treats two keys as equal while `equals()` returns false, the map still treats them as the same key under comparison rules.

Example with natural ordering:

```java
SortedMap<String, Integer> scores = new TreeMap<>();
scores.put("Minh", 8);
scores.put("An", 9);
scores.put("Lan", 7);

System.out.println(scores.keySet());
// [An, Lan, Minh]
```

The order does not depend on the order of `put` calls. When using `TreeMap`, the `get`, `put`, `remove`, and `containsKey` operations have guaranteed (O(\log n)) time complexity according to the API documentation. This is a property of `TreeMap`, not a general performance guarantee for every `SortedMap` implementation.

You can pass a comparator to customize sorting criteria:

```java
SortedMap<String, Integer> scores =
        new TreeMap<>(Comparator.comparingInt(String::length)
                                .thenComparing(Comparator.naturalOrder()));

scores.put("An", 9);
scores.put("Minh", 8);
scores.put("Bình", 7);

System.out.println(scores.keySet());
// [An, Minh, Bình]
```

In the example, keys are sorted by string length, then by natural ordering to distinguish strings of equal length. The comparator is the source that determines encounter order; there is no concept of the most recently inserted key sitting at the end.

## 2. SortedMap Is a SequencedMap Since Java 21

Java 21 completes Sequenced Collections under JEP 431. `SortedMap` was updated to extend `SequencedMap`, and `NavigableMap` extends `SortedMap`. Thus, a sorted map has a well-defined encounter order and provides common APIs to read or remove mappings at both ends:

| API | Meaning in sorted map |
|---|---|
| `firstEntry()` | Mapping with the smallest key according to the comparator; `null` if empty |
| `lastEntry()` | Mapping with the largest key according to the comparator; `null` if empty |
| `pollFirstEntry()` | Removes and returns the mapping with the smallest key; `null` if empty |
| `pollLastEntry()` | Removes and returns the mapping with the largest key; `null` if empty |
| `reversed()` | View with the reversed encounter order |
| `sequencedKeySet()` | Key view of type `SequencedSet` |
| `sequencedValues()` | Value view of type `SequencedCollection` |
| `sequencedEntrySet()` | Entry view of type `SequencedSet` |

`SortedMap` still retains the long-standing `firstKey()` and `lastKey()` methods. The key differences are:

- `firstKey()` and `lastKey()` return keys and throw `NoSuchElementException` if the map is empty.
- `firstEntry()` and `lastEntry()` return a mapping snapshot and return `null` if the map is empty.
- `pollFirstEntry()` and `pollLastEntry()` both return a snapshot and remove the mapping from the map.

Entry snapshots returned by `firstEntry`, `lastEntry`, `pollFirstEntry`, and `pollLastEntry` do not support modifying the backing map via `Map.Entry.setValue()`.

Example:

```java
NavigableMap<Integer, String> names = new TreeMap<>();
names.put(30, "Chi");
names.put(10, "An");
names.put(20, "Bình");

System.out.println(names.firstEntry()); // 10=An
System.out.println(names.lastEntry());  // 30=Chi

Map.Entry<Integer, String> first = names.pollFirstEntry();
System.out.println(first);              // 10=An
System.out.println(names);              // {20=Bình, 30=Chi}
```

Two-ended operations are always based on the active comparator. If the comparator is reversed, the mapping at the beginning also changes according to the new order.

## 3. Why Are putFirst() and putLast() Unsupported?

`SequencedMap` defines `putFirst(key, value)` and `putLast(key, value)` to place a mapping at the beginning or end of the encounter order. Insertion-ordered maps such as `LinkedHashMap` can do this because encounter order is independent of key values.

For `SortedMap`, encounter order is determined by the comparator. Therefore, Java 21 defines these two default methods in `SortedMap` to always throw `UnsupportedOperationException`:

```java
NavigableMap<Integer, String> map = new TreeMap<>();
map.put(10, "An");
map.put(20, "Bình");

// Both calls throw UnsupportedOperationException.
map.putFirst(30, "Chi");
map.putLast(5, "Dung");
```

This holds both when the key does not yet exist and when the key is already in the map. `putFirst` and `putLast` are not a way to ask the map to re-sort an existing mapping; `SortedMap` implementations do not support explicit positioning operations.

Use `put(key, value)` to insert or update mappings. The map automatically determines the position according to natural ordering or the comparator:

```java
NavigableMap<Integer, String> map = new TreeMap<>();
map.put(10, "An");
map.put(20, "Bình");
map.put(5, "Dung");

System.out.println(map); // {5=Dung, 10=An, 20=Bình}
```

If the requirement is "prioritize the newest mapping at the front" or "move the most-recently accessed key to the back", a sorted map is not the right choice. Select the structure matching the ordering rules:

| Requirement | Appropriate structure |
|---|---|
| Sort by natural key order or comparator | `TreeMap` / `SortedMap` |
| Find closest keys and perform range queries | `TreeMap` / `NavigableMap` |
| Preserve insertion order and position at front/back | Insertion-order `LinkedHashMap` |
| Move most-recently accessed mapping to the back, using front as LRU candidate | Access-order `LinkedHashMap` |

You should not attempt to mutate a comparator after data has been placed into the map. The comparator must define a consistent ordering for as long as keys remain in the structure; changing external state that the comparator depends on can cause the tree's ordering to no longer reflect the comparator accurately.

## 4. NavigableMap Adds Closest-Match Lookups

`NavigableMap<K,V>` extends `SortedMap<K,V>` with operations to find mappings near a target key. These methods serve positioning/lookup, not sequential iteration over all entries.

| Method | Mapping/key found |
|---|---|
| `lowerEntry(key)` / `lowerKey(key)` | Greatest key strictly less than `key` |
| `floorEntry(key)` / `floorKey(key)` | Greatest key less than or equal to `key` |
| `ceilingEntry(key)` / `ceilingKey(key)` | Least key greater than or equal to `key` |
| `higherEntry(key)` / `higherKey(key)` | Least key strictly greater than `key` |

Example:

```java
NavigableMap<Integer, String> seats = new TreeMap<>();
seats.put(10, "A");
seats.put(20, "B");
seats.put(40, "C");

System.out.println(seats.lowerEntry(20));   // 10=A
System.out.println(seats.floorEntry(20));   // 20=B
System.out.println(seats.ceilingEntry(30)); // 40=C
System.out.println(seats.higherEntry(20));  // 40=C
```

These methods return `null` if no matching mapping exists. The `...Entry` variants return an entry snapshot; the `...Key` variants return only the key. For instance, in a schedule with timestamps, `floorEntry(now)` can find the most recent milestone that has started, while `ceilingEntry(now)` finds the next upcoming milestone.

## 5. Range Views: SortedMap and NavigableMap

### SortedMap Ranges

`SortedMap` provides three range views:

- `subMap(fromKey, toKey)`: from `fromKey` (inclusive) to `toKey` (exclusive).
- `headMap(toKey)`: all keys strictly less than `toKey`.
- `tailMap(fromKey)`: all keys greater than or equal to `fromKey`.

The ranges are half-open: the lower endpoint is included, and the upper endpoint is excluded. Example:

```java
SortedMap<Integer, String> map = new TreeMap<>();
map.put(10, "A");
map.put(20, "B");
map.put(30, "C");
map.put(40, "D");

System.out.println(map.subMap(20, 40)); // {20=B, 30=C}
System.out.println(map.headMap(30));    // {10=A, 20=B}
System.out.println(map.tailMap(30));    // {30=C, 40=D}
```

### NavigableMap Ranges with Inclusive/Exclusive Bounds

`NavigableMap` adds overloads accepting boolean flags to explicitly choose whether each bound is included:

```java
NavigableMap<Integer, String> map = new TreeMap<>();
map.put(10, "A");
map.put(20, "B");
map.put(30, "C");
map.put(40, "D");

System.out.println(map.subMap(20, true, 40, true));
// {20=B, 30=C, 40=D}

System.out.println(map.subMap(20, false, 40, false));
// {30=C}

System.out.println(map.headMap(30, true));
// {10=A, 20=B, 30=C}

System.out.println(map.tailMap(30, false));
// {40=D}
```

A range map is a view backed by the original map. Deleting or updating a mapping through the view affects the underlying map and vice versa. You cannot insert a key outside the range; such an operation throws `IllegalArgumentException`.

```java
NavigableMap<Integer, String> middle = map.subMap(20, true, 40, false);
middle.put(25, "B2");  // Valid, original map also receives key 25.

// middle.put(50, "E"); // IllegalArgumentException: key out of range.
```

Bound comparisons also follow the map's comparator. When a comparator reverses order, the notions of lower/higher and the ordering of bounds are determined by that comparator, not by ascending numerical arithmetic by default.

## 6. Reversed View and descendingMap()

`SortedMap.reversed()` is an API added in Java 21 via `SequencedMap`. It returns a view whose encounter order is the reverse of the original map. For `NavigableMap`, `reversed()` is equivalent to `descendingMap()` and returns a `NavigableMap`:

```java
NavigableMap<Integer, String> map = new TreeMap<>();
map.put(10, "A");
map.put(20, "B");
map.put(30, "C");

NavigableMap<Integer, String> reverse = map.reversed();

System.out.println(map);     // {10=A, 20=B, 30=C}
System.out.println(reverse); // {30=C, 20=B, 10=A}

System.out.println(reverse.firstEntry()); // 30=C
System.out.println(reverse.lastEntry());  // 10=A
```

This is a reverse-ordered view, not a re-sorted copy of the data. With a `NavigableMap` such as `TreeMap`, the view is backed by the original map: updates through the view are reflected in the original map and vice versa. Calling `reverse.reversed()` returns a view with an order equivalent to the original map.

In a reversed view, all order-sensitive operations invert direction. For example, `reverse.lowerKey(20)` corresponds to a key greater than 20 in the original map; `reverse.firstEntry()` corresponds to `map.lastEntry()`. Therefore, read lower/floor/ceiling/higher operations according to the active comparator of the view itself.

For a variable typed only as `SortedMap`, the return type of `reversed()` is `SortedMap`. If you need to call lookup methods `lowerEntry`, `floorEntry`, `ceilingEntry`, `higherEntry` on the view, keep the `NavigableMap` type or use `NavigableMap.reversed()`:

```java
NavigableMap<Integer, String> descending = map.reversed();
System.out.println(descending.lowerEntry(20));
```

## 7. Notes When Using TreeMap and Sorted Maps

### Keys Must Be Comparable

With natural ordering, keys must implement `Comparable` and keys must be mutually compatible. With a comparator, the comparator must be able to compare every pair of keys the map may contain. Example:

```java
record UserId(String value) { }

Comparator<UserId> byValue = Comparator.comparing(UserId::value);
NavigableMap<UserId, String> users = new TreeMap<>(byValue);
users.put(new UserId("u-02"), "Bình");
users.put(new UserId("u-01"), "An");

System.out.println(users.firstEntry());
// UserId[value=u-01]=An
```

Natural ordering for `UserId` is unavailable because this record does not implement `Comparable`; the comparator provides an explicit comparison rule.

### Null Keys Depend on Ordering

`TreeMap` using natural ordering does not accept null keys. If using a comparator that permits comparing null, the map may accept null keys according to the comparator's contract. You should not rely on a specific implementation permitting nulls if the comparator does not explicitly define that behavior.

### Entry Snapshots and Views Differ

`firstEntry`, `lastEntry`, `lowerEntry`, `floorEntry`, `ceilingEntry`, `higherEntry`, `pollFirstEntry`, and `pollLastEntry` return entry snapshots that do not allow modifying the map with `setValue`. Meanwhile, `entrySet`, `sequencedEntrySet`, `navigableKeySet`, `subMap`, and `reversed` are views connected to the map according to their respective contracts. Distinguish these two kinds to avoid expecting snapshot edits to update the underlying data.

### Do Not Assume All SortedMaps Have the Same Performance

`SortedMap` and `NavigableMap` are interfaces and do not mandate a single data structure. `TreeMap` uses a red-black tree and guarantees logarithmic time for basic operations. Other implementations may have different characteristics. When performance is a requirement, check the contract and documentation of the specific implementation.

## 8. Choosing the Right Map for Requirements

| Primary requirement | Recommended choice | Reason |
|---|---|---|
| Iterate keys in natural order | `TreeMap` / `SortedMap` | Encounter order follows key order |
| Iterate keys by custom rule | `TreeMap` with `Comparator` | Comparator determines mapping positions |
| Find closest key to a threshold | `NavigableMap` | Provides lower/floor/ceiling/higher |
| Retrieve a key range with explicit bounds | `NavigableMap.subMap/headMap/tailMap` | Choose inclusive/exclusive per bound |
| Iterate keys in reverse order | `NavigableMap.reversed()` or `descendingMap()` | Reversed view provides corresponding navigation methods |
| Place an arbitrary mapping at front/back | `LinkedHashMap` | Supports `putFirst` and `putLast` |
| Maintain access order for LRU | Access-order `LinkedHashMap` | Accessing a mapping updates its position |

Key takeaway for Java 21: `SortedMap` is now a `SequencedMap`, but having an encounter order does not mean an implementation must support every positioning operation. With a sorted map, the comparator owns the order; `putFirst()` and `putLast()` always throw `UnsupportedOperationException`. Use lookup operations, range views, and reversed views to work with sorted order.

## Official References

- [Oracle Java SE 21 API — SortedMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedMap.html)
- [Oracle Java SE 21 API — NavigableMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableMap.html)
- [Oracle Java SE 21 API — TreeMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html)
- [Oracle Java SE 21 API — SequencedMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html)
- [Oracle Java SE 21 — Creating Sequenced Collections, Sets, and Maps](https://docs.oracle.com/en/java/javase/21/core/creating-sequenced-collections-sets-and-maps.html)
- [OpenJDK JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
