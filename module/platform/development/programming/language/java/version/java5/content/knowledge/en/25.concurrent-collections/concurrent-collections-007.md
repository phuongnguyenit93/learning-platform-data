# ConcurrentLinkedQueue and Non-Blocking Queues

## 1. When Is a Non-Blocking Queue Needed?

In a multi-threaded system, multiple producers may create work and multiple consumers may simultaneously take work to process. A queue is a data exchange point between threads. For some workloads, producers and consumers do not want to wait for a lock or wait for the queue to have space/elements; they need operations to add and retrieve elements to return immediately so they can decide the next step themselves.

`ConcurrentLinkedQueue<E>` is an unbounded, concurrent FIFO queue that uses a non-blocking algorithm based on CAS. It was introduced in Java 5 and remains a valuable standard API in modern Java.

Key characteristics:

- Multiple threads can concurrently add and remove elements.
- `offer()` and `poll()` do not wait for the queue to have space or elements.
- The queue maintains FIFO order according to the enqueue order established by concurrent operations.
- The iterator is weakly consistent and can traverse concurrently with add/remove operations.
- The queue does not store `null`.
- There is no bounded capacity, and there are no `put()` or `take()` methods to block producers/consumers.

**Non-blocking does not mean it never takes time.** When multiple threads contend, a CAS operation may have to retry. A lock-free algorithm guarantees system-wide progress, but does not guarantee that every individual thread will always win contention or complete within a fixed number of steps.

This lesson belongs to the **Concurrent Collections** chapter of the `JAVA_VERSION_JAVA5` module. The focus is on using `ConcurrentLinkedQueue` correctly, understanding memory guarantees, and choosing it when the workload truly requires non-blocking operations.

After this lesson, you can:

1. Distinguish `ConcurrentLinkedQueue` from `BlockingQueue`.
2. Use `offer()`, `poll()`, and `peek()` for non-blocking data exchange.
3. Explain FIFO in a multi-producer environment.
4. Understand the concepts of CAS, lock-free progress, and fairness limitations.
5. Use a weakly consistent iterator and avoid relying on `size()` when concurrent updates occur.
6. Understand the memory consistency effect when publishing objects through the queue.
7. Identify the risks of unbounded growth and busy spinning, and choose the appropriate API.

## 2. What Is ConcurrentLinkedQueue?

`ConcurrentLinkedQueue<E>` implements the `Queue<E>` interface using a linked structure. Operations to add and retrieve elements are designed for multiple threads to execute concurrently without requiring an exclusive application-level lock.

Declaration example:

```java
import java.util.concurrent.ConcurrentLinkedQueue;

ConcurrentLinkedQueue<String> queue =
        new ConcurrentLinkedQueue<>();

queue.offer("event-A");
queue.offer("event-B");

String first = queue.poll(); // event-A
String next = queue.peek();  // event-B, không lấy khỏi queue
```

The queue operates in FIFO order: an element enqueued earlier according to the order established by the queue will be retrieved earlier. When multiple producers enqueue concurrently, the overall order of competing operations is determined by the order in which they are recorded in the queue; you should not infer the order from object creation timestamps or the order in which threads start calling the method.

### 2.1. Basic Operations

| Method | Behavior | When the queue is empty |
| --- | --- | --- |
| `offer(e)` | Adds an element, without waiting | Not applicable for an unbounded queue; returns true if added successfully |
| `add(e)` | Adds an element per the Queue contract | No error due to full queue |
| `poll()` | Retrieves and removes the head element | Returns `null` immediately |
| `peek()` | Views the head element, without removing | Returns `null` immediately |
| `remove()` | Retrieves and removes the head element | Throws `NoSuchElementException` |
| `element()` | Views the head element, without removing | Throws `NoSuchElementException` |

`ConcurrentLinkedQueue` does not accept `null`. Therefore, `poll()` and `peek()` can use `null` to indicate that the queue has no elements at the time of the operation.

With an unbounded queue, `offer(e)` does not return `false` due to running out of capacity. However, the queue still consumes heap memory proportional to the number of elements held; memory pressure or allocation errors can still occur. "Unbounded" should not be understood as physically infinite capacity.

### 2.2. offer Does Not Wait, poll Does Not Wait

