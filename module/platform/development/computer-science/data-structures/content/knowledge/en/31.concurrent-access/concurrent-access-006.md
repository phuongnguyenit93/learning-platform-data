# Weakly Consistent Iterators, Snapshot Iterators, and Modification Detection

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we choose data structures based on invariants, supported operations, and time and memory costs. In the **Concurrent Access** chapter, an important issue arises when multiple threads read and update a structure concurrently: an iterator traversing a collection may observe data changing mid-traversal.

Three common approaches are **weakly consistent iterators**, **snapshot iterators**, and **fail-fast modification detection**. They offer different guarantees regarding which elements are seen, traversal stability, and update cost. Understanding these guarantees properly helps avoid bugs when iterating over lists, queues, hash tables, or trees shared among multiple threads.

## 1. The Problem: A Structure Changing During Traversal

An iterator typically maintains current position state and provides operations such as:

- `hasNext()`: whether there is a next element.
- `next()`: retrieves the next element and advances the traversal position.
- `remove()`: removes the most recently returned element, if the iterator supports this operation.

With a structure used by only one thread, element ordering and iterator state are usually clear. However, if one thread traverses while another thread inserts, deletes, or replaces elements, many questions arise:

- Will a newly added element ahead of the current position be seen?
- Will an element deleted before the iterator reaches it still be returned?
- If a node is split or merged in a tree, does the iterator follow old links or the new structure?
- Does the result of a traversal represent the state at one specific point in time?
- Does the structure detect modifications and report an error?

There is no single universal answer for all collections. The iterator contract must be defined by the specific data structure and library.

For example, a thread traversing a linked list may hold a reference to node A. Another thread deletes A and relinks the pointers. If the iterator is not designed for concurrent updates, it may skip nodes, see unexpected new elements, or encounter invalid link states. In a search tree, pointer rotations or node splits can also alter the traversal path between two `next()` calls.

## 2. Three Policies to Distinguish

### Weakly Consistent Iterators

A weakly consistent iterator allows the collection to continue being updated during traversal. The iterator typically does not throw `ConcurrentModificationException` merely because concurrent updates occurred, and may reflect some changes made after the iterator was created.

The key point is that **there is no fixed snapshot**. A single traversal may see some added elements, miss others, or observe values from different points in time. Exactly what is visible depends on the collection's contract.

A classic example in Java is `ConcurrentHashMap`'s iterator. Its documentation describes the iterator as weakly consistent: it does not throw `ConcurrentModificationException` and can reflect the state at some point at or since the creation of the iterator. The iterator is designed to be used by one thread for a single traversal; that alone does not turn a traversal into an atomic snapshot.

### Snapshot Iterators

A snapshot iterator reads from a stable version of the data established at the time the iterator or snapshot was created. Subsequent updates do not alter the set of elements that the iterator is traversing.

A classic example is `CopyOnWriteArrayList`. When creating an iterator, the collection gives the iterator a reference to the underlying array at that moment. Each write creates a new array and publishes it; old iterators continue reading the old array. Thus, the traversal has stable contents even though the live collection has already changed.

Snapshots can also be created by copying the collection under a synchronization lock, or via immutable data structures with structural sharing (persistent data structures). With an immutable tree, a thread holds a reference to an old version's root; a writer creates a new path of nodes and publishes a new root, while the iterator continues traversing the old version.

### Fail-Fast Modification Detection

A fail-fast iterator checks whether the collection has been structurally modified outside the iterator during traversal. If signs of modification are detected, the iterator can throw `ConcurrentModificationException` instead of continuing with an inconsistent state.

For example, `ArrayList`'s iterator in Java typically records a structural modification counter upon creation. Before certain operations such as `next()`, the iterator compares the collection's current counter with the recorded value. If they differ, the iterator throws an exception.

Fail-fast is a mechanism for **detecting misuse**, not a synchronization mechanism and not a form of snapshot. It does not make a collection safe when multiple threads write concurrently.

## 3. Comparison Table of Observation Contracts

| Property | Weakly consistent | Snapshot | Fail-fast |
|---|---|---|---|
| Can traverse while collection updates | Yes, per collection contract | Yes; iterator holds captured version | May detect and stop |
| Sees updates made after iterator creation | May see some updates | Not in current snapshot | Usually errors if structural modification is detected |
| Stable state throughout one traversal | Not necessarily | Yes for snapshot contents | Not guaranteed |
| Throws solely due to concurrent modification | Usually no | Usually no | May throw `ConcurrentModificationException` |
| Main cost | Concurrent read/update design | Copying or retaining old versions | Modification counter and checks |
| Java example | `ConcurrentHashMap` | `CopyOnWriteArrayList` | `ArrayList` |

