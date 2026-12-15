# Fail-Fast and Guarantee Limits Under Concurrent Updates in Java Collections

## 1. Objectives and the Most Important Point

When iterating a `Collection`, a situation can arise where the program alters the collection's structure before traversal finishes. Many iterators in the Java Collections Framework, such as those of `ArrayList` and `HashMap`, are described as **fail-fast**: if they detect an unauthorized modification, they may throw `ConcurrentModificationException` (abbreviated **CME**) to signal that traversal is no longer valid.

**Fail-fast is not a synchronization mechanism and carries no guarantee of detecting every concurrent update.** The `ArrayList` Javadoc specifies that throwing CME is only **best effort**. A correct program **must not depend** on whether CME appears to determine whether data is safe. <https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ArrayList.html>

By the end of this lesson, you will be able to:

1. Explain fail-fast, structural modification, and why CME can occur **even within a single thread**.
2. Distinguish fail-fast from **weakly consistent iteration** in concurrent collections and **snapshot iteration** in `CopyOnWriteArrayList`.
3. Understand limits of visibility, atomicity, synchronization, and the Java Memory Model when multiple threads read/write a collection.
4. Choose appropriate measures: `Iterator.remove()`, `removeIf(...)`, locks protecting traversal, immutable snapshots, or specialized collections.
5. Avoid common mistakes when using `Collections.synchronizedList(...)`, `ConcurrentHashMap`, `stream()`, and `parallelStream()`.
6. Test edge cases without turning CME exceptions into business-logic conditions.

All presented APIs **remain in use in modern Java**. Complete runnable examples use Java 17+ to include `List.of`, `List.copyOf`, and `Stream.toList`; the `Iterator`, CME, `Collections.synchronizedList`, and `java.util.concurrent` mechanisms remain essential knowledge on current JDKs.

## 2. What Is Fail-Fast?

An **Iterator** maintains a traversal position over a collection. For several standard mutable collections, the iterator detects **structural** changes that it did not manage and fails early with `ConcurrentModificationException`.

Examples of structural modification:

- Adding an element via `list.add(...)`.
- Removing an element via `list.remove(...)` or `list.clear()`.
- Adding/removing mappings in a `HashMap` while iterating its `keySet()`/`values()`/`entrySet()` views.

A modification **is not necessarily a structural modification**: for `ArrayList`, replacing a value at an existing index via `list.set(index, element)` does not alter the element count or list structure. Likewise, modifying a field inside an element object does not mean the collection added or removed elements. However, mutating fields can create a **data race** if it occurs across threads without synchronization rules.

The Javadoc uses **structural modification** for changes that can affect iteration. Do not infer that every assignment triggers CME, or that every dangerous modification produces CME.

### 2.1. `ConcurrentModificationException` Does Not Prove Multiple Threads Exist

The exception name contains *Concurrent*, yet "concurrent modification" can be two **interleaved operations in the same thread**: an iterator is created, other code mutates the collection, and then the iterator continues traversing.

Save as `FailFastSingleThreadDemo.java`:

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;

