# Null Element Rules Across Queue Implementations

## 1. Why is `null` an important issue for queues?

`Queue<E>` has been part of the Java Collections Framework since Java 5 and remains an important interface in modern Java: FIFO queues, priority queues, asynchronous task processing, and producer–consumer patterns. One error-prone difference compared to many other data structures is that **`null` is used as a special signal by queue-reading methods**.

Specifically, `poll()` and `peek()` return `null` when the queue is empty. If an implementation also allows **storing `null` elements**, a return value of `null` can carry two meanings: "no element exists" or "the element at the head is literally `null`".

The `Queue` API documentation states clearly: most implementations do not accept `null`, though some implementations like `LinkedList` allow it; even when permitted, users **should not insert `null` into a `Queue`**. This rule remains fully relevant in modern Java, not knowledge limited to Java 5.

After this lesson, you will:

1. Understand the `null` convention of `poll()`, `peek()`, `remove()`, and `element()`.
2. Distinguish implementations that allow versus reject `null` elements.
3. Explain why `PriorityQueue`, `ArrayDeque`, `BlockingQueue`, and concurrent queues do not accept `null`.
4. Recognize pitfalls when handling `LinkedList` and the risk of checking `isEmpty()` across multiple threads.
5. Design APIs and shutdown messages so that `null` does not have to be used as an element.

## 2. The contract of the `Queue<E>` interface

The `Queue` interface does not force **every** implementing class to forbid `null`. However, the interface clearly specifies which methods use special values when the queue is empty.

| Operation group | Method returning special value | Method reporting error by exception | When queue is empty |
| --- | --- | --- | --- |
| Retrieve and remove head | `poll()` | `remove()` | `poll() == null`; `remove()` throws `NoSuchElementException` |
| Inspect head, no removal | `peek()` | `element()` | `peek() == null`; `element()` throws `NoSuchElementException` |
| Insert element | `offer(e)` | `add(e)` | Insertion depends on capacity and implementation rules |

For insertion operations, `offer(e)` may return `false` when rejected due to capacity limits; `add(e)` may throw `IllegalStateException` if unable to insert immediately because the queue is full. **This does not mean `offer(null)` must return `false`**: in implementations that forbid `null`, this call normally throws `NullPointerException`.

Example with a queue that does not accept `null`:

```java
import java.util.ArrayDeque;
import java.util.Queue;

public class QueueEmptyDemo {
    public static void main(String[] args) {
        Queue<String> queue = new ArrayDeque<>();

        System.out.println(queue.poll()); // null: queue rỗng
        System.out.println(queue.peek()); // null: queue rỗng

        queue.offer("A");
        queue.offer("B");

        System.out.println(queue.peek()); // A: không xóa
        System.out.println(queue.poll()); // A: xóa A
        System.out.println(queue.poll()); // B: xóa B
        System.out.println(queue.poll()); // null: đã rỗng
    }
}
```

In this example, `null` from `poll()` genuinely means **there are no remaining elements at the time of the call**, because `ArrayDeque` does not contain `null` elements.

### 2.1. The two method pairs are not completely interchangeable

```java
import java.util.ArrayDeque;
import java.util.NoSuchElementException;
import java.util.Queue;

Queue<String> queue = new ArrayDeque<>();

System.out.println(queue.peek() == null); // true
System.out.println(queue.poll() == null); // true

try {
    queue.element();
} catch (NoSuchElementException ex) {
    System.out.println("Không có phần tử đầu");
}

try {
    queue.remove();
} catch (NoSuchElementException ex) {
    System.out.println("Không thể lấy phần tử từ queue rỗng");
}
```

These are illustrative statements **placed inside a method**. `element()` and `remove()` signal errors when empty, yet whether they can return `null` when **a `null` element actually exists** depends on the implementation. Do not interpret `remove()` or `element()` as methods that "always return a non-`null` value".

## 3. `null` rules of common implementations

