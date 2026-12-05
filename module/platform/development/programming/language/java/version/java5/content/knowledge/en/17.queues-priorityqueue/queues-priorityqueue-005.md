# PriorityQueue and the Binary Heap Structure

## 1. What problem does PriorityQueue solve?

In many programs, the next element to process is not necessarily the element that entered the queue earliest. For example, a system may need to process urgent tasks first, pick the request with the nearest deadline, or repeatedly retrieve the smallest number in a changing dataset.

**`PriorityQueue<E>`** is a priority queue structure in the `java.util` library, introduced in **Java 5** and still used in modern Java. It implements the `Queue<E>` interface and relies on a **priority heap** to keep the element with the highest priority under an ordering relation at the head of the queue.

In the default implementation, Java uses a **min-heap**: the element considered *smallest* by `Comparable` or `Comparator` is retrieved first. "Smallest" does not necessarily mean a small number; the comparison rule can consider an urgent task as coming ahead of ordinary tasks.

This lesson belongs to the **Queue and PriorityQueue** chapter of module **JAVA_VERSION_JAVA5**, focusing on the heap mechanism, how Java selects priority elements, operation costs, iteration-order limitations, and proper usage in modern programs. Core examples use syntax and APIs compatible with Java 5 and above.

### Distinguishing ordinary queues and priority queues

| Structure | Element retrieved first | Scenario |
|---|---|---|
| `ArrayDeque` when used as FIFO queue | Element added first | Processing jobs in arrival order |
| `PriorityQueue` | Element with highest priority order by comparator or natural ordering | Selecting work to process first |
| `PriorityBlockingQueue` | Also by priority; supports waiting operation when empty | Multiple threads needing to take jobs by priority |

`PriorityQueue` **is not automatically synchronized across multiple threads**, does not bound size to a fixed capacity, and has no `take()`-style blocking retrieval operation. If arrival-time processing is required, use a FIFO queue instead of imposing unnecessary priority rules.

## 2. What is a priority heap?

A **binary heap** (*binary heap*) is a **nearly complete** (*complete binary tree*) binary tree: levels before the last are completely filled, and nodes at the last level are filled from left to right. The tree satisfies the **heap invariant** (*heap invariant*).

With a **min-heap**, every parent node has priority **no greater than** its child nodes under the comparison relation:

`parent <= child`.

With a **max-heap**, the condition is reversed: `parent >= child`.

Example of a valid min-heap tree:

~~~text
           2
         /   \
        5     3
       / \   /
      11  8 7
~~~

This is a min-heap because:

- `2 <= 5` and `2 <= 3`.
- `5 <= 11` and `5 <= 8`.
- `3 <= 7`.

**What a heap guarantees:** the smallest element is at the **root of the tree**. What a heap does **not** guarantee: that all elements in left-to-right traversal or array order are sorted.

For instance, `5` is at the root's left child while `3` is at the right child: this is still valid. A heap is not a binary search tree (*binary search tree*), so there is no condition that "every value on the left is smaller than every value on the right".

### Representing the tree with an array

A binary heap can be stored compactly in an array without individual node objects:

~~~text
Chỉ số:       0   1   2   3   4   5
Giá trị:      2   5   3  11   8   7
~~~

With `0`-based indexing:

| Relation | Index formula |
|---|---|
| Parent of node `i > 0` | `(i - 1) / 2` (integer division) |
| Left child of node `i` | `2 * i + 1` |
| Right child of node `i` | `2 * i + 2` |
| Root of tree | `0` |

Thanks to the nearly complete tree property, heap height is `O(log n)`. This is the foundation for insertion and priority-retrieval costs.

**Remember:** the array model explains the algorithm; do not rely on internal layout details of `PriorityQueue` to build business logic. The Java API only commits to the operations and corresponding semantics.

## 3. How does a heap maintain priority order?

### Inserting an element via sift up (*sift up*)

When inserting an element into a min-heap:

1. Place the new element at the end to preserve the nearly complete tree shape.
2. Compare with the parent node.
3. If the new element is smaller in order than the parent node, swap and continue moving up.
4. Stop when reaching the root or when the heap invariant is satisfied.

With the min-heap from the previous section, inserting `1`:

~~~text
Trước:  [2, 5, 3, 11, 8, 7]
Thêm:   [2, 5, 3, 11, 8, 7, 1]

Đổi 1 với 3:
        [2, 5, 1, 11, 8, 7, 3]

