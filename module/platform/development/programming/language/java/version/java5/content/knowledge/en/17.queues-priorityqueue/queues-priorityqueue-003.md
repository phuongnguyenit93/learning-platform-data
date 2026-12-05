# Distinguishing remove, poll, element, and peek

## 1. Where are the four operations alike, and where do they differ?

`Queue<E>` is an interface in `java.util` used to model a **queue of elements**. Java 5 introduced the `Queue` interface and the `PriorityQueue` class; both remain widely used in modern Java for processing jobs in arrival order, by priority, or for building algorithms.

A queue has the concept of a **head** (the element at the front of the queue). Four methods of `Queue` act on or inspect the head:

- `remove()`: **retrieves and removes** the head; signals an error if the queue is empty.
- `poll()`: **retrieves and removes** the head; returns `null` if the queue is empty.
- `element()`: **inspects without removing** the head; signals an error if the queue is empty.
- `peek()`: **inspects without removing** the head; returns `null` if the queue is empty.

The main difference is not **which element** is accessed, but **whether the element is removed** and **how it behaves when empty**.

This lesson focuses on the behavior specified by the `Queue` interface and how it manifests with `PriorityQueue`. This knowledge is also useful when working with other `Queue` implementations such as `ArrayDeque` and concurrent queues.

## 2. Comparison table to remember

| Method | Reads head? | Removes head? | When elements exist | When queue is empty |
| --- | --- | --- | --- | --- |
| `E remove()` | Yes | **Yes** | Returns and removes head | Throws `NoSuchElementException` |
| `E poll()` | Yes | **Yes** | Returns and removes head | Returns `null` |
| `E element()` | Yes | **No** | Returns head | Throws `NoSuchElementException` |
| `E peek()` | Yes | **No** | Returns head | Returns `null` |

It can be visualized as two axes of choice:

```text
                         Khi hàng đợi rỗng
                         Ném ngoại lệ      Trả null
                         ---------------------------
LẤY RA và XÓA head      remove()          poll()
CHỈ XEM head            element()         peek()
```

In the table, `E` is the element type of `Queue<E>`. `NoSuchElementException` is an unchecked exception (*unchecked exception*) belonging to `java.util`.

**Quick selection rules:**

1. Need to **consume a job** and the queue may temporarily be empty? Prefer `poll()`.
2. Need to **consume an element** and an empty queue must be considered a logic error? `remove()` expresses that requirement.
3. Only want to **check the next element to be processed** without removing it? Use `peek()`.
4. Need to **read a head that must exist**, otherwise raise an error? Use `element()`.

`remove()` and `element()` do not automatically recover the queue on failure; they signal that the assumption "a head exists" was not satisfied.

## 3. Basic example with a FIFO queue

To see **removing** and **not removing** clearly, first use `ArrayDeque` as a FIFO queue: add at the tail, remove at the head.

```java
// File: QueueOperationsDemo.java
import java.util.ArrayDeque;
import java.util.Queue;

public class QueueOperationsDemo {
    public static void main(String[] args) {
        Queue<String> tasks = new ArrayDeque<>();
        tasks.offer("T01");
        tasks.offer("T02");
        tasks.offer("T03");

        System.out.println(tasks.peek());    // T01: chỉ xem
        System.out.println(tasks.element()); // T01: chỉ xem
        System.out.println(tasks.size());    // 3: chưa xóa gì

        System.out.println(tasks.poll());    // T01: lấy và xóa
        System.out.println(tasks.remove());  // T02: lấy và xóa
        System.out.println(tasks.peek());    // T03: phần tử còn lại

        System.out.println(tasks.poll());    // T03
        System.out.println(tasks.poll());    // null: hiện đã rỗng
        System.out.println(tasks.peek());    // null: hiện đã rỗng
    }
}
```

Progression:

| Point in time | Head | Element count | Explanation |
| --- | --- | ---: | --- |
| After three `offer` calls | `T01` | 3 | Elements in the order added |
| After `peek()` and `element()` | `T01` | 3 | Both only read |
| After `poll()` | `T02` | 2 | `T01` was removed |
| After `remove()` | `T03` | 1 | `T02` was removed |
| After final `poll()` | None | 0 | `T03` was removed |

Values obtained from `poll()` and `remove()` can still be held in variables for processing; **removing from the queue does not mean the object is immediately destroyed**.

## 4. Observing the empty queue case specifically

With an empty `Queue`:

```java
// File: EmptyQueueDemo.java
import java.util.ArrayDeque;
import java.util.NoSuchElementException;
import java.util.Queue;

public class EmptyQueueDemo {
    public static void main(String[] args) {
        Queue<String> queue = new ArrayDeque<>();

        System.out.println(queue.poll()); // null
        System.out.println(queue.peek()); // null

        try {
            queue.remove();
        } catch (NoSuchElementException ex) {
            System.out.println("remove(): hàng đợi rỗng");
        }

        try {
            queue.element();
        } catch (NoSuchElementException ex) {
            System.out.println("element(): hàng đợi rỗng");
        }

        System.out.println(queue.isEmpty()); // true
    }
}
```

Easy mistake to make: `remove()` **does not return `null`** when there is no element, and `element()` **does not remove the element** when the queue is non-empty.

### Using `poll()` to process until out of jobs

```java
Queue<String> queue = new ArrayDeque<>();
queue.offer("job-A");
queue.offer("job-B");

String job;
while ((job = queue.poll()) != null) {
    System.out.println("Xử lý " + job);
}
```

This loop is convenient when the queue **does not contain `null`**. Both `ArrayDeque` and `PriorityQueue` forbid adding `null` elements, so `null` from `poll()` is the signal that the queue is empty for those two classes.

However, the `Queue` contract has some implementations that can allow `null` (for example `LinkedList`). If `null` elements are allowed to exist, a `poll() == null` result can be misinterpreted as running out of data. It is best to **avoid storing `null` in a queue**, or choose a structure/contract that represents absence explicitly.

There is no need to write `while (!queue.isEmpty()) { queue.remove(); }` just to avoid exceptions when out of jobs. When the queue can be accessed by multiple threads, the "check-then-remove" operation can also become inconsistent between the two steps; choose an API matching the processing semantics.

## 5. Distinguishing `remove()` and `remove(Object)`

Java has **two methods with different signatures but the same name `remove`** that are very easy to confuse:

| Call | API source | Effect | Result |
| --- | --- | --- | --- |
| `queue.remove()` | `Queue<E>` | Retrieves and removes **head** | Element `E`; error if empty |
| `queue.remove(value)` | Inherited from `Collection<E>` | Removes **one element equal to `value`** if found | `boolean`: `true` if removed |

Example:

```java
import java.util.ArrayDeque;
import java.util.Queue;

public class RemoveOverloadDemo {
    public static void main(String[] args) {
        Queue<String> queue = new ArrayDeque<>();
        queue.offer("A");
        queue.offer("B");
        queue.offer("C");

        System.out.println(queue.remove("B")); // true: xóa B dù B không là head
        System.out.println(queue.peek());      // A
        System.out.println(queue.remove());    // A: xóa head
        System.out.println(queue.remove("Z")); // false: không tìm thấy Z
        System.out.println(queue.poll());      // C
    }
}
```

`remove("B")` is not a "remove head with parameter" version, but an operation to **search for a matching element to delete**. In cases with multiple equal elements, `remove(Object)` deletes one matching occurrence.

In `PriorityQueue`, `remove(Object)` may need to search for the element within the heap structure, so it does not have the same cost as removing the head; the performance section below will clarify.

In particular when `E` is `Integer`, `queue.remove(5)` on `Queue<Integer>` is a call to `remove(Object)` after autoboxing, **not removing the element at index 5**. `Queue` is not a `List`, so there is no element-index concept for `remove(int index)`.

## 6. How is the head of `PriorityQueue` determined?

`PriorityQueue<E>` is a `Queue` implementation based on a **priority heap**. It is not FIFO by default: the head is the element with the **smallest value in natural order** or **first according to the provided `Comparator`**.

Example with integers:

```java
// File: PriorityQueueHeadDemo.java
import java.util.PriorityQueue;
import java.util.Queue;

public class PriorityQueueHeadDemo {
    public static void main(String[] args) {
        Queue<Integer> priorities = new PriorityQueue<>();

        priorities.offer(40);
        priorities.offer(10);
        priorities.offer(30);
        priorities.offer(20);

        System.out.println(priorities.peek());    // 10
        System.out.println(priorities.element()); // 10
        System.out.println(priorities.poll());    // 10
        System.out.println(priorities.remove());  // 20
        System.out.println(priorities.peek());    // 30
    }
}
```

Even though `40` was added first, the first element retrieved is `10`. **The four methods keep the exact same contract regarding removal and empty handling**, but "head" is now determined by **priority**, not insertion time.

