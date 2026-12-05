# Risks of Mutating Comparison Keys After Insertion

`PriorityQueue<E>` organizes elements using a **heap**, based on natural ordering (`Comparable`) or a provided `Comparator`. The heap guarantees the element at the head of the queue is the smallest element under the comparison rule. However, this structure only maintains the right order when **the key used for comparison does not change while the element remains in the queue**.

If an object is added to `PriorityQueue` and then a field affecting `compareTo()` or `Comparator` is modified, the heap **does not automatically reorder itself**. Results of `peek()` or subsequent `poll()` calls may no longer be the right priority element under the new value. This is a critical risk when using `PriorityQueue` to schedule jobs, manage tickets, or process tasks with changing priorities.

This lesson belongs to the **Queue and PriorityQueue** chapter of module `JAVA_VERSION_JAVA5`. The content focuses on root causes, prevention, and update strategies that remain appropriate in modern Java.

## 1. The heap relies on an ordering invariant

With `PriorityQueue`, the head element (head) is the smallest element by natural ordering or comparator. The heap structure only needs to guarantee the relation between a node and its child nodes; **the entire internal array is not necessarily fully sorted**.

For example, if the convention is that a smaller `priority` number means a job needs earlier processing:

```java
PriorityQueue<Task> queue =
    new PriorityQueue<>(Comparator.comparingInt(t -> t.priority));
```

When adding a `Task`, the queue uses the `priority` value at insertion time to place the element in the appropriate slot. If `priority` changes afterward, the stored position is not automatically adjusted.

Heap state illustration:

```text
Trước khi thay đổi khóa:

          A(1)
         /    \
      B(4)    C(3)

Head = A(1), đúng vì 1 là giá trị nhỏ nhất.

Sau khi sửa A.priority = 9 mà không remove/add lại:

          A(9)
         /    \
      B(4)    C(3)

Head vẫn có thể là A(9), dù C(3) mới là phần tử cần đứng đầu.
```

The figure above illustrates a heap-invariant violation. Real structures may have more elements and a different shape, yet the root cause is the same: **mutating comparison data does not trigger a heap-adjustment operation**.

## 2. Bug example: modifying priority while the object is inside the queue

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class MutablePriorityDemo {
    static final class Task {
        final String id;
        int priority;

        Task(String id, int priority) {
            this.id = id;
            this.priority = priority;
        }
    }

    public static void main(String[] args) {
        Queue<Task> tasks = new PriorityQueue<>(
            Comparator.comparingInt(task -> task.priority)
        );

        Task report = new Task("report", 1);
        Task backup = new Task("backup", 4);
        Task cleanup = new Task("cleanup", 3);

        tasks.offer(report);
        tasks.offer(backup);
        tasks.offer(cleanup);

        report.priority = 9; // Lỗi: khóa so sánh đổi khi report còn trong heap

        System.out.println(tasks.peek().id);
        // Có thể vẫn là "report", dù priority hiện tại là 9.
    }
}
```

`PriorityQueue` does not track every field mutation of an object. The comparator is only invoked during queue operations that require comparisons, such as adding or removing elements. It is not automatically re-invoked when the program assigns `report.priority = 9`.

**Consequence:** you cannot rely on `peek()` or `poll()` to guarantee the element currently has the smallest key according to mutated values. The `PriorityQueue` API documentation also warns that behavior is undefined if an element is modified in a way that affects comparisons while still inside the queue.

## 3. Comparators must rely on stable keys while elements are stored

The problem does not only arise when an object's field is mutated. A comparator can also depend on **external state**:

```java
// Không nên: thứ tự phụ thuộc vào biến cấu hình có thể thay đổi.
Comparator<Task> comparator =
    Comparator.comparingInt(task ->
        task.priority + currentPenalty(task));
