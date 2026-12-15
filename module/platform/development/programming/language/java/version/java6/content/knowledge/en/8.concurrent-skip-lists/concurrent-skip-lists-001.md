# ConcurrentNavigableMap: combining sorting with concurrent access

## 1. Two requirements that must be met at the same time

A multi-threaded application may need both to share data and to query by key order:

- What is the closest milestone not exceeding a timestamp?
- Which keys fall within a range?
- Add a mapping only if the key has not already been registered by another thread.
- Replace a value only if the current state is still as expected.

A map that supports concurrency without ordering does not by itself satisfy neighbor or range queries. An ordered map that lacks concurrent access mechanisms requires an external protection protocol.

`ConcurrentNavigableMap<K, V>` combines two contract groups: `ConcurrentMap` and `NavigableMap`. `ConcurrentSkipListMap` is the JDK implementation commonly used when both capabilities are needed. This is still a current API, not merely a historical feature of Java 6. See [ConcurrentNavigableMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentNavigableMap.html).

## 2. Interface, implementation, and the role of skip lists

You can declare it using the interface:

```java
ConcurrentNavigableMap<Integer, String> map =
        new ConcurrentSkipListMap<>();
```

Where:

- `ConcurrentNavigableMap` describes the capabilities to be used.
- `ConcurrentSkipListMap` provides the concrete implementation.
- Keys are sorted according to natural ordering or a comparator passed to the constructor.
- The structure supports reads, insertions, updates, and deletions executed safely by multiple threads.

This implementation is based on a concurrent skip list variant. The documentation specifies expected average cost `O(log n)` for primary operations such as `get/put/remove/containsKey` and their variants. This is not a promise that every call finishes in the same amount of time or is faster than every other option under all workloads. See [ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html).

Renaming a variable or declaring a regular map through the `Map` type does not add concurrency to the object. You must choose the right implementation and follow the contract of each operation.

## 3. Two complementary API groups

### Key-based navigation

From `NavigableMap`, there are queries such as:

| Need to find | Commonly used API |
| --- | --- |
| Greatest key not exceeding the bound | `floorKey(x)` |
| Least key not lower than the bound | `ceilingKey(x)` |
| Mapping immediately before/after | `lowerEntry(x)`, `higherEntry(x)` |
| Mappings within a range | `subMap(...)` |
| Portion before/after a bound | `headMap(...)`, `tailMap(...)` |
| Reverse-order traversal | `descendingMap()` |

The ordering is always **key** ordering, not value ordering or the order in which threads complete.

### Conditional atomic updates

From `ConcurrentMap`, there are operations that avoid the bug of separating checking and updating:

| API | Intent |
| --- | --- |
| `putIfAbsent(k, v)` | Insert only if no mapping exists yet |
| `replace(k, expected, replacement)` | Replace only if the current value equals expected |
| `remove(k, expected)` | Remove only if the current value equals expected |

The check and the corresponding modification are performed with the operation's atomicity guarantee. The return value indicates whether the operation met the condition. See [ConcurrentMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentMap.html).

Example to avoid when multiple threads are present:

```java
// Do not use these two steps to guarantee "only one thread inserts".
if (!map.containsKey(key)) {
    map.put(key, candidate);
}
```

Two threads can both see that the key is absent and then both call `put`. Replacing it with `putIfAbsent` expresses the exact check-and-insert that needs to be atomic.

In `ConcurrentSkipListMap`, keys and values cannot be null. Therefore, `putIfAbsent` returning null indicates that the call just succeeded in inserting when there was no prior mapping; returning a non-null value indicates a mapping already existed. The null restriction is part of this implementation's contract.

## 4. Runnable example: two threads contending for one key

The file `ConcurrentSortedMapDemo.java` runs on Java 17+.

Two threads are allowed to start together after a latch, then call `putIfAbsent` for key 10. No thread removes the key during this phase, so exactly one insertion succeeds.

The program does not predict whether A or B wins. After both threads finish, it normalizes the value to `READY` so that the remaining stdout stays stable.

