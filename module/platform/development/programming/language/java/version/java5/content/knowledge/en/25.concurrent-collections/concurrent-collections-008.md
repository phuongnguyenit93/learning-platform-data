# CopyOnWriteArrayList and Write-Time Copying Overhead

## 1. Context and Objectives

`CopyOnWriteArrayList<E>` is a thread-safe implementation of `List` in `java.util.concurrent`. Its defining design characteristic is that **every update creates a new array containing the new state of the list**. Reader threads can access the current array, while writer threads prepare and publish a new copy.

`CopyOnWriteArrayList` was introduced in Java 5 and remains useful in modern Java when a list is read very frequently but modified relatively rarely, such as a list of listeners, observers, handlers, or shared configuration.

This strategy trades write and memory overhead for simple reads and snapshot iterators. Every addition, removal, or replacement of an element may require copying an array whose size is proportional to the number of existing elements. Therefore, it is not the default choice for every list shared among multiple threads.

After this lesson, you can:

- Explain the copy-on-write mechanism and why write operations are expensive.
- Understand snapshot iterators and why they do not see updates made after they are created.
- Use `addIfAbsent` to add non-duplicate elements in a single atomic operation.
- Distinguish the safety of the list structure from the safety of the objects stored inside.
- Choose `CopyOnWriteArrayList` for read-heavy, write-rare workloads and identify when another structure should be used.
- Estimate the impact of array copying, write contention, and memory retained by old iterators.

## 2. The Copy-on-Write Mechanism

The list holds elements in an internal array. When a writer thread wants to modify the list, the implementation creates a new array, applies the change to the new copy, and then publishes that array for other threads to read.

Conceptual example:

~~~text
Trạng thái ban đầu:
Mảng A: [red] [green] [blue]
                 ^
          các luồng đọc

Một luồng thêm "yellow":
1. Tạo mảng B mới
2. Sao chép phần tử từ A sang B
3. Ghi phần tử mới vào B
4. Công bố B làm trạng thái hiện tại

Sau cập nhật:
Mảng A: [red] [green] [blue]          <- iterator cũ vẫn có thể giữ A
Mảng B: [red] [green] [blue] [yellow] <- các lần đọc mới thấy B
~~~

Key points:

- Write operations are coordinated with an internal lock to prevent two writers from overwriting each other's state.
- Each structural modification operation publishes a new array.
- Normal read operations obtain the current array state; they do not have to wait for a writer to finish copying in a way that locks the entire list for every read.
- Created iterators hold a reference to the array at the time the iterator was created.

This describes the mechanism of the standard implementation. Applications should rely on the API contract for thread safety and snapshot iterators, not on field names or internal details of a specific JDK version.

## 3. Cost of Write Operations

Suppose the list currently has `n` elements. When adding an element, the implementation needs to create a new array with enough space and copy the existing elements. The time and memory cost for a single write is therefore typically `O(n)`.

| Operation | Cost characteristics |
| --- | --- |
| `get(index)` | Read by index, typically `O(1)`. |
| `size()` | Read length of current array, `O(1)`. |
| `contains(value)` | Linear search, typically `O(n)`. |
| `add(value)` | Creates a new array and copies existing elements, typically `O(n)`. |
| `set(index, value)` | Creates a new array to replace an element, typically `O(n)`. |
| `remove(index)` | Creates a new array and copies remaining elements, typically `O(n)`. |
| `addIfAbsent(value)` | Searches for the element and, if absent, creates a new array; cost is typically `O(n)`. |

If the list has `n` elements and the application calls `add` individually `m` times, the total number of elements copied can grow arithmetically, approximately `O(mn + m^2)` as the size increases. When adding a group of elements, `addAll(collection)` is usually more efficient than calling `add` repeatedly because a single bulk update can create one new array for the entire group.

### 3.1. Memory and Garbage Collection

During a write, the old array and the new array can coexist. Only when no thread holds the old array can the garbage collector reclaim it.

This has several consequences:

- Frequent writes create many temporary arrays and increase allocation/GC pressure.
- Large lists cause each update to copy many references.
- Long-lived iterators can retain old arrays and their elements longer than expected.
- Multiple writers updating concurrently must wait for each other at the write coordination mechanism.

