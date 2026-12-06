# Distinguishing add from offer and Failure Semantics

In Java, `Queue<E>` describes a queue used to insert elements and retrieve elements according to a defined policy. Since Java 5, the `Queue` interface and implementations such as `PriorityQueue` have provided two operations with very similar purposes: **`add(e)` and `offer(e)` both attempt to insert an element into the queue**. The important difference is **how failure is reported when the element cannot be added immediately due to capacity limits**.

This affects how code handles jobs, messages, and capacity-bounded queues. If an application wants to reject a request when the queue is full, a `false` return value from `offer` is usually more suitable; if failing to add an element must be treated as an operational error, `add` may be appropriate. However, **`offer` does not promise that every cause of failure will be turned into `false`**.

**Lesson objectives:** explain the `add` and `offer` contract; distinguish failure due to a full queue from errors due to invalid data; observe the behavior of `ArrayBlockingQueue` and `PriorityQueue`; choose appropriate handling; and avoid confusing `offer` with waiting operations of `BlockingQueue`.

> Scope: focuses on `Queue`, `PriorityQueue`, and Java APIs still used in practice today. `Queue` and `PriorityQueue` appeared in Java 5; `BlockingQueue` also came in Java 5 and is covered to explain bounded queues in multithreaded applications.

## 1. The contract of `Queue.add(e)` and `Queue.offer(e)`

Suppose `Queue<String> queue` is a valid queue:

```java
boolean added = queue.add("job-A");
boolean offered = queue.offer("job-B");
```

Both operations aim to place an element into the queue. According to the `Queue` contract:

| Situation | `add(e)` | `offer(e)` |
| --- | --- | --- |
| Element inserted successfully | Returns `true` | Returns `true` |
| Cannot insert **right now** due to capacity limit | Throws `IllegalStateException` | Returns `false` |
| `null` element not allowed by implementation | May throw `NullPointerException` | May throw `NullPointerException` |
| Element type not accepted by implementation | May throw `ClassCastException` | May throw `ClassCastException` |
| Element property violates queue rules | May throw `IllegalArgumentException` | May throw `IllegalArgumentException` |
| Out of memory when storage needs to grow | May encounter `OutOfMemoryError` | May encounter `OutOfMemoryError` |

Core characteristics:

- `add` is a method of `Collection`, with additional behavior when full specified by `Queue`.
- `offer` is designed for **capacity-bounded** situations: failure due to lack of space can be a normal outcome of the processing flow.
- **`add` does not use `false` to signal being full** under the `Queue` contract: when it cannot add due to capacity limits, it throws `IllegalStateException`.
- **`offer` does not mean "never throws an exception"**. For example, passing `null` into `PriorityQueue` or `ArrayBlockingQueue` still throws `NullPointerException`.

In particular, a queue having type `Queue<E>` does not tell you whether it is capacity-bounded. Exact behavior also depends on the **implementation** that the object actually uses.

## 2. Testing with a fixed-capacity queue

`ArrayBlockingQueue<E>` is an array-backed `BlockingQueue` implementation with fixed capacity. It is suitable for clearly observing the two ways of representing failure due to a **full queue**.

Complete example, saved as `QueueInsertionDemo.java`:

```java
import java.util.concurrent.ArrayBlockingQueue;

public class QueueInsertionDemo {
    public static void main(String[] args) {
        ArrayBlockingQueue<String> queue = new ArrayBlockingQueue<>(2);

        System.out.println(queue.add("A"));   // true
        System.out.println(queue.offer("B")); // true
        System.out.println(queue.size());     // 2

        System.out.println(queue.offer("C")); // false: không còn chỗ

        try {
            queue.add("C");
        } catch (IllegalStateException ex) {
            System.out.println("add failed: queue is full");
        }

        System.out.println(queue.poll());     // A
        System.out.println(queue.offer("C")); // true: đã có chỗ
        System.out.println(queue);            // [B, C]
    }
}
```

Progression:

```text
Sức chứa tối đa: 2

Ban đầu:               [   ,   ]
add("A")    -> true     [ A ,   ]
offer("B")  -> true     [ A , B ]
offer("C")  -> false    [ A , B ]    không đổi
add("C")    -> exception [ A , B ]   không đổi
poll()      -> "A"      [ B ,   ]
offer("C")  -> true     [ B , C ]
```