| Implementation | Allows inserting `null` elements? | Relevant characteristics |
| --- | --- | --- |
| `LinkedList<E>` | **Yes** | Can serve as `List` and `Deque`/`Queue`; `poll()`/`peek()` become ambiguous if head of queue is `null` |
| `ArrayDeque<E>` | **No** | Array-backed double-ended queue; `offer(null)`/`add(null)` throws `NullPointerException` |
| `PriorityQueue<E>` | **No** | Priority-ordered queue; rejects `null` even with a `Comparator` that handles `null` |
| `ConcurrentLinkedQueue<E>` | **No** | Lock-free FIFO queue supporting multiple threads; uses `null` as empty signal |
| `ArrayBlockingQueue<E>` | **No** | Fixed-capacity blocking queue; `null` is not a valid message |
| `LinkedBlockingQueue<E>` | **No** | Linked-node blocking queue; `put(null)` and `offer(null)` are rejected |
| `PriorityBlockingQueue<E>` | **No** | Priority queue with blocking retrieval; `null` is forbidden |
| `SynchronousQueue<E>` | **No** | Direct handoff between threads, holds no elements in a buffer |
| `LinkedTransferQueue<E>` / `LinkedBlockingDeque<E>` | **No** | Concurrent structures also maintain the no-`null`-element convention |

A point to remember is that **declaring a variable of type `Queue<T>` is not enough to know whether `null` is accepted**:

```java
Queue<String> first = new java.util.LinkedList<>();
Queue<String> second = new java.util.ArrayDeque<>();

first.offer(null);  // Hợp lệ với LinkedList
// second.offer(null); // Ném NullPointerException
```

When designing a method accepting `Queue<E>`, do not rely on a characteristic that only holds for `LinkedList`. A **"no `null` elements"** contract for queue elements helps code work reliably across different implementations.

## 4. `LinkedList`: allows `null` but easily confused with an empty queue

`LinkedList` implements both `List` and `Deque`. In its role as a list, holding `null` may be what users expect. Yet when treated as a `Queue`, that very behavior creates a difference from most queue implementations.

```java
import java.util.LinkedList;
import java.util.Queue;

public class LinkedListNullDemo {
    public static void main(String[] args) {
        Queue<String> queue = new LinkedList<>();

        queue.offer(null);
        queue.offer("ready");

        System.out.println(queue.size());   // 2
        System.out.println(queue.isEmpty()); // false
        System.out.println(queue.peek());    // null: phần tử đầu là null
        System.out.println(queue.size());    // 2: peek không xóa

        System.out.println(queue.poll());    // null: ĐÃ xóa phần tử đầu
        System.out.println(queue.isEmpty()); // false: vẫn còn "ready"
        System.out.println(queue.poll());    // ready
        System.out.println(queue.poll());    // null: LẦN NÀY queue rỗng
    }
}
```

Both `poll()` calls return `null` but carry different meanings:

1. First time: the queue is **not empty**, and the head of the queue is a `null` element; `poll()` removes that element.
2. Last time: the queue **is empty**, so `poll()` returns `null` per the interface.

Similarly, `peek() == null` is not enough to conclude that a `LinkedList` permitted to contain `null` is empty.

### 4.1. Do `element()` and `remove()` solve the distinction?

With `LinkedList`:

```java
Queue<String> queue = new LinkedList<>();
queue.offer(null);

System.out.println(queue.element()); // null: có phần tử ở đầu
System.out.println(queue.remove());  // null: lấy và xóa phần tử đầu

// queue.element(); // NoSuchElementException: hiện đã rỗng
// queue.remove();  // NoSuchElementException: hiện đã rỗng
```

These two methods **distinguish an empty queue via exception**, rather than guaranteeing the retrieved element is non-`null`. You can use `remove()` in code that knows for certain a queue has elements, but the best approach remains **not putting `null` into the queue in the first place**.