public class FailFastSingleThreadDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(
                List.of("An", "Binh", "Chi"));

        Iterator<String> it = names.iterator();
        System.out.println("first = " + it.next());

        names.add("Dung"); // Structural modification outside the iterator.

        try {
            System.out.println("next = " + it.next());
        } catch (ConcurrentModificationException ex) {
            System.out.println("detected = " +
                    ex.getClass().getSimpleName());
        }

        System.out.println("size = " + names.size());
    }
}
```

Compile and run:

```bash
javac FailFastSingleThreadDemo.java
java FailFastSingleThreadDemo
```

Output on the current JDK `ArrayList` implementation:

```text
first = An
detected = ConcurrentModificationException
size = 4
```

In this example **there is only one thread**. After the iterator reads `An`, the program adds `Dung` directly to `names`. When reading next, the JDK `ArrayList` iterator detects the structural change and throws CME.

**Scope of conclusion:** This is an illustrative program under controlled execution conditions valid for the `ArrayList` implementation; do not use observing CME here to claim that *every* cross-thread update will always throw CME. In a multithreaded environment, observations can also be affected by scheduling and visibility issues.

## 3. Why Is Fail-Fast Only Best Effort?

In some JDK implementations, an iterator tracks an expected structural version; when an operation checks and finds the source version changed, it throws CME. For instance, `ArrayList` has implementation details involving `modCount`/`expectedModCount`.

However, **this is an implementation technique**, not a promise that:

- Every `hasNext()` call checks for modifications.
- Every write thread's changes are immediately visible to a reading thread.
- CME will appear at the exact line causing the modification.
- Every collection uses the same counter, check timing, or fail-fast strategy.
- Absence of CME means the traversed data is accurate or consistent.

Unsynchronized modifications on many collections lack proper *happens-before* edges between threads. The Java Memory Model does not force one thread to immediately observe every update from another thread without synchronization. Thus, detecting discrepancies is strictly best effort. Moreover, even if all operations are visible, an implementation may not check at every point.

> **Design rule:** CME only helps surface programming bugs. It is not a transaction rollback, memory fence, mutex, data integrity verifier, or reliable retry mechanism.

Catching `ConcurrentModificationException` and restarting the iterator is also **insufficient** without removing the root cause: the collection can continue changing between retries; the program may read inconsistent data or loop indefinitely. If business logic needs snapshots or controlled operation ordering, choose a design with an explicit contract.

### 3.1. Do Not Confuse `ConcurrentModificationException` with `IllegalStateException`

`Iterator.remove()` can throw `IllegalStateException` if called before `next()` or called twice in a row after a single `next()`. That is an **Iterator usage state** error.

`ConcurrentModificationException` generally relates to the iterator detecting an improper source modification. The two exceptions have different causes and fixes; do not write a broad `catch (RuntimeException)` to mask them.

## 4. Safe Modification While Iterating: `Iterator.remove()`

For an iterator that supports removal, **the iterator itself** can remove the element it just returned via `Iterator.remove()`. This is an **optional operation**: some iterators disallow removal and throw `UnsupportedOperationException`.

Save `IteratorRemoveSafeDemo.java`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

public class IteratorRemoveSafeDemo {
    public static void main(String[] args) {
        List<String> tags = new ArrayList<>(
                List.of("keep", "drop-A", "keep2", "drop-B"));

        Iterator<String> it = tags.iterator();
        while (it.hasNext()) {
            String tag = it.next();
            if (tag.startsWith("drop-")) {
                it.remove();
            }
        }
        System.out.println("after iterator = " + tags);

        tags.removeIf("keep2"::equals);
        System.out.println("after removeIf = " + tags);
    }
}
```

```bash
javac IteratorRemoveSafeDemo.java
java IteratorRemoveSafeDemo
```

```text
after iterator = [keep, keep2]
after removeIf = [keep]
```

Explanation:

1. `it.next()` identifies the current element.
2. `it.remove()` instructs the iterator to remove the element just returned and update traversal state accordingly per its contract.
3. `tags.removeIf(...)` is a collection-level API (since Java 8), clearer when the goal is simply removing all elements matching a condition and the source supports editing.

**Scope of safety:** these are valid operations when no other writer interferes improperly. They **do not turn an `ArrayList` into a concurrent collection**. If other threads can mutate the same list, synchronization or proper ownership design is still required.

### 4.1. Common Mistake in `for-each`

`for (T x : list)` uses the collection's iterator in many cases. Consequently, removing directly from the list inside the loop body can invalidate the iterator:

```java
// WRONG PATTERN: do not execute this in an application.
// for (String tag : tags) {
//     if (tag.startsWith("drop-")) {
//         tags.remove(tag); // Modifies list outside the active iterator.
//     }
// }
```

*The snippet above is commented-out pseudocode illustrating an error, not a complete example.* Use `removeIf(...)`, `Iterator.remove()` (when supported), or build a new list via `stream().filter(...)`. Whether removal happens to trigger CME in a specific run is not the criterion for judging code correctness.

### 4.2. `ListIterator.add()` and `set()`

`ListIterator` extends `Iterator` to support (when the list permits) `add`, `set`, and bidirectional traversal. When adding an element at the current traversal position of a mutable list, use `ListIterator.add()` itself rather than `list.add()` outside. Even then, this remains an operation on a non-thread-safe collection.

## 5. Element Modification vs. Structural Modification

Save `NonStructuralChangeDemo.java`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

