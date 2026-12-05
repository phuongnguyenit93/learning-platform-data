# Equal-Priority Elements and Ordering Stability

## 1. Real-world problem: when two jobs have equal priority, which goes first?

Suppose a service has a job-processing queue. Each job has a `priority` level; urgent jobs must be retrieved before ordinary ones. However, when two jobs share the same priority, the product also requires that **the job arriving first must be processed first**.

A developer might choose `java.util.PriorityQueue` because it is the right data structure for retrieving the highest-priority element according to a comparison order. Yet there is one crucial point: **`PriorityQueue` does not guarantee preserving insertion order for elements with equal priority**. If FIFO among tied elements is needed, that rule must be built directly into the comparison itself.

This lesson belongs to the **Queue and PriorityQueue** chapter of module `JAVA_VERSION_JAVA5`. `PriorityQueue`, `Comparator`, Collections, and ordering principles remain practical foundations in modern Java, especially for task processing, event simulation, ranked result selection, and scheduler design.

After this lesson, you will be able to:

- Distinguish the FIFO order of an ordinary queue from the priority order of `PriorityQueue`.
- Explain what **ordering stability** means when multiple elements are ranked equally by a comparator.
- Write a comparator using **priority + sequence number** to achieve FIFO within the same priority level.
- Check traps involving `compare() == 0`, integer overflow, reversed ordering, mutable objects, and iterator order.
- Distinguish **queue retrieval order** from **execution/completion order** in multithreaded systems.

## 2. `Queue` does not mean every implementation is FIFO

`Queue<E>` is an interface describing operations to add, inspect the head, and retrieve the head element. Element ordering depends on **the implementation's contract**.

| Implementation | Element retrieval order | Suitable scenario |
| --- | --- | --- |
| `ArrayDeque` used as queue | FIFO: add at tail, retrieve at head | Ordinary queue in a single thread or with external synchronization |
| `LinkedBlockingQueue` | FIFO in order queue receives elements, supports conditional waiting | Multithreaded producer/consumer |
| `PriorityQueue` | According to **order determined by comparator or natural ordering** | Retrieving the "best" job by criteria |
| `PriorityBlockingQueue` | By priority, has blocking operations, supports multiple threads | Multithreaded consumers needing priority, but not implicitly stable on ties |

With `PriorityQueue`, **the head of the queue (*head*) is the smallest element according to the applied sort order**. Therefore:

- If **smaller** numbers indicate **higher** priority (for example `0` is more urgent than `10`), numbers can be compared in ascending direction.
- If **larger** numbers indicate **higher** priority, reverse **only the priority criterion** so elements with larger numbers are retrieved first.

Never automatically assume a `Task(priority=10)` object is ranked ahead of `Task(priority=1)`: you must read the comparator contract to know the meaning.

## 3. A Comparator determines order, yet can create tied elements

Simple example using `Integer` as priority:

~~~java
import java.util.PriorityQueue;
import java.util.Queue;

public final class BasicPriorityQueueDemo {
    public static void main(String[] args) {
        Queue<Integer> queue = new PriorityQueue<>();
        queue.offer(5);
        queue.offer(1);
        queue.offer(3);

        while (!queue.isEmpty()) {
            System.out.println(queue.poll());
        }
        // 1
        // 3
        // 5
    }
}
~~~

`PriorityQueue` in the example uses the **natural ordering** of `Integer`, so `poll()` returns the smallest remaining element. For objects lacking suitable natural ordering, a compatible `Comparator` must be supplied.

Now consider jobs having **two distinct pieces of information**: job ID and priority.

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;

public final class SamePriorityDemo {
    private record Job(String id, int priority) {}

    public static void main(String[] args) {
        PriorityQueue<Job> queue = new PriorityQueue<>(
                Comparator.comparingInt(Job::priority));

        queue.offer(new Job("A", 5));
        queue.offer(new Job("B", 5));
        queue.offer(new Job("C", 5));
    }
}
~~~

