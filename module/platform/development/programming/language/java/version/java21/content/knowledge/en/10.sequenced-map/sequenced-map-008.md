# Effects of Accesses and Updates on Access-Ordered LinkedHashMap

In Java 21, LinkedHashMap can maintain encounter order according to the order in which entries were most recently accessed. This mode is called access-order and is enabled by the constructor with the parameter accessOrder = true. Whenever an existing entry is accessed using the appropriate methods, that entry is moved to the end of the order; the entry at the beginning is the least-recently accessed entry.

This behavior is useful when building an LRU (Least Recently Used) cache: when an entry needs to be evicted due to exceeding a capacity limit, the entry at the front of the map is the least-recently used candidate. To use it properly, you need to distinguish which operations generate an access, which operations only read or iterate, and how updating mappings alters the encounter order.

## 1. Enabling Access-Order Mode

LinkedHashMap has a constructor taking three parameters: initial capacity, load factor, and the accessOrder flag.

~~~java
import java.util.LinkedHashMap;

LinkedHashMap<String, Integer> cache =
        new LinkedHashMap<>(16, 0.75f, true);
~~~

The last parameter determines how encounter order is maintained:

| accessOrder | How order is maintained |
|---|---|
| false | Insertion-order: the order in which entries were inserted into the map |
| true | Access-order: the order of access, from least-recently accessed to most-recently accessed |

Constructors that do not pass accessOrder use insertion-order. Therefore, new LinkedHashMap<>() does not automatically create an LRU map. To get access-order, you must use the constructor with the boolean parameter and pass true.

In access-order mode, the order can be visualized as follows:

~~~text
eldest / least recently accessed                  youngest / most recently accessed
             |                                                     |
             v                                                     v
           A=1  ->  B=2  ->  C=3  ->  D=4
~~~

When entry B is accessed, it is moved to the end:

~~~text
Before: A=1  ->  B=2  ->  C=3  ->  D=4
After:  A=1  ->  C=3  ->  D=4  ->  B=2
~~~

The map does not sort by key or value. Encounter order represents the recency of accesses.

## 2. Which Operations Generate an Access?

Java 21 clearly specifies the methods that generate an access to an entry in an access-order LinkedHashMap. If the corresponding entry exists after the method completes, the access moves that entry to the end of the encounter order.

| Method | When does it generate an access? |
|---|---|
| get(key) | When a mapping for the key is found |
| getOrDefault(key, defaultValue) | When a mapping for the key is found; if the key does not exist, there is no entry to move |
| put(key, value) | The corresponding entry exists after the call; updating an existing mapping moves the entry to the end |
| putIfAbsent(key, value) | When the corresponding mapping exists after the call |
| compute(key, function) | When the corresponding mapping exists after the call |
| computeIfAbsent(key, function) | When the corresponding mapping exists after the call |
| computeIfPresent(key, function) | When the corresponding mapping exists after the call |
| merge(key, value, function) | When the corresponding mapping exists after the call |
| replace(...) | Only when the value is actually replaced successfully |
| putAll(map) | Generates one access for each inserted mapping, in the iterator order of the source map's entrySet() |

With computation methods such as compute or merge, if the operation removes the mapping or fails to create one, there is no remaining entry to move to the end. The core rule is that the entry must exist after the call finishes.

Unsuccessful access operations, such as get with a key not present in the map, do not alter the encounter order. Example:

~~~java
LinkedHashMap<String, Integer> cache =
        new LinkedHashMap<>(16, 0.75f, true);
cache.put("A", 1);
cache.put("B", 2);
cache.put("C", 3);

cache.get("A");
System.out.println(cache.keySet()); // [B, C, A]

cache.get("missing");
System.out.println(cache.keySet()); // [B, C, A]
~~~

get("A") finds the entry and moves it to the end. get("missing") finds no mapping, so the order does not change.

## 3. Distinguishing Accesses from Observation-Only Operations

Not every read operation alters the access-order. Methods not specified as generating an access do not move entries to the end.

For example, the following operations do not generate an access:

- containsKey(key) and containsValue(value).
- Iterating over keySet(), values(), or entrySet().
- Obtaining an iterator or spliterator from collection views.
- Iterating over the map with forEach.
- Operations on collection views do not access entries in the map's access-order sense.

Example:

~~~java
LinkedHashMap<String, Integer> cache =
        new LinkedHashMap<>(16, 0.75f, true);
cache.put("A", 1);
cache.put("B", 2);
cache.put("C", 3);

cache.containsKey("A");
cache.containsValue(2);
cache.keySet().contains("A");

System.out.println(cache.keySet()); // [A, B, C]
~~~

The check statements above do not move A to the end. If the program needs to update recency when checking a key, it must call an appropriate access-generating operation, such as get(key).

Do not confuse containsKey(key) with get(key): both can determine whether a key exists, but only get generates an access for the found entry.