**Technical conclusion:** both failed insertion calls in the example did not insert `"C"` when the queue was full. The difference lies in how the caller receives the information: **`false`** with `offer`, **exception** with `add`. The `offer` call here does not wait for another thread to remove an element.

`ArrayBlockingQueue` has thread-safe methods for concurrent operations; however, an `offer` returning `false` only indicates it could not insert at the exact moment of that operation. Afterward, capacity may change because another thread takes an element out.

## 3. `PriorityQueue`: `add` and `offer` usually yield the same result

`PriorityQueue<E>` is a priority queue that by default retrieves the **smallest element in natural order** first; a `Comparator` can also be passed to define a different priority. This structure **has no fixed capacity limit declared in the API** and will expand memory as needed.

```java
import java.util.PriorityQueue;

class PriorityQueueExample {
    public static void main(String[] args) {
        PriorityQueue<Integer> priorities = new PriorityQueue<>(2);

        System.out.println(priorities.add(30));   // true
        System.out.println(priorities.offer(10)); // true
        System.out.println(priorities.offer(20)); // true

        System.out.println(priorities.size()); // 3
        System.out.println(priorities.peek()); // 10
        System.out.println(priorities.poll()); // 10
        System.out.println(priorities.poll()); // 20
        System.out.println(priorities.poll()); // 30
    }
}
```

Point to note: the value `2` in `new PriorityQueue<>(2)` is the **initial capacity**, not the maximum capacity. Therefore, inserting the third element **does not** cause `offer(20)` to return `false`.

For standard `PriorityQueue`:

- `add(e)` performs insertion via the mechanism of `offer(e)`; when insertion succeeds, both return `true`.
- The queue has no rejection mechanism for reaching a fixed element count limit; however, it is still bounded by available memory.
- `offer(e)` can throw an exception or error, such as `NullPointerException` for `null`, `ClassCastException` when elements are not comparable under the policy, or `OutOfMemoryError` when resources are exhausted.
- `peek()` or `poll()` operates on **the head element by priority**; iterator traversal order **is not guaranteed to be sorted priority order**.

Therefore, **`offer` is not a capacity-based load-pressure control tool** when using standard `PriorityQueue`. If a bounded queue is needed, choose a bounded structure or add a separate throttling mechanism with appropriate concurrency guarantees.

### Priority does not mean arrival order

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(100);
queue.offer(5);
queue.offer(50);

System.out.println(queue.poll()); // 5
```

The value `5` is retrieved first even though it was inserted after `100`. When elements have the **same priority**, `PriorityQueue` does not guarantee arrival order will be preserved. If stability is required, include an increasing sequence number in the `Comparator` as a secondary criterion.

## 4. Classifying causes of failure when adding elements

Handling the result of `offer` properly requires separating **a normal situation with no room** from **data errors or system errors**.

### 4.1. Out of space: `false` or `IllegalStateException`

```java
ArrayBlockingQueue<String> queue = new ArrayBlockingQueue<>(1);
queue.offer("first");

boolean accepted = queue.offer("second"); // false
```

`false` can be a valid business branch: reject immediate processing, return an overloaded status, switch to a fallback plan, or move the element to another storage location. Handling must make clear **whether the element was accepted or not**.

Under the same condition:

```java
try {
    queue.add("second");
} catch (IllegalStateException ex) {
    // Không có chỗ trống ngay lúc này.
}
```

`IllegalStateException` is the failure signal when there is insufficient capacity for `add`. If a full queue is an expected frequent occurrence, using `offer` and checking the boolean is usually clearer than repeatedly using exceptions as normal control flow.

### 4.2. Invalid data: exception

`PriorityQueue` and `ArrayBlockingQueue` **do not accept `null` elements**:

```java
import java.util.PriorityQueue;
import java.util.concurrent.ArrayBlockingQueue;

PriorityQueue<String> priority = new PriorityQueue<>();
ArrayBlockingQueue<String> bounded = new ArrayBlockingQueue<>(2);

