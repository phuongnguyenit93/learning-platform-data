# LinkedHashMap by Insertion Order or Access Order

`LinkedHashMap` is an implementation of `Map` that maintains a stable iteration order. In Java 21, this class also implements `SequencedMap`, so you can read, iterate in reverse, retrieve, or reposition mappings at both ends without having to write loops manually or create a reversed copy.

`LinkedHashMap` supports two ordering modes: *insertion order* and *access order*. Insertion order is suitable when you need to preserve the sequence in which data was added. Access order is suitable when the order needs to reflect how recently entries were used, such as in an LRU-style cache. Java 21 adds `SequencedMap` APIs to explicitly operate on both ends and the reversed view of the map.

## 1. LinkedHashMap and Encounter Order

`HashMap` does not guarantee an iteration order. `LinkedHashMap` maintains a doubly-linked list running through its mappings; this list defines the *encounter order* — the order in which iterators, `forEach`, and collection views return elements.

With the regular constructor, the order is insertion order:

```java
Map<String, Integer> scores = new LinkedHashMap<>();
scores.put("An", 8);
scores.put("Bình", 9);
scores.put("Chi", 7);

System.out.println(scores.keySet());
// [An, Bình, Chi]
```

When adding an existing key via `put`, its value is replaced, but the key's position does not change in insertion-order mode:

```java
scores.put("Bình", 10);

System.out.println(scores);
// {An=8, Bình=10, Chi=7}
```

This distinction is useful when you need to preserve input order or configuration order. The order is not based on key comparison like `TreeMap`; it reflects the placement history of the mappings in `LinkedHashMap`.

## 2. Insertion Order and Access Order

### Insertion Order

The default constructor creates a map in insertion order:

```java
LinkedHashMap<String, Integer> map = new LinkedHashMap<>();
map.put("A", 1);
map.put("B", 2);
map.put("C", 3);

map.get("A");
map.put("B", 20);

System.out.println(map.keySet());
// [A, B, C]
```

Reading `A` or updating the value of `B` does not change the insertion order. Reinserting an existing key keeps the mapping in its old position.

### Access Order

You can enable access order using the three-parameter constructor. Passing `true` as the last parameter requests ordering from the least-recently accessed mapping at the beginning to the most-recently accessed mapping at the end:

```java
LinkedHashMap<String, Integer> map =
        new LinkedHashMap<>(16, 0.75f, true);

map.put("A", 1);
map.put("B", 2);
map.put("C", 3);
System.out.println(map.keySet());
// [A, B, C]

map.get("A");
System.out.println(map.keySet());
// [B, C, A]

map.put("B", 20);
System.out.println(map.keySet());
// [C, A, B]
```

In this mode, accessing an existing mapping moves it to the end of the encounter order. Thus, the beginning of the map holds the least-recently used candidate, and the end holds the most-recently used candidate.

### Which Operations Count as an Access?

For an access-ordered `LinkedHashMap`, the following operations generate an access for the corresponding mapping if the mapping still exists after the operation completes:

| Operation | Generates an access? |
|---|---|
| `put`, `putIfAbsent` | Yes |
| `get`, `getOrDefault` | Yes |
| `compute`, `computeIfAbsent`, `computeIfPresent` | Yes |
| `merge` | Yes |
| `replace`, `replaceAll` | `replace` only generates an access when the value is actually replaced; `replaceAll` is not listed as an access operation |
| `containsKey`, `containsValue` | No |
| Iterating over `keySet`, `values`, `entrySet`, or sequenced views | No |
| `firstEntry`, `lastEntry`, `pollFirstEntry`, `pollLastEntry` | No |
| `putFirst`, `putLast` | No; these are explicit positioning operations |

`putAll` generates one access for each processed mapping, in the iterator order of the source map's `entrySet`. Operations not listed as access operations by the API do not automatically alter the order merely because they read information from the map.

In a reversed view, accesses are also recorded on the backing map. Because the direction of the encounter order is inverted, a mapping accessed through the reversed view moves to the beginning of the reversed view, corresponding to the end of the original map.

## 3. LinkedHashMap Implements SequencedMap Since Java 21

Java 21 completes Sequenced Collections under JEP 431. `SequencedMap<K,V>` extends `Map<K,V>` and describes a map with a well-defined encounter order, supporting operations at both ends and providing a reversed view.

You can declare variables using the interface to clearly express the need for ordering:

```java
SequencedMap<String, Integer> scores = new LinkedHashMap<>();
scores.put("An", 8);
scores.put("Bình", 9);
scores.put("Chi", 7);
```

Key APIs of `SequencedMap`:

| API | Meaning |
|---|---|
| `firstEntry()` | Retrieves the first mapping; returns `null` if the map is empty |
| `lastEntry()` | Retrieves the last mapping; returns `null` if the map is empty |
| `pollFirstEntry()` | Removes and returns the first mapping; returns `null` if the map is empty |
| `pollLastEntry()` | Removes and returns the last mapping; returns `null` if the map is empty |
| `putFirst(key, value)` | Inserts or updates the mapping and places it at the beginning |
| `putLast(key, value)` | Inserts or updates the mapping and places it at the end |
| `reversed()` | Returns a view with the reversed encounter order |
| `sequencedKeySet()` | Key view of type `SequencedSet` |
| `sequencedValues()` | Value view of type `SequencedCollection` |
| `sequencedEntrySet()` | Entry view of type `SequencedSet` |

First/last operations avoid having to obtain an iterator and call `next()` or manually locate the last element. For example:

```java
SequencedMap<String, Integer> scores = new LinkedHashMap<>();
scores.put("An", 8);
scores.put("Bình", 9);
scores.put("Chi", 7);

System.out.println(scores.firstEntry()); // An=8
System.out.println(scores.lastEntry());  // Chi=7

Map.Entry<String, Integer> oldest = scores.pollFirstEntry();
System.out.println(oldest);              // An=8
System.out.println(scores.keySet());     // [Bình, Chi]
```

`firstEntry()` and `lastEntry()` return snapshots that do not support modifying the mapping via `setValue`. `pollFirstEntry()` and `pollLastEntry()` remove the mapping from the map and return the corresponding snapshot. If the map is empty, all four methods return `null`.

## 4. Placing a Mapping at the Beginning or End

`putFirst` and `putLast` both insert/update a mapping and determine its encounter-order position. If the key already exists, the mapping is moved to the requested position:

```java
LinkedHashMap<String, Integer> map = new LinkedHashMap<>();
map.put("A", 1);
map.put("B", 2);
map.put("C", 3);

map.putFirst("C", 30);
System.out.println(map); // {C=30, A=1, B=2}

map.putLast("A", 10);
System.out.println(map); // {C=30, B=2, A=10}
```

These are explicit positioning operations, distinct from access order. `putFirst` and `putLast` do not count as accesses, even when the map is in access-order mode. Therefore, you can use them when you need to arrange positions without wanting the operation to be interpreted as a recent use.

`SequencedMap` is a general interface; not every implementation supports arbitrary positioning. For instance, a map sorted by a comparator like `TreeMap` cannot arbitrarily place a key at the beginning or end while preserving comparison order, so such implementations may throw `UnsupportedOperationException` for `putFirst`/`putLast`. `LinkedHashMap` fully supports both operations.

## 5. Reversed View with reversed()

`reversed()` returns a view whose encounter order is the reverse of the original map:

```java
LinkedHashMap<String, Integer> map = new LinkedHashMap<>();
map.put("A", 1);
map.put("B", 2);
map.put("C", 3);

SequencedMap<String, Integer> reverse = map.reversed();

System.out.println(map.keySet());
// [A, B, C]

System.out.println(reverse.keySet());
// [C, B, A]
```

This is a bidirectional view backed by the underlying map, not an independent copy. Changes through the view are written to the original map, and changes on the original map are reflected in the view:

```java
reverse.put("D", 4);
System.out.println(map.keySet());
// [D, A, B, C]
System.out.println(reverse.keySet());
// [C, B, A, D]

reverse.putFirst("X", 24);
System.out.println(reverse.keySet());
// [X, C, B, A, D]
System.out.println(map.keySet());
// [D, A, B, C, X]
```

In a reversed view, all operations that consider encounter order work in the reversed direction. Thus, `reverse.put("D", 4)` adds the mapping at the end of the reversed view, which is the beginning of the original map; `reverse.putFirst("X", 24)` places `X` at the beginning of the reversed view, which is the end of the original map. You can use `reversed()` to iterate from end to beginning without creating an intermediate `List`:

```java
for (Map.Entry<String, Integer> entry : map.reversed().entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
}
```

The reversed view also has corresponding reversed collection views. For example, `map.reversed().sequencedKeySet()` returns keys in the reverse order of the original map. Reversed views are generally not serializable even if the backing map is serializable; if persistence is needed, create a separate map in the desired order.

## 6. Sequenced Views of Keys, Values, and Entries

The existing `keySet()`, `values()`, and `entrySet()` methods still preserve encounter order during iteration, but their return types are `Set`, `Collection`, and `Set`, respectively. Java 21 adds sequenced-typed views:

```java
LinkedHashMap<String, Integer> map = new LinkedHashMap<>();
map.put("A", 1);
map.put("B", 2);
map.put("C", 3);

SequencedSet<String> keys = map.sequencedKeySet();
SequencedCollection<Integer> values = map.sequencedValues();
SequencedSet<Map.Entry<String, Integer>> entries =
        map.sequencedEntrySet();

System.out.println(keys.getFirst());       // A
System.out.println(keys.getLast());        // C
System.out.println(values.getFirst());     // 1
System.out.println(entries.reversed());    // [C=3, B=2, A=1]
```