```java
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

public class ConcurrentSortedMapDemo {
    private static Thread contender(
            ConcurrentNavigableMap<Integer, String> map,
            String candidate,
            CountDownLatch ready,
            CountDownLatch start,
            AtomicInteger installed) {
        return new Thread(() -> {
            ready.countDown();
            try {
                start.await();
                String previous = map.putIfAbsent(10, candidate);
                if (previous == null) {
                    installed.incrementAndGet();
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });
    }

    public static void main(String[] args) throws InterruptedException {
        ConcurrentNavigableMap<Integer, String> map =
                new ConcurrentSkipListMap<>();
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger installed = new AtomicInteger();

        Thread a = contender(map, "A", ready, start, installed);
        Thread b = contender(map, "B", ready, start, installed);
        a.start();
        b.start();
        ready.await();
        start.countDown();
        a.join();
        b.join();

        if (installed.get() != 1 || map.size() != 1) {
            throw new AssertionError("Exactly one insertion was expected");
        }
        System.out.println("successful insertions=" + installed.get());

        String winner = map.get(10);
        System.out.println("conditional replace="
                + map.replace(10, winner, "READY"));
        map.put(30, "THIRTY");
        map.put(20, "TWENTY");

        System.out.println("ordered keys=" + map.navigableKeySet());
        System.out.println("floorKey(25)=" + map.floorKey(25));
        System.out.println("ceilingKey(25)=" + map.ceilingKey(25));

        ConcurrentNavigableMap<Integer, String> range =
                map.subMap(10, true, 30, false);
        System.out.println("range insertion="
                + (range.putIfAbsent(15, "MIDDLE") == null));
        System.out.println("map after range insertion=" + map);
        System.out.println("descending keys="
                + map.descendingMap().navigableKeySet());

        System.out.println("remove wrong value=" + map.remove(20, "WRONG"));
        System.out.println("remove matching value=" + map.remove(20, "TWENTY"));
        System.out.println("final map=" + map);
    }
}
```

Compile and run with JDK 17 or newer:

```shell
javac -encoding UTF-8 ConcurrentSortedMapDemo.java
java ConcurrentSortedMapDemo
```

Output:

```text
successful insertions=1
conditional replace=true
ordered keys=[10, 20, 30]
floorKey(25)=20
ceilingKey(25)=30
range insertion=true
map after range insertion={10=READY, 15=MIDDLE, 20=TWENTY, 30=THIRTY}
descending keys=[30, 20, 15, 10]
remove wrong value=false
remove matching value=true
final map={10=READY, 15=MIDDLE, 30=THIRTY}
```

## 5. Why does the example produce that output?

### Latches coordinate the start time

`ready` lets the main thread know both threads are ready. `start` lets them proceed to the key-contending call from the same phase.

This does not force the CPU to run two instructions at the exact same instant and does not determine which thread wins. The guarantee of only one insertion comes from `putIfAbsent`, not from using the latches.

### Counter measures successful insertions

`installed` is an `AtomicInteger` because two threads can update the counter. It counts calls whose result has `previous == null`, rather than inferring from the final map value.

After `join()`, no contending threads are running anymore. At that point, verifying `installed == 1` and `map.size() == 1` happens on stabilized data. Do not use a size check during ongoing modifications to enforce a capacity-limit rule.

### Conditional updates

The main thread reads the winning value and calls `replace(10, winner, "READY")`. During this phase no other thread is modifying the map, so the result is true.

If in a real application another thread changes the value before the replace, the operation can return false. The caller must handle that failure instead of assuming the value just read is still valid.

The last two `remove` calls demonstrate the same principle: if the expected value is wrong, it does not remove; if the value matches, it removes.

### Sorting is independent of insertion order

Even though key 30 was inserted before 20, the key sequence is still `[10, 20, 30]`. Looking up `floorKey(25)` returns 20, and `ceilingKey(25)` returns 30 because of the key ordering relation, not because of the order in which tasks executed.

## 6. Range views still preserve concurrency

In the program:

```java
ConcurrentNavigableMap<Integer, String> range =
        map.subMap(10, true, 30, false);
```

The return type is still `ConcurrentNavigableMap`, so you can continue using `putIfAbsent`, `replace`, and navigation operations on the range. This is the point where range bounding meets the concurrency contract.

`range.putIfAbsent(15, "MIDDLE")` inserts into the original map itself. Key 30 is not added through the range because the upper bound is excluded. The view is live data, not a fixed copy; changes within the range are reflected through both access paths. See [ConcurrentNavigableMap.subMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentNavigableMap.html).

The `headMap/tailMap/descendingMap` views also preserve concurrent access according to the contract. They do not create a separate transaction spanning all operations performed on the range.

