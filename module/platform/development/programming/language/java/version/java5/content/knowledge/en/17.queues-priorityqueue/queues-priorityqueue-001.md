# The Queue Contract and Element Ordering Strategies

`Queue<E>` is a Java Collections interface for a structure with operations to **insert an element into the queue, inspect the head element, and remove the head element**. The key point is that the `Queue` contract **does not by default require every implementation to follow FIFO** (first-in, first-out). How the head element is determined depends on the implementation: there are FIFO queues, priority queues, and queues used in concurrent environments.

This lesson belongs to the **Queue and PriorityQueue** chapter of module `JAVA_VERSION_JAVA5`. The `Queue` interface and `PriorityQueue` appeared in Java 5 and remain practical in modern Java. The content focuses on the API contract, ordering rules still used today, how to choose an appropriate implementation, and common mistakes in real-world code.

## 1. The right mental model for a queue

Imagine three jobs submitted to the system in order A, B, C:

```text
Thứ tự gửi đến:       A -> B -> C

FIFO:                A -> B -> C
Ưu tiên theo độ gấp:  B -> C -> A    (nếu B gấp nhất, rồi đến C)
```

With FIFO, **the element added first is removed first**. With a priority queue, **the head element is the one evaluated as having the highest priority according to the system's comparison rule**, regardless of when it was added. In Java's `PriorityQueue`, "head" means **the smallest element according to the comparator**; to treat larger numbers as higher priority, an appropriate comparator must be configured.

Distinguishing the concepts:

| Term | Meaning |
| --- | --- |
| **Head** | The element that the next inspect or removal command will act on |
| **Tail** | The conceptual position where new elements are added in FIFO |
| **FIFO** | First-in, first-out; commonly used for jobs in order of receipt |
| **Priority order** | Retrieving elements by priority determined by `Comparable` or `Comparator` |
| **Iteration order** | The order when using `for-each` or `iterator()`, which may **differ** from the order retrieved by `poll()` |

The `Queue` API cares about the head element. How elements are stored internally, as well as how the head element is determined, is decided by the implementing class.

## 2. The contract of the six core operations of `Queue<E>`

`Queue<E>` extends `Collection<E>` and defines three groups of operations. Each group has two versions: one version **throws an exception when the operation fails under queue conditions**, and the other **returns a special value**.

| Group | Throws exception on failure | Returns special result on failure |
| --- | --- | --- |
| Insert into queue | `add(e)` | `offer(e)` |
| Retrieve and remove head | `remove()` | `poll()` |
| Inspect head only | `element()` | `peek()` |

### 2.1. Adding elements: `add` and `offer`

```java
Queue<String> queue = new ArrayDeque<>();

boolean addedA = queue.add("A");   // true nếu thành công
boolean addedB = queue.offer("B"); // true nếu thành công
```

- `add(e)` adds an element and returns `true` if successful; for a capacity-bounded queue, if there is no space left, it usually throws `IllegalStateException`.
- `offer(e)` attempts to add and returns `false` when the queue has no room under the normal mechanism of a bounded implementation; other errors such as invalid elements may still throw an exception.
- With `ArrayDeque` and `PriorityQueue`, capacity expands as needed, so `offer` normally returns `true` on valid insertion, except in out-of-resource situations.

**Note:** `offer` does not mean "wait until there is space". If a waiting or timed operation is needed, that is the responsibility of `BlockingQueue` with `put` or `offer(e, timeout, unit)`.

### 2.2. Removing elements: `remove` and `poll`

```java
Queue<String> queue = new ArrayDeque<>();

System.out.println(queue.poll()); // null: đang rỗng
queue.offer("A");
System.out.println(queue.remove()); // A

// queue.remove(); // NoSuchElementException: đang rỗng
```

Both **remove the head element** if it exists. When empty:

- `remove()` throws `NoSuchElementException`.
- `poll()` returns `null`.

This is the **no-argument** version. It differs from `remove(Object o)` inherited from `Collection`, which searches for and removes an element matching a value. Confusing these two overloads can cause code to remove the wrong element.

### 2.3. Inspecting only: `element` and `peek`

```java
Queue<String> queue = new ArrayDeque<>();
queue.offer("A");

System.out.println(queue.peek());    // A
System.out.println(queue.element()); // A
System.out.println(queue.size());    // 1: chưa lấy phần tử ra
```

Both methods **do not remove the head element**. When empty, `element()` throws `NoSuchElementException` while `peek()` returns `null`.

