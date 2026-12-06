# Time Complexity of Insertion, Polling, and Lookup

## 1. Lesson objectives

In Java, `Queue<E>` represents a contract for operating on a queue; whereas `PriorityQueue<E>` is a heap-based implementation of a **priority**-ordered queue. Two concepts are frequently confused: being called a "queue" does not mean every operation costs `O(1)`, and being called a "priority queue" does not mean any arbitrary element can be searched in `O(log n)`.

Practical questions:

- If millions of prioritized tasks need to be added, how much does `offer` cost?
- If only needing to know the highest-priority task, should `peek` or `poll` be used?
- If needing to check whether a task is in the queue or cancel a task by identifier, are `contains` and `remove(Object)` fast?
- When should `PriorityQueue`, `ArrayDeque`, `TreeSet`, or a combined structure be chosen?
- When multiple threads operate concurrently, is complexity still the only concern?

This lesson focuses on **the time complexity of insertion, polling, and lookup**, while distinguishing interface guarantees from implementation characteristics. `PriorityQueue`, together with Generics and `Queue`, became an important foundation starting in Java 5, and these principles still apply to modern Java.

**Upfront conclusion:** With `java.util.PriorityQueue`, typically `offer/add` and `poll/remove()` have `O(log n)` heap complexity; `peek/element` and `size` are `O(1)`; `contains` and `remove(Object)` are `O(n)`. Underlying array-expansion cost can make a specific insertion incur an extra `O(n)`, so amortized analysis and allocation characteristics must be understood.

## 2. Reading complexity notation in context

Let `n` be the number of elements **currently present** in the data structure.

| Notation | Meaning | Example |
|---|---|---|
| `O(1)` | Cost does not grow with `n` in the analytical model | Reading the head of the heap with `peek()` |
| `O(log n)` | Cost grows with the number of levels of a balanced tree | Sifting an element up/down in a binary heap |
| `O(n)` | May have to scan elements sequentially | Searching for an element by `equals` |
| `O(n log n)` | Commonly appears when sorting or sequentially draining `n` elements from a heap | Draining all elements with `poll()` |

This is **asymptotic complexity**, not actual wall-clock time measured in milliseconds. An expensive comparator, number of memory allocations, element size, CPU cache, and GC all affect real runtime.

When saying `PriorityQueue`'s `offer` is `O(log n)`, we are analyzing the **heap adjustment** part. Because `PriorityQueue` uses a resizable storage structure, an insertion coinciding with array expansion may have to copy `O(n)` references. In ordinary usage, this expansion cost is amortized across many insertions; the heap complexity of the operation itself remains `O(log n)`.

## 3. Queue is an interface: there is no single complexity table for all queues

The `java.util.Queue<E>` interface defines operations to insert, retrieve, and inspect the head of a queue. It **does not** dictate that every implementation must use a linked list, circular array, or heap.

```java
import java.util.ArrayDeque;
import java.util.PriorityQueue;
import java.util.Queue;

Queue<Integer> fifo = new ArrayDeque<>();
Queue<Integer> byPriority = new PriorityQueue<>();

fifo.offer(30);
fifo.offer(10);
fifo.offer(20);

byPriority.offer(30);
byPriority.offer(10);
byPriority.offer(20);

System.out.println(fifo.poll());       // 30: vào trước, ra trước
System.out.println(byPriority.poll()); // 10: nhỏ nhất theo thứ tự tự nhiên
```

Both variables share the interface type `Queue<Integer>`, yet **ordering semantics** and **complexity** of each operation differ.

- `ArrayDeque` suits a single-threaded FIFO queue, operating at both ends at typically `O(1)` amortized cost.
- `PriorityQueue` prioritizes the head element by natural ordering or a `Comparator`, adjusting the heap in `O(log n)`.
- Concurrent queue implementations like `PriorityBlockingQueue` add synchronization and waiting-for-data characteristics.

**Rule:** To analyze performance, you must know the concrete implementation, not merely read the `Queue` interface name.

## 4. Six easily confused Queue methods

`Queue` provides three pairs of operations with similar meanings that differ on failure:

| Need | Value-reporting method | Exception-throwing method on failure |
|---|---|---|
| Add element | `offer(e)` returns `boolean` | `add(e)` may throw `IllegalStateException` if capacity-bounded and unable to add |
| Retrieve and remove queue head | `poll()` returns `null` if empty | `remove()` throws `NoSuchElementException` if empty |
| Inspect queue head only | `peek()` returns `null` if empty | `element()` throws `NoSuchElementException` if empty |