```

If `currentPenalty(task)` changes with configuration, time, system state, or external data, the comparison outcome for the same pair of elements can also change even though the objects were not modified.

A comparator suitable for `PriorityQueue` should have these properties:

1. **Stable while the element stays in the heap:** attributes used for comparison do not change during that interval.
2. **Consistent:** comparison results must obey the `Comparable`/`Comparator` contract, including antisymmetry and transitivity.
3. **Side-effect free:** does not mutate elements, does not write business data, and does not depend on how many times the comparator is called.
4. **Independent of volatile state outside the queue:** if priority policy changes, update entries using an intentional strategy.

### Avoid subtraction in comparators

Do not write:

```java
Comparator<Task> byPriority =
    (left, right) -> left.priority - right.priority;
```

Integer subtraction can overflow when two values lie near opposite ends of the `int` range, flipping the comparison outcome. Use:

```java
Comparator<Task> byPriority =
    Comparator.comparingInt(task -> task.priority);
```

Or:

```java
Comparator<Task> byPriority =
    (left, right) -> Integer.compare(left.priority, right.priority);
```

These approaches avoid overflow bugs from subtraction. However, they **do not solve key mutability**; `priority` must still remain stable while the element is in the heap.

## 4. Best approach when possible: use immutable objects and keys

If business logic does not strictly require changing the priority of an already-queued job, design the comparison key as `final`. When a new priority is needed, create a new entry.

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class ImmutableTaskDemo {
    static final class Task {
        final String id;
        final int priority;
        final long sequence;

        Task(String id, int priority, long sequence) {
            this.id = id;
            this.priority = priority;
            this.sequence = sequence;
        }
    }

    public static void main(String[] args) {
        Queue<Task> tasks = new PriorityQueue<>(
            Comparator.comparingInt((Task t) -> t.priority)
                .thenComparingLong(t -> t.sequence)
        );

        tasks.offer(new Task("backup", 4, 1));
        tasks.offer(new Task("report", 1, 2));
        tasks.offer(new Task("cleanup", 3, 3));

        while (!tasks.isEmpty()) {
            Task task = tasks.poll();
            System.out.println(task.id + ": " + task.priority);
        }
    }
}
```

In the example:

- `priority` and `sequence` are `final`, unable to change after creating `Task`.
- The comparator always reads the exact same key throughout the entry's lifetime.
- `sequence` is the secondary criterion to determine order when two tasks share the same priority.
- To change priority, create a new entry with the new key and replace the old entry following the application's update flow.

Immutable design simplifies both testing and synchronization. If a business object needs to mutate many attributes, you can separate it from an **immutable scheduling entry**: the entry holds `id`, `priority`, `sequence`, and a reference to the job identifier, while business state is managed elsewhere.

## 5. If mutating priority is mandatory: remove, mutate, then re-add

With a `PriorityQueue` used in a single thread, or when all operations are guarded by the same lock, you can update in three steps:

1. Remove the element from the queue while it still has the old key.
2. Mutate the field affecting the comparator.
3. Re-add the element so the heap orders it by the new key.

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class UpdatePriorityDemo {
    static final class Task {
        final String id;
        int priority;

        Task(String id, int priority) {
            this.id = id;
            this.priority = priority;
        }
    }

    static void updatePriority(
            Queue<Task> queue, Task task, int newPriority) {
        if (!queue.remove(task)) {
            throw new IllegalArgumentException(
                "Task không còn trong hàng đợi: " + task.id
            );
        }

        task.priority = newPriority;
        queue.offer(task);
    }

    public static void main(String[] args) {
        Queue<Task> tasks = new PriorityQueue<>(
            Comparator.comparingInt(task -> task.priority)
        );

        Task report = new Task("report", 1);
        Task backup = new Task("backup", 4);
        Task cleanup = new Task("cleanup", 3);

        tasks.offer(report);
        tasks.offer(backup);
        tasks.offer(cleanup);

        updatePriority(tasks, report, 9);

        while (!tasks.isEmpty()) {
            Task task = tasks.poll();
            System.out.println(task.id + ": " + task.priority);
        }
        // cleanup: 3
        // backup: 4
        // report: 9
    }
}
```

`PriorityQueue`'s `remove(Object)` searches for the element using `equals`, which has linear `O(n)` cost. Then `offer` inserts the entry into the heap under the new key, typically costing `O(log n)`. Total update cost this way is typically `O(n)`.

### Conditions for the update approach to be correct

- Must remove **before modifying the key**. Modifying first and then calling `remove` can leave the heap structure with a broken invariant in the meantime, and finding the element may fail or behave weirdly if `equals` also depends on the changed key.
- `equals` should be based on a stable identifier (such as an immutable `id`), not on a mutable priority field.
- If multiple entries can be equal under `equals`, `remove(task)` removes only one matching element; a unique identifier per entry is needed to update the right element.
- Do not allow another thread to call `peek`, `poll`, `offer`, or update the same queue between the three steps.

The example above uses a `Task` object without overriding `equals`, so identity comparison is by reference. In real applications, if overriding `equals`/`hashCode`, keep them stable and based on an immutable ID.

## 6. Concurrent updates: the lock must cover the entire workflow

`PriorityQueue` is **not thread-safe**. Synchronizing `remove` and `offer` separately is insufficient if another thread can read or take an element in between. The entire remove–mutate–add sequence must run under **the same lock**, and every other operation on the queue must obey the same convention.

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public final class SynchronizedScheduler {
    static final class Task {
        final String id;
        int priority;

        Task(String id, int priority) {
            this.id = id;
            this.priority = priority;
        }
    }

    private final Object lock = new Object();
    private final Queue<Task> queue = new PriorityQueue<>(
        Comparator.comparingInt(task -> task.priority)
    );

    public void submit(Task task) {
        synchronized (lock) {
            queue.offer(task);
        }
    }

    public Task takeNext() {
        synchronized (lock) {
            return queue.poll();
        }
    }

    public void changePriority(Task task, int newPriority) {
        synchronized (lock) {
            if (!queue.remove(task)) {
                throw new IllegalArgumentException("Task không có trong queue");
            }
            task.priority = newPriority;
            queue.offer(task);
        }
    }
}
```

The `lock` protects both the queue structure and the `priority` field during the update. However, this is only true if **no code holds a reference to `Task` and mutates `priority` outside the lock**. Encapsulate mutable fields and provide a single update method inside the class owning the queue.

If multiple threads need to wait for jobs, `PriorityBlockingQueue` can be chosen, though you must understand the limitation in the next section. Thread safety of queue methods does not automatically turn element-field mutation into an atomic operation.

## 7. `PriorityBlockingQueue` also does not auto-detect key mutations

`PriorityBlockingQueue` supports safe concurrent insertions and removals across queue methods. However, it is still heap-backed and **does not monitor whether the application mutates element fields** after insertion.

Thus, the following snippet remains risky:

```java
PriorityBlockingQueue<Task> queue = new PriorityBlockingQueue<>(
    11, Comparator.comparingInt(task -> task.priority)
);

Task task = new Task("job-1", 1);
queue.offer(task);
task.priority = 100; // Queue không tự sắp xếp lại.
```

The internal lock of `PriorityBlockingQueue` protects the queue's own operations, not modifications to objects held by the application. In particular, do not assume you can lock the queue's internals externally to make a remove–mutate–offer sequence atomic.

Handling directions:

- Use immutable entries and replace the old entry with a new entry.
- Use an external lock wrapping all business read/write operations if you control all consumers and producers.
- Use a version/lazy invalidation mechanism to skip outdated entries.
- If key updates are very frequent and efficient decrease-key/increase-key operations are needed, consider an application-managed indexed heap or a dedicated scheduler.

## 8. Lazy invalidation pattern: enqueue new version and skip old entries

When you do not want to search for and delete old entries from the heap on every update, a common strategy is **never mutating queued entries**. Instead:

1. Each update creates a new, immutable entry carrying `id`, `priority`, and `version`.
2. A registry stores the current version for each `id`.
3. When a consumer takes an entry out, it only processes entries whose version matches the registry.
4. Older entries with lower versions are treated as stale and skipped.

Data flow illustration:

```text
Task X, priority 8, version 1  -----> PriorityQueue
          |
          | cập nhật priority
          v
Task X, priority 2, version 2  -----> PriorityQueue

Registry:
X -> version 2

Khi poll:
  entry X/version 1 -> stale, bỏ qua
  entry X/version 2 -> current, xử lý
```