Pragmatic rule: if an empty queue is a **valid situation**, `poll` and `peek` are usually more natural; if the queue **must contain data** according to a business invariant, `remove` and `element` help detect violated assumptions.

## 3. FIFO example with `ArrayDeque`

`ArrayDeque` is a common choice for a queue **in a single thread or externally synchronized**. It implements `Deque`, an interface that extends `Queue` and supports operations at both ends.

**Standalone runnable example:**

```java
import java.util.ArrayDeque;
import java.util.Queue;

public class FifoDemo {
    public static void main(String[] args) {
        Queue<String> jobs = new ArrayDeque<>();

        jobs.offer("A");
        jobs.offer("B");
        jobs.offer("C");

        System.out.println(jobs.peek()); // A

        while (!jobs.isEmpty()) {
            System.out.println(jobs.poll());
        }
        // A
        // B
        // C

        System.out.println(jobs.poll()); // null
    }
}
```

Here, `offer` calls add A, B, C in order, and `poll` returns them in the order they were added. The program uses the variable type `Queue<String>`, so consumer code expresses the **required contract** instead of depending directly on the entire `ArrayDeque` API.

`ArrayDeque` is **not synchronized**, does not accept `null` elements, and has very low average cost for adding/removing at both ends. It was added after Java 5 but remains an appropriate choice in modern Java for FIFO or a `Deque` structure.

## 4. `PriorityQueue`: head element determined by comparison relation

`PriorityQueue<E>` implements a priority queue, organized internally using a **heap**. Under natural ordering, the head element is the **smallest** element. This differs from the intuition "larger number means higher priority".

**Simple example:**

```java
import java.util.PriorityQueue;
import java.util.Queue;

public class PriorityQueueDemo {
    public static void main(String[] args) {
        Queue<Integer> priorities = new PriorityQueue<>();

        priorities.offer(30);
        priorities.offer(10);
        priorities.offer(20);

        System.out.println(priorities.peek()); // 10
        System.out.println(priorities.poll()); // 10
        System.out.println(priorities.poll()); // 20
        System.out.println(priorities.poll()); // 30
    }
}
```

The output `10, 20, 30` comes from the **natural ordering** of `Integer`, independent of the insertion order `30, 10, 20`.

If you want **the largest value retrieved first**, provide a reversed comparator:

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

Queue<Integer> highestFirst =
    new PriorityQueue<>(Comparator.reverseOrder());

highestFirst.offer(30);
highestFirst.offer(10);
highestFirst.offer(20);

System.out.println(highestFirst.poll()); // 30
System.out.println(highestFirst.poll()); // 20
System.out.println(highestFirst.poll()); // 10
```

Remember that `PriorityQueue` is not synchronized and **makes no FIFO guarantee among elements with the same priority**.

## 5. Natural ordering and `Comparator`

`PriorityQueue` must know how to compare elements to select the head. There are two options:

1. **Natural ordering:** elements implement `Comparable`, such as `Integer` and `String`; if no comparator is passed, elements must be mutually comparable.
2. **Custom ordering:** pass a `Comparator<E>` to express business priority, without forcing business objects to implement `Comparable`.

A comparison table:

| Configuration | Element retrieved first |
| --- | --- |
| `new PriorityQueue<Integer>()` | Smaller number |
| `new PriorityQueue<>(Comparator.reverseOrder())` | Larger number |
| `Comparator.comparingInt(Task::priority)` | Task with smaller `priority` |
| `Comparator.comparingInt(Task::priority).reversed()` | Task with larger `priority` |

With a comparator, **"high priority" is an application-defined rule**. Java only requires a comparison relation to determine the head element.

### Business example: processing requests by priority

The following example uses the convention that smaller `priority` needs earlier processing:

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class TicketScheduler {
    static final class Ticket {
        final String id;
        final int priority;

        Ticket(String id, int priority) {
            this.id = id;
            this.priority = priority;
        }
    }

    public static void main(String[] args) {
        Queue<Ticket> pending = new PriorityQueue<>(
            Comparator.comparingInt(ticket -> ticket.priority)
        );

        pending.offer(new Ticket("normal", 3));
        pending.offer(new Ticket("urgent", 1));
        pending.offer(new Ticket("high", 2));

        while (!pending.isEmpty()) {
            System.out.println(pending.poll().id);
        }
        // urgent
        // high
        // normal
    }
}
```

You should use `Comparator.comparingInt(...)` or `Integer.compare(a, b)` instead of subtraction `a.priority - b.priority`: subtraction can **overflow integers** and corrupt ordering when two values are near opposite ends of the `int` range.

