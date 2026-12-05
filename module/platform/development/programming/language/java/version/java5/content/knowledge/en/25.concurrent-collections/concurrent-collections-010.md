# Snapshot Iterators in Copy-on-Write Collections

## 1. What problem does a snapshot iterator solve?

In multithreaded applications, a list may be both read and updated. If a regular ArrayList is used and one thread adds or removes elements while another thread iterates over it, the program may encounter data corruption or a ConcurrentModificationException. One option for read-heavy, write-rare scenarios is CopyOnWriteArrayList.

CopyOnWriteArrayList is a concurrent collection introduced in Java 5 and still applicable in modern Java. Its key feature is that its iterator traverses a **snapshot** of the list at the moment the iterator was created. Subsequent additions, removals, or replacements of elements after that point do not alter the set of elements seen by the current iterator.

In return, every operation that mutates the list must create a copy of the array holding the element references. Therefore, this structure suits small or medium-sized lists that are read very frequently and updated relatively rarely, such as lists of listeners, subscribers, or configurations that are read many times.

After this lesson, you will be able to:

- Explain at what point in time the iterator of CopyOnWriteArrayList captures the state.
- Predict which elements appear when the list is added to or removed from during iteration.
- Distinguish a snapshot iterator from a fail-fast iterator.
- Understand why the iterator does not support remove, set, and add.
- Distinguish a snapshot of the list structure from the mutable state of the objects inside.
- Evaluate write costs and choose the right use case.

## 2. Snapshot semantics of the iterator

When calling iterator() on CopyOnWriteArrayList, the iterator holds a snapshot of the backing array at the time of creation. That snapshot does not change throughout the lifetime of the iterator.

Suppose the initial list is:

```text
[A, B]
```

A reader thread creates an iterator, then a writer thread adds C and removes A. The current list becomes [B, C], but the iterator created earlier still traverses [A, B].

| Point in time | Current list | Iterator created before changes |
| --- | --- | --- |
| Initial | [A, B] | Not created yet |
| Create iterator it | [A, B] | Snapshot [A, B] |
| Add C | [A, B, C] | Still [A, B] |
| Remove A | [B, C] | Still [A, B] |
| Create new iterator it2 | [B, C] | it2 sees [B, C] |

This provides a stable traversal: the consumer does not have to handle the backing array changing between two calls to next(). The old iterator does not see elements added after it was created and may still return elements that have been removed from the current list.

### 2.1. Modifying the list does not update old iterators

Example:

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

public class SnapshotIteratorDemo {
    public static void main(String[] args) {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<String>();
        names.add("An");
        names.add("Binh");

        Iterator<String> snapshot = names.iterator();

        names.add("Chi");
        names.remove("An");

        System.out.println("Current list: " + names);

        System.out.print("Old snapshot: ");
        while (snapshot.hasNext()) {
            System.out.print(snapshot.next() + " ");
        }

        System.out.println();
        System.out.println("New iterator: " + names.iterator().next());
    }
}
```

Illustrative output:

```text
Current list: [Binh, Chi]
Old snapshot: An Binh
New iterator: Binh
```

The snapshot iterator was created before the two update operations, so it still holds An and Binh. The new iterator was created after the updates, so it reads the new state.

### 2.2. The snapshot is determined when calling iterator()

The snapshot is not determined when calling hasNext() or next(). The crucial moment is when iterator() is called:

```java
Iterator<String> it = names.iterator(); // Chụp trạng thái tại đây

names.add("New");