The example above can be placed in `SamePriorityDemo.java`; `record` and `comparingInt` syntax are used in modern Java. The comparator only inspects `priority`, so all three pairs of jobs produce a comparison result of `0`.

**Important conclusion:** `PriorityQueue` does not guarantee that `poll()` will return in the order `A, B, C`. A given run might happen to match insertion order, but that outcome is **not a contract** to rely on.

## 4. What does stability mean?

In this problem, **stability (*stable ordering*)** means: if two elements share the same priority level, the element **put into the queue earlier** will be **retrieved earlier** (assuming it has not been deleted, replaced, or subjected to another rule).

| Condition | Requirement of a stable system |
| --- | --- |
| `A.priority < B.priority`, smaller number is higher priority | Retrieve `A` before `B` regardless of who was inserted first |
| `A.priority == B.priority`, add `A` then `B` | Retrieve `A` before `B` |
| `A.priority == B.priority`, add `B` then `A` | Retrieve `B` before `A` |
| Multiple elements share priority and have duplicate sequence | Insufficient data to determine FIFO; unique sequence within queue is required |

We must distinguish **priority order** from **stability**:

- Priority determines which level is retrieved first.
- Stability determines how ties are broken when two jobs have equal level.

Saying `PriorityQueue` is "unstable" **does not mean** it handles priority incorrectly. It still guarantees the head of the queue is the smallest element by the comparator; it is only that when multiple equivalent smallest elements exist, **any one of them** may be selected as the head.

Nor should stability here be equated with `Collections.sort`. A stable sorting algorithm may preserve source order when the comparator returns `0`, whereas `PriorityQueue` has its own contract and makes no such promise.

## 5. Why `compare(a, b) == 0` does not mean "the same object"?

`Comparator.compare(a, b)` returns:

- A negative number if `a` precedes `b` under comparator order.
- `0` if `a` and `b` are **equivalent under the comparison criterion**.
- A positive number if `a` follows `b`.

If a comparator only reads priority, `Job("A", 5)` and `Job("B", 5)` will be equivalent under the comparator **even though their IDs and objects differ**.

~~~java
Comparator<Job> byPriority =
        Comparator.comparingInt(Job::priority);

Job a = new Job("A", 5);
Job b = new Job("B", 5);

System.out.println(byPriority.compare(a, b)); // 0
System.out.println(a.equals(b));               // false
~~~

`PriorityQueue` **permits duplicate elements** and permits multiple elements compared as `0` by the comparator. It is not a `TreeSet`: having the comparator return `0` does not make the queue automatically discard "duplicate-priority" jobs.

Conversely, operations like `contains(Object)` and `remove(Object)` are defined by element `equals` semantics, not meaning finding/removing all elements carrying the same priority. Distinguishing "equal by comparator", "equal by `equals`", and "same reference" helps prevent bugs when managing distinct jobs.

## 6. Standard solution: insertion sequence number as secondary criterion

To achieve FIFO among elements with equal priority, add a unique `sequence` number that increments when elements are added:

~~~text
Khóa xếp thứ tự của một công việc
       |
       +-- priority: nhỏ hơn đứng trước
       |
       +-- sequence: nếu priority bằng nhau,
                     nhỏ hơn (đến trước) đứng trước
~~~

The comparator is a **lexicographical order (lexicographic order)** on the pair `(priority, sequence)`:

1. Compare `priority`.
2. Only when priorities are equal compare `sequence`.
3. If sequence is unique among elements in the queue, two different jobs will no longer tie under these two criteria.

The sequence must be assigned at the **contract-defined acceptance/enqueue point**, rather than taking a low-resolution timestamp or just taking a random ID and assuming it represents FIFO.

### Runnable example: a stable queue

Self-contained example in file `StablePriorityQueueDemo.java`. It uses Java's `PriorityQueue`, `Comparator.comparingInt`, and `thenComparingLong`, APIs still used in modern Java.

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;
import java.util.Objects;