Đổi 1 với 2:
        [1, 5, 2, 11, 8, 7, 3]
~~~

Since comparisons move the element up at most the height of the tree, insertion cost is `O(log n)`.

### Removing the root via sift down (*sift down*)

When taking the highest-priority element out of the heap:

1. Take the value at the root as the result.
2. Move the last element to the root position and decrement heap size.
3. Compare with the child node that has smaller order.
4. If needed, swap with that child node and continue moving down.

Example removing `1` from the heap just built:

~~~text
Heap trước:       [1, 5, 2, 11, 8, 7, 3]
Lấy gốc 1:
Đưa 3 lên gốc:    [3, 5, 2, 11, 8, 7]
Đẩy 3 xuống:      [2, 5, 3, 11, 8, 7]

Giá trị lấy ra: 1
~~~

Element `2` becomes the new root. The cost of removing the root and restoring the heap invariant is `O(log n)`.

### Reading the head without removing

If you only need to **inspect** the currently highest-priority element, you can read the root of the heap without sifting up or sifting down. Hence inspecting the head of the queue costs `O(1)`.

These rules are reflected directly through the three main methods of `PriorityQueue`: `offer`, `peek`, and `poll`.

## 4. Creating a PriorityQueue with natural ordering

The simplest example is a queue of integers. `Integer` has ascending natural ordering:

~~~java
import java.util.PriorityQueue;
import java.util.Queue;

public class NaturalOrderDemo {
    public static void main(String[] args) {
        Queue<Integer> numbers = new PriorityQueue<Integer>();

        numbers.offer(40);
        numbers.offer(10);
        numbers.offer(30);
        numbers.offer(20);

        System.out.println(numbers.peek()); // 10

        while (!numbers.isEmpty()) {
            System.out.println(numbers.poll());
        }
    }
}
~~~

Output when polling sequentially with `poll()`:

~~~text
10
10
20
30
40
~~~

Here the first line is the result of `peek()`, and the next four lines are four `poll()` calls. `peek()` does not remove the element, so `10` appears twice in the total output.

The values were added in order `40, 10, 30, 20`, but retrieved in order `10, 20, 30, 40`. `PriorityQueue` prioritizes **smaller values under natural ordering**, not earlier insertion positions.

Using `Queue<Integer>` as the variable type is a good choice when the caller only needs queue operations. When needing specific capabilities of `PriorityQueue` or certain constructors, you can still declare `PriorityQueue<Integer>` directly.

### Not every type has a natural ordering

With a constructor without a comparator, elements must be mutually comparable under natural ordering, such as `Integer`, `String`, or a class implementing `Comparable`.

If a business class lacks an appropriate natural ordering, supply a `Comparator`. If elements that cannot be compatibly compared are used, insertion may throw `ClassCastException`.

## 5. Important Queue methods

The `Queue` interface provides two method groups for each basic operation: one group returns a special value when it cannot execute and one group can throw an exception.

| Meaning | Common approach | Exception-throwing approach | With `PriorityQueue` |
|---|---|---|---|
| Add element | `offer(e)` | `add(e)` | Inserts by priority; `offer` returns `true` on successful insertion |
| Inspect head element | `peek()` | `element()` | Reads highest-priority element, no removal |
| Retrieve and remove head | `poll()` | `remove()` | Removes highest-priority element |

When the queue is empty:

- `peek()` returns `null`.
- `poll()` returns `null`.
- `element()` throws `NoSuchElementException`.
- No-arg `remove()` throws `NoSuchElementException`.

Example of explicit empty handling:

~~~java
Queue<Integer> queue = new PriorityQueue<Integer>();

Integer next = queue.poll();
if (next == null) {
    System.out.println("Không có công việc");
}
~~~

`PriorityQueue` does not accept `null` elements. Thus a `null` value returned by `poll()` will not be confused with a valid element.

**Distinguishing the two `remove` overloads:**

~~~java
Queue<Integer> queue = new PriorityQueue<Integer>();
queue.offer(5);
queue.offer(2);
queue.offer(5);

System.out.println(queue.remove(Integer.valueOf(5))); // true: xóa một phần tử bằng 5
System.out.println(queue.remove()); // 2: lấy và xóa đầu hàng đợi
~~~

`remove(Object)` searches for and deletes **one element equal to the argument**, not necessarily the head of the heap; no-arg `remove()` always takes the highest-priority element.