With `PriorityQueue` which is capacity-unbounded by contract, `offer` and `add` have the same insertion behavior with respect to heap order; non-capacity errors, such as invalid elements, can still cause exceptions.

```java
import java.util.PriorityQueue;
import java.util.Queue;

Queue<Integer> queue = new PriorityQueue<>();

System.out.println(queue.peek()); // null
System.out.println(queue.poll()); // null

queue.offer(4);
queue.offer(1);
queue.offer(3);

System.out.println(queue.element()); // 1
System.out.println(queue.remove());  // 1
System.out.println(queue.poll());    // 3
```

**Do not confuse no-arg `remove()` with `remove(Object)`:** the first removes the **queue head**, the second searches for and deletes **one element using equality comparison**. The two operations have very different complexities in `PriorityQueue`.

## 5. PriorityQueue uses a binary heap, not a sorted list

The JDK's `PriorityQueue` is represented by a **priority heap**. Under the common min-heap interpretation:

- The value at the **root** is the head element by priority order.
- Each parent node does not come after its children under the comparator: with ascending natural order, `parent <= child`.
- There is no requirement that every element at a higher level be smaller than every element at a lower level.
- There is no requirement that the entire backing array be sorted in ascending order.

Example of a valid heap:

```text
                 2
             /       \
            5         4
           / \       / \
          9   7     8   6

Mảng biểu diễn heap có thể là:
[2, 5, 4, 9, 7, 8, 6]
```

Looking at the array, `5` sits before `4` even though `4` is smaller than `5`. This **does not violate the heap property**, because the two elements are siblings, not parent-child.

For a 0-indexed heap array, index relations:

```text
parent(i)     = (i - 1) / 2  (lấy phần nguyên, i > 0)
leftChild(i)  = 2 * i + 1
rightChild(i) = 2 * i + 2
```

The tree is nearly complete, about `log2(n)` tall. Adding or removing the root only needs to restore the heap property along a single path up/down of at most roughly `O(log n)` levels, instead of re-sorting all elements.

**Key takeaway:** A heap optimizes **accessing the highest-priority element**, not **finding an arbitrary element by value**.

## 6. Inserting elements: offer(e) and add(e) are O(log n) for heap operations

When adding a new element, the heap usually places it at the last position and **sifts it up** (*sift up*) if it precedes its parent node according to `Comparator` or `Comparable`.

Example:

```text
Heap ban đầu:
            2
          /   \
         5     4
        / \
       9   7

Thêm giá trị 1 ở cuối:
            2
          /   \
         5     4
        / \   /
       9   7 1

Đẩy 1 lên qua 4, rồi qua 2:
            1
          /   \
         5     2
        / \   /
       9   7 4
```

In the worst case, the element travels from a leaf to the root: roughly `O(log n)` comparisons/swaps or reference moves.

```java
import java.util.PriorityQueue;

PriorityQueue<Integer> pq = new PriorityQueue<>();

pq.offer(9);
pq.offer(3);
pq.offer(7);
pq.offer(1);

System.out.println(pq.peek()); // 1
```

### 6.1. Distinguishing heap complexity from capacity-growth cost

`PriorityQueue` stores elements in a resizable container. If on some `offer` the storage area is full, the system must allocate larger memory and copy references before re-adjusting the heap.

- **Heap adjustment:** at most `O(log n)` comparisons under a constant-cost comparator model.
- **When array expansion occurs:** can add `O(n)` cost for allocation/copying.
- **Many consecutive insertions:** expansion cost is amortized across the sequence of operations (*amortized*); `offer` is usually analyzed as `O(log n)`.

Do not write "every `offer` call is guaranteed to run in `O(log n)` including allocation cost". For latency-sensitive systems, measure and consider choosing an appropriate initial capacity:

```java
int expectedCount = 50_000;
PriorityQueue<Integer> pq = new PriorityQueue<>(expectedCount);
```

This is the **initial capacity**, not a hard cap on element count. If the element count exceeds it, the queue can still continue expanding.

## 7. Polling the highest-priority element: poll() and remove() are O(log n)

The head element sits at the root position. When calling `poll()` or no-arg `remove()` on a non-empty queue, the heap:

1. Saves the root element to return.
2. Moves the last element into the root position.
3. Decrements heap size.
4. Pushes the new element at the root down along the branch with appropriate priority (*sift down*) to restore the heap property.