An extra note on method names: `queue.remove()` (no arguments) removes the **queue head**; `queue.remove(null)` invokes the `remove(Object)` overload to find and delete an element with value `null` if present. The two operations do not share the same contract.

### 4.2. Do not use checking `isEmpty()` then `remove()` as synchronization

For a queue used in **a single thread**, checking `isEmpty()` can indicate whether it is empty at the time of observation. But in a multithreaded application, the following sequence of operations does not automatically become atomic:

```java
if (!queue.isEmpty()) {
    String item = queue.remove(); // trạng thái có thể đã thay đổi
}
```

Another thread may take the element between the check and the `remove()` call, leading to `NoSuchElementException` or an unexpected result. `LinkedList` itself is also **not thread-safe** for unsynchronized concurrent modifications.

For multithreaded queues, use an appropriate concurrent structure and a **no `null` storage** convention; then `poll() == null` has a stable meaning for the result of *the current retrieval*. However, that **does not mean no element will appear in the future**.

## 5. `PriorityQueue`: always rejects `null`

`PriorityQueue` uses a heap and returns the smallest element according to natural ordering or the configured `Comparator`. Every element participating in priority ordering must obey the queue's contract, in which **`null` is not a valid element**.

```java
import java.util.PriorityQueue;
import java.util.Queue;

public class PriorityQueueNullDemo {
    public static void main(String[] args) {
        Queue<Integer> priority = new PriorityQueue<>();
        priority.offer(30);
        priority.offer(10);
        priority.offer(20);

        System.out.println(priority.peek()); // 10
        System.out.println(priority.poll()); // 10
        System.out.println(priority.poll()); // 20
        System.out.println(priority.poll()); // 30
        System.out.println(priority.poll()); // null: rỗng

        try {
            priority.offer(null);
        } catch (NullPointerException expected) {
            System.out.println("PriorityQueue không nhận null");
        }
    }
}
```

`PriorityQueue.offer(null)` and `PriorityQueue.add(null)` throw `NullPointerException`. When the queue is empty, `peek()` and `poll()` still return `null`; that **does not contradict** the rule against `null` elements.

### 5.1. `Comparator.nullsFirst` does not make `PriorityQueue` accept `null`

`Comparator.nullsFirst(...)` and `Comparator.nullsLast(...)` are modern APIs useful when **comparing nullable data** in other contexts. But they **cannot override `PriorityQueue`'s contract forbidding `null` elements**.

```java
import java.util.Comparator;
import java.util.PriorityQueue;

PriorityQueue<String> queue = new PriorityQueue<>(
        Comparator.nullsFirst(Comparator.naturalOrder()));

queue.offer("A");  // Hợp lệ
// queue.offer(null); // Vẫn ném NullPointerException
```

The code snippet above consists of illustrative statements inside a method. The rule forbidding `null` elements belongs to **the queue structure itself**; it does not depend on whether the `Comparator` can compare `null`.

Additionally, `PriorityQueue` does not guarantee iterator traversal in priority order. That is a separate property of the implementation, unrelated to the `null` rule; if priority-order processing is needed, retrieve elements with `poll()` instead of assuming a `for-each` loop is ordered.

## 6. `ArrayDeque`: a double-ended queue choice that rejects `null`

`ArrayDeque` implements `Deque`, and can be used as a FIFO `Queue` or LIFO stack. It **does not accept `null` elements**, so methods returning `null` when empty have an unambiguous meaning.

```java
import java.util.ArrayDeque;
import java.util.Deque;

Deque<String> deque = new ArrayDeque<>();
deque.offerLast("A");
deque.offerLast("B");

System.out.println(deque.pollFirst()); // A
System.out.println(deque.pollFirst()); // B
System.out.println(deque.pollFirst()); // null: rỗng

// deque.offerFirst(null); // NullPointerException
// deque.offerLast(null);  // NullPointerException
```

The pairs `offerFirst`/`pollFirst` and `offerLast`/`pollLast` both follow this rule. With `LinkedList` used as a `Deque`, similar operations can hold `null`, so **the `Deque` interface by itself also does not guarantee forbidding `null`**. Check the specific contract of the implementation.

