# BlockingQueue in the Producer-Consumer Pattern

## 1. What problem does producer-consumer solve?

In concurrent applications, the *producer* creates work or data, while the *consumer* takes that data to process it. The two sides often operate at different speeds: the producer may generate work in bursts, whereas the consumer needs time to process each element.

If the application shares a list directly across threads, it must manually guard adding, taking, waiting for data, and waking threads. `BlockingQueue<E>` provides a thread-safe queue that combines element storage/retrieval operations with waiting mechanisms when the queue is full or empty.

`BlockingQueue` was introduced in Java 5 and remains the foundation of the modern producer-consumer pattern. It is used in event-processing pipelines, task queues, message ingestion, log processing, streaming data reads/writes, and load throttling between components.

Key points:

- Producers can wait when the queue is full instead of building an unbounded backlog.
- Consumers can wait when the queue is empty instead of polling continuously and wasting CPU.
- The queue coordinates safely among multiple producers and multiple consumers.
- Transferring elements through the queue establishes a memory relationship so the consumer sees data prepared by the producer before enqueuing.
- The queue can have a finite capacity to create backpressure.

## 2. What is BlockingQueue?

`BlockingQueue<E>` is an interface in `java.util.concurrent` that extends `Queue<E>`. It defines insertion and retrieval operations that can **wait** when current conditions do not yet allow the operation to succeed.

A queue can be used with one producer and one consumer, or with multiple producers and multiple consumers accessing it concurrently. Standard implementations handle internal synchronization; the application does not need to wrap each `put()` or `take()` call in `synchronized`.

Minimal example:

```java
BlockingQueue<String> messages = new ArrayBlockingQueue<>(10);

// Producer
messages.put("order-created");

// Consumer
String message = messages.take();
```

If the queue is full, `put()` waits until space becomes available. If the queue is empty, `take()` waits until an element becomes available. A waiting thread can be interrupted.

### 2.1. BlockingQueue is not an executor

The queue only transports elements between producers and consumers. It does not create workers, manage consumer lifecycles, or decide how to handle business errors.

`ThreadPoolExecutor` also uses a `BlockingQueue<Runnable>` to hold tasks waiting for workers. In that case, the queue is part of the thread pool's execution policy. In producer-consumer, however, queue elements can be messages, records, jobs, or application-defined business objects.

## 3. Four groups of insertion and retrieval operations

`BlockingQueue` provides methods categorized by four ways of responding when an operation cannot be performed immediately:

| Call style | When queue is full (insert) | When queue is empty (retrieve) |
| --- | --- | --- |
| Throws exception | `add(e)` throws `IllegalStateException` | `remove()` and `element()` throw `NoSuchElementException` |
| Returns special value | `offer(e)` returns `false` | `poll()` returns `null`, `peek()` returns `null` |
| Waits indefinitely | `put(e)` waits until space is available | `take()` waits until an element is available |
| Waits with timeout | `offer(e, timeout, unit)` waits up to the timeout then returns `false` | `poll(timeout, unit)` waits up to the timeout then returns `null` |

### 3.1. Inserting elements

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<>(2);

queue.add("A");
queue.add("B");
// queue.add("C"); // ném IllegalStateException vì queue đầy

boolean accepted = queue.offer("C");
System.out.println(accepted); // false
```

`add()` is suitable when a full queue is a condition that must fail immediately with an error. `offer()` is suitable when the caller wants to decide what to do if the queue cannot accept the element, such as returning an overload error or retrying later.

When you want to wait:

```java
queue.put("C"); // Chờ cho đến khi consumer lấy bớt phần tử.
```

When you only want to wait up to a specific duration:

```java
boolean accepted = queue.offer("C", 200, TimeUnit.MILLISECONDS);
if (!accepted) {
    // Không có chỗ trong thời hạn đã chọn.
}
```

`put()` and the timed `offer` overload declare `InterruptedException`. Producers must handle interruption properly instead of swallowing the exception.

### 3.2. Retrieving elements

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<>(2);
queue.offer("A");

String first = queue.poll(); // "A", lấy và xóa
String absent = queue.poll(); // null vì queue rỗng
String next = queue.peek(); // null, chỉ xem head
```