public final class StablePriorityQueueDemo {
    private static final class Task {
        private final String id;
        private final int priority;
        private final long sequence;

        private Task(String id, int priority, long sequence) {
            this.id = Objects.requireNonNull(id, "id");
            this.priority = priority;
            this.sequence = sequence;
        }

        String id() {
            return id;
        }

        int priority() {
            return priority;
        }

        long sequence() {
            return sequence;
        }
    }

    private static final class StableTaskQueue {
        private final Queue<Task> tasks = new PriorityQueue<>(
                Comparator.comparingInt(Task::priority)
                          .thenComparingLong(Task::sequence));

        private long nextSequence;

        void offer(String id, int priority) {
            if (nextSequence == Long.MAX_VALUE) {
                throw new IllegalStateException("Sequence exhausted");
            }
            tasks.offer(new Task(id, priority, nextSequence++));
        }

        Task poll() {
            return tasks.poll(); // null nếu queue rỗng
        }

        boolean isEmpty() {
            return tasks.isEmpty();
        }
    }

    public static void main(String[] args) {
        StableTaskQueue queue = new StableTaskQueue();

        queue.offer("A", 5);      // sequence 0
        queue.offer("B", 5);      // sequence 1
        queue.offer("URGENT", 1); // sequence 2
        queue.offer("C", 5);      // sequence 3

        while (!queue.isEmpty()) {
            Task task = queue.poll();
            System.out.println(task.id() + " / " + task.priority());
        }
    }
}
~~~

The output has deterministic order:

~~~text
URGENT / 1
A / 5
B / 5
C / 5
~~~

`URGENT` is retrieved first because it has priority `1`, smaller than `5`. Jobs `A`, `B`, `C` share priority `5`, so they are arbitrated by sequence `0, 1, 3` — the exact order in which they were added.

Important design choices:

- `Task` is **immutable** with respect to priority and sequence for its entire stay in the queue. This keeps the comparator stable.
- `nextSequence` is owned by one queue; clock time is unnecessary, because two jobs could receive the same timestamp.
- There is a `long` overflow check before assigning sequence. Real-world applications may redesign the queue lifecycle or use another ordering ID if it must stay alive for an extraordinarily long period.
- This `StableTaskQueue` **is only for single-threaded access or external synchronization**. `PriorityQueue` is not thread-safe, and sequence assignment must match job acceptance order if FIFO is required when multiple producers submit concurrently.

The solution uses a comparator, without modifying the internal heap algorithm of `PriorityQueue`.

## 7. Larger priority number means higher priority: reverse the right criterion

In some systems, priority `100` means more urgent than `10`. Then you must **reverse the priority comparison direction**, yet for equal priority still want **ascending sequence**.

Correct:

~~~java
Comparator<Task> byHighPriorityFirst =
        Comparator.comparingInt(Task::priority)
                  .reversed()
                  .thenComparingLong(Task::sequence);
~~~

This compares priority descending, then sequence ascending.

Specifically avoid writing:

~~~java
Comparator<Task> wrongForFifoTies =
        Comparator.comparingInt(Task::priority)
                  .thenComparingLong(Task::sequence)
                  .reversed();
~~~

Here `reversed()` is applied to the **entire comparator**, meaning descending priority **and also descending sequence**. Consequently, later-arriving tied elements are retrieved first — violating the FIFO requirement.

If you need to use this comparator outside the `StablePriorityQueueDemo` example, ensure `Task` is accessible in the right scope, then create `new PriorityQueue<>(byHighPriorityFirst)`. The two snippets above illustrate **ways of composing a comparator** rather than two methods that must coexist in the same class.

## 8. Do not compare using subtraction: risk of overflow and breaking comparator contract

A common mistake:

~~~java
Comparator<Task> unsafe = (a, b) -> a.priority() - b.priority();
~~~