This is an important distinction from `BlockingQueue`:

```java
ConcurrentLinkedQueue<String> queue = new ConcurrentLinkedQueue<>();

boolean accepted = queue.offer("job"); // Thêm ngay.
String job = queue.poll();             // Lấy ngay hoặc null.
String absent = queue.poll();          // null ngay khi rỗng.
```

There are no `put()` and `take()` methods on `ConcurrentLinkedQueue`. If a consumer calls `poll()` when the queue is empty, it receives `null` and decides for itself whether to continue, return, or use another waiting mechanism.

## 3. Non-Blocking, CAS, and Lock-Free Progress

ConcurrentLinkedQueue uses a non-blocking algorithm based on **compare-and-set (CAS)**. CAS is an atomic operation with the following meaning:

```text
Nếu giá trị hiện tại vẫn bằng expected:
    cập nhật thành newValue và báo thành công.
Nếu giá trị đã đổi:
    không ghi đè, báo thất bại.
```

Conceptually, multiple threads can simultaneously try to update the linked state of the queue. A thread that wins the CAS completes the update step; other threads see that the state has changed and retry based on the new state.

This differs from an exclusive locking mechanism:

- With a lock, a thread may have to wait for the thread holding the lock to release it.
- With a lock-free algorithm, a thread does not wait on an exclusive lock held by another thread; when contention occurs, it may retry.
- Retrying still consumes CPU and can cause one specific thread to be delayed longer than another thread.

You should not rely on node/head/tail details or the number of CAS retries as part of the application contract. Those are JDK implementation details and may change between versions.

### 3.1. Lock-Free Does Not Mean Wait-Free

These two terms have different meanings:

| Term | Progress guarantee |
| --- | --- |
| Blocking algorithm | A thread may have to wait for a lock, condition, or resource held by another thread |
| Lock-free | As long as threads in the system continue running, at least one operation by one thread will make progress; an individual thread may still have to retry many times |
| Wait-free | Every operation of each thread completes within a bounded, predetermined finite number of steps |

`ConcurrentLinkedQueue` uses a non-blocking/lock-free algorithm; it should not be described as wait-free. Nor should fixed latency or fairness among producers/consumers be promised.

### 3.2. Non-Blocking Can Still Cause High CPU Usage

A consumer writing a loop:

```java
while (queue.poll() == null) {
    // Tiếp tục thử.
}
```

will continuously check the queue while it is empty. This is a busy spin and can consume significant CPU if the wait time is long.

`Thread.onSpinWait()` can provide a hint to the processor/runtime inside a busy-wait loop in modern Java, but it does not put the thread to sleep, creates no synchronization guarantees, and does not replace a signaled waiting mechanism.

If a consumer needs to wait for elements for a long time, it is usually better to choose `BlockingQueue.take()` or an appropriate event/wakeup mechanism instead of spinning continuously.

## 4. Non-Blocking Producer-Consumer Example

The following example has one producer and one consumer. The producer creates a complete message and enqueues it. The consumer uses `poll()` to retrieve immediately; when the queue is temporarily empty, it spins using `Thread.onSpinWait()`.

A dedicated sentinel signals completion. `ConcurrentLinkedQueue` does not allow `null`, so the sentinel must be a valid object.

Saved in `ConcurrentLinkedQueueDemo.java`:

```java
import java.util.concurrent.ConcurrentLinkedQueue;

public final class ConcurrentLinkedQueueDemo {

    static final class Event {
        final int id;
        final String payload;
        final boolean stop;

        Event(int id, String payload, boolean stop) {
            this.id = id;
            this.payload = payload;
            this.stop = stop;
        }

        static Event data(int id, String payload) {
            return new Event(id, payload, false);
        }

        static Event stopSignal() {
            return new Event(-1, "stop", true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ConcurrentLinkedQueue<Event> queue =
                new ConcurrentLinkedQueue<>();

        Thread consumer = new Thread(() -> {
            for (;;) {
                Event event = queue.poll();

                if (event == null) {
                    Thread.onSpinWait();
                    continue;
                }

                if (event.stop) {
                    break;
                }

                System.out.printf(
                        "Consumed %d: %s%n",
                        event.id,
                        event.payload);
            }
        }, "consumer");

        Thread producer = new Thread(() -> {
            for (int i = 1; i <= 5; i++) {
                Event event = Event.data(i, "event-" + i);
                queue.offer(event);
            }

            // Gửi tín hiệu sau cùng trong cùng producer.
            queue.offer(Event.stopSignal());
        }, "producer");

        consumer.start();
        producer.start();

        producer.join();
        consumer.join();
    }
}
```