If the consumer needs to wait for data:

```java
String message = queue.take();
```

If waiting only within a timeout:

```java
String message = queue.poll(500, TimeUnit.MILLISECONDS);
if (message == null) {
    // Hết thời hạn mà chưa có phần tử.
}
```

`take()` is suitable for continuously running consumers. `poll(timeout, unit)` is useful when a consumer needs to periodically check another condition or react when no data arrives within a given period.

### 3.3. BlockingQueue does not accept null

Standard `BlockingQueue` implementations do not allow inserting `null`. This matters because `poll()` uses `null` to indicate an empty queue or an expired wait timeout.

Do not use `null` as a message or termination signal. If a stop signal is needed, use a dedicated sentinel object (*poison pill*) or an explicit lifecycle/cancellation mechanism.

## 4. Bounded queues and unbounded queues

Capacity determines how many waiting elements a queue can hold:

- **Bounded queue:** has a finite capacity. When full, producers must wait, retry, reject, or apply another policy.
- **Unbounded queue:** has no practical capacity limit imposed by the application. Producers can keep adding elements until hitting resource limits such as the heap.

Bounded example:

```java
BlockingQueue<Job> queue = new ArrayBlockingQueue<>(500);
```

Example of `LinkedBlockingQueue` with an explicit capacity:

```java
BlockingQueue<Job> queue = new LinkedBlockingQueue<>(500);
```

If `new LinkedBlockingQueue<>()` is created without passing a capacity, the queue uses a very large default capacity, close to `Integer.MAX_VALUE`. In application design, this should be treated as effectively unbounded.

### 4.1. Bounded queues create backpressure

Suppose a producer generates 1,000 jobs/second, but the consumer can only process 600 jobs/second. If the queue is unbounded, the backlog grows by roughly 400 jobs every second during the imbalance. In that situation:

- Memory held by waiting jobs grows steadily.
- The time from enqueue to processing increases.
- Data may already have expired before the consumer receives it.
- Pressure can cascade downstream when the backlog is processed in bursts.

With a bounded queue, when capacity is reached, the producer must wait or handle the inability to enqueue. This mechanism is called **backpressure**: the intake rate is throttled to match consumption capacity.

```text
Producer nhanh hơn Consumer
          |
          v
     Bounded Queue
          |
     Queue đầy?
       /     \
     Chưa     Có
      |        |
      v        v
  Enqueue    Producer chờ,
             retry hoặc reject
      |
      v
   Consumer xử lý
```

Backpressure does not make the consumer process faster. It helps the system respond in a bounded way when input exceeds processing capacity, preventing the backlog from growing without limit.

### 4.2. How to choose capacity?

Capacity should be based on:

- The input burst level the system must absorb.
- The maximum time a job can wait while remaining valuable.
- The data size each element retains in the heap.
- The number of consumers and actual processing throughput.
- Downstream capacity such as databases, HTTP services, or message brokers.
- The policy when the queue is full: wait, return an error, retry, or drop elements.

A larger queue is not automatically better. It can hide slow consumers and increase latency over long periods. A tiny queue is not automatically better either; if it is too small for normal bursts, producers will be blocked frequently.

## 5. Multi-threaded producer-consumer pattern

A basic structure:

```text
       Producer A -----+
                       |
       Producer B -----+----> BlockingQueue ----+----> Consumer 1
                       |                        |
       Producer C -----+                        +----> Consumer 2
                                                |
                                                +----> Consumer 3
```

Producers can concurrently call `put()` or `offer()` to add elements to the queue. Consumers can concurrently call `take()`; each element is removed from the queue by one consumer, so the same element is not received by two consumers through normal retrieval operations.