while (it.hasNext()) {
    System.out.println(it.next()); // Không thấy "New"
}
```

A for-each loop on CopyOnWriteArrayList also uses an iterator. The snapshot is taken when the loop begins and the iterator is created:

```java
for (String name : names) {
    // Duyệt snapshot của names tại lúc iterator được tạo.
}
```

If you need to see new updates, create a new iterator or start a new traversal.

## 3. The iterator is not fail-fast when the list changes

Iterators of many standard collections such as ArrayList have a fail-fast mechanism: when they detect that the collection structure was modified outside the iterator during traversal, they may throw ConcurrentModificationException. This mechanism primarily helps detect programming bugs; it is not a synchronization mechanism and does not guarantee detecting every race.

The iterator of CopyOnWriteArrayList uses its own snapshot, so adding to or removing from the list after creating the iterator does not cause that iterator to throw ConcurrentModificationException merely because of those updates.

| Characteristic | ArrayList Iterator | CopyOnWriteArrayList Iterator |
| --- | --- | --- |
| Traversed state | Collection state may be modified during traversal | Snapshot at the time of iterator creation |
| Structural updates from another thread | ArrayList is not thread-safe; may cause races or fail-fast | Iterator continues traversing the old snapshot |
| Sees elements added after iterator creation? | No snapshot semantics; behavior under concurrent modification is unsafe | No |
| Sees elements removed after iterator creation? | No safety guarantee under concurrent modification | Old iterator may still return those elements |
| Can throw ConcurrentModificationException due to list updates after iterator creation? | Possible | Not because of those updates |
| Can the iterator modify the collection? | Supports some modification operations per the iterator contract | remove() is not supported |

Do not interpret "not fail-fast" as "every kind of access is automatically safe." The snapshot guarantee applies only to the iterator of this collection. Other business operations and the internal state of elements still need to be designed with synchronization.

## 4. Snapshot iterators do not support modifying the list

The iterator of CopyOnWriteArrayList does not support modifying the collection through the iterator. The following calls throw UnsupportedOperationException:

- Iterator.remove().
- ListIterator.remove().
- ListIterator.set(E).
- ListIterator.add(E).

Example:

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

public class SnapshotIteratorReadOnlyDemo {
    public static void main(String[] args) {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<String>();
        values.add("one");
        values.add("two");

        Iterator<String> iterator = values.iterator();
        iterator.next();

        try {
            iterator.remove();
        } catch (UnsupportedOperationException ex) {
            System.out.println("Snapshot iterator is read-only");
        }

        System.out.println(values); // [one, two]
    }
}
```

If you need to update the list, call methods on the collection such as add, remove, set, or addIfAbsent. Those operations create a new structural version; existing iterators still keep their old snapshots.

## 5. ListIterator and Spliterator also have snapshots

listIterator() of CopyOnWriteArrayList also traverses a snapshot at the time of creation. It supports bidirectional reading and index access within the snapshot, but modification operations such as add, set, and remove are not supported.

Example:

```java
import java.util.ListIterator;
import java.util.concurrent.CopyOnWriteArrayList;

public class SnapshotListIteratorDemo {
    public static void main(String[] args) {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<String>();
        values.add("A");
        values.add("B");

        ListIterator<String> iterator = values.listIterator();
        values.add("C");

        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }
        // Chỉ in A và B.
    }
}
```

The Spliterator of CopyOnWriteArrayList also reflects a snapshot and reports the characteristics IMMUTABLE, ORDERED, SIZED, SUBSIZED. This is useful for traversal and splitting read work; it does not mean the element objects are deep-copied or immutable.

## 6. Why is copy-on-write suited for read-heavy, write-rare workloads?

The idea of copy-on-write is not to modify the backing array currently being used by readers. When an operation changes the structure of the list:

1. The collection creates a new array containing the post-update state.
2. The write operation applies the change to the new array.
3. The collection publishes the new array as the current state.
4. Old iterators continue referencing the previous snapshot; new iterators receive the new state.

As a result, readers can traverse the snapshot array without having to lock the list for the entire duration of traversal. Read operations are generally cheap and do not require locking during traversal; in exchange, write operations incur copying overhead.

### 6.1. Update cost

When a list has n elements, an add, remove, or replace operation that alters the structure usually needs to create a new array holding the element references. The time and memory cost for a single update is therefore usually proportional to the list size.

If multiple writers update concurrently:

- Write operations must coordinate to publish a consistent state.
- Array copying can create allocation and garbage collection pressure.
- Writers may contend on the update path.
- Live snapshot iterators may keep old arrays and their element references alive longer.

CopyOnWriteArrayList is not an optimal choice for large lists with continuous additions/removals or write-heavy workloads.

### 6.2. Adding multiple elements in one operation

If you need to add a group of elements, addAll(collection) is generally more reasonable than calling add() repeatedly because a batch operation can create a new version in a single update. However, copying still incurs a cost proportional to the existing elements and the added elements.

Do not turn copy-on-write into a work queue. If producers continuously enqueue and consumers continuously dequeue, each structural change may have to copy the array; BlockingQueue is usually more appropriate.