This pattern is useful when removing an old entry from the heap is costly or inconvenient. In exchange, the queue can accumulate many stale entries; a cleanup policy or cap on outstanding versions is needed when updates are continuous.

### Illustrative example with `PriorityBlockingQueue`

The snippet below uses a lock for updating the registry and inserting entries, while consumers use `take()` to wait. Entries in the heap are immutable:

```java
import java.util.Comparator;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.PriorityBlockingQueue;
import java.util.concurrent.atomic.AtomicLong;

public class VersionedScheduler {
    static final class Entry {
        final String id;
        final int priority;
        final long version;

        Entry(String id, int priority, long version) {
            this.id = id;
            this.priority = priority;
            this.version = version;
        }
    }

    private final PriorityBlockingQueue<Entry> queue =
        new PriorityBlockingQueue<>(
            11, Comparator.comparingInt(entry -> entry.priority)
                .thenComparingLong(entry -> entry.version)
        );

    private final ConcurrentHashMap<String, Long> currentVersions =
        new ConcurrentHashMap<>();

    private final AtomicLong sequence = new AtomicLong();
    private final Object updateLock = new Object();

    public void update(String id, int priority) {
        synchronized (updateLock) {
            long version = sequence.incrementAndGet();
            currentVersions.put(id, version);
            queue.offer(new Entry(id, priority, version));
        }
    }

    public Entry takeCurrent() throws InterruptedException {
        while (true) {
            Entry entry = queue.take();
            Long current = currentVersions.get(entry.id);
            if (current != null && current.longValue() == entry.version) {
                return entry;
            }
            // Entry cũ hoặc đã bị hủy: bỏ qua và tiếp tục chờ.
        }
    }
}
```

This is an illustrative pattern for a simple scheduler; a production system needs cancellation, error handling, registry cleanup, load limits, and interruption-handling policies for consumers. `updateLock` ensures two updates for the same ID do not write the registry out of order. Checking version prevents consumers from processing stale entries that have been superseded.

If a consumer takes the current entry right as a new update is happening, the application must define a clear **commit point**: whether an entry already handed to a consumer is considered running and no longer subject to priority changes. Versioning only filters stale entries still sitting in the queue; it does not automatically recall work already pulled by a consumer.

## 9. When should an indexed heap be built?

The remove–mutate–add strategy is simple, yet `PriorityQueue`'s `remove(Object)` requires linear search. If a system has very many elements and continuous priority updates, `O(n)` cost each time can become a bottleneck.

An **indexed priority queue** additionally maintains a mapping from ID/handle to the element's position in the heap. When a key changes:

1. Look up the element's position via the index table.
2. Update the key.
3. Sift-up or sift-down from that position.
4. Update the indices of swapped elements.

If implemented properly, updates can achieve `O(log n)` instead of scanning `O(n)`. However, standard Java `PriorityQueue` **does not provide handles or decrease-key/increase-key APIs**. To get this capability, you must use another library or implement it yourself and thoroughly test heap/index invariants.

Do not write a custom indexed heap just for a handful of priority updates. Measure actual load first; for many applications, immutable entries and remove/reinsert are already simple and safe enough.

## 10. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Modifying a field used in the comparator while element is in queue | Heap is not reordered; head may be wrong | Use immutable keys or remove before mutating then re-add |
| Comparator reads mutable configuration or time | Ordering shifts even if object was not modified | Snapshot keys into entry at enqueue time |
| Calling `remove(task)` after mutating key | Invariant violated during search and issues arise if `equals` depends on key | Remove while key is still old, then mutate |
| `equals`/`hashCode` depend on mutable priority | Entry identity changes with key, hard to remove right element | Use immutable ID |
| Comparator uses integer subtraction | Integer overflow can corrupt ordering | `Integer.compare` or `Comparator.comparingInt` |
| Assuming equal-priority elements follow FIFO | `PriorityQueue` does not guarantee stability on ties | Add `sequence` as tie-breaker |
| Using `PriorityBlockingQueue` but mutating objects externally | Queue is thread-safe yet element keys change unhandled by heap | Immutable entries, versioning, or external locking |
| Locking only `remove` and `offer`, not whole sequence | Consumer may interleave during update | Use the same lock for all related operations |
| Calling `poll()` expecting heap to self-heal after key mutation | Other elements may still sit in wrong positions | Rebuild heap from current entries or replace queue |