Output:

```text
Consumed 1: event-1
Consumed 2: event-2
Consumed 3: event-3
Consumed 4: event-4
Consumed 5: event-5
```

The order above is stable in the example because there is only one producer and the producer enqueues sequentially. The consumer may spin while the queue is empty before the producer adds elements.

The example illustrates non-blocking operations, but busy spinning should not be used as the default waiting strategy for applications with long wait times. If the consumer needs to sleep when there is no work and be woken up when work arrives, consider `BlockingQueue`.

### 4.1. Sentinel with Multiple Producers

In the single-producer example, the sentinel is enqueued after all data events from that producer. If there are multiple producers, one producer sending a sentinel could cause the consumer to stop while other producers still have events left to enqueue.

With multiple producers, only send sentinels after **all producers have finished**. You can use a `CountDownLatch` or an active-producer counter; a coordinator waits for all producers to finish and then enqueues enough sentinels for the number of consumers that need to stop.

The sentinel must also match the queue ordering. With a FIFO queue, a sentinel placed after all enqueued data will be retrieved after those elements. With a priority queue, you cannot assume the sentinel will naturally end up last.

## 5. FIFO in a Multi-Producer and Multi-Consumer Environment

FIFO means the queue retrieves elements in the enqueue order established within the queue structure. When a single producer adds sequentially, the retrieval order is predictable.

When multiple producers call `offer()` concurrently:

- Two calls can overlap in time.
- The queue establishes a valid ordering among competing enqueue operations.
- Consumers retrieve elements in that order.
- There is no guarantee that a producer with an earlier timestamp will always be retrieved first if its enqueue operation completes after another producer's.
- The queue's FIFO order does not guarantee **processing completion** order if multiple consumers run in parallel.

Example:

```java
ConcurrentLinkedQueue<String> queue = new ConcurrentLinkedQueue<>();

// Producer A
queue.offer("A-1");
queue.offer("A-2");

// Producer B
queue.offer("B-1");
queue.offer("B-2");
```

The queue preserves FIFO order according to the linearized order of the actual add operations. A valid order might be `A-1, B-1, A-2, B-2` or `B-1, A-1, B-2, A-2` depending on scheduling, as long as the ordering relationship between non-overlapping operations is respected.

If multiple consumers retrieve elements concurrently, the consumer that receives the first element may take longer to process it than the consumer that receives the next element. Therefore, dequeue order does not imply side-effect order or completion result order.

### 5.1. No Per-Thread Fairness Guarantee

FIFO applies to elements, not to a fairness policy among threads. The queue does not promise that each producer is served in turns or that each consumer receives an equal number of elements.

One producer may enqueue faster and account for a larger share of the queue. One consumer may process faster and take more elements. If the business logic requires per-tenant quotas or fairness, separate admission/scheduling must be designed.

## 6. Weakly Consistent Iterator

The iterator of `ConcurrentLinkedQueue` is **weakly consistent**. It can traverse concurrently with add/remove operations without throwing `ConcurrentModificationException` due to concurrent modifications.

The iterator reflects the state of the queue at some point at or since the creation of the iterator; it is not an immutable snapshot of the entire queue.

Example:

```java
ConcurrentLinkedQueue<String> queue = new ConcurrentLinkedQueue<>();
queue.offer("A");
queue.offer("B");

for (String value : queue) {
    System.out.println(value);
}
```

During traversal, another thread may add or retrieve elements. The loop may observe some changes depending on timing; do not use the iterator to assert an exact snapshot of the queue.

### 6.1. Do Not Use the Iterator to Drain the Queue

Error-prone pattern:

```java
for (Event event : queue) {
    process(event);
    queue.remove(event);
}
```