This table describes typical policies. One should not generalize the guarantees of one Java class to every collection in the same group or to other libraries.

## 4. How Does Fail-Fast Work in ArrayList?

A common implementation uses two counters:

- `modCount` belonging to the collection, incremented on structural changes.
- `expectedModCount` belonging to the iterator, storing `modCount` at the time the iterator was created or after a valid removal performed by the iterator itself.

Simple illustration:

~~~java
class SimpleIterator<E> {
    private final List<E> list;
    private int cursor = 0;
    private int expectedModCount;

    SimpleIterator(List<E> list, int modCount) {
        this.list = list;
        this.expectedModCount = modCount;
    }

    E next(int currentModCount) {
        if (currentModCount != expectedModCount) {
            throw new ConcurrentModificationException();
        }

        if (cursor >= list.size()) {
            throw new NoSuchElementException();
        }

        return list.get(cursor++);
    }
}
~~~

This is conceptual illustrative code, not the actual `ArrayList` source code. Real implementations must also handle index bounds, removals, iterator state, and other internal details.

An error-prone usage example:

~~~java
List<String> names = new ArrayList<>(
    List.of("An", "Binh", "Chi")
);

for (String name : names) {
    if (name.equals("An")) {
        names.remove(name);
    }
}
~~~

The loop uses an implicit iterator underneath. Calling `names.remove(name)` structurally modifies the collection outside the iterator. The next check can detect that `modCount` changed and throw `ConcurrentModificationException`.

If elements must be removed during traversal, use the removal operation supported by the iterator:

~~~java
names = new ArrayList<>(List.of("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("Binh")) {
        iterator.remove();
    }
}
~~~

`iterator.remove()` updates the iterator state and expected count according to its contract. Not every iterator supports `remove()`; if unsupported, the operation may throw `UnsupportedOperationException`.

### Structural Modification vs. Value Modification

For `ArrayList`, size changes such as adding or removing elements are structural modifications. Overwriting a value at an index with `set()` does not change the list's size or structure under this class's fail-fast definition.

This distinction depends on the collection type. For a tree, changing parent-child links, splitting, or merging nodes are usually structural changes. For a hash table, insertions or deletions can alter buckets, collision chains, or the backing table. A value update might not count as a structural modification in one implementation, yet the iterator may still observe the new value depending on the contract.

### Why Is Fail-Fast Only Best-Effort?

In the Java Collections Framework, fail-fast is described as a best-effort error detection mechanism. If multiple threads modify an unsynchronized collection concurrently, one cannot rely on `ConcurrentModificationException` to guarantee catching every race.

Modification counters do not replace locks, atomic operations, or the happens-before rules of the Java Memory Model. One thread may fail to see another thread's updates in time; the iterator may not check at every point; and some modifications may happen after the final check.

Therefore:

- Do not use `ConcurrentModificationException` as normal control flow.
- Do not treat the absence of an exception as proof that no race condition exists.
- Do not use fail-fast instead of synchronization when multiple threads update `ArrayList`, `HashMap`, or other non-thread-safe collections.

## 5. Weakly Consistent Iterators in Concurrent Collections

A concurrent collection must maintain internal invariants while multiple threads execute operations. However, safety of individual operations does not mean a single traversal observes a unified state at a single point in time.

Example with `ConcurrentHashMap`:

~~~java
ConcurrentMap<Integer, String> map =
    new ConcurrentHashMap<>();

map.put(1, "one");
map.put(2, "two");
map.put(3, "three");

Iterator<Map.Entry<Integer, String>> iterator =
    map.entrySet().iterator();