## 7. The list snapshot is a shallow snapshot

A very important point: CopyOnWriteArrayList copies the **array of references**, not a deep copy of each object.

Example:

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

public class ShallowSnapshotDemo {
    static final class User {
        String status;

        User(String status) {
            this.status = status;
        }
    }

    public static void main(String[] args) {
        User user = new User("ACTIVE");
        CopyOnWriteArrayList<User> users =
                new CopyOnWriteArrayList<User>();
        users.add(user);

        Iterator<User> snapshot = users.iterator();

        user.status = "DISABLED";

        User fromSnapshot = snapshot.next();
        System.out.println(fromSnapshot.status); // DISABLED
    }
}
```

The iterator holds a reference to the same User object. Changing user.status does not alter the array structure, yet it can be observed through the reference in the snapshot if appropriate visibility mechanisms exist; if two threads read and write concurrently without synchronization, this can be a data race.

Therefore:

- The snapshot protects the stability of **the positions and element references in the list**.
- The snapshot does not make element objects immutable.
- The collection does not automatically lock fields inside elements.
- If multiple threads mutate an object, use immutable objects, volatile, atomics, or appropriate locks.

For configuration data, an easy-to-reason-about design is to create a new immutable object and replace the element in the list, rather than mutating multiple fields of an object to which readers hold references.

## 8. Memory consistency when publishing elements

CopyOnWriteArrayList has memory consistency effects according to the contract of concurrent collections: actions in a thread prior to placing an object into the list happen-before actions subsequent to the access or removal of that same element from the list in another thread.

This supports publishing initialized objects:

1. The producer creates the object and sets its fields.
2. The producer adds the object to CopyOnWriteArrayList.
3. The reader retrieves that element from the list.
4. The reader is guaranteed to see operations that occurred before the object was placed into the list according to the API's happens-before relation.

This contract does not cover field modifications that occur **after** the object has been placed into the list. If a writer modifies the object after publication while a reader reads the same field, a separate synchronization mechanism is needed.

Do not confuse memory consistency effects with deep immutability: the collection safely publishes the initial state, but it does not automatically make stored objects thread-safe.

## 9. Real-world scenario: listener list

An application often has many listeners registered to receive events. Event firing happens frequently, while registration/unregistration happens less often. This is a suitable case for CopyOnWriteArrayList.

```java
import java.util.concurrent.CopyOnWriteArrayList;

public class EventBus {
    public interface Listener {
        void onEvent(String event);
    }

    private final CopyOnWriteArrayList<Listener> listeners =
            new CopyOnWriteArrayList<Listener>();

    public boolean register(Listener listener) {
        if (listener == null) {
            throw new NullPointerException("listener");
        }
        return listeners.addIfAbsent(listener);
    }

    public boolean unregister(Listener listener) {
        return listeners.remove(listener);
    }