A priority queue can contain **duplicate values**. It differs from a `Set`: inserting `5` twice creates two elements in the queue.

## 6. Creating a max-heap with Comparator

Under `Integer`'s natural ordering, the smallest element appears at the head. If you want the largest number first, provide a reversed-order comparator:

~~~java
import java.util.Collections;
import java.util.PriorityQueue;
import java.util.Queue;

public class MaxQueueDemo {
    public static void main(String[] args) {
        Queue<Integer> highestFirst =
            new PriorityQueue<Integer>(11, Collections.reverseOrder());

        highestFirst.offer(10);
        highestFirst.offer(30);
        highestFirst.offer(20);

        while (!highestFirst.isEmpty()) {
            System.out.println(highestFirst.poll());
        }
    }
}
~~~

Output:

~~~text
30
20
10
~~~

`Collections.reverseOrder()` has existed for a long time and remains suitable when wanting to reverse natural ordering. `PriorityQueue` still uses a heap here, but under the reversed comparison relation: the value **first according to the comparator** sits at the root.

In the example constructor:

- `11` is the **initial capacity** (*initial capacity*), not a maximum limit on element count.
- `Collections.reverseOrder()` is the ordering rule.
- The queue can still expand capacity as more elements are added.

With modern Java, comparators can also be written using lambdas or `Comparator` factories. The following examples continue using anonymous classes so they run on the Java 5 syntax baseline.

## 7. Prioritizing by a business object property

An application might define urgency using an integer: **smaller number means more urgent**. If the `Job` class does not implement `Comparable`, a comparator must be provided when creating `PriorityQueue<Job>`.

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class JobQueueDemo {

    static final class Job {
        private final String id;
        private final int priority;

        Job(String id, int priority) {
            if (id == null || priority < 1) {
                throw new IllegalArgumentException("Dữ liệu tác vụ không hợp lệ");
            }
            this.id = id;
            this.priority = priority;
        }

        public String getId() {
            return id;
        }

        public int getPriority() {
            return priority;
        }
    }

    public static void main(String[] args) {
        Comparator<Job> byPriority = new Comparator<Job>() {
            public int compare(Job a, Job b) {
                if (a.getPriority() < b.getPriority()) {
                    return -1;
                }
                if (a.getPriority() > b.getPriority()) {
                    return 1;
                }
                return 0;
            }
        };

        Queue<Job> jobs = new PriorityQueue<Job>(11, byPriority);

        jobs.offer(new Job("daily-report", 3));
        jobs.offer(new Job("restore-service", 1));
        jobs.offer(new Job("update-dashboard", 2));

        while (!jobs.isEmpty()) {
            Job job = jobs.poll();
            System.out.println(job.getId() + ": " + job.getPriority());
        }
    }
}
~~~

Output:

~~~text
restore-service: 1
update-dashboard: 2
daily-report: 3
~~~

Here, the comparator defines **the ordering**; the heap uses that ordering to choose which element comes out first. `Job` does not need to implement `Comparable` because `PriorityQueue` has already been given a comparator.

### Why not use simple subtraction in a comparator?

The following pattern is common to see, yet can fail when values are near `int` limits:

~~~java
// Tránh với số nguyên có thể rất lớn hoặc rất nhỏ:
// return a.getPriority() - b.getPriority();
~~~

Subtraction can **overflow integers**, making the sign of the result wrong and violating comparison rules. For example `Integer.MAX_VALUE - (-1)` overflows `int`.

In the example using Java 5 syntax, comparing with `<` and `>` avoids this bug. Since Java 7 you can use `Integer.compare(a, b)`; in modern Java code there is also `Comparator.comparingInt(Job::getPriority)`. Both newer styles express the same meaning, though they are not necessary to understand the heap mechanism from Java 5.

### A Comparator needs a consistent comparison relation

A comparator must possess the properties required for ordering, such as sign antisymmetry, transitivity, and consistent results when the compared fields have not changed. If a comparator is inconsistent, the heap cannot be expected to maintain the desired priority properly.

This is the contract of `Comparator`, independent of whether the application uses numbers, enums, or business objects.

## 8. When multiple elements have the same priority

`PriorityQueue` **does not guarantee preserving insertion order** among elements deemed equal by the comparator.

~~~java
// comparator trả về 0 khi hai Job có cùng priority.
Queue<Job> jobs = new PriorityQueue<Job>(11, byPriority);