// Another thread can put or remove during traversal.
while (iterator.hasNext()) {
    Map.Entry<Integer, String> entry = iterator.next();
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
~~~

`ConcurrentHashMap`'s iterator does not throw `ConcurrentModificationException` merely because the map is updated concurrently. It can reflect elements present when the iterator was created and some updates occurring at or after that time. Yet it neither guarantees seeing all updates nor guarantees results equivalent to an atomic snapshot of the map.

This suits tasks such as:

- Traversing to display a near-current status.
- Collecting statistics where minor skew during updates is acceptable.
- Finding an element matching a condition in a continuously changing structure when business logic allows an approximate observation.

It is unsuitable if business decisions require every element to belong to the exact same data version. For example, summing balances across multiple accounts to authorize a financial transaction requires a snapshot mechanism or a transaction with appropriate isolation; weakly consistent traversal can combine balances from different points in time.

## 6. Snapshot Iterators with CopyOnWriteArrayList

`CopyOnWriteArrayList` is suitable when reads and traversals vastly outnumber writes. Each write creates a new copy of the array, modifies that copy, and publishes the new version. Existing iterators retain references to the old array.

~~~java
CopyOnWriteArrayList<String> listeners =
    new CopyOnWriteArrayList<>();

listeners.add("logger");
listeners.add("metrics");

Iterator<String> iterator = listeners.iterator();

listeners.add("tracing"); // creates a new backing array

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// This iterator traverses logger, metrics.
// An iterator created after add will also see tracing.
~~~

Key characteristics to remember:

- An iterator sees the array contents as of when the iterator was created.
- Subsequent additions, removals, or replacements do not change the snapshot being traversed.
- The iterator does not support `remove`, `set`, or `add`; modification operations through the iterator throw `UnsupportedOperationException`.
- An iterator keeps a reference to the old array until it is no longer used, so old snapshots require memory for as long as iterators hold them.

If the array has `n` elements, a single write typically copies `O(n)` element references. Thus, this collection fits listener lists, configuration lists, or subscriber registries with high read frequency and low update frequency. It is generally unsuitable for large queues undergoing continuous updates.

### Shallow Snapshots and Internal Element Data

`CopyOnWriteArrayList`'s snapshot is a snapshot of the **reference array**, which does not automatically freeze the state of the referenced objects.

For example, if the list holds `User` objects, the iterator may hold the exact set of references from creation time while another thread still modifies `user.name`. When the iterator reads the object, it may see the new name if field access is synchronized with proper visibility guarantees. Therefore, a structural snapshot does not equate to a deep snapshot of the entire object graph.

To get a deep snapshot, the application needs immutable objects, copies of needed values, or an explicit data versioning model.

## 7. Snapshots via Locks and via Immutable Structures

`CopyOnWriteArrayList` is not always needed. An independent copy can be made by holding a lock while copying:

~~~java
List<Item> snapshot;

synchronized (sharedItems) {
    snapshot = new ArrayList<>(sharedItems);
}

// Traverse the copy outside the locked region.
for (Item item : snapshot) {
    process(item);
}
~~~

This is safe only if every read/write on `sharedItems` follows the same locking convention. If a thread modifies the list without acquiring the lock, copying can still hit a race condition. The copy is also shallow if `Item` is a mutable object.

Another option is using immutable or persistent data structures:

1. Readers obtain a reference to the current version's root.
2. Writers produce a new version by copying nodes along the updated path and sharing unchanged branches.
3. Writers publish the new root using a thread-safe operation.
4. Old readers continue traversing the old root; new readers acquire the new root.

For instance, an immutable search tree can support snapshots with version-creation cost proportional to tree height rather than copying all `n` nodes. In a balanced tree, the copied path is typically `O(log n)` long, while unchanged branches are shared. In return, version lifecycles and new-node allocation costs must be managed.

This model connects to MVCC in databases: each transaction reads a consistent version according to a snapshot or timestamp, while other transactions can create new versions. Iterators must then bind to the version the transaction is allowed to observe.

## 8. Which Policy to Choose for Each Problem?

| Scenario | Suitable policy | Reason |
|---|---|---|
| Traversing a local list and wanting to catch external structural edits | Fail-fast | Early detection of invalid iterator usage |
| Traversing a map updated concurrently by many threads, near-current results acceptable | Weakly consistent | Allows updates to continue without requiring a full snapshot |
| Infrequently modified listener list traversed often | Snapshot | Stable traversal without holding locks while invoking listeners |
| Reports requiring every element from the same data version | Versioned snapshot or transaction snapshot | All values come from one consistent state |
| Multiple threads updating a non-thread-safe collection | Synchronize or switch to a concurrent structure | Fail-fast does not protect structures from race conditions |

A practical way to decide is to start from business requirements:

- If you only want to prevent an iterator from continuing after an unintended structural edit, fail-fast is a useful signal during development.
- If reads must proceed without blocking updates and incomplete observations of concurrent changes are acceptable, use a weakly consistent iterator of a collection with an appropriate contract.
- If a stable set of elements is required throughout the entire traversal, use a snapshot.
- If consistency across multiple collections or multiple records is required, the snapshot must belong to a single transaction or shared data version; snapshotting each collection separately at different times does not necessarily yield a globally consistent state.

## 9. Time, Space, and Synchronization Costs

Let `n` be the number of elements when creating the iterator.

| Mechanism | Iterator/snapshot creation cost | Update cost | Extra memory and retention |
|---|---:|---:|---|
| Fail-fast with counter | Typically `O(1)` | Collection operation cost plus counter update | `O(1)` for iterator state |
| Weakly consistent | Depends on collection; typically no full copy | Per collection's concurrent design | May need traversal state and internal safety mechanisms |
| Copy-on-write snapshot | Typically `O(1)` to grab array reference | Writes typically `O(n)` to copy array | Each live snapshot may retain an old array version |
| Copy under lock | `O(n)` | Updates may wait during copy | `O(n)` for the copy |
| Immutable persistent structure | Can be `O(1)` to hold version root | Typically copies update path; structure-dependent | Retains old nodes until no readers remain |

These figures are typical models, not guarantees for every implementation. A weakly consistent iterator may require segmented locks, version counters, or internal state; a snapshot may be implemented with copy-on-write, MVCC, or persistent structures.

When evaluating performance, do not measure only the `iterator()` call. Also measure:

- Iterator creation time and full traversal completion time.
- Write latency when many readers are present.
- Bytes allocated by snapshots or copy-on-write.
- Memory retained by long-lived iterators.
- Lock wait levels and thread contention.
- Freshness of data observed by readers.

A snapshot iterator held for a long time can prevent old arrays or old versions from being reclaimed. A copy-on-write system with many small writes can produce many large copies. A weakly consistent iterator can cut snapshot overhead, yet cannot satisfy reports demanding strict point-in-time consistency.

## 10. Common Misconceptions and Design Bugs

**"No `ConcurrentModificationException` means thread-safe."** False. A non-fail-fast iterator can still require a collection supporting concurrent access. `ArrayList` does not become thread-safe simply because no exception occurred during one run.

**"Fail-fast catches every race condition."** False. It is a best-effort mechanism. Not throwing an exception does not prove the program has no improper concurrent access.

**"Weakly consistent means the iterator always sees the latest update."** False. It only permits reflecting partial updates per its specific contract; it does not guarantee seeing every operation that occurred before `next()` was called.

**"Snapshot means every object inside is immutable."** False. A shallow snapshot fixes only the set of references or structure version. Objects themselves can still mutate unless protected separately.

**"Copying a collection and then iterating is always consistent."** False if the copy is created while the original collection is being modified without a lock or snapshot mechanism. The copy operation itself must be guaranteed to observe a valid state.

**"You can catch `ConcurrentModificationException` and retry to fix the bug."** That should not be treated as a synchronization strategy. If business logic requires retries, use transactions, versioning, or locks with explicit rules; fail-fast exceptions should only signal that an iterator may have been invalidated.

**"One iterator can be used concurrently by multiple threads."** Not by default. Iterator contracts generally do not promise thread-safety for the iterator instance itself. For example, `ConcurrentHashMap`'s iterator is still designed for single-thread use per traversal.

## 11. Checklist When Designing an Iterator

When building or selecting a data structure with concurrent access, answer these questions:

1. **Who is allowed to modify?** Only one thread, multiple threads with locks, or multiple threads updating without external locks?
2. **What must the iterator observe?** State at creation time, a portion of recent changes, or should it fail upon detecting modifications?
3. **Which updates alter structure?** Inserting/deleting nodes, changing links, altering buckets, or only editing payloads?
4. **Is removal via the iterator needed?** If yes, clearly specify whether `remove()` is supported and how iterator state is updated.
5. **Is the snapshot shallow or deep?** Are referenced objects immutable, and who is responsible for protecting them?
6. **How long are old versions retained?** Long-lived iterators can retain snapshot memory or persistent nodes.
7. **At what level is the guarantee needed?** A single collection, multiple related collections, or an entire transaction?
8. **Have interleaved operations been tested?** Simulate concurrent reads and writes interleaving at the beginning, middle, and end of traversal; check for skipped elements, duplicate elements, exceptions, and contract consistency.

For custom iterators, write down the contract explicitly in words and test strictly against that contract. A test passing under one execution schedule does not prove correct behavior across all interleavings.

## Conclusion

Weakly consistent iterators, snapshot iterators, and fail-fast detection address three distinct needs. Weakly consistent iterators allow traversal alongside updates and may reflect partial changes; snapshots preserve a stable version; fail-fast detects certain external structural modifications to report misuse. None of these mechanisms completely replaces synchronization or transactions. When choosing, start from the consistency level the business logic requires, then weigh copy costs, write latency, retained memory, and the structure's concurrent update capabilities.