A snapshot iterator does not necessarily copy an extra array when created; it holds a reference to the current array. However, as the list continues to change, the old iterator still retains the previous version's array until the iterator is no longer referenced.

## 4. Initialization and Basic Operations

You can create an empty list or initialize it from a collection:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<String>();

names.add("An");
names.add("Binh");
names.add("Chi");

List<String> initial = Arrays.asList("red", "green", "blue");
CopyOnWriteArrayList<String> colors =
        new CopyOnWriteArrayList<String>(initial);
~~~

Characteristics of the list:

- Preserves the insertion order of elements.
- Allows duplicate elements.
- Allows `null` values.
- Supports index-based access like a regular `List`.
- Thread-safe for operations on the list structure.

Allowing `null` differs from `ConcurrentHashMap` and `BlockingQueue`. Even though the API allows it, consider whether `null` should be used as business data; explicit values usually make code easier to understand.

Update example:

~~~java
names.add("Dung");
names.set(0, "Anh");
names.remove("Binh");
names.remove(0);

String first = names.get(0);
int count = names.size();
~~~

Each list-modifying operation is a separate update. If multiple independent write calls must form a single business change, an application-level synchronization protocol must be designed.

## 5. Snapshot Iterator

This is the most important characteristic of `CopyOnWriteArrayList`. The created iterator traverses over **a snapshot of the array at the time the iterator was created**:

~~~java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<String>();
names.add("An");
names.add("Binh");

Iterator<String> iterator = names.iterator();

names.add("Chi");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

The iterator above only sees `An` and `Binh`. The element `Chi` was added after the iterator was created, so it does not appear in that traversal. A new iterator created after the update will see `Chi`.

### 5.1. Does Not Throw ConcurrentModificationException on Concurrent Updates

The snapshot iterator does not depend on the array currently being updated. Therefore, another thread can add or remove elements while the current thread is traversing without the iterator throwing `ConcurrentModificationException` solely due to those updates.

This does not mean the iterator always reflects the latest state. It intentionally traverses a stable old version to avoid locking the list for the entire duration of traversal.

### 5.2. Iterator Does Not Support Modifying the List

The `Iterator` and `ListIterator` of `CopyOnWriteArrayList` do not support modifying operations through the iterator:

- `iterator.remove()` throws `UnsupportedOperationException`.
- `listIterator.add(...)` throws `UnsupportedOperationException`.
- `listIterator.set(...)` throws `UnsupportedOperationException`.

If you need to modify the list, call the methods on the list itself. The iterator continues holding the original snapshot; create a new iterator if you need to traverse the new version.

### 5.3. Snapshot Is a Reference Snapshot, Not a Deep Copy

The iterator stores an array of **element references** at the time of creation. It does not deep-copy each object.

~~~java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

final class User {
    private volatile String displayName;

    User(String displayName) {
        this.displayName = displayName;
    }

    String displayName() {
        return displayName;
    }

    void rename(String value) {
        displayName = value;
    }
}

CopyOnWriteArrayList<User> users =
        new CopyOnWriteArrayList<User>();
User user = new User("Lan");
users.add(user);

Iterator<User> snapshot = users.iterator();
user.rename("Lan Nguyen");
~~~

The iterator still holds the same `user` object. When calling the getter, it can see the new name because the object's state was modified separately and the field in the example is `volatile`. If a mutable field lacks synchronization, reading/writing the object can still suffer a data race. Copy-on-write only protects the list's array and element mapping; it does not make the objects inside immutable or thread-safe.

## 6. Adding Without Duplicates Using addIfAbsent

The following pattern has a race condition:

~~~java
CopyOnWriteArrayList<String> listeners =
        new CopyOnWriteArrayList<String>();
String listener = "metrics";

if (!listeners.contains(listener)) {
    listeners.add(listener);
}
~~~

Two threads can both check and see that the listener does not exist yet, and then both add it. `CopyOnWriteArrayList` provides `addIfAbsent` to combine checking and adding into a single operation:

~~~java
boolean added = listeners.addIfAbsent(listener);
if (added) {
    System.out.println("Đã đăng ký listener");
}
~~~

`addIfAbsent` returns `true` if the element was added, and `false` if an equal element according to `equals` already exists. The check-and-add is coordinated atomically with concurrent updates on the list.