FIFO queues such as `ArrayBlockingQueue` and `LinkedBlockingQueue` maintain element order according to the order of successful insertion. With multiple concurrent producers, this order is the order in which the queue actually accepts elements, not necessarily the chronological order in which producers started calling `put()`.

Consumers process elements after removing them from the queue. If processing fails, the queue does not automatically put the element back. Retries, dead-lettering, error logging, or guaranteeing exactly-once processing are the responsibility of the application or an external messaging system.

## 6. Complete example: bounded queue, one producer, and two consumers

The following example uses a queue with capacity 4. The producer sends 10 jobs; two consumers take jobs with `take()`. When the producer finishes, the main thread sends one poison pill for each consumer to signal termination.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ProducerConsumerDemo {
    private static final int CONSUMER_COUNT = 2;

    private static final class Job {
        private final int id;

        Job(int id) {
            this.id = id;
        }

        int id() {
            return id;
        }
    }

    private static final Job STOP = new Job(-1);

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        BlockingQueue<Job> queue = new ArrayBlockingQueue<>(4);
        ExecutorService producerExecutor =
                Executors.newSingleThreadExecutor();
        ExecutorService consumerExecutor =
                Executors.newFixedThreadPool(CONSUMER_COUNT);

        List<Future<?>> consumers = new ArrayList<>();

        try {
            for (int i = 0; i < CONSUMER_COUNT; i++) {
                consumers.add(consumerExecutor.submit(() -> {
                    consume(queue);
                    return null;
                }));
            }

            Future<?> producer = producerExecutor.submit(() -> {
                for (int id = 1; id <= 10; id++) {
                    queue.put(new Job(id));
                    System.out.println("Produced " + id);
                }
                return null;
            });

            // Chờ producer gửi xong mọi job trước khi gửi tín hiệu dừng.
            producer.get();

            // Mỗi consumer cần nhận một poison pill.
            for (int i = 0; i < CONSUMER_COUNT; i++) {
                queue.put(STOP);
            }

            for (Future<?> consumer : consumers) {
                consumer.get();
            }
        } finally {
            producerExecutor.shutdownNow();
            consumerExecutor.shutdownNow();
        }
    }

    private static void consume(BlockingQueue<Job> queue)
            throws InterruptedException {
        while (true) {
            Job job = queue.take();
            if (job == STOP) {
                System.out.println("Consumer stopped");
                return;
            }
            process(job);
        }
    }

    private static void process(Job job) {
        System.out.println(
                "Consumed " + job.id()
                + " by " + Thread.currentThread().getName());
    }
}
```

### 6.1. Why use a poison pill?

`BlockingQueue` does not have a `close()` or `complete()` method. When the producer finishes, a consumer waiting in `take()` has no built-in way to know that no new data will arrive.

A poison pill is a special element defined by application convention:

- When a consumer receives the sentinel, it exits its loop.
- The producer must send the sentinel after all normal data has been sent.
- If there are multiple consumers, one sentinel is typically needed per consumer.
- The sentinel must be unambiguously distinguishable from valid data; the example above uses a single shared object and compares identity with `==`.

Do not send the poison pill before producers finish, otherwise consumers may stop before processing all data. With multiple producers, wait for all producers to finish before sending the sentinels.

### 6.2. When to use interruption instead of a poison pill?

If an executor manages consumer lifecycles, consumer tasks can be cancelled with `cancel(true)` or by calling `shutdownNow()` to send an interrupt. A consumer waiting in `take()` will receive `InterruptedException` and can terminate.

A poison pill represents a termination signal at the data-protocol level and allows consumers to finish elements already queued ahead of the sentinel. Interruption is a thread/task cancellation signal; it can cause consumers to stop immediately and leave unprocessed items behind. Choose based on the application's shutdown requirements.

In production code, clearly define what happens if a producer fails, a consumer fails, or the main thread is interrupted. The example above calls `shutdownNow()` in `finally` so executors are not kept alive when the coordinating thread exits abnormally; if graceful shutdown is needed, wait for producers to finish, send enough sentinels, wait for consumers to finish, and use `awaitTermination()` with a timeout.

## 7. Common BlockingQueue implementations

No single implementation fits every workload. Some standard choices:

| Implementation | Characteristics | Common use cases |
| --- | --- | --- |
| `ArrayBlockingQueue` | Fixed array, bounded, FIFO | When explicit capacity and bounded backlog are desired |
| `LinkedBlockingQueue` | Linked list, can be bounded or near-unbounded | When a FIFO queue is needed and capacity is chosen via constructor |
| `SynchronousQueue` | Stores no elements; direct handoff between producer and consumer | Producer transfers only when a consumer can receive immediately |
| `PriorityBlockingQueue` | Retrieves elements by priority order, not FIFO | Work items have priorities; requires a valid comparator |
| `DelayQueue` | Allows retrieval only when delay has expired | Queues for scheduled/due events or tasks |
| `LinkedTransferQueue` | Linked queue supporting direct transfer or enqueuing | Flexible element transfer patterns between producers and consumers |

### 7.1. ArrayBlockingQueue

`ArrayBlockingQueue` is an array-backed bounded FIFO queue. Capacity is fixed at creation time and cannot change.

```java
BlockingQueue<Event> queue = new ArrayBlockingQueue<>(1_000);
```

Its constructor accepts a `fair` parameter. When fairness is enabled, threads waiting for queue operations are served under a fairer policy; this can reduce throughput. Queue fairness does not mean consumers finish processing in strict chronological order or that every other layer of the system is fair.

### 7.2. LinkedBlockingQueue

`LinkedBlockingQueue` is based on linked nodes and can have bounded capacity:

```java
BlockingQueue<Event> bounded =
        new LinkedBlockingQueue<>(1_000);