If there is no comparator and elements do not implement a suitable `Comparable`, insertion may throw `ClassCastException`. Mixing types that cannot be compared with each other can also lead to errors.

## 6. Removal order is not iteration order

A common misconception is thinking `PriorityQueue` stores elements as a **fully sorted list**. Internally it is a heap, so it only guarantees that the **head** is the minimum element according to the comparator. Therefore:

- `peek()` reveals the element with the highest priority at the head.
- Consecutive `poll()` calls return elements in priority order.
- `iterator()`, `for-each`, `toString()`, and `toArray()` **are not guaranteed to return elements in sorted priority order**.

**Correct example to obtain a list in priority order:**

```java
import java.util.ArrayList;
import java.util.List;
import java.util.PriorityQueue;

PriorityQueue<Integer> original = new PriorityQueue<>();
original.offer(40);
original.offer(10);
original.offer(30);
original.offer(20);

PriorityQueue<Integer> copy = new PriorityQueue<>(original);
List<Integer> sortedByPriority = new ArrayList<>();

while (!copy.isEmpty()) {
    sortedByPriority.add(copy.poll());
}

System.out.println(sortedByPriority); // [10, 20, 30, 40]
System.out.println(original.size());  // 4: dữ liệu gốc còn nguyên
```

Because it only reads from a copy, `original` remains intact. If you only want to sort once and do not need queue operations, sometimes **sorting a `List`** with `sort` is more suitable. Choose `PriorityQueue` when you need to **continuously add new jobs and retrieve the next priority job**.

## 7. When priorities are equal: no default FIFO

Suppose two jobs both have `priority = 1`. If the comparator returns `0` when comparing them, `PriorityQueue` **does not guarantee preserving the order in which they were added**. This can cause business bugs when the requirement is: "for equal priority, the job that arrived first is executed first".

To obtain deterministic order, use a secondary criterion that stays fixed, for example a **job receipt sequence number**.

**Example with a tie-breaker:**

```java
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
        Queue<Task> tasks = new PriorityQueue<>(
            Comparator.comparingInt((Task t) -> t.priority)
                .thenComparingLong(t -> t.sequence)
        );

        tasks.offer(new Task("A", 2, 0));
        tasks.offer(new Task("B", 1, 1));
        tasks.offer(new Task("C", 1, 2));
        tasks.offer(new Task("D", 2, 3));

        while (!tasks.isEmpty()) {
            System.out.println(tasks.poll().name);
        }
        // B
        // C
        // A
        // D
    }
}
```

The comparator above establishes an order of **ascending priority, then ascending sequence**. As long as each job is assigned a unique, immutable `sequence` that accurately reflects receipt order, removal order is well-defined. In a multithreaded system, assigning sequences must be coordinated, for instance using `AtomicLong.getAndIncrement()`; sequence assignment needs to align with the moment the system considers a "job received".

**Do not mutate the sort key while an element is still inside a `PriorityQueue`.** If `priority` is changed after insertion, the heap does not automatically reorder the element according to the new value. Properties used for comparison should be designed as immutable; if priority needs to change, remove the old element and re-insert the updated version, taking cost and consistency into account.

## 8. Choosing an implementation matching ordering rules and runtime environment

The classes below are still used in modern Java:

| Implementation | Element retrieval order | Safe for concurrent access? | Suitable scenario |
| --- | --- | --- | --- |
| `ArrayDeque` | FIFO when using `offer`/`poll` via `Queue` | No | Simple queue in a single thread |
| `PriorityQueue` | By natural ordering or comparator | No | Priority scheduler in a single thread |
| `ConcurrentLinkedQueue` | FIFO | Yes | Multiple threads adding/removing, no need to wait for new elements |
| `ArrayBlockingQueue` | FIFO | Yes | Producer–consumer with **fixed capacity** and waiting mechanism |
| `LinkedBlockingQueue` | FIFO | Yes | Producer–consumer; consider explicit capacity limit |
| `PriorityBlockingQueue` | By natural ordering or comparator | Yes | Multiple threads taking jobs by priority, can wait when empty |

`ArrayDeque` was added in Java 6, while the concurrent APIs above live in `java.util.concurrent`. They are all still useful today, but there is no single "best" implementation for every case.

**Note:** `PriorityBlockingQueue` is a priority queue **unbounded by a fixed capacity**; `initialCapacity` is only the initial capacity, not a hard limit. `put` does not wait due to the queue being full in the sense of a bounded queue, though `take` can wait when the queue is empty. If you need to **limit the number of pending jobs** to avoid excessive memory usage, design a separate backpressure mechanism or choose a `BlockingQueue` with an appropriate bounded capacity.