If you need to add multiple non-duplicate elements, you can use `addAllAbsent(collection)`. This method returns the number of new elements added and avoids adding elements already present according to the list's equality rules.

Note: "non-duplicate" here is based on `equals`, not necessarily the same object by the `==` operator. Implement `equals`/`hashCode` consistently with the identity semantics of the listener or element.

## 7. Practical Example: Listener List

`CopyOnWriteArrayList` fits a listener registry when:

- Events are published very frequently.
- Listeners register or unregister relatively rarely.
- Each event publication can use a snapshot of the listener list at the time traversal starts.

Java 5 compatible example:

~~~java
import java.util.concurrent.CopyOnWriteArrayList;

interface EventListener {
    void onEvent(String event);
}

final class EventBus {
    private final CopyOnWriteArrayList<EventListener> listeners =
            new CopyOnWriteArrayList<EventListener>();

    public boolean register(EventListener listener) {
        if (listener == null) {
            throw new IllegalArgumentException("listener must not be null");
        }
        return listeners.addIfAbsent(listener);
    }

    public boolean unregister(EventListener listener) {
        return listeners.remove(listener);
    }

    public void publish(String event) {
        for (EventListener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
~~~

When `publish` begins traversing, the iterator holds a snapshot of the current listeners. If a listener is unregistered during traversal, it may still receive the current event if it was already in the snapshot. A newly registered listener during traversal is typically only seen in a later publish call that creates a new iterator.

If the business requirement is "unregistration must take effect even for an in-progress publish," you need to add an active state or a separate synchronization mechanism for the listener. A snapshot iterator only guarantees the stability of the traversal; it does not provide a mechanism to revoke an ongoing callback.

In the example above, an exception from one listener can escape `publish` and prevent subsequent listeners from being called. If each listener needs error isolation, catch exceptions around each invocation and record errors according to the event bus policy.

## 8. Bulk Operations and Batch Updates

When multiple elements need to be modified, prefer a single bulk method instead of multiple separate writes:

~~~java
import java.util.Arrays;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> values =
        new CopyOnWriteArrayList<String>();

values.addAll(Arrays.asList("A", "B", "C", "D"));
values.removeAll(Arrays.asList("B", "D"));
values.addAllAbsent(Arrays.asList("C", "E", "F"));
~~~

A single `addAll` call can create one new array and copy the entire group of elements in one update. If replaced by multiple `add` calls, each addition can create a new array, causing more copies and allocations.

In Java 8+, the list also supports operations such as `removeIf`, `replaceAll`, and `sort`. They are still list-modifying operations and incur copy-on-write overhead; only use them when updates are infrequent and creating a new snapshot is appropriate.

Do not treat bulk operations as a transaction across multiple separate calls. One bulk call is one API operation, but a sequence of multiple method calls on the list can still be interleaved by other threads.

## 9. Memory Consistency and Publication

`CopyOnWriteArrayList` has a memory consistency effect: actions in a thread prior to placing an object into the list happen-before actions subsequent to the access or removal of that object from the list in another thread.

Example:

~~~java
import java.util.concurrent.CopyOnWriteArrayList;

final class TaskConfig {
    String endpoint;
    int timeoutMillis;
}

CopyOnWriteArrayList<TaskConfig> configs =
        new CopyOnWriteArrayList<TaskConfig>();

TaskConfig config = new TaskConfig();
config.endpoint = "https://service.example";
config.timeoutMillis = 1500;
configs.add(config);

// Luồng khác:
TaskConfig received = configs.get(0);
System.out.println(received.endpoint);
System.out.println(received.timeoutMillis);
~~~

A reader thread that receives the object through the list will see the initialization writes that occurred before adding the object to the list. This is a publication guarantee for the initial state.

If, after adding, one thread continues to modify `config.timeoutMillis` while another thread reads it, those changes are not automatically protected by the list. Use immutable objects, `volatile` fields, locks, or appropriate concurrent data types for mutable state.

## 10. When Should and Shouldn't You Use CopyOnWriteArrayList?

| Workload characteristic | Assessment |
| --- | --- |
| Very many reads/traversals, few additions/removals | Suitable. |
| Rarely changing listener list, frequent event publishing | Very suitable with snapshot iteration. |
| Need stable traversal without locking the list during traversal | Suitable. |
| Large list with frequent additions/removals | Unsuitable due to constant array copying. |
| Multiple writers updating simultaneously | May suffer write-lock contention and create many copies. |
| Mutable elements updated by multiple threads | Requires separate synchronization for element objects. |
| Need iterator to see all latest updates immediately | Unsuitable; the iterator is a snapshot. |
| Need a producer-consumer queue or blocking operations | Use an appropriate `BlockingQueue` implementation. |

Other alternatives:

- `ConcurrentLinkedQueue` when a non-blocking queue with many add/poll operations is needed and indexed access is not required.
- `ConcurrentHashMap` when data is a key-value mapping and needs updates by key.
- `Collections.synchronizedList` when you want a regular list protected by a monitor; when traversing, synchronize on the wrapper per its contract.
- An immutable list swapped via a `volatile` or atomic reference when the application wants to manage configuration snapshots itself.

Do not choose a structure based solely on the word "concurrent" in its name. Determine the read/write ratio, list size, snapshot requirements, acceptable latency, and how mutable objects are handled.

## 11. Common Mistakes

| False assumption | Reality |
| --- | --- |
| The iterator sees all latest updates. | The iterator holds a snapshot of the array at the time it was created. |
| A snapshot iterator is a deep copy. | It holds an array of references to objects; mutable objects can still change. |
| No `ConcurrentModificationException` means the iterator is always up to date. | It does not throw on concurrent updates, but still traverses an old snapshot. |
| `iterator.remove()` safely updates the list. | The snapshot iterator does not support remove/set/add; use methods on the list. |
| Writes are as cheap as reads. | Each write operation typically creates a new array and copies elements, costing O(n). |
| Multiple `add` calls are equivalent to `addAll`. | Multiple adds can create multiple copies; bulk operations usually reduce the number of copies. |
| `contains` then `add` guarantees uniqueness. | Two separate operations have a race; use `addIfAbsent`. |
| A thread-safe list means objects inside are thread-safe. | Only the list structure is protected; mutable objects need a separate mechanism. |

## 12. Self-Check Exercises

**Question 1.** An iterator is created when the list contains A and B. Then a thread adds C. Does the old iterator see C?

**Answer:** No. The iterator holds a snapshot at creation time; only a new iterator created after the update sees C.

**Question 2.** Why does `add` on `CopyOnWriteArrayList` typically cost O(n)?

**Answer:** Because the write operation creates a new array and copies the existing elements before publishing the new state.

**Question 3.** Does `CopyOnWriteArrayList` allow duplicate elements and null?

**Answer:** Yes. It is a List so it allows duplicate elements; this implementation also allows null.

**Question 4.** Why shouldn't `contains` followed by `add` be used to register a unique listener?

**Answer:** Another thread can interleave between the two calls; use `addIfAbsent` to check and add in a single atomic operation.

**Question 5.** Does the snapshot iterator deep-copy objects in the list?

**Answer:** No. It holds a snapshot of the reference array; mutable objects still require separate synchronization.

**Question 6.** Why is `CopyOnWriteArrayList` suitable for a listener registry?

**Answer:** Listeners are typically registered/unregistered far less often than events are published; the snapshot iterator allows stable traversal without locking the list during callbacks.

**Question 7.** When a list is large and has many writes per second, should `CopyOnWriteArrayList` continue to be used?

**Answer:** Usually no. Array copying overhead and writer contention can be high; choose another concurrent structure suited to the required operations.

## Key Takeaway

`CopyOnWriteArrayList` maintains a snapshot array and publishes a new array after each write operation. Reading and traversal suit read-heavy, write-rare workloads; the iterator holds a snapshot at creation time so it does not see subsequent updates and does not throw `ConcurrentModificationException` simply because a writer modifies the list. In exchange, adding, removing, or replacing typically costs `O(n)` due to array copying, creates memory/GC pressure, and causes writers to contend. Use `addIfAbsent` instead of `contains` followed by `add`; remember that the list only protects its structure and element publication, and does not make mutable objects inside inherently thread-safe.

### References

- [Java SE API — `CopyOnWriteArrayList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): copy-on-write, snapshot iterator, add/remove operations, and memory consistency.
- [Java SE API — `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): list and iterator contracts.
- [Java SE API — `ConcurrentLinkedQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): concurrent queue option when the workload has many updates.
- [Java SE API — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent map option for updates by key.