In single-threaded processing, when finding elements by priority is unnecessary and only adding/removing at both ends or FIFO is needed, `ArrayDeque` is usually an appropriate choice. If multiple threads modify concurrently, choose a concurrent structure or another synchronization mechanism.

## 7. Concurrent queues and `BlockingQueue`: `null` is a control signal, not data

Queues in `java.util.concurrent` usually actively **forbid `null` elements**, enabling `null` to be used as a result signal for non-blocking methods and timeout cases.

### 7.1. `ConcurrentLinkedQueue`

```java
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

Queue<String> events = new ConcurrentLinkedQueue<>();
events.offer("event-1");

System.out.println(events.poll()); // event-1
System.out.println(events.poll()); // null: hiện không có phần tử

// events.offer(null); // Ném NullPointerException
```

`ConcurrentLinkedQueue` is a thread-safe, non-blocking FIFO queue. `poll()` returns `null` if no element could be retrieved at that instant; a producer may insert a new event right afterward.

**Do not use** `poll() == null` as proof that the producer has finished. Completion of processing must be communicated via an explicit protocol such as a stop message, a synchronized closed state, or another lifecycle mechanism.

### 7.2. `BlockingQueue` and waiting methods

`BlockingQueue` provides blocking operations when waiting for elements or waiting for space. This interface explicitly specifies that implementations **do not accept `null` elements**; `add(null)`, `offer(null)`, and `put(null)` are rejected with `NullPointerException`.

| Method | Behavior when element not yet available | Can it return a valid `null` element? |
| --- | --- | --- |
| `poll()` | Returns `null` immediately when empty | No |
| `poll(timeout, unit)` | Waits at most the allowed duration, returns `null` if timeout expires without retrieving an element | No |
| `take()` | Waits until an element is received or interrupted | No; does not use `null` to signal empty queue |
| `peek()` | Returns `null` if currently no element | No |
| `offer(e)` | May return `false` if capacity-bounded | `null` is rejected, not `false` |
| `put(e)` | Waits if no space is available yet | `null` is rejected |

Example:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class BlockingQueueNullDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(2);

        System.out.println(queue.poll()); // null: hiện rỗng
        queue.put("ready");
        System.out.println(queue.take()); // ready

        String result = queue.poll(10, TimeUnit.MILLISECONDS);
        System.out.println(result);       // null: hết thời gian chờ

        try {
            queue.put(null);
        } catch (NullPointerException expected) {
            System.out.println("BlockingQueue không nhận null");
        }
    }
}
```

The example does not create another producer during the wait, so `poll(10, TimeUnit.MILLISECONDS)` expires and returns `null`. In a real system, producers operate concurrently so such an outcome cannot be predicted with certainty.

Note: `take()` may throw `InterruptedException`. If a worker needs to stop when no work remains, use an explicit termination protocol; **do not insert `null` as a "poison pill"**.

## 8. Designing a stop message instead of using `null`

When a consumer needs to receive a "no more work" signal, using a **non-`null`** message object is compatible with both regular queues and concurrent queues.

The example below uses `BlockingQueue` and `enum` to distinguish data messages from termination messages:

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class QueueStopSignalDemo {
    enum Kind {
        DATA, STOP
    }

    static final class Message {
        final Kind kind;
        final String payload;

        private Message(Kind kind, String payload) {
            this.kind = kind;
            this.payload = payload;
        }

        static Message data(String payload) {
            if (payload == null) {
                throw new IllegalArgumentException("payload must not be null");
            }
            return new Message(Kind.DATA, payload);
        }

        static Message stop() {
            return new Message(Kind.STOP, null);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Message> queue = new LinkedBlockingQueue<>();

        queue.put(Message.data("task-1"));
        queue.put(Message.data("task-2"));
        queue.put(Message.stop());

        while (true) {
            Message message = queue.take(); // Không trả về phần tử null
            if (message.kind == Kind.STOP) {
                break;
            }
            System.out.println("Processing " + message.payload);
        }
    }
}
```