These views are backed by the map. Removing a key or entry from a view removes the corresponding mapping from the map; modifying the map is also reflected in the views. The views do not support `add`/`addAll` to create standalone keys or values because a mapping requires both a key and a value and must be added through the map.

`sequencedKeySet()` and `sequencedEntrySet()` return `SequencedSet`; `sequencedValues()` returns `SequencedCollection`. These types provide first/last operations and `reversed()` aligned with the encounter order. If you only need to iterate in the current order, the older `Map` views remain valid; use sequenced views when you need to express or manipulate order at the type level.

## 7. Applying Access Order to Build a Simple LRU Cache

LRU (Least Recently Used) evicts the least-recently accessed mapping when the cache exceeds capacity. With an access-order `LinkedHashMap`, the first mapping is the LRU candidate; each successful `get` moves the accessed mapping to the end.

Example of a small cache that bounds the number of mappings by removing the first element after insertion:

```java
final class LruCache<K, V> {
    private final int capacity;
    private final LinkedHashMap<K, V> entries =
            new LinkedHashMap<>(16, 0.75f, true);

    LruCache(int capacity) {
        if (capacity < 0) {
            throw new IllegalArgumentException("capacity must be >= 0");
        }
        this.capacity = capacity;
    }

    V get(K key) {
        return entries.get(key);
    }

    void put(K key, V value) {
        if (capacity == 0) {
            return;
        }

        entries.put(key, value);
        while (entries.size() > capacity) {
            entries.pollFirstEntry();
        }
    }

    int size() {
        return entries.size();
    }
}
```

Here, `get` updates the access order; `pollFirstEntry` retrieves and removes the least-recently used candidate. This is a basic LRU structure example without expiration times, loading on miss, statistics, or synchronization. `LinkedHashMap` is not thread-safe; if the cache is accessed concurrently, you must design appropriate synchronization or use a cache implementation that supports concurrency and eviction policies as required by your system.

## 8. Notes on Iterators, Structural Modification, and Performance

In an insertion-order `LinkedHashMap`, merely changing the value of an existing key does not change the encounter order. In an access-order map, `get` can move an entry and is therefore considered a structural modification. If you are iterating with an iterator and call `get` in a way that changes the order, the iterator may throw `ConcurrentModificationException`.

```java
LinkedHashMap<String, Integer> map =
        new LinkedHashMap<>(16, 0.75f, true);
map.put("A", 1);
map.put("B", 2);
map.put("C", 3);

for (String key : map.keySet()) {
    // Can alter encounter order and trigger fail-fast iterator behavior.
    map.get(key);
}
```

Do not rely on `ConcurrentModificationException` for correctness. Fail-fast is only a best-effort bug-detection mechanism; it is not a substitute for synchronization under concurrent access. If you need to both iterate and access an access-order map, design the operations so they do not mutate the order of the map being iterated, or iterate over an appropriate snapshot.

`LinkedHashMap` incurs slightly higher overhead than `HashMap` to maintain links, but iterating over collection views takes time proportional to the number of mappings, independent of the hash table capacity. Basic operations like `get`, `put`, and `remove` have constant expected performance with a well-distributed hash function. Choose it when iteration order is a real requirement; if encounter order is unnecessary, `HashMap` may be more suitable.

## 9. Key Differences to Remember

| Need | How to use |
|---|---|
| Preserve insertion order | `new LinkedHashMap<>()` |
| Move most-recently accessed mapping to the end | `new LinkedHashMap<>(capacity, loadFactor, true)` |
| Inspect first/last mapping | `firstEntry()`, `lastEntry()` |
| Retrieve and remove first/last mapping | `pollFirstEntry()`, `pollLastEntry()` |
| Move mapping to the beginning/end | `putFirst(key, value)`, `putLast(key, value)` |
| Iterate in reverse | `reversed()` |
| Obtain typed ordered key/value/entry views | `sequencedKeySet()`, `sequencedValues()`, `sequencedEntrySet()` |
| Build a basic LRU cache | Access-order map and remove with `pollFirstEntry()` when exceeding capacity |

Additional note: `Map.equals()` and `hashCode()` remain based on mapping contents, not encounter order. Two maps with the same key/value pairs can still be equal even if their iteration orders differ. If order is part of the data contract, check order separately instead of relying solely on `equals()`.

## Official References

- [Oracle Java SE 21 API — LinkedHashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashMap.html)
- [Oracle Java SE 21 API — SequencedMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html)
- [Oracle Java SE 21 API — SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html)
- [Oracle Java SE 21 — Creating Sequenced Collections, Sets, and Maps](https://docs.oracle.com/en/java/javase/21/core/creating-sequenced-collections-sets-and-maps.html)
- [OpenJDK JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
