# pollFirstEntry, pollLastEntry, and Retrieve-and-Remove Operations

`SequencedMap` in Java 21 provides two methods, `pollFirstEntry()` and `pollLastEntry()`, to retrieve a mapping at the beginning or end of the encounter order while simultaneously removing that mapping from the map. Each method returns a `Map.Entry<K,V>` containing the removed key and value; if the map is empty, the method returns `null`.

`SequencedMap` was added in Java 21 to standardize operations on ordered maps. The methods `firstEntry()`, `lastEntry()`, `pollFirstEntry()`, and `pollLastEntry()` already existed in `NavigableMap`; Java 21 brings them into the common `SequencedMap` contract so that maps with an encounter order such as `LinkedHashMap` can also provide the same group of two-ended operations.

These two methods are suitable when you need to sequentially process elements at either end of an ordered map, such as taking the oldest/newest job in a queue or evicting a mapping at the beginning/end of a cache. To use them properly, you need to understand the implementation's encounter order, the map's state after the operation, the returned `Map.Entry` snapshot, and how to distinguish an empty map from an entry with a null value.

## 1. Meaning of pollFirstEntry and pollLastEntry

Both methods have the same return type and the same rules, differing only in the selected position:

```java
Map.Entry<K, V> pollFirstEntry();
Map.Entry<K, V> pollLastEntry();
```

| Method | Selected mapping | Effect on the map | Result when map is empty |
|---|---|---|---|
| `pollFirstEntry()` | First mapping in the current encounter order | Removes the first mapping and returns its entry | Returns `null` |
| `pollLastEntry()` | Last mapping in the current encounter order | Removes the last mapping and returns its entry | Returns `null` |

The name `poll` expresses an operation that retrieves while removing the mapping. After a successful call, the key of the returned entry is no longer stored in the map because the corresponding mapping has been removed. These methods do not merely read the entry like `firstEntry()` or `lastEntry()`.

These methods are *optional operations*. If the implementation does not support removing mappings, the call may throw `UnsupportedOperationException`.

## 2. Example with LinkedHashMap

`LinkedHashMap` is a common implementation of `SequencedMap`. With the default constructor, the encounter order is the order in which keys were added to the map. `pollFirstEntry()` retrieves the earliest remaining added mapping; `pollLastEntry()` retrieves the most recently remaining added mapping.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.SequencedMap;

public class PollEntriesExample {
    public static void main(String[] args) {
        SequencedMap<String, Integer> scores = new LinkedHashMap<>();
        scores.put("An", 8);
        scores.put("Binh", 9);
        scores.put("Chi", 10);

        Map.Entry<String, Integer> first = scores.pollFirstEntry();
        System.out.println(first.getKey() + " = " + first.getValue());
        System.out.println(scores); // {Binh=9, Chi=10}

        Map.Entry<String, Integer> last = scores.pollLastEntry();
        System.out.println(last.getKey() + " = " + last.getValue());
        System.out.println(scores); // {Binh=9}
    }
}
```

Output in order:

```text
An = 8
{Binh=9, Chi=10}
Chi = 10
{Binh=9}
```

Declaring the variable with the `SequencedMap` interface makes the code depend on the ordered-operation contract. The actual implementation here is `LinkedHashMap`, but it can be replaced with another implementation as long as it meets the encounter order requirement and supports removal.

## 3. Encounter Order Depends on the Implementation

You must not assume that "first" is always the key that was added first. `SequencedMap` defines first and last according to the map's encounter order. How this order is produced depends on the implementation:

| Implementation | Encounter order | `pollFirstEntry()` typically retrieves |
|---|---|---|
| `LinkedHashMap` with default insertion-order | Order in which mappings were added | Earliest remaining added mapping |
| `LinkedHashMap` with access-order | From least-recently accessed to most-recently accessed | Least-recently accessed mapping |
| `TreeMap` | Key order by natural ordering or comparator | Mapping with the smallest key according to that order |
| `ConcurrentSkipListMap` | Key order by comparator | Mapping with the smallest key according to that order |

With `TreeMap`, `pollLastEntry()` retrieves the mapping with the largest key according to the comparator. With `LinkedHashMap`, it retrieves the last mapping in the current encounter order. This is why operations should be described in terms of the beginning/end of the order, rather than attaching the meaning "smallest/largest" or "oldest/newest" to every kind of map.

### Note on Access-Order LinkedHashMap

`LinkedHashMap` has a constructor that enables access-order:

```java
LinkedHashMap<String, Integer> cache =
        new LinkedHashMap<>(16, 0.75f, true);

