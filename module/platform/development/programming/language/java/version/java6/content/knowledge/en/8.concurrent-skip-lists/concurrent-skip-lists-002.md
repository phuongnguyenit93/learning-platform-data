# ConcurrentSkipListMap and ConcurrentSkipListSet

## 1. When both ordering and sharing across multiple threads are needed

A shared index may need two capabilities at once:

- Multiple threads adding, removing, and looking up while keeping the structure valid.
- Ordered data to find the closest bound, query ranges, or take one end.

`ConcurrentSkipListMap<K, V>` is a concurrent map ordered by keys, implementing `ConcurrentNavigableMap<K, V>`. `ConcurrentSkipListSet<E>` is an ordered concurrent set, implementing `NavigableSet<E>` and built on top of the map of the same family.

| Structure | What does it store? | Suitable when |
| --- | --- | --- |
| ConcurrentSkipListMap | Keys and associated values | An ordered index for shared data is needed |
| ConcurrentSkipListSet | Unique elements | Only keeping/finding ordered elements is needed |
| ConcurrentHashMap | Keys and values, without providing key order for navigation | Primarily exact-key concurrent lookups are needed |
| TreeMap/TreeSet | Regular ordered map/set | Single-threaded access or with an external coordination mechanism |

Choose concurrent skip lists for the **ordering and navigation** requirements, not just because the name contains Concurrent. The examples in this lesson use current APIs and run on Java 17 or later.

## 2. What role does the skip list play?

You can picture a skip list as a sorted sequence of data with multiple additional link layers that allow skipping long segments when searching:

```text
Sparse layer: 10 ----------------------> 70
Middle layer:10 ------> 30 ------------> 70
Data layer:  10 -> 20 -> 30 -> 40 -> 50 -> 70
```

This is only a conceptual diagram, not the exact node layout of the JDK. Searching moves along sparse links and drops down layers when needed, instead of having to read every element.

These classes provide **expected average O(log n)** cost for basic key/element operations. Do not turn the word "expected" into a worst-case time promise always matching a balanced tree. The internal organization and concurrency algorithm belong to the JDK implementation; applications should rely on the public contract.

Ordering uses natural order or a comparator. For the map, only K participates in sorting; V does not need to be comparable. For the set, E itself is the element being compared. This characteristic is described in [ConcurrentSkipListMap API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html) and [ConcurrentSkipListSet API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListSet.html).

## 3. Capabilities that remain like navigable structures

### 3.1. Map navigating by key

Common declaration:

```java
// Illustrative snippet.
ConcurrentNavigableMap<Integer, String> index =
        new ConcurrentSkipListMap<>();
```

Besides `get`, `put`, `remove`, the map has:

- `lowerKey`/`lowerEntry`: closest candidate strictly before, excluding equal.
- `floorKey`/`floorEntry`: closest candidate before, including equal.
- `ceilingKey`/`ceilingEntry`: closest candidate after, including equal.
- `higherKey`/`higherEntry`: closest candidate strictly after, excluding equal.
- `firstEntry`, `lastEntry` to inspect both ends.
- `pollFirstEntry`, `pollLastEntry` to retrieve and remove an end.

The target bound does not need to exist in the map. If there is no candidate, Key/Entry navigation queries return null. Before/after relationships follow the comparator, not necessarily ascending numeric order.

### 3.2. Set keeping unique elements and finding neighbors

```java
// Illustrative snippet.
ConcurrentSkipListSet<Integer> ids = new ConcurrentSkipListSet<>();
```

The set supports `add`, `remove`, `contains`, along with `lower`, `floor`, `ceiling`, `higher`, `pollFirst`, `pollLast`, and range/descending views.

`add(id)` returns true if that call added the element, false if an equivalent element already existed. You can use this result directly to determine who performed the insertion, instead of writing a `contains` then `add` sequence.

Both the map and the set determine duplicate positions by comparison. The comparator should be consistent with equals to comply with the general Map/Set contract. Keys or sort fields must remain stable while inside the structure; concurrency cannot fix a broken comparator or a mutable key altered arbitrarily.

### 3.3. Null is not accepted

`ConcurrentSkipListMap` does not accept null keys or null values; `ConcurrentSkipListSet` does not accept null elements, even if a custom comparator can compare null.

Therefore, null returned from `get` or a navigation query is never ambiguous with a mapping that has a null value.

Do not generalize TreeMap's null policy to these concurrent maps. Having the same navigation capabilities does not mean every data policy is the same.