```text
Trước khi poll:
            1
          /   \
         5     2
        / \   /
       9   7 4

Lấy 1, đưa 4 về gốc:
            4
          /   \
         5     2
        / \
       9   7

Đổi chỗ 4 và 2:
            2
          /   \
         5     4
        / \
       9   7
```

The cost of repairing the heap depends on tree height: `O(log n)`. Taking `k` elements by repeated `poll()` costs at most `O(k log n)` relative to current size; taking all `n` elements is roughly `O(n log n)`.

```java
import java.util.PriorityQueue;

PriorityQueue<Integer> pq = new PriorityQueue<>();
pq.offer(9);
pq.offer(4);
pq.offer(1);
pq.offer(7);

while (!pq.isEmpty()) {
    System.out.println(pq.poll());
}
// 1
// 4
// 7
// 9
```

`poll()` **removes** the element; do not use it to "preview" if the task is not ready to be processed. To inspect without removing, use `peek()`.

## 8. Inspecting the head only: peek() and element() are O(1)

In a heap, the highest-priority element is always at the root, i.e., the first position of the storage area. Therefore `peek()` and `element()` do not need to traverse the tree or reorganize the heap: basic access cost is `O(1)`.

```java
import java.util.PriorityQueue;

PriorityQueue<Integer> pq = new PriorityQueue<>();
pq.offer(20);
pq.offer(5);
pq.offer(12);

System.out.println(pq.peek()); // 5
System.out.println(pq.peek()); // 5, queue không đổi
System.out.println(pq.size()); // 3
System.out.println(pq.poll()); // 5, queue giảm còn 2
```

Remember:

- `peek()` returns `null` when empty.
- `element()` throws `NoSuchElementException` when empty.
- `size()` is `O(1)` because the queue maintains an element count.
- `isEmpty()` is also a simple check, requiring no search.

**Selection tip:** When needing to repeatedly check the highest priority before deciding whether to execute, use `peek()`. Only call `poll()` when actually deciding to remove the element from the queue.

## 9. Searching for an element: contains(Object) is O(n)

This is the part most prone to confusion. Some people assume that because a heap is a binary tree, searching for a value must take `O(log n)`. That is **false** for a heap.

A binary search tree maintains a strong enough ordering invariant to decide whether to go left or right when searching for a key. A binary heap only guarantees the **parent-child** relation, so knowing the root is smallest **does not** indicate which branch an arbitrary value lies in.

Heap example:

```text
           1
         /   \
        3     2
       / \   / \
      8   7 6   5

Tìm 7:
- Gốc 1 không cho biết 7 nằm bên trái hay bên phải.
- Nút 3 không chỉ ra duy nhất nhánh có 7.
- Có thể cần kiểm tra từng phần tử.
```

In `PriorityQueue`, `contains(Object target)` searches by `equals` relation against elements in the queue. Worst case needs to inspect up to `n` elements: `O(n)`.

```java
import java.util.PriorityQueue;

PriorityQueue<String> pq = new PriorityQueue<>();
pq.offer("urgent");
pq.offer("normal");
pq.offer("low");

System.out.println(pq.contains("normal")); // true
System.out.println(pq.contains("missing")); // false
```

**In practice:** If every request calls `contains` on a queue with hundreds of thousands of elements, linear complexity can become a bottleneck even though `offer` and `poll` are quite fast.

### 9.1. contains uses equals, not the comparator to search by key

`Comparator` or `Comparable` determines **priority order**. Meanwhile, `contains` and `remove(Object)` look up objects by **equality**, typically relying on `equals`; they do not perform an ordered search using the comparator.

For example, two tasks with the same priority yet different IDs are **two distinct objects**:

```java
record Task(String id, int priority) {}

PriorityQueue<Task> pq = new PriorityQueue<>(
        java.util.Comparator.comparingInt(Task::priority));

pq.offer(new Task("A", 10));
pq.offer(new Task("B", 10));

System.out.println(pq.contains(new Task("A", 10))); // true
System.out.println(pq.contains(new Task("C", 10))); // false
```

Here `record` (Java 16+) generates `equals` based on the `id` and `priority` components. The illustrative snippet is designed for modern Java, not Java 5 source. Even when the comparator treats two tasks as equal by `priority`, `contains` still distinguishes them thanks to `equals`.

## 10. Removing the head differs from removing an arbitrary element

The name `remove` is easy to confuse because it has two signatures:

| Syntax | Purpose on PriorityQueue | Typical heap complexity |
|---|---|---|
| `remove()` | Removes and returns **queue head** | `O(log n)`; throws exception if empty |
| `poll()` | Removes and returns **queue head** | `O(log n)`; returns `null` if empty |
| `remove(Object value)` | Searches for and deletes **one element equal to value** | `O(n)` |
| `contains(Object value)` | Searches by equality, does not remove | `O(n)` |

When executing `remove(Object)`:

1. The structure must **find the element** (potentially `O(n)`).
2. Once the position is found, it replaces it with a suitable element and repairs the heap (`O(log n)`).
3. Total cost `O(n + log n) = O(n)`.

```java
import java.util.PriorityQueue;

PriorityQueue<Integer> pq = new PriorityQueue<>();
pq.offer(8);
pq.offer(2);
pq.offer(5);
pq.offer(9);

boolean removed = pq.remove(Integer.valueOf(8));
System.out.println(removed);   // true
System.out.println(pq.peek()); // 2

int head = pq.remove();        // Xóa đầu queue, không phải tìm giá trị 8.
System.out.println(head);      // 2
```

**Overload warning:** `remove(Integer.valueOf(8))` clearly expresses the intent to delete **the value 8**. With `PriorityQueue<Integer>`, `remove(8)` also selects `remove(Object)` because there is no `remove(int index)` method; yet with APIs like `List<Integer>`, writing `remove(8)` can instead be interpreted as removing by index. Writing explicitly when teaching or refactoring code prevents confusion across collections.

If canceling tasks by ID happens continuously, using `PriorityQueue` alone is usually insufficient.

## 11. Summary table of PriorityQueue complexity

Assume `n` is the number of elements and comparison has constant cost in the standard model.

| Operation | Typical complexity | Explanation |
|---|---|---|
| `offer(e)`, `add(e)` | `O(log n)` for heap | `sift up`; occasionally incurs `O(n)` cost due to array expansion |
| `poll()`, `remove()` | `O(log n)` | Extract root, `sift down` |
| `peek()`, `element()` | `O(1)` | Access root |
| `size()`, `isEmpty()` | `O(1)` | Read size state |
| `contains(o)` | `O(n)` | Search by `equals` |
| `remove(o)` | `O(n)` | Linear scan plus heap repair |
| Traversal by iterator | `O(n)` for one pass | **No priority-order guarantee** |
| Drain all via `poll()` | `O(n log n)` | Sequential extraction and heap repair |
| Build heap from `n` existing elements via heapify | `O(n)` | Adjusts upward from internal nodes, unlike inserting one by one |

**Note on heap construction:** When the *bottom-up heapify* algorithm applies, building a heap from an existing array/collection achieves `O(n)`. A series of `n` independent `offer` calls is normally evaluated as `O(n log n)`. The complexity of specific constructors also depends on the initialization path and data source, so check the API if optimizing startup is a key requirement.

The memory complexity of a `PriorityQueue` holding `n` elements is `O(n)` references and heap allocation, excluding the memory of the referenced objects themselves.

## 12. Comparing PriorityQueue with ArrayDeque and an ordered structure

| Structure | `offer/add` at appropriate position | Retrieve head | `peek` | Arbitrary lookup | Suitable scenario |
|---|---|---|---|---|---|
| `PriorityQueue` | `O(log n)` for heap | `O(log n)` | `O(1)` | `O(n)` | Continuously retrieving highest-priority element |
| `ArrayDeque` used as FIFO | `O(1)` amortized | `O(1)` amortized | `O(1)` | `O(n)` | First-in, first-out queue |
| `TreeSet` | `O(log n)` | Retrieve+remove smallest via `pollFirst()`: `O(log n)` | `first()`: `O(log n)` | `O(log n)` by comparison order | Need ordered set and key-based lookup/removal |

**Do not treat the structures above as fully interchangeable:**

- `TreeSet` is a `Set`: if the comparator considers two elements equal (`compare(a,b) == 0`), the second element **is not added as another record**. `PriorityQueue` permits multiple elements with the same priority.
- `TreeSet.contains` uses comparison logic via `Comparator`/`Comparable`, not necessarily `equals`, so the comparator must be designed consistently with key uniqueness.
- `ArrayDeque` is usually the sensible choice when only FIFO is needed, without priority.
- Both regular `PriorityQueue` and `ArrayDeque` are **not thread-safe** when multiple threads mutate the same queue without coordination.