## 7. Per-operation safety does not mean safety for every sequence of operations

### Read then update are two separate points in time

The code below still has a bug if an atomic increment step is intended:

```java
// Illustration: map stores Integer and the key already exists.
Integer oldValue = counters.get(key);
counters.put(key, oldValue + 1);
```

Two threads can read the same old value and write the same result. The map structure still works properly, but the application's counting rule is broken.

You need to choose an appropriate update operation or a coordination mechanism that satisfies the entire rule. When using function-taking APIs such as `compute/merge`, you must also read the implementation contract; do not assume the function is always invoked only once under contention.

### Multi-key rules require dedicated design

Two updates to two different keys do not automatically form a transaction. For example, "transfer one unit from key A to B" requires preserving the sum across two mappings; a concurrent map does not automatically combine that sequence into an indivisible step.

Similarly, `if (map.size() < limit) map.put(...)` does not guarantee a hard limit when multiple threads are inserting. You should not use a transient observation as an exclusive update right.

If an external lock is used to protect a rule, every related path must follow that same protocol. `synchronized(map)` in one place does not automatically block other threads calling map APIs without acquiring the same lock.

## 8. Weakly consistent traversal and bulk operations

The iterator of `ConcurrentSkipListMap` is **weakly consistent**. You can traverse while the structure is being updated, but you must not interpret the result as a snapshot of the entire map at a single point in time.

For example, if another thread adds many entries during traversal, the loop may observe part of the changes. Do not rely on the absence of `ConcurrentModificationException` to conclude that the data has stayed still.

Bulk operations such as `putAll` and `clear` are not guaranteed to be atomic like a transaction across the entire map. Entries returned by `ConcurrentSkipListMap` and its views are mapping snapshots and do not support `setValue`. To update, use the appropriate map API. See [traversal, entry, and bulk operation rules](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html).

Copying via `new TreeMap<>(map)` produces a new structure detached from future updates. However, if the source is changing during the copy, do not assume that copy is a consistent snapshot of all keys at the same point in time. If business logic requires that consistency, an appropriate snapshot mechanism is needed.

## 9. Data visibility and internal state of values

`ConcurrentMap` provides a data publication guarantee: actions before a thread places an object as a key or value have a happens-before relationship with actions after another thread accesses or retrieves that object through the map. See [ConcurrentMap: Memory consistency effects](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentMap.html).

This guarantee does not turn a mutable value object into a thread-safe object for all subsequent operations.

For example, if the value is an `ArrayList`, two threads calling `map.get(key).add(...)` are still mutating the same plain list concurrently. The map protects mapping operations; it does not automatically wrap every method of the inner object with a lock.

Common design approaches include immutable values with conditional replacement, or values that have their own appropriate synchronization mechanism. This lesson's example uses immutable `String` to focus on the map contract.

## 10. Choosing a structure by requirements

| Primary need | Option to consider |
| --- | --- |
| Single-threaded data or with a clear external locking protocol | `TreeMap` when ordering is needed |
| Shared across multiple threads, no key ordering or range queries needed | `ConcurrentHashMap` |
| Shared across multiple threads, requiring key-based navigation and ranges | `ConcurrentSkipListMap` |

`ConcurrentHashMap` does not provide key-order navigation operations such as `floorKey/subMap`; see [ConcurrentHashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html). `TreeMap` is ordered but not self-synchronizing; see [TreeMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html).

Do not choose solely by name or an isolated benchmark number. Consider element count, update frequency, range query needs, the comparator, and business consistency requirements. A concurrent ordered map is useful when that ordering itself serves real queries.

## 11. Testing and practice

1. Run the example multiple times, verifying there is always one successful insertion without requiring A or B to win.
2. Change two threads to many threads simultaneously registering key 10; still do not remove the key during the contention phase and verify only one insertion occurs.
3. Have one thread change the value between the read and `replace(expected,...)`; verify the caller handles the false result properly.
4. Add data through `subMap`, verify the original map sees the update and keys outside the range are rejected.
5. Write a traversal loop while another thread updates. Check only the properties guaranteed by the contract; do not hardcode a schedule-dependent stdout sequence.
6. Analyze the rule "limit to at most N keys" or "transfer a quantity between two keys". Explain why per-call safety does not solve the entire rule.

An error-free single run is no substitute for reasoning based on the contract. The contention example tests one specific property; it does not prove every operation sequence in an application is atomic.