## 4. Atomic operations do not make every operation sequence atomic

### 4.1. Avoid "check then write" with two calls

The following pattern is wrong for the intent "create only if not present" when multiple threads run concurrently:

```java
// Illustrative buggy pattern; index is ConcurrentNavigableMap<Integer, String>.
if (!index.containsKey(10)) {
    index.put(10, "new");
}
```

Two threads can both see the key absent and both write. Each individual operation on the structure being safe does not mean the entire if branch is one unit.

Use `putIfAbsent` to express the combined operation:

```java
// Illustrative snippet.
String previous = index.putIfAbsent(10, "new");
boolean inserted = previous == null;
```

Because the map forbids null values, a null previous means the call installed a new value; non-null means a value already existed at the time of that operation.

Conditional operations are provided by [ConcurrentMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html), including:

| Operation | Meaning |
| --- | --- |
| `putIfAbsent(k, v)` | Write when the key is not yet present |
| `replace(k, expected, next)` | Replace only if the current value equals expected |
| `remove(k, expected)` | Remove only if the current value equals expected |
| `replace(k, next)` | Replace when the key still has a mapping |

They solve conditions on a single key. Transferring money between two keys, maintaining an invariant across multiple keys, or coordinating the map with an external object still requires a different design.

### 4.2. Updating counters with merge

Do not use `get` then `put(old + 1)` when multiple threads increment the same counter: two threads can read the same old value and overwrite each other's result.

In the program:

```java
// Illustrative snippet.
counts.merge(key, 1, Integer::sum);
```

If the key is absent, it sets 1; if present, it computes the new value from the current value according to the map's update mechanism. The addition function has no external side effects, so it suits a process that may have to retry.

Do not infer that the function passed to `compute`, `computeIfAbsent`, `computeIfPresent`, or `merge` of ConcurrentSkipListMap is always invoked only once. The class API does not guarantee that invoking the remapping function occurs once atomically. Avoid sending notifications, writing business logs that must happen once, or performing external effects inside these functions. Updating the mapping and how many times the compute function runs are two different contracts.

### 4.3. A navigation result is not ownership

`floorEntry(x)` tells you a mapping was found; it does not keep that mapping existing or keep it as the floor candidate while other threads add/remove.

To remove the exact value observed, you can use `remove(key, expectedValue)`, but you must understand the condition checks by value and at that specific key. It does not simultaneously re-check all range selection conditions or all prior business changes.

When you only need to retrieve and remove an end, use an appropriate poll call instead of manually combining firstEntry with remove.

## 5. Weakly consistent iterators: traversable during changes

Iterators of both classes are **weakly consistent**:

- Allow traversal while other threads are updating.
- Do not use fail-fast to report concurrent modification like the ordinary iterators of TreeMap/TreeSet.
- May reflect some changes that occur during traversal.
- Do not promise that the entire traversal is a snapshot of the structure at an exact single point in time.

For example, while traversing keys `[10, 20, 30]`, another thread adds 25 or removes 20. You should not write a test requiring the iterator to necessarily see or not see each of those changes under an uncontrolled schedule.

"Not throwing ConcurrentModificationException" does not mean "reporting a complete snapshot". If a consistent result is required for business reconciliation, you must design appropriate coordination points, versioning, or update pauses.

Copying via a constructor while the source is changing also does not automatically turn reading the source into a snapshot transaction.

### 5.1. Map entries do not support setValue

Entries returned by ConcurrentSkipListMap and its views are mapping snapshots and do not support `Entry.setValue`. This includes entries used during traversal, so do not mechanically apply TreeMap's pattern of replacing values through the entrySet iterator.

To update, use `put`, `putIfAbsent`, `replace`, or appropriate map compute methods. A snapshot is still a shallow copy of key/value references, not something that automatically makes a mutable V object safe.

## 6. Views remain linked to the original data

`subMap`, `headMap`, `tailMap`, `descendingMap`, along with the corresponding set views, operate on the same underlying data.

Example:

```java
// Illustrative snippet.
ConcurrentNavigableMap<Integer, Integer> window =
        counts.subMap(0, true, 2, false);
window.put(1, 5000);
```

Key 1 belongs to `[0, 2)`, so the value in counts also changes. Keys outside the range cannot be added through window. Traversing window must still be understood under the weakly consistent policy, not as an independent copy.

Descending order also reverses the meaning of first/last and navigation directions. According to the class documentation, ascending traversals and views are typically faster than descending ones; if descending order is on a critical path, measure with real data instead of assuming both directions have the same cost.