jobs.offer(new Job("job-A", 1));
jobs.offer(new Job("job-B", 1));
jobs.offer(new Job("job-C", 1));
~~~

Do not deduce that three `poll()` calls will return `job-A`, `job-B`, `job-C` in turn. The API documentation only guarantees that one of the elements with minimum order will be at the head, while **tie** handling is not specified as FIFO.

If business logic requires **same priority processed in receipt order**, include that order as a second comparison condition (*tie-breaker*).

### Comparator with secondary order: priority then sequence number

The following standalone example runs on Java 5 syntax:

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class StablePriorityDemo {

    static final class Task {
        final String name;
        final int priority;
        final long sequence;

        Task(String name, int priority, long sequence) {
            this.name = name;
            this.priority = priority;
            this.sequence = sequence;
        }
    }

    public static void main(String[] args) {
        Comparator<Task> order = new Comparator<Task>() {
            public int compare(Task a, Task b) {
                if (a.priority < b.priority) {
                    return -1;
                }
                if (a.priority > b.priority) {
                    return 1;
                }
                if (a.sequence < b.sequence) {
                    return -1;
                }
                if (a.sequence > b.sequence) {
                    return 1;
                }
                return 0;
            }
        };

        Queue<Task> tasks = new PriorityQueue<Task>(11, order);

        tasks.offer(new Task("report", 2, 0));
        tasks.offer(new Task("urgent-A", 1, 1));
        tasks.offer(new Task("urgent-B", 1, 2));
        tasks.offer(new Task("cleanup", 3, 3));

        while (!tasks.isEmpty()) {
            Task task = tasks.poll();
            System.out.println(task.name);
        }
    }
}
~~~

Output:

~~~text
urgent-A
urgent-B
report
cleanup
~~~

**Why is this order guaranteed in the example?** Priority level `1` is ranked before `2`, `3`; when both have priority `1`, `sequence = 1` is ranked before `sequence = 2`. Each task in the example has a unique sequence number.

`sequence` must be issued incrementally when the task is received. If a multithreaded application creates tasks, issuing sequence numbers must also ensure thread safety and uniqueness. Do not infer "FIFO stability" from `PriorityQueue` itself; the **comparator** defined the secondary rule.

## 9. Iterating a PriorityQueue is not equivalent to retrieving by priority

A common misconception is thinking that when iterating with `for-each`, `iterator()`, or `toArray()`, elements will appear in exact priority order.

~~~java
PriorityQueue<Integer> values = new PriorityQueue<Integer>();

values.offer(40);
values.offer(10);
values.offer(30);
values.offer(20);

// Không dựa vào thứ tự của vòng lặp:
for (Integer value : values) {
    System.out.println(value);
}
~~~

**Java does not guarantee that `PriorityQueue`'s iterator traverses elements in sorted order.** Likewise, `toArray()` does not return an array sorted by the comparator.

A heap only maintains the **parent-before-child** relationship, enough to read the root quickly, rather than keeping the entire structure in linear order.

### The right way to retrieve elements one by one in priority order

If draining the queue is allowed:

~~~java
while (!values.isEmpty()) {
    System.out.println(values.poll());
}
// Theo thứ tự: 10, 20, 30, 40.
~~~

If you need to **keep the original queue intact**, create a copy first and then retrieve from the copy:

~~~java
PriorityQueue<Integer> original = new PriorityQueue<Integer>();
original.offer(40);
original.offer(10);
original.offer(30);
original.offer(20);

PriorityQueue<Integer> snapshot =
    new PriorityQueue<Integer>(original);

while (!snapshot.isEmpty()) {
    System.out.println(snapshot.poll());
}

System.out.println(original.size()); // 4
~~~

The constructor `PriorityQueue(Collection<? extends E>)` accepts a source `PriorityQueue`. When the source is actually a `PriorityQueue`, the corresponding comparison rule is preserved. The created copy contains references to existing elements; it is a copy of the queue structure, not a deep copy of each object.

Retrieving with `poll()` on a copy is a clear way to get a sorted sequence while keeping the original structure intact. The cost of retrieving all `n` elements this way is `O(n log n)`.

## 10. Time and memory complexity

With `n` elements in a `PriorityQueue` backed by a binary heap:

| Operation | Cost commonly used for analysis | Explanation |
|---|---|---|
| `offer(e)` / `add(e)` | `O(log n)` | Add at end then sift up |
| `peek()` / `element()` | `O(1)` | Read root of heap |
| `poll()` / `remove()` | `O(log n)` | Take root, sift replacement element down |
| `contains(x)` | `O(n)` | May require linear search |
| `remove(Object x)` | `O(n)` | Search for element; then repair heap |
| `size()` | `O(1)` | Read element count |
| Full traversal via iterator | `O(n)` | Visits elements, **not by priority** |
| Drain all via `poll()` | `O(n log n)` | `n` head removals |
| Build heap from collection | `O(n)` for building heap from input data | Can heapify from elements |

`PriorityQueue` typically uses **`O(n)` memory** for `n` elements, excluding the referenced objects themselves. The table shows asymptotic complexity order, not an absolute time guarantee; expensive comparators or heavy system load still affect actual runtime.

### Why not use a heap when continuous arbitrary lookup is needed?

A heap is very fast when needing the **priority head element**, yet finding an element by ID or removing an element at an arbitrary position normally requires scanning. If an application continually asks "where is task ID X?", `PriorityQueue` alone may not be the optimal structure.

One design might add an ID lookup `Map`. However, that map does not automatically remove elements from the heap in constant time using the standard `PriorityQueue` API; you must design a heap-consistent update mechanism or an appropriate invalidation-marking strategy.

## 11. Do not silently mutate data used to compute priority

Suppose an element in the heap has a `priority` field and the comparator uses that field for comparison. If the field is changed after adding the object, the heap **does not automatically reorder itself**.

~~~java
class MutableTask {
    int priority;

    MutableTask(int priority) {
        this.priority = priority;
    }
}
~~~

If a `MutableTask` sitting in the heap is changed from priority `5` to `1`, that element is not guaranteed to jump to the root immediately. Operations on the queue may yield results contrary to the priority order the application believes it has.

**Preferred design:** fields participating in the comparator are `final` and do not change for as long as the element stays in the heap.

When priority must change, common options are:

1. **Remove the element, create a new element with the new priority, then re-add it.** With the standard API, `remove(Object)` searches linearly, so a single update is not implicitly `O(log n)`.
2. **Use a versioning or invalidation-marking mechanism:** add a new record and skip the old record when polling. This approach requires version/ID checks and a cleanup strategy for stale records.
3. **Choose another structure** if business logic frequently needs *decrease-key* or ID-based priority updates.

Do not rely on calling `peek()` or `size()` to trigger the heap to reorder itself. They have no contract for updating positions of modified objects.

### Real-time data also requires attention

A comparator relying on `System.currentTimeMillis()` so that ordering between elements changes over time without updating the heap can lead to inconsistent ordering. Attach a **stable priority value on insertion** (for instance a specific deadline) or use a structure/processing flow suited to time-based waiting requirements.

`PriorityQueue` selects elements in priority order; it **does not automatically wait until execution time**. For tasks that must wait until ready time, you can study `DelayQueue` in `java.util.concurrent` under the exact problem contract.

## 12. Null elements, duplicates, and comparison errors

### Null is not accepted

~~~java
PriorityQueue<String> names = new PriorityQueue<String>();

names.offer("An");
// names.offer(null); // NullPointerException
~~~

Because `peek` and `poll` use `null` to signal an empty queue, `null` cannot be a valid element in `PriorityQueue`.

### Equal or tied elements are accepted

~~~java
PriorityQueue<Integer> numbers = new PriorityQueue<Integer>();

numbers.offer(4);
numbers.offer(4);
numbers.offer(1);

System.out.println(numbers.size()); // 3
System.out.println(numbers.poll()); // 1
System.out.println(numbers.poll()); // 4
System.out.println(numbers.poll()); // 4
~~~

`PriorityQueue` is not a `Set`. Duplicate values may appear multiple times; relative order among tied objects is not guaranteed.

### Must be comparable

If no comparator is supplied, the element type must have a compatible natural ordering. For business objects not implementing `Comparable`, choose an explicit comparator. Do not put mutually incomparable types into the same queue expecting Java to decide priority automatically.

### Details on `equals` and comparator

`contains(x)` and `remove(Object x)` search according to **`equals`**, while priority position is determined by **`compareTo` or `Comparator.compare`**.

Two objects can share the same priority under the comparator (comparison result `0`) yet **not be equal according to `equals`**. In that case:

- Both can still remain in the queue.
- There is no guarantee which element in the tied group will be retrieved first.
- `remove(x)` relies on equality of the object to delete, rather than simply finding an element with the same priority level.