If `a.priority() == Integer.MIN_VALUE` and `b.priority() == Integer.MAX_VALUE`, subtraction can overflow `int`, producing the wrong sign. The comparator can violate the consistency required by the priority data structure.

With `long`-typed sequence, casting the difference to `int` is even more dangerous:

~~~java
Comparator<Task> alsoUnsafe =
        (a, b) -> (int) (a.sequence() - b.sequence());
~~~

Instead:

~~~java
Comparator<Task> safe = (a, b) -> {
    int byPriority = Integer.compare(a.priority(), b.priority());
    return byPriority != 0
            ? byPriority
            : Long.compare(a.sequence(), b.sequence());
};
~~~

Or use explicitly typed comparator builders:

~~~java
Comparator<Task> safeDeclarative =
        Comparator.comparingInt(Task::priority)
                  .thenComparingLong(Task::sequence);
~~~

Besides avoiding overflow, a comparator must adhere to a consistent ordering relation: antisymmetric sign when arguments are swapped, transitive, and invariant across repeated comparisons of the same data. Do not use randomness, current time, or mutable external state **inside `compare`** to break ties.

**A sequence assigned once when receiving the job** differs from calling `System.nanoTime()` every time the comparator runs. The second approach makes the order shift with comparison time and can break heap correctness.

## 9. A heap is not a sorted list

`PriorityQueue` is typically implemented with a **heap**. The core property of a heap is easy access to the best element at the head, not having all internal elements sorted in ascending order.

| Operation | Important characteristic |
| --- | --- |
| `offer(e)` | Adds element according to priority order, typically `O(log n)` |
| `peek()` | Inspects head without removing, `O(1)`; returns `null` when empty |
| `poll()` | Retrieves and removes head, typically `O(log n)`; returns `null` when empty |
| `element()` | Inspects head but throws `NoSuchElementException` if empty |
| `remove()` | Retrieves and removes head but throws `NoSuchElementException` if empty |
| `iterator()` or `toArray()` | **Does not guarantee priority order or FIFO** |
| `remove(Object)` / `contains(Object)` | Searches by element, typically `O(n)` |

If you want to export the job list in the exact order they will be processed, create a **copy** queue and call `poll()` on the copy, or sort a list copy with the appropriate comparator. Do not think `for (Task task : queue)` is equivalent to repeatedly taking the head.

~~~java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(3);
queue.offer(1);
queue.offer(2);

// Không cam kết 1, 2, 3:
for (int number : queue) {
    System.out.println(number);
}

// Cam kết thứ tự ưu tiên vì dùng poll():
while (!queue.isEmpty()) {
    System.out.println(queue.poll()); // 1, 2, 3
}
~~~

Even `stream().sorted(comparator)` is not a way to recover lost FIFO if the comparator only checks priority: the `PriorityQueue` source has no guaranteed encounter order, and the comparator still returns `0` among tied elements. If strict order is needed, **the tie-breaking criterion must be part of the data and the comparator**.

## 10. Do not mutate the sort key while an object is inside the queue

A heap does not automatically know that the user modified a field used by the comparator. Example:

~~~java
class MutableTask {
    int priority;

    MutableTask(int priority) {
        this.priority = priority;
    }
}

PriorityQueue<MutableTask> queue = new PriorityQueue<>(
        Comparator.comparingInt(task -> task.priority));

MutableTask task = new MutableTask(10);
queue.offer(task);
task.priority = 0; // Queue không tự reheapify vì sự thay đổi này.
~~~

The snippet above only illustrates the issue; when many elements are in the heap, changing priority in place can cause `peek()` or `poll()` not to immediately reflect the intended order. An accidentally correct result in a small scenario **does not prove mutation is safe**.

Reliable design approach:

1. Use immutable objects for fields read by the comparator.
2. To update priority, **remove the old element first**, then insert a new element with the new priority (and a clearly defined sequence rule).
3. If the number of priority updates is very large, consider another data structure/algorithm designed for key-update operations; do not expect `PriorityQueue` to expose a public `decreaseKey` operation like a specialized priority heap.

`remove(Object)` on `PriorityQueue` performs a linear search using `equals`, so for frequent updates you must evaluate the `O(n)` cost and how to identify the element to remove. If you want to keep the old enqueue order when updating priority, the contract itself must state whether to preserve the original sequence or assign a new one; implementation details cannot decide for the user.

## 11. Does a stable queue mean fair system processing?

**No.** Queue retrieval order is only part of the story:

- With a single-threaded consumer, if each job executes sequentially right after `poll()`, execution start order can match retrieval order.
- With multiple consumers, a job retrieved first **is not guaranteed to start or finish first**. Thread scheduling, processing time, and I/O still affect it.
- If higher-priority jobs keep arriving continuously, low-priority jobs can wait a very long time (*starvation*) even though equal-priority elements follow FIFO.
- A sequence tie-breaking rule does not replace deadlines, aging, quotas, timeouts, or fairness policies if the product requires those guarantees.

Therefore, clearly define **which kind of stability** the system promises:

| Guarantee | What technique is required? |
| --- | --- |
| Queue retrieval order when priorities match | Comparator with tie-break sequence |
| Job acceptance order across multiple producers | Define enqueue serialization point and assign sequence accordingly |
| Execution start order | Appropriate consumer coordination, not just a heap |
| Completion order | Sequential execution or separate ordered result assembly |
| Avoiding low-priority starvation | Additional scheduling policies such as aging or quotas |

The stability discussed in this lesson is primarily **stability when `poll()`ing tied elements**.

## 12. `PriorityBlockingQueue` in multithreaded systems

When multiple producers or consumers access concurrently, `PriorityQueue` is **not thread-safe**. A standard option in Java is `PriorityBlockingQueue`:

~~~java
import java.util.Comparator;
import java.util.concurrent.PriorityBlockingQueue;

public final class ConcurrentPriorityDemo {
    private record WorkItem(String id, int priority, long sequence) {}

    public static void main(String[] args) throws InterruptedException {
        PriorityBlockingQueue<WorkItem> queue =
                new PriorityBlockingQueue<>(
                        11,
                        Comparator.comparingInt(WorkItem::priority)
                                  .thenComparingLong(WorkItem::sequence));

        queue.offer(new WorkItem("A", 5, 0));
        System.out.println(queue.take().id()); // A
    }
}
~~~

`PriorityBlockingQueue` ensures proper concurrent access and provides `take()` to wait when the queue is empty. Yet **it also does not guarantee FIFO among elements ranked equally by the comparator**, unless a secondary criterion is added.

Especially important in multithreading: **sequence assignment and `offer` can get out of order across threads** if not coordinated.

~~~text
Producer A: được sequence 10 --------- tạm dừng --------> offer(A)
Producer B:             được sequence 11 -> offer(B)
Consumer :                                -> take() B
~~~

In the example, `B` may be retrieved first because `A` had not yet entered the queue when the consumer took `B`, even though `A` has a smaller sequence. The comparator only orders **elements currently present in the queue at retrieval time**; it cannot delay to wait for an element with a lower sequence that has not been enqueued yet.

If the contract requires FIFO by **the serialized enqueue operation order**, you must establish a deterministic acceptance order and coordinate sequence assignment with insertion, for example via a synchronized producer gate or a single ingestion thread. `AtomicLong.getAndIncrement()` safely produces unique sequences across threads, yet **by itself it does not guarantee sequence order matches the exact time `offer` calls complete**.

Operational note: `PriorityBlockingQueue` is **logically unbounded in capacity** even though its constructor takes `initialCapacity`; that parameter is only the initial size, not a maximum limit. Separate backpressure or job-acceptance limits are needed if production rate can exceed consumption. Do not use `PriorityBlockingQueue` to replace a bounded queue if the contract requires blocking producers when full.