In a default `PriorityQueue`:

- With `Integer`, smaller values are retrieved first (min-priority queue).
- With `String`, natural string ordering determines the head, not insertion order.
- With business objects, a `Comparator` must be provided or elements must have a valid natural order (`Comparable`). If elements cannot be compared, insertion may cause `ClassCastException`.

### Changing the order with `Comparator`

```java
import java.util.Collections;
import java.util.PriorityQueue;
import java.util.Queue;

Queue<Integer> highestFirst =
        new PriorityQueue<>(Collections.reverseOrder());

highestFirst.offer(10);
highestFirst.offer(30);
highestFirst.offer(20);

System.out.println(highestFirst.peek());   // 30
System.out.println(highestFirst.poll());   // 30
System.out.println(highestFirst.remove()); // 20
```

`Collections.reverseOrder()` reverses natural order, allowing larger numbers to be processed first. In business logic, define clearly whether "high priority" corresponds to larger or smaller numbers and design a consistent comparator.

## 7. `peek` is not the same as "reading the first element in insertion order"

This point is especially important with `PriorityQueue`:

```java
Queue<String> fifo = new ArrayDeque<>();
fifo.offer("B");
fifo.offer("A");
System.out.println(fifo.peek()); // B: phần tử đến trước

Queue<String> priority = new PriorityQueue<>();
priority.offer("B");
priority.offer("A");
System.out.println(priority.peek()); // A: phần tử nhỏ hơn theo thứ tự tự nhiên
```

Both implement `Queue`, and both support the four methods in this lesson, yet **their strategy for choosing the head differs**.

Additionally:

- `PriorityQueue` **does not guarantee that iterator traversal order is priority order**.
- Printing a `PriorityQueue` object directly is not a reliable way to verify "what the order will be if processed continuously".
- To observe processing order, call `poll()` repeatedly on **a copy** if the original queue needs to stay intact.

```java
PriorityQueue<Integer> original = new PriorityQueue<>();
original.offer(30);
original.offer(10);
original.offer(20);

PriorityQueue<Integer> snapshot = new PriorityQueue<>(original);

Integer value;
while ((value = snapshot.poll()) != null) {
    System.out.println(value);
}
// 10
// 20
// 30
// original vẫn còn 3 phần tử
```

The snippet above describes `poll` order according to the comparator, not `Iterator` order. When multiple elements have the **same priority**, `PriorityQueue` does not guarantee which element among the tied group is selected first.

## 8. Illustrating the four operations on the same `PriorityQueue`

Suppose the priority queue currently holds the values `[50, 20, 40]`. There is no need to know how the heap sits inside the internal array; just observe the head under natural ordering.

| Operation | Return value | Head after operation | Remaining element set |
| --- | --- | --- | --- |
| Initial | — | `20` | `{20, 40, 50}` |
| `peek()` | `20` | `20` | `{20, 40, 50}` |
| `element()` | `20` | `20` | `{20, 40, 50}` |
| `remove()` | `20` | `40` | `{40, 50}` |
| `poll()` | `40` | `50` | `{50}` |
| `poll()` | `50` | None | `{}` |
| `poll()` | `null` | None | `{}` |
| `peek()` | `null` | None | `{}` |
| `remove()` | Throws `NoSuchElementException` | None | `{}` |
| `element()` | Throws `NoSuchElementException` | None | `{}` |

Curly braces in the table represent the **set of remaining elements** for easy tracking, **not the internal order of the heap**. Among tied elements, selection order may not be guaranteed.

## 9. Complexity of operations in `PriorityQueue`

`PriorityQueue` is typically implemented using a **binary heap**. In the Java standard library, operation costs worth remembering:

| Method | Typical time cost in `PriorityQueue` | Why |
| --- | --- | --- |
| `peek()` | `O(1)` | Observes element at head of heap |
| `element()` | `O(1)` | Observes head, only differs in empty handling |
| `poll()` | `O(log n)` | Removes head and restores heap property |
| `remove()` | `O(log n)` | Removes head and restores heap property |
| `remove(Object)` | `O(n)` | Needs to search for matching element in heap |
| `offer(value)` | `O(log n)` | Inserts element and adjusts heap |
| `contains(value)` | `O(n)` | Must search for element in a structure not optimized for arbitrary lookup |

Here `n` is the number of elements in the queue. These complexities help explain **why to choose an operation**, rather than guaranteeing actual runtime in milliseconds.