```

If capacity is omitted, the default constructor uses a very large limit. Pass an explicit capacity if the queue is used for load throttling.

### 7.3. SynchronousQueue

`SynchronousQueue` has zero capacity in the sense that it stores no elements for consumers to pick up later. Every insertion must be paired with a consumer receiving the element:

```java
BlockingQueue<Runnable> handoff = new SynchronousQueue<>();
```

It is suitable when a producer can only hand off work if a consumer takes it immediately, such as a thread pool's handoff policy. Do not use it when buffering is needed to absorb bursts.

### 7.4. PriorityBlockingQueue and DelayQueue

`PriorityBlockingQueue` retrieves elements according to natural ordering or a comparator. It does not guarantee FIFO for tied elements and does not have a finite capacity under normal constructors. If backlog limiting is needed, throttling must be added at the producer layer.

`DelayQueue` allows removing an element only after its delay time has elapsed. Elements must implement `Delayed`. This is a specialized queue for processing eligibility timing, not a default choice for FIFO pipelines.

## 8. Memory consistency: data published through a queue

`BlockingQueue` does more than protect the queue structure from concurrent access. The API also provides a memory guarantee:

> Actions in a thread prior to placing an object into a `BlockingQueue` happen-before actions subsequent to the access or removal of that element from the queue in another thread.

Example:

```java
final class Message {
    int code;
    String text;
}

BlockingQueue<Message> queue = new ArrayBlockingQueue<>(10);

// Producer
Message message = new Message();
message.code = 200;
message.text = "accepted";
queue.put(message);