A weakly consistent iterator is not an atomic element-claiming protocol for consumers. Another consumer may retrieve an element while the loop is traversing; traversal and removal are separate, which can cause duplicate processing or missed items depending on application logic.

If the goal is to claim ownership to process an element, use `poll()`:

```java
Event event;
while ((event = queue.poll()) != null) {
    process(event);
}
```

`poll()` retrieves and removes the element in a single queue operation. It does not guarantee exactly-once business processing if the consumer fails after polling; an in-memory queue has no acknowledgement/durability.

### 6.2. Bulk Operations Are Not Transactions

Operations such as `addAll`, `removeAll`, `retainAll`, `removeIf`, or traversing the entire queue should not be treated as an atomic transaction over the whole collection. Other threads can observe or modify the queue while a bulk operation is in progress.

If a business-atomic change across multiple elements is required, you must use an abstraction with its own synchronization/transaction protocol; do not infer queue-wide atomicity from the fact that individual operations are thread-safe.

## 7. Why size() Is Unsuitable for Control Flow

`ConcurrentLinkedQueue.size()` needs to traverse the nodes to count elements, so it has linear time complexity in the number of elements. While the queue is being modified concurrently, the result may not reflect a stable or accurate count at the time the application uses it.

Avoid this pattern:

```java
while (queue.size() > 0) {
    Event event = queue.poll();
    process(event);
}
```

Between calling `size()` and `poll()`, another thread may retrieve the element. In addition, each call to size may traverse the queue, increasing overhead.

Use the result of `poll()` directly:

```java
Event event;
while ((event = queue.poll()) != null) {
    process(event);
}
```

If you need statistics on the pending count, you can maintain a separate counter with `AtomicInteger`, but that counter must also be updated accurately on every add/poll/remove path and must handle errors/rollbacks. You should not turn a secondary metric into the source of truth if there are multiple different mutation paths.

### 7.1. contains and remove(Object) Also Have Traversal Cost

`contains(Object)` and `remove(Object)` need to search for elements by equality, so they can take linear time. They should not be called repeatedly on a hot path to check status or remove elements in bulk.

If the business logic requires lookup by key, a concurrent map like `ConcurrentHashMap` may be more appropriate. A queue is suited for sequential element processing, not as a lookup index.

## 8. Memory Consistency: The Queue Publishes Data to Consumers

`ConcurrentLinkedQueue` has the memory consistency effect of standard concurrent collections:

> Actions in a thread prior to placing an object into the queue happen-before actions subsequent to the access or removal of that object from the queue in another thread.

Example:

```java
final class Message {
    int id;
    String text;
}

// Producer
Message message = new Message();
message.id = 42;
message.text = "created";
queue.offer(message);

// Consumer
Message received = queue.poll();
if (received != null) {
    System.out.println(received.id);
    System.out.println(received.text);
}
```

When a consumer retrieves the exact message that the producer enqueued, it sees the fields set before `offer()`. There is no need to declare every field as volatile solely to publish state that was finalized prior to enqueue.

### 8.1. The Happens-Before Relationship

This can be represented as:

```text
Producer:
    W1: message.id = 42
    W2: message.text = "created"
    Q : queue.offer(message)

Consumer:
    P : queue.poll() trả message
    R1: đọc message.id
    R2: đọc message.text

W1 hb Q
W2 hb Q
Q hb P
P hb R1
P hb R2

Suy ra:
W1 hb R1
W2 hb R2
```

The edge from producer to consumer comes from the memory consistency effect of the concurrent queue; the edges within the same thread come from program order; transitivity connects the entire chain.

### 8.2. Mutations After offer Still Require Synchronization

The queue publishes actions prior to enqueue. If the producer continues to modify the message after calling `offer()` while the consumer reads it, those subsequent writes do not automatically fall under the initial publication edge.

```java
Message message = new Message();
message.id = 1;

queue.offer(message);

// Không an toàn nếu consumer có thể đọc đồng thời:
message.id = 2;
```

To avoid data races:

- Finalize the message before enqueueing and do not modify it after transferring ownership.
- Use immutable messages or defensive copies.
- If state needs to change after enqueue, send a new update message.
- If sharing mutable state is unavoidable, use volatile/atomic/locks appropriate for the invariants.

