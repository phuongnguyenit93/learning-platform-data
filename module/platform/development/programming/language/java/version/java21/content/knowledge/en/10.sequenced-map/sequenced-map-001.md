# SequencedMap and the Encounter Order of Entries

In Java 21, `SequencedMap<K, V>` represents a map with a well-defined encounter order for its mappings. This order determines which entry is considered first, which entry is considered last, and the order in which entries appear when iterating over the map. Thanks to this contract, a program can read, add, remove, or iterate over mappings at both ends without having to manually convert the map into a list.

Encounter order is not necessarily insertion order. It depends on how the implementation organizes the map: `LinkedHashMap` typically preserves insertion order (or access order if access-order is enabled), whereas `TreeMap` maintains order according to a comparator. `SequencedMap` standardizes working with that order through a common set of APIs.

## 1. What is SequencedMap?

`SequencedMap<K, V>` belongs to `java.util` and extends `Map<K, V>`. This interface adds operations to access and modify the position of mappings at the beginning or end of the encounter order.

The key API groups include:

| Group | Methods | Meaning |
|---|---|---|
| Read first/last | `firstEntry()`, `lastEntry()` | Retrieves the first or last mapping |
| Retrieve and remove first/last | `pollFirstEntry()`, `pollLastEntry()` | Retrieves the first/last mapping and removes it from the map |
| Place mapping at first/last | `putFirst(key, value)`, `putLast(key, value)` | Inserts or updates a mapping at the first/last position of the encounter order |
| Ordered views | `sequencedKeySet()`, `sequencedValues()`, `sequencedEntrySet()` | Obtains the corresponding ordered views of keys, values, and entries |
| Reverse order | `reversed()` | Obtains a view with the reversed encounter order of the current map |

These methods complement the familiar `Map` operations such as `get`, `put`, `remove`, `containsKey`, and `entrySet`. They do not replace the key-value model or key uniqueness rules.

## 2. Encounter Order of Entries

Encounter order is the order in which elements are encountered when iterating over an ordered collection or view. For `SequencedMap`, the ordered items are mappings (entries), each consisting of a key and a value.

For example, if a map has the following order:

```text
first                                      last
  |                                          |
  v                                          v
 An=8  ->  Binh=9  ->  Chi=10  ->  Dung=7
```

When iterating over entries in encounter order, the program encounters `An=8`, then `Binh=9`, `Chi=10`, and finally `Dung=7`. From that same order:

- `firstEntry()` returns the mapping `An=8`.
- `lastEntry()` returns the mapping `Dung=7`.
- `sequencedKeySet()` iterates over the keys in the order `An`, `Binh`, `Chi`, `Dung`.
- `sequencedValues()` iterates over the values in the order `8`, `9`, `10`, `7`.
- `sequencedEntrySet()` iterates over the full key-value pairs in encounter order.

Keys in a map are unique, but values can be duplicated. Therefore, `sequencedValues()` may contain equal values at multiple positions; their order still corresponds to the order of the mappings in the map.

## 3. Which Implementations Provide Encounter Order?

`SequencedMap` is a contract about ordering, not a single sorting algorithm. Implementations may define encounter order according to different rules.

### LinkedHashMap: Insertion Order or Access Order

`LinkedHashMap` implements `SequencedMap`. In its default mode, mappings are iterated in insertion order:

```java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

SequencedMap<String, Integer> scores = new LinkedHashMap<>();
scores.put("An", 8);
scores.put("Binh", 9);
scores.put("Chi", 10);

System.out.println(scores.firstEntry()); // An=8
System.out.println(scores.lastEntry());  // Chi=10
```

If you update the value of an existing key in an insertion-order `LinkedHashMap`, that mapping remains in its original insertion position. If you create a `LinkedHashMap` with `accessOrder` set to `true`, the encounter order changes on access, and a recently accessed mapping is moved to the end of the order:

```java
LinkedHashMap<String, Integer> cache =
        new LinkedHashMap<>(16, 0.75f, true);

cache.put("A", 1);
cache.put("B", 2);
cache.put("C", 3);

cache.get("A");

System.out.println(cache.keySet()); // [B, C, A]
```

Therefore, when discussing the encounter order of `LinkedHashMap`, it is necessary to specify whether the map uses insertion-order or access-order.

### TreeMap: Comparator Order

`SortedMap` extends `SequencedMap`; therefore, `TreeMap` also has an encounter order. This order is determined by the natural ordering of keys or the provided `Comparator`, not by insertion order:

```java
import java.util.SequencedMap;
import java.util.TreeMap;

SequencedMap<Integer, String> names = new TreeMap<>();
names.put(30, "Chi");
names.put(10, "An");
names.put(20, "Binh");

System.out.println(names.firstEntry()); // 10=An
System.out.println(names.lastEntry());  // 30=Chi
```

Even though key `30` was added first, it still sits at the end because the order of `TreeMap` is ascending by key. The `putFirst` and `putLast` operations cannot override the order determined by the comparator; on a sorted map, these positioning operations are unsupported and throw `UnsupportedOperationException`.

### HashMap Does Not Guarantee Encounter Order

`HashMap` only provides standard map operations and does not guarantee a stable iteration order. It does not implement `SequencedMap`, so you cannot call `firstEntry`, `putFirst`, or `reversed` through the sequenced contract.

If business requirements depend on first/last order or iteration order, choose an implementation with a clear ordering contract, such as `LinkedHashMap` or `TreeMap`, rather than relying on an incidental order observed from `HashMap`.

## 4. Reading the First and Last Mapping

`firstEntry()` and `lastEntry()` read the mappings at both ends of the encounter order. If the map is empty, both return `null`.

```java
SequencedMap<String, Integer> stock = new LinkedHashMap<>();
stock.put("book", 12);
stock.put("pen", 30);
stock.put("paper", 50);

Map.Entry<String, Integer> first = stock.firstEntry();
Map.Entry<String, Integer> last = stock.lastEntry();

System.out.println(first.getKey());   // book
System.out.println(first.getValue()); // 12
System.out.println(last.getKey());    // paper
```

The entries returned by `firstEntry()` and `lastEntry()` are snapshots of the mappings at the time of the call, not entries whose `setValue()` can be used to update the map. To change a value, call `put(key, newValue)` on the map.

You should check whether the map is empty or check for a `null` result before accessing `getKey()` and `getValue()`:

```java
Map.Entry<String, Integer> firstEntry = stock.firstEntry();
if (firstEntry != null) {
    System.out.println(firstEntry.getKey());
}
```

Note that a `null` return here indicates that the map has no entries. An implementation that permits `null` keys can still return a non-null `Map.Entry` whose entry key is null.

## 5. Retrieving and Removing Mappings at Both Ends

`pollFirstEntry()` retrieves the first mapping and removes it from the map. `pollLastEntry()` does the same for the last mapping. If the map is empty, the method returns `null`.

```java
SequencedMap<String, Integer> queue = new LinkedHashMap<>();
queue.put("job-1", 10);
queue.put("job-2", 20);
queue.put("job-3", 30);

Map.Entry<String, Integer> next = queue.pollFirstEntry();

System.out.println(next);  // job-1=10
System.out.println(queue); // {job-2=20, job-3=30}

Map.Entry<String, Integer> newest = queue.pollLastEntry();

System.out.println(newest); // job-3=30
System.out.println(queue);  // {job-2=20}
```

`pollFirstEntry()` and `pollLastEntry()` are suitable when you need to process or remove elements at either end in a defined order, such as taking the oldest job from an ordered queue or evicting the last entry from a bounded data structure.

The returned entry is a snapshot of the mapping that was just removed. If the map does not support removal, a poll operation may throw `UnsupportedOperationException`; you should not assume every `SequencedMap` is modifiable.

## 6. Placing a Mapping at the Beginning or End with putFirst and putLast

`putFirst(key, value)` and `putLast(key, value)` place a mapping at the beginning or end of the encounter order. If the key already exists, the existing mapping is updated and moved to the requested position, rather than creating a duplicate key.

```java
SequencedMap<String, Integer> priorities = new LinkedHashMap<>();
priorities.put("normal", 1);
priorities.put("low", 2);
priorities.put("urgent", 3);

priorities.putFirst("urgent", 10);

System.out.println(priorities.keySet()); // [urgent, normal, low]
System.out.println(priorities.get("urgent")); // 10

priorities.putLast("normal", 5);

System.out.println(priorities.keySet()); // [urgent, low, normal]
```

The `putFirst` call updates the value of `urgent` and moves the mapping to the front. The `putLast` call updates `normal` and moves that mapping to the end. Each key still has only one mapping.

These positioning operations are optional operations. They may throw `UnsupportedOperationException` if the implementation does not support explicit repositioning or does not support modification. For example, a sorted map must follow its comparator and therefore cannot arbitrarily move a key to the beginning or end using `putFirst`/`putLast`.

## 7. Iterating Over Keys, Values, and Entries in Encounter Order

`SequencedMap` provides three ordered views:

- `sequencedKeySet()` returns the set of keys in the map's encounter order.
- `sequencedValues()` returns the collection of values in the encounter order corresponding to the mappings.
- `sequencedEntrySet()` returns the set of entries in the map's encounter order.

These views are backed by the map. Changes to the map are reflected when iterating over the view; modification operations performed through a view also affect the map if the implementation supports those operations.

```java
SequencedMap<String, Integer> inventory = new LinkedHashMap<>();
inventory.put("book", 5);
inventory.put("pen", 12);
inventory.put("ruler", 4);

for (String key : inventory.sequencedKeySet()) {
    System.out.println(key);
}

for (Integer quantity : inventory.sequencedValues()) {
    System.out.println(quantity);
}

for (Map.Entry<String, Integer> entry : inventory.sequencedEntrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

`sequencedKeySet()` and `sequencedEntrySet()` preserve set semantics: keys and entries are not duplicated according to map rules. `sequencedValues()` is a collection, not a set, because multiple keys can map to the same value.

The `keySet()`, `values()`, and `entrySet()` methods inherited from `Map` can still be used for standard map operations. When a program needs to explicitly express that a view must support first/last ordered access, use the corresponding sequenced methods.

## 8. reversed() and the Relationship Between the Two Encounter Orders

`reversed()` returns a `SequencedMap` view whose encounter order is the reverse of the current map. The view shares mappings with the original map; updates or removals through one side are reflected on the other.

```java
SequencedMap<String, Integer> scores = new LinkedHashMap<>();
scores.put("An", 8);
scores.put("Binh", 9);
scores.put("Chi", 10);

SequencedMap<String, Integer> reverseScores = scores.reversed();

System.out.println(reverseScores.firstEntry()); // Chi=10
System.out.println(reverseScores.lastEntry());  // An=8
```

In the reversed view, the first mapping is the last mapping of the original map. Because it is a view, `putFirst` on the view corresponds to placing the mapping at the end of the original map's order. Similarly, `pollFirstEntry` on the view removes the last mapping of the original map.

Reversing twice restores the original encounter order from an observable standpoint. You should not rely on two calls to `reversed()` returning the exact same object under `==` comparison; the contract to care about is the ordering and the view relationship with the backing map.

## 9. Notes on Nulls, Mutability, and Synchronization

`SequencedMap` does not impose a single policy for null keys or null values across all implementations. Support for nulls depends on the specific implementation. For example, `LinkedHashMap` permits null keys and null values; some other maps reject them. Check the contract of the implementation you are using.

Modifiability also depends on the implementation. Immutable maps or views that do not support modification may throw `UnsupportedOperationException` when calling `put`, `putFirst`, `pollFirstEntry`, or performing removal operations through a view. Read operations such as `firstEntry()` can still be used, but the empty-map case must be handled.

`SequencedMap` does not provide thread safety on its own. If multiple threads access and modify the map concurrently, you must use an appropriate synchronization mechanism for the implementation and ensure iteration is not disrupted by uncoordinated updates.

## 10. When Should You Use SequencedMap?

| Need | Benefit of SequencedMap |
|---|---|
| Need to know the first/last mapping | Use `firstEntry()` and `lastEntry()` directly |
| Need to retrieve and remove entries at both ends | Use `pollFirstEntry()` and `pollLastEntry()` |
| Need to move a mapping to the front or back | Use `putFirst()` and `putLast()` if the implementation supports them |
| Need to iterate over keys, values, or entries in the same order | Use the corresponding sequenced views |
| Need to view the map in reverse order | Use `reversed()` |
| Order is determined by key sorting | Use `SortedMap`/`TreeMap`, which also implements the sequenced contract |

Choose `SequencedMap` when encounter order is part of the business logic or algorithm. If order does not matter, a regular `Map` is sufficient. If order is meaningful, do not rely on the observed behavior of an implementation that does not guarantee order.

## Conclusion

`SequencedMap` standardizes the encounter order of mappings and provides APIs to work directly with first/last entries, ordered views, and a reversed view. `LinkedHashMap` typically exhibits insertion order or access order; `TreeMap` exhibits comparator order. When choosing an implementation, understand the source of its encounter order, mapping positioning support, mutability, and null policy so you work with the map according to its contract.

## References

- [Java SE 21 API — SequencedMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html)
- [Java SE 21 API — SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html)
- [Java SE 21 API — LinkedHashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashMap.html)
- [Java SE 21 API — SortedMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedMap.html)
- [Java SE 21 API — TreeMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html)
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
