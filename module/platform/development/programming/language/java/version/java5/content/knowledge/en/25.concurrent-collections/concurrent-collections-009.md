# CopyOnWriteArraySet for Rarely Modified Sets

`CopyOnWriteArraySet<E>` is a thread-safe `Set` implementation suited when **reads and traversals of the set vastly outnumber additions or removals**. This structure is based on the copy-on-write principle: modifying operations create a new backing array, while readers and iterators continue using a stable snapshot.

That characteristic enables traversing the set without external locking and without being affected by concurrent structural modifications. In return, every write incurs search and array-copying costs, so this class is best suited for small, rarely modified sets such as lists of listeners, subscribers, or event-receiving components.

This lesson belongs to the **Concurrent Collections** chapter of the `JAVA_VERSION_JAVA5` module. `CopyOnWriteArraySet` was introduced in Java 5 and remains valuable in modern Java for read-dominated workloads. The content focuses on snapshot iteration, update costs, concurrency guarantees, and how to choose alternative structures when the set is large or writes are frequent.

## 1. What Problem Does `CopyOnWriteArraySet` Solve?

A regular `HashSet` does not support multiple threads reading and writing concurrently without proper synchronization. If a shared lock is used, a traversing thread may have to hold the lock for the entire loop, slowing down threads that add or remove elements.

`CopyOnWriteArraySet` takes a different organizational approach:

1. Read operations observe the current backing array.
2. An iterator holds a snapshot of the array at the time the iterator was created.
3. When adding or removing, the write operation creates a new array containing the updated state.
4. Existing iterators continue traversing the old snapshot; new iterators observe the new snapshot.

As a result, traversal requires no locking and does not throw `ConcurrentModificationException` due to concurrent updates. In exchange, updates have a higher cost compared to regular sets.

## 2. Creation and Basic Usage

Create an empty set:

```java
import java.util.Set;
import java.util.concurrent.CopyOnWriteArraySet;

Set<String> features = new CopyOnWriteArraySet<>();

features.add("search");
features.add("report");
features.add("export");

System.out.println(features.contains("report")); // true
System.out.println(features.size());              // 3
```

Can be created from an initial collection:

```java
List<String> initial = List.of("search", "report", "search");
CopyOnWriteArraySet<String> features =
    new CopyOnWriteArraySet<>(initial);
```

`Set` eliminates duplicate elements according to `equals` rules. If the input collection contains multiple equal elements, the resulting set retains only one element per value by equality.

Familiar operations:

| Method | Meaning |
| --- | --- |
| `add(e)` | Adds if no element equal to `e` exists; returns `true` if the set changed |
| `remove(o)` | Removes an element equal to `o` if present |
| `contains(o)` | Checks whether an element exists |
| `size()` | Returns the current number of elements |
| `isEmpty()` | Checks whether the set is empty |
| `clear()` | Removes all elements |
| `iterator()` | Returns a snapshot iterator |
| `addAll(c)` | Adds elements from the collection that are not already present |

The API has the shape of a regular `Set`; the key differences lie in update cost and iterator semantics.

## 3. Copy-on-Write: Reads Snapshot, Writes Create a New Array

Suppose the current set contains:

```text
Snapshot A: [listener-1, listener-2, listener-3]
```

One thread is traversing snapshot A. Meanwhile, another thread adds `listener-4`. The write operation creates a new state:

```text
Iterator cũ --------> Snapshot A
                       [listener-1, listener-2, listener-3]

Set hiện tại --------> Snapshot B
                       [listener-1, listener-2, listener-3, listener-4]
```

The old iterator continues to see the original three elements. An iterator created after the add operation will see four elements. The write does not modify the array that the old iterator is reading.

This is why the iterator is safe under concurrent updates. However, the snapshot is only stable with respect to **element references and set structure**; it does not freeze mutable state inside each object.

## 4. The Iterator Is a Snapshot at Creation Time

Example:

```java
CopyOnWriteArraySet<String> roles =
    new CopyOnWriteArraySet<>();

roles.add("reader");
roles.add("operator");

Iterator<String> iterator = roles.iterator();

roles.add("admin");
roles.remove("reader");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

The iterator above still traverses `reader` and `operator` because the snapshot was created before adding `admin` and removing `reader`. A new iterator created after those operations will see `operator` and `admin`.

Key points to remember:

- The iterator does not reflect updates after creation time.
- The iterator does not throw `ConcurrentModificationException` due to concurrent structural changes.
- `Iterator.remove()` is not supported and throws `UnsupportedOperationException`.
- To remove an element, call `set.remove(element)` on the current set.

Snapshot iteration is very useful when you need to traverse a listener list while listeners may register or unregister. However, you must accept that changes during traversal only take effect for subsequent traversals.

## 5. Why Is It Suited for Small, Rarely Written Sets?

`CopyOnWriteArraySet` uses an array underneath, so search and update operations have linear cost in the number of elements:

| Operation | Typical cost characteristics |
| --- | --- |
| `contains(e)` | Linear search, approximately `O(n)` |
| `add(e)` | Searches for duplicate elements and creates a new array when adding, approximately `O(n)` |
| `remove(e)` | Searches for the element and creates a new array when removing, approximately `O(n)` |
| Iterator traversal | Traverses snapshot, approximately `O(n)`; no external lock needed |
| `size()` | Reads the size of the current snapshot |

When the set is small and read-heavy, reading the snapshot is cheap and avoids lock contention with writers. When writes are frequent, every add/remove can allocate and copy a new array, creating allocation pressure and increasing work for the garbage collector.

You should not choose this class for a set with hundreds of thousands of elements and continuous updates just because it is thread-safe. Evaluate the actual size, read/write ratio, and memory cost.

## 6. Practical Example: Listener Registry

An event dispatcher typically has many event publications while listeners only change when modules start, stop, or register additional handlers. This is a suitable workload:

```java
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.CopyOnWriteArraySet;

interface EventListener {
    void onEvent(String event);
}

final class EventRegistry {
    private final Set<EventListener> listeners =
        new CopyOnWriteArraySet<>();

    public boolean subscribe(EventListener listener) {
        return listeners.add(Objects.requireNonNull(listener));
    }

    public boolean unsubscribe(EventListener listener) {
        return listeners.remove(listener);
    }