## 13. Testing properly: do not turn accidental behavior into a contract

If a test just creates three elements with equal priority and sees them come out in insertion order, do not conclude `PriorityQueue` is stable by default. A reliable test must verify **the solution with an explicit tie-breaker**, rather than implicitly expecting an unguaranteed result.

### Checking a queue with sequence

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;

public final class StablePriorityCheck {
    record Item(String id, int priority, long sequence) {}

    public static void main(String[] args) {
        PriorityQueue<Item> queue = new PriorityQueue<>(
                Comparator.comparingInt(Item::priority)
                          .thenComparingLong(Item::sequence));

        queue.offer(new Item("A", 5, 0));
        queue.offer(new Item("B", 5, 1));
        queue.offer(new Item("Urgent", 1, 2));
        queue.offer(new Item("C", 5, 3));

        assertEquals("Urgent", queue.poll().id());
        assertEquals("A", queue.poll().id());
        assertEquals("B", queue.poll().id());
        assertEquals("C", queue.poll().id());
        if (queue.poll() != null) {
            throw new AssertionError("Expected an empty queue");
        }
    }

    private static void assertEquals(String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    "Expected " + expected + " but got " + actual);
        }
    }
}
~~~

This is a test using plain Java, requiring no testing library. In a project with JUnit, you can switch to `assertEquals` and organize multiple test cases.

Additional tests to include:

1. Multiple elements with the same priority but different sequences, interleaved with other priorities.
2. Negative priorities or values near `Integer.MIN_VALUE`/`Integer.MAX_VALUE` bounds to verify the comparator does not use overflow-prone subtraction.
3. Reversed priority order with **sequence still ascending**.
4. Empty queue: `peek()` and `poll()` return `null`.
5. Elements with non-unique sequences due to data errors: verify sequence-generation policy rather than relying on the heap to arbitrate.
6. Multithreaded access: test acceptance and retrieval order rules, distinguishing `take()` order from completion time.

To test the comparator independently, verify with two tied jobs `A(seq=1)` and `B(seq=2)` that `compare(A,B) < 0` and `compare(B,A) > 0`, as well as consistency when repeatedly comparing immutable elements.

## 14. Common mistakes table

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Thinking `PriorityQueue` is like a FIFO queue | Tied jobs may be retrieved out of arrival order | Use `ArrayDeque` if only FIFO is needed; if priority is needed, add sequence |
| Comparator only reads priority yet expects FIFO on ties | Comparator returns `0` for all jobs with same priority | Compare a meaningful, unique sequence next |
| Using timestamp as sequence without duplicate check | Two tasks can get the same timestamp | Use an acceptance-order counter |
| Writing `a.priority - b.priority` | Integer overflow, flipped comparison sign | Use `Integer.compare`/`comparingInt` |
| Writing `(int)(a.sequence - b.sequence)` | Overflow or bit truncation, wrong order | Use `Long.compare`/`thenComparingLong` |
| Calling `reversed()` after combining priority and sequence | Also reverses enqueue order, turning tied FIFO into LIFO | Reverse only the priority comparator before adding tie-break |
| Mutating priority of an element already inside the heap | Heap does not self-reorganize | Remove old element and add new element with immutable keys |
| Iterating `iterator()` and assuming priority order | Iterator is not the `poll()` sequence | Retrieve with `poll()` or sort a copy by comparator |
| Using `PriorityQueue` across multiple producers/consumers unsynchronized | Data race and unsafe behavior | Use `PriorityBlockingQueue` or proper synchronization |
| Using `AtomicLong` and assuming guaranteed enqueue completion order | Sequence may be issued first while `offer` runs later | Synchronize the acceptance flow if strict guarantee is needed |
| Thinking stable priority queue guarantees fairness/no starvation | Low priority can still wait indefinitely | Design scheduling and backpressure policies |
| Thinking `PriorityBlockingQueue(initialCapacity)` has a max limit | Producers can create a huge backlog | Limit job acceptance at the coordination layer |