Thus, designing `equals` around identity or business content and designing the comparator around priority rules require separate intent.

## 13. PriorityQueue in multithreaded code

`PriorityQueue` is **not thread-safe**. Do not let multiple threads concurrently add/remove on the same instance without a safe coordination mechanism.

When multiple threads need to work with a priority queue, Java provides **`PriorityBlockingQueue`** in `java.util.concurrent` (since Java 5). Brief introductory example:

~~~java
import java.util.concurrent.PriorityBlockingQueue;

PriorityBlockingQueue<Integer> queue =
    new PriorityBlockingQueue<Integer>();

queue.offer(30);
queue.offer(10);

Integer first = queue.take(); // 10; chờ nếu hàng đợi đang rỗng
~~~

The example is placed inside a method declaring `throws InterruptedException` or handling this exception. `PriorityBlockingQueue` has similar priority ordering, but provides thread-safe behavior and a `take()` method that waits when empty.

**Caution:** `PriorityBlockingQueue` is also an **unbounded-capacity** queue in the usual sense; it does not automatically create backpressure when work arrives faster than it is processed. For problems requiring bounding pending jobs, choose an appropriate policy and structure.

For single-threaded programs, or where data is always guarded by the same synchronization mechanism, `PriorityQueue` remains a direct and clean choice.

## 14. Real-world scenario: handling requests by urgency level

Suppose an operations desk receives support requests, each with urgency level `1` (very high), `2` (high), `3` (normal). Requests of the same level are processed in order of receipt.

We need to:

- Select urgency level first.
- For the same urgency level, select the request received earlier.
- Keep priority data immutable after adding.
- Not depend on iterator order.

This is the exact use case for the two-criteria comparator already illustrated, with `priority` and `sequence` fields.

A consolidated example:

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class SupportTicketDemo {

    static final class Ticket {
        final String id;
        final int level;
        final long arrivalOrder;

        Ticket(String id, int level, long arrivalOrder) {
            if (id == null || level < 1 || level > 3 || arrivalOrder < 0) {
                throw new IllegalArgumentException("Ticket không hợp lệ");
            }
            this.id = id;
            this.level = level;
            this.arrivalOrder = arrivalOrder;
        }
    }

    static final Comparator<Ticket> PRIORITY_ORDER = new Comparator<Ticket>() {
        public int compare(Ticket left, Ticket right) {
            if (left.level < right.level) {
                return -1;
            }
            if (left.level > right.level) {
                return 1;
            }
            if (left.arrivalOrder < right.arrivalOrder) {
                return -1;
            }
            if (left.arrivalOrder > right.arrivalOrder) {
                return 1;
            }
            return 0;
        }
    };

    public static void main(String[] args) {
        Queue<Ticket> pending =
            new PriorityQueue<Ticket>(11, PRIORITY_ORDER);

        pending.offer(new Ticket("T-001", 3, 0));
        pending.offer(new Ticket("T-002", 1, 1));
        pending.offer(new Ticket("T-003", 2, 2));
        pending.offer(new Ticket("T-004", 1, 3));

        while (!pending.isEmpty()) {
            Ticket ticket = pending.poll();
            System.out.println(ticket.id + " (mức " + ticket.level + ")");
        }
    }
}
~~~

Output:

~~~text
T-002 (mức 1)
T-004 (mức 1)
T-003 (mức 2)
T-001 (mức 3)
~~~

Request `T-002` is processed before `T-004` because they have the same level `1` yet it was received earlier. When levels differ, urgency level determines order before arrival order is checked.

In a real system, ticket-handling code must also address uniqueness of `arrivalOrder`, durable storage if crash recovery is needed, retries, access permissions, and data lifecycle. `PriorityQueue` only provides the **structure for selecting the next priority element**.

## 15. Common design mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Thinking iterator traverses in priority order | Displays or processes in wrong order | Use `poll()` on the queue or a copy |
| Thinking equal priority will be FIFO | Tied orders/tasks may flip order | Add `sequence` to comparator |
| Mutating priority field after `offer` | Heap does not automatically reorder | Keep field immutable; remove/re-add or use an update strategy |
| Using `a.priority - b.priority` | Can overflow `int` | Compare with conditionals or safe compare APIs |
| Using `PriorityQueue` across threads unsynchronized | Race conditions, unreliable results | Synchronize or use an appropriate concurrent structure |
| Calling `contains` repeatedly expecting `O(log n)` | Performance loss due to linear search | Evaluate combining a map and update mechanism |
| Thinking `PriorityQueue` forbids duplicates | Wrong element count handling | Remember this is a queue, not a set |
| Passing `null` as an element | `NullPointerException` | Do not put `null` into the queue |
| Relying on `11` in constructor as size limit | Queue can still grow larger | Separate capacity limit requirements from initial capacity |
| Using `PriorityQueue` to wait until a scheduled time | Queue does not delay by wall clock | Examine structures specialized for delayed scheduling |