## 9. `Queue` and `Deque`: two ends do not mean two priority orders

`Deque<E>` is a **double-ended queue** interface, supporting inserting, inspecting, and removing at the head or tail. It can be used as:

- FIFO via `offerLast(e)` and `pollFirst()`.
- LIFO (stack) via `push(e)` and `pop()` or `offerFirst(e)` and `pollFirst()`.

Example:

```java
import java.util.ArrayDeque;
import java.util.Deque;

Deque<String> steps = new ArrayDeque<>();
steps.push("first");
steps.push("second");

System.out.println(steps.pop()); // second
System.out.println(steps.pop()); // first
```

That is **LIFO**, not priority order determined by a comparator. When designing APIs, use `Queue` if you only need to operate on the head; use `Deque` if there is an intentional need to operate on both ends.

## 10. Queue in concurrent programming: `poll` is not `take`

A queue is often used to exchange jobs between a producer thread (*producer*) and a processing thread (*consumer*). When a thread calls `poll()` and the queue is empty, it **immediately returns `null`**, without waiting for new work.

With `BlockingQueue`, extended methods express waiting behavior:

| Need | API | When not immediately possible |
| --- | --- | --- |
| Try adding immediately | `offer(e)` | Returns `false` if bounded queue is full |
| Add and wait for space | `put(e)` | Waits until space is available or interrupted |
| Try removing immediately | `poll()` | Returns `null` if empty |
| Remove and wait for element | `take()` | Waits until an element is available or interrupted |
| Try adding/removing within timeout | `offer(e, timeout, unit)` / `poll(timeout, unit)` | Waits bounded time then returns special result if timed out |