Do not treat `putAll`, `clear`, `equals`, `toArray`, or a `forEach`/`addAll` pass as an atomic operation over the entire dataset. Other threads can observe partial overall changes.

In particular, a `size` call is not a reservation. The sequence `if (size() < limit) add(...)` does not guarantee a capacity limit when multiple threads run concurrently. The count can change right after the observation; nor should you assume `size` on every skip list class/view is a cheap operation with the same implementation.

## 7. Complete program with verifiable output

The program has two phases:

1. Four tasks increment three counters using merge and concurrently add duplicate ids to a set.
2. After the write phase finishes, four tasks take work from the front of a map preloaded with 20 keys.

The program prints results only after `Future.get()` completes for all relevant tasks. It does not print per-thread ordering, so the output does not depend on which thread the scheduler prioritizes.

Save as **ConcurrentSkipListDemo.java**:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.ConcurrentSkipListSet;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ConcurrentSkipListDemo {
    public static void main(String[] args) throws Exception {
        ConcurrentNavigableMap<Integer, Integer> counts =
                new ConcurrentSkipListMap<>();
        ConcurrentSkipListSet<Integer> ids = new ConcurrentSkipListSet<>();
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            CountDownLatch start = new CountDownLatch(1);
            List<Future<Void>> writers = new ArrayList<>();
            for (int worker = 0; worker < 4; worker++) {
                writers.add(pool.submit(() -> {
                    start.await();
                    for (int round = 0; round < 1000; round++) {
                        for (int key = 0; key < 3; key++) {
                            counts.merge(key, 1, Integer::sum);
                        }
                        ids.add(round % 10);
                    }
                    return null;
                }));
            }
            start.countDown();
            for (Future<Void> writer : writers) writer.get();
            if (!counts.equals(Map.of(0, 4000, 1, 4000, 2, 4000))) {
                throw new AssertionError("Lost updates");
            }
            System.out.println("Counts after join: " + counts);
            System.out.println("Set after join: " + ids);
            System.out.println("Floor/ceiling of 5: " +
                    ids.floor(5) + "/" + ids.ceiling(5));
            System.out.println("Map floorEntry(1): " + counts.floorEntry(1));

            ConcurrentNavigableMap<Integer, Integer> window =
                    counts.subMap(0, true, 2, false);
            window.put(1, 5000);
            System.out.println("Value through linked view: " + counts.get(1));
            counts.putIfAbsent(1, 999);
            System.out.println("After putIfAbsent: " + counts.get(1));
            System.out.println("Conditional replace: " +
                    counts.replace(1, 5000, 6000));
            System.out.println("Conditional remove mismatch: " +
                    counts.remove(1, 999));

            ConcurrentNavigableMap<Integer, String> pending =
                    new ConcurrentSkipListMap<>();
            for (int key = 0; key < 20; key++) {
                pending.put(key, "job-" + key);
            }
            List<Future<List<Integer>>> consumers = new ArrayList<>();
            for (int worker = 0; worker < 4; worker++) {
                consumers.add(pool.submit(() -> {
                    List<Integer> local = new ArrayList<>();
                    Map.Entry<Integer, String> entry;
                    while ((entry = pending.pollFirstEntry()) != null) {
                        local.add(entry.getKey());
                    }
                    return local;
                }));
            }
            Set<Integer> unique = new HashSet<>();
            int total = 0;
            for (Future<List<Integer>> consumer : consumers) {
                for (int key : consumer.get()) {
                    total++;
                    if (!unique.add(key)) {
                        throw new AssertionError("Duplicate claim");
                    }
                }
            }
            if (total != 20 || unique.size() != 20 || !pending.isEmpty()) {
                throw new AssertionError("Missing job");
            }
            System.out.println("Claimed/unique/remaining: " +
                    total + "/" + unique.size() + "/" + pending.size());

            try {
                counts.put(99, null);
            } catch (NullPointerException ex) {
                System.out.println("Null values rejected");
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 ConcurrentSkipListDemo.java
java ConcurrentSkipListDemo
```

Expected output:

```text
Counts after join: {0=4000, 1=4000, 2=4000}
Set after join: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
Floor/ceiling of 5: 5/5
Map floorEntry(1): 1=4000
Value through linked view: 5000
After putIfAbsent: 5000
Conditional replace: true
Conditional remove mismatch: false
Claimed/unique/remaining: 20/20/0
Null values rejected
```

### 7.1. Why is the count result 4000?

There are four tasks, each incrementing each key 1000 times. For each key, the total is `4 × 1000 = 4000`.

The data is printed and compared after all writers have finished. If printed during writes, you must not require those final values to appear simultaneously in a single traversal.

### 7.2. Why does the set only have 10 elements?

Each task repeatedly adds ids 0 through 9. The set's uniqueness retains one element per id, regardless of how many threads add concurrently. Elements are printed in natural key order.

### 7.3. What does polling verify?

The pending map was fully populated before running consumers; no producer adds keys back. Each poll call retrieves and removes one mapping. Checking total/unique confirms all 20 keys are claimed completely, without duplicates, and the map ends up empty.

There is no promise about which specific consumer receives which key. The completion order of work across threads also does not necessarily match the order in which keys were polled. "Non-duplicate work claiming in the example" differs from "business side effects executed exactly once despite failures or restarts".

If a producer adds after a consumer just saw the map empty, that consumer's loop has already ended. Poll does not wait for data and does not replace a waiting/closing queue mechanism.

## 8. Shared values still need a concurrency policy

A concurrent map protects the mapping structure, not automatically every object stored in V.

For example, `ConcurrentSkipListMap<Integer, ArrayList<String>>` does not make `ArrayList.add` on the same list safe across multiple threads. You can choose:

- Immutable values, updated by creating a new value.
- A value type with an appropriate concurrency contract.
- A synchronization mechanism wrapping operations on the value.
- One thread owning the value while other threads send requests.

ConcurrentMap provides a data publication relationship between placing an object into the map and the corresponding access/removal in another thread. That does not automatically synchronize every mutable modification occurring after publication.

In the example, Integer and String are immutable, and the local lists are used only by each task before returning. The aggregated HashSet is modified only by the main thread after receiving results from Future; it is not written concurrently by consumers.

## 9. Choosing classes by real-world requirements

Use ConcurrentSkipListMap when multiple threads need to access the same ordered key index: milestone-based configuration, timestamped data, or finding candidates in a range.

Use ConcurrentSkipListSet when only unique milestones/elements are needed without an accompanying V.

If you only need exact-key lookups without ordering queries, consider ConcurrentHashMap. If you need to wait until work arrives, you must choose an appropriate queue/waiting mechanism. If you need an atomic invariant across multiple keys, no class here automatically provides multi-key transactions just by renaming the structure.

Ordered structures also pay a cost for comparisons, index links, and concurrent updates. Do not claim they are faster than every map or every external-locking approach across all workloads.

## 10. Common mistakes

| Mistake | Consequence or fix |
| --- | --- |
| Contains then put to create uniquely | Use putIfAbsent |
| Get then put to increment a counter | Use an appropriate update operation such as merge with a side-effect-free function |
| Assuming Concurrent means every sequence is atomic | Distinguish single-key scope from multi-key invariants |
| Expecting iterator to be a snapshot | Understand weak consistency |
| Using Entry.setValue of this map | Update via map API |
| Using ArrayList as a value and writing from multiple threads | Protect the value separately or use an appropriate type |
| Using size to enforce a capacity limit | Check and addition are not combined atomically |
| Allowing null keys/values like TreeMap | These two skip list classes forbid null |
| Expecting task completion order to match key order | Distinguish selection order from execution schedule |
| Using poll like a blocking wait-for-work call | Poll returns immediately when there is no data |
| Putting an effect that must run once inside compute/merge function | The compute function may be invoked more than once |

## 11. Practice

1. Change the number of writers to 6 and rounds to 200. Each key must total 1200 after waiting for all writers; adjust both the expected check and thread count as needed.
2. Intentionally replace merge with get then put in a separate test version. Explain why the result is no longer guaranteed even if some runs still pass; do not use "not reproduced yet" as proof of safety.
3. Have two threads simultaneously call `putIfAbsent` for an absent key. After waiting, there must be only one mapping; distinguish the return value of the successful insert from the one that saw existing data.
4. Create a `subMap(10, true, 20, false)` view, update key 15, and verify the original map changes. Try adding key 20 through the view and explain the bound restriction.
5. Traverse while writers are active but check only properties allowed by the contract; do not require a fixed list of changes to be seen.
6. Replace V with a mutable type and identify what the map protects and what still requires a separate concurrency design.

Choose concurrent skip lists when ordering must be maintained under multi-threaded access, then use the right combined operation for each intent. Data ordering, operation atomicity, and consistency of an observation pass are three related concerns that cannot substitute for one another.