## 16. Self-check exercises

### Exercise 1 — Predict `poll` order

Given the program:

~~~java
PriorityQueue<Integer> q = new PriorityQueue<Integer>();

q.offer(9);
q.offer(2);
q.offer(7);
q.offer(2);

while (!q.isEmpty()) {
    System.out.print(q.poll() + " ");
}
~~~

**Answer:** `2 2 7 9`. The queue uses ascending natural order and accepts duplicate values.

### Exercise 2 — Distinguish peek and poll

~~~java
PriorityQueue<String> names = new PriorityQueue<String>();

names.offer("B");
names.offer("A");

System.out.println(names.peek());
System.out.println(names.size());
System.out.println(names.poll());
System.out.println(names.size());
~~~

**Line-by-line answer:** `A`, `2`, `A`, `1`. `peek` only reads the head element, whereas `poll` reads and removes it.

### Exercise 3 — Is iteration sorted or not?

Given `PriorityQueue<Integer>` containing `5, 1, 4, 2`, a developer writes:

~~~java
for (Integer value : queue) {
    System.out.println(value);
}
~~~

Can we conclude the output will be `1, 2, 4, 5`?

**Answer:** No. `iterator` does not guarantee sorted order. To get numbers in priority order while keeping the original queue, create `new PriorityQueue<Integer>(queue)` and call `poll` on the copy.

### Exercise 4 — Create a max-heap

Write a `PriorityQueue<Integer>` so the largest element is retrieved first, using APIs compatible with Java 5.

**Hint:**

~~~java
PriorityQueue<Integer> highest =
    new PriorityQueue<Integer>(11, java.util.Collections.reverseOrder());

highest.offer(4);
highest.offer(10);
highest.offer(7);

System.out.println(highest.poll()); // 10
~~~

### Exercise 5 — Fix comparator to avoid integer overflow

Why can the following comparator fail?

~~~java
public int compare(Job a, Job b) {
    return a.getPriority() - b.getPriority();
}
~~~

**Answer:** `int` subtraction can overflow when two priorities are very large with opposite signs, reversing the desired order. Use three comparison branches `<`, `>`, `==` like the `JobQueueDemo` example or use `Integer.compare` when using Java 7 or above.

### Exercise 6 — Same priority level and ordering stability

Three requests have priority `1` and were received in order with `sequence` `10`, `11`, `12`. Does comparing only the `priority` field guarantee processing in receipt order?

**Answer:** No. The comparator must also compare `sequence` when `priority` is equal. If `sequence` is unique and increases in receipt order, tied requests are retrieved in that order.

### Exercise 7 — Choosing the right structure

Consider three requirements:

1. Always take the smallest number from a set growing in size.
2. Iterate all elements in exact insertion order and process FIFO.
3. Multiple workers need to wait for priority tasks when the queue is empty.

**Hint:** (1) `PriorityQueue` with natural ordering; (2) FIFO queue like `ArrayDeque`; (3) `PriorityBlockingQueue` if its unbounded nature and priority rules fit business needs. All three are tools still useful in modern Java, yet each structure has a different contract.

## 17. Key takeaways

`PriorityQueue` uses a **binary heap** to quickly select the **smallest element according to a comparison rule**. With a min-heap, the core invariant is that a parent node is no greater than its child nodes; this makes `peek()` `O(1)`, while `offer()` and `poll()` are typically `O(log n)`. A heap does **not** store all elements in sorted order, so do not rely on `iterator()` or `toArray()` to process by priority.

When using business objects, define a clear, consistent comparator, avoid integer overflow, keep compared fields immutable, and add a secondary criterion if FIFO processing among tied elements is required. `PriorityQueue` is an efficient choice for single-threaded priority processing; multithreaded applications, time-based waiting, or capacity-bounded requirements must choose additional mechanisms matching real-world demands.
