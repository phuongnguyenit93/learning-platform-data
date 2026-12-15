# Evaluating Thread Safety and Concurrent Modification by Implementation

`reversed()` only changes the observation direction of a collection; it does not automatically add locks, synchronization mechanisms, or thread-safety guarantees. When multiple threads access a reverse view and the original collection concurrently, behavior depends on the backing implementation: some implementations use fail-fast iterators, some allow concurrent traversal with weakly consistent iterators, and some create snapshot iterators.

Therefore, you cannot conclude whether a reverse view is safe or unsafe solely from the `List` or `SequencedCollection` type. You must determine the concrete implementation, its iterator/spliterator contract, and how the program synchronizes read/write operations. The Sequenced Collections APIs were standardized in Java 21 via [JEP 431](https://openjdk.org/jeps/431).

## 1. A Reverse View Does Not Create Thread Safety

`SequencedCollection.reversed()` returns a view with reversed encounter order. If the implementation allows modifying the view, changes through the view are written to the original collection. However, the API contract also states that changes to the underlying collection may or may not be visible through the reverse view, depending on the implementation.

```java
List<String> tasks = new ArrayList<>(List.of("compile", "test", "package"));
List<String> reverseView = tasks.reversed();

reverseView.addFirst("deploy"); // Writes to the original collection if the operation is supported.
```

`reversedView` and `tasks` are two access paths tied to the same data. If one thread adds an element to `tasks` while another thread iterates over `reverseView`, the program must still obey the implementation's synchronization rules. Reversing the iteration direction does not turn `ArrayList` into a concurrent collection.

A view is also not always a snapshot. A view can reflect changes through backed operations, while an iterator or spliterator obtained from the view can have its own policy. For example, `CopyOnWriteArrayList` has a reverse view that sees changes to the list, whereas an iterator created from the view retains a snapshot at the time the iterator was created.

## 2. Distinguishing Thread Safety, Fail-Fast, and Concurrent Modification

These three concepts address different concerns:

- **Thread safety**: the implementation specifies how multiple threads can read/write data without breaking collection invariants and ensures the necessary memory effects.
- **Fail-fast**: an iterator or spliterator attempts to detect certain disallowed modifications during traversal and may throw `ConcurrentModificationException` (CME). This is primarily a bug-detection mechanism.
- **Concurrent modification policy**: the contract specifying how an iterator reacts when the collection changes during traversal. Besides fail-fast, there are weakly consistent and snapshot iterators.

A fail-fast iterator does not make a collection thread-safe. Conversely, an iterator not throwing CME also does not by itself prove that all operations on the collection are safe or atomic.

`ConcurrentModificationException` also does not necessarily mean two threads are involved. A single thread can trigger the error itself if it structurally modifies the collection directly while a fail-fast iterator is active. Example:

```java
List<String> tasks = new ArrayList<>(List.of("compile", "test", "package", "deploy"));

for (String task : tasks) {
    if (task.equals("test")) {
        tasks.remove(task); // Can cause a fail-fast iterator to throw CME.
    }
}
```

If conditional removal is needed in a single thread, use an API designed for that operation:

```java
tasks.removeIf("test"::equals);
```

Or use `Iterator.remove()` after calling `next()` if step-by-step control is needed. Do not use `try/catch (ConcurrentModificationException)` to retry or ignore the error as a synchronization mechanism.

## 3. Fail-Fast Iterators: Best-Effort Detection of Structural Modifications

Common collections such as `ArrayList`, `HashMap`, and their views typically provide fail-fast iterators. With `ArrayList`, structural modifications include adding or removing elements or resizing the backing array; merely replacing a value at a position via `set()` is not considered a structural modification under the class's contract.

```java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
List<String> reverseView = values.reversed();

var iterator = reverseView.iterator();
System.out.println(iterator.next()); // C

values.add("D"); // Structural modification through the original collection.

// The next iteration step may throw ConcurrentModificationException.
while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

A reverse view's iterator is based on the list's implementation. If the implementation uses a fail-fast iterator, structural modifications through another access path can be detected. Do not rely on CME always occurring: Java only guarantees fail-fast on a best-effort basis because hard guarantees cannot be given under unsynchronized concurrent modification.

`HashMap` likewise defines structural modification as adding or removing mappings; updating the value of an existing key is not considered a structural modification. Iterators of collection views such as `keySet()`, `values()`, and `entrySet()` are fail-fast under `HashMap`'s contract.

When encountering CME, treat it as a sign of a bug in access coordination or in collection traversal control flow. If multiple threads share a standard collection, guard all related read/write regions with the same lock or switch to an appropriate concurrent collection.

## 4. Synchronized Wrappers: Synchronizing Operations and Locking During Traversal

`Collections.synchronizedList()` and `Collections.synchronizedMap()` create synchronized wrappers around the passed-in collection/map. Method calls through the wrapper synchronize on the wrapper's monitor. To guarantee serial access, all accesses to the backing collection must go through that wrapper.

Iterators, spliterators, and streams still require external locking. Java 21 documentation requires synchronizing on the wrapper itself when traversing, because a traversal consists of multiple consecutive calls and must be protected as a unified region of operations.

Example with the reverse view of a synchronized list:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> synchronizedTasks =
        Collections.synchronizedList(new ArrayList<>(List.of("compile", "test", "package")));

synchronized (synchronizedTasks) {
    for (String task : synchronizedTasks.reversed()) {
        System.out.println(task);
    }
}
```

Lock on `synchronizedTasks`, the wrapper created by `Collections.synchronizedList()`. Do not lock on the reverse view object. Writer threads must also use this same wrapper/monitor; keeping and mutating the underlying list directly outside the wrapper breaks the synchronization guarantee.

### Locking Compound Operations

Synchronizing individual calls does not automatically make a sequence of multiple calls atomic. For example, checking emptiness and then removing an element must reside within the same locked region:

```java
static void removeLastIfPresent(List<String> synchronizedTasks) {
    synchronized (synchronizedTasks) {
        if (!synchronizedTasks.isEmpty()) {
            synchronizedTasks.reversed().removeFirst();
        }
    }
}
```

Without the outer `synchronized`, another thread could modify the list between the `isEmpty()` check and the removal step. The external lock keeps both steps within the same mutually exclusive region.

With a synchronized map, when traversing `keySet()`, `values()`, or `entrySet()`, lock on the map wrapper, not on the collection view:

```java
Map<String, Integer> synchronizedScores =
        Collections.synchronizedMap(new HashMap<>());

var keys = synchronizedScores.keySet();
synchronized (synchronizedScores) {
    for (String key : keys) {
        System.out.println(key);
    }
}
```

The same rule applies to subviews of synchronized sorted/navigable collections: lock on the root wrapper as specified by the API documentation, rather than locking separately on a subview.

## 5. Weakly Consistent Iterators: Allowing Traversal Alongside Updates

Concurrent collections such as `ConcurrentLinkedDeque` and `ConcurrentHashMap` use weakly consistent iterators/spliterators for their documented APIs. These iterators can operate while other threads add or remove elements and do not throw `ConcurrentModificationException` due to those changes. `ConcurrentHashMap` does not implement `SequencedMap`; it is mentioned here to compare traversal policies of concurrent map views.

Weakly consistent does not mean an exact snapshot at a single point in time. The iterator traverses elements existing at creation time per the implementation's contract and may reflect some changes occurring afterward; visibility of changes depends on the implementation. Compound operations such as `size()`, `forEach()`, or `removeIf()` are also not implicitly atomic transactions.

`ConcurrentLinkedDeque` has `descendingIterator()` to traverse from the tail of the deque toward the head. This iterator is documented as weakly consistent:

```java
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.ConcurrentLinkedDeque;

ConcurrentLinkedDeque<String> deque =
        new ConcurrentLinkedDeque<>(List.of("A", "B", "C"));

Iterator<String> descending = deque.descendingIterator();
deque.addFirst("D"); // Modification after creating the iterator.

while (descending.hasNext()) {
    System.out.println(descending.next());
}
```

Do not rely on the example above to assert that `D` will definitely appear or definitely not appear. A weakly consistent iterator allows concurrent traversal without throwing CME, yet does not promise a fixed snapshot containing every change after iterator creation.

For taking/removing an element at either end of the deque, use atomic methods such as `pollFirst()` or `pollLast()` instead of combining `isEmpty()` with `removeFirst()` across two separate steps. `ConcurrentLinkedDeque` does not allow `null` elements, so `pollFirst()` returns `null` when the deque is empty.

## 6. Snapshot Iterators: `CopyOnWriteArrayList`

`CopyOnWriteArrayList` is suitable when read/traversal counts far exceed update counts. Each mutating operation creates a new copy of the backing array. Iterators and spliterators retain the array state at the time of creation, so they are unaffected by subsequent changes and do not throw CME.

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(List.of("An", "Binh"));
List<String> reversed = names.reversed();

var iterator = reversed.iterator();
names.add("Chi");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}