// Hai dòng sau đều ném NullPointerException:
// priority.offer(null);
// bounded.add(null);
```

Similarly, if a `PriorityQueue` uses natural ordering but receives objects without a valid comparison relation, insertion may throw `ClassCastException`. A custom comparator may also throw an exception when handling unsuitable elements.

Hence the following snippet is **not sufficient** to assert all inputs are valid:

```java
if (!priority.offer(value)) {
    // Không chạy khi offer ném exception vì đầu vào không hợp lệ.
}
```

Do not lump every exception into "queue full", because doing so hides data errors, comparison bugs, or other programming mistakes.

### 4.3. Resource exhaustion is not a full-queue signal under the contract

A logically unbounded queue such as `PriorityQueue` still needs memory to store elements. Under resource shortage, allocation may fail with `OutOfMemoryError`. `offer` does not turn that incident into `false` under the contract.

Applications should control job creation and retention rates, queue size, and consumer throughput. Do not rely on catching `OutOfMemoryError` as a normal backpressure strategy.

## 5. Choosing `add` or `offer` by processing contract

| Requirement | Approach to consider | Reason |
| --- | --- | --- |
| Reject request if bounded queue is full | `if (!queue.offer(job)) { ... }` | Expresses normal rejection branch with boolean |
| Failure to insert element is an operation error | `queue.add(job)` | Throws exception when capacity limit prevents operation |
| Need to wait until space is available in multithreaded code | `BlockingQueue.put(job)` | Waits for free space instead of failing immediately |
| Only allowed to wait for a bounded duration | `BlockingQueue.offer(job, timeout, unit)` | Returns `false` if time expires without inserting |
| Need priority processing on logically unbounded queue | `PriorityQueue.offer(job)` | Inserts by priority policy, provides no fullness backpressure |
| Caller ignores boolean but still needs rejection handling | Do not discard `offer` result on bounded queue | If it returns `false`, the element was not inserted |

### Example 1: reject request when out of space

```java
import java.util.Queue;
import java.util.concurrent.ArrayBlockingQueue;

class JobInbox {
    private final Queue<String> jobs = new ArrayBlockingQueue<>(100);

    boolean submit(String jobId) {
        if (jobId == null || jobId.isBlank()) {
            throw new IllegalArgumentException("jobId must not be blank");
        }
        return jobs.offer(jobId);
    }
}
```

`JobInbox.submit` returns `true` when the job is inserted into the internal queue; `false` when the queue is already full at the time of the call. The code above uses `String.isBlank()` from Java 11 to illustrate input validation in modern Java. If compiling on an older JDK, replace it with string validation matching business requirements.

The caller must **handle the return value**:

```java
JobInbox inbox = new JobInbox();
boolean accepted = inbox.submit("order-123");

if (!accepted) {
    System.out.println("Busy: the job was not queued");
}
```

This is an in-memory example, not a durable job delivery system. If the process is lost, jobs in the queue may be lost; if delivery guarantees are needed, a separate durable storage and processing acknowledgment mechanism is required.

### Example 2: failure must throw an exception

```java
static void requireEnqueued(Queue<String> queue, String jobId) {
    queue.add(jobId);
    // Nếu phương thức trả về bình thường thì thao tác add đã thành công.
}
```

This style fits when the method contract requires **not continuing if the element cannot be inserted** and the calling layer has an explicit exception-handling policy. Avoid catching `IllegalStateException` and silently ignoring it, because the caller might mistakenly assume the job was accepted.

## 6. Plain `offer` does not wait; do not confuse with `put` and timed `offer`

`BlockingQueue<E>` extends `Queue<E>` and provides operations for producer/consumer workflows. They differ in **waiting time** and **how inability to add is reported**:

| Method | When bounded queue is full | How result is returned |
| --- | --- | --- |
| `add(e)` | Fails immediately | Throws `IllegalStateException` |
| `offer(e)` | Fails immediately | Returns `false` |
| `put(e)` | Waits until space is available | Returns `void` after adding; may throw `InterruptedException` |
| `offer(e, timeout, unit)` | Waits up to specified duration | `true` if added, `false` if timed out, or `InterruptedException` if interrupted |

Example choosing to wait at most 100 milliseconds:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;

class TimedSubmission {
    static boolean submit(
            ArrayBlockingQueue<String> jobs,
            String jobId) throws InterruptedException {
        return jobs.offer(jobId, 100, TimeUnit.MILLISECONDS);
    }
}
```

This contract has a different meaning from plain `offer(e)`: the producer can wait temporarily for a consumer to free up space. Here, `InterruptedException` is **propagated to the caller** so the caller decides how to stop or handle interruption, rather than being swallowed.

