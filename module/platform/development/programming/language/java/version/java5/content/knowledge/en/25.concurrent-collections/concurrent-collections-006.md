# Weakly Consistent Iterators and Snapshot Limitations

## 1. Why Do Iterators of Concurrent Collections Have Different Semantics?

When one thread iterates over a collection while another thread adds, removes, or modifies elements, a standard iterator can detect structural modification and throw `ConcurrentModificationException`. For collections designed for concurrent access such as `ConcurrentHashMap` or `ConcurrentLinkedQueue`, iterating while updating is a supported scenario.

Concurrent collections provide different iterator semantics. Two important groups are:

- **Weakly consistent iterator:** can iterate while the collection changes; does not throw `ConcurrentModificationException` merely because of concurrent updates. The iterator may reflect some changes that occur after the iterator was created, but it is not a fixed snapshot at a single point in time.
- **Snapshot iterator:** iterates over a version of state captured at the time the iterator was created. Subsequent structural changes do not appear in the current traversal.

The difference determines how code is written. If you only need safe observation during concurrent updates, weak consistency is often appropriate. If you need a stable traversal that does not change mid-way, a snapshot iterator has an advantage. If the business logic needs a consistent snapshot across multiple operations or multiple collections, neither of the two iterator types above may be sufficient.

This lesson focuses on concurrent APIs still used in modern Java, especially `ConcurrentHashMap`, `ConcurrentLinkedQueue`, and `CopyOnWriteArrayList`.

## 2. Three Iterator Types to Distinguish

| Type | Examples | When Collection Changes During Iteration | Can Throw ConcurrentModificationException Due to Concurrent Modification? |
|---|---|---|---|
| Fail-fast | Regular `ArrayList`, `HashMap` | Usually detects some structural modifications and reports an error | Possible; the mechanism is only best-effort |
| Weakly consistent | `ConcurrentHashMap`, `ConcurrentLinkedQueue`, `ConcurrentSkipListMap` | May observe partial updates; not fixed at a single point in time | Not merely due to concurrent updates |
| Snapshot | `CopyOnWriteArrayList` | Traversal continues on the array as of the time the iterator was created | Not due to structural updates after the iterator was created |

Two limitations must be remembered:

1. **Fail-fast is not a synchronization mechanism.** It mainly helps detect programming errors; it does not make `ArrayList` or `HashMap` thread-safe.
2. **Weakly consistent does not mean a consistent snapshot.** The iterator is safe during concurrent updates, but it may observe a mixed state as traversal progresses.

## 3. Fail-Fast Iterators: A Warning, Not a Synchronization Guarantee

Example with `ArrayList`:

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add("Binh");

Iterator<String> iterator = names.iterator();

names.add("Chi"); // Sửa đổi cấu trúc ngoài iterator.
System.out.println(iterator.next()); // Có thể ném ConcurrentModificationException.
```

Collections like `ArrayList` use a modification-detection mechanism so the iterator can throw `ConcurrentModificationException` when it detects that the structure was modified outside the iterator.

However, the Java documentation emphasizes that fail-fast is only guaranteed on a best-effort basis. In an unsynchronized multithreaded environment, you cannot rely on the exception to detect all race conditions. Modifications may go undetected; nor should you catch the exception and continue treating the collection as if it were safe.

If you need to iterate over an `ArrayList` while another thread writes, synchronize all accesses with the same lock or use a concurrent collection suited to the workload.

## 4. What Does a Weakly Consistent Iterator Mean?

A weakly consistent iterator is designed to proceed with traversal while the collection may be updated by other threads. It has the following characteristics:

- Does not require locking the entire collection for the duration of the traversal.
- Does not throw `ConcurrentModificationException` merely because another thread adds, removes, or updates elements.
- May reflect state at some point in time at or after the iterator was created, depending on the collection's contract.
- Does not guarantee seeing every change that occurs after the iterator creation time.
- Does not guarantee that the entire traversal corresponds to a single snapshot.
- An iterator is designed to be used by one thread; the fact that the collection itself is thread-safe does not mean a single iterator should be arbitrarily shared among multiple threads.

Example:

```java
ConcurrentHashMap<Integer, String> statuses =
        new ConcurrentHashMap<Integer, String>();