Do not use `TreeSet` just because the table lists `contains = O(log n)` if the problem must store multiple tasks with the same priority without an ID-distinguishing rule.

## 13. Practical example: task queue by priority level

Consider tasks with an ID and priority level, where **larger** numbers mean higher priority. `PriorityQueue` by default retrieves the **smallest element**, so a reversed comparator is required.

```java
import java.util.Comparator;
import java.util.PriorityQueue;

public class TaskQueueDemo {
    record WorkItem(String id, int priority) {}

    public static void main(String[] args) {
        PriorityQueue<WorkItem> queue = new PriorityQueue<>(
                Comparator.comparingInt(WorkItem::priority).reversed());

        queue.offer(new WorkItem("report", 3));
        queue.offer(new WorkItem("incident", 10));
        queue.offer(new WorkItem("backup", 1));

        System.out.println(queue.peek().id()); // incident

        while (!queue.isEmpty()) {
            WorkItem next = queue.poll();
            System.out.println(next.id() + ": " + next.priority());
        }
        // incident: 10
        // report: 3
        // backup: 1
    }
}
```

The demo uses `record` (Java 16+) to create immutable task objects. If studying only Java 5 APIs, you can replace it with a class having `private final` fields. The `PriorityQueue` mechanism and complexities remain unchanged.

**Do not misunderstand:** a reversed comparator changes **which element sits at the head**, rather than turning `contains` into an indexed lookup or reducing `offer` to `O(1)`.

### 13.1. Comparator determines what "highest priority" means

- `new PriorityQueue<Integer>()`: queue head is the **smallest number**.
- `new PriorityQueue<>(Comparator.reverseOrder())`: queue head is the **largest number**.
- `new PriorityQueue<>(Comparator.comparingInt(WorkItem::priority))`: queue head is the task with the smallest `priority`.
- `...reversed()`: queue head is the task with the largest `priority`.

Each call to `offer` or `poll` may perform several comparisons using the comparator. If the comparator accesses the network, reads files, or performs expensive computations, actual cost will no longer stay close to the `O(log n)` analysis based on simple comparisons. Comparators should be **fast, stable, deterministic, and side-effect minimal**.

## 14. Elements with equal priority: no FIFO guarantee

`PriorityQueue` is **not a stable queue** in the sense that equal-priority items always exit in exact insertion order. When the comparator produces an equal result for two elements, the JDK does not guarantee which element will stand at the head.

```java
import java.util.Comparator;
import java.util.PriorityQueue;

record Job(String id, int priority) {}

PriorityQueue<Job> jobs = new PriorityQueue<>(
        Comparator.comparingInt(Job::priority));

jobs.offer(new Job("first", 2));
jobs.offer(new Job("second", 2));

// Không được khẳng định jobs.poll().id() luôn là "first".
```

If business logic requires **priority first, FIFO within equal priority**, add an increasing secondary key:

```java
import java.util.Comparator;
import java.util.PriorityQueue;

public class StablePriorityDemo {
    record Job(String id, int priority, long order) {}

    public static void main(String[] args) {
        Comparator<Job> byPriorityThenOrder =
                Comparator.comparingInt(Job::priority)
                          .reversed()
                          .thenComparingLong(Job::order);

        PriorityQueue<Job> jobs = new PriorityQueue<>(byPriorityThenOrder);
        jobs.offer(new Job("first", 5, 1L));
        jobs.offer(new Job("second", 5, 2L));
        jobs.offer(new Job("urgent", 9, 3L));

        while (!jobs.isEmpty()) {
            System.out.println(jobs.poll().id());
        }
        // urgent
        // first
        // second
    }
}
```

In a real application, `order` must be unique and increase in task receipt order to preserve FIFO behavior on ties; if multiple threads generate sequence numbers, `AtomicLong` or an appropriate synchronization mechanism can be used.

Adding a secondary key does not change the `O(log n)` heap complexity nature, provided the comparator runs in constant time.

## 15. Iterating and printing PriorityQueue does not mean a sorted list

A common mistake:

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(7);
queue.offer(1);
queue.offer(5);
queue.offer(3);

