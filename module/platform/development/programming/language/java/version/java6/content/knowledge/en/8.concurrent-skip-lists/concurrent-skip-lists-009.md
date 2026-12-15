# Comparing skip lists with concurrent maps that do not require key ordering

## 1. Start from the query the application actually needs

When sharing a map across multiple threads, two common choices in the JDK are:

- `ConcurrentHashMap<K,V>`: hash-table-based concurrent map, with no key-ordering commitment.
- `ConcurrentSkipListMap<K,V>`: concurrent map maintaining key order and supporting navigation.

Both are useful, but they serve different query styles. The choice is not only "which class to use for multiple threads?", but also **does the application truly need ordering maintained during updates?**

Looking up a session by identifier usually needs only exact-key access. Looking up the closest event before a timestamp or retrieving milestones within a range requires an ordering relation. That is a difference in data contract, before measuring speed.

Comparisons in this lesson are based on current APIs: [ConcurrentHashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html) and [ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html).

## 2. Capability comparison table

| Criterion | ConcurrentHashMap | ConcurrentSkipListMap |
| --- | --- | --- |
| Primary concurrent interface | `ConcurrentMap` | `ConcurrentNavigableMap` |
| Data organization | Hash table | Ordered skip list |
| Key traversal order | No sorting guarantee | Natural order or comparator |
| Exact-key lookup | Yes | Yes |
| Conditional `putIfAbsent/replace/remove` | Yes | Yes |
| `floorKey/ceilingKey/lowerKey/higherKey` | No such navigation API | Yes |
| `subMap/headMap/tailMap` by key range | No such ordered views | Yes |
| Reverse-order view | No guaranteed key-order meaning | Has `descendingMap` |
| Store null keys or values | No | No |
| Traverse during updates | Yes, not a fixed snapshot | Yes, not a fixed snapshot |

`ConcurrentNavigableMap` combines the `ConcurrentMap` and `NavigableMap` contracts, including for range views. See [ConcurrentNavigableMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentNavigableMap.html).

Do not interpret "unordered" as "always prints randomly". A single run of `ConcurrentHashMap` may happen to yield keys in ascending order. Having no guarantee means the program must not rely on that observed order.

## 3. Common ground: mapping updates under the concurrency contract

Both classes provide conditional update operations:

```java
map.putIfAbsent(key, candidate);
map.replace(key, expectedValue, replacement);
map.remove(key, expectedValue);
```

The snippet above only illustrates the calls. You must properly handle the return value of each method.

These operations help avoid splitting check-and-update across multiple ordinary calls. However, a sequence updating multiple keys still does not automatically become a transaction. See [ConcurrentMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentMap.html).

For example, counting with `get` then `put(old + 1)` can still lose updates on both maps. Choosing a concurrent class is one part; choosing the right operation for the rule that needs atomicity is another.

In the program below, two threads use `merge` to increment a counter. The `Integer::sum` function only computes a sum with no side effects, so it fits an implementation that may have to recompute under contention.

## 4. Complete example running on Java 17+

File `ConcurrentMapComparison.java`:

```java
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;

public class ConcurrentMapComparison {
    private static void exercise(String label, ConcurrentMap<Integer, Integer> map)
            throws InterruptedException {
        map.put(10, 1);
        map.put(30, 3);
        CountDownLatch start = new CountDownLatch(1);

        Runnable addCounts = () -> {
            try {
                start.await();
                for (int i = 0; i < 2000; i++) {
                    map.merge(20, 1, Integer::sum);
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        };

        Thread a = new Thread(addCounts);
        Thread b = new Thread(addCounts);
        a.start();
        b.start();
        start.countDown();
        a.join();
        b.join();

        if (!Objects.equals(4000, map.get(20))) {
            throw new AssertionError(label + ": lost count");
        }
        System.out.println(label + " count=" + map.get(20));
        System.out.println(label + " normalized=" + new TreeMap<>(map));
    }

    public static void main(String[] args) throws InterruptedException {
        ConcurrentMap<Integer, Integer> hash = new ConcurrentHashMap<>();
        ConcurrentNavigableMap<Integer, Integer> ordered =
                new ConcurrentSkipListMap<>();

        exercise("hash", hash);
        exercise("skip", ordered);

        System.out.println("same mappings=" + hash.equals(ordered));
        System.out.println("skip ordered keys=" + ordered.navigableKeySet());
        System.out.println("skip floorKey(25)=" + ordered.floorKey(25));
        System.out.println("skip range [10,30)="
                + ordered.subMap(10, true, 30, false));

        System.out.println("hash filtered and sorted keys="
                + hash.keySet().stream()
                      .filter(key -> key >= 10 && key < 30)
                      .sorted()
                      .toList());
    }
}
```