A thread-safe queue does not make payload objects themselves thread-safe.

## 9. No Backpressure or Bounded Capacity

`ConcurrentLinkedQueue` is an unbounded queue. It neither rejects tasks because the queue is full according to a configured capacity, nor makes producers wait for space in the queue.

If producers are consistently faster than consumers, the number of nodes and payloads retained in the heap can grow. Consequences:

- Heap usage and GC pressure increase.
- Wait time for older elements increases.
- End-to-end latency degrades.
- `OutOfMemoryError` may eventually occur.
- The queue becomes a backlog accumulation point rather than a load-control mechanism.

`offer()` returns true when adding an element succeeds; this does not prove the system has sufficient resources to accept unbounded load.

### 9.1. Choose BlockingQueue When Backpressure Is Needed

If producers need to wait when the queue is full or consumers need to wait when the queue is empty, use `BlockingQueue`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<Event> queue = new ArrayBlockingQueue<>(500);

// Producer có thể chờ khi đầy.
queue.put(event);

// Consumer có thể chờ khi rỗng.
Event received = queue.take();
```

If you do not want to block the producer, use `offer(event)` to receive `false` when a bounded queue is full and handle rejection at the caller layer. If a timeout is needed, use `offer(event, timeout, unit)`.

| Requirement | Appropriate choice |
| --- | --- |
| Multiple threads add/remove without waiting on the queue | `ConcurrentLinkedQueue` |
| Limit the number of pending elements | Bounded `BlockingQueue` |
| Producer waits when full | `BlockingQueue.put()` |
| Consumer waits when empty | `BlockingQueue.take()` |
| Producer wants a fast attempt and handles overload itself | `BlockingQueue.offer()` |
| Prioritize elements by comparator with waiting operations | `PriorityBlockingQueue` |
| Direct handoff between producer/consumer | `SynchronousQueue` |

### 9.2. Do Not Add Busy Spinning to Emulate take()

You can write a loop that calls `poll()` until an element arrives, but that approach is not equivalent to `take()`:

- Consumes CPU while the queue is empty.
- Requires additional shutdown and interruption mechanisms.
- Provides no backpressure for producers.
- Requires managing timeouts and fairness yourself if the business logic needs them.

Only use busy spinning when wait times are very short, the workload has been measured, and the execution environment is designed for polling. For typical workers, BlockingQueue is usually simpler and more resource-efficient.

## 10. ConcurrentLinkedQueue and Other Concurrent Alternatives

| Type | Non-blocking? | Waits when empty/full? | Capacity | Ordering |
| --- | --- | --- | --- | --- |
| `ConcurrentLinkedQueue` | Yes, lock-free | No | Unbounded | FIFO |
| `ConcurrentLinkedDeque` | Yes, lock-free | No | Unbounded | Double-ended deque |
| `ArrayBlockingQueue` | take/put operations can block; offer/poll do not block | Yes | Bounded | FIFO |
| `LinkedBlockingQueue` | take/put operations can block; offer/poll do not block | Yes | Bounded or very large default capacity | FIFO |
| `PriorityBlockingQueue` | `take()` can block when empty; `put()`/`offer()` do not wait for capacity | Yes | Unbounded | Priority |
| `SynchronousQueue` | Handoff can wait on put/take; offer/poll attempt directly | Yes | 0 stored elements | Direct handoff |
| `LinkedTransferQueue` | Has both non-blocking operations and blocking transfer | Yes | Unbounded | FIFO |

### 10.1. ConcurrentLinkedDeque

If adding/removing at both the head and tail is needed, `ConcurrentLinkedDeque<E>` is a better non-blocking concurrent choice than a single-ended queue. It supports deque operations such as `offerFirst`, `offerLast`, `pollFirst`, and `pollLast`.

Do not use a deque just because it has more methods; choose the structure based on FIFO/LIFO semantics and the double-ended access requirements of the business logic.

### 10.2. LinkedTransferQueue

`LinkedTransferQueue` supports both regular queue operations and a transfer protocol. It can hand an element directly to a waiting consumer or hold the element in the queue; `transfer()` can wait until a consumer receives it.

Because it includes blocking operations, it should not be viewed as a drop-in replacement for `ConcurrentLinkedQueue` when the requirement is that every call path be non-blocking.

## 11. Suitable and Unsuitable Use Cases

### 11.1. Suitable

`ConcurrentLinkedQueue` may be suitable when:

- Multiple producers/consumers share a FIFO queue.
- Producers should not block simply because the queue temporarily has no consumer.
- Consumers manage polling themselves or have an appropriate event loop.
- Backlog is bounded/controlled at another layer.
- Add/remove operations require a non-blocking algorithm and the workload has concurrent contention.

Example: an internal event queue with controlled load, where an event loop continuously polls and processes in batches.

### 11.2. Unsuitable

Avoid using it when:

- Producers must be blocked or throttled when backlog reaches a limit.
- Consumers need to sleep while waiting for elements instead of polling.
- The number of tasks can grow without control.
- Priority, delay, or scheduled execution is required.
- Acknowledgements, durability, or persistent retries are required.
- Atomic transactions across multiple elements are required.
- Per-tenant or per-producer fairness/quotas are required.

In those cases, choose a BlockingQueue, scheduler, message broker, or specialized data structure matching the required contract.

## 12. Common Mistakes

| Mistake/misconception | Consequence | Correct approach |
| --- | --- | --- |
| Using `poll()` then spinning indefinitely in a typical worker | High CPU usage when queue is empty | Use BlockingQueue.take() or a wakeup mechanism |
| Using `size()` to decide how many times to poll | O(n), unstable result under concurrency | Call poll and check for null |
| Thinking unbounded means it can never fill up | Heap is still finite; backlog can cause OOM | Admission control and monitoring |
| Using iterator then remove to claim a task | Traversal and removal are not an atomic claim | Use poll() |
| Relying on timestamps from multiple producers | Competing enqueue order does not follow timestamps | Use sequence/serialization if business logic requires it |
| Assuming FIFO guarantees completion order with multiple consumers | Long-running tasks may finish after later-dequeued tasks | Use a single consumer or a separate reorder step |
| Mutating payload after offer without synchronization | Data race with consumers | Immutable messages or ownership transfer |
| Assuming lock-free means wait-free | Expecting fixed per-thread latency | Understand retries and possibility of starvation |
| Using `contains`/`remove(Object)` on a hot path | May perform linear traversal | Use a key-lookup structure if appropriate |
| Treating addAll/removeIf as transactions | Other threads can observe intermediate states | Separate synchronization/business protocol |
| Using CLQ for work requiring durability | Elements lost if process stops/crashes | Persistent queue/message broker |
| Sending sentinel before all multiple producers finish | Consumers may stop too early | Coordinator waits for all producers before sending sentinels |

## 13. Monitoring and Operations

Because `size()` is not a reliable metric while the queue is changing, consider application-maintained metrics:

- Number of successfully enqueued elements.
- Number of successfully dequeued elements.
- Estimated pending elements from the difference between the two counters.
- Time from enqueue until a consumer starts processing.
- Processing time per event.
- Number of times the queue is empty when a consumer polls.
- Producer/consumer rate and number of events dropped at the admission layer.
- Heap usage, GC pauses, and queue age.

If maintaining counters with `AtomicLong`, ensure every enqueue/dequeue/remove/clear path updates the counter properly. If there are bulk operations or tasks dropped via multiple paths, counters can drift. Treat self-maintained metrics as observability data, not as exact queue state used for synchronization.

### 13.1. Measure Before Optimizing for Lock-Free

You should not choose ConcurrentLinkedQueue just because its name has "concurrent" or because you assume lock-free is always faster. Performance depends on:

- Number of producers and consumers.
- Enqueue/dequeue ratio.
- Payload size and processing cost.
- Contention level.
- Garbage collection and node lifecycle.
- Polling cost when the queue is empty.

Benchmarks should use representative workloads and measure throughput, tail latency, CPU, and allocation; do not draw conclusions from a single micro-loop.

## 14. Self-Assessment Exercises

### Exercise 1. Empty Queue

What does `ConcurrentLinkedQueue.poll()` return when the queue is empty? Why can `null` not be used as a valid message?

**Answer:** poll returns null immediately. The queue forbids null so that null can indicate there is no element.

### Exercise 2. Lock-Free and Wait-Free

A thread calls offer continuously, but many other threads repeatedly win CAS first. Can that thread be guaranteed to complete in a fixed number of steps?

**Answer:** No. Lock-free guarantees system-wide progress, not that an individual thread completes within a fixed finite number of steps like wait-free.

### Exercise 3. Multiple Producers

Producer A creates an event with an earlier timestamp than producer B, but is paused before calling offer. B offers first. Must the queue retrieve A first because of its earlier timestamp?

**Answer:** No. FIFO is based on the enqueue order established by the queue, not on object creation timestamps or method call start times.

### Exercise 4. Iterator

One thread is iterating the queue while another thread calls offer and poll. Does the iterator throw ConcurrentModificationException? Is it an exact snapshot?

**Answer:** The iterator is weakly consistent; it is not fail-fast on concurrent modification and is not an exact immutable snapshot.

### Exercise 5. size()

Why should `while (!queue.isEmpty())` or `queue.size()` not be used to coordinate multi-threaded consumers?

**Answer:** The queue state can change immediately after checking; size also requires an O(n) traversal and may be inaccurate under concurrent updates. Use poll to claim an element, and use a separate wait/signal mechanism if waiting is needed.

### Exercise 6. Publication

A producer sets message fields and then calls offer; a consumer calls poll and reads the fields. Is volatile needed for each field?

**Answer:** Not solely to publish writes performed before offer. The memory consistency effect of the concurrent queue establishes happens-before to the consumer's access/removal of the element. Mutations after offer still require synchronization.

### Exercise 7. Choosing a Queue

A system needs to limit backlog to 500 elements, with producers waiting when full and consumers waiting when empty. Choose ConcurrentLinkedQueue or ArrayBlockingQueue?

**Answer:** ArrayBlockingQueue with capacity 500. ConcurrentLinkedQueue has no capacity or put/take.

### Exercise 8. Poison Pill

There are three producers and two consumers. When should two sentinels be sent to stop the consumers?

**Answer:** Only after all three producers have finished enqueueing data should the coordinator send the two sentinels. If sent while a producer is still active, consumers may stop before the final data is placed into the queue.

## 15. ConcurrentLinkedQueue Selection Checklist

Before using it in an application:

1. Are non-blocking add/remove operations truly required?
2. Can producers enqueue faster than consumers for extended periods?
3. Where is the backlog bounded or controlled?
4. Can consumers accept polling/busy spinning, or is a waiting mechanism needed?
5. Is poll used instead of an iterator when claiming tasks?
6. Is calling size() on hot paths avoided?
7. Is FIFO dequeue sufficient, or is processing completion order guaranteed needed?
8. Are there multiple producers, and are sentinels sent only after all producers finish?
9. Is the message complete before enqueue and not mutated concurrently afterward?
10. Are durability, acknowledgement, or persistent retries required?
11. Are priority, delay, or bounded capacity required?
12. Has it been benchmarked with realistic producer/consumer counts and load?

## 16. References

- [Java SE 25 API — `ConcurrentLinkedQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): FIFO queue, non-blocking algorithm, iterator, size, and memory consistency.
- [Java SE 25 API — `ConcurrentLinkedDeque`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedDeque.html): non-blocking concurrent deque.
- [Java SE 25 API — `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): blocking operations and memory consistency effects.
- [Java SE 25 API — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent map option when lookup by key is needed.
- [Java SE 25 API — `AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic operations for coordination counters.
- [Java SE 25 API — `Thread.onSpinWait()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html#onSpinWait()): hint for busy-wait loops in modern Java.
- [Java SE 25 API — `java.util.concurrent` package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): memory consistency effects and concurrency abstractions.

**Key takeaway:** `ConcurrentLinkedQueue` is a non-blocking FIFO queue suited when multiple threads need to enqueue/dequeue without waiting on locks or elements. It uses a lock-free CAS-based algorithm, provides a weakly consistent iterator, and publishes pre-enqueue data via happens-before. In return, the queue has no capacity, no backpressure, and does not wake waiting consumers. If you need to bound backlog or wait when empty/full, choose BlockingQueue; if you use ConcurrentLinkedQueue, explicitly design polling, admission control, and payload ownership.