for (Integer item : queue) {
    System.out.println(item);
}
```

**Do not deduce** that a `for-each` loop always prints `1, 3, 5, 7`. `PriorityQueue`'s iterator **does not guarantee following priority order**. Different orders may appear depending on the heap layout.

To process in priority order, use `poll`:

```java
while (!queue.isEmpty()) {
    System.out.println(queue.poll());
}
```

However, this operation **empties the queue**. If you need to keep the original queue intact, there are two simple ways:

**Approach A — copy the queue and poll the copy:**

```java
PriorityQueue<Integer> copy = new PriorityQueue<>(queue);
while (!copy.isEmpty()) {
    System.out.println(copy.poll());
}
```

**Approach B — copy elements to a List and sort with the matching comparator:**

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> sorted = new ArrayList<>(queue);
sorted.sort(queue.comparator()); // null nghĩa là thứ tự tự nhiên.

System.out.println(sorted);
```

`List.sort` has existed since Java 8 and remains suitable in modern Java. Both approaches incur roughly `O(n)` extra memory and `O(n log n)` ordering cost. With a custom comparator, use the exact comparator of the queue to express the same priority; order of tied elements is still not guaranteed automatically.

## 16. When a task must be looked up or canceled by ID very frequently

Suppose an internal scheduler has a queue containing one million tasks. External callers send cancellation requests by ID thousands of times per second.

If using only `PriorityQueue<Task>`:

```java
Task target = new Task("job-123", 10);
boolean found = queue.contains(target); // O(n)
boolean removed = queue.remove(target); // O(n)
```

The example assumes `Task` has `equals/hashCode` consistent with the lookup key meaning. If it is an ordinary class not overriding `equals`, creating `new Task(...)` will not automatically match the old element.

When **ID lookup** is frequently required, you can combine:

- `PriorityQueue` to retrieve the highest-priority task.
- `HashMap<ID, Task>` to look up tasks by ID in `O(1)` average time.

Yet merely adding a `HashMap` **does not make `queue.remove(task)` `O(1)`**: the heap still must find the position within its own structure. A matching strategy is needed.

### 16.1. Option A: lazy invalidation (marking as expired)

Instead of removing from the heap immediately, store the valid state of tasks in a map. Each heap element carries a unique `version` or identifier. When needing to cancel or update:

1. Update the map so the old record becomes **stale**.
2. Do not scan the heap to find and remove the old record.
3. When `peek/poll` sees an expired record at the head, discard it with `poll` and continue.
4. When inserting a new record, use `offer` with the updated priority key.

A compact pattern for tasks with unique `id`:

```java
import java.util.Comparator;
import java.util.HashMap;
import java.util.Map;
import java.util.PriorityQueue;

public class LazyTaskQueue {
    record Entry(String id, int priority, long version) {}

    private final PriorityQueue<Entry> heap = new PriorityQueue<>(
            Comparator.comparingInt(Entry::priority)
                      .reversed()
                      .thenComparingLong(Entry::version));

    private final Map<String, Long> currentVersion = new HashMap<>();
    private long nextVersion = 0;

    public void upsert(String id, int priority) {
        long version = ++nextVersion;
        currentVersion.put(id, version);
        heap.offer(new Entry(id, priority, version));
    }

    public void cancel(String id) {
        currentVersion.remove(id);
    }

    public Entry pollValid() {
        while (!heap.isEmpty()) {
            Entry candidate = heap.poll();
            Long expected = currentVersion.get(candidate.id());

            if (expected != null
                    && expected.longValue() == candidate.version()) {
                currentVersion.remove(candidate.id());
                return candidate;
            }
        }
        return null;
    }
}
```

Usage example:

```java
LazyTaskQueue queue = new LazyTaskQueue();
queue.upsert("A", 2);
queue.upsert("B", 5);
queue.upsert("A", 8); // Bản A(priority=2) cũ hết hiệu lực.
queue.cancel("B");

System.out.println(queue.pollValid().id()); // A với priority=8
System.out.println(queue.pollValid());      // null
```

Advantage: `cancel` only updates the map, and `upsert` adds to the heap in `O(log n)` (plus `O(1)` average map operation). Stale elements are gradually discarded when they surface at the head.

Important limitations:

- The heap may temporarily hold **many stale records**, so `heap.size()` does not necessarily equal the number of valid tasks.
- A single `pollValid` call may discard many stale records, no longer `O(log n)` for every individual call.
- A periodic cleanup/heap-rebuild strategy is needed if the stale ratio grows high.
- The example is for **a single thread** only; concurrent usage requires proper synchronization.
- `nextVersion` assumes `long` does not overflow during the example's lifetime; very long-lived systems need a safe ID/version policy.

This is a common heap-based design solution, **not** a built-in feature of `PriorityQueue`.

### 16.2. Option B: indexed heap if truly fast updates/removals are needed