System.out.println(reversed); // [Chi, Binh, An]
```

The iterator was created before adding `Chi`, so it traverses the old snapshot in reverse order: `Binh`, `An`. When reading the view after the update, `reversed` reflects the current list in order `[Chi, Binh, An]` per `CopyOnWriteArrayList`'s contract.

`CopyOnWriteArrayList` iterators do not support `remove()`, `set()`, or `add()`; those operations throw `UnsupportedOperationException`. To update, call methods on the list or reverse view. In exchange, every modification incurs the cost of creating a new array and copying elements, so it is unsuitable for write-heavy workloads or large collections with frequent updates.

## 7. Comparing Traversal Policies by Implementation

| Implementation | Common iterator policy | When collection changes during traversal | Suitable when |
| --- | --- | --- | --- |
| `ArrayList` / `LinkedList` | Fail-fast | Structural changes outside iterator may throw CME; no thread-safety guarantees. | Data is not shared across threads or is protected by an external lock. |
| `HashMap` and its collection views | Fail-fast | Adding/removing mappings outside iterator may throw CME; CME is best-effort only. | Ordinary maps with controlled access. |
| `Collections.synchronizedList()` / `synchronizedMap()` | Iterator does not automatically lock the entire traversal | Must lock root wrapper during traversal; all accesses must go through wrapper. | Serial access using a shared monitor is needed. |
| `ConcurrentLinkedDeque` | Weakly consistent | Can traverse concurrently with updates; does not throw CME on concurrent updates. | Multiple threads need two-ended deque operations. |
| `ConcurrentHashMap` | Weakly consistent on iterators and views | Iterator may reflect state from creation onward; does not throw CME. | Multiple threads read/write a map without needing a single whole-map exclusive lock. |
| `CopyOnWriteArrayList` | Snapshot | Iterator does not see updates after creation and does not throw CME. | Heavy reads/traversals, rare updates. |

Do not generalize the iterator policy of one implementation to all collections sharing the same interface. For instance, two objects both declared as `List` can have completely different traversal policies if one is an `ArrayList` and the other is a `CopyOnWriteArrayList` or a synchronized wrapper.

## 8. Data Snapshots and Limits of Copying

If you need to traverse a stable list without holding a lock for the entire traversal, create a snapshot first:

```java
List<String> snapshot;
synchronized (synchronizedTasks) {
    snapshot = List.copyOf(synchronizedTasks.reversed());
}