## 15. Case-study exercise and solution

A service receives tasks in the following order (**smaller** number means **higher** priority):

| Receipt order | ID | Priority |
| ---: | --- | ---: |
| 1 | `A` | 3 |
| 2 | `B` | 1 |
| 3 | `C` | 3 |
| 4 | `D` | 2 |
| 5 | `E` | 1 |

**Requirement:** Tasks with different priorities must follow priority; tasks with the same priority must follow FIFO. Determine the `poll()` order, propose a comparator, and answer:

1. Why is a comparator with only `comparingInt(Task::priority)` insufficient?
2. Does adding `sequence` affect the prioritization of `B` relative to `A`?
3. If larger priority should come first, how must the comparator change while keeping FIFO within each group?
4. If run by two worker threads, is completion order necessarily the same as `poll()` order?
5. If `E` gets its sequence before `D` yet `offer(E)` happens after `D` due to producer contention, what must be done to define "arrival order" accurately?

### Solution

The stable `poll()` order is **`B, E, D, A, C`**: priority `1` before `2` before `3`; within priority `1`, `B` comes before `E`; within priority `3`, `A` comes before `C`.

Comparator for smaller numbers first:

~~~java
Comparator<Task> comparator =
        Comparator.comparingInt(Task::priority)
                  .thenComparingLong(Task::sequence);
~~~

For larger numbers first:

~~~java
Comparator<Task> comparator =
        Comparator.comparingInt(Task::priority)
                  .reversed()
                  .thenComparingLong(Task::sequence);
~~~

Explanation: a comparator inspecting only priority does not guarantee order between `A` and `C` or between `B` and `E`. Sequence only breaks ties when priority is equal; it does not let `A` (priority `3`) overtake `B` (priority `1`). Two workers can finish in a different order than job retrieval. With concurrent producers, you must define a serialized acceptance point and assign sequence accordingly; merely allocating a sequence before `offer` does not prove actual enqueue order.

The two comparator snippets above are alternatives; `Task` must provide the two corresponding accessors as in `StablePriorityQueueDemo`.

## 16. Project application checklist

Before choosing `PriorityQueue` or `PriorityBlockingQueue`:

1. **Define priority meaning:** Is a larger or smaller number prioritized; how many levels exist?
2. **Lock down tie-break contract:** If levels match, do we need FIFO, deadline, or another stable ID?
3. **Design a total comparator:** Compare priority first, sequence second; avoid overflow-prone subtraction and avoid accidentally reversing the tie-breaker.
4. **Define when sequence is issued:** Whether single-producer or multi-producer, an explicit acceptance-order rule is required.
5. **Keep sort keys immutable:** Do not mutate priority/sequence inside the heap expecting the queue to update itself.
6. **Choose the right structure:** Pure FIFO uses a FIFO queue; single-threaded priority uses `PriorityQueue`; multithreaded priority uses `PriorityBlockingQueue` with load control.
7. **Do not confuse orders:** `poll()`, execution start, and completion orders may differ.
8. **Test the guaranteed contract:** Verify tie-breaking, integer boundaries, empty paths, and concurrent scenarios.
9. **Consider fairness:** Stability within a group does not solve starvation across groups.
10. **Do not rely on the iterator:** If a sequence ordered by priority criteria is needed, use `poll()` on a copy or sort a copy using the same comparator.

**Core message:** `PriorityQueue` guarantees retrieving the best element by **comparison order**, but **does not guarantee FIFO among elements that the comparator treats as equal**. When business logic requires stability, turn the arrival-order rule into a secondary comparison criterion using an explicit, immutable, consistently assigned sequence. This remains a practical design pattern in modern Java for collections, task scheduling, and asynchronous processing systems.