public class NonStructuralChangeDemo {
    public static void main(String[] args) {
        List<String> values = new ArrayList<>(
                List.of("A", "B", "C"));

        Iterator<String> it = values.iterator();
        values.set(1, "B2");

        List<String> seen = new ArrayList<>();
        it.forEachRemaining(seen::add);

        System.out.println("seen = " + seen);
        System.out.println("values = " + values);
    }
}
```

```bash
javac NonStructuralChangeDemo.java
java NonStructuralChangeDemo
```

```text
seen = [A, B2, C]
values = [A, B2, C]
```

For `ArrayList`, `set` replaces an element at an existing index without changing the list size, so it is not considered a structural modification. This is a sequential program with deterministic behavior.

**Do not infer that "`set` is safe across two threads".** If thread A reads objects in the list while thread B calls `set` or mutates an object's mutable field without synchronization, the program can still suffer data races, observe inconsistent old/new values, or violate application invariants. CME does not detect all such cases.

Similarly, for a `Map`, updating the value associated with an existing key and adding/removing a mapping are two different structural cases. Exact fail-fast details must follow the implementation's documentation rather than assuming all `put` calls behave identically.

## 6. Three Traversal Models to Distinguish

| Traversal Type | Typical Sources | When Source Changes During Traversal | Guaranteed to Be a Snapshot? |
| --- | --- | --- | --- |
| **Fail-fast** | `ArrayList`, `HashMap` (view iterators), `LinkedList` | May throw CME on a best-effort basis if unauthorized mutation occurs | **No** |
| **Weakly consistent** | `ConcurrentHashMap`, `ConcurrentLinkedQueue` | Allows traversal to proceed during updates; may reflect **some** updates | **No** |
| **Snapshot iterator** | `CopyOnWriteArrayList` | Iterator sees a snapshot of the array at iterator creation time; later updates do not alter the reference elements being traversed | **Yes, structural/reference snapshot**, not deep copy |

Do not lump all thread-safe collections into one traversal model. For example:

- `Collections.synchronizedList(new ArrayList<>())` is a **synchronized wrapper**, yet traversal still requires manual locking on the wrapper.
- `ConcurrentHashMap` allows concurrent reads/writes with weakly consistent iteration; it does not give iterators an atomic snapshot of the whole map.
- `CopyOnWriteArrayList` fits when reads/traversals vastly outnumber updates. Each update copies the internal array, so write and memory overhead can be high.
- `List.of(...)` creates a collection that disallows structural modification through its API; this is not the same concept as an unmodifiable "view" whose original source can still be mutated.

All of these APIs are current. Choose based on **data observation requirements** and read/write ratios, not merely on whether they throw CME.

## 7. `ConcurrentHashMap`: Weakly Consistent, Not Fail-Fast

`ConcurrentHashMap<K,V>` is a map designed for concurrent access. Iterators, Spliterators, and Enumerations of views such as `keySet()`/`entrySet()` do not throw `ConcurrentModificationException` on valid map updates. They are **weakly consistent**: they may observe some updates occurring during traversal, but do not promise that every new entry will appear or that the iterator represents the entire map state at a single point in time.

Several limits to remember:

1. **Do not assume a snapshot:** the iterator is not a consistent snapshot of the whole map.
2. **Do not assume order:** `ConcurrentHashMap` does not guarantee key encounter order.
3. **Do not drive the same iterator from multiple threads:** an iterator itself is designed for one thread at a time.
4. **Aggregate operations like `size()`, `isEmpty()`, `containsValue()`** are most useful for observation when no concurrent changes are happening; do not use `size` during heavy writes for transactional checks.
5. **No null keys / null values:** if business data is missing, choose another representation instead of passing null.

The following example performs an update after creating the iterator; we **do not print the iterator's contents** because traversal results can vary by timing or implementation. Save `ConcurrentMapTraversalDemo.java`:

```java
import java.util.Iterator;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.IntStream;

public class ConcurrentMapTraversalDemo {
    public static void main(String[] args) {
        ConcurrentHashMap<String, Integer> map =
                new ConcurrentHashMap<>();
        map.put("alpha", 1);

        Iterator<String> keys = map.keySet().iterator();
        map.put("beta", 2);

        while (keys.hasNext()) {
            keys.next();
        }
        System.out.println("weak iterator completed");
        System.out.println("final map = " + new TreeMap<>(map));

        ConcurrentHashMap<String, Integer> counts =
                new ConcurrentHashMap<>();
        IntStream.range(0, 1000).parallel().forEach(i ->
                counts.merge("hits", 1, Integer::sum));
        System.out.println("hits = " + counts.get("hits"));
    }
}
```

```bash
javac ConcurrentMapTraversalDemo.java
java ConcurrentMapTraversalDemo
```

```text
weak iterator completed
final map = {alpha=1, beta=2}
hits = 1000
```

- The first part illustrates that the iterator can complete traversal even as the map is updated. **You cannot deduce** from stdout whether the iterator observed `beta`.
- `new TreeMap<>(map)` is run after the program finishes updating, so keys print in deterministic order; if another writer were running concurrently, a single copy still would not form an atomic snapshot of the entire `ConcurrentHashMap`.
- `merge("hits", 1, Integer::sum)` is a per-key atomic update supported by `ConcurrentHashMap`, so 1,000 parallel updates yield a total of `1000` after the pipeline completes.

**Note on linearizability:** Per-key update/lookup contracts do not imply that a multi-entry scan sees all keys at the exact same instant. If business logic needs a transactionally consistent report, you need an appropriate snapshot/lock/versioning mechanism or database transactions.

### 7.1. `ConcurrentLinkedQueue` and Visibility of New Elements

`ConcurrentLinkedQueue` also has a weakly consistent iterator, often suitable for non-blocking queues. It does not provide a fixed snapshot for global data analysis; the iterator may or may not see elements added during traversal. If elements must be consumed per queue protocol, use `poll`/`offer` and proper handoff mechanisms instead of relying on an iterator loop as a transaction.

## 8. `CopyOnWriteArrayList`: Snapshot Iterator, Yet Not "Frozen Objects"

`CopyOnWriteArrayList` maintains an internal array using a copy-on-write strategy. When an iterator is created, it attaches to a snapshot of the array **at creation time**. Subsequent list changes do not alter the set of references the old iterator traverses.

Save `CopyOnWriteSnapshotDemo.java`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public class CopyOnWriteSnapshotDemo {
    public static void main(String[] args) {
        CopyOnWriteArrayList<String> list =
                new CopyOnWriteArrayList<>(
                        List.of("A", "B"));

        Iterator<String> snapshot = list.iterator();
        list.add("C");
        list.remove("A");

        List<String> oldView = new ArrayList<>();
        snapshot.forEachRemaining(oldView::add);

        System.out.println("snapshot = " + oldView);
        System.out.println("current = " + list);

        try {
            snapshot.remove();
        } catch (UnsupportedOperationException ex) {
            System.out.println("iterator remove unsupported");
        }
    }
}
```