Important point: standard `PriorityQueue` **is not a `BlockingQueue`** and does not support `put` or timed `offer`. `PriorityBlockingQueue` is a different class, with priority and concurrent operations, but it is a **logically unbounded** queue, so its timed `offer` does not carry the meaning of backpressure from a fixed capacity limit.

### Do not use a busy loop to wait for space

The pattern below is **unsuitable**:

```java
// Tránh:
// while (!queue.offer(job)) {
//     // lặp liên tục, tiêu tốn CPU
// }
```

If waiting is needed in a producer/consumer application, consider `put` or timed `offer` on an appropriate `BlockingQueue`, along with timeout and task cancellation policies. If immediate rejection is needed, handle a single `offer` returning `false` and respond according to business rules.

## 7. Comparison with retrieval operations: `remove` and `poll`

The insertion and removal methods of `Queue` are designed in two consistent feedback groups:

| Action | Exception-reporting form | Special-value-reporting form |
| --- | --- | --- |
| Insert element | `add(e)`: throws exception if unable to add due to full | `offer(e)`: returns `false` when full |
| Retrieve and remove head | `remove()`: throws `NoSuchElementException` if empty | `poll()`: returns `null` if empty |
| Inspect head without removing | `element()`: throws `NoSuchElementException` if empty | `peek()`: returns `null` if empty |

Example:

```java
import java.util.ArrayDeque;
import java.util.Queue;

Queue<String> queue = new ArrayDeque<>();

System.out.println(queue.poll()); // null
System.out.println(queue.peek()); // null

// queue.remove();  // NoSuchElementException nếu rỗng
// queue.element(); // NoSuchElementException nếu rỗng

queue.offer("A");
System.out.println(queue.peek()); // A
System.out.println(queue.poll()); // A
```

Do not confuse `remove()` with `remove(Object)`: they are two different operations. `remove()` takes the head of the queue; `remove(Object)` attempts to delete an element matching the argument, with its own contract and return value.

Typically, queue implementations use `null` to represent **no element on `poll`/`peek`**, so `null` should not be used as message data. `PriorityQueue` and `ArrayBlockingQueue` forbid null elements. This approach distinguishes "empty queue" from "actual element".

## 8. Priority queues do not use `offer` to signal invalid priority

An element with low priority **is not rejected just because its priority is low**. In `PriorityQueue`, `offer` adds a valid element to the heap, and the queue organizes itself so that `peek` and `poll` return the head element according to the comparator.

Example of prioritized jobs; smaller numbers mean more urgent:

```java
import java.util.Comparator;
import java.util.PriorityQueue;

class PrioritizedJobs {
    static final class Job {
        final String id;
        final int priority;
        final long sequence;

        Job(String id, int priority, long sequence) {
            this.id = id;
            this.priority = priority;
            this.sequence = sequence;
        }
    }

    public static void main(String[] args) {
        Comparator<Job> ordering =
                Comparator.comparingInt((Job job) -> job.priority)
                        .thenComparingLong(job -> job.sequence);

        PriorityQueue<Job> jobs = new PriorityQueue<>(ordering);
        System.out.println(jobs.offer(new Job("A", 3, 0))); // true
        System.out.println(jobs.offer(new Job("B", 1, 1))); // true
        System.out.println(jobs.offer(new Job("C", 1, 2))); // true

        System.out.println(jobs.poll().id); // B
        System.out.println(jobs.poll().id); // C
        System.out.println(jobs.poll().id); // A
    }
}
```

`Comparator.comparingInt` and `thenComparingLong` have existed since Java 8, used here as modern tools to implement the priority policy. The `sequence` field serves as a secondary criterion so two jobs with the same priority are retrieved in sequence order. Without a secondary criterion, `PriorityQueue` does not guarantee preserving insertion order among equal-priority elements.

**Concurrency note:** `PriorityQueue` is not thread-safe. If multiple threads insert/remove elements concurrently, choose an appropriate concurrent structure or synchronize operations. Do not directly use an unsynchronized `PriorityQueue` as a shared queue among multiple producers/consumers.

## 9. Common misconceptions

