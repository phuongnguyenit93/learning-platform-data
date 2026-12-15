# PriorityQueue and Priority-Based Data Processing in Java 27

`PriorityQueue<E>` in `java.util` is a structure in the Java Collections Framework for selecting **the highest-priority element according to a comparison rule defined by the program**. Unlike a FIFO queue (first-in, first-out), `PriorityQueue`'s retrieval order is determined by **natural ordering** (`Comparable`) or a `Comparator`.

For Java 27, `PriorityQueue` is a stable Java SE API, not a preview feature. Examples in this lesson use generics, records, method references, and comparators that are officially supported; they do not rely on obsolete techniques. The lesson moves from the priority heap concept to designing task queues, Top-K algorithms, and practical operational considerations.

## 1. Understanding priority queues and the queue head

Suppose a system has three requests:

- Request A: priority level 3 (low).
- Request B: priority level 1 (urgent).
- Request C: priority level 2 (medium).

Under the convention that **a smaller number means higher urgency**, the required processing order is **B → C → A**, even though A arrived first. With `PriorityQueue`, we declare the corresponding comparison order and call `poll()` to retrieve each request.

Per the Java SE 27 `PriorityQueue` specification:

- The queue is backed by a **priority heap**; the head element (*head*) is the **least element according to the comparator/natural ordering**.
- `offer`/`add` inserts an element and maintains the heap property.
- `peek` inspects the head without removing it; `poll` retrieves and removes the head.
- FIFO order is not guaranteed for elements that compare equal.
- `null` elements are disallowed. If no comparator is supplied, elements must have a mutually comparable natural ordering.
- The structure is **unbounded by the API**, though still constrained by actual memory.
- Not internally synchronized for safe concurrent modification by multiple threads.

### 1.1. A min-heap is not a sorted list

A **min-heap** guarantees that the root element is less than or equal to its children under the comparison rule, but it **does not** guarantee that remaining elements appear in ascending order when traversed with an iterator.

One way to visualize the numbers `[2, 4, 3, 9, 8, 7]`:

```text
          2        ← smallest element at root
        /   \
       4     3
      / \   /
     9   8 7

    2 ≤ 4 and 2 ≤ 3
    4 ≤ 9 and 4 ≤ 8
    3 ≤ 7
```

The tree above illustrates only the heap property; it is **not a memory layout or internal ordering guaranteed by Java**. On additions/removals, the structure may be rearranged to preserve the heap invariant.

Therefore:

- `peek()` shows the next priority element.
- Repeatedly calling `poll()` yields elements in priority order.
- `iterator()`, `forEach`, `toArray()`, `toString()`, and `stream()` **must not be treated as a way to retrieve all elements in priority order**.

## 2. Creating a PriorityQueue and using basic operations

Standalone example runnable on JDK 27:

```java
// File: PriorityNumbersDemo.java
import java.util.PriorityQueue;

public class PriorityNumbersDemo {
    public static void main(String[] args) {
        PriorityQueue<Integer> queue = new PriorityQueue<>();

        queue.offer(8);
        queue.offer(3);
        queue.offer(5);
        queue.offer(3);
        queue.offer(1);

        System.out.println("Count: " + queue.size());
        System.out.println("Queue head: " + queue.peek());

        Integer next;
        while ((next = queue.poll()) != null) {
            System.out.println("Processing: " + next);
        }

        System.out.println("Is empty: " + queue.isEmpty());
    }
}
```

Output:

```text
Count: 5
Queue head: 1
Processing: 1
Processing: 3
Processing: 3
Processing: 5
Processing: 8
Is empty: true
```

`Integer` has ascending natural ordering, so the head is the smallest number. The queue permits duplicate values: both `3`s are kept and retrieved. `poll()` returns `null` when empty; because `PriorityQueue` forbids `null` elements, the loop can safely use the return value to terminate.

### 2.1. Queue method pairs

`PriorityQueue` implements the `Queue<E>` interface. This interface provides method pairs with the same purpose but **different behavior on failure/emptiness**.