```bash
javac CopyOnWriteSnapshotDemo.java
java CopyOnWriteSnapshotDemo
```

```text
snapshot = [A, B]
current = [B, C]
iterator remove unsupported
```

What this example demonstrates:

- The old iterator sees `A`, `B` even though the current list is already `B`, `C`.
- The `CopyOnWriteArrayList` iterator **does not support `remove`, `set`, or `add`** via the iterator/listIterator itself.
- Changes are stored into a new backing array of references, without deep-copying individual objects. If an element is a mutable `Account` and another thread modifies an Account field, the snapshot iterator can observe that object's new state. "Snapshot" here means a **structural/reference snapshot**, not a deep, immutable snapshot of the entire object graph.

Copy-on-write cost is typically acceptable when **reads are frequent and writes are rare** (such as listener lists or infrequently changing config). If writes are frequent or the list is very large, copy costs grow; consider an appropriate concurrent collection or another storage model.

## 9. `Collections.synchronizedList`: Locking Is Still Needed During Iteration

`Collections.synchronizedList(...)` returns a wrapper that synchronizes individual operations. However, **iterating through an entire iterator is not a single operation**: between `hasNext` and `next` calls, another thread can modify the list unless the entire traversal sequence is protected with the same lock.

Oracle's documentation requires **manually synchronizing on the wrapper itself** when traversing via `Iterator`, `Spliterator`, or `Stream`. All threads must also access the underlying collection exclusively through the wrapper or the same lock mechanism. <https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html>

Save `SynchronizedTraversalDemo.java`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CountDownLatch;