Compile and run with JDK 17 or newer:

```shell
javac -encoding UTF-8 ConcurrentMapComparison.java
java ConcurrentMapComparison
```

Exact output:

```text
hash count=4000
hash normalized={10=1, 20=4000, 30=3}
skip count=4000
skip normalized={10=1, 20=4000, 30=3}
same mappings=true
skip ordered keys=[10, 20, 30]
skip floorKey(25)=20
skip range [10,30)={10=1, 20=4000}
hash filtered and sorted keys=[10, 20]
```

## 5. What does the example demonstrate?

### Both satisfy the chosen counting operation

Each thread increments key 20 exactly 2,000 times. After waiting for both to finish via `join()`, the result is 4,000 on each map.

The program checks the final value directly with `AssertionError` if wrong. This tests correctness of the operation in a specific scenario; it is not proof that every operation sequence is atomic.

### normalized is only a way to print stably

The program prints:

```java
new TreeMap<>(map)
```

to normalize the display order after the writer threads have finished. The line `hash normalized=...` does not mean `ConcurrentHashMap` maintains ordering itself.

The copy in the example is made on a stabilized source. If copied while threads are still updating, do not assume it is a snapshot of the whole map at the same point in time.

### ordered has capabilities that hash does not provide directly

`ordered.floorKey(25)` returns 20. `ordered.subMap(10, true, 30, false)` represents mappings in the range `[10,30)`.

With the hash map, the example must traverse the keys, filter by an arithmetic condition, and sort the result. The stream runs after the writer threads finish and returns a list, not a live range view of the original map.

The two outputs look similar on small data but are produced by two different models.

## 6. Maintaining order vs. sorting when display is needed

### When range queries are a frequent part of business logic

Suppose an event index must frequently return milestones between two timestamps. The skip list maintains order during updates, so range and navigation APIs are a direct part of the structure.

The `subMap` view shares underlying data and enforces range bounds; updates within the range are reflected across both source and view. It is not a stale filtered result that must be manually refreshed.

### When a sorted report is only needed occasionally

A hash map may still be suitable if primary access is exact-key, while ordering is only required when generating reports or displays. In that case, data can be extracted under an appropriate consistency mechanism and the export sorted.

There is no need to pay the cost of maintaining permanent ordering if the application does not use it. Conversely, you should not scan the entire map and re-sort repeatedly for a heavy stream of range queries without evaluating a more suitable structure.

If you need both a hash map and a separate ordered index for the same data, a new challenge is keeping the two structures consistent. Do not assume updating both becomes atomic just because each structure is thread-safe.

## 7. Key models also differ

### Hash maps rely on equals and hashCode

For `ConcurrentHashMap`, keys need a correct and stable `equals/hashCode` contract while inside the map. Poorly distributed hash functions or many colliding hashes can impact performance.

Some internal details may use comparison to handle collisions, but that creates no guarantee that `keySet` is traversed in key order.

### Skip lists rely on comparison

For `ConcurrentSkipListMap`, keys must be comparable via natural ordering or a comparator. A comparison result of 0 determines that two keys are considered the same ordering position.

If the comparator treats two keys that differ under equals as equal, an ordered map may retain or update a single mapping while a hash map keeps two separate keys. When comparing the two options, ensure the key identity model matches requirements, not just swapping constructors.

The examples use `Integer`, whose natural ordering is consistent with equals, so comparing final mappings has a clear meaning.

Do not modify attributes that determine hash, equals, or ordering of a key while it remains in the structure. Concurrent access capability cannot fix key data mutated in that manner.

## 8. Do not assume callback contracts are identical

Both classes have `computeIfAbsent`, but you should not infer that all function-invocation details are identical.