    public void publish(String event) {
        for (EventListener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
```

Advantages:

- Multiple threads can call `publish` concurrently without locking the registry during traversal.
- Listeners can register or unregister while a publish pass is in progress.
- A listener will not be invoked twice in the same snapshot due to duplicate registration by `equals`.
- Traversal does not hold the set's lock while invoking callbacks.

Because the iterator is a snapshot, a listener unregistered after `publish` created its iterator may still receive the event of the current publish pass. A listener newly registered mid-publish will only be seen in a later snapshot.

If the contract requires that "once unsubscribe returns, no callback will ever start again," snapshot iteration alone does not satisfy that requirement. You need an additional listener lifecycle synchronization mechanism, such as an active flag combined with an appropriate locking protocol, or a dispatcher that manages registration and event emission within the same synchronization boundary.

## 7. Uniqueness Based on `equals` and `hashCode`

`CopyOnWriteArraySet` follows the `Set` contract: two elements are considered duplicates if they are equal according to `equals`. It does not guarantee uniqueness by object identity.

Example:

```java
Set<String> names = new CopyOnWriteArraySet<>();

System.out.println(names.add(new String("worker"))); // true
System.out.println(names.add(new String("worker"))); // false
System.out.println(names.size());                    // 1
```

Two `String` objects are distinct by identity but equal by `equals`, so the second element is not added.

This matters for listeners or plugins:

- If two instances share the same `equals` logic, the set keeps only one instance.
- If the business logic wants to register multiple equal instances, use `CopyOnWriteArrayList` or a separate identifying key.
- Do not mutate fields involved in `equals`/`hashCode` while the object is in the set; doing so can make search and removal behavior unpredictable.

## 8. Single Operations Are Thread-Safe, Operation Sequences Are Not Necessarily Atomic

Methods of `CopyOnWriteArraySet` are thread-safe. However, combining multiple methods into a sequence does not automatically form an atomic transaction.

Unnecessary example:

```java
if (!listeners.contains(listener)) {
    listeners.add(listener);
}
```

Another thread could add the listener after `contains` and before `add`. A simpler approach is to use the result of the add operation itself:

```java
boolean added = listeners.add(listener);
if (added) {
    recordSubscription();
}
```

`add` itself guarantees the set will not accept another element equal to an existing one and returns whether the set changed.

Similarly, do not assume the sequence `if (set.size() < limit) set.add(value)` enforces the limit. Two threads could read the same size and both add. If a size limit is a business invariant, a separate synchronization or admission-control mechanism covering both check and update is needed.

## 9. Memory Consistency and Element State

`CopyOnWriteArraySet` has a memory consistency effect per the concurrent collection contract: **actions in a thread prior to placing an object into a set happen-before actions subsequent to the access or removal of that object from the set in another thread**.

Example:

```java
final class Configuration {
    final String endpoint;
    int retryLimit;

    Configuration(String endpoint, int retryLimit) {
        this.endpoint = endpoint;
        this.retryLimit = retryLimit;
    }
}

CopyOnWriteArraySet<Configuration> configurations =
    new CopyOnWriteArraySet<>();

Configuration config = new Configuration("https://service", 3);
configurations.add(config);
```

Another thread retrieving the element from the set can observe the initialization actions that occurred before adding the object to the set via the happens-before relationship.

However, the set does not protect modifications made after the object is added:

```java
config.retryLimit = 5; // Không tự động thread-safe chỉ vì config nằm trong set.
```

If multiple threads read/write this mutable field concurrently, use immutable objects, appropriate volatile/atomic fields, or locks protecting the state. The set snapshot only protects the set structure; it does not make the elements immutable.

## 10. Comparison with Other Concurrent Sets

No single concurrent set fits every workload:

| Option | Strengths | Limitations/characteristics |
| --- | --- | --- |
| `CopyOnWriteArraySet` | Snapshot iterator, traversal without external lock, preserves insertion order | Set should be small and rarely written; updates copy the array |
| `ConcurrentHashMap.newKeySet()` | Suitable for large sets and frequent updates; scalable concurrent operations | No ordering guarantee; weakly consistent iterator, not a snapshot |
| `ConcurrentSkipListSet` | Sorted set with navigation operations | Operation cost typically around `O(log n)`; weakly consistent iterator |
| `Collections.synchronizedSet(...)` | Wrapper synchronizing methods on a single monitor | Must manually synchronize on the wrapper itself when traversing |

Example creating a key set from `ConcurrentHashMap`:

```java
Set<String> activeIds = ConcurrentHashMap.newKeySet();
```

Example sorted set:

```java
NavigableSet<String> sortedIds = new ConcurrentSkipListSet<>();
```

If choosing a synchronized wrapper:

```java
Set<String> synchronizedSet =
    Collections.synchronizedSet(new HashSet<>());

synchronized (synchronizedSet) {
    for (String value : synchronizedSet) {
        process(value);
    }
}
```

With a synchronized wrapper, the synchronized block during traversal must use the wrapper object itself. `CopyOnWriteArraySet` does not require this kind of external locking during traversal.

## 11. When Should `CopyOnWriteArraySet` Be Used?

Suitable when most of the following conditions hold:

- The set has a small or moderate number of elements.
- Reads, membership checks, and traversals occur frequently.
- Additions/removals are much rarer than reads.
- Reader threads need a stable snapshot throughout a traversal.
- You do not want to hold a lock while invoking callbacks or processing elements.
- Traversal in insertion order suits the requirements.

Practical examples:

| Case | Why it fits |
| --- | --- |
| Listener/subscriber registry | Many event emissions, few registration changes |
| Set of loaded plugins or handlers | Frequently read/traversed at runtime |
| List of state-observing components | Frequent notifications, rare observer changes |
| Published configuration or capability set | Frequently read, updated in batches |
| Component callback registry | Avoids locking the registry while traversing callbacks |

## 12. When Should It Not Be Used?

Unsuitable when:

- The set is large and `contains` is called very frequently.
- Producers add/remove continuously.
- Memory allocation or GC pressure must be strictly bounded.
- Iterators need to reflect new updates during traversal.
- Atomic operations across multiple steps or multiple data structures are required.
- Sorted order by comparator is needed instead of insertion order.

In those cases, consider `ConcurrentHashMap.newKeySet()`, `ConcurrentSkipListSet`, or a structure with explicit locks and update protocols.

## 13. Memory Overhead and Write Contention

Every structural change needs to create a new array snapshot. If the set has `n` elements, an add/remove operation may have to copy a number of references proportional to `n`. Multiple concurrent writers also have to coordinate to avoid lost updates, so writes can contend and execute sequentially.

That creates three kinds of cost:

1. **CPU:** searching for equal elements and copying references.
2. **Allocation:** creating a new backing array when the structure changes.
3. **GC:** old snapshots are only reclaimed when no iterator or reader holds a reference to them.

Reads are typically light because readers only access the current snapshot; an iterator holds its own snapshot by reference without needing to copy the entire array again when the iterator is created.

If the application updates thousands of times per second, measure allocation rate, GC, and writer latency before choosing copy-on-write.

## 14. Practice Exercises

### Exercise 1: Which Elements Does the Iterator See?

```java
CopyOnWriteArraySet<String> set = new CopyOnWriteArraySet<>();
set.add("A");
set.add("B");

Iterator<String> it = set.iterator();
set.add("C");
set.remove("A");

while (it.hasNext()) {
    System.out.println(it.next());
}
```

**Answer:** The iterator was created before the updates so it still traverses `A` and `B`. A new iterator will see `B` and `C`.

### Exercise 2: Can `iterator.remove()` Be Called?

**Answer:** No. The snapshot iterator does not support remove. Call `set.remove(element)` to modify the current set; existing iterators still keep the old snapshot.

### Exercise 3: Choosing a Structure for a Listener Registry

An application has 12 listeners, emits thousands of events per second, and listeners only change when modules are enabled/disabled.

**Hint:** `CopyOnWriteArraySet` is a reasonable choice because the set is small and reads/traversals overwhelm writes. You must accept that a removed listener may still appear in the snapshot of an already-started event broadcast.

### Exercise 4: Choosing a Structure for a Large ID Set

A system stores hundreds of thousands of active IDs and updates them continuously.

**Hint:** Consider `ConcurrentHashMap.newKeySet()` instead of copy-on-write because the workload is write-heavy and the set is large. Do not expect a fixed traversal order.

### Exercise 5: Spotting a Non-Atomic Operation Sequence

```java
if (set.size() < 100) {
    set.add(value);
}
```

**Question:** Why does this snippet not guarantee that the set stays within 100 elements when multiple threads run concurrently?

**Answer:** Checking size and adding are two separate operations. Multiple threads can simultaneously observe size less than 100 and all add. A lock or atomic admission control covering both check and update is needed.

## 15. Guidelines for Applying in Modern Java

1. Use `CopyOnWriteArraySet` for small sets that are read/traversed heavily and modified rarely.
2. Understand that every add/remove can copy the backing array; do not use for large sets or high-write workloads.
3. The iterator is a snapshot at creation time; subsequent changes only appear in new iterators.
4. Do not call `Iterator.remove()`; use set methods to modify the current state.
5. Rely on `add()` to check unique element insertion; avoid unnecessary `contains()+add()` sequences.
6. Remember uniqueness is based on `equals`/`hashCode`; if identity is required or equal elements must be allowed, choose another structure.
7. Memory consistency publishes actions prior to adding an object, but does not protect mutable changes after the object is in the set.
8. Choose `ConcurrentHashMap.newKeySet()` for large/frequently written sets, `ConcurrentSkipListSet` when sorted order is needed, or a synchronized wrapper when a single shared monitor is desired.
9. For listener registries, clearly define unsubscribe semantics: the current snapshot may still invoke a removed listener.
10. Measure read/write ratio, set size, allocation, and GC with a representative workload before deciding.

`CopyOnWriteArraySet` fits when a set acts as a small registry that is read frequently and updated in batches. Snapshot iteration simplifies concurrent traversal; write-time copying cost is the tradeoff that must be accepted and measured.