| Purpose | Returns Special Value | Exception-Throwing Version | PriorityQueue Specifics |
| --- | --- | --- | --- |
| Insert element | `offer(e)` | `add(e)` | Both insert by priority; do not treat `false` as a "queue full" signal since PriorityQueue has no logical capacity cap |
| Inspect head | `peek()` returns `null` if empty | `element()` throws `NoSuchElementException` if empty | Does not remove element |
| Retrieve and remove head | `poll()` returns `null` if empty | `remove()` throws `NoSuchElementException` if empty | Re-adjusts heap after removal |
| Remove specific element | — | `remove(Object)` returns `boolean` | Removes one element equal under `equals`; **distinct** from zero-arg `remove()` |
| Check presence | `contains(Object)` | — | Scans using `equals`, not binary search by comparator |
| Check size | `size()` | — | Returns current element count |
| Inspect comparator | `comparator()` | — | Returns configured comparator or `null` if using natural ordering |

If the queue can legitimately be empty in normal workflow, `poll()` and `peek()` are usually convenient. If an element must exist at the call site, `remove()` or `element()` surfaces violated assumptions loudly via an exception.

### 2.2. Complexity per Java SE 27 documentation

| Operation | PriorityQueue Implementation Complexity |
| --- | --- |
| `offer(e)`, `add(e)` | `O(log n)` |
| `poll()`, `remove()` (remove head) | `O(log n)` |
| `peek()`, `element()` | `O(1)` |
| `size()` | `O(1)` |
| `contains(Object)` | `O(n)` |
| `remove(Object)` | `O(n)` |

Where `n` is the number of elements. These complexities are implementation notes in `PriorityQueue`'s API docs, not a promise that every `Queue` has identical performance. Any operation invoking a complex comparator must also account for comparison cost.

## 3. Controlling priority with Comparable and Comparator

### 3.1. Natural ordering: smallest element first

When no comparator is passed:

```java
PriorityQueue<Integer> minQueue = new PriorityQueue<>();
minQueue.offer(10);
minQueue.offer(30);
minQueue.offer(20);

System.out.println(minQueue.poll()); // 10
System.out.println(minQueue.poll()); // 20
System.out.println(minQueue.poll()); // 30
```

Types such as `Integer` and `String` have natural ordering defined via `Comparable`. For custom types not implementing `Comparable`, you must implement a meaningful comparison rule if natural ordering is desired.

Example:

```java
record Score(String student, int points) implements Comparable<Score> {
    @Override
    public int compareTo(Score other) {
        return Integer.compare(points, other.points);
    }
}
```

The rule here prioritizes lower scores first; `Score` instances with equal points may come out in arbitrary order. Note that a `record` **does not automatically implement `Comparable`**: only by declaring `implements Comparable<Score>` and implementing `compareTo` as above can natural ordering be used.

### 3.2. Max-heap: largest element first

`PriorityQueue` always yields the **least element under its configured ordering**. To retrieve the largest number first, **reverse the comparator**:

```java
import java.util.Comparator;
import java.util.PriorityQueue;

public class MaxQueueDemo {
    public static void main(String[] args) {
        PriorityQueue<Integer> highestFirst =
                new PriorityQueue<>(Comparator.reverseOrder());

        highestFirst.offer(10);
        highestFirst.offer(30);
        highestFirst.offer(20);

        while (!highestFirst.isEmpty()) {
            System.out.println(highestFirst.poll());
        }
    }
}
```

Output:

```text
30
20
10
```

`Comparator.reverseOrder()` is a clear way to express descending order for types with natural ordering. There is no need to negate input numbers to simulate a max-heap.

### 3.3. Multi-criteria comparator for real-world tasks

Suppose a system uses this convention:

- Urgency `1` is processed before `2`, then `3`.
- Tasks with the same priority are processed by **intake sequence number** (`sequence`), smaller first.

Complete code:

```java
// File: PriorityTaskDemo.java
import java.util.Comparator;
import java.util.PriorityQueue;

public class PriorityTaskDemo {
    record Task(String id, int priority, long sequence) {
    }

    public static void main(String[] args) {
        Comparator<Task> byPriorityThenSequence =
                Comparator.comparingInt(Task::priority)
                          .thenComparingLong(Task::sequence);

        PriorityQueue<Task> tasks =
                new PriorityQueue<>(byPriorityThenSequence);

        tasks.offer(new Task("generate-report", 3, 0));
        tasks.offer(new Task("critical-incident", 1, 1));
        tasks.offer(new Task("answer-ticket", 2, 2));
        tasks.offer(new Task("review-payment", 2, 3));

        Task next;
        while ((next = tasks.poll()) != null) {
            System.out.println(next.priority() + ": " + next.id());
        }
    }
}
```