    public void publish(String event) {
        for (Listener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
```

publish() traverses a snapshot. If a listener is registered after the iterator for the current publish call was created, that listener will participate starting from the next traversal. If a listener is removed after the snapshot was created, it may still be invoked in the currently running publish call.

This is an important semantic of unregistration: unregister() prevents the listener from appearing in new snapshots, but it does not guarantee that no callback is currently running or that no callback from a previously created snapshot will occur.

If business logic requires that once unregister() returns, absolutely no callbacks are running, a stronger lifecycle protocol is needed, such as a synchronized active flag, an in-flight callback counter, and waiting for quiescence. Simply removing the element from CopyOnWriteArrayList is not enough to guarantee that.

### 9.1. Why use addIfAbsent?

If you write:

```java
if (!listeners.contains(listener)) {
    listeners.add(listener);
}
```

two threads can both check and see that the listener does not exist yet and then both add it. The sequence of checking and adding is not a single atomic operation.

Use:

```java
listeners.addIfAbsent(listener);
```

to perform the check and add under the contract of a single collection method. If a duplicate-free set of listeners is needed as a data structure, CopyOnWriteArraySet can be considered.

## 10. When should and shouldn't you use CopyOnWriteArrayList?

| Workload characteristic | Suitability | Reason |
| --- | --- | --- |
| Listener list read on every event, infrequent registration | Suitable | Stable snapshot traversal, rare writes |
| Small configuration list read very frequently | Suitable if changes are rare | Readers do not need to lock for the entire traversal |
| Subscriber list of a dispatcher | Suitable if subscriber count is moderate and updates are rare | Snapshot for each dispatch |
| Producer–consumer queue with continuous adds/removes | Not suitable | Every modification incurs copying cost |
| Large list with many writers | Usually not suitable | Array copying and write contention are expensive |
| Need the iterator to see new updates immediately mid-traversal | Not suitable | The iterator intentionally keeps the old snapshot |
| Need safe updates to fields inside elements | Not sufficient | The collection does not make elements thread-safe |

If you need a key-based shared map, consider ConcurrentHashMap. If you need work exchange with blocking/waiting, consider BlockingQueue. If you need a read-heavy and write-rare list, CopyOnWriteArrayList is a more natural choice.

## 11. Common mistakes

| Mistake or assumption | Correct behavior |
| --- | --- |
| The iterator will see elements added after the iterator was created | The snapshot does not change; create a new iterator to see the new state |
| An old iterator will skip elements removed from the list | An old iterator can still return elements in the snapshot |
| No ConcurrentModificationException means no races anywhere | Only list structural traversal has a snapshot; element fields can still race |
| iterator.remove() will update the list | Snapshot iterators do not support remove; call methods on the list |
| Snapshot is a deep copy | Only the reference array is copied; objects inside are still shared |
| Every list read is one shared snapshot | Each iterator has its own snapshot; multiple get() calls can observe different versions |
| Removing a listener means running callbacks stop immediately | Previously created snapshots may still invoke the listener |
| Copy-on-write is good for all concurrent collections | High write cost; suitable for read-heavy/write-rare workloads |
| contains() then add() guarantees no duplicates | Two separate calls have a race; use addIfAbsent() |

## 12. Self-check exercises

1. Create a CopyOnWriteArrayList containing A and B. Create an iterator, add C, then remove A. What does the old iterator return? What does a new iterator return?
2. Why does the iterator of CopyOnWriteArrayList not need to throw ConcurrentModificationException when the list is modified after iterator creation?
3. Try calling remove() on the iterator and set() on the list iterator. Explain the exception received.
4. Create a mutable User class, add an object to the list, then create an iterator. Modify a field of the object afterward. Why can the iterator still see the new field?
5. Analyze the cost when a list has 100,000 elements and the application adds/removes thousands of times per second.
6. Write a listener registry with register, unregister, and publish. Describe whether a listener removed after a snapshot is created can still be called during that publish pass.
7. Why is addIfAbsent() more suitable than a sequence of contains() followed by add() when multiple threads register listeners?
8. A requirement needs to guarantee no more callbacks after unregister() returns. Why is a snapshot iterator insufficient and what additional protocol is needed?

## 13. Principles for applying in modern Java

- Use CopyOnWriteArrayList for small/medium lists that are frequently read and rarely updated.
- Treat iterators and list iterators as snapshots created at the time the iterator is called.
- Do not expect old iterators to reflect additions, removals, or replacements occurring afterward.
- Do not call collection-modifying methods through a snapshot iterator.
- Remember that the snapshot is shallow: elements are still shared objects.
- Use immutable objects or separate synchronization if elements have mutable state.
- Use addIfAbsent() when duplicate-free registration in a single operation is needed.
- Clearly define listener unregistration semantics if in-flight callbacks have business significance.
- Choose BlockingQueue, ConcurrentHashMap, or another collection when the workload calls for a different data structure.

## References

- [Java SE 25 API – CopyOnWriteArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html) — snapshot iterators, copy-on-write write operations, and memory consistency effects.
- [Java SE 25 API – CopyOnWriteArrayList.iterator()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html#iterator()) — iterator traversing a snapshot at creation time and not supporting modification.
- [Java SE 25 API – CopyOnWriteArrayList.listIterator()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html#listIterator()) — bidirectional list iterator over a snapshot.
- [Java SE 25 API – CopyOnWriteArrayList.spliterator()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html#spliterator()) — spliterator characteristics of a snapshot.
- [Java SE 25 API – CopyOnWriteArraySet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArraySet.html) — concurrent set based on copy-on-write.
- [Java SE 25 API – Package java.util.concurrent](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html) — memory consistency effects of concurrent collections.