## 4. Updating Values and Entry Positions

In access-order mode, updating a mapping can change the entry's position even when the key does not change.

~~~java
LinkedHashMap<String, Integer> cache =
        new LinkedHashMap<>(16, 0.75f, true);
cache.put("A", 1);
cache.put("B", 2);
cache.put("C", 3);

cache.put("A", 10);

System.out.println(cache); // {B=2, C=3, A=10}
~~~

put("A", 10) replaces the value of mapping A and generates an access to that entry. As a result, A moves to the end. The map still has only one mapping for key A.

The replace methods have a specific rule: only a successful value replacement generates an access. If the key does not exist or the old value match condition is false, the order does not change.

~~~java
cache.replace("B", 20);       // replaces value and moves B to the end
cache.replace("C", 999, 30);  // does not replace if current value is not 999
~~~

The first statement updates mapping B if present and makes B the most-recently accessed entry. The second statement only generates an access if mapping C had an old value equal to 999 and was replaced with 30; if the condition is false, no access occurs.

### putIfAbsent and compute Methods

Conditional update methods also participate in access-order rules. When the corresponding entry exists after the call completes, it is considered accessed.

~~~java
LinkedHashMap<String, Integer> cache =
        new LinkedHashMap<>(16, 0.75f, true);
cache.put("A", 1);
cache.put("B", 2);
cache.put("C", 3);

cache.putIfAbsent("A", 100);
System.out.println(cache.keySet()); // [B, C, A]

cache.computeIfPresent("B", (key, value) -> value + 10);
System.out.println(cache.keySet()); // [C, A, B]
~~~

putIfAbsent does not change the value of A because the key already has a mapping, yet that entry is still accessed and moved to the end. computeIfPresent updates B and also moves B to the end.

If the remapping function returns null according to Map rules and the mapping is removed or not created, there is no corresponding entry to move to the end. You must look at the final outcome of the operation, not just the method name.

## 5. putAll Generates Accesses in Source Map Order

putAll(source) generates an access for each mapping placed into the target map. The order of accesses follows the order provided by the source map's entrySet() iterator.

~~~java
LinkedHashMap<String, Integer> cache =
        new LinkedHashMap<>(16, 0.75f, true);
cache.put("A", 1);
cache.put("B", 2);
cache.put("C", 3);

LinkedHashMap<String, Integer> updates = new LinkedHashMap<>();
updates.put("A", 10);
updates.put("B", 20);

cache.putAll(updates);

System.out.println(cache); // {C=3, A=10, B=20}
~~~

The source map is an insertion-order LinkedHashMap, so putAll processes A then B. Each mapping is accessed when placed into the target map, resulting in the final order C, A, B.

If the source map does not have a guaranteed encounter order, you should not rely on a specific order of accesses generated by putAll.

## 6. Operations That Are Not Accesses Yet Can Still Change Position

Java 21 adds putFirst and putLast via SequencedMap. LinkedHashMap implements these methods to place the mapping at the requested position, even when the map is in access-order mode.

~~~java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

SequencedMap<String, Integer> cache =
        new LinkedHashMap<>(16, 0.75f, true);
cache.put("A", 1);
cache.put("B", 2);
cache.put("C", 3);

cache.putFirst("C", 30);
System.out.println(cache.keySet()); // [C, A, B]

cache.putLast("A", 10);
System.out.println(cache.keySet()); // [C, B, A]
~~~

putFirst and putLast explicitly position a mapping at the beginning or end. They are not regular access operations that move an entry to the end by access-order; the position requested by the method itself determines the position after the call. A subsequent get or other access operation can still move that entry to the end later.

These first-last methods are useful when you need to adjust order deliberately. They differ from put(key, value), which in access-order mode generates an access to the mapping and moves it to the end if the mapping exists after the call.

## 7. Building a Simple LRU Cache

An LRU cache evicts the least-recently accessed entry when exceeding capacity. An access-order LinkedHashMap provides the required order: the entry at the front is the eldest and the entry at the back is the youngest.

You can override removeEldestEntry to evict the first entry after inserting a new mapping:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

class LruCache<K, V> extends LinkedHashMap<K, V> {
    private final int capacity;

    LruCache(int capacity) {
        super(16, 0.75f, true);
        if (capacity < 0) {
            throw new IllegalArgumentException("capacity must be non-negative");
        }
        this.capacity = capacity;
    }

    @Override
    protected boolean removeEldestEntry(Map.Entry<K, V> eldest) {
        return size() > capacity;
    }
}
~~~

Using the cache:

~~~java
LruCache<String, Integer> cache = new LruCache<>(3);
cache.put("A", 1);
cache.put("B", 2);
cache.put("C", 3);

cache.get("A");
cache.put("D", 4);

System.out.println(cache.keySet()); // [C, A, D]
~~~

Sequence of events:

1. After three puts, the order is A, B, C.
2. get("A") moves A to the end: B, C, A.
3. put("D", 4) adds D at the end. Size becomes four, exceeding the limit of three.
4. removeEldestEntry returns true, so the first entry B is evicted. The remaining order is C, A, D.

removeEldestEntry is invoked after put or putAll inserts a new mapping. Reading an entry with get only updates the order and does not itself trigger the eviction policy. This is a simple cache example for a single thread or an environment with appropriate synchronization; LinkedHashMap itself is not thread-safe.

## 8. Effects on Iterators and Fail-Fast Behavior

In access-order mode, an access operation that alters the encounter order is a structural modification. Therefore, a get operation can invalidate an active iterator, even though the number of mappings does not change.

Example to avoid:

~~~java
for (String key : cache.keySet()) {
    Integer value = cache.get(key); // can alter access order
    System.out.println(key + "=" + value);
}
~~~

If get(key) moves an entry out of its current position, the ordering structure is modified while the iterator is traversing. The fail-fast iterator may throw ConcurrentModificationException. This is a best-effort bug-detection behavior, not a synchronization mechanism or a guarantee to detect every modification.

If you only need to read keys and values during iteration, use the entries received from the iterator instead of calling get on the same map:

~~~java
for (Map.Entry<String, Integer> entry : cache.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
~~~

Iterating over entrySet() does not generate accesses on the backing map. If you need to access a key to update recency, perform get outside the iteration loop or design the processing flow so the encounter order is not modified while an iterator is active.

## 9. How Do Access-Order and Insertion-Order Differ?

| Behavior | Insertion-order (false) | Access-order (true) |
|---|---|---|
| Newly added entry | Appears at the end | Appears at the end |
| Successful get(key) | Position unchanged | Moves entry to the end |
| put with existing key | Updates value, keeps insertion position | Updates value and generates access, moves to the end |
| containsKey(key) | Position unchanged | Position unchanged |
| Iterating collection views | Position unchanged | Position unchanged |
| Successful replace | Keeps insertion position | Generates access and moves to the end |
| putFirst / putLast | Places at requested position | Places at requested position |

With insertion-order, updating the value of an existing mapping does not change the insertion order. With access-order, specified access operations change the entry's position. Consequently, the two modes serve different purposes: insertion-order is suitable when you need to preserve data insertion sequence; access-order is suitable when you need to track recency of use.

## 10. Limitations and Considerations When Designing a Cache

**Not thread-safe.** LinkedHashMap does not safely support concurrent access and modification. When multiple threads share a cache, you must synchronize all operations that can affect the map, including get in access-order mode because that operation can alter the order.

**Do not iterate and re-access the same map.** Calling get during iteration can change the encounter order and cause the iterator to throw ConcurrentModificationException. Use Map.Entry from the iterator when you only need to read data.

**Capacity policy must be clear.** removeEldestEntry in the example evicts an entry when the number of mappings exceeds capacity. Real-world applications may also need expiration times, memory limits, data reloading, or hit/miss statistics; access-order only addresses recency ordering and does not provide a complete cache policy.

**Not every read operation is an access.** containsKey, containsValue, and collection views do not update recency. If cache logic needs to count a lookup check as a usage, perform an appropriate access operation.

**Do not confuse putFirst/putLast with accesses.** These two methods explicitly position a mapping. Afterward, a regular access operation can still change the entry's position.

**Be careful with null.** LinkedHashMap permits null keys and null values. get(key) returning null could mean there is no mapping or the current mapping has a null value; use containsKey(key) when you need to distinguish them. A get call for a key mapped to a null value is still an access because the entry exists.

## 11. Procedure for Verifying Access-Order Behavior

When testing a LinkedHashMap using access-order, follow these steps:

1. Create the map with the constructor new LinkedHashMap<>(initialCapacity, loadFactor, true).
2. Add several mappings and record the initial encounter order.
3. Call get with an existing key, then verify that key moves to the end.
4. Call get with a non-existent key and confirm the order does not change.
5. Try containsKey and iterating over collection views to confirm these operations do not generate accesses.
6. Try put, putIfAbsent, compute, merge, and successful replace to observe the entry movement rules.
7. Try putFirst and putLast to distinguish explicit positioning from accesses.
8. If using an LRU cache, add entries beyond the limit and confirm the entry at the front is evicted.
9. Avoid calling access operations that alter order while an iterator is active.

## Conclusion

An access-order LinkedHashMap arranges encounter order from the least-recently accessed entry to the most-recently accessed entry. Methods such as get, put, compute, merge, and successful replace can move an entry to the end; containsKey and view iteration do not. Understanding these rules helps you build LRU caches, avoid unintended order changes, and prevent iterator failures when accessing the map during iteration.

## References

- [Java SE 21 API — LinkedHashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashMap.html)
- [Java SE 21 API — SequencedMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html)
- [Java SE 21 API — Map](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html)
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