Output:

```text
Processing task-1
Processing task-2
```

Here `Message.stop()` returns a real `Message` object; the **object held by the queue itself** is not `null`. Having `payload == null` inside a `STOP` message is an internal choice already distinguished by `kind`. Thus the queue does not violate the no-`null` contract.

With multiple consumers, **one** stop message does not automatically stop every consumer; a suitable shutdown protocol is needed (for example one stop message per consumer, or a synchronized state/lifecycle management mechanism). Additionally, if using a priority queue, the stop message also needs an appropriate priority rule so it does not terminate processing before pending tasks execute.

### 8.1. When business data can legitimately be absent

If an event's data can "have no value" as a valid state, **model the absence inside the element** instead of inserting `null` into the queue. For example, in modern Java you can use:

```java
import java.util.ArrayDeque;
import java.util.Optional;
import java.util.Queue;

Queue<Optional<String>> updates = new ArrayDeque<>();
updates.offer(Optional.of("new-value"));
updates.offer(Optional.empty()); // Phần tử Optional không phải null

System.out.println(updates.poll()); // Optional[new-value]
System.out.println(updates.poll()); // Optional.empty
System.out.println(updates.poll()); // null: queue rỗng
```

Apply `Optional` when it genuinely clarifies the data contract; in many applications, a message class with a `kind` field like the previous example is easier to express. Most importantly, **always keep queue elements non-`null`**.

## 9. Input validation: rejecting `null` before enqueueing

To avoid depending on the `null` acceptance behavior of individual implementations, a method providing an enqueue API can actively reject it:

```java
import java.util.Objects;
import java.util.Queue;

public final class SafeEnqueue {
    private SafeEnqueue() {
    }

    public static <E> boolean enqueue(Queue<E> queue, E item) {
        Objects.requireNonNull(queue, "queue");
        Objects.requireNonNull(item, "queue item");
        return queue.offer(item);
    }
}
```

This contract has three advantages:

1. Both the `queue` parameter and `item` element are checked explicitly at the API boundary.
2. The same method works with `LinkedList`, `ArrayDeque`, `PriorityQueue`, and other queues without relying on `null` acceptance.
3. Readers can understand `poll() == null` as **no element retrieved** under the no-`null`-storage contract; however, in concurrent systems, that only describes the state at the current operation.

`Objects.requireNonNull` is a standard API introduced after Java 5 and remains the modern choice. For code that must compile on original Java 5, a check `if (item == null) throw new NullPointerException(...)` can be used; the design principle does not change.

### 9.1. Iterating and processing a queue safely

With a queue **guaranteed to have no `null` elements**:

```java
Queue<String> tasks = new java.util.ArrayDeque<>();
tasks.offer("compile");
tasks.offer("package");

String task;
while ((task = tasks.poll()) != null) {
    System.out.println("Running " + task);
}
```

This is a suitable processing loop when the queue only contains currently stored jobs and is managed under a no-`null` contract. In an active producer–consumer system, the loop will exit when the queue is **temporarily empty**, so it must not be treated as a mechanism for waiting for new jobs or detecting that the producer has finished.

If waiting for jobs is needed, use `BlockingQueue.take()` or another appropriate mechanism. If a bounded wait time is needed, use `poll(timeout, unit)` and handle a `null` result as **timeout**, not a "`null` job".

## 10. Common pitfalls