// Consumer
Message received = queue.take();
System.out.println(received.code); // 200
System.out.println(received.text); // accepted
```

Field writes prior to `put()` are published to the consumer after `take()` retrieves the element. This is a happens-before relationship guaranteed by the queue API.

However, the queue only safely transfers state that was prepared before enqueuing. If the producer keeps mutating `message.code` or `message.text` after `put()` while the consumer reads them, the application reintroduces concurrent mutable state access. Prefer immutable messages (`final` fields/records) or enforce ownership transfer: after enqueuing, the producer must not modify the object again.

## 9. Multiple producers and consumers: design considerations

### 9.1. Ordering with multiple producers

With a FIFO queue, elements are retrieved in the order the queue accepted successful insertions. When multiple producers run concurrently, there is no ordering guarantee based on when producers began creating data.

If business logic requires global chronological or sequence ordering, attach a sequence ID when creating the message using a thread-safe numbering mechanism, then design appropriate consumer/reordering logic. A FIFO queue by itself does not establish business ordering across independent producers.

### 9.2. Multiple consumers do not guarantee completion order

A FIFO queue determines retrieval order. However, if consumer 1 takes A and processes it slowly, while consumer 2 takes B and finishes quickly, B can complete before A.

```text
Queue:       A -> B -> C
               |    |
Consumer 1:    A -------- xử lý lâu -------- hoàn tất
Consumer 2:         B -- hoàn tất

Thứ tự lấy: A, B
Thứ tự hoàn tất: B, A
```

If business logic requires ordered processing and completion, you can use a single consumer, partition by key so items with the same key go to the same sequential thread, or add a sequence/reorder mechanism. Reducing the number of consumers can lower throughput, so apply it only when ordering is genuinely required.

### 9.3. Error handling after dequeuing

Once a consumer calls `take()` on an element, that element is no longer in the queue. If processing fails:

- Log the error and decide on a bounded retry policy.
- Move it to a dead-letter queue if investigation or later processing is needed.
- Ensure operations are idempotent if reprocessing is possible.
- Do not retry indefinitely so that one failing message blocks the entire pipeline.

`BlockingQueue` does not provide acknowledgements, visibility timeouts, or durable storage. If those capabilities are needed, consider a message broker or suitable storage mechanism rather than expecting an in-memory queue to have messaging-system semantics.

## 10. Useful supporting methods

Beyond the basic insertion/retrieval groups, several methods are useful:

| Method | Purpose | Notes |
| --- | --- | --- |
| `remainingCapacity()` | Estimates how many elements can be added without waiting | Value can change immediately after reading |
| `size()` | Current number of elements | Do not use as a synchronization condition |
| `contains(o)` | Checks whether an element is in the queue | Usually costs O(n), not an atomic deduplication mechanism |
| `remove(o)` | Removes a specific element | Not a head retrieval operation |
| `drainTo(collection)` | Transfers multiple available elements to a target collection | Can reduce how often consumers interact with the queue |

Example of batch retrieval:

```java
List<Event> batch = new ArrayList<>(100);
int drained = queue.drainTo(batch, 100);