Output:

```text
1: critical-incident
2: answer-ticket
2: review-payment
3: generate-report
```

`Comparator.comparingInt(Task::priority)` defines the primary criterion; `thenComparingLong(Task::sequence)` breaks ties on the primary criterion. A `record` keeps component data immutable, ensuring comparison keys are not accidentally mutated while inside the queue.

**Note on stability:** `PriorityQueue` does not guarantee FIFO when the comparator evaluates two elements as equal. The example above has deterministic output because every `sequence` is unique and unchanging. If both `priority` and `sequence` collide, relative order between those tasks is again unspecified. In multithreaded systems, sequence counters must be generated using appropriate synchronization or atomic operations.

### 3.4. Writing accurate, maintainable comparison rules

A `Comparator` must produce a consistent ordering: never arbitrarily change the comparison outcome for a pair of elements while they reside in the queue.

- Prefer `Comparator.comparingInt(...)`, `comparingLong(...)`, `thenComparing(...)`, or `Integer.compare(a, b)`.
- Avoid writing `a.priority() - b.priority()`: `int` subtraction can **overflow** and invert ordering.
- Add sufficiently specific tie-breakers whenever deterministic, repeatable results are required.
- Avoid performing I/O, causing side effects, or reading time-varying values inside a comparator; heaps assume a consistent comparison rule.
- Two elements with `compare(a,b) == 0` **do not necessarily** have `a.equals(b) == true`. A queue allows duplicates; it is **not a Set**.
- `PriorityQueue` forbids `null` regardless of whether the comparator handles nulls.

## 4. Traversing and exporting data in true priority order

A common mistake is believing `for (E value : queue)` or `queue.stream()` yields elements in `poll()` order. This is **not guaranteed**.

Do not use the following code to display a prioritized list:

```java
// Does not guarantee priority order:
for (Task task : tasks) {
    System.out.println(task);
}

// stream() also provides no inherent priority ordering:
tasks.stream().forEach(System.out::println);
```

### 4.1. Polling in order — draining the queue

```java
while (!queue.isEmpty()) {
    System.out.println(queue.poll());
}
```

Each `poll` removes the head and maintains the heap so the next head matches the comparator. When the loop finishes, the source queue is **empty**.

### 4.2. Copying to iterate in order without destroying the original queue

```java
PriorityQueue<Task> snapshot = new PriorityQueue<>(tasks);

while (!snapshot.isEmpty()) {
    Task next = snapshot.poll();
    System.out.println(next.id());
}

System.out.println("Original queue remaining: " + tasks.size());
```

`PriorityQueue`'s copy constructor preserves the source queue's ordering rule. Repeatedly calling `poll()` on the **copy** yields results in priority order without altering the original queue's structure. However, this is a **shallow** copy: elements are still references to the original objects. If elements are mutable and comparator keys are modified, merely copying the queue does not solve the issue.

If you need a final sorted list, copy elements into a `List` and call `sort(comparator)` with the **same comparator**. When using natural ordering, sort by natural ordering accordingly. This suits report generation, whereas `PriorityQueue` is optimized for repeatedly picking the highest-priority item.

## 5. Changing priority, removing, or canceling tasks

`PriorityQueue` has no `decreaseKey` or `updatePriority` API to edit an element's comparison key in place and automatically restore the heap.

**Do not mutate key fields of an object inside the queue and expect `peek()` or `poll()` to reorder automatically.** The comparator is not re-run across elements just because an object mutated.

How to handle this for moderately sized datasets:

1. Identify the element to update by its identifier or managed reference.
2. Remove the old element via `remove(Object)`.
3. Create a new record with the updated priority and `offer(...)` it back.

Example (using the `Task` record declared in `PriorityTaskDemo` above):