**Minimal bounded producer–consumer example:**

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class ProducerConsumerDemo {
    public static void main(String[] args)
            throws InterruptedException {
        BlockingQueue<String> jobs = new ArrayBlockingQueue<>(2);

        Thread producer = new Thread(() -> {
            try {
                jobs.put("one");
                jobs.put("two");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        producer.start();
        System.out.println(jobs.take()); // one
        System.out.println(jobs.take()); // two
        producer.join();
    }
}
```

In this snippet, `put` and `take` coordinate safely between two threads, and `ArrayBlockingQueue<>(2)` limits the number of elements that can reside in the queue. That is **blocking FIFO**, not a priority queue. When a real program needs to stop a worker, there must be an explicit completion or cancellation mechanism rather than letting `take()` wait indefinitely.

**Do not share a regular `PriorityQueue` and call `offer`/`poll` concurrently from multiple threads** without synchronization; it is not thread-safe. If priority order is needed in producer–consumer, consider `PriorityBlockingQueue` along with appropriate load-limiting, tie-breaking, and shutdown policies.

## 11. Performance and costs to know

For heap-based `PriorityQueue`:

| Operation | Typical guaranteed complexity |
| --- | --- |
| `offer(e)` / `add(e)` | `O(log n)` |
| `poll()` / `remove()` (no-arg) | `O(log n)` |
| `peek()` / `element()` | `O(1)` |
| `contains(o)` | `O(n)` |
| `remove(Object o)` | `O(n)` |

With `ArrayDeque`, adding and removing at both ends have `O(1)` average or amortized cost. Thus, if business logic needs FIFO and has no priority rules, `ArrayDeque` is usually simpler and avoids sorting overhead.

The complexities above reflect data structure behavior; actual runtime also depends on the comparator, memory allocation, and data size. If a comparator is expensive or reads mutable external state, both cost and correctness are affected.

## 12. Common mistakes and how to avoid them

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Assuming every `Queue` is FIFO | `PriorityQueue` selects by comparator | Read the implementation contract, identify the head |
| Assuming `PriorityQueue` retrieves larger numbers first | Natural ordering usually retrieves the smallest number first | Use `Comparator.reverseOrder()` if needed |
| Iterating a `PriorityQueue` and expecting sorted results | Iterator does not guarantee priority order | Copy then `poll`, or sort a list |
| Assuming elements with equal priority are processed FIFO | No stability guarantee | Add a sequence tie-breaker |
| Mutating an object's `priority` while in the heap | The heap does not self-adjust after field changes | Use immutable fields or remove and re-add |
| Using `peek` to get a job and forgetting `poll` | `peek` does not remove the element | Use `poll` if you want to remove it |
| Calling `remove()` on an empty queue | Throws `NoSuchElementException` | Use `poll` if empty is normal |
| Adding `null` to `ArrayDeque`/`PriorityQueue` | These implementations reject `null` | Use valid data; represent "no work" by an empty queue |
| Treating `offer` as a waiting operation | `offer` usually returns immediately | Use `BlockingQueue.put` when waiting for space is needed |
| Sharing a `PriorityQueue` across threads without locking | Not thread-safe | Use `PriorityBlockingQueue` or proper synchronization |
| Comparing using `a.priority - b.priority` | Can overflow integers | Use `Integer.compare` or `Comparator.comparingInt` |
| Thinking `PriorityBlockingQueue` is a bounded queue | It has no hard capacity limit | Design backpressure/job-limiting mechanisms |

### Why is `null` usually unsuitable?

`poll()` and `peek()` use `null` to signal an empty queue. Therefore, many commonly used `Queue` implementations (including `ArrayDeque`, `PriorityQueue`, and common concurrent queues) **do not allow inserting null**. The `Queue` contract may have implementations that permit null, but using null as an element makes it hard to distinguish "empty" from "null element". Represent the absence of work using an empty queue or an explicit business value type.

## 13. Practice exercises: predicting order and choosing APIs

### Exercise 1: FIFO or priority?

```java
Queue<Integer> fifo = new ArrayDeque<>();
Queue<Integer> priority = new PriorityQueue<>();

for (int value : new int[]{8, 3, 5}) {
    fifo.offer(value);
    priority.offer(value);
}

System.out.println(fifo.poll());
System.out.println(priority.poll());
```

**Answer:** the first line prints `8` because FIFO retrieves the first added element; the second line prints `3` because `PriorityQueue<Integer>` uses ascending natural order.

### Exercise 2: When empty

Given `Queue<String> q = new ArrayDeque<>();`. Predict `q.peek()`, `q.element()`, `q.poll()`, and `q.remove()`.

**Answer:** `peek()` and `poll()` return `null`; `element()` and `remove()` throw `NoSuchElementException`.

### Exercise 3: Two jobs with equal priority

```java
Comparator<Ticket> byPriority =
    Comparator.comparingInt(ticket -> ticket.priority);
```

Suppose we add `A(priority=1)`, `B(priority=1)`, `C(priority=2)`. Can we guarantee A always comes out before B?

**Answer:** no. The comparator above treats A and B as having the same priority and `PriorityQueue` does not guarantee FIFO on ties. To guarantee order, add a `sequence` in receipt order and use `thenComparingLong` as in section 7.

### Exercise 4: Choosing a structure

An application has three needs:

1. Process files in receipt order in a single thread.
2. Retrieve the error with the highest severity to process in a single thread.
3. One thread reads jobs and multiple other threads continuously submit jobs, bounded to at most 100 pending jobs.

**Hint:** `ArrayDeque` for requirement 1; `PriorityQueue` with a properly oriented comparator for requirement 2; `ArrayBlockingQueue<>(100)` for requirement 3. If requirement 3 also needs priority, you must design a way to coordinate **bounded capacity and priority order**; `PriorityBlockingQueue` alone does not enforce a hard capacity limit.

## 14. Rules to apply in modern Java

1. View `Queue` as a **contract for operating on the head**, without assuming FIFO if the implementation is unknown.
2. Know the three operation pairs clearly: `add/offer`, `remove/poll`, and `element/peek`; choose based on how the system handles failure or an empty queue.
3. Use `ArrayDeque` for simple single-threaded FIFO; use `PriorityQueue` when you want to **continuously add data and retrieve the highest-priority element** according to a comparison rule.
4. For `PriorityQueue`, natural ordering places the **smallest** element at the head; use an explicit comparator if business priority differs.
5. Do not rely on the order of `iterator()` or `toString()` of `PriorityQueue`. If you want data in priority order, retrieve via `poll()`, preferably on a copy if the original queue must be preserved.
6. If stability among equal-priority elements is required, add a fixed secondary key like `sequence`. Avoid mutating fields used for comparison once an element has been added.
7. Choose `ConcurrentLinkedQueue`, `BlockingQueue`, or `PriorityBlockingQueue` when sharing across threads is needed. Consider load limits, timeouts, and worker termination according to system requirements.

Understanding the **`Queue` contract** and the **ordering rules of each implementation** properly helps avoid bugs such as processing jobs in the wrong order, misunderstanding the head element, and designing queues unsuitable for concurrent environments. These principles remain the practical foundation of Java Collections today.