public class SynchronizedTraversalDemo {
    public static void main(String[] args)
            throws InterruptedException {
        List<Integer> shared = Collections.synchronizedList(
                new ArrayList<>(List.of(1, 2, 3)));
        CountDownLatch startWrite = new CountDownLatch(1);

        Thread writer = new Thread(() -> {
            try {
                startWrite.await();
                shared.add(4); // Uses wrapper, respects the lock.
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });
        writer.start();

        List<Integer> observed = new ArrayList<>();
        synchronized (shared) {
            Iterator<Integer> it = shared.iterator();
            startWrite.countDown();
            while (it.hasNext()) {
                observed.add(it.next());
            }
        }

        writer.join();
        System.out.println("observed = " + observed);
        System.out.println("after = " + shared);
    }
}
```

```bash
javac SynchronizedTraversalDemo.java
java SynchronizedTraversalDemo
```

```text
observed = [1, 2, 3]
after = [1, 2, 3, 4]
```

Timing-independent explanation:

1. `main` holds the monitor of `shared` for the **entire duration the iterator runs**.
2. `startWrite.countDown()` releases the waiting writer thread, yet `shared.add(4)` must acquire the synchronized wrapper's monitor. It cannot perform the update until `main` exits the `synchronized(shared)` block.
3. `writer.join()` ensures the writer thread has finished before printing `after`.

Result: the loop sees the three initial elements; the write only completes after the lock is released. If writers bypass the wrapper and call the underlying collection directly, e.g., `backing.add(...)`, the wrapper's lock guarantee is broken.

**Do not confuse:** synchronizing during traversal does not permit code inside the lock block to arbitrarily modify the list structure via `shared.add(...)` outside the iterator and still expect valid traversal. Mutual exclusion handles **contention between threads**; the rule against invalidating an iterator must still be obeyed within each thread.

### 9.1. With `Collections.synchronizedMap` and Views

For a `Map` wrapped by `Collections.synchronizedMap(rawMap)`, when iterating `map.keySet()`/`entrySet()`, lock on the **`map` wrapper**, not on the `keySet()` view alone. For example:

```java
Map<String, Integer> map =
        Collections.synchronizedMap(new HashMap<>());
Set<String> keys = map.keySet();
synchronized (map) {
    for (String key : keys) {
        // Access mappings under the same map monitor.
    }
}
```

*This is an illustrative snippet requiring imports for `Map`, `HashMap`, `Set`, and `Collections` when placed in a program. Concurrent modifications must consistently use the same wrapper/lock.*

For sorted/navigable views or submaps, locking rules must also follow the root wrapper as directed by the Javadoc. Never assume `synchronized(view)` fully protects the underlying map.

## 10. True Snapshots vs. Unmodifiable Views

When you need to process a dataset **stable at sampling time**, you can create a **private copy** while holding the required lock (if the source is shared) and then traverse the copy without holding the lock for long.

For a `List` used sequentially:

- `Collections.unmodifiableList(backing)` is only a **view disallowing modification through the view**. If someone modifies `backing`, contents observed through the view can change.
- `List.copyOf(backing)` (since Java 10) creates a contractually unmodifiable list whose structure is not affected by later edits to `backing`. The API may reuse an instance if the source is already a suitable unmodifiable list.
- `List.of(...)` (Java 9+) is an unmodifiable collection that rejects `null` elements and disallows adding/removing via its API.
- The options above only copy or hold **element references**; they do not deep-copy mutable objects.

Save `UnmodifiableVsSnapshotDemo.java`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class UnmodifiableVsSnapshotDemo {
    public static void main(String[] args) {
        List<String> backing = new ArrayList<>(
                List.of("one", "two"));

        List<String> view =
                Collections.unmodifiableList(backing);
        List<String> copy = List.copyOf(backing);

        backing.add("three");

        System.out.println("view = " + view);
        System.out.println("copy = " + copy);

        try {
            copy.add("four");
        } catch (UnsupportedOperationException ex) {
            System.out.println("copy cannot be modified");
        }
    }
}
```

```bash
javac UnmodifiableVsSnapshotDemo.java
java UnmodifiableVsSnapshotDemo
```

```text
view = [one, two, three]
copy = [one, two]
copy cannot be modified
```

**Crucial for concurrent updates:** calling `List.copyOf(sharedArrayList)` while another thread modifies `sharedArrayList` **does not automatically become a safe snapshot operation**. The input must still be read under proper synchronization rules, or a structure with its own snapshot/transaction contract must be used.

If the source is `Collections.synchronizedList(...)` and the goal is creating a structural snapshot, you can do:

```java
List<String> snapshot;
synchronized (shared) {
    snapshot = List.copyOf(shared);
}
// Traverse snapshot after releasing the lock.
```

*The snippet above is illustrative: `shared` must be a synchronized list declared externally. All writers must obey the same lock; mutable elements inside are not deep-copied.*

## 11. Streams, Spliterators, and Concurrent Updates

`Collection.stream()` and `parallelStream()` rely on a traversal source, typically a `Spliterator`. For sources that do not support concurrent modification, operations in the pipeline must be **non-interfering**: do not modify the source currently being traversed.

Risky example:

```java
// Flawed design: modifying the source from the pipeline itself.
// List<Integer> values = new ArrayList<>(List.of(1, 2, 3));
// values.stream().forEach(x -> values.add(x + 10));
```

*The commented lines merely illustrate a bug, not code to run.* Depending on implementation and timing, the program may throw CME or behave unexpectedly. Do not try to fix it by switching `stream()` to `parallelStream()`; parallel adds complexity from interleaving across branches.

In real code, if the goal is **producing another result** from the original data, use `map`/`filter`/`collect` or `Stream.toList()`, rather than mutating the source inside the pipeline.

Save `SafeStreamSnapshotDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class SafeStreamSnapshotDemo {
    public static void main(String[] args) {
        List<Integer> original = new ArrayList<>(
                List.of(1, 2, 3, 4, 5));

        List<Integer> snapshot = List.copyOf(original);
        List<Integer> evenSquares = snapshot.parallelStream()
                .filter(n -> n % 2 == 0)
                .map(n -> n * n)
                .sorted()
                .toList();

        original.add(6);

        System.out.println("evenSquares = " + evenSquares);
        System.out.println("original = " + original);
        System.out.println("snapshot = " + snapshot);
    }
}
```

```bash
javac SafeStreamSnapshotDemo.java
java SafeStreamSnapshotDemo
```

```text
evenSquares = [4, 16]
original = [1, 2, 3, 4, 5, 6]
snapshot = [1, 2, 3, 4, 5]
```

In this example, no thread concurrently writes to `original` while creating the snapshot. `parallelStream` only reads an unmodifiable source, lambdas are stateless/non-interfering, and the result is explicitly `sorted()`. `Stream.toList()` was added in Java 16 and returns an unmodifiable list. If the target requires running on **Java 8**, use `collect(Collectors.toList())` and verify the resulting list contract as needed.

### 11.1. `parallelStream().forEach(sharedList::add)` Is a Different Bug from CME

A separate error is updating a **shared result** using an `ArrayList` across parallel tasks:

```java
// Wrong: multiple workers add to the same non-thread-safe ArrayList.
// List<Integer> result = new ArrayList<>();
// numbers.parallelStream().forEach(result::add);
```

This is a **data race on the result**, not merely a source fail-fast issue. Elements can be lost or invariants broken. Replace with `collect(Collectors.toList())`, allowing the library to manage intermediate containers. When concurrent aggregation is needed, choose a collector or concurrent data structure with an appropriate contract.

### 11.2. `Spliterator.CONCURRENT` Does Not Make Every Operation Safe

A `Spliterator` with the `CONCURRENT` characteristic describes a **data source** that permits concurrent updates according to its published policy. It does not guarantee that a Spliterator object is safe if two threads concurrently call `tryAdvance` on that same object, nor does it turn the entire computation into a transaction. With `Spliterator.IMMUTABLE`, the source cannot be structurally modified during traversal; the two flags mean different things.

## 12. Atomicity and Visibility: What CME Cannot Solve

To design multithreaded access properly, separate these concepts:

| Property | Question | Example |
| --- | --- | --- |
| **Thread safety** | Does the data structure maintain its invariants when multiple threads perform valid operations? | `ConcurrentHashMap.put`, `CopyOnWriteArrayList.add` |
| **Atomicity** | Is a multi-step operation treated as un-interleaved per contract? | `ConcurrentHashMap.merge` for a single key |
| **Visibility** | Do reading threads observe published updates under synchronization rules? | `synchronized` locks or appropriate happens-before relationships |
| **Snapshot consistency** | Do multiple elements/keys in a single read pass belong to the same logical point in time? | Snapshot/transaction/lock protecting the entire read pass |
| **Fail-fast detection** | Does it report suspected improper source structural modification? | Best-effort CME of `ArrayList` iterator |

These rows do not substitute for one another. Having a thread-safe `ConcurrentHashMap` does not mean querying `size()` and then traversing the whole map is **one atomic transaction**. Having a `Collections.synchronizedList` does not mean every `if (!contains) add` combination is atomic unless the lock is held across **both** the check and the update.

Faulty pattern example:

```java
// Two separate operations can be interleaved:
// if (!map.containsKey(key)) {
//     map.put(key, value);
// }
```

When multiple threads run the snippet above, both may see the key absent and both attempt to write. On `ConcurrentMap`, use `putIfAbsent` or `computeIfAbsent` per API contract. On ordinary maps, wrap both check and update with a single lock or switch to an appropriate structure.

Do not treat adding `volatile` to a `List` reference as a way to make internal structural changes thread-safe. `volatile` on the reference does not protect `add/remove` operations or create snapshots of elements.

## 13. Updating Concurrent Counts Properly: `merge` and `LongAdder`

`ConcurrentHashMap.merge(key, value, remappingFunction)` supports atomic per-key updates. Under high update contention, a `LongAdder` per key can reduce counter contention. Once **all tasks have finished**, `LongAdder.sum()` returns the accumulated total; if threads are still incrementing, `sum()` is not an atomic snapshot of all concurrent increments.

Save `ConcurrentCounterDemo.java`:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;
import java.util.stream.IntStream;

public class ConcurrentCounterDemo {
    public static void main(String[] args) {
        ConcurrentHashMap<String, LongAdder> counters =
                new ConcurrentHashMap<>();

        IntStream.range(0, 3_000).parallel().forEach(i ->
                counters.computeIfAbsent("ok",
                        key -> new LongAdder()).increment());

        System.out.println("ok = " +
                counters.get("ok").sum());
        System.out.println("keys = " + counters.size());
    }
}
```

```bash
javac ConcurrentCounterDemo.java
java ConcurrentCounterDemo
```

```text
ok = 3000
keys = 1
```

In this example, `computeIfAbsent` is safe when multiple threads simultaneously need to create a counter for the key `ok`; each task then increments the `LongAdder`. `parallel().forEach(...)` is a terminal operation, so when the call returns, all actions of that pipeline have completed. Calling `sum()` at that point yields the exact value 3,000 in the example.

**Do not use this pattern as an excuse for arbitrary side effects in Streams:** the update here uses an explicit concurrent/atomic design and the problem requires updating shared state. For simply aggregating numbers from data, `mapToInt(...).sum()` or a standard collector is still usually simpler and easier to review.

## 14. No CME Does Not Mean Ordered or Business-Correct

Three misleading scenarios:

1. **A weakly consistent iterator finishes:** no exception occurred, yet the entry count or values read may be unsuitable for a report requiring consistency.
2. **A snapshot iterator finishes:** it read the structure at iterator creation time, so it can **miss** new updates that business logic expects to display immediately.
3. **An `ArrayList` iterator does not throw CME:** this also does not prove no other thread interfered; it only proves that the specific run did not detect a modification under observed conditions.

If you need to read "all orders completed at time T", you must explicitly define T and the snapshot/transaction mechanism. If you need to consume continuously arriving work, use a queue/protocol designed for concurrent processing. Merely swapping `ArrayList` for `CopyOnWriteArrayList` or `ConcurrentHashMap` cannot automatically satisfy all business requirements.

### 14.1. An "Unmodifiable" Dataset Is Not Necessarily Deeply Immutable

`List.of(accountA, accountB)` prevents adding/removing elements through the list, yet `accountA.setBalance(...)` (if the object is mutable) can still mutate the object that threads read through the list. An unmodifiable list does not turn every element inside into an immutable object; proper value object design, safe publication, or synchronization is still needed.

## 15. Choosing a Strategy by Requirement

| Situation | Suggestion | Rationale / Limits |
| --- | --- | --- |
| Conditional traversal/removal in a single thread | `Iterator.remove()` or `removeIf(...)` | Modifications follow valid API; does not make source thread-safe |
| Reads/writes share a monitor, consistent iteration needed | `Collections.synchronizedList` + `synchronized(wrapper)` for the entire traversal | All access paths must obey the same lock; may block writers |
| Multiple threads updating/querying a map | `ConcurrentHashMap` | Atomic for many per-key operations; weakly consistent iterators |
| Mostly-read list, very rare updates | `CopyOnWriteArrayList` | Structural snapshot iterator; writes incur copy overhead |
| Processing a fixed set of elements | Safely created snapshot (e.g., `List.copyOf` under lock) | Shallow snapshot only; creating the snapshot itself must be safe |
| Needing a new result from unchanged data | `stream().filter(...).toList()` / collector | Separates source and result; do not mutate source in pipeline |
| Needing aggregation at a transactional point in time | Dedicated snapshot/transaction/locking | Normal concurrent iterators do not guarantee multi-key snapshots |
| Multiple tasks incrementing a counter on the same key | `ConcurrentHashMap.merge` or `LongAdder` | Use proper atomic APIs; `sum()` while writers are running is not a snapshot |

To make the right choice, answer two questions: **"Can the source change while being read?"** and **"What level of consistency does each read pass require?"** If the second answer is "must see all updates as of a single point in time", a weakly consistent iterator is unsuitable, even though it never throws CME.

## 16. Proper Testing: Do Not Wait for CME to Confirm Safety

### 16.1. Sequential Tests for API Violations

The `ArrayList` case is easy to test on a single thread like `FailFastSingleThreadDemo`: create an iterator, structurally modify outside the iterator, then call `next()`. This tests understanding of typical implementation behavior. However, **never** write a unit test concluding "the code is safe" just because a single run did not throw an exception.

### 16.2. Concurrency Tests with Explicit Observation Constraints

Test application **invariants**: no lost data, no duplicate processing, no wrong counts, locking/snapshot requirements met. Use `CountDownLatch`, `ExecutorService`, `Future`, or proper coordination mechanisms to enforce controlled schedules rather than relying on `Thread.sleep(...)` hoping two threads collide.

For example, `SynchronizedTraversalDemo` uses `CountDownLatch` to ensure the writer attempts to update only after the reader thread already holds the monitor, making stdout deterministic. The `ConcurrentCounterDemo` test ensures tasks complete before checking the total.

Stress tests and race detectors can uncover bugs, yet **they do not prove every schedule is correct**. Reading the collection type's contract alongside the Java Memory Model remains mandatory in concurrent design.

### 16.3. Do Not Test CME Count or Timing

Do not write logic like:

```java
// Incorrect design:
// try {
//     process(list.iterator());
// } catch (ConcurrentModificationException ex) {
//     // Assumes a writer was just detected, and retries forever.
// }
```

*This is a bug-illustrating snippet, not a runnable program.* Because there is no guarantee CME appears for every change, using the exception as a synchronization/retry signal is wrong. If retries due to version changes are needed, use explicit versioning/locking/transactions or an optimistic concurrency protocol with atomic checks and bounded retry rules.

## 17. Practice Exercises

**Exercise 1 — Structural modification:** An `ArrayList` has `[A, B, C]`; create an iterator and call `list.set(1, "B2")`. Does the operation modify structure? Why does the outcome differ from `list.add("D")`?

**Exercise 2 — Choosing the right API:** You need to remove elements whose names start with `temp-` from an `ArrayList` used only in one thread. Write solutions using `removeIf` and `Iterator.remove`.

**Exercise 3 — Multiple threads accessing a Map:** Multiple threads count events by key; why is `ConcurrentHashMap.merge(key, 1, Integer::sum)` more suitable than `HashMap.put(key, map.getOrDefault(key, 0) + 1)`?

**Exercise 4 — Snapshot or live updates:** A screen needs to list all listeners present when an event broadcast starts. Why might `CopyOnWriteArrayList` be suitable? If a new listener is added during the broadcast, does it appear in the previously created iterator?

**Exercise 5 — Guarantee limits:** If a `ConcurrentHashMap` iterator does not throw CME while a writer updates, can you use the traversal result to report an exact point-in-time total amount? Explain.

Hands-on solutions for exercises 2–3, save `FailFastPractice.java`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.IntStream;

public class FailFastPractice {
    public static void main(String[] args) {
        List<String> first = new ArrayList<>(
                List.of("temp-a", "keep", "temp-b", "done"));
        first.removeIf(name -> name.startsWith("temp-"));

        List<String> second = new ArrayList<>(
                List.of("temp-a", "keep", "temp-b", "done"));
        Iterator<String> it = second.iterator();
        while (it.hasNext()) {
            if (it.next().startsWith("temp-")) {
                it.remove();
            }
        }

        ConcurrentHashMap<String, Integer> eventCount =
                new ConcurrentHashMap<>();
        IntStream.range(0, 200).parallel().forEach(i ->
                eventCount.merge("login", 1, Integer::sum));

        System.out.println("removeIf = " + first);
        System.out.println("iteratorRemove = " + second);
        System.out.println("login = " + eventCount.get("login"));
    }
}
```

```bash
javac FailFastPractice.java
java FailFastPractice
```

```text
removeIf = [keep, done]
iteratorRemove = [keep, done]
login = 200
```

Answers: Exercise 1: `set` replaces an element at an existing index and does not change the structure of `ArrayList`; `add` adds an element and modifies structure. Exercise 4: the snapshot iterator of `CopyOnWriteArrayList` does not see elements added after iterator creation time. Exercise 5: no; weakly consistent traversal is not an atomic multi-entry snapshot.

## 18. Collection Code Review Checklist

- Am I modifying the structure of `ArrayList`/`HashMap` while an iterator/stream is still traversing it?
- Are changes performed via a valid iterator, `removeIf`, or another contract-compliant API?
- Are multiple threads reading/writing the same collection? If so, where do synchronization and ownership live?
- Am I using `ConcurrentModificationException` as a synchronization guarantee, safety check, or retry trigger?
- Am I confusing element updates with structural modifications, or confusing "no CME" with "no data race"?
- Is `Collections.synchronizedList` locked across the **entire iterator traversal**, and do all writers obey the same wrapper?
- Does `ConcurrentHashMap` fit per-key visibility requirements without requiring a full-map snapshot?
- Does `CopyOnWriteArrayList` match the read/write ratio, and do I understand the snapshot is shallow?
- If creating `List.copyOf`/snapshots from an actively updated source, have I protected **the copy creation step**?
- Do Stream/parallelStream operations avoid side effects that cause interference or shared mutable state?
- Do tests verify invariants, completion/visibility/atomicity instead of merely expecting CME?
- Does reporting data genuinely require transactions or stronger consistency than iterator contracts provide?

## 19. Current Oracle API Documentation

- Java SE 26 — `ArrayList`, best-effort fail-fast: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ArrayList.html
- Java SE 26 — `ConcurrentModificationException`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ConcurrentModificationException.html
- Java SE 26 — `Iterator`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Iterator.html
- Java SE 26 — `Collection`, synchronization policy decided by implementation: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collection.html
- Java SE 26 — `Collections.synchronizedList` / `synchronizedMap`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html
- Java SE 26 — `ConcurrentHashMap`, weakly consistent iteration: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html
- Java SE 26 — `CopyOnWriteArrayList`, snapshot iterator: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html
- Java SE 26 — `java.util.concurrent`, memory consistency and concurrent collections: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/package-summary.html
- Java SE 26 — `java.util.stream`, non-interference with source: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html

**Remember:** fail-fast is a **best-effort bug warning**, not a synchronization guarantee. Under concurrent updates, determine the required consistency level and choose the right collection/lock/snapshot/transaction. Weakly consistent iterators allow traversal during updates without providing an atomic snapshot; snapshot iterators preserve old structure without deep-copying. Correctness comes from contracts and design, not from whether a single run happens to throw `ConcurrentModificationException`.