```java
Task oldTask = new Task("answer-ticket", 2, 2);

// Assuming oldTask equals an element currently in the queue:
if (tasks.remove(oldTask)) {
    tasks.offer(new Task(oldTask.id(), 1, oldTask.sequence()));
}
```

`remove(Object)` uses `equals` to locate an element and costs `O(n)`. If two `equals`-matched elements exist, the API only guarantees removing **one** matching element. Therefore, task-management applications should give tasks distinct identifiers rather than relying solely on `priority` for identity.

In large algorithmic problems (such as shortest paths), a common technique is **inserting a new record and ignoring stale records** upon polling by comparing against the latest state in a map. This *lazy invalidation* technique should only be used when the application properly bounds correctness and memory overhead of stale entries.

## 6. Applied example: finding the K largest values in a data stream

To retain the **K largest numbers** out of `n` numbers, use a **min-heap with at most K elements**:

1. While the heap has fewer than K elements, add the new element.
2. Once at size K, the head is the **smallest among the K retained values**.
3. If the new number is greater than the head, remove the head and add the new number; otherwise skip it.
4. After processing all inputs, the heap holds the K largest numbers (or fewer if the input was shorter).

Standalone code:

```java
// File: TopKDemo.java
import java.util.ArrayList;
import java.util.List;
import java.util.PriorityQueue;

public class TopKDemo {
    static List<Integer> largestK(List<Integer> values, int k) {
        if (k < 0) {
            throw new IllegalArgumentException("k must not be negative");
        }
        if (k == 0) {
            return List.of();
        }

        PriorityQueue<Integer> minHeap = new PriorityQueue<>();

        for (int number : values) {
            if (minHeap.size() < k) {
                minHeap.offer(number);
            } else if (number > minHeap.peek()) {
                minHeap.poll();
                minHeap.offer(number);
            }
        }

        List<Integer> result = new ArrayList<>(minHeap.size());
        while (!minHeap.isEmpty()) {
            result.add(minHeap.poll()); // Ascending order within Top-K group
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        System.out.println(largestK(List.of(9, 4, 8, 16, 12, 3), 3));
    }
}
```

Output:

```text
[9, 12, 16]
```

This example returns the **K largest elements (retaining duplicates if present)** in **ascending** order. If the goal is placing the largest element first, reverse or sort the output list after the algorithm finishes.

- Time: `O(n log k)` when `k ≥ 1` and much smaller than `n` (more precisely, the heap holds at most `min(k,n)` elements).
- Extra space: `O(min(k,n))` for the heap, plus the result list of the same order.
- If `k` exceeds the input count, all input numbers are returned in ascending order.
- If `k == 0`, returns an empty list. If `k < 0`, throws `IllegalArgumentException`.

This is a case where `PriorityQueue` is typically more efficient than sorting all `n` elements just to extract a small Top-K group.

## 7. Applied example: picking the job with the nearest due time

`PriorityQueue` can also order jobs by scheduled execution time:

```java
// File: DueTasksDemo.java
import java.time.Instant;
import java.util.Comparator;
import java.util.PriorityQueue;

public class DueTasksDemo {
    record DueTask(String id, Instant dueAt) {
    }

    public static void main(String[] args) {
        PriorityQueue<DueTask> jobs =
                new PriorityQueue<>(Comparator.comparing(DueTask::dueAt));

        jobs.offer(new DueTask(
                "invoice", Instant.parse("2026-11-27T10:00:00Z")));
        jobs.offer(new DueTask(
                "notification", Instant.parse("2026-11-27T09:00:00Z")));

        Instant now = Instant.parse("2026-11-27T09:30:00Z");

        while (!jobs.isEmpty() && !jobs.peek().dueAt().isAfter(now)) {
            System.out.println("Ready: " + jobs.poll().id());
        }
        DueTask waiting = jobs.peek();
        System.out.println("Waiting: "
                + (waiting == null ? "(none)" : waiting.id()));
    }
}
```

Output:

```text
Ready: notification
Waiting: invoice
```

`peek` inspects the earliest job. When `dueAt` has not reached `now`, the program leaves the job in the queue rather than executing it immediately. The `waiting == null` check also safely handles the case where all jobs have been drained.