A specialized structure can maintain:

- A heap array holding tasks.
- A `Map<ID, Integer>` pointing from ID to position in the heap.
- Whenever two nodes swap, update both positions in the map.

Then ID lookup is `O(1)` average, deleting an element at a known position costs `O(log n)` heap repair, and updating priority costs `O(log n)`. However, standard Java `PriorityQueue` **does not expose an API for updating internal indices**. Doing this requires a suitable library or a custom implementation with careful testing of invariants and duplicate ID cases.

## 17. Mutating priority of an object already in the heap is a subtle mistake

`PriorityQueue` **does not automatically reorganize the heap** when a field inside an element changes.

Example causing wrong ordering:

```java
import java.util.Comparator;
import java.util.PriorityQueue;

class MutableJob {
    final String id;
    int priority;

    MutableJob(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }
}

PriorityQueue<MutableJob> queue = new PriorityQueue<>(
        Comparator.comparingInt(job -> job.priority));

MutableJob first = new MutableJob("A", 10);
MutableJob second = new MutableJob("B", 20);

queue.offer(first);
queue.offer(second);

second.priority = 1; // Không kích hoạt sift up!
System.out.println(queue.peek().id);
// Không được kỳ vọng chắc chắn là "B"; heap có thể chưa được sửa.
```

The heap property is maintained **when operating on the queue**, not automatically updated upon mutations of any mutable object.

To avoid this:

1. Prefer **immutable priority keys**, such as `record WorkItem(String id, int priority)`.
2. When priority must change, you can `remove(old)` then `offer(updated)`, though `remove(Object)` costs `O(n)`.
3. If updates are frequent, consider **lazy invalidation** or an **indexed heap**.
4. Do not use comparators depending on time-varying values, network state, or mutable external data without rebuilding the heap.

This is a **correctness** issue, not just performance: a high-priority task might fail to be retrieved on time.

## 18. Other limitations affecting structure selection

### 18.1. Null is not accepted

`PriorityQueue` does not allow `null` elements. Using `null` as "no work" is solely a return signal from `peek` and `poll` when empty, not a valid element:

```java
PriorityQueue<String> queue = new PriorityQueue<>();

// Ném NullPointerException:
// queue.offer(null);
```

### 18.2. Elements must be comparable

If no comparator is passed, elements must be compatible with natural ordering (`Comparable`). When they are incomparable, insertion can cause `ClassCastException`.

```java
record Event(String id, int priority) {}

PriorityQueue<Event> queue = new PriorityQueue<>(
        java.util.Comparator.comparingInt(Event::priority));

queue.offer(new Event("A", 2)); // Hợp lệ nhờ comparator.
```

### 18.3. Not thread-safe

Standard `PriorityQueue` is not designed for multiple threads modifying concurrently without synchronization. When multiple producers/consumers operate concurrently, consider `java.util.concurrent.PriorityBlockingQueue` or an appropriate coordination mechanism.

`PriorityBlockingQueue` supports priority ordering and concurrent operations, yet is a **logically unbounded-capacity queue**. It does not provide backpressure via size limits on its own, so high-load applications need separate rate- and memory-control mechanisms.

If the problem only needs **concurrent FIFO**, other `BlockingQueue`s may be more suitable. If needing **tasks running at a future point in time**, evaluate `ScheduledThreadPoolExecutor`; `PriorityQueue` alone only chooses element order, without tracking time or running tasks itself.

### 18.4. Complexity does not tell the whole cost

- Complex comparators can increase the cost of each `sift`.
- Tasks with the same priority are not necessarily processed FIFO.
- The heap array can resize, causing a spike in cost on one insertion.
- A heap with many stale elements can consume memory and require many `poll` calls to clean up.
- High frequency of `contains/remove(Object)` calls can dominate total cost, even though `offer/poll` are logarithmic.

## 19. Reading Big-O figures meaningfully

Suppose a queue has roughly one million elements. No benchmark is needed to see the difference in asymptotic operation counts:

| Operation | Order-of-magnitude estimate |
|---|---|
| `peek` | One root access, `O(1)` |
| `offer` or `poll` | Around `log2(1_000_000) ≈ 20` heap levels, `O(log n)` |
| `contains` for a non-existent element | May scan roughly `1_000_000` elements, `O(n)` |
| `remove(Object)` for an element near the end | May scan nearly the whole heap then fix a short path, total `O(n)` |