## 11. Design and review checklist

- **Identify the key:** which fields and data does the comparator rely on, and can they change during the entry's lifetime?
- **Prefer immutability:** whenever possible, store comparison keys in `final` fields of the entry.
- **Update with procedure:** if forced to use mutable objects, remove before mutating and re-add after mutating.
- **Stable identity:** `equals`/`hashCode` should not depend on mutable priority fields.
- **Contract-compliant comparator:** no integer overflow, no side effects, consistent, and does not read volatile state.
- **Explicit tie-breaker:** add sequence or stable ID if business logic requires order among equal-priority elements.
- **Complete synchronization:** all producers, consumers, and update operations must obey the same locking rules when using a non-thread-safe queue.
- **Assess cost:** `remove(Object)` is `O(n)`; if updating continuously, consider lazy invalidation or an indexed heap.
- **Do not confuse thread-safe with mutable-safe:** `PriorityBlockingQueue` protects queue operations but does not auto-detect field mutations on elements.

## 12. Practice exercises

### Exercise 1: Predict the bug

```java
class Job {
    final String id;
    int priority;

    Job(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }
}

PriorityQueue<Job> jobs = new PriorityQueue<>(
    Comparator.comparingInt(job -> job.priority)
);

Job a = new Job("A", 1);
Job b = new Job("B", 5);
jobs.offer(a);
jobs.offer(b);
a.priority = 10;
System.out.println(jobs.peek().id);
```

**Question:** Can we guarantee `peek()` returns `"B"`?

**Answer:** No. `PriorityQueue` does not automatically adjust the heap when `a.priority` changes. The head may still be A even though B now has a smaller key. Remove A while priority is still 1, update to 10, then re-add.

### Exercise 2: Choose a safe comparator

Given two integers `left.priority` and `right.priority`. Which options avoid integer overflow?

```java
// A
(left, right) -> left.priority - right.priority

// B
Comparator.comparingInt(task -> task.priority)

// C
(left, right) -> Integer.compare(left.priority, right.priority)
```

**Answer:** B and C. Both compare in ascending order without using overflow-prone subtraction. Keys must still stay stable while the entry sits in the queue.

### Exercise 3: Choose an update strategy

A scheduler has 20,000 jobs whose priorities rarely change. Which strategy is easiest to maintain?

**Hint:** use immutable entries; on rare updates, remove the old entry and insert a new entry. No need to build a custom indexed heap without performance evidence demanding it.

### Exercise 4: Frequent updates

A system updates priorities thousands of times per second and must avoid linear search cost.

**Hint:** measure load and consider versioned entries/lazy invalidation or an indexed priority queue with handles. If using lazy invalidation, monitor stale entry counts and have a cleanup strategy.

## 13. Rules to apply in modern Java

1. View `PriorityQueue` as a heap ordered by comparator, not a list that automatically tracks object mutations.
2. **Do not modify comparison keys while the element is in the heap.** Prefer immutable entries.
3. If keys must change, remove while the key is old, mutate, then re-offer; ensure `equals` uses a stable identifier.
4. When multiple threads are involved, synchronize the entire update process and all related operations, or choose an immutable-entry model for concurrent queues.
5. With continuous updates, consider versioning/lazy invalidation or an indexed heap; evaluate cost and complexity before implementing.
6. Comparators must be consistent, side-effect free, avoid integer subtraction, and include a tie-breaker when business logic requires deterministic order.

The core risk does not lie in `PriorityQueue` itself, but in **comparison keys changing after the heap has arranged element positions**. Keeping keys immutable or updating through an explicit workflow preserves priority order, avoids hard-to-reproduce bugs, and makes schedulers easier to test.