| Misconception | What is true | How to prevent |
| --- | --- | --- |
| `offer` never throws exceptions | It can still throw exceptions for invalid elements | Validate data and separate errors from lack of space |
| `add` returns `false` if queue is full | Under the `Queue` contract, it throws `IllegalStateException` when capacity is insufficient | Use `offer` if full is a normal branch |
| `PriorityQueue<>(n)` holds at most `n` elements | `n` is initial capacity, not maximum limit | Use a bounded queue if a limit is needed |
| `offer` automatically waits until space is free | Plain `offer(e)` tries to insert immediately | Use `put` or timed `offer` if waiting is needed |
| Low-priority elements make `offer` return `false` | Priority decides retrieval order, not insertion eligibility | Separate input filtering policy from comparator |
| Not checking `offer` return value | Element may be skipped when bounded queue is full | Handle `false` and explicitly confirm acceptance |
| Every `Queue` is FIFO | `PriorityQueue` retrieves by priority | Identify implementation and ordering policy |
| `PriorityQueue` sorts its iterator | Only the head and removals follow priority | Use `poll` to retrieve by priority; do not infer from iterator |
| Empty queue causes `poll` to throw exception | `poll` returns `null`; `remove()` throws exception | Choose method by how empty state should be handled |
| `PriorityQueue` supports safe multithreading | No thread-safety guarantee | Use an appropriate concurrent queue |

## 10. Practice exercises

### Exercise 1 — When the queue is full, which method returns `false`?

```java
import java.util.concurrent.ArrayBlockingQueue;

ArrayBlockingQueue<Integer> queue = new ArrayBlockingQueue<>(1);
queue.add(10);

boolean result = queue.offer(20);
// boolean second = queue.add(30);
```

What is `result`? If you uncomment `queue.add(30)`, what happens?

**Answer:** `result == false` because maximum capacity has been used up. The `add(30)` call throws `IllegalStateException`, not returning `false`.

### Exercise 2 — Is initial capacity a limit?

```java
PriorityQueue<Integer> queue = new PriorityQueue<>(1);
queue.offer(9);
queue.offer(1);
queue.offer(5);
```

What are `size()` and the first `poll()`?

**Answer:** `size() == 3` and the first `poll()` returns `1`. The value `1` in the constructor is only the initial capacity, not a fixed limit.

### Exercise 3 — Which operations return a special value when empty?

```java
Queue<String> queue = new ArrayDeque<>();
// (A) queue.poll()
// (B) queue.remove()
// (C) queue.peek()
// (D) queue.element()
```

**Answer:** (A) and (C) return `null`; (B) and (D) throw `NoSuchElementException`. `poll`/`remove()` remove the element, while `peek`/`element` only read the head element.

### Exercise 4 — Choosing handling for a job queue

A service accepts at most 50 pending jobs. When full, the API needs to inform the caller that the job **was not accepted**, and should not automatically wait long.

**Recommendation:** use a capacity-bounded queue, such as `ArrayBlockingQueue<Job>(50)`, call `offer(job)`, and handle `false` at the application layer. Avoid using logically unbounded `PriorityQueue` expecting `offer` to reject at 50 elements. If the system needs to preserve jobs across crashes, add durable storage.

### Exercise 5 — Why does `offer(null)` not return `false`?

```java
PriorityQueue<String> queue = new PriorityQueue<>();
// queue.offer(null);
```

**Answer:** `null` violates the element constraint of `PriorityQueue`, so `NullPointerException` is thrown. `false` is reserved for when an element cannot be inserted immediately due to capacity limits of a queue supporting that behavior, not as a generic indicator for every error.

## Key takeaways

- `Queue.add(e)` and `Queue.offer(e)` both insert elements; the main difference is that **`add` throws `IllegalStateException` when full**, while **`offer` returns `false`**.
- `offer` can still throw exceptions/errors due to invalid data or system failure; **`false` does not represent every failure**.
- `PriorityQueue` is a logically unbounded priority queue; `initialCapacity` is not a maximum element count. Both `add` and `offer` normally return `true` on successful insertion.
- `BlockingQueue.offer(e)` attempts immediate insertion; `put(e)` waits for space and `offer(e, timeout, unit)` waits for a bounded duration. Choose based on backpressure and shutdown requirements.
- The retrieval group follows a similar structure: `remove()/element()` throw exceptions when empty, while `poll()/peek()` return `null`.
- When building a job-submission API, **handle the insertion result** and clearly distinguish "accepted", "queue full", and "input error".