**Warning:** `PriorityQueue` does not invoke callbacks, wait for timestamps, or provide a blocking `take()` when empty. The example above only demonstrates **selecting** due jobs during a check. To implement a real scheduler, consider `ScheduledExecutorService`; for a queue of delayed elements that waits until expiration, use `DelayQueue` (elements must implement `Delayed`). Never build a scheduler with a busy loop calling `peek()` continuously without a waiting strategy.

## 8. Safety and operational limits

### 8.1. PriorityQueue is not thread-safe

Per Java SE 27, `PriorityQueue` is unsynchronized. If multiple threads access the same queue and at least one thread modifies its contents, the program must use proper synchronization or a corresponding thread-safe structure.

For multithreaded producer–consumer workflows needing priority:

```java
import java.util.concurrent.PriorityBlockingQueue;

PriorityBlockingQueue<Integer> work = new PriorityBlockingQueue<>();
work.offer(3);
work.offer(1);

Integer highestPriority = work.take(); // 1; take() blocks when queue is empty
```

The snippet above is a **fragment intended inside a method that can declare `throws InterruptedException`** or appropriately catch/restore interrupt status. `PriorityBlockingQueue` provides synchronization and `take()` waits when empty; however, it remains **unbounded**, offering no built-in cap on backlog size. Equal-priority elements are also not guaranteed FIFO order without a secondary key.

For systems needing **backpressure or capacity bounds**, implement external bounding or choose an appropriate queue/architecture. `new PriorityQueue<>(1000)` and `new PriorityBlockingQueue<>(1000)` only specify **initial capacity**, not a hard limit of 1000 elements.

### 8.2. Do not let priority depend on mutable state

If a comparator reads `task.priority()` from a mutable object, mutating `priority` after `offer` can corrupt heap order. Instead:

- Prefer records or immutable objects for comparison keys.
- When changing priority, remove and re-offer a new record, or use controlled lazy invalidation.
- Never write comparators referencing the system clock, external memory, or continuously changing config variables.
- Avoid methods with side effects inside comparators, as the comparator may be called multiple times in an API-unspecified order.

### 8.3. Priority does not guarantee fairness

A level-`3` task may wait indefinitely if level-`1` tasks keep arriving. This is **starvation** inherent to priority policies, not a heap bug.

If bounded wait times are required, consider adding policies such as **aging** (gradually raising priority of waiting tasks), priority-tier grouping, per-type quotas, or round-robin scheduling. If aging changes a priority value, update the queue structure properly; never let the comparator read a changing priority field without re-heaping.

### 8.4. Memory usage

`PriorityQueue` is described as *unbounded*: element count is not restricted by a maximum capacity parameter. The internal heap array grows as needed; exact growth policies are **not** stable API contracts.

In systems receiving tasks faster than they are processed, monitor queue length, ingress/egress rates, and heap size. Continuously growing `size()` signals a need to throttle ingress, scale processing capacity, or apply rejection/load-shedding policies.

## 9. Choosing the right data structure

| Need | Structure/API to Consider | Why |
| --- | --- | --- |
| Repeatedly take min/max element by comparator | `PriorityQueue` | Constant `peek`, logarithmic `offer`/`poll` |
| Traverse all sorted data once | `List` then `sort` | No heap needed if processed mainly in one pass |
| Receive elements in FIFO order | `ArrayDeque` or suitable FIFO queue | Arrival-time order, not priority |
| Inspect both min and max / ordered set lookups | `TreeSet`/`TreeMap` depending on problem | Supports ordered traversal, though set/map semantics differ from queue and deduplicate by comparator |
| Multiple threads processing jobs by priority | `PriorityBlockingQueue` | Thread-safe, has `take()`; still unbounded and does not break ties stably |
| Retrieve element only after delay expires | `DelayQueue` | `take()` waits until a `Delayed` element becomes eligible |
| Run tasks after delay / on schedule via executor | `ScheduledExecutorService` | Manages scheduled execution, not just queued data |
| Keep only K largest elements of a large dataset | `PriorityQueue` of size ≤ K | Avoids sorting the entire source |

Do not pick `PriorityQueue` simply because the name sounds fast. It fits best when **repeatedly selecting the leading element under a priority rule**, not for random access or searching for an element by ID.