if (drained > 0) {
    processBatch(batch);
}
```

`drainTo` is useful when batch processing helps reduce overhead. However, the elements have already been removed from the queue before `processBatch` completes. If batch processing fails, a retry or recovery policy is needed; the queue does not restore the elements automatically.

Do not write logic like:

```java
if (queue.remainingCapacity() > 0) {
    queue.put(event);
}
```

Between reading `remainingCapacity()` and calling `put()`, another producer can take the available slot. Call `offer()` or `put()` directly and handle the result or interrupt according to the contract.

## 11. BlockingQueue and other coordination approaches

| Approach | Suitable when | Considerations |
| --- | --- | --- |
| `BlockingQueue` | An in-memory buffer and decoupled producer-consumer are needed | Not durable, no acknowledgements |
| `ConcurrentLinkedQueue` | A non-blocking queue is needed and callers handle empty states themselves | No waiting `take()` and no built-in capacity/backpressure |
| `ExecutorService` | Assigning `Runnable`/`Callable` to workers and managing Futures/lifecycles | Internal queue depends on implementation/configuration |
| Message broker | Cross-process/cross-machine messaging, durability, or acknowledgements are needed | Adds operational overhead, latency, and broker configuration |

Choose the tool based on the semantics you need to guarantee. `BlockingQueue` is a clean choice for coordination within a single JVM; do not use it to replace a message broker when data must survive restarts or cross multiple processes.

## 12. Common pitfalls

| Pitfall | Cause | Fix |
| --- | --- | --- |
| Consumer calls `poll()` in a tight loop | Returns immediately when empty, causing busy waiting | Use `take()` or `poll(timeout, unit)` |
| Producer uses an unbounded queue | Backlog grows when consumers are slow | Use a bounded queue and backpressure |
| Using `null` as a stop signal | BlockingQueue does not accept null | Use a dedicated sentinel or interruption |
| Sending one poison pill for multiple consumers | Only one consumer receives the sentinel | Send enough sentinels or use a cancellation mechanism |
| Sending sentinel before producers finish | Consumers may stop while data remains | Wait for all producers to finish before sending sentinels |
| Assuming FIFO guarantees completion order | Consumers process in parallel with varying durations | Use one consumer or sequence/reorder if mandatory |
| Mutating message after enqueue | Producer and consumer concurrently access mutable state | Use immutable messages or transfer ownership |
| Relying on `size()` to decide enqueuing | Queue state can change right after reading | Use `offer`, `put`, or timed offer |
| Treating BlockingQueue like a message broker | In-memory queue lacks durability/ack | Use a broker when durability and acknowledgements are required |

## 13. Self-check exercises

### Exercise 1: Full queue

An `ArrayBlockingQueue` has capacity 2 and already contains two elements. What does calling `offer("C")` return?

**Answer:** Returns `false` immediately because the queue is full. To wait for space, use `put("C")` or `offer("C", timeout, unit)`.

### Exercise 2: Empty queue

A consumer calls `take()` when the queue is empty. What happens?

**Answer:** The consumer waits until an element becomes available or it is interrupted. To avoid waiting indefinitely, use `poll(timeout, unit)`.

### Exercise 3: Backpressure

A producer generates 1,000 messages/second, but the consumer only processes 500 messages/second. What can happen with an unbounded queue?

**Answer:** The backlog grows over time, increasing memory usage and wait times. A bounded queue forces the producer to wait or handle overload, helping limit the backlog.

### Exercise 4: Poison pill

Four consumers are waiting on `take()`. The producer has finished sending data. If using poison pills to stop all consumers, how many sentinels must be sent?

**Answer:** Typically send four sentinels, one for each consumer. Send them after all producers have completed.

### Exercise 5: FIFO and multiple consumers

The queue receives A then B. A consumer processes A slower than B. Which element can finish first?

**Answer:** B can finish first even though A was retrieved first. FIFO guarantees retrieval order, not completion order when there are multiple consumers.

### Exercise 6: Choosing an implementation

A pipeline needs to limit its backlog to 200 elements and preserve FIFO. Which implementation should you start with?

**Answer:** `ArrayBlockingQueue<>(200)` or `LinkedBlockingQueue<>(200)`. Choose between them based on benchmarking and the workload's allocation/memory characteristics; both have finite capacity and FIFO ordering.

### Exercise 7: Mutable message

A producer creates an object, enqueues it, and continues modifying a field of that object. A consumer retrieves the object and reads the same field. Why is this risky?

**Answer:** The queue publishes actions performed before enqueuing, but it does not automatically synchronize changes occurring after enqueuing. Use immutable messages or do not modify the object after putting it into the queue.

## 14. Reference documentation

- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): insertion/retrieval contracts, method groups, null handling, and memory consistency.
- [Java SE 25 API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): array-backed bounded FIFO queue.
- [Java SE 25 API — LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): linked queue and capacity.
- [Java SE 25 API — SynchronousQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/SynchronousQueue.html): direct handoff without element storage.
- [Java SE 25 API — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): priority queue.
- [Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): task coordination and executor lifecycle management.

**Remember:** `BlockingQueue` is the thread-safe exchange point between producers and consumers. Use `put`/`take` when waiting is needed, `offer`/`poll` when result control or timeouts are needed, and choose bounded capacity when backpressure is needed. The queue protects element transfer; the application must still design shutdown, error handling, business ordering, and data ownership.