For example, if continuously processing the highest-priority element, `poll()` is the right operation. If you frequently need to delete an arbitrary job by ID, `remove(Object)` can incur search cost; evaluate whether to combine an ID lookup structure or use a different job-management architecture.

The complexities above apply to **`PriorityQueue`**, not automatically to all `Queue` implementations. With `ArrayDeque`, operations at both ends have different cost characteristics.

## 10. Application example: processing jobs by priority

The following example wraps the four operations into a small workflow, with an **empty-handling rule** and deterministic ordering among equal-priority jobs via a separate sequence number.

```java
// File: PriorityTaskDemo.java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class PriorityTaskDemo {
    private static final class Task {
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
        // Số priority nhỏ hơn được xử lý trước;
        // nếu bằng nhau thì sequence nhỏ hơn được xử lý trước.
        Comparator<Task> ordering =
                Comparator.comparingInt((Task task) -> task.priority)
                          .thenComparingLong(task -> task.sequence);

        Queue<Task> tasks = new PriorityQueue<>(ordering);
        tasks.offer(new Task("normal-A", 5, 1));
        tasks.offer(new Task("urgent-A", 1, 2));
        tasks.offer(new Task("urgent-B", 1, 3));

        Task next = tasks.peek(); // Xem trước, không xóa
        System.out.println("Sắp xử lý: " + next.id); // urgent-A

        Task required = tasks.element(); // Bắt buộc phải có head
        System.out.println("Đang chờ: " + required.id); // urgent-A

        Task task;
        while ((task = tasks.poll()) != null) {
            System.out.println("Xử lý: " + task.id);
        }
        // Xử lý: urgent-A
        // Xử lý: urgent-B
        // Xử lý: normal-A

        System.out.println(tasks.peek()); // null
        // tasks.remove(); // NoSuchElementException
    }
}
```

The example uses `Comparator.comparingInt` and `thenComparingLong` from **Java 8+**, combined with `Queue` and `PriorityQueue` available since Java 5. This is a concise way to express a comparator that remains appropriate in modern Java.

Notable design points:

1. **`peek()`** is for previewing a job without removing it.
2. **`element()`** states that at least one job must exist at query time; does not remove it.
3. **`poll()`** is for a consumption loop that stops naturally when empty.
4. **`remove()`** fits if handling an empty queue is treated as an error to report immediately.
5. Adding `sequence` as a secondary criterion gives tied jobs **deterministic order**. `PriorityQueue` itself does not guarantee FIFO among equal-priority jobs.

The demo code runs in **a single thread**. If multiple threads may add or take jobs simultaneously, choose an appropriate concurrent structure instead of directly sharing a mutable `PriorityQueue` without synchronization.

## 11. Notes on `null`, comparators, and concurrent access

### 11.1. `null` and empty queue signal

`PriorityQueue` **cannot hold `null` elements**. Therefore:

```java
Queue<Integer> queue = new PriorityQueue<>();
System.out.println(queue.poll()); // null: rỗng
System.out.println(queue.peek()); // null: rỗng

// queue.offer(null); // Ném NullPointerException
```

Do not use `null` as a "pending job" in `PriorityQueue`. If `null` has business meaning, model it as a state or clearly named object type instead of trying to push it into the queue.

### 11.2. Comparator must remain consistent while element is in the queue

If a comparator uses a **mutable** property such as `Task`'s `priority`, modifying `priority` after insertion will not make the heap reorganize itself. Results of `peek()` or `poll()` may no longer correspond to the new priority the application expects.

Safe approaches usually are:

- Keep properties that determine order **immutable** while the element stays in the queue.
- When priority must change, apply an appropriate **remove-then-reinsert** policy or use a queue design with dedicated update management.
- Do not forget `remove(Object)` can take `O(n)` to find the element needing an update.

In addition, the comparator must obey consistent comparison rules; otherwise, the meaning of "highest-priority head" becomes hard to predict.

### 11.3. `PriorityQueue` is not a concurrent queue

`PriorityQueue` is **not thread-safe**. Do not treat `if (!queue.isEmpty()) queue.remove()` as an atomic operation to avoid empty errors; between the check step and the remove step, another thread may have modified the queue.

When multiple threads produce/consume jobs, `PriorityBlockingQueue` in `java.util.concurrent` is an option for a concurrent priority queue:

- `poll()` remains a **non-blocking** operation and returns `null` if currently empty.
- `take()` waits until an element is available; this is a method of `BlockingQueue`, not one of the four methods being compared.
- Keep resource limits in mind: `PriorityBlockingQueue` is an expandable queue and does not provide enforced capacity limits like a bounded queue.

Do not switch to `PriorityBlockingQueue` solely to "solve" deterministic ordering among tied tasks: a comparator with a secondary criterion is still required if tie-breaking order matters.

## 12. Common mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Assuming `remove()` returns `null` when empty | Unexpected `NoSuchElementException` | Use `poll()` when empty is a normal situation |
| Assuming `element()` retrieves and removes head | Queue is not consumed, may process repeatedly | Use `poll()` or `remove()` to remove |
| Assuming `peek()` always returns first added element | Wrong with `PriorityQueue` | Understand head by comparator |
| Confusing `remove(Object)` with `remove()` | Removes element by value instead of head | Check parameter list and return type |
| Calling `poll()` and continuing to use result without checking | `NullPointerException` when queue is empty | Check for `null` result or use fail-fast contract |
| Treating `PriorityQueue` iterator as a sorted list | Outputs wrong priority order | `poll()` on a copy or sort snapshot by comparator |
| Expecting FIFO order among tied elements | Nondeterministic result by arrival time | Add `sequence` criterion in comparator |
| Mutating field used by comparator after adding element | Heap does not auto-update to new priority | Keep priority key immutable or manage updates |
| Calling `offer(null)` on `PriorityQueue` | `NullPointerException` | Represent missing data outside the queue |
| Sharing `PriorityQueue` across threads unsynchronized | Data races, inconsistent state | Use proper synchronization or `PriorityBlockingQueue` |

## 13. Practice exercises and self-check questions

**Exercise 1 — Fill in the outputs:** A `PriorityQueue<Integer>` calls `offer(8)`, `offer(2)`, `offer(5)` in turn. Predict the results of `peek()`, `element()`, `poll()`, `remove()`, `peek()`, then `poll()`, and `poll()` once more. Record the remaining element count after each operation.

**Suggested answer:** The first two inspections return `2` without removing; `poll()` returns `2`; `remove()` returns `5`; `peek()` returns `8`; `poll()` returns `8`; the final `poll()` returns `null`.

**Exercise 2 — Operations on an empty queue:** Create an empty `PriorityQueue<String>`. Call `poll()`, `peek()`, `remove()`, and `element()` in turn inside appropriate `try/catch` blocks. Explain clearly which methods return a value and which throw `NoSuchElementException`.

**Exercise 3 — Distinguishing overloads:** Create a `Queue<Integer>` containing `10`, `20`, `30`. Compare `remove()` and `remove(Integer.valueOf(20))`. Which method removes the head, which searches by value, and what is the return type of each method?

**Exercise 4 — Priority and tie-breaking order:** Build a `Job` class with `id`, `priority`, `sequence`; create a comparator prioritizing smaller `priority` first and then smaller `sequence`. Demonstrate that `poll()` returns tied `Job` instances in the specified order.

**Exercise 5 — Reading buggy code:** An application uses `peek()` to read a job and calls `peek()` again in a loop without ever calling `poll()`. What can happen? Fix it into a loop that processes until the queue is empty.

### Quick review questions

1. Among the four methods, which two **do not modify** the queue?
2. Which method should be used if **the queue may be empty and that is not an error**?
3. How does `remove()` differ from `remove(Object)` in parameters, meaning, and return type?
4. Why is `PriorityQueue`'s `peek()` not synonymous with "the first element added"?
5. Can priority order be verified by iterating over `PriorityQueue`'s iterator? If not, what should be done?

## 14. Key takeaways

- `remove()` and `poll()` both **retrieve and remove the head**; `element()` and `peek()` both **only inspect the head**.
- When empty: **`remove()`/`element()` throw `NoSuchElementException`**, while **`poll()`/`peek()` return `null`**.
- `remove(Object)` is a different overload: searches for and deletes an element equal to the passed value, returning `boolean`; **not** a head-removal operation.
- With `PriorityQueue`, the head is the leading element by natural order or comparator, **not necessarily the element inserted earlier**.
- `PriorityQueue` does not guarantee iterator traversal in priority order, does not hold `null`, is not self-synchronized; tied elements do not have default FIFO.
- Choose `poll()` for consumption loops that can run out of work, `peek()` to preview, and the two exception-throwing methods when **the absence of a head is genuinely an error**.