The numbers `20` and `1_000_000` are only **input-size illustrations**, not actual CPU operations or measured runtime. Cost depends on the comparator, objects, JVM, and memory.

This is why `PriorityQueue` is usually very good for "continuously retrieving the highest-priority element", yet may not fit if the primary requirement is "checking whether an ID is in the queue".

### 19.1. Checklist of questions to choose a data structure

1. **Is priority order needed?** If only FIFO is needed, `ArrayDeque` is usually simpler.
2. **Are ID-based lookups/deletions frequent?** If yes, consider a map index, ordered set, or indexed heap.
3. **Are there many elements with equal priority?** If yes, design a tie-breaker when stability is needed.
4. **Are priorities updated after insertion?** If yes, avoid mutable keys in the heap.
5. **Are there multiple threads or blocking/waiting when empty?** If yes, choose an appropriate concurrent structure.
6. **Are memory limits and backpressure required?** Do not equate `PriorityBlockingQueue` with a bounded queue.

## 20. Practice exercises: choosing the right structure and explaining costs

### Exercise 1 — Reading operations accurately

Given the code:

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(12);
queue.offer(3);
queue.offer(7);

int a = queue.peek();
int b = queue.poll();
boolean c = queue.contains(12);
boolean d = queue.remove(Integer.valueOf(7));
```

Answer:

1. What are `a` and `b`?
2. After calling `peek`, does `size` change?
3. State the heap complexity of each call: `offer`, `peek`, `poll`, `contains`, and `remove(Object)`.
4. Why does `contains(12)` not use binary search on the heap?

### Exercise 2 — Comparing with FIFO

Write the same data sequence `5, 1, 3` using:

- `Queue<Integer> fifo = new ArrayDeque<>();`
- `Queue<Integer> priority = new PriorityQueue<>();`

Use `poll` to drain everything and compare orders. Explain why both implement `Queue` yet differ in semantics and cost.

### Exercise 3 — Choosing comparator, handling ties

Create `Job(id, priority, order)` with the convention that larger priority numbers come first. Ensure that on equal priority, smaller `order` is retrieved first. State the complexity of `offer` and `poll` and explain why the tie-breaker must be immutable.

### Exercise 4 — Canceling tasks by ID

Consider a scenario with `n = 100_000` tasks, where ID-based cancellations account for most traffic:

1. What is the complexity of using only `PriorityQueue.remove(task)`?
2. Does adding `HashMap<ID, Task>` automatically turn heap removal into `O(1)`?
3. Compare lazy invalidation and indexed heap in terms of complexity, memory, and implementation complexity.
4. State when to switch completely to another structure.

### Exercise 5 — Spotting the bug caused by mutable priority

Create two tasks with priorities `10` and `20`, add them to a min-heap, then change the second task's priority to `1` without fixing the heap. Check `peek` and explain why the result may defy expectations. Fix it by creating a new immutable element and updating the queue with a safe strategy.

### Exercise 6 — Evaluating Big-O

Given three independent requirements, choose an appropriate solution for each:

- A log processor needing FIFO, with no priority levels.
- A task selector frequently taking the highest-priority task, with very few arbitrary lookups.
- A scheduler with millions of tasks, frequently updating/canceling by ID, needing to know which tasks are being managed.

Each answer must identify the dominant operations and the solution's complexity, not merely name a class.

## 21. Summary

Short table to remember for `PriorityQueue`:

| Method | Core complexity |
|---|---|
| `offer(e)` / `add(e)` | `O(log n)` for heap; may incur `O(n)` reallocation on a single insertion |
| `poll()` / `remove()` | `O(log n)` |
| `peek()` / `element()` | `O(1)` |
| `size()` | `O(1)` |
| `contains(o)` | `O(n)` |
| `remove(o)` | `O(n)` |

**Core idea:** A heap keeps the highest-priority element at the root, so inspecting the root is very fast; inserting and extracting the root only adjust a single `O(log n)` path; yet searching for an arbitrary object can still require scanning the entire heap.

In modern Java design, balance **ordering semantics**, **operation frequency**, **comparator stability**, **memory**, **concurrency**, and **key-based update/removal needs**. Do not pick a structure just from seeing `O(log n)` in one column and assume every operation is equally fast.

### Standard reference documentation

- [Java SE API — PriorityQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html)
- [Java SE API — Queue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html)
- [Java SE API — ArrayDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html)
- [Java SE API — TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html)
- [Java SE API — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html)
- [Java SE API — Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html)