- For `ConcurrentHashMap`, the method invocation is performed atomically; the contract states the function is invoked at most once per call when the key is absent, and not invoked if present. The function should be short, simple, and must not modify the map during computation.
- For `ConcurrentSkipListMap`, there is no corresponding guarantee that the function is applied atomically exactly once only when absent.

See [ConcurrentHashMap.computeIfAbsent](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html) and [ConcurrentSkipListMap.computeIfAbsent](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html).

Even `ConcurrentHashMap`'s guarantee does not mean a key can only trigger initialization once over the entire application lifecycle: a value may be removed, the function may return null or fail, and a subsequent call will need to compute again.

When migrating between the two implementations, check whether callbacks have side effects, hold resources, or rely on invocation-count assumptions. The correctness of the counting example depends only on the merge update and a pure addition function, not on how many times the callback is retried.

## 9. Concurrent traversal is not capturing global state

Both maps allow observation during updates without relying on the fail-fast mechanism of ordinary collections. But that does not turn a traversal loop into a consistent snapshot.

A loop may observe data reflecting different points in time during updates. Aggregate observations like size or whole-map checks must be interpreted cautiously when the source is not idle. See [ConcurrentHashMap concurrent observation contract](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html) and [ConcurrentSkipListMap iterator rules](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html).

Key ordering in a skip list remains meaningful, yet does not guarantee that every mapping in a result sequence coexisted at a single point in time.

If business logic needs a consistent report across multiple keys, an appropriate snapshot mechanism or coordination protocol is required. Switching from a hash map to a skip list does not solve that requirement automatically.

Internally mutable values also need separate design. For instance, an `ArrayList` stored as a value does not automatically become safe when two threads concurrently modify the list merely because the containing map is concurrent.

## 10. Comparing performance by asking the right question

`ConcurrentSkipListMap` documentation states expected average `O(log n)` cost for primary operations. `ConcurrentHashMap` is designed for concurrent lookups and updates via a hash table, though real-world timing depends on key distribution, collisions, resizing, and contention.

Do not conclude "one class is always faster than the other" from a small loop or solely from the structure's name. You must measure the actual workload:

- Lookups of present vs. absent keys.
- Ratio of reads, inserts, replacements, and deletions.
- Widely spread keys vs. many threads contending on a few keys.
- Frequency of range queries and number of elements returned.
- Cost of comparator or hashCode.
- Dataset size, allocations, and memory characteristics.
- Latency alongside throughput, not just total time of one run.

The program in this lesson runs two sequential experiments with a latch and thread creation. It is not a benchmark and must not be used to rank speed.

When requirements mandate `floorKey/subMap`, also evaluate the cost of scanning/sorting that a hash map would need to return the same result. Comparing two single get calls does not represent that entire workload.

## 11. How to choose in some scenarios

| Scenario | Initial selection direction |
| --- | --- |
| Cache looked up by ID; no ID ordering needed | `ConcurrentHashMap` |
| Counters by name/code; no range queries used | `ConcurrentHashMap` |
| Timestamp index needing before/after milestones and ranges | `ConcurrentSkipListMap` |
| Threshold table needing floor/ceiling during concurrent updates | `ConcurrentSkipListMap` |
| Only need to sort a rarely run report | Consider hash map plus sorted export |
| Need multi-key transactions or global snapshots | Design an additional consistency mechanism |

This is a starting point based on required capabilities, not a conclusion replacing measurement and business rules.

At component boundaries, you can use the `ConcurrentMap` type if only concurrent lookup/update is needed. If the caller genuinely needs navigation and ranges, express that requirement via `ConcurrentNavigableMap` to avoid hiding mandatory capabilities behind an overly narrow type.

## 12. Practice

1. Remove the range query part from the example; keep only the counter. Identify which common contract remains sufficient to write the processing method.
2. Add the query "greatest key not exceeding 27". Implement it directly on the skip list and via an explicit scan on the hash map, after the writer threads finish.
3. Construct a dataset where the hash map's traversal order happens to be ascending. Explain why the program still must not rely on that.
4. Use a comparator inconsistent with equals in a separate test copy, observe the key count of both map types, and explain the difference.
5. Design a measurement for a real workload involving many range queries. Include the cost of preparing/sorting results, instead of measuring only get.
6. Analyze the requirement for a consistent report during updates. Explain why ordering and per-operation safety are still insufficient.