statuses.put(1, "READY");
statuses.put(2, "RUNNING");

Iterator<Map.Entry<Integer, String>> iterator =
        statuses.entrySet().iterator();

statuses.put(3, "WAITING");
statuses.remove(1);

while (iterator.hasNext()) {
    Map.Entry<Integer, String> entry = iterator.next();
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
```

The traversal is not corrupted merely because the map changes concurrently. However, you cannot write a test requiring the iterator to always see key 3 or always skip key 1 across every execution schedule. The weakly consistent contract allows the iterator to reflect partial updates; it does not promise an exact snapshot.

## 5. ConcurrentHashMap: Iterator Does Not Lock the Entire Map

`ConcurrentHashMap` is a common choice when multiple threads need to read and update a map. The iterators of views such as `keySet()`, `values()`, and `entrySet()` are weakly consistent.

Example of iterating keys:

```java
ConcurrentHashMap<String, Integer> counters =
        new ConcurrentHashMap<String, Integer>();

counters.put("login", 10);
counters.put("search", 20);

for (String key : counters.keySet()) {
    Integer value = counters.get(key);
    System.out.println(key + ": " + value);
}
```

Other threads can add or remove keys while the loop is running. The iterator does not require locking the entire map; it may observe partial changes depending on timing and traversal order.

**Do not infer that the iterator has locked the map or is iterating over a snapshot.** If you need to compute an invariant across all mappings at a single point in time, you must design a synchronization or snapshot mechanism at the application layer.

## 6. ConcurrentLinkedQueue: Iterating the Queue While Producers/Consumers Operate

`ConcurrentLinkedQueue` is a non-blocking FIFO queue supporting multiple producers and consumers. Its iterator is also weakly consistent.

```java
ConcurrentLinkedQueue<String> events =
        new ConcurrentLinkedQueue<String>();

events.offer("created");
events.offer("validated");

Iterator<String> iterator = events.iterator();

events.offer("persisted");
events.poll();

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

The iterator may reflect some changes made after it was created. It is not a fixed snapshot of the entire queue at a single point in time.

If the business logic requires processing each event exactly once, do not use the iterator as a work-claiming mechanism. Use a retrieval operation such as `poll()` or an appropriate consumer protocol. An iterator is an observation/traversal tool, not a task distribution protocol.

## 7. Snapshot Iterator of CopyOnWriteArrayList

`CopyOnWriteArrayList` uses a copy-on-write strategy: each operation that actually mutates the list creates a new array containing the updated state and then publishes the new array. The iterator holds a reference to the array at the time the iterator was created.

```java
CopyOnWriteArrayList<String> listeners =
        new CopyOnWriteArrayList<String>();

listeners.add("audit");
listeners.add("metrics");

Iterator<String> snapshot = listeners.iterator();

listeners.add("tracing");
listeners.remove("audit");

while (snapshot.hasNext()) {
    System.out.println(snapshot.next());
}
```

The traversal on the old iterator still sees `audit` and `metrics`; it does not see `tracing` and does not lose `audit` due to the two write operations that occurred after the iterator was created. A new iterator will iterate over the new array.

This is a snapshot iterator with respect to the list's structure. It is useful when:

- Reads/traversals happen frequently.
- Writes are relatively rare.
- Listeners should be able to register/unregister while a thread is dispatching events.
- The current traversal should remain stable without holding a lock across all callbacks.

## 8. A Snapshot Iterator Is a Shallow Snapshot, Not a Deep Copy

`CopyOnWriteArrayList` captures the **array of element references**, without cloning each object inside.

```java
final class JobStatus {
    private volatile String state;

    JobStatus(String state) {
        this.state = state;
    }

    String getState() {
        return state;
    }

    void setState(String state) {
        this.state = state;
    }
}

CopyOnWriteArrayList<JobStatus> jobs =
        new CopyOnWriteArrayList<JobStatus>();

final JobStatus job = new JobStatus("QUEUED");
jobs.add(job);

Iterator<JobStatus> snapshot = jobs.iterator();

Thread updater = new Thread(new Runnable() {
    @Override
    public void run() {
        job.setState("RUNNING");
    }
});
updater.start();
updater.join(); // Đoạn này nằm trong method khai báo throws InterruptedException.

JobStatus observed = snapshot.next();
System.out.println(observed.getState()); // RUNNING
```

The old iterator still holds a reference to the same `job` object. Changing an object's field is not a structural change to the list, so the snapshot iterator does not create a copy of the object's state. In the example, `join()` also establishes a happens-before relationship for the subsequent read; the `volatile` field further illustrates an appropriate choice if the field is read/written concurrently without a corresponding join.

In the example, the `state` field is `volatile` to illustrate publishing field changes across threads. If a mutable field lacks `volatile`, a lock, atomic operations, or an appropriate synchronization mechanism, the snapshot iterator does not by itself guarantee visibility for that change.

Therefore, distinguish between:

- Snapshot of **membership/order** of references in the list.
- Snapshot of **internal state** of each object.

Copy-on-write only solves the first part.

## 9. Mutating Operations Through a Snapshot Iterator

The iterator of `CopyOnWriteArrayList` is a snapshot and does not support mutating operations through the iterator such as `remove()`, `set()`, or `add()`. These operations throw `UnsupportedOperationException`.

```java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<String>();

names.add("An");
names.add("Binh");

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if ("An".equals(name)) {
        // iterator.remove(); // UnsupportedOperationException
        names.remove(name);   // Ghi qua list, tạo mảng mới
    }
}
```

Writing directly through the list does not alter the snapshot of an already-running iterator. The current iterator still traverses the old version; an iterator created afterward sees the new version.

If you need to conditionally remove multiple elements, consider the copy-on-write cost: each individual write operation can allocate a new array. A series of removals on a large list can cost many more copies than a regular mutable structure protected by a lock.

## 10. Comparing Cost and Workload

| Characteristic | ConcurrentHashMap / ConcurrentLinkedQueue | CopyOnWriteArrayList |
|---|---|---|
| Iterator | Weakly consistent | Snapshot |
| Concurrent writes | Supports concurrent updates under the collection contract | Each write creates a new array copy |
| Read/traversal cost | Suitable for frequent concurrent access | Very suitable for frequent reads/traversals |
| Write cost | Depends on structure and contention | Typically O(n) due to array copying |
| Changes after iterator creation | May be partially reflected | Do not appear in old iterators |
| Best suited for | Maps/caches/counters/queues changing frequently | Read-heavy, write-rare listener/configuration lists |

There is no single best choice for every workload. If a list has tens of thousands of elements and is written to continuously, copy-on-write can generate heavy allocation and GC pressure. If a list is small, mostly read, and only occasionally updates listeners, a snapshot iterator can be simpler than external locking.

## 11. Weak Consistency Does Not Mean Corrupted or Random Data

Weakly consistent does not mean the collection is corrupted or that the iterator returns arbitrary elements. It means the API does not commit to a fixed snapshot while concurrent updates occur.

For example, with `ConcurrentHashMap`:

- `put`, `remove`, and `get` operations still obey the thread-safe contract.
- The iterator may see some updates performed after the iterator started.
- A traversal is not an atomic read of the entire map.
- You cannot rely on real-time thread ordering to predict every exact entry seen by the iterator.

Use weakly consistent iterators for tasks such as displaying approximate status, scanning caches, exporting observability metrics, or best-effort checks. If exact results are needed for business decisions, a stronger mechanism is required.

## 12. Per-Operation Thread Safety Does Not Mean a Whole-Collection Snapshot

A concurrent collection typically guarantees that each individual operation is safe when accessed by multiple threads. However, multiple sequential operations do not automatically become a transaction.

Example:

```java
ConcurrentHashMap<String, Integer> inventory =
        new ConcurrentHashMap<String, Integer>();

inventory.put("A", 10);
inventory.put("B", 20);

// Thread khác có thể cập nhật A và B giữa các lần đọc.
int a = inventory.get("A");
int b = inventory.get("B");

System.out.println(a + b);
```

The values `a` and `b` may come from two different points in time. The computed sum may not correspond to the map's state at any single point in time.

Similarly, iterating over the entire `entrySet()` is not a transactional snapshot. If business logic needs a consistent inventory total, multi-key invariants, or reconciling multiple records at a single point in time, use a shared lock, an immutable snapshot, or an appropriate storage-layer transaction.

## 13. size(), isEmpty(), and Aggregate Status During Updates

With `ConcurrentHashMap`, aggregate methods such as `size()`, `isEmpty()`, and `containsValue()` can be useful for monitoring/estimation while the map changes, but they should not be used as control conditions requiring a consistent state.

Business-logic unsafe example:

```java
if (map.size() < 1000) {
    map.put(key, value);
}
```

Multiple threads can simultaneously read a size smaller than 1000 and then all add mappings, exceeding the limit. This is a check-then-act bug: two separate operations are not an atomic check-and-update.

If you need to enforce capacity limits or guarantee uniqueness, use an explicit coordination mechanism such as a semaphore, a lock, or an appropriate atomic per-key operation. `ConcurrentHashMap.putIfAbsent` guarantees that adding if the key is absent is atomic per key; it does not create a transaction for the total size limit.

With `ConcurrentLinkedQueue`, `size()` needs to traverse nodes and may not reflect the exact number of elements if the queue is being updated concurrently. Do not call it repeatedly on the hot path to control admission or distribute work.

## 14. Does Creating an ArrayList from a Concurrent Collection Produce a Consistent Snapshot?

A common pattern:

```java
List<Map.Entry<String, Integer>> copy =
        new ArrayList<Map.Entry<String, Integer>>(map.entrySet());
```

This creates a separate list containing the entries observed during the copy. However, if the source is a weakly consistent view and the map is still being updated, the copy operation **does not guarantee that the entries correspond to a single point in time**.

This is a shallow copy: the new container holds the observed element references without deep-copying each object. Likewise, converting traversal into an array via `toArray()` does not by itself turn reading a concurrent source into a transaction.

In other words:

- After the copy finishes, the destination list does not change on its own when the source map continues changing.
- However, the copied contents may have been observed across multiple points in time during traversal.
- If an atomic snapshot of the map is needed, you must coordinate with all writers using a shared lock or use a dedicated snapshot/versioning design.

In addition, entries and values may be mutable objects. Copying a list of references does not automatically deep-copy those objects.

## 15. Creating a Consistent Snapshot with a Shared Lock

If all writer and reader threads obey the same lock, a copy can be created inside the locked region. For example, place the following components inside one class:

```java
final class StateStore {
    private final Object stateLock = new Object();
    private final Map<String, Integer> state =
            new HashMap<String, Integer>();

    void update(String key, Integer value) {
        synchronized (stateLock) {
            state.put(key, value);
        }
    }

    Map<String, Integer> snapshot() {
        synchronized (stateLock) {
            return new HashMap<String, Integer>(state);
        }
    }
}
```

Creating the snapshot while holding the lock prevents writers obeying the same lock from modifying the map. After releasing the lock, the caller can iterate over the copy without holding the lock.

Mandatory condition: **all writers must use the same lock**. If a thread updates the map directly outside the lock, snapshot consistency is no longer guaranteed.

This approach fits when an explicit snapshot is needed and update frequency is not too high. If the system requires high concurrency for updates, consider immutable state published via an atomic reference or a carefully designed versioning model.

## 16. Collections.synchronizedList Does Not Automatically Provide a Concurrent Iterator

The `Collections.synchronizedList(list)` wrapper synchronizes individual operations through the wrapper's monitor. However, when iterating with an iterator, the caller must still synchronize on the wrapper list itself for the entire traversal according to the API documentation.

```java
List<String> synchronizedNames =
        Collections.synchronizedList(new ArrayList<String>());

synchronizedNames.add("An");
synchronizedNames.add("Binh");

synchronized (synchronizedNames) {
    Iterator<String> iterator = synchronizedNames.iterator();

    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
```

If another thread adds/removes elements through the wrapper, it must acquire the same monitor; because the caller holds the monitor during traversal, that modification waits until traversal finishes.

This is a whole-traversal locking strategy, different from the weakly consistent iterator of concurrent collections and the snapshot iterator of copy-on-write. Do not omit the `synchronized` block and expect the wrapper to automatically make the iterator safe during traversal.

## 17. Do Spliterators and Streams Preserve the Source Semantics?

A stream does not automatically create a snapshot of a collection. When creating a stream from a concurrent collection, traversal behavior depends on the source collection's spliterator.

- A stream from `ConcurrentHashMap` still relies on weakly consistent traversal; a parallel stream does not turn the whole map into an atomic snapshot.
- A stream from `CopyOnWriteArrayList` uses the snapshot of the array at the time traversal is created.
- A stream from `ArrayList` still has the source's fail-fast limitations when unsynchronized structural modifications occur.

Example:

```java
ConcurrentHashMap<String, Integer> map =
        new ConcurrentHashMap<String, Integer>();

map.put("A", 1);
map.put("B", 2);

map.entrySet().stream().forEach(entry ->
        System.out.println(entry.getKey() + "=" + entry.getValue()));
```

Do not use a parallel stream to assume you have a uniform state snapshot. If the pipeline computes invariants across multiple mappings, take a snapshot/lock before creating the stream or choose a different data model.

## 18. Safe Publication of Elements and Limitations with Mutable Objects

Concurrent collections have a memory consistency guarantee: actions in one thread prior to placing an object into a concurrent collection happen-before actions subsequent to another thread accessing or removing that object from the collection under the concurrency package contract.

This helps publish initialized state before adding the element:

```java
final class TaskInfo {
    final String id;
    final int priority;

    TaskInfo(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }
}

ConcurrentLinkedQueue<TaskInfo> queue =
        new ConcurrentLinkedQueue<TaskInfo>();

// Producer
TaskInfo info = new TaskInfo("task-1", 5);
queue.offer(info);

// Consumer
TaskInfo received = queue.poll();
if (received != null) {
    System.out.println(received.id + ": " + received.priority);
}
```

Final fields are initialized before the object is published. The concurrent collection helps safely pass the reference between producer and consumer under the memory consistency guarantee.

However, if the producer continues modifying a mutable field after `offer`, or the consumer modifies the same object concurrently, the collection does not automatically synchronize those changes. Use immutable objects, `volatile`, atomics, or locks as needed.

## 19. Choosing a Collection by Consistency Requirement

| Need | Suitable Choice | Reason |
|---|---|---|
| Map updated concurrently, traversal does not need a snapshot | `ConcurrentHashMap` | Weakly consistent iterator |
| Concurrent producer/consumer queue, non-blocking | `ConcurrentLinkedQueue` | Weakly consistent traversal and concurrent queue operations |
| Read/traversal-heavy, write-rare list where traversal must be stable | `CopyOnWriteArrayList` | Snapshot iterator |
| Regular list needing traversal concurrently with writers | Shared lock or synchronized wrapper with external locking during traversal | Creates an explicit mutual-exclusion region |
| Consistent snapshot across multiple mappings | Shared lock or immutable/versioned snapshot | Weakly consistent iterator is not enough |
| Bounding work to be processed exactly once | Queue consumer protocol, do not use iterator to claim | Iterator only traverses, does not claim tasks |

Start from the consistency contract the business logic needs, then choose the collection. You should not pick copy-on-write just because a snapshot iterator sounds safer; write costs can be very high.

## 20. Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Treating weakly consistent as a snapshot | Computing from a mixed state | Use a lock/versioned snapshot if a consistent point in time is needed |
| Treating fail-fast as thread safety | Race conditions still occur | Synchronize or use a concurrent collection |
| Catching ConcurrentModificationException to retry | Does not detect all concurrent modifications | Design proper synchronization from the start |
| Thinking a snapshot iterator deep-copies objects | Mutable fields can still change | Use immutable elements or synchronize fields |
| Sharing the same iterator across multiple threads | Iterators are not designed for concurrent use like that | Give each thread its own traversal or coordinate with a lock |
| Using size() as an atomic limit | Multiple threads can cross the threshold together | Semaphore/lock/atomic protocol |
| Copying a concurrent map and calling it an atomic snapshot | The copy may observe multiple points in time | Synchronize all writers during the copy |
| Thinking a parallel stream automatically snapshots | The pipeline still follows source semantics | Create a consistent snapshot before the pipeline |
| Using CopyOnWriteArrayList for heavy writes | Array copying causes high allocation/GC | Choose a suitable concurrent list/queue or lock |
| Using an iterator to claim a task exactly once | Traversal does not remove/claim elements | Use `poll`/`take` or atomic state transitions |

## 21. Practice Exercises

**Context:** A service manages listeners and job statuses. Listeners are frequently iterated to dispatch events, while registrations/unregistrations can happen. Job statuses are updated continuously and need near-current observation.

### Exercise A — Comparing Fail-Fast and Weakly Consistent

1. Create an `ArrayList`, obtain an iterator, then add an element outside the iterator.
2. Try calling `next()` and observe the possibility of receiving `ConcurrentModificationException`.
3. Repeat with `ConcurrentHashMap` and the iterator of `entrySet()`.
4. Add/remove keys during iteration.
5. Explain why you must not assert a fixed traversal result.

### Exercise B — Snapshot Iterator of CopyOnWriteArrayList

1. Create a listener list with two elements.
2. Create an iterator.
3. Add a third listener and remove the first listener.
4. Iterate through the old iterator, then create a new iterator.
5. Compare the results and explain membership snapshotting.

### Exercise C — Shallow Snapshot

1. Create a mutable object with a status field.
2. Put the object into a `CopyOnWriteArrayList` and create an iterator.
3. Modify the object's field without modifying the list.
4. Observe that the iterator holds the same reference.
5. Add `volatile`/a lock to guarantee field visibility under multithreaded access.

### Exercise D — Copying Is Not an Atomic Snapshot

1. Create a `ConcurrentHashMap` and a thread continuously updating two keys that share an invariant.
2. Have another thread copy `entrySet` into an `ArrayList`.
3. Find a case where the copy does not reflect a single consistent business state.
4. Add a shared lock for both the writer and the copier.
5. Compare consistency and lock hold duration.

### Exercise E — Choosing a Collection for Listeners

1. Benchmark a read-heavy/write-rare workload with `CopyOnWriteArrayList`.
2. Compare with an `ArrayList` protected by a shared lock.
3. Increase the frequency of listener registration/unregistration.
4. Measure allocation, throughput, and latency.
5. Recommend a suitable structure based on the read/write ratio.

**Completion criteria:** correctly distinguish fail-fast, weakly consistent, and snapshot; do not confuse a shallow snapshot with a deep copy; understand that traversal is not a transaction; and be able to choose a consistent snapshot mechanism when business logic requires one.

## 22. Key Takeaways

- Fail-fast iterators of `ArrayList`/`HashMap` are best-effort bug-detection mechanisms, not synchronization.
- Weakly consistent iterators of `ConcurrentHashMap` and `ConcurrentLinkedQueue` can iterate while the collection changes and do not throw `ConcurrentModificationException` merely due to concurrent updates.
- Weak consistency does not guarantee seeing every change and does not create a snapshot at a single point in time.
- `CopyOnWriteArrayList` creates a snapshot iterator based on the array at the time the iterator was created; subsequent structural changes do not appear in the old traversal.
- The snapshot of `CopyOnWriteArrayList` is a shallow snapshot: the objects inside are still shared references.
- Per-operation thread safety does not mean multiple reads or an entire traversal is a transaction.
- Copying a concurrent collection into a list does not automatically create an atomic snapshot if writers are still active.
- To obtain a consistent snapshot, all writers and the copier must coordinate with the same lock or use immutable/versioned snapshots.
- Streams and parallel streams preserve the source's traversal semantics; they do not automatically turn weak consistency into a snapshot.
- Concurrent collections support safe publication of elements, but do not automatically synchronize mutable fields modified after publication.
- Choose a collection based on the read/write ratio and the business consistency level required; a stable snapshot carries copy cost on writes.

### Standard References

- [Java SE API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Java SE API — ConcurrentLinkedQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html)
- [Java SE API — CopyOnWriteArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html)
- [Java SE API — ArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayList.html)
- [Java SE API — Collections.synchronizedList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#synchronizedList(java.util.List))
- [Java SE API — Iterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html)
- [Java SE API — ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html)
- [Java SE API — java.util.concurrent package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html)