for (String task : snapshot) {
    System.out.println(task);
}
```

The lock protects the copy operation so no other thread modifies the collection while creating the snapshot. Once copied, you can iterate the snapshot outside the lock. `List.copyOf()` creates an unmodifiable list and rejects `null` elements; if data may contain `null`, use `new ArrayList<>(...)` inside the same locked region.

Merely calling `new ArrayList<>(reverseView)` or `List.copyOf(reverseView)` without synchronization does not guarantee creating a consistent snapshot when the original collection is being modified concurrently. An independent copy after creation does not mean the copy-creation process itself is atomic.

A snapshot also copies only element references, not deep object copies. If elements are mutable objects and multiple threads modify their contents concurrently, separate synchronization for those objects or an immutable object design is required.

## 9. Rules for Choosing and Handling Concurrent Modification

1. Identify the actual implementation backing the reverse view.
2. Read the documentation of its iterator, spliterator, and stream: fail-fast, weakly consistent, or snapshot.
3. If using an ordinary collection across multiple threads, guard all related operations with the same lock; do not lock only the loop.
4. If using a synchronized wrapper, access backing data solely through the wrapper and lock on the root wrapper when traversing views or executing multi-step operations requiring atomicity.
5. If the workload requires concurrent updates, choose a concurrent collection with appropriate semantics; do not just wrap an ordinary collection and expect weakly consistent iterators.
6. If fixed data is needed for long-running processing, create a snapshot within a synchronized region or use an implementation with snapshot iterators.
7. Do not use CME as a synchronization signal, and do not assume the absence of CME means there is no race condition.

A thread-safe collection also does not automatically make the objects stored inside thread-safe. A collection's memory guarantees mainly govern the relationship between placing a reference into the collection and reading/retrieving that reference; mutable state of objects still requires its own synchronization policy.

## 10. Common Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Assuming `reversed()` automatically makes a collection thread-safe | A reverse view only changes encounter order. | Choose an appropriate implementation and synchronization mechanism. |
| Using CME to detect every concurrent write | Fail-fast is best-effort only. | Synchronize properly; treat CME as a bug-detection signal. |
| Thinking CME is always caused by another thread | A single thread can also modify the collection directly while an iterator is running. | Modify via the iterator or use `removeIf()` appropriately. |
| Iterating a synchronized list without locking | Iterators/spliterators/streams do not automatically hold the lock for the whole traversal. | Lock on the original synchronized wrapper. |
| Locking the reverse view instead of the root wrapper | Other threads synchronize on the wrapper's monitor, not the view's monitor. | Use the same monitor as the wrapper returned by `Collections.synchronizedList()`. |
| Treating a weakly consistent iterator as a snapshot | The iterator may reflect some updates after creation. | Use a snapshot iterator or copy inside a synchronized region if a fixed snapshot is needed. |
| Treating `CopyOnWriteArrayList` as suitable for continuous writes | Every mutation copies the backing array. | Use for read-heavy, write-rare workloads; consider concurrent deque/map for other workloads. |
| Copying a collection while the source is modified concurrently | The copy process may not yield a consistent state. | Synchronize during snapshot creation or use the implementation's snapshot API. |

## 11. Official References

- [Java SE 21 API — `SequencedCollection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html): reverse view contract, write-through behavior, and visibility of changes from the underlying collection.
- [Java SE 21 API — `List`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html): behavior and limitations of `List.reversed()`.
- [Java SE 21 API — `ConcurrentModificationException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ConcurrentModificationException.html): fail-fast, best-effort behavior, and bug-detection purpose.
- [Java SE 21 API — `ArrayList`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayList.html): structural modifications and fail-fast iterators.
- [Java SE 21 API — `Collections`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html): synchronized wrappers and locking requirements when traversing iterators, spliterators, or streams.
- [Java SE 21 API — `CopyOnWriteArrayList`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): snapshot iterators, copy-on-write overhead, and memory consistency.
- [Java SE 21 API — `ConcurrentLinkedDeque`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentLinkedDeque.html): weakly consistent iterators, spliterators, and descending iterators.
- [Java SE 21 API — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent access and weakly consistent collection views.
- [Java SE 21 — `java.util.concurrent` package summary](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html): differences between synchronized and concurrent collections, weak consistency, and memory consistency properties.
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431): sequenced collections API introduced in Java 21.