cache.put("A", 1);
cache.put("B", 2);
cache.put("C", 3);

cache.get("A");

Map.Entry<String, Integer> leastRecent = cache.pollFirstEntry();
System.out.println(leastRecent.getKey()); // B
System.out.println(cache);                // {C=3, A=1}
```

After `get("A")`, the access order becomes `B`, `C`, `A`. Therefore, `pollFirstEntry()` retrieves `B`, the least-recently accessed mapping. This pattern is useful when managing a cache with an LRU policy; if you want to implement a complete caching policy yourself, you still need to handle capacity limits, access updates, and appropriate synchronization.

## 4. Comparison with firstEntry and lastEntry

`SequencedMap` also has `firstEntry()` and `lastEntry()`. These two methods only read the mappings at both ends without removing them from the map.

```java
SequencedMap<String, Integer> map = new LinkedHashMap<>();
map.put("A", 1);
map.put("B", 2);

Map.Entry<String, Integer> observed = map.firstEntry();
System.out.println(observed); // A=1
System.out.println(map);      // {A=1, B=2}

Map.Entry<String, Integer> removed = map.pollFirstEntry();
System.out.println(removed);  // A=1
System.out.println(map);      // {B=2}
```

| Method | Reads mapping | Removes mapping | When map is empty |
|---|---:|---:|---|
| `firstEntry()` | Yes | No | `null` |
| `lastEntry()` | Yes | No | `null` |
| `pollFirstEntry()` | Yes | Yes | `null` |
| `pollLastEntry()` | Yes | Yes | `null` |

All four methods return a `Map.Entry` snapshot at the time of the call. The returned entry is not a connected view for modifying the map. The `setValue()` method on this entry is unsupported and will throw `UnsupportedOperationException`. The snapshot stores the key/value pair at the time of retrieval; if the value is a mutable object, the value object itself can still be mutated according to that class's behavior.

Because `firstEntry()` and `lastEntry()` also return snapshots, you should not retrieve an entry using either method and then call `setValue()` expecting to update the map. If you need to update a mapping, use `put`, `replace`, or an appropriate map update API.

## 5. Handling Empty Maps and Null Values

`pollFirstEntry()` and `pollLastEntry()` return `null` when the map is empty. However, a valid mapping may contain a null value if the implementation permits it. Therefore, you must check the returned `Map.Entry` object itself, rather than checking `entry.getValue()` to conclude the map is empty.

```java
SequencedMap<String, String> map = new LinkedHashMap<>();
map.put("no-description", null);

Map.Entry<String, String> removed = map.pollFirstEntry();

if (removed == null) {
    System.out.println("Map is empty");
} else {
    System.out.println("Key: " + removed.getKey());
    if (removed.getValue() == null) {
        System.out.println("Mapping existed but value is null");
    }
}
```

`LinkedHashMap` permits null keys and null values. If the implementation permits null keys, the returned entry is still a non-null `Map.Entry` even though `getKey()` returns null. Implementations such as `TreeMap` or `ConcurrentSkipListMap` have their own rules regarding null keys; refer to the contract of the implementation and comparator in use. Do not infer that every `SequencedMap` accepts null keys/values.

Safe check rule:

```java
Map.Entry<K, V> entry = map.pollFirstEntry();