## 10. Common mistakes and fixes

| Issue | Cause | Fix |
| --- | --- | --- |
| `poll()` returns reverse of desired order | Comparator sorts opposite to intended priority | Clarify whether smaller or larger numbers mean higher priority; use `reverseOrder()` or matching comparator |
| `forEach`/`stream` prints unexpected order | Iterator and spliterator do not guarantee sorted order | Copy the queue then `poll`, or sort a snapshot with the comparator |
| Two equal-priority tasks swap order across runs | `PriorityQueue` is not stable when comparator ties | Add secondary key `sequence`, ensuring that key is unique |
| Inserting `null` throws `NullPointerException` | PriorityQueue forbids null elements | Represent missing state with another type; never use null as a task |
| Inserting incomparable type throws `ClassCastException` | Missing valid comparator / compatible natural ordering | Supply a `Comparator<E>` or implement consistent `Comparable` |
| `peek()` returns `null` causing NPE on method call | Queue is empty | Check `peek() != null` or `isEmpty()` before use |
| `remove()` throws `NoSuchElementException` | Calling zero-arg `remove()` on an empty queue | Use `poll()` if empty is a normal state |
| `remove(task)` is slow on large queues | Removing a specific element is `O(n)` | Minimize arbitrary removals; consider restructuring data |
| Changing `task.priority` does not reorder queue | Heap does not reheapify when object keys mutate | Use immutable objects; remove and re-offer |
| `new PriorityQueue<>(100)` still exceeds 100 items | Argument is initial capacity, not maximum | Enforce backpressure/limits externally |
| Race conditions with multiple threads | `PriorityQueue` is unsynchronized | Synchronize or use `PriorityBlockingQueue` |
| Low-priority tasks wait forever | Priority policy causes starvation | Design aging/quotas/fairness at the scheduling layer |
| Polling tasks not yet due | PriorityQueue only orders; it does not wait on a clock | Check `dueAt` or use `DelayQueue`/`ScheduledExecutorService` |

## 11. Checklist before using PriorityQueue in a Java 27 application

1. **Define priority direction**: smallest number first or largest number first; reflect that rule directly in the comparator.
2. **Keep the comparator consistent**: avoid overflow, side effects, and comparison keys that can mutate after insertion.
3. **Handle ties explicitly**: if FIFO within equal priority is required, add a tie-breaker such as `sequence`.
4. **Remember the min-heap property**: only the head is guaranteed minimal; never assume iterators, streams, or snapshot arrays are sorted.
5. **Know exact operation semantics**: `peek` inspects, `poll` retrieves and removes, `remove(Object)` removes by `equals` via linear scan.
6. **Handle empty queues**: `poll`/`peek` return `null`, whereas `remove()`/`element()` throw exceptions when empty.
7. **Estimate scale**: `O(log n)` for head add/remove, `O(n)` for arbitrary search/removal, unbounded by contract.
8. **Evaluate concurrency**: never modify a `PriorityQueue` from multiple threads without protection.
9. **Evaluate fairness**: high priority does not ensure lower-priority jobs finish in bounded time.
10. **Separate data selection from scheduling**: if waiting for execution time or coordinating threads is needed, use appropriate scheduling/concurrency APIs.
11. **Verify behavior with tests**: test duplicate elements, empty queues, reversed comparators, priority updates, large sizes, and tie-breaking policies.

## Official references (Java SE 27)

- [`PriorityQueue<E>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/PriorityQueue.html) — heap, natural ordering/comparator, ties, iterator, thread safety, and complexity.
- [`Queue<E>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Queue.html) — `add/offer`, `remove/poll`, `element/peek` pairs.
- [`Comparator<T>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Comparator.html) — `comparingInt`, `thenComparingLong`, `reverseOrder`, and comparison contracts.
- [`PriorityBlockingQueue<E>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html) — thread-safe priority queue, `take()`, unbounded capacity, and tie ordering.
- [`DelayQueue<E>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/DelayQueue.html) — delay-gated queue for `Delayed` elements.
- [`ScheduledThreadPoolExecutor` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html) — executor running tasks after a delay or periodically.