| Pitfall | Risk or actual outcome | How to handle |
| --- | --- | --- |
| Thinking every `Queue` forbids `null` | `LinkedList` can hold `null` and make `poll()` results ambiguous | Establish a no-`null` contract, not relying solely on the interface |
| Thinking every `Queue` accepts `null` because `LinkedList` does | `ArrayDeque`, `PriorityQueue`, and many concurrent queues throw `NullPointerException` | Check the specification of each implementation |
| Treating `offer(null) == false` as a failed-insert signal | Queues forbidding `null` usually throw an exception instead of returning `false` | Distinguish invalid element value from full queue |
| `poll() == null` means the queue will have no more work | A producer may add an element right afterward | Use a termination protocol or blocking mechanism |
| `peek() == null` always means empty | With a `LinkedList` having `null` at the head, the queue still has elements | Avoid inserting `null` |
| Using `Comparator.nullsFirst` to make `PriorityQueue` accept `null` | `PriorityQueue` still rejects `null` | Use an ordered and non-`null` element type |
| Using `null` as a stop message in `BlockingQueue` | `put(null)` throws `NullPointerException` | Use a STOP object or an explicit closing mechanism |
| Checking `isEmpty()` then `remove()` believing it is thread-safe | Race condition between check and removal | Use appropriate concurrent operations, do not combine two unsynchronized steps |
| Thinking `remove()` always returns non-`null` | With a `LinkedList` whose head is `null`, it returns the `null` element itself | Distinguish exception when empty from value type when elements exist |

## 11. Self-check exercises

1. Create `Queue<String> q = new LinkedList<>();`, insert `null` then `"A"`. Call `peek()`, `poll()`, and `isEmpty()`; explain why `null` can appear even though the queue is not empty.
2. Switch the queue in exercise 1 to `ArrayDeque`. Predict the result when calling `offer(null)`; why can the program not use the same input data?
3. Use `PriorityQueue<Integer>` with elements `7`, `2`, `5`. Predict the order from `poll()`, then try `offer(null)`. Explain why `Comparator.nullsLast` does not change the insertion rule.
4. Use `BlockingQueue<String>` and `poll(10, TimeUnit.MILLISECONDS)` with no producer. Explain the meaning of the returned `null` and distinguish it from `take()`.
5. Design an enum `Kind { DATA, STOP }` and a `Message` class. Use `BlockingQueue<Message>` to send two jobs and a stop signal without making any queue element `null`.
6. Read the `Queue` API and explain the differences between `add`/`offer` and `remove`/`poll` for capacity-bounded or empty queues.

## 12. Summary of rules to remember

`Queue` is an important abstraction in Java from Java 5 to the present. **`null` is not an appropriate element to put into a queue**, even when an implementation like `LinkedList` permits it, because `poll()` and `peek()` already use `null` to describe the empty case.

- `PriorityQueue`, `ArrayDeque`, and common concurrent queues **do not accept `null`**.
- `LinkedList` **can accept `null`**, but should be avoided when used in the `Queue`/`Deque` role.
- `poll() == null` is only a way to check **no element was retrieved on the current call** when there is a no-`null`-element contract; in concurrent applications, it does not prove producers have stopped.
- `remove()` and `element()` throw exceptions if empty, yet on implementations allowing `null` storage, they can still return a valid `null` element.
- For workers, use `BlockingQueue.take()` to wait for elements and a **non-`null` termination message** to control the lifecycle.

When designing new APIs, validate input, clearly specify that `null` is invalid for queue **elements**, and use an appropriate message type if business logic needs to represent absent data or a termination signal.

## References

- [Java SE 25 API – `Queue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html) — `null` conventions, differences between `offer`/`add`, `poll`/`remove`, `peek`/`element`.
- [Java SE 25 API – `PriorityQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html) — priority queue disallowing `null`, heap ordering, and retrieval methods.
- [Java SE 25 API – `LinkedList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedList.html) — `null` elements allowed and semantics of `Queue`/`Deque` operations.
- [Java SE 25 API – `ArrayDeque`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html) — forbidding `null` elements in double-ended queue.
- [Java SE 25 API – `ConcurrentLinkedQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html) — non-blocking concurrent queue, rejecting `null`.
- [Java SE 25 API – `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html) — rejecting `null`, blocking operations, and timeouts.