if (entry == null) {
    // No mapping to retrieve.
} else {
    K key = entry.getKey();
    V value = entry.getValue();
    // key or value may be null if the implementation permits it.
}
```

## 6. Using reversed to Poll from the Opposite End

`SequencedMap.reversed()` returns a view with the reversed encounter order. Therefore, the first of the reversed view is the last of the original map; similarly, the last of the reversed view is the first of the original map.

```java
SequencedMap<String, Integer> map = new LinkedHashMap<>();
map.put("A", 1);
map.put("B", 2);
map.put("C", 3);

Map.Entry<String, Integer> fromOriginalLast =
        map.reversed().pollFirstEntry();

System.out.println(fromOriginalLast); // C=3
System.out.println(map);              // {A=1, B=2}
```

With implementations that support modifying the reversed view, such as `LinkedHashMap`, a removal operation on the view is written through to the original map. This approach can be useful when an algorithm is iterating in reverse order and still wants to use the same `pollFirstEntry()` operation.

## 7. Draining All Mappings from One End

You can use `pollFirstEntry()` to sequentially retrieve and remove all mappings in encounter order. You must check the returned entry for `null` to stop the loop:

```java
static <K, V> void drainFromFront(SequencedMap<K, V> map) {
    Map.Entry<K, V> entry;

    while ((entry = map.pollFirstEntry()) != null) {
        process(entry.getKey(), entry.getValue());
    }
}

static <K, V> void process(K key, V value) {
    System.out.println(key + " -> " + value);
}
```

After the loop, the map is empty if the poll calls completed normally. If processing can fail, decide clearly whether the mapping should be removed before processing. `pollFirstEntry()` removes the mapping immediately upon returning the entry; if `process` throws an exception, that mapping is not automatically placed back into the map.

With `pollLastEntry()`, you can process in reverse order from the end of the map. Choosing the front or back should reflect business rules—for example, FIFO typically takes from the front, while processing that prioritizes the newest element may take from the back.

## 8. Modifiability and Thread Safety

`pollFirstEntry()` and `pollLastEntry()` are read-and-remove operations, but you should not infer that every `SequencedMap` is safe for concurrent access by multiple threads. `LinkedHashMap` is not synchronized; if multiple threads structurally modify the map, the application must synchronize externally or choose an appropriate concurrent data structure.

`ConcurrentSkipListMap` implements `SequencedMap` and provides poll operations in key order in a concurrent environment. If concurrent operations are needed, rely on the concurrency contract of the implementation rather than wrapping a `LinkedHashMap` in separate calls and assuming the retrieve-and-remove sequence will become atomic.

Additionally, `SequencedMap` allows implementations not to support certain optional operations. For read-only maps or wrappers that disallow removal, `pollFirstEntry()` and `pollLastEntry()` may throw `UnsupportedOperationException`. Verify that the passed-in map supports removal before using them as data-consuming operations.

## 9. Checklist for Using pollFirstEntry and pollLastEntry

- [ ] The actual map type implements `SequencedMap`.
- [ ] You understand the implementation's encounter order: insertion-order, access-order, or comparator order.
- [ ] Use `pollFirstEntry()` when you need to retrieve and remove the first mapping; use `pollLastEntry()` for the last mapping.
- [ ] Check `entry == null` to detect an empty map.
- [ ] Do not use `entry.getValue() == null` to conclude that the map is empty.
- [ ] Check whether the implementation supports removal or may throw `UnsupportedOperationException`.
- [ ] Do not call `setValue()` on the returned entry snapshot.
- [ ] Do not assume `LinkedHashMap` is thread-safe when multiple threads modify the map.
- [ ] If using `reversed()`, verify which end of the original map corresponds to the view's first/last.

## References

- [SequencedMap — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html): signatures, return values, optional operations, entry snapshots, and reverse-ordered views.
- [LinkedHashMap — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashMap.html): insertion-order, access-order, null support, and support for `SequencedMap` operations.
- [Creating Sequenced Collections, Sets, and Maps — Java SE 21](https://docs.oracle.com/en/java/javase/21/core/creating-sequenced-collections-sets-and-maps.html): encounter order, reverse views, and methods to retrieve/remove mappings at both ends.
- [ConcurrentSkipListMap — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html): key-ordered first/last poll operations in a concurrent map.